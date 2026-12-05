"""Bulk EMS job collection. No API keys or third-party packages needed."""
import json, re, urllib.request, urllib.error, time, hashlib, xml.etree.ElementTree as ET, html
from urllib.parse import urlparse, urljoin
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = Path(__file__).resolve().parent
KEYWORDS = ('strategy','strategic','finance','financial','business operations','bizops',
 'business development','business strategy','marketing','growth','monetization','pricing','corporate development',
 'partnership','product manager','product management','program manager','chief of staff',
 'commercial','revenue','market research','business analyst','business intelligence',
 'operations manager','project manager','creator operations','strategic planning','corporate strategy',
 'sales operations','customer success strategy','business transformation')
EXCLUDE = ('software engineer','data engineer','security engineer','graphic designer',
 'account executive','sales representative','vice president','vp ','head of ',
 'principal','staff engineer')
PLATFORMS = ('greenhouse','lever','ashby')

def relevant(title):
 t=title.lower()
 if any(x in t for x in EXCLUDE): return False
 if re.search(r'\b(2025|2026|2028|2029)\b',t) and '2027' not in t: return False
 if '2027' in t and re.search(r'\b(intern|internship|summer associate|graduate)\b',t): return True
 return any(x in t for x in KEYWORDS) or bool(re.search(r'\bmba\b',t))

def get(url):
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; EMSJobBoard/1.0)', 'Accept':'application/json'})
 with urllib.request.urlopen(req,timeout=8) as response:
  return json.load(response)

def date_ms(value):
 return datetime.fromtimestamp(value/1000,tz=timezone.utc).isoformat() if value else None

def collect(company,platform):
 board=quote(company['board'],safe='')
 if platform=='greenhouse':
  raw=get(f'https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true')['jobs']
  rows=[(str(j['id']),j.get('title',''),(j.get('location') or {}).get('name',''),
   ((j.get('departments') or [{}])[0].get('name') or 'Business'),j.get('first_published'),
   j.get('updated_at'),j.get('absolute_url')) for j in raw]
 elif platform=='lever':
  raw=get(f'https://api.lever.co/v0/postings/{board}?mode=json')
  rows=[(str(j['id']),j.get('text',''),(j.get('categories') or {}).get('location',''),
   (j.get('categories') or {}).get('team') or 'Business',date_ms(j.get('createdAt')),
   None,j.get('hostedUrl') or j.get('applyUrl')) for j in raw]
 elif platform=='ashby':
  raw=get(f'https://api.ashbyhq.com/posting-api/job-board/{board}')['jobs']
  rows=[(str(j.get('id') or j.get('jobUrl')),j.get('title',''),j.get('location') or '',
   j.get('department') or 'Business',j.get('publishedAt'),None,
   j.get('jobUrl') or j.get('applyUrl')) for j in raw if j.get('isListed',True)]
 elif platform=='smartrecruiters':
  # Public SmartRecruiters posting API: no login, pagination capped for politeness.
  postings=[]
  for offset in range(0,500,100):
   page=get(f'https://api.smartrecruiters.com/v1/companies/{board}/postings?limit=100&offset={offset}')
   batch=page.get('content',[])
   if not isinstance(batch,list): raise ValueError('Unexpected SmartRecruiters response')
   postings.extend(batch)
   if len(batch)<100 or (page.get('totalFound') is not None and offset+len(batch)>=int(page['totalFound'])): break
  rows=[]
  for j in postings:
   loc=j.get('location') or {}
   if isinstance(loc,dict):
    location=', '.join(str(loc[k]) for k in ('city','region','country') if loc.get(k))
   else: location=str(loc)
   jid=str(j.get('id') or '')
   if not jid: continue
   rows.append((jid,j.get('name') or '',location,
    (j.get('department') or {}).get('label') if isinstance(j.get('department'),dict) else 'Business',
    j.get('releasedDate') or j.get('postingDate') or j.get('createdOn'),
    None,j.get('postingUrl') or f'https://jobs.smartrecruiters.com/{board}/{jid}'))
 else: raise ValueError('Unknown platform')
 jobs=[]
 for jid,title,location,category,posted,updated,url in rows:
  if not url or not relevant(title): continue
  internship=bool(re.search(r'\b(intern|internship)\b',title,re.I))
  jobs.append(dict(id=f'{platform}-{board}-{jid}',company=company['name'],
   industry=company['industry'],title=title,location=location,category=category,
   job_type='Internship' if internship else 'Full-time / Other',posted_date=posted,
   updated_date=updated,deadline=None,visa_sponsorship='Not specified',
   company_website=url,apply_url=url,source=platform.title()))
 return len(rows),jobs

