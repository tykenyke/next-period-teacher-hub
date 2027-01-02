"use strict";
window.publicHub=(()=>{
  let worker, nextId=0, ai="loading", model;
  const jobs=new Map();
  function reset(){
    worker?.terminate();
    worker=null;
    for(const job of jobs.values())job.reject(Error("연결을 확인한 뒤 다시 시도해 주세요."));
    jobs.clear();
  }
  function warm(){
    if(worker)return;
    worker=new Worker("/engine.js");
    worker.onmessage=({data})=>{
      const job=jobs.get(data.id);
      if(!job)return;
      jobs.delete(data.id);
      if(data.error)job.reject(Error(data.error));
      else job.resolve(data.result);
      if(data.reset)reset();
    };
    worker.onerror=reset;
  }
  async function call(url,payload){
    if(payload?.ai&&!readyForAI())throw Error(aiDisabledReason());
    warm();
    const result=await new Promise((resolve,reject)=>{
      const id=++nextId;
      jobs.set(id,{resolve,reject});
      worker.postMessage({id,url,payload});
    });
    if(url.split("?")[0]==="info"){
      await ready;
      result.available.ai=readyForAI();
      if(model)result.model=model;
    }
    return result;
  }
  function readyForAI(){return ai==="ready"}
  function aiDisabledReason(){
    return ai==="unavailable"?"AI 서비스가 설정되지 않았습니다. 기본 기능은 계속 사용할 수 있습니다.":
      "AI 연결 상태를 확인하지 못했습니다. 잠시 후 새로고침하세요.";
  }
  function status(el){
    el.innerHTML='<span><b class="on"></b>나이스</span>'+
      (readyForAI()?'<span><b class="on"></b>GPT</span>':
       ai==="unavailable"?"<span>GPT 미설정</span>":"<span>GPT 연결 확인 필요</span>");
  }
  async function refresh(){
    try{
      const r=await fetch("/api/info",{cache:"no-store",signal:AbortSignal.timeout(10000)});
      const state=r.ok?await r.json():{};
      ai=["ready","unavailable"].includes(state.ai)?state.ai:"offline";
      model=state.model;
    }catch{ai="offline"}
    status(document.getElementById("status"));
  }
  const ready=refresh();
  window.addEventListener("pagehide",reset);
  window.addEventListener("pageshow",e=>{if(e.persisted)refresh()});
  window.addEventListener("DOMContentLoaded",()=>{
    // A visitor who only sees the school chooser need not download Python.
    const choices=document.getElementById("chooser");
    const intent=e=>{if(e.target.closest("[data-level],#resume,#recentClass"))warm()};
    choices.addEventListener("pointerdown",intent);
    choices.addEventListener("focusin",intent);
  },{once:true});
  return {call,status,readyForAI,get aiDisabledReason(){return aiDisabledReason()},cancel:reset};
})();
