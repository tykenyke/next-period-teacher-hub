// Public NEIS queries and owner-only drafts. Neither route accepts an upstream URL.
const EXPOSE = ("ATPT_OFCDC_SC_CODE SD_SCHUL_CODE SCHUL_KND_SC_NM SCHUL_NM ORG_RDNMA AY SEM GRADE CLASS_NM DDDEP_NM DGHT_CRSE_SC_NM EVENT_NM EVENT_CNTNT SBTR_DD_SC_NM AA_YMD ONE_GRADE_EVENT_YN TW_GRADE_EVENT_YN THREE_GRADE_EVENT_YN FR_GRADE_EVENT_YN FIV_GRADE_EVENT_YN SIX_GRADE_EVENT_YN LOAD_DTM ALL_TI_YMD ITRT_CNTNT CLRM_NM PERIO MLSV_YMD MMEAL_SC_CODE MMEAL_SC_NM DDISH_NM").split(" ");
const TIMES = ["elsTimetable","misTimetable","hisTimetable"];
const services = new Set(["schoolInfo","classInfo","SchoolSchedule","mealServiceDietInfo",...TIMES]);
const schools = new Set(["초등학교","중학교","고등학교","방송통신중학교","방송통신고등학교"]);
const usage = new Map();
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
// Keep credentials, upstream messages and request URLs out of error responses.
class SchoolError extends Error {
  constructor(code,stage=code){super(code);this.stage=stage}
}
async function read(name,params,key,timeout){
  const query=new URLSearchParams({KEY:key,Type:"json",pIndex:params.get("pIndex"),pSize:params.get("pSize")});
  for(const [k,v] of params)query.set(k,v);
  let obj,stage="connect";
  const signal=AbortSignal.timeout(timeout);
  try{
    const upstream=await fetch("https://open.neis.go.kr/hub/"+name+"?"+query,{
      // NEIS selects JSON via Type=json and can reject an application/json Accept header.
      redirect:"error", signal, cache:"no-store", headers:{Accept:"*/*"}
    });
    if(!upstream.ok){
      const status=upstream.status;
      throw new SchoolError(status===429?"busy":status>=500||status===408?"upstream":"api","http"+status);
    }
    stage="body";
    obj=await upstream.json();
  }catch(err){
    if(err instanceof SchoolError)throw err;
    throw new SchoolError("upstream",signal.aborted?stage+"-timeout":err instanceof SyntaxError?"non-json":stage);
  }
  const code=obj?.RESULT?.CODE;
  if(code==="INFO-200")return {rows:[],total:0};
  if(code)throw new SchoolError(code==="ERROR-335"?"busy":"api");
  const rows=obj[name]?.find(b=>b.row)?.row;
  const total=Number(obj[name]?.find(b=>b.head)?.head.find(b=>"list_total_count" in b)?.list_total_count);
  if(!Number.isInteger(total)||total<0||total>40000||!Array.isArray(rows)||rows.length>1000)throw Error();
  return filteredPage(total,rows,key);
}
function filteredPage(total,rows,key){
  if(!Number.isInteger(total)||total<0||total>40000||!Array.isArray(rows)||rows.length>1000||rows.length>total)throw new SchoolError("format");
  const result={total,rows:rows.map(row=>Object.fromEntries(EXPOSE.filter(k=>Object.hasOwn(row,k)).map(k=>[k,row[k]])))};
  if(JSON.stringify(result).includes(key))throw Error();
  return result;
}
async function readWithRetry(name,params,key,attempts){
  // Retry transient failures on all resources within the original 14s budget.
  const waits=attempts.length?[2700,3200]:[4000,4500,5000];
  for(const [index,timeout] of waits.entries()){
    const start=Date.now();
    try{
      const result=await read(name,params,key,timeout);
      attempts.push("ok;dur="+(Date.now()-start));
      return result;
    }
    catch(err){
      attempts.push((err instanceof SchoolError?err.stage:"format")+";dur="+(Date.now()-start));
      if(!(err instanceof SchoolError)||err.message!=="upstream"||index===waits.length-1)throw err;
      await new Promise(resolve=>setTimeout(resolve,150*(index+1)));
    }
  }
}
async function schoolData(request,env,url){
  const name=url.pathname.slice("/api/neis/".length);
  const params=validated(name,url.searchParams);
  if(!params)return Response.json({error:"query"},{status:400});
  if(!env.NEIS_API_KEY)return Response.json({error:"unavailable"},{status:503});
  if(!permitted(request.headers.get("CF-Connecting-IP")||"shared"))return Response.json({error:"busy"},{status:429});
  const attempts=[];
  const headers=()=>({"Cache-Control":"private, no-store","Server-Timing":attempts.join(", ")});
  try{
    let result;
    if(env.DB&&env.NEIS_LINK_TOKEN){
      const start=Date.now();
      const reply=await viaLink(env.DB,name,params).catch(()=>null);
      if(reply?.error==="busy")throw new SchoolError("busy");
      if(reply&&!reply.error){
        result=filteredPage(reply.total,reply.rows,env.NEIS_API_KEY);
        attempts.push("link;dur="+(Date.now()-start));
      }else if(Date.now()-start>1500)attempts.push("link-unavailable;dur="+(Date.now()-start));
    }
    if(!result)result=await readWithRetry(name,params,env.NEIS_API_KEY,attempts);
    return Response.json(result,{headers:{...headers(),"X-NEIS-Source":"live","X-NEIS-Fetched":new Date().toISOString()}});
  }catch(err){
    const error=err instanceof SchoolError?err.message:"format";
    return Response.json({error},{status:error==="busy"?429:502,headers:headers()});
  }
}
const jobsConfig = __AI_CONTRACT__;
const model = jobsConfig.model;
const json = (body,status=200)=> Response.json(body,{status,headers:{"Cache-Control":"private, no-store"}});
const failure = (error,status)=>json({error},status);