# Optional public sitemap + JobPosting structured-data adapter.
# Only emits jobs when a real job detail page contains schema.org JobPosting.
def fetch_text(url):
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; EMSJobBoard/1.1)','Accept':'text/html,application/xml,*/*'})
 with urllib.request.urlopen(req,timeout=12) as response:
  return response.read(2500000).decode('utf-8','replace')

def sitemap_links(url, depth=0):
 if depth>1: return []
 try:
  root=ET.fromstring(fetch_text(url))
 except Exception: return []
 ns='{http://www.sitemaps.org/schemas/sitemap/0.9}'
 if root.tag.endswith('sitemapindex'):
  nested=[x.text for x in root.findall('.//'+ns+'loc') if x.text]
  priority=[x for x in nested if any(w in x.lower() for w in ('job','career','position','vacanc'))]
  return [v for sub in (priority or nested[:5])[:8] for v in sitemap_links(sub,depth+1)]
 return [x.text for x in root.findall('.//'+ns+'loc') if x.text]

def job_objects(obj):
 if isinstance(obj,list):
  for v in obj: yield from job_objects(v)
 elif isinstance(obj,dict):
  typ=obj.get('@type',[])
  if typ=='JobPosting' or isinstance(typ,list) and 'JobPosting' in typ: yield obj
  for key in ('@graph','mainEntity'):
   if key in obj: yield from job_objects(obj[key])

def collect_sitemap(company):
 root=company.get('careers_url','').rstrip('/')
 if not root: raise ValueError('Missing careers_url')
 domain=urlparse(root).netloc
 candidates=company.get('sitemaps') or [f'https://{domain}/sitemap.xml',f'https://{domain}/sitemap_index.xml']
 links=[]
 for sm in candidates:
  links.extend(sitemap_links(sm))
  if links: break
 # Avoid crawling non-job pages; only process relevant job-looking URLs.
 links=list(dict.fromkeys(u for u in links if re.search(r'(/job[s]?/|/careers/.*/|/position[s]?/|/vacanc|/requisition)',u,re.I)))[:350]
 jobs=[]
 for url in links:
  try:
   page=fetch_text(url)
   for match in re.findall(r'<script[^>]+type=[\"\']application/ld\+json[\"\'][^>]*>(.*?)</script>',page,re.I|re.S):
    try: objs=list(job_objects(json.loads(html.unescape(match))))
    except (ValueError,TypeError): continue
    for obj in objs:
     title=html.unescape(re.sub('<[^>]+>','',str(obj.get('title','')))).strip()
     if not relevant(title): continue
     loc=obj.get('jobLocation',{})
     if isinstance(loc,list): loc=loc[0] if loc else {}
     address=loc.get('address',{}) if isinstance(loc,dict) else {}
     location=', '.join(str(address.get(k,'')) for k in ('addressLocality','addressRegion','addressCountry') if address.get(k)) if isinstance(address,dict) else ''
     apply=obj.get('url') or url
     if not isinstance(apply,str) or not apply.startswith('http'): apply=url
     jid=hashlib.sha256(apply.encode()).hexdigest()[:20]
     jobs.append(dict(id=f'sitemap-{company["name"].lower().replace(" ","-")}-{jid}',company=company['name'],industry=company['industry'],title=title,location=location,category='Business',job_type='Internship' if re.search(r'\b(intern|internship)\b',title,re.I) else 'Full-time / Other',posted_date=obj.get('datePosted'),updated_date=None,deadline=obj.get('validThrough'),visa_sponsorship='Not specified',company_website=root,apply_url=apply,source='Official careers page'))
  except Exception: continue
 return len(links),jobs

# An ATS source that loads successfully is authoritative: disappearing jobs are
# removed on that run. On temporary source failure, keep last-seen jobs for
# 14 days to avoid wiping listings during an outage.
SOURCE_FAILURE_GRACE_DAYS = 14

