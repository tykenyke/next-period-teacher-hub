"use strict";
// Match the Python bridge's paginated queries. Keep a single batch only
// for the current explicit school lookup. Do not send teacher-entered text.
const batch=new Map();
const endpoint=(name,params,page)=>{
  const query=new URLSearchParams({...params,page});
  query.sort();
  return "/api/neis/"+name+"?"+query;
};
async function prepareSchool(c){
  const kind={elementary:"elsTimetable",middle:"misTimetable",high:"hisTimetable"}[c.level];
  if(!kind||c.mode!=="neis"||!/^([A-Z]10)-[A-Za-z0-9]{7}$/.test(c.school_id))return;
  const [office,school]=c.school_id.split("-");
  const base={ATPT_OFCDC_SC_CODE:office,SD_SCHUL_CODE:school};
  const from=Date.parse(c.start),to=Date.parse(c.end),day=86400000;
  if(!Number.isFinite(from)||!Number.isFinite(to)||to<from||to-from>=366*day)return;
  const stamp=ms=>new Date(ms).toISOString().slice(0,10).replaceAll("-","");
  const year=Number(stamp(from).slice(0,4))-Number(stamp(from).slice(4,6)<"03");
  const jobs=[endpoint("classInfo",{...base,AY:year,GRADE:c.grade},1)];
  if(year!==Number(stamp(to).slice(0,4))-Number(stamp(to).slice(4,6)<"03"))return;
  for(let start=from;start<=to;start+=31*day){
    const a=stamp(start),b=stamp(Math.min(start+30*day,to));
    jobs.push(endpoint("SchoolSchedule",{...base,AA_FROM_YMD:a,AA_TO_YMD:b},1),
      endpoint(kind,{...base,GRADE:c.grade,TI_FROM_YMD:a,TI_TO_YMD:b},1));
    if(c.include_meals)jobs.push(endpoint("mealServiceDietInfo",{...base,MLSV_FROM_YMD:a,MLSV_TO_YMD:b},1));
  }
  async function loadPage(url){
    try{
      const r=await fetch(url,{cache:"no-store",signal:AbortSignal.timeout(18000)});
      const body=await r.text();
      const data=JSON.parse(body);
      if(r.ok&&Array.isArray(data.rows)&&Number.isInteger(data.total)){
        batch.set(url,body);
        if(data.total>1000&&data.total<=40000&&url.endsWith("page=1")){
          for(let page=2;page<=Math.ceil(data.total/1000);page++)jobs.push(url.replace(/page=1$/,"page="+page));
        }
      }else batch.set(url,data.error?body:'{"error":"network"}');
    }catch{batch.set(url,'{"error":"network"}')}
  }
  // Bound fan-out for long periods and paginate independently per school resource.
  await Promise.all(Array.from({length:4},async()=>{
    while(jobs.length)await loadPage(jobs.shift());
  }));
}
// Sync requests here run in a dedicated worker, never on the UI thread.
self.publicSchoolPage = (name, params, page) => {
  const url=endpoint(name,JSON.parse(params),page);
  if(batch.has(url))return batch.get(url);
  const request = new XMLHttpRequest();
  try {
    request.open("GET", url, false);
    request.send();
    return request.responseText.startsWith("{") ? request.responseText : '{"error":"api"}';
  } catch { return ""; }
};
self.publicDraft = body => {
  try {
    const request = new XMLHttpRequest();
    request.open("POST", "/api/draft", false);
    request.setRequestHeader("Content-Type","application/json");
    request.setRequestHeader("X-Teacher-Client","public");
    request.send(body);
    if (request.status===401 || request.status===403) return '{"error":"unavailable"}';
    if (!request.responseText.startsWith("{")) return '{"error":"error"}';
    return request.responseText;
  } catch { return '{"error":"error"}'; }
};

async function start(){
  const base = new URL("/runtime/", self.location.href).href;
  importScripts(base+"pyodide.js");
  const source = fetch("/hub.zip").then(async r=>{
    if(!r.ok)throw Error("Missing application bundle");
    return r.arrayBuffer();
  });
  const py = await loadPyodide({indexURL:base, packages:["pydantic"]});
  py.unpackArchive(await source, "zip");
  py.runPython("from bridge import respond");
  return {py, respond:py.globals.get("respond")};
}
const engine = start();
let queue = Promise.resolve();
self.onmessage = event => {
  queue = queue.then(async ()=>{
    const {id,url,payload}=event.data;
    try{
      const {py,respond}=await engine;
      if((url==="context?fresh=true"||url==="context")&&payload.mode==="neis")await prepareSchool(payload);
      if (url==="pdf") await py.loadPackage("pymupdf");
      const input=url==="pdf"?new Uint8Array(await payload.arrayBuffer()):JSON.stringify(payload??{});
      const result=JSON.parse(respond(url,input));
      self.postMessage({id,...result});
    } catch(error){
      console.error("교사 도구 처리 오류",error.name);
      self.postMessage({id,error:url==="pdf"?"PDF를 읽지 못했습니다. 문장을 복사해 직접 입력해 주세요.":"자료를 불러오지 못했습니다. 인터넷 연결을 확인한 후 다시 시도하세요.",reset:true});
    }finally{batch.clear()}
  });
};
