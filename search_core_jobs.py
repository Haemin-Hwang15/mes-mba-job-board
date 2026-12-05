"""One-week no-key experiment: read ordinary Google HTML search results.
Do not bypass CAPTCHA, consent pages, throttling, or robots restrictions.
Only publish official employer pages with JobPosting metadata.
"""
import os,json,re,html,hashlib,urllib.request,urllib.error
from pathlib import Path
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlparse,urlsplit,urlunsplit,parse_qsl,urlencode
ROOT=Path(__file__).resolve().parent
NOW=datetime.now(timezone.utc)
KEY=""  # No third-party search API key required.
from html.parser import HTMLParser
from urllib.parse import parse_qs,unquote
from urllib.error import HTTPError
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
EXPERIMENT_END="2026-12-12"  # exclusive: run December 5–11, then stop
HISTORY=ROOT/"core_search_daily_history.json"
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
def fetch(url):
 headers={"User-Agent":"EMS-Careers-Research/1.0","Accept":"text/html,application/xhtml+xml"}
 with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=10) as response:
  return response.geturl(),response.read(1500000).decode("utf-8","replace")

class GoogleLinks(HTMLParser):
 def __init__(self):
  super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag!="a":return
  href=dict(attrs).get("href","")
  if href:self.links.append(html.unescape(href))

def google_results(query,lookback):
 params={"q":query,"num":"10","hl":"en","gl":"us"}
 if lookback:params["tbs"]="qdr:"+lookback
 url="https://www.google.com/search?"+urlencode(params)
 _,page=fetch(url)
 low=page.lower()
 if "unusual traffic" in low or "our systems have detected" in low or "/sorry/" in low or "recaptcha" in low:
  raise RuntimeError("google_challenge")
 parser=GoogleLinks();parser.feed(page)
 results=[]
 for href in parser.links:
  if href.startswith("/url?"):
   candidate=parse_qs(urlparse(href).query).get("q",[""])[0]
  elif href.startswith("https://"):
   candidate=href
  else:continue
  if not candidate.startswith("https://"):continue
  if host(candidate).endswith(("google.com","googleusercontent.com")):continue
  if candidate not in results:results.append(candidate)
 return results[:20]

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
 if LOCAL_DATE.isoformat()>=EXPERIMENT_END:
  print("GOOGLE HTML EXPERIMENT FINISHED; regular ATS updates continue.")
  return
 report={"checked_at":NOW.isoformat(),"scope":"Core top 30",
         "mode":"initial_backfill" if BACKFILL else ("weekly_catchup" if WEEKLY_CATCHUP else "daily"),
         "lookback":LOOKBACK,"queries":0,"results":0,"verified":0,"new":0,
         "blocked_queries":0,"errors":[],"companies":[],"status":"running",
         "initial_backfill_completed":backfill_done}
 previous=json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"jobs":[]}
 known={canonical(j["apply_url"]):j for j in previous.get("jobs",[]) if j.get("apply_url")}
 for company in CORE:
  details={"company":company["name"],"queries":0,"results":0,"verified":0,"failures":[]}
  for family,keywords in SEARCH_FAMILIES:
   q='"'+company["name"]+'" '+keywords+' jobs careers'
   report["queries"]+=1;details["queries"]+=1
   try:
    links=google_results(q,LOOKBACK)
    report["results"]+=len(links);details["results"]+=len(links)
    if not links:details["failures"].append({"family":family,"cause":"no_parseable_results"})
    for link in links:
     job=verified(company,link)
     if job is None:continue
     details["verified"]+=1;report["verified"]+=1
     canonical_url=canonical(job["apply_url"])
     if canonical_url not in known:report["new"]+=1
     known[canonical_url]=job
   except HTTPError as error:
    cause="http_"+str(error.code)
    if error.code in (403,429):report["blocked_queries"]+=1
    details["failures"].append({"family":family,"cause":cause})
   except Exception as error:
    cause=str(error) if str(error)=="google_challenge" else type(error).__name__
    if cause=="google_challenge":report["blocked_queries"]+=1
    details["failures"].append({"family":family,"cause":cause})
  if details["failures"]:report["errors"].append({"company":company["name"],"failures":details["failures"]})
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
 # An empty response or block must never wipe jobs preserved from earlier runs.
 all_queries_ok=not report["errors"] and report["results"]>0
 report["initial_backfill_completed"]=backfill_done or (BACKFILL and all_queries_ok)
 report["retained"]=len(kept)
 report["status"]="completed" if all_queries_ok else "partial_or_blocked"
 OUT.write_text(json.dumps({"last_search":NOW.isoformat(),"method":"Google HTML experiment, official JobPosting verification","jobs":kept},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 try:history=json.loads(HISTORY.read_text(encoding="utf-8"))
 except (OSError,ValueError):history={"runs":[]}
 history["runs"]=[r for r in history.get("runs",[]) if r.get("date")!=LOCAL_DATE.isoformat()]
 history["runs"].append({"date":LOCAL_DATE.isoformat(),"status":report["status"],"queries":report["queries"],"results":report["results"],
                         "verified":report["verified"],"new":report["new"],"blocked":report["blocked_queries"],
                         "failed_companies":len(report["errors"]),"failures":report["errors"]})
 HISTORY.write_text(json.dumps(history,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 print("GOOGLE HTML EXPERIMENT:",report["status"],report["queries"],"queries,",report["results"],"results,",report["verified"],"verified,",report["blocked_queries"],"blocked")
if __name__=="__main__":main()