def parse_timestamp(value):
 if not value: return None
 try:
  parsed=datetime.fromisoformat(str(value).replace('Z','+00:00'))
  if parsed.tzinfo is None: parsed=parsed.replace(tzinfo=timezone.utc)
  return parsed.astimezone(timezone.utc)
 except (ValueError,TypeError,OverflowError): return None

def closed_job(job, today):
 deadline=job.get('deadline')
 if not isinstance(deadline,str) or not deadline: return False
 # A deadline on a calendar date remains valid throughout that day.
 match=re.match(r'^(\d{4}-\d{2}-\d{2})',deadline)
 if not match: return False
 try: return datetime.fromisoformat(match.group(1)).date()<today
 except ValueError: return False


def collect_successfactors(company):
 """Read public SAP SuccessFactors hosted listing pages, never guess job URLs."""
 from html.parser import HTMLParser
 class JobLinks(HTMLParser):
  def __init__(self):
   super().__init__();self.href=None;self.buffer=[];self.jobs=[]
  def handle_starttag(self,tag,attrs):
   if tag=='a':
    href=dict(attrs).get('href','')
    self.href=href if re.search(r'/job/[^"?#]+/\\d+/?',href,re.I) else None
    self.buffer=[]
  def handle_data(self,data):
   if self.href: self.buffer.append(data)
  def handle_endtag(self,tag):
   if tag=='a' and self.href:
    title=html.unescape(' '.join(self.buffer)).strip()
    title=re.sub(r'\\s+',' ',title)
    if title and len(title)>3:
     self.jobs.append((self.href,title))
    self.href=None;self.buffer=[]
 base=company.get('careers_url','')
 if not base.startswith('https://'): raise ValueError('Missing official SuccessFactors careers URL')
 entries={}; fetched=0
 for offset in range(0,250,25):
  url=base.rstrip('/')+'/' + (str(offset)+'/' if offset else '')
  page=fetch_text(url)
  parser=JobLinks();parser.feed(page)
  if not parser.jobs:
   if offset==0: raise ValueError('No job links parsed on official listing')
   break
  new=0
  for href,title in parser.jobs:
   absolute=urljoin(base,href)
   if urlparse(absolute).netloc != urlparse(base).netloc: continue
   if absolute not in entries: entries[absolute]=title;new+=1
  fetched+=1
  if new==0 or len(parser.jobs)<25: break
 rows=[]
 for url,title in entries.items():
  if not relevant(title): continue
  jid=hashlib.sha256(url.encode()).hexdigest()[:20]
  rows.append(dict(id=f'successfactors-{jid}',company=company['name'],
   industry=company['industry'],title=title,location='',category='Business',
   job_type='Internship' if re.search(r'\\b(intern|internship)\\b',title,re.I) else 'Full-time / Other',
   posted_date=None,updated_date=None,deadline=None,visa_sponsorship='Not specified',
   company_website=base,apply_url=url,source='Official careers page'))
 return len(entries),rows

def collect_discover(company):
 """Only follow ATS links actually linked from this employer's official careers page."""
 root=company.get('careers_url','').strip()
 if not root or not root.startswith('https://'): raise ValueError('No verified official careers URL')
 markup=html.unescape(fetch_text(root)).replace('\\/','/')
 patterns=(
  ('greenhouse',r'https?://(?:job-boards|boards)\.greenhouse\.io/([a-zA-Z0-9_-]+)'),
  ('lever',r'https?://jobs\.lever\.co/([a-zA-Z0-9_-]+)'),
  ('ashby',r'https?://jobs\.ashbyhq\.com/([a-zA-Z0-9_-]+)'),
  ('smartrecruiters',r'https?://jobs\.smartrecruiters\.com/([a-zA-Z0-9_-]+)'),
 )
 discovered=[]
 for platform,pattern in patterns:
  for token in re.findall(pattern,markup,re.I):
   if token.lower() in ('jobs','careers','apply','job','iframe','embed'): continue
   pair=(platform,token)
   if pair not in discovered: discovered.append(pair)
 if not discovered: raise ValueError('No supported public ATS link found on official careers page')
 # Do not silently attribute jobs from arbitrary third-party aggregators.
 errors=[]
 for platform,board in discovered[:5]:
  try:
   company_board={**company,'board':board}
   total,jobs=collect(company_board,platform)
   return total,jobs
  except Exception as exc:
   errors.append(f'{platform}:{type(exc).__name__}')
 raise ValueError('Discovered ATS endpoints failed: '+', '.join(errors))

