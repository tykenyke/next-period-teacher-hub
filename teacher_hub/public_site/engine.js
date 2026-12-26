"use strict";
// Sync requests here run in a dedicated worker, never on the UI thread.
let personalKey = "";
self.publicSchoolPage = (name, params, page) => {
  const query = new URLSearchParams({...JSON.parse(params), page});
  const request = new XMLHttpRequest();
  try {
    request.open("GET", "/api/neis/" + name + "?" + query, false);
    request.send();
    return request.status === 200 ? request.responseText : '{"error":"api"}';
  } catch { return ""; }
};
self.publicDraft = body => {
  // The visitor's key goes directly to OpenAI. It never passes through the hosted server.
  if (!personalKey) return '{"error":"missing"}';
  try {
    const request = new XMLHttpRequest();
    request.open("POST", "https://api.openai.com/v1/responses", false);
    request.setRequestHeader("Content-Type","application/json");
    request.setRequestHeader("Authorization","Bearer " + personalKey);
    request.send(body);
    if (request.status !== 200) {
      return JSON.stringify({error: ({401:"auth",403:"auth",429:"quota",400:"model",404:"model"})[request.status] || "error"});
    }
    const reply = JSON.parse(request.responseText);
    if (reply.status !== "completed") return '{"error":"incomplete"}';
    const text = reply.output.flatMap(m=>m.content || []).filter(c=>c.type==="output_text").map(c=>c.text).join("");
    return JSON.stringify({text});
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
    const {id,url,payload,key}=event.data;
    try{
      const {py,respond}=await engine;
      if (url==="pdf") await py.loadPackage("pymupdf");
      personalKey=key||"";
      const input=url==="pdf"?new Uint8Array(await payload.arrayBuffer()):JSON.stringify(payload??{});
      const result=JSON.parse(respond(url,input));
      self.postMessage({id,...result});
    } catch(error){
      console.error("교사 도구 처리 오류",error.name);
      self.postMessage({id,error:url==="pdf"?"PDF를 읽지 못했습니다. 문장을 복사해 직접 입력해 주세요.":"자료를 불러오지 못했습니다. 인터넷 연결을 확인한 후 다시 시도하세요.",reset:true});
    } finally { personalKey=""; }
  });
};
