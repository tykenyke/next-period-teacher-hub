"use strict";
// PDF extraction, edits and document assembly stay here. Only the explicit
// AI action can ask the server to process a Python-prepared draft.
let stage="runtime";
async function start(){
  const indexURL=new URL("./runtime/",self.location.href).href;
  importScripts(indexURL+"pyodide.js");
  stage="bundle";
  const source=await fetch("./hub.bin");
  if(!source.ok)throw new Error("bundle");
  const archive=await source.arrayBuffer();
  stage="python";
  const stdLibURL=indexURL+"python_stdlib.bin";
  const py=await loadPyodide({indexURL,stdLibURL,packages:["pydantic"]});
  stage="unpack";
  py.unpackArchive(archive,"zip");
  stage="bridge";
  py.runPython("from bridge import respond");
  stage="ready";
  return {py,respond:py.globals.get("respond")};
}
const engine=start();
let queue=Promise.resolve();
let waiting;
async function calculate(id,respond,url,input,school,ai){
  if(!ai)return JSON.parse(respond(url,input,school));
  // language.resolve is synchronous inside Pyodide. Replay this one operation
  // with the answers already received, stopping at the next unanswered batch.
  // Verify order and exact request bodies so a changed replay is never billed.
  const answered=[];
  try{
    for(;;){
      let index=0,request;
      self.publicDraft=body=>{
        const prior=answered[index++];
        if(prior)return prior.body===body?prior.reply:'{"error":"error"}';
        request=body;
        return '{"error":"unavailable"}';
      };
      const result=JSON.parse(respond(url,input,school));
      if(!request)return result;
      const reply=await new Promise(resolve=>{
        waiting={id,resolve};
        self.postMessage({id,draft:JSON.parse(request)});
      });
      answered.push({body:request,reply:JSON.stringify(reply)});
    }
  }finally{
    waiting=null;
    delete self.publicDraft;
  }
}
self.onmessage=({data})=>{
  if(Object.hasOwn(data,"reply")){
    if(waiting?.id===data.id){
      waiting.resolve(data.reply);
      waiting=null;
    }
    return;
  }
  queue=queue.then(async()=>{
    const {id,url,payload,school}=data;
    try{
      const {py,respond}=await engine;
      if(url==="pdf"){
        stage="pdf";
        await py.loadPackage("pymupdf");
      }
      stage="calculate";
      const input=url==="pdf"?new Uint8Array(await payload.arrayBuffer()):JSON.stringify(payload??{});
      const result=await calculate(id,respond,url,input,school?JSON.stringify(school):"",payload?.ai===true);
      self.postMessage({id,...result});
    }catch(error){
      console.error("수업 도구 준비 오류",stage,error.name);
      self.postMessage({id,error:`수업 도구를 준비하지 못했습니다. (${stage}) 다시 열어 주세요.`,reset:true});
    }
  });
};
