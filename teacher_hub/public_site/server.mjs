// Only public school metadata reaches this Worker. No general URL forwarding or document input.
const EXPOSE = ("ATPT_OFCDC_SC_CODE SD_SCHUL_CODE SCHUL_KND_SC_NM SCHUL_NM ORG_RDNMA AY GRADE CLASS_NM DDDEP_NM DGHT_CRSE_SC_NM EVENT_NM EVENT_CNTNT SBTR_DD_SC_NM AA_YMD ONE_GRADE_EVENT_YN TW_GRADE_EVENT_YN THREE_GRADE_EVENT_YN FR_GRADE_EVENT_YN FIV_GRADE_EVENT_YN SIX_GRADE_EVENT_YN LOAD_DTM ALL_TI_YMD ITRT_CNTNT CLRM_NM PERIO MLSV_YMD MMEAL_SC_CODE MMEAL_SC_NM DDISH_NM").split(" ");
const TIMES = ["elsTimetable","misTimetable","hisTimetable"];
const services = new Set(["schoolInfo","classInfo","SchoolSchedule","mealServiceDietInfo",...TIMES]);
const schools = new Set(["초등학교","중학교","고등학교","방송통신중학교","방송통신고등학교"]);
const usage = new Map(), memo = new Map();
function validDate(day){
  if(!/^(19|20|21)\d{6}$/.test(day))return NaN;
  const ms=Date.parse(day.slice(0,4)+"-"+day.slice(4,6)+"-"+day.slice(6));
  return Number.isFinite(ms)&&new Date(ms).toISOString().slice(0,10).replaceAll("-","")===day?ms:NaN;
}
export function validated(name,params){
  if(!services.has(name))return null;
  const query=Object.fromEntries(params);
  if(!/^(?:[1-9]|[1-3][0-9]|40)$/.test(query.page))return null;
  const keys=["page"];
  if(name==="schoolInfo"){
    keys.push("SCHUL_KND_SC_NM");
    if(!schools.has(query.SCHUL_KND_SC_NM)||+query.page>10)return null;
  }else{
    keys.push("ATPT_OFCDC_SC_CODE","SD_SCHUL_CODE");
    if(!/^[BCDEFGHIJKMNPQRST]10$/.test(query.ATPT_OFCDC_SC_CODE)||!/^[A-Za-z0-9]{7}$/.test(query.SD_SCHUL_CODE))return null;
    if(name==="classInfo"||TIMES.includes(name)){
      keys.push("GRADE");
      if(!/^[1-6]$/.test(query.GRADE))return null;
    }
    if(name==="classInfo"){
      keys.push("AY");
      if(!/^(19|20|21)\d\d$/.test(query.AY))return null;
    }else{
      const prefix=TIMES.includes(name)?"TI":name==="SchoolSchedule"?"AA":"MLSV";
      const start=prefix+"_FROM_YMD",end=prefix+"_TO_YMD";
      keys.push(start,end);
      const days=(validDate(query[end])-validDate(query[start]))/86400000;
      if(!(days>=0&&days<=30))return null;
    }
  }
  if(keys.length!==params.size||!keys.every(k=>params.has(k)))return null;
  const out=new URLSearchParams();
  for(const k of keys)out.set(k==="page"?"pIndex":k,query[k]);
  out.set("pSize","1000");
  out.set("Type","json");
  return out;
}
function limit(map,max){
  while(map.size>max)map.delete(map.keys().next().value);
}
function permitted(ip){
  const now=Date.now();
  const record=usage.get(ip);
  if(!record||now>=record.until)usage.set(ip,{until:now+60000,n:1});
  else if(++record.n>90)return false;
  limit(usage,2000);
  return true;
}
async function read(name,params,key){
  params.set("KEY",key);
  const upstream=await fetch("https://open.neis.go.kr/hub/"+name+"?"+params,{
    // NEIS selects JSON via Type=json and can reject an application/json Accept header.
    redirect:"error", signal:AbortSignal.timeout(14000), headers:{Accept:"*/*"}
  });
  if(!upstream.ok)throw Error();
  const obj=await upstream.json();
  if(obj.RESULT?.CODE==="INFO-200")return {rows:[],total:0};
  const rows=obj[name]?.find(b=>b.row)?.row;
  const total=Number(obj[name]?.find(b=>b.head)?.head.find(b=>"list_total_count" in b)?.list_total_count);
  if(!Number.isInteger(total)||total<0||total>40000||!Array.isArray(rows)||rows.length>1000)throw Error();
  const result={total,rows:rows.map(row=>Object.fromEntries(EXPOSE.filter(k=>Object.hasOwn(row,k)).map(k=>[k,row[k]])))};
  if(JSON.stringify(result).includes(key))throw Error();
  return result;
}
async function schoolData(request,env,url){
  const name=url.pathname.slice("/api/neis/".length);
  const params=validated(name,url.searchParams);
  if(!params)return Response.json({error:"query"},{status:400});
  if(!env.NEIS_API_KEY)return Response.json({error:"unavailable"},{status:503});
  const cacheKey=name+"?"+params;
  const cache=memo.get(cacheKey);
  if(cache&&cache.end>Date.now())return Response.json(cache.result);
  if(!permitted(request.headers.get("CF-Connecting-IP")||"shared"))return Response.json({error:"busy"},{status:429});
  try{
    const result=await read(name,params,env.NEIS_API_KEY);
    memo.set(cacheKey,{end:Date.now()+(name==="schoolInfo"?3600000:60000),result});
    limit(memo,32);
    return Response.json(result);
  }catch{return Response.json({error:"upstream"},{status:502})}
}
export default {
  async fetch(request,env){
    const url=new URL(request.url);
    if(!["GET","HEAD"].includes(request.method))return new Response(null,{status:405});
    if(url.pathname==="/api/info")return Response.json({available:{neis:!!env.NEIS_API_KEY}});
    if(url.pathname.startsWith("/api/neis/")){
      if(request.headers.get("Sec-Fetch-Site")==="cross-site")return new Response(null,{status:403});
      return schoolData(request,env,url);
    }
    if(url.pathname==="/")return new Response(__HUB_PAGE__,{headers:{
      "Content-Type":"text/html; charset=utf-8","Cache-Control":"no-cache",
      "Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; worker-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
      "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"
    }});
    if(env.ASSETS)return env.ASSETS.fetch(request);
    return new Response("Not found",{status:404});
  }
};
