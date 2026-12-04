// Shared category rules mirror the existing EMS Careers job board.
window.EMSClassification = (() => {
 const categories=[
 ['Strategy & Corporate Development',/strategy|strategic|corporate development|m&a|mergers|acquisition/i],
 ['Finance & Accounting',/finance|financial|accounting|treasury|fp&a|tax|audit|controller|investor relations/i],
 ['Product Management',/product manager|product management|product lead|product strategy/i],
 ['Marketing & Growth',/marketing|growth|brand|performance marketing|acquisition marketing|crm|lifecycle/i],
 ['Sales & Partnerships',/sales|partnership|business development|account executive|account management|sponsorship/i],
 ['Business Operations',/operations|bizops|business ops|chief of staff|program management|process improvement/i],
 ['Analytics & Insights',/analytics|analyst|insights|business intelligence|data science|research|forecast/i],
 ['Content & Programming',/content|programming|editorial|production|creative|studio|licensing/i],
 ['Media & Advertising',/advertis|ad sales|media planning|media buying|publisher|monetization/i],
 ['People & Talent',/human resources|people|talent|recruit|compensation|learning and development/i],
 ['Legal & Policy',/legal|counsel|compliance|policy|government affairs|privacy/i],
 ['Technology & Engineering',/engineer|developer|software|security|technical|infrastructure|it support/i],
 ['Design & User Experience',/design|ux|user experience|visual|art director/i],
 ['Other Business Roles',/.*/]
 ];
 const industries=['Sports & Sports Tech','Gaming & Esports','Film, TV & Streaming','Music & Audio','Live Entertainment & Events','Media, Publishing & Advertising','Social & Creator Platforms','Other Entertainment & Technology'];
 let companies=[];
 async function initialize(){
  try{
   const response=await fetch('./company_catalog.json',{cache:'no-store'});
   if(!response.ok)throw Error('Company directory unavailable');
   companies=(await response.json()).companies||[];
  }catch(err){console.warn('Company directory unavailable for auto-classification',err);}
 }
 const norm=s=>String(s||'').toLowerCase().replace(/&/g,'and').replace(/[^a-z0-9]/g,'');
 function industry(company){
  const name=norm(company);
  const hit=companies.find(c=>norm(c.name)===name);
  if(hit&&industries.includes(hit.industry))return hit.industry;
  const aliases={netflix:'Film, TV & Streaming',disney:'Film, TV & Streaming',
   nbcuniversal:'Film, TV & Streaming',spotify:'Music & Audio',
   riotgames:'Gaming & Esports',roblox:'Gaming & Esports',
   fanduel:'Sports & Sports Tech',thetradedesk:'Media, Publishing & Advertising'};
  return aliases[name]||'';
 }
 function role(title,category=''){
  const t=String(title||''),old=String(category||'');
  for(const [label,re] of categories.slice(0,-1))if(re.test(t))return label;
  for(const [label,re] of categories.slice(0,-1))if(re.test(old))return label;
  return 'Other Business Roles';
 }
 return {initialize,industry,role,categories:categories.map(x=>x[0]),industries};
})();
