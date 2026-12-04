// Best-effort URL metadata fallback. Never infer dates or visa status.
// The preview form always requires user review before publishing.
window.EMSExtractURL = function(raw) {
  let u;try{u=new URL(raw)}catch{return {url:raw}};
  const result={url:u.href,company:"",title:"",location:"",industry:"",category:"",
    job_type:"Full-time / Other",posted_date:"",deadline:""};
  const host=u.hostname.toLowerCase(),path=decodeURIComponent(u.pathname);
  if(host==="explore.jobs.netflix.net"){
    result.company="Netflix";result.industry="Film, TV & Streaming";
    const match=path.match(/\/careers\/job\/\d+-(.+)/i);
    if(match){
      let slug=match[1];
      const place=slug.match(/-(los-angeles|new-york|san-francisco|los-gatos|seattle|atlanta|remote)-(california|new-york|washington|georgia|united-states)(?:-united-states-of-america)?$/i);
      if(place){
        const names={"los-angeles":"Los Angeles","new-york":"New York","san-francisco":"San Francisco","los-gatos":"Los Gatos","seattle":"Seattle","atlanta":"Atlanta","remote":"Remote"};
        const areas={"california":"California","new-york":"New York","washington":"Washington","georgia":"Georgia","united-states":"United States"};
        result.location=[names[place[1].toLowerCase()],areas[place[2].toLowerCase()],place[2]==="united-states"?"":"United States"].filter(Boolean).join(", ");
        slug=slug.slice(0,place.index);
      }else{
        const full=slug.match(/-(los-angeles|new-york|san-francisco|los-gatos)-(california|new-york)-united-states-of-america$/);
        if(full){result.location=(full[1].replace(/-/g," ") + ", " + full[2].replace(/-/g," ") + ", United States").replace(/\b\w/g,c=>c.toUpperCase());slug=slug.slice(0,full.index)}
      }
      result.title=slug.replace(/-/g," ").replace(/\b\w/g,c=>c.toUpperCase())
       .replace(/\bMba\b/g,"MBA").replace(/\bFp&A\b/g,"FP&A");
    }
    result.job_type=/\b(intern|internship)\b/i.test(result.title)?"Internship":"Full-time / Other";
  }
  return result;
};