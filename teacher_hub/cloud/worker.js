"use strict";
// Only the browser processes teacher-authored documents, annotations and PDFs.
async function start(){
  const indexURL=new URL("./runtime/",self.location.href).href;
  importScripts(indexURL+"pyodide.js");
  const source=fetch("./hub.zip").then(r=>r.arrayBuffer());
  const py=await loadPyodide({indexURL,packages:["pydantic"]});
  py.unpackArchive(await source,"zip");
  py.runPython("from bridge import respond");
  return {py,respond:py.globals.get("respond")};
}
const engine=start();
let queue=Promise.resolve();
self.onmessage=({data})=>{
  queue=queue.then(async()=>{
    const {id,url,payload,school}=data;
    try{
      const {py,respond}=await engine;
      if(url==="pdf")await py.loadPackage("pymupdf");
      const input=url==="pdf"?new Uint8Array(await payload.arrayBuffer()):JSON.stringify(payload??{});
      const result=JSON.parse(respond(url,input,school?JSON.stringify(school):""));
      self.postMessage({id,...result});
    }catch(error){
      console.error("수업 도구 준비 오류",error.name);
      self.postMessage({id,error:"수업 도구를 준비하지 못했습니다. 다시 열어 주세요.",reset:true});
    }
  });
};
