"use strict";
window.publicHub=(()=>{
  const send=(type,fields)=>parent.postMessage({isStreamlitMessage:true,type:"streamlit:"+type,...fields},"*");
  // Streamlit sets scrolling="no" on v1 components. A viewport-sized frame
  // needs its own document scroll so native wheel, touch and keys all work.
  const frame=window.frameElement;
  if(!frame)document.documentElement.classList.add("inner-scroll");
  let boot,configured=false,aiConfigured=false,pending,worker,last,sequence=0,revision=0;
  const queue=[],jobs=new Map();
  const ready=new Promise(resolve=>{boot=resolve});
  function pump(){
    if(pending||boot)return;
    // A cancelled generation must never submit queued batches.
    while(queue.length&&queue[0].signal?.aborted)queue.shift().reject(Error("생성을 중단했습니다."));
    if(!queue.length)return;
    pending=queue.shift();
    pending.timer=setTimeout(()=>{
      pending.reject(Error(pending.request.action==="draft"?"AI 응답 시간이 초과되었습니다.":"나이스 요청이 지연되고 있습니다. 잠시 뒤 다시 조회하세요."));
      pending=null;
      pump();
    },180000);
    send("setComponentValue",{dataType:"json",value:pending.request});
  }
  function remote(action,payload,signal){
    return new Promise((resolve,reject)=>{
      const id=Array.from(crypto.getRandomValues(new Uint32Array(3))).join("-");
      queue.push({request:{action,payload,id},resolve,reject,signal});
      pump();
    });
  }
  window.addEventListener("message",e=>{
    if(e.source!==parent||e.data?.type!=="streamlit:render")return;
    if(frame?.getAttribute("scrolling")==="no")frame.setAttribute("scrolling","auto");
    const {params,configured:available,response}=e.data.args;
    configured=available;
    aiConfigured=e.data.args.aiConfigured===true;
    if(boot){
      history.replaceState(null,"",location.pathname+"?"+new URLSearchParams(params));
      boot();
      boot=null;
      pump();
    }
    if(!pending||response?.id!==pending.request.id)return;
    clearTimeout(pending.timer);
    if(response.error)pending.reject(Error(response.error));
    else pending.resolve(response.result);
    pending=null;
    pump();
  });
  send("componentReady",{apiVersion:1});
  send("setFrameHeight",{height:window.innerHeight});
  window.addEventListener("DOMContentLoaded",()=>document.getElementById("connectClass").click(),{once:true});
  function cancel(){
    worker?.terminate();
    worker=null;
    for(const job of jobs.values())job.reject(Error("수업 도구를 다시 열어 주세요."));
    jobs.clear();
  }
  function local(url,payload,school,signal){
    if(signal?.aborted)throw Error("생성을 중단했습니다.");
    if(!worker){
      worker=new Worker("./worker.js?v=3");
      worker.onerror=cancel;
      worker.onmessage=async({data,target})=>{
        const job=jobs.get(data.id);
        if(!job)return;
        if(data.draft){
          // The Python worker sends only the reviewed task context, never the
          // full form, teacher's files, layout or the entire school response.
          if(!job.ai||!aiConfigured||target!==worker)return cancel();
          try{
            const reply=await remote("draft",data.draft,job.signal);
            if(jobs.has(data.id))target.postMessage({id:data.id,reply});
          }catch(error){
            if(jobs.has(data.id)){job.reject(error);cancel()}
          }
          return;
        }
        jobs.delete(data.id);
        if(data.error)job.reject(Error(data.error));
        else job.resolve(data.result);
        if(data.reset)cancel();
      };
    }
    return new Promise((resolve,reject)=>{
      const id=++sequence;
      jobs.set(id,{resolve,reject,ai:payload?.ai===true,signal});
      worker.postMessage({id,url,payload,school});
    });
  }
  async function call(url,payload={},signal){
    await ready;
    const [action,search]=url.split("?");
    const level=new URLSearchParams(search).get("level");
    if(action==="info"||action==="refresh")return remote(action,{level});
    if(action==="roster"||action==="calendar"){
      const {level,school_id,grade,start,month}=payload;
      return remote(action,{level,school_id,grade,...(action==="roster"?{start}:{month})});
    }
    if(payload.ai&&(!aiConfigured||!["run","worksheet","exam"].includes(action)))throw Error(aiDisabledReason);
    if(payload.mode!=="neis"||!["context","run"].includes(action))return local(url,payload,null,signal);
    // Only these six public fields are sent for a school lookup. A lookup or retry
    // always replaces the result. Keep it only for calculations in this tab.
    const {school_id,grade,start,end}=payload;
    const fields={level:payload.level,school_id,grade,start,end,include_meals:!!payload.include_meals};
    const key=JSON.stringify(fields);
    // Match the one-minute calculation window in neis._cached. A failed,
    // partial or superseded request must never revive a previous success.
    let school;
    if(action==="context"||last?.key!==key||Date.now()-last.received>=60000){
      const current=++revision;
      last=null;
      school=await remote("context",fields);
      if(current===revision)last={key,school,received:Date.now()};
    }else school=last.school;
    // Keep this test in sync with meals.MEAL_WORD. The notice stays in this tab.
    if(action==="run"&&payload.service==="notice"&&/급식|식단|조식|중식|석식|점심|(?:아침|저녁)\s*식사/.test(payload.text)){
      school={...school,meal_snapshot:await remote("meal",fields)};
    }
    return local(url,payload,school,signal);
  }
  function status(el){
    el.innerHTML=(configured?'<span><b class="on"></b>나이스 · Streamlit</span>':"<span>나이스 연결 설정 필요</span>")+
      (aiConfigured?'<span><b class="on"></b>GPT</span>':"<span>GPT 미설정</span>");
  }
  const aiDisabledReason="AI 서비스가 설정되지 않았습니다. 기본 기능은 계속 사용할 수 있습니다.";
  return {call,status,cancel,ready,aiDisabledReason,readyForAI:()=>aiConfigured};
})();
