"""Core top-30 Google discovery, via the Serper API (requires SERPER_API_KEY).
Only publishes results verified on official employer pages with JobPosting JSON-LD.
No direct Google or LinkedIn scraping. Existing ATS collection is independent.
"""
import os,json,re,html,hashlib,urllib.request,urllib.error
from pathlib import Path
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlparse,urlsplit,urlunsplit,parse_qsl,urlencode
ROOT=Path(__file__).resolve().parent
NOW=datetime.now(timezone.utc)
KEY=os.getenv("SERPER_API_KEY","").strip()
LOCAL_DATE=NOW.astimezone(ZoneInfo("America/New_York")).date()
# Full backfill on December 5, or on the first authenticated run if the
# search key was not ready that day. Explicit override can force another backfill.
previous_report_path=ROOT/"core_search_status.json"
try:
 previous_report=json.loads(previous_report_path.read_text(encoding="utf-8"))
except (OSError,ValueError):
 previous_report={}
backfill_done=bool(previous_report.get("initial_backfill_completed"))
BACKFILL=os.getenv("CORE_SEARCH_BACKFILL")=="1" or (not backfill_done)
# On Sundays, search the last seven days to catch late Google indexing.
WEEKLY_CATCHUP=LOCAL_DATE.weekday()==6
LOOKBACK=None if BACKFILL else ("w" if WEEKLY_CATCHUP else "d")
CORE=sorted(json.loads((ROOT/"company_catalog.json").read_text())["companies"],key=lambda x:x.get("priority_rank",999))[:30]
OUT=ROOT/"search_jobs.json"
REPORT=ROOT/"core_search_status.json"
TRACK={"gclid","fbclid","utm_source","utm_campaign","utm_medium","utm_content","utm_term"}
RELEVANT=re.compile(r"mba|intern|strategy|strategic|finance|financial|business operations|operations|marketing|product manager|corporate development|planning|partnership",re.I)
EXCLUDED=re.compile(r"software engineer|data engineer|security engineer|vice president|chief executive",re.I)
JOBPATH=re.compile(r"/jobs?/|/careers/job/|/requisition/|/position/|/job-search/",re.I)
SEARCH_FAMILIES=[
 ("MBA Internship", '"2027" ("MBA intern" OR "MBA internship" OR "summer associate" OR "graduate intern")'),
 ("Strategy Finance", '("strategy" OR "strategic finance" OR "corporate development" OR "business finance") ("intern" OR "MBA" OR "2027")'),
 ("Operations GTM", '("business operations" OR "strategy & operations" OR "supply chain" OR "go-to-market" OR "business development") ("intern" OR "2027")'),
 ("Marketing Product", '("product management" OR "product marketing" OR "growth" OR "monetization" OR "pricing") ("intern" OR "MBA" OR "2027")'),
]

def host(url):
 try:return (urlparse(url).hostname or "").lower()
 except ValueError:return ""
def valid_host(url,company):
 official=[host(company.get(k,"")) for k in ("careers_url","homepage")]
 h=host(url)
 return any(v and (h==v or h.endswith("."+v)) for v in official)
def canonical(url):
 p=urlsplit(url);q=[(k,v) for k,v in parse_qsl(p.query) if k.lower() not in TRACK and not k.lower().startswith("utm_")]
 return urlunsplit((p.scheme,p.netloc.lower(),p.path.rstrip("/") or "/",urlencode(q),""))
def fetch(url,body=None):
 headers={"User-Agent":"Mozilla/5.0 (compatible; EMS-Careers/1.0)","Accept":"text/html,application/json"}
 if body is not None:
  headers.update({"X-API-KEY":KEY,"Content-Type":"application/json"})
 data=json.dumps(body).encode() if body is not None else None
 with urllib.request.urlopen(urllib.request.Request(url,data=data,headers=headers),timeout=10) as response:
  return response.geturl(),response.read(1500000).decode("utf-8","replace")
def job_objects(obj):
 if isinstance(obj,list):
  for x in obj:yield from job_objects(x)
 elif isinstance(obj,dict):
  t=obj.get("@type",[])
  if t=="JobPosting" or isinstance(t,list) and "JobPosting" in t:yield obj
  for k in ("@graph","mainEntity"):
   if k in obj:yield from job_objects(obj[k])
def structured_jobs(page):
 for s in re.findall(r'<script\b[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',page,re.I|re.S):
  try:yield from job_objects(json.loads(html.unescape(s)))
  except (ValueError,TypeError):pass