// Only the platform's verified identity may authorize a paid request.
function access(request,env){
  const user=request.headers.get("oai-authenticated-user-id");
  const email=request.headers.get("oai-authenticated-user-email")?.trim().toLowerCase();
  if(!user||!email)return "signin";
  if(!env.AI_OWNER_EMAIL || email!==env.AI_OWNER_EMAIL.toLowerCase())return "denied";
  return env.OPENAI_API_KEY?"ready":"unavailable";
}
function draftOptions(input){
  if(!input || typeof input!=="object" || Object.keys(input).length!==3)return;
  const {service,level,context}=input;
  if(typeof level!=="string" || !Object.hasOwn(jobsConfig.rules,level) ||
     typeof service!=="string" || !Object.hasOwn(jobsConfig.jobs,service) ||
     !context || typeof context!=="object" || Array.isArray(context))return;
  const grade=context["학년"]??context["선택학년"];
  if(!Number.isInteger(grade)||grade<1||grade>(level==="elementary"?6:3))return;
  const count=context["전체 문제 수"];
  let max=service==="notice" || service==="concept"?4200:2200;
  if(service==="exam"||service==="worksheet"){
    const list=context[service==="exam"?"문항 계획":"문항별 난이도"];
    if(!Number.isInteger(count)||count<1||count>jobsConfig.batch||!Array.isArray(list)||list.length!==count)return;
    max=service==="exam"?2500+440*count:2200+230*count;
  }
  const job=jobsConfig.jobs[service];
  return {
    model,store:false,max_output_tokens:max,
    input:[{role:"system",content:jobsConfig.rules[level]+"\n"+job.prompt},
           {role:"user",content:"입력 자료\n"+JSON.stringify(context)}],
    text:{format:{name:service+"_draft",type:"json_schema",strict:true,schema:job.schema}}
  };
}
let inFlight=0;
async function draft(request,env,url){
  if(request.method!=="POST")return failure("method",405);
  const status=access(request,env);
  if(status!=="ready")return failure(status,status==="signin"?401:status==="denied"?403:503);
  if(request.headers.get("Origin")!==url.origin || request.headers.get("X-Teacher-Client")!=="public" ||
     request.headers.get("Sec-Fetch-Site")==="cross-site" ||
     request.headers.get("Content-Type")?.split(";")[0]!=="application/json")return failure("denied",403);
  const size=Number(request.headers.get("Content-Length"));
  if(!Number.isSafeInteger(size)||size<1||size>128000)return failure("input",413);
  let options;
  try{options=draftOptions(await request.json())}catch{return failure("input",400)}
  if(!options)return failure("input",400);
  if(inFlight>=3||!permitted("owner-ai"))return failure("quota",429);
  inFlight++;
  try{
    const r=await fetch("https://api.openai.com/v1/responses",{
      method:"POST",redirect:"error",signal:AbortSignal.timeout(90000),
      headers:{"Content-Type":"application/json",Authorization:"Bearer "+env.OPENAI_API_KEY},
      body:JSON.stringify(options)
    });
    if(r.status===429)return failure("quota",429);
    if(!r.ok)return failure([400,404].includes(r.status)?"model":r.status===401?"unavailable":"error",502);
    const result=await r.json();
    if(result.status!=="completed")return failure("incomplete",502);
    const text=result.output.filter(item=>item.type==="message").flatMap(item=>item.content)
      .filter(part=>part.type==="output_text").map(part=>part.text).join("");
    if(!text || text.includes(env.OPENAI_API_KEY))return failure("error",502);
    return json({text:JSON.stringify(JSON.parse(text))});
  }catch{return failure("error",502)}
  finally{inFlight--}
}
export default {
  async fetch(request,env){
    const url=new URL(request.url);
    if(url.pathname==="/api/school-link"){
      try{return await liveLink(request,env)}catch{return failure("link",503)}
    }
    if(url.pathname==="/api/draft")return draft(request,env,url);
    if(!["GET","HEAD"].includes(request.method))return new Response(null,{status:405});
    if(url.pathname==="/api/info")return json({available:{neis:!!env.NEIS_API_KEY},ai:access(request,env),model});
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
