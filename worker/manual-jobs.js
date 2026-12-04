// EMS Careers anonymous submission service: Cloudflare Worker + D1 + Turnstile.
// Deploy instructions in MANUAL_SUBMISSIONS_SETUP.md. Never put secrets in frontend code.
const allowedOrigin = 'https://haemin-hwang15.github.io';
const industries=['Sports & Sports Tech','Gaming & Esports','Film, TV & Streaming','Music & Audio','Live Entertainment & Events','Media, Publishing & Advertising','Social & Creator Platforms','Other Entertainment & Technology'];
const cors = {
  'Access-Control-Allow-Origin':allowedOrigin,
  'Access-Control-Allow-Methods':'GET,POST,OPTIONS',
  'Access-Control-Allow-Headers':'Content-Type',
  'Vary':'Origin'
};
function json(data,status=200){return new Response(JSON.stringify(data),{status,headers:{...cors,'Content-Type':'application/json;charset=utf-8','Cache-Control':'no-store'}})}
function error(message,status=400){return json({error:message},status)}
function safeJobURL(raw){
  try {
    const u=new URL(String(raw));
    if(u.protocol!=='https:'||u.username||u.password||u.port&&u.port!=='443')return null;
    const host=u.hostname.toLowerCase();
    if(!host.includes('.')||host.endsWith('.local')||host.endsWith('.internal')||host.endsWith('.localhost')||
      host==='localhost'||host.endsWith('.test')||host.endsWith('.example')||
      /^(?:\d{1,3}\.){3}\d{1,3}$/.test(host)||host.includes(':')||host.length>253)return null;
    u.hash='';return u.href;
  }catch{return null}
}
function textClean(s,max=250){return String(s||'').replace(/<[^>]*>/g,' ').replace(/\s+/g,' ').trim().slice(0,max)}
function unescapeHTML(s){
 return String(s||'').replace(/&amp;/g,'&').replace(/&quot;/g,'"').replace(/&#39;|&#x27;/gi,"'")
  .replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&#(\d+);/g,(_,d)=>String.fromCodePoint(Number(d)));
}
function jobSchemas(data){
 if(Array.isArray(data))return data.flatMap(jobSchemas);
 if(!data||typeof data!=='object')return [];
 const type=data['@type'];
 return [...(type==='JobPosting'||Array.isArray(type)&&type.includes('JobPosting')?[data]:[]),
   ...['@graph','mainEntity'].flatMap(k=>jobSchemas(data[k]))];
}
function extract(html,url){
 const scripts=[...html.matchAll(/<script\b[^>]*type\s*=\s*["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi)];
 let job=null;
 for(const match of scripts){try{const j=jobSchemas(JSON.parse(match[1]));if(j.length){job=j[0];break}}catch{}}
 const meta=(key)=>{const tags=[...html.matchAll(/<meta\b[^>]*>/gi)].map(x=>x[0]);for(const tag of tags){
  const attrs=Object.fromEntries([...tag.matchAll(/([-\w:]+)\s*=\s*(["'])(.*?)\2/g)].map(m=>[m[1].toLowerCase(),unescapeHTML(m[3])]));
  if(attrs.property===key||attrs.name===key)return attrs.content||'';
 }return ''};
 const titleMatch=html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
 const address=Array.isArray(job?.jobLocation)?job.jobLocation[0]?.address:job?.jobLocation?.address;
 const loc=typeof address==='object'?[address.addressLocality,address.addressRegion,address.addressCountry].filter(Boolean).join(', '):'';
 let company=job?.hiringOrganization?.name||meta('og:site_name')||'';
 if(!company&&new URL(url).hostname.includes('linkedin.com'))company='';
 return {
  company:textClean(company,120),
  title:textClean(job?.title||meta('og:title')||titleMatch?.[1]||'',180),
  location:textClean(loc||job?.jobLocation?.name||'',180),
  category:textClean(job?.occupationalCategory||'',120),
  job_type:/intern(?:ship)?/i.test(job?.title||'')?'Internship':'Full-time / Other',
  industry:'Film, TV & Streaming',
  posted_date:/^\d{4}-\d{2}-\d{2}/.test(job?.datePosted||'')?String(job.datePosted).slice(0,10):'',
  deadline:/^\d{4}-\d{2}-\d{2}/.test(job?.validThrough||'')?String(job.validThrough).slice(0,10):'',
  url
 };
}
async function verifyTurnstile(env,token,ip){
 if(!env.TURNSTILE_SECRET||!token)return false;
 const body=new FormData();body.set('secret',env.TURNSTILE_SECRET);body.set('response',token);
 if(ip)body.set('remoteip',ip);
 const r=await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify',{method:'POST',body});
 if(!r.ok)return false;return (await r.json()).success===true;
}
function validate(payload){
 const url=safeJobURL(payload.url);
 if(!url)return 'Please provide a public HTTPS job posting URL.';
 if(!textClean(payload.company,120)||!textClean(payload.title,180))return 'Company and job title are required.';
 if(String(payload.company).length>120||String(payload.title).length>180||
    String(payload.location||'').length>180||String(payload.category||'').length>120)return 'Field exceeds maximum length.';
 if(!['Internship','Full-time / Other'].includes(payload.job_type))return 'Invalid job type.';
 if(!industries.includes(payload.industry))return 'Please choose an industry.';
 for(const field of ['posted_date','deadline']){
  if(payload[field]&&(!/^\d{4}-\d{2}-\d{2}$/.test(payload[field])||Number.isNaN(Date.parse(payload[field]))))return 'Invalid date.';
 }
 return null;
}
export default {
 async fetch(request,env){
  if(request.method==='OPTIONS')return new Response(null,{status:204,headers:cors});
  if(request.headers.get('Origin')&&request.headers.get('Origin')!==allowedOrigin)return error('Origin not allowed',403);
  const route=new URL(request.url).pathname;
  try{
   if(request.method==='GET'&&route==='/config')return json({enabled:!!(env.DB&&env.TURNSTILE_SECRET),sitekey:env.TURNSTILE_SITE_KEY||''});
   if(request.method==='GET'&&route==='/jobs'){
    const {results}=await env.DB.prepare('SELECT id,company,title,location,category,job_type,industry,posted_date,deadline,apply_url,created_at FROM manual_jobs ORDER BY created_at DESC LIMIT 500').all();
    return json({jobs:results.map(x=>({...x,updated_date:x.created_at,visa_sponsorship:'Not specified',company_website:x.apply_url,source:'Manual',manual:true}))});
   }
   if(request.method==='POST'&&route==='/preview'){
    const payload=await request.json();const url=safeJobURL(payload.url);
    if(!url)return error('Please supply a public HTTPS URL.');
    try{
     const response=await fetch(url,{redirect:'error',headers:{'Accept':'text/html','User-Agent':'Mozilla/5.0 (compatible; EMSCareersJobPreview/1.0)'}});
     if(!response.ok||!(response.headers.get('content-type')||'').includes('text/html'))throw Error('Unavailable');
     if(Number(response.headers.get('content-length')||0)>450000)throw Error('Too large');
     const body=await response.text();
     return json({job:extract(body.slice(0,450000),url),extracted:true});
    }catch{
     return json({job:{url,company:'',title:'',location:'',category:'',job_type:'Full-time / Other',posted_date:'',deadline:''},extracted:false,message:'This page blocked automatic reading. Please complete the fields manually.'});
    }
   }
   if(request.method==='POST'&&route==='/jobs'){
    if(!env.DB||!env.TURNSTILE_SECRET)return error('Submissions not configured',503);
    const payload=await request.json();const problem=validate(payload);
    if(problem)return error(problem);
    if(payload.confirmed!==true)return error('Please review and confirm the posting.');
    const verified=await verifyTurnstile(env,payload.turnstileToken,request.headers.get('CF-Connecting-IP'));
    if(!verified)return error('Human verification failed. Please retry.',403);
    const url=safeJobURL(payload.url);
    // Unique URL prevents repeated submissions of the same posting.
    const id='manual-'+crypto.randomUUID();
    try{
     await env.DB.prepare('INSERT INTO manual_jobs (id, company, title, location, category, job_type, industry, posted_date, deadline, apply_url, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
      .bind(id,textClean(payload.company,120),textClean(payload.title,180),textClean(payload.location,180),textClean(payload.category,120),payload.job_type,payload.industry,payload.posted_date||null,payload.deadline||null,url,new Date().toISOString()).run();
    }catch(e){
     if(/unique/i.test(String(e.message)))return error('This job URL has already been submitted.',409);
     throw e;
    }
    return json({ok:true,id},201);
   }
   return error('Not found',404);
  }catch(e){console.error(e);return error('Server error. Please retry.',500)}
 }
};