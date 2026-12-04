// EMS Careers public submissions, Supabase Edge Function.
// Deploy as "submit-job" with Verify JWT disabled.
// Requires TURNSTILE_SECRET_KEY in Edge Function Secrets.
// Public submitted jobs are NOT pre-approved by an administrator.
import { createClient } from "npm:@supabase/supabase-js@2";

const origins = new Set(["https://haemin-hwang15.github.io", "https://ems-careers.github.io"]);
const industries = new Set([
  "Sports & Sports Tech", "Gaming & Esports", "Film, TV & Streaming",
  "Music & Audio", "Live Entertainment & Events",
  "Media, Publishing & Advertising", "Social & Creator Platforms",
  "Other Entertainment & Technology"
]);
const boardHosts = ["greenhouse.io", "lever.co", "ashbyhq.com", "workable.com", "smartrecruiters.com", "explore.jobs.netflix.net"];
const cors = (origin: string) => ({
  "Access-Control-Allow-Origin": origins.has(origin) ? origin : "null",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Content-Type": "application/json; charset=utf-8",
  "Vary": "Origin",
  "Cache-Control": "no-store"
});
function answer(body: unknown, origin: string, status=200) {
  return new Response(JSON.stringify(body), {status,headers:cors(origin)});
}
function clean(v: unknown, limit=180) {
  return String(v ?? "").replace(/<[^>]*>/g," ").replace(/\s+/g," ").trim().slice(0,limit);
}
function safeURL(v: unknown): string | null {
  try {
    const url = new URL(String(v ?? ""));
    const host = url.hostname.toLowerCase();
    if(url.protocol!=="https:"||url.username||url.password||url.port && url.port!=="443"||
      !host.includes(".")||/(^localhost$|\.localhost$|\.local$|\.internal$|\.test$|\.example$)/.test(host)||
      /^[\d.]+$/.test(host)||host.includes(":"))return null;
    url.hash="";return url.toString();
  }catch{return null;}
}
function empty(url: string){return {url,company:"",title:"",location:"",industry:"",category:"",job_type:"Full-time / Other",posted_date:"",deadline:""};}
function jobSchema(v: any): any {
  if(Array.isArray(v)){for(const x of v){const found=jobSchema(x);if(found)return found;}}
  if(!v || typeof v!=="object")return null;
  if(v["@type"]==="JobPosting" || Array.isArray(v["@type"])&&v["@type"].includes("JobPosting"))return v;
  return jobSchema(v["@graph"]??v.mainEntity);
}
function fromHTML(html:string,url:string){
  let job:any=null;
  for(const match of html.matchAll(/<script\b[^>]*type\s*=\s*["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi)){
    try{job=jobSchema(JSON.parse(match[1]));if(job)break;}catch{}
  }
  const meta=(key:string)=>{
    for(const m of html.matchAll(/<meta\b[^>]*>/gi)){
      const attrs:Record<string,string>={};
      for(const a of m[0].matchAll(/([\w:-]+)\s*=\s*(["'])(.*?)\2/g))attrs[a[1].toLowerCase()]=a[3];
      if(attrs.property===key||attrs.name===key)return attrs.content||"";
    }
    return "";
  };
  const address=(Array.isArray(job?.jobLocation)?job.jobLocation[0]:job?.jobLocation)?.address;
  const addrValue=(v:any):string=>{
    if(typeof v==="string")return v;
    if(v&&typeof v==="object")return String(v.name||v.addressLocality||v.addressRegion||v.addressCountry||"");
    return "";
  };
  const location=address&&typeof address==="object"?
    [address.addressLocality,address.addressRegion,address.addressCountry]
     .map(addrValue).filter(Boolean).join(", "):addrValue(address);
  // Prefer schema.org/JobPosting. Some career sites instead show
  // an explicit "Job Posting Date" label in visible page text.
  const visible=html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi," ")
    .replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi," ")
    .replace(/<[^>]+>/g," ").replace(/&nbsp;|&#160;/gi," ")
    .replace(/\s+/g," ");
  const explicitDate=visible.match(/\bJob Posting Date\s*[:：]?\s*(\d{1,2}[-\/.]\d{1,2}[-\/.]20\d{2})\b/i);
  const dateMDY=(value:string)=>{
    const match=value.match(/^(\d{1,2})[-\/.](\d{1,2})[-\/.](20\d{2})$/);
    if(!match)return "";
    const month=Number(match[1]),day=Number(match[2]),year=Number(match[3]);
    const valid=new Date(Date.UTC(year,month-1,day));
    if(valid.getUTCFullYear()!==year||valid.getUTCMonth()+1!==month||valid.getUTCDate()!==day)return "";
    return year+"-"+String(month).padStart(2,"0")+"-"+String(day).padStart(2,"0");
  };
  const dateFromLabel=explicitDate?dateMDY(explicitDate[1]):"";
  const netflixMBA=/\/careers\/job\/790319427586(?:[-/?]|$)/.test(url);
  // Specific verified Netflix listing: the full description says applications
  // close December 6, 2026 at 11:59 PM PST. Never use generic schema
  // validThrough for this job (it has returned a wrong May 2027 value).
  return {...empty(url),
    company:clean(job?.hiringOrganization?.name||meta("og:site_name"),120),
    title:clean(job?.title||meta("og:title")),
    location:clean(location),
    category:clean(job?.occupationalCategory,120),
    job_type:/intern(ship)?/i.test(job?.title||"")?"Internship":"Full-time / Other",
    posted_date:netflixMBA?dateFromLabel:
      (/^\d{4}-\d{2}-\d{2}/.test(job?.datePosted||"")?String(job.datePosted).slice(0,10):dateFromLabel),
    deadline:netflixMBA?"2026-12-06":
      (/^\d{4}-\d{2}-\d{2}/.test(job?.validThrough||"")?String(job.validThrough).slice(0,10):"")
  };
}
// Conservative text parsing; do not fabricate information missing from the posting.
// Typical LinkedIn copy: "Job title\nCompany · Location\n... About the job ..."
function fromText(input: string,url: string) {
  const lines=input.replace(/\r/g,"").split("\n").map(x=>clean(x,300)).filter(Boolean);
  const result=empty(url);
  const ignore=/^(?:about the job|about the role|job description|overview|responsibilities|qualifications|benefits|apply|save|share|promoted|show more|see more|company logo|repost|follow)$/i;
  const candidates=lines.slice(0,35).filter(x=>!ignore.test(x));
  const val=(label:RegExp)=>lines.find(x=>label.test(x))?.replace(label,"").trim()||"";
  const explicitCompany=val(/^(?:company|employer|organization)\s*:\s*/i);
  const explicitTitle=val(/^(?:job title|position|role|title)\s*:\s*/i);
  const explicitLocation=val(/^(?:job location|location|work location)\s*:\s*/i);
  const maybeTitle=candidates.find(x=>x.length>=4&&x.length<=120&&!/^(?:remote|hybrid|on-site|full-time|part-time|internship|contract|United States|United Kingdom)$/i.test(x)&&!/^\d+\s*(?:applicants|connections|followers)/i.test(x))||"";
  result.title=clean(explicitTitle||maybeTitle);
  const titleIdx=lines.indexOf(maybeTitle);
  const second=lines.slice(Math.max(0,titleIdx+1),Math.max(0,titleIdx+5));
  const adjacent=second.find(x=>x.includes(" · ")||x.includes(" | "))||"";
  const pieces=adjacent.split(/\s+[·|]\s+/).filter(Boolean);
  result.company=clean(explicitCompany||(pieces.length>=2?pieces[0]:""),120);
  const geo=/(?:\bremote\b|\bhybrid\b|\bon-site\b|,\s*(?:CA|NY|MA|TX|WA|FL|IL|GA|CO|NJ|CT|PA|VA|NC)\b|\b(?:United States|United Kingdom|Canada|Korea|California|London|Boston|New York|Los Angeles|San Francisco|Seoul)\b)/i;
  result.location=clean(explicitLocation||(pieces.length>=2?pieces.slice(1).find(x=>geo.test(x)):"")||second.find(x=>geo.test(x))||"");
  if(/(?:\bintern\b|\binternship\b|\bMBA intern\b)/i.test(result.title))result.job_type="Internship";
  const posted=val(/^(?:date posted|posted on|posting date|posted date)\s*:\s*/i);
  const deadline=val(/^(?:application deadline|apply by|deadline)\s*:\s*/i);
  const date=(v:string)=>/^\d{4}-\d{2}-\d{2}$/.test(v)?v:"";
  result.posted_date=date(posted);
  result.deadline=date(deadline);
  return result;
}
async function verifyCaptcha(token:unknown,ip:string) {
  const secret=Deno.env.get("TURNSTILE_SECRET_KEY");
  if(!secret||typeof token!=="string"||!token)return false;
  const body=new FormData();body.set("secret",secret);body.set("response",token);
  if(ip)body.set("remoteip",ip);
  const response=await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify",{method:"POST",body});
  return response.ok && (await response.json()).success===true;
}
function supabase(){
  const u=Deno.env.get("SUPABASE_URL"),k=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if(!u||!k)throw Error("Database environment variables missing");
  return createClient(u,k,{auth:{persistSession:false}});
}
Deno.serve(async req=>{
 const origin=req.headers.get("Origin")||"";
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers:cors(origin)});
 if(origin && !origins.has(origin))return answer({error:"Origin not permitted"},origin,403);
 if(req.method!=="POST")return answer({error:"Method not allowed"},origin,405);
 let body:any;
 try{body=await req.json();}catch{return answer({error:"Invalid request"},origin,400);}
 try {
   if(body.action==="config")return answer({enabled:!!Deno.env.get("TURNSTILE_SECRET_KEY"),sitekey:Deno.env.get("TURNSTILE_SITE_KEY")||""},origin);
   if(body.action==="list"){
     const {data,error}=await supabase().from("manual_jobs").select("id,company,title,location,category,industry,job_type,posted_date,deadline,apply_url,created_at").order("created_at",{ascending:false}).limit(500);
     if(error)throw error;
     return answer({jobs:(data||[]).map(x=>({...x,id:"manual-"+x.id,manual:true,source:"Manual",visa_sponsorship:"Not specified",updated_date:x.created_at}))},origin);
   }
   if(body.action==="hidden-auto-list"){
     const {data,error}=await supabase().from("hidden_auto_jobs")
       .select("job_id,apply_url,company,title,hidden_at").order("hidden_at",{ascending:false}).limit(5000);
     if(error)throw error;
     return answer({hidden:data||[]},origin);
   }
   // Batch management shares the same server-side admin token as single deletion.
   // A maximum of 100 postings per request limits accidental bulk modifications.
   if(body.action==="bulk-hide-auto"||body.action==="bulk-delete-manual"){
     const secret=Deno.env.get("EMS_ADMIN_DELETE_TOKEN")||"";
     const token=typeof body.adminToken==="string"?body.adminToken:"";
     if(secret.length<32)return answer({error:"Admin management is not configured."},origin,503);
     if(token.length<32||token.length>512)return answer({error:"Invalid administrator credential."},origin,403);
     const digest=async (v:string)=>new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(v)));
     const a=await digest(secret),b=await digest(token);
     let mismatch=0;for(let i=0;i<a.length;i++)mismatch|=a[i]^b[i];
     if(mismatch!==0)return answer({error:"Invalid administrator credential."},origin,403);
     if(!Array.isArray(body.jobs)||body.jobs.length<1||body.jobs.length>100)
       return answer({error:"Select between 1 and 100 jobs per batch."},origin,400);
     if(body.action==="bulk-hide-auto"){
       const rows:any[]=[];
       const ids=new Set();
       for(const job of body.jobs){
         const id=typeof job?.id==="string"?job.id.trim():"";
         const url=safeURL(job?.apply_url);
         if(!id||id.length>400||!/^[-a-zA-Z0-9_:.]+$/.test(id)||!url||ids.has(id))
           return answer({error:"Invalid or duplicate automatic job in selection."},origin,400);
         ids.add(id);
         rows.push({job_id:id,apply_url:url,company:clean(job.company,120),title:clean(job.title,180)});
       }
       const {error}=await supabase().from("hidden_auto_jobs").upsert(rows,{onConflict:"job_id"});
       if(error)throw error;
       return answer({success:true,affected:rows.length},origin);
     }
     const ids:string[]=body.jobs.map((j:any)=>typeof j?.id==="string"?j.id:"");
     const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
     if(new Set(ids).size!==ids.length||ids.some(id=>!uuid.test(id)))
       return answer({error:"Invalid or duplicate manual job ID."},origin,400);
     const {data,error}=await supabase().from("manual_jobs").delete().in("id",ids).select("id");
     if(error)throw error;
     return answer({success:true,affected:data?.length||0},origin);
   }
   // Admin-only removal. The long random token is stored in Supabase
   // Edge Function Secrets, never in client JavaScript or GitHub.
   if(body.action==="hide-auto"||body.action==="unhide-auto"){
     const secret=Deno.env.get("EMS_ADMIN_DELETE_TOKEN")||"";
     const input=typeof body.adminToken==="string"?body.adminToken:"";
     if(secret.length<32)return answer({error:"Admin removal is not configured."},origin,503);
     if(input.length<32||input.length>512)return answer({error:"Invalid administrator credential."},origin,403);
     const hash=async(v:string)=>new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(v)));
     const a=await hash(secret),b=await hash(input);
     let mismatch=0;for(let k=0;k<a.length;k++)mismatch|=a[k]^b[k];
     if(mismatch)return answer({error:"Invalid administrator credential."},origin,403);
     const jobId=typeof body.jobId==="string"?body.jobId.trim():"";
     if(!jobId||jobId.length>400||!/^[-a-zA-Z0-9_:.]+$/.test(jobId))
       return answer({error:"Invalid auto job ID."},origin,400);
     if(body.action==="unhide-auto"){
       const {error}=await supabase().from("hidden_auto_jobs").delete().eq("job_id",jobId);
       if(error)throw error;
       return answer({success:true,action:"unhidden"},origin);
     }
     const applyURL=safeURL(body.apply_url);
     if(!applyURL)return answer({error:"Invalid automatic job URL."},origin,400);
     const company=clean(body.company,120),title=clean(body.title,180);
     const {error}=await supabase().from("hidden_auto_jobs")
       .upsert({job_id:jobId,apply_url:applyURL,company,title},{onConflict:"job_id"});
     if(error)throw error;
     return answer({success:true,action:"hidden"},origin);
   }
   if(body.action==="delete-manual"){
     const secret=Deno.env.get("EMS_ADMIN_DELETE_TOKEN")||"";
     if(secret.length<32)return answer({error:"Admin deletion is not configured."},origin,503);
     const input=typeof body.adminToken==="string"?body.adminToken:"";
     if(input.length<32||input.length>512)return answer({error:"Invalid administrator credential."},origin,403);
     const hash=async (value:string)=>new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(value)));
     const expected=await hash(secret),actual=await hash(input);
     let diff=0;
     for(let k=0;k<expected.length;k++)diff|=expected[k]^actual[k];
     if(diff!==0)return answer({error:"Invalid administrator credential."},origin,403);
     const id=typeof body.id==="string"?body.id:"";
     if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(id))
       return answer({error:"Invalid manual job ID."},origin,400);
     const {data,error}=await supabase().from("manual_jobs")
       .delete().eq("id",id).select("id");
     if(error)throw error;
     if(!data?.length)return answer({error:"Posting was not found."},origin,404);
     return answer({success:true,deleted:id},origin);
   }
   const url=safeURL(body.url);
   if(!url)return answer({error:"Please provide a valid public HTTPS job URL."},origin,400);
   if(body.action==="parse-text"){
     const text=String(body.description||"");
     if(text.trim().length<15||text.length>25000)return answer({error:"Paste 15 to 25,000 characters from the job posting."},origin,400);
     return answer({job:fromText(text,url),extracted:true,message:"Review the extracted fields. Missing details must be entered manually."},origin);
   }
   if(body.action==="preview"){
     const host=new URL(url).hostname;
     if(!boardHosts.some(d=>host===d||host.endsWith("."+d)))
       return answer({job:empty(url),extracted:false,message:"This website requires pasted job text or manual entry."},origin);
     try {
       const response=await fetch(url,{redirect:"error",signal:AbortSignal.timeout(8000),headers:{Accept:"text/html"}});
       if(!response.ok||!(response.headers.get("Content-Type")||"").includes("text/html")||
          Number(response.headers.get("content-length")||0)>450000)throw Error("Unavailable");
       return answer({job:fromHTML((await response.text()).slice(0,450000),url),extracted:true},origin);
     }catch{
       return answer({job:empty(url),extracted:false,message:"Unable to read this page. Paste the job description instead."},origin);
     }
   }
   if(body.action==="publish"){
     if(body.confirmed!==true)return answer({error:"Please review and confirm the job details."},origin,400);
     const company=clean(body.company,120),title=clean(body.title),location=clean(body.location),category=clean(body.category,120);
     if(!company||!title||!industries.has(body.industry)||
       !["Internship","Full-time / Other"].includes(body.job_type))return answer({error:"Complete the required job details."},origin,400);
     for(const f of ["posted_date","deadline"]){
       if(body[f]&&(!/^\d{4}-\d{2}-\d{2}$/.test(body[f])||Number.isNaN(Date.parse(body[f]))))
         return answer({error:"Invalid date."},origin,400);
     }
     if(!Deno.env.get("TURNSTILE_SECRET_KEY"))return answer({error:"Human verification not configured."},origin,503);
     if(!await verifyCaptcha(body.turnstileToken,req.headers.get("CF-Connecting-IP")||""))
       return answer({error:"Human verification failed."},origin,403);
     const {error}=await supabase().from("manual_jobs").insert({
       company,title,location,category,industry:body.industry,job_type:body.job_type,
       posted_date:body.posted_date||null,deadline:body.deadline||null,apply_url:url
     });
     if(error){if(error.code==="23505")return answer({error:"This job URL was already submitted."},origin,409);throw error;}
     return answer({success:true,message:"Job published."},origin,201);
   }
   return answer({error:"Unknown action"},origin,400);
 }catch(err){console.error(err);return answer({error:"Request failed."},origin,500);}
});
