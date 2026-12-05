"""Discover verifiable public ATS feeds from the curated 200-employer directory.

Best-effort and conservative: never replace a successful feed, and never mark a
company connected without fetching a real public posting from its ATS endpoint.
GitHub Actions runs this before the regular job refresh.
"""
import json
import re
import html
import urllib.request
import urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "company_catalog.json"
SOURCES = ROOT / "sources.json"
JOBS = ROOT / "jobs.json"
REPORT = ROOT / "feed_discovery_status.json"
TIMEOUT = 7
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; EMS-Careers-FeedDiscovery/1.0)", "Accept": "text/html,application/json,*/*"}

ATS_PATTERNS = [
    ("greenhouse", re.compile(r"https?://(?:job-boards|boards)\.greenhouse\.io/([A-Za-z0-9_-]+)", re.I)),
    ("lever", re.compile(r"https?://jobs\.lever\.co/([A-Za-z0-9_-]+)", re.I)),
    ("ashby", re.compile(r"https?://jobs\.ashbyhq\.com/([A-Za-z0-9_-]+)", re.I)),
    ("smartrecruiters", re.compile(r"https?://jobs\.smartrecruiters\.com/([A-Za-z0-9_-]+)", re.I)),
]
INVALID_BOARDS = {"job", "jobs", "apply", "career", "careers", "embed", "iframe", "api", "company"}

class CareerLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag != "a": return
        data = dict(attrs)
        href = html.unescape(data.get("href", "")).strip()
        if href: self.links.append(href)

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        final = resp.geturl()
        data = resp.read(1800000).decode("utf-8", "replace")
    return final, data

def discover_links(text):
    clean = html.unescape(text).replace("\\/", "/")
    result = []
    for platform, pattern in ATS_PATTERNS:
        for token in pattern.findall(clean):
            if token.lower() in INVALID_BOARDS: continue
            item = (platform, token)
            if item not in result: result.append(item)
    return result

def url_candidate(value):
    if not isinstance(value, str) or not value.startswith("https://"): return None
    p = urllib.parse.urlparse(value)
    if not p.hostname or p.username or p.password: return None
    return value

def find_official_pages(company):
    links = []
    for key in ("careers_url", "homepage"):
        u = url_candidate(company.get(key))
        if u and u not in links: links.append(u)
    return links[:2]

def api_valid(platform, board):
    safe = urllib.parse.quote(board, safe="")
    urls = {
        "greenhouse": f"https://boards-api.greenhouse.io/v1/boards/{safe}/jobs",
        "lever": f"https://api.lever.co/v0/postings/{safe}?mode=json",
        "ashby": f"https://api.ashbyhq.com/posting-api/job-board/{safe}",
        "smartrecruiters": f"https://api.smartrecruiters.com/v1/companies/{safe}/postings?limit=1",
    }
    try:
        _, data = fetch(urls[platform])
        raw = json.loads(data)
        if platform == "greenhouse": rows = raw.get("jobs")
        elif platform == "lever": rows = raw
        elif platform == "ashby": rows = raw.get("jobs")
        else: rows = raw.get("content")
        return isinstance(rows, list) and len(rows) > 0
    except Exception:
        return False

def scan_one(company):
    name = company["name"]
    pages = find_official_pages(company)
    if not pages:
        return {"name": name, "status": "no_official_url"}
    discovered = []
    checked_pages = []
    for page in pages:
        try:
            final, markup = fetch(page)
            checked_pages.append(final)
        except Exception:
            continue
        # Only trust direct ATS links found on the company's official pages.
        for item in discover_links(final + "\n" + markup):
            if item not in discovered: discovered.append(item)
        # One same-domain careers page may reveal links absent from the home page.
        if not discovered:
            parser = CareerLinks()
            try: parser.feed(markup)
            except Exception: pass
            host = urllib.parse.urlparse(page).hostname
            for href in parser.links[:250]:
                if not re.search(r"career|jobs|join[-_/]?us|opportunit|work[-_/]?with", href, re.I): continue
                target = urllib.parse.urljoin(final, href)
                parts = urllib.parse.urlparse(target)
                if not parts.hostname or parts.hostname != host: continue
                try:
                    _, nested = fetch(target)
                    checked_pages.append(target)
                    for item in discover_links(nested):
                        if item not in discovered: discovered.append(item)
                except Exception:
                    pass
                break
        if discovered: break
    for platform, board in discovered[:8]:
        if api_valid(platform, board):
            return {"name": name, "status": "verified", "platform": platform, "board": board}
    return {"name": name, "status": "no_verified_feed", "candidate_feeds": len(discovered), "pages_checked": len(checked_pages)}

def main():
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))["companies"]
    source_data = json.loads(SOURCES.read_text(encoding="utf-8"))
    configured = {c["name"]: c for c in source_data["companies"]}
    old = json.loads(JOBS.read_text(encoding="utf-8")) if JOBS.exists() else {}
    working = set(old.get("sources_connected", []))
    ordered = sorted(catalog, key=lambda c: (c.get("priority_tier", 9), c.get("priority_rank", 999)))
    targets = [c for c in ordered if c["name"] not in working]
    outcomes = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(scan_one, company): company["name"] for company in targets}
        for future in as_completed(futures):
            name = futures[future]
            try: outcomes.append(future.result())
            except Exception as exc: outcomes.append({"name": name, "status": "error", "error": type(exc).__name__})
    result_map = {r["name"]: r for r in outcomes}
    added = []
    repaired = []
    for company in ordered:
        name = company["name"]
        result = result_map.get(name, {})
        if result.get("status") != "verified": continue
        new_fields = {"platform": result["platform"], "board": result["board"]}
        if name in configured:
            entry = configured[name]
            if name in working: continue
            old_ident = (entry.get("platform"), entry.get("board"))
            if old_ident == (result["platform"], result["board"]): continue
            entry.update(new_fields)
            entry["careers_url"] = entry.get("careers_url") or company.get("careers_url") or company.get("homepage")
            repaired.append(name)
        else:
            source_data["companies"].append({
                "name": name, "industry": company["industry"],
                **new_fields, "careers_url": company.get("careers_url") or company.get("homepage")
            })
            added.append(name)
    if added or repaired:
        SOURCES.write_text(json.dumps(source_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    by_tier = {str(k): {"attempted": 0, "verified": 0} for k in (1, 2, 3)}
    for company in targets:
        tier = str(company.get("priority_tier"))
        if tier not in by_tier: continue
        by_tier[tier]["attempted"] += 1
        if result_map.get(company["name"], {}).get("status") == "verified": by_tier[tier]["verified"] += 1
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "attempted": len(targets), "new_sources": added, "repaired_sources": repaired,
        "tier_summary": by_tier,
        "results": sorted(outcomes, key=lambda r: next((c.get("priority_rank", 999) for c in ordered if c["name"] == r["name"]), 999))
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"DISCOVERY: examined {len(targets)} unconnected companies; added {len(added)}, repaired {len(repaired)}")
    for name in added: print(f"NEW SOURCE: {name}")
    for name in repaired: print(f"REPAIRED SOURCE: {name}")

if __name__ == "__main__":
    main()
