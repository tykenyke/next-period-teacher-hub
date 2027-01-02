"use strict";
// Only the browser processes teacher-authored documents, annotations and PDFs.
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
self.onmessage=({data})=>{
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
      const result=JSON.parse(respond(url,input,school?JSON.stringify(school):""));
      self.postMessage({id,...result});
    }catch(error){
      console.error("수업 도구 준비 오류",stage,error.name);
      self.postMessage({id,error:`수업 도구를 준비하지 못했습니다. (${stage}) 다시 열어 주세요.`,reset:true});
    }
  });
};
