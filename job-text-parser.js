// EMS Careers: browser-side, best-effort parser for copied job descriptions.
// No external calls, accounts, keys or data sharing. Review extracted fields before publishing.
window.EMSExtractText = function parseJobText(source,url){
  const clean=x=>String(x??"").replace(/\s+/g," ").trim();
  const lines=String(source||"").replace(/\r/g,"").split("\n").map(clean).filter(Boolean);
  const head=lines.slice(0,50);
  const noise=/^(?:jobs|linkedin|see more|see less|about the job|about the role|job description|overview|responsibilities|qualifications|benefits|apply|save|share|follow|promoted|repost|show more|job details|meet the hiring team|people you can reach out to|your profile matches|job match|actively reviewing applicants|apply now|easy apply|company logo|view profile|hiring)$/i;
  const metric=/^(?:\d[\d,.]*\s*(?:applicants?|connections?|followers?|employees?|views?|minutes?|hours?|days?|weeks?)|posted \d+|\d+ people clicked)\b/i;
  const mode=/^(?:on-?site|hybrid|remote|full-?time|part-?time|contract|temporary|internship|entry level|mid-senior level|associate|director|executive|volunteer)$/i;
  const geo=/\b(?:United States|United Kingdom|Canada|South Korea|Korea|Japan|Singapore|India|Germany|France|Australia|Ireland|Netherlands|California|Massachusetts|New York|Texas|Washington|Boston|Los Angeles|San Francisco|Chicago|Seattle|Atlanta|London|Seoul|Tokyo|Paris|Remote|Hybrid)\b|,\s*(?:CA|NY|MA|WA|TX|GA|IL|NJ|FL|CO|DC|VA|PA|CT|NC)\b/i;
  const labeled=(regex,scope=lines)=>{
    for(let i=0;i<scope.length;i++){const m=scope[i].match(regex);if(m)return clean(m[1]||(scope[i+1]||""))}
    return "";
  };
  const date=s=>{const m=String(s).match(/\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b/);return m?m[1]+"-"+m[2].padStart(2,"0")+"-"+m[3].padStart(2,"0"):""};
  const result={url,company:"",title:"",location:"",industry:"",category:"",job_type:"Full-time / Other",posted_date:"",deadline:""};
  const explicitTitle=labeled(/^(?:job title|position title|job position|position|title)\s*[:：-]\s*(.*)$/i,head);
  const explicitCompany=labeled(/^(?:company|employer|organization)\s*[:：-]\s*(.*)$/i,head);
  const explicitLocation=labeled(/^(?:job location|work location|location)\s*[:：-]\s*(.*)$/i,head);
  const combined=head.find(x=>/[·•|]/.test(x)&&geo.test(x)&&!metric.test(x))||"";
  const pieces=combined.split(/\s+[·•|]\s+/).map(clean).filter(Boolean);
  const adjacentLocation=pieces.length>1?(geo.test(pieces[0])?pieces[0]:pieces.slice(1).find(x=>geo.test(x))||""):"";
  let title=explicitTitle;
  if(!title && combined){const ix=head.indexOf(combined),prior=head.slice(Math.max(0,ix-3),ix).filter(x=>x.length>4&&x.length<=140&&!noise.test(x)&&!metric.test(x)&&!mode.test(x));title=prior.at(-1)||""}
  const acceptable=head.filter(x=>x.length>4&&x.length<140&&!noise.test(x)&&!metric.test(x)&&!mode.test(x)&&!/^https?:\/\//i.test(x));
  if(!title)title=acceptable.find(x=>/\b(?:intern(?:ship)?|MBA|strategy|finance|marketing|operations|product|manager|analyst|director|consultant|growth|business|partnership|associate|research|coordinator|specialist|producer|editor|program)\b/i.test(x))||acceptable[0]||"";
  if(/^we (?:are|\u0027re|seek|look)|^our (?:team|company)|^you (?:will|are)|[.!?].*\b(?:will|can|is)\b/i.test(title)||title.split(/\s+/).length>16)title="";
  result.title=title;
  result.company=explicitCompany||(pieces.length>1&&pieces[0].length<100&&!geo.test(pieces[0])?pieces[0]:"");
  if(!result.company){const ix=head.indexOf(title);const before=ix>0?head[ix-1]:"";const possibleBefore=before&&before.length<90&&!noise.test(before)&&!metric.test(before)&&!mode.test(before)&&!geo.test(before);result.company=possibleBefore?before:(head.slice(Math.max(0,ix+1),Math.max(0,ix+7)).find(x=>x.length>1&&x.length<90&&!geo.test(x)&&!noise.test(x)&&!metric.test(x)&&!mode.test(x)&&x!==title&&!x.includes(" · ")&&!/^\d/.test(x))||"") }
  result.location=explicitLocation||adjacentLocation||head.find(x=>x.length<135&&geo.test(x)&&!metric.test(x)&&x!==combined)||"";
  if(/\b(?:intern|internship|summer associate)\b/i.test(title))result.job_type="Internship";
  result.posted_date=date(labeled(/^(?:posting date|date posted|posted on|posted date)\s*[:：-]\s*(.*)$/i));
  result.deadline=date(labeled(/^(?:application deadline|closing date|apply by|deadline)\s*[:：-]\s*(.*)$/i));
  for(const key of ["title","company","location"])result[key]=clean(result[key]).slice(0,key==="company"?120:180);
  return result;
};