def verified(company,url):
 if not url.startswith("https://") or not valid_host(url,company) or not JOBPATH.search(urlparse(url).path):return None
 try:final,page=fetch(url)
 except (ValueError,urllib.error.URLError,TimeoutError):return None
 if not valid_host(final,company) or not JOBPATH.search(urlparse(final).path):return None
 for obj in structured_jobs(page):
  title=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>","",str(obj.get("title",""))))).strip()[:220]
  if not title or not RELEVANT.search(title) or EXCLUDED.search(title):continue
  deadline=str(obj.get("validThrough") or "")
  if re.match(r"^\d{4}-\d{2}-\d{2}",deadline) and deadline[:10]<NOW.date().isoformat():continue
  loc=obj.get("jobLocation") or {}
  if isinstance(loc,list):loc=loc[0] if loc else {}
  addr=loc.get("address") if isinstance(loc,dict) else {}
  if not isinstance(addr,dict):addr={}
  location=", ".join(str(addr[k]) for k in ("addressLocality","addressRegion","addressCountry") if addr.get(k))
  link=canonical(final)
  return {"id":"google-core-"+hashlib.sha256(link.encode()).hexdigest()[:20],"company":company["name"],"industry":company["industry"],
   "title":title,"location":location,"category":"Business","job_type":"Internship" if re.search(r"\bintern(ship)?\b",title,re.I) else "Full-time / Other",
   "posted_date":obj.get("datePosted"),"updated_date":None,"deadline":deadline or None,"visa_sponsorship":"Not specified",
   "company_website":company.get("careers_url") or company.get("homepage") or link,"apply_url":link,
   "source":"Official careers page (Google discovery)","search_verified_on":NOW.date().isoformat(),"last_seen":NOW.isoformat()}
 return None
def main():
 previous=json.loads(OUT.read_text()) if OUT.exists() else {"jobs":[]}
 report={"checked_at":NOW.isoformat(),"scope":"Core top 30","status":"not_configured" if not KEY else "running",
  "queries":0,"results":0,"verified":0,"new":0,"errors":[],"companies":[],"mode":"initial_backfill" if BACKFILL else ("weekly_catchup" if WEEKLY_CATCHUP else "daily"),"lookback":LOOKBACK,"initial_backfill_completed":backfill_done}
 if not KEY:
  REPORT.write_text(json.dumps(report,indent=2)+"\n")
  print("CORE SEARCH SKIPPED: SERPER_API_KEY GitHub Actions secret not configured")
  return
 known={canonical(x["apply_url"]):x for x in previous.get("jobs",[]) if x.get("apply_url")}
 for company in CORE:
  details={"company":company["name"],"found":0,"verified":0}
  try:
   # Initial backfill: no date filter; daily: past day; Sunday: past week.
   # Search is discovery only: official structured JobPosting + deadline verification
   # determines what is published. Do not claim Google's "past day" equals posted date.
   for family,keywords in SEARCH_FAMILIES:
    q='"'+company["name"]+'" '+keywords+' jobs careers'
    payload={"q":q,"gl":"us","hl":"en","num":10}
    if LOOKBACK: payload["tbs"]="qdr:"+LOOKBACK
    _,raw=fetch("https://google.serper.dev/search",payload)
    organic=json.loads(raw).get("organic",[])
    report["queries"]+=1;report["results"]+=len(organic);details["found"]+=len(organic)
    for item in organic[:10]:
     job=verified(company,item.get("link",""))
     if job is None:continue
     details["verified"]+=1;report["verified"]+=1
     url=canonical(job["apply_url"])
     if url not in known:report["new"]+=1
     known[url]=job
  except Exception as error:
   report["errors"].append({"company":company["name"],"type":type(error).__name__})
  report["companies"].append(details)
 cutoff=NOW-timedelta(days=14);kept=[]
 for row in known.values():
  stamp=row.get("last_seen") or row.get("search_verified_on")
  try:
   seen=datetime.fromisoformat(str(stamp).replace("Z","+00:00"))
   if seen.tzinfo is None:seen=seen.replace(tzinfo=timezone.utc)
   if seen<cutoff:continue
  except (ValueError,TypeError):continue
  deadline=str(row.get("deadline") or "")
  if re.match(r"^\d{4}-\d{2}-\d{2}",deadline) and deadline[:10]<NOW.date().isoformat():continue
  kept.append(row)
 report["status"]="completed" if not report["errors"] else "partial";report["retained"]=len(kept)
 # Only mark the initial baseline complete after all 30 employer searches ran.
 report["initial_backfill_completed"]=backfill_done or (BACKFILL and report["queries"]==len(CORE)*len(SEARCH_FAMILIES) and not report["errors"])
 OUT.write_text(json.dumps({"last_search":NOW.isoformat(),"method":"Serper Google results + employer JSON-LD verification","jobs":kept},ensure_ascii=False,indent=2)+"\n")
 REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
 print("CORE SEARCH:",report["queries"],"queries,",report["verified"],"verified,",report["new"],"new")
if __name__=="__main__":main()