def collect_one(company, old_by_company, today, now_iso, cutoff, old_last_updated):
 """A company is processed independently; main combines results without races."""
 platforms=PLATFORMS + (('sitemap',) if company.get('careers_url') else ()) if company.get('platform')=='auto' else (company['platform'],)
 errors=[]
 for platform in platforms:
  try:
   total,selected=collect_sitemap(company) if platform=='sitemap' else collect_successfactors(company) if platform=='successfactors' else collect_discover(company) if platform=='discover' else collect(company,platform)
   if platform=='sitemap' and total==0: raise ValueError('No job URLs in public sitemap')
   expired=0
   valid=[]
   for job in selected:
    if closed_job(job,today):
     expired+=1
     continue
    job['last_seen']=now_iso
    valid.append(job)
   return dict(company=company['name'],connected=True,platform=platform,total=total,
               jobs=valid,expired=expired,stale=0,errors=[])
  except Exception as exc:
   errors.append(f'{platform}:{type(exc).__name__}')
 preserved=old_by_company.get(company['name'],[])
 retained=[];expired=0;stale=0
 for job in preserved:
  if closed_job(job,today):
   expired+=1
   continue
  last_seen=job.get('last_seen') or old_last_updated
  parsed=parse_timestamp(last_seen)
  if not parsed or parsed<cutoff:
   stale+=1
   continue
  copy=dict(job)
  copy['last_seen']=parsed.isoformat()
  retained.append(copy)
 return dict(company=company['name'],connected=False,platform=None,total=0,
             jobs=retained,expired=expired,stale=stale,errors=errors)

def main():
 companies=json.loads((BASE/'sources.json').read_text(encoding='utf-8'))['companies']
 old_path=BASE/'jobs.json'
 old=json.loads(old_path.read_text(encoding='utf-8')) if old_path.exists() else {'jobs':[]}
 old_by_company={}
 for job in old.get('jobs',[]): old_by_company.setdefault(job['company'],[]).append(job)
 now=datetime.now(timezone.utc)
 now_iso=now.isoformat()
 today=now.date()
 cutoff=now-timedelta(days=SOURCE_FAILURE_GRACE_DAYS)
 old_last_updated=old.get('last_updated')
 jobs={}; failed=[]; successes=0; found_companies=[]
 skipped_expired=0; skipped_stale=0
 # Independent employer APIs can be polled concurrently without altering results.
 # Keep concurrency modest to reduce public-ATS rate-limit pressure.
 with ThreadPoolExecutor(max_workers=8) as pool:
  futures={pool.submit(collect_one,company,old_by_company,today,now_iso,cutoff,old_last_updated):company['name'] for company in companies}
  for future in as_completed(futures):
   result=future.result()
   name=result['company']
   skipped_expired+=result['expired'];skipped_stale+=result['stale']
   for job in result['jobs']: jobs[job['id']]=job
   if result['connected']:
    successes+=1;found_companies.append(name)
    print(f"OK {name} [{result['platform']}]: {len(result['jobs'])} relevant / {result['total']} total",flush=True)
   else:
    failed.append(name)
    print(f"UNAVAILABLE {name} ({', '.join(result['errors'])}); retained {len(result['jobs'])} previous jobs",flush=True)
 if successes==0: raise RuntimeError('No sources connected. Previous jobs.json preserved.')
 result=dict(last_updated=now_iso,sources_checked=successes,
  sources_connected=sorted(set(found_companies)),
  sources_failed=sorted(failed),expired_removed=skipped_expired,stale_removed=skipped_stale,
  total_jobs=len(jobs),jobs=sorted(jobs.values(),key=lambda j:j.get('posted_date') or '',reverse=True))
 old_path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(f'FINISHED: {successes}/{len(companies)} connected, {len(jobs)} jobs, {len(failed)} unavailable, {skipped_expired} expired, {skipped_stale} stale',flush=True)

if __name__=='__main__': main()
