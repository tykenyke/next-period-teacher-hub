"use strict";
window.publicHub=(()=>{
  let worker, nextId=0, session="loading";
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
      if(data.auth){refresh();return}
      const job=jobs.get(data.id);
      if(!job)return;
      jobs.delete(data.id);
      if(data.error)job.reject(Error(data.error));
      else job.resolve(data.result);
      if(data.reset)reset();
    };
    worker.onerror=reset;
  }
  function call(url,payload){
    warm();
    return new Promise((resolve,reject)=>{
      const id=++nextId;
      jobs.set(id,{resolve,reject});
      worker.postMessage({id,url,payload});
    });
  }
  function status(el){
    el.innerHTML='<span><b class="on"></b>나이스</span>';
    el.append(entry());
  }
  function entry(){
    const signIn=session==="signin", signOut=session==="ready"||session==="denied"||session==="unavailable";
    const el=document.createElement(signIn||signOut?"a":"span");
    if(signIn||signOut){
      el.target="_top";
      el.href=signIn?"/signin-with-chatgpt?return_to="+encodeURIComponent(location.pathname+location.search):"/signout-with-chatgpt?return_to=%2F";
      if(signOut)el.addEventListener("click",event=>{
        if(!confirm("정말로 AI 계정에서 로그아웃하시겠습니까?\n페이지가 다시 열립니다. 저장하지 않은 작업이 있는지 확인해 주세요."))event.preventDefault();
      });
    }
    el.className="owner-access";
    el.textContent=({signin:"AI 로그인",ready:"AI 로그아웃",denied:"계정 변경",unavailable:"AI 연결 대기 · 로그아웃",loading:"확인 중",offline:"연결 확인 필요"})[session];
    return el;
  }
  async function refresh(){
    try{
      const r=await fetch("/api/info",{cache:"no-store"});
      session=r.ok?(await r.json()).ai:"offline";
    }catch{session="offline"}
    document.getElementById("lobbyAccess").replaceChildren(entry());
    status(document.getElementById("status"));
  }
  function readyForAI(){
    if(session==="ready")return true;
    if(["loading","unavailable","offline"].includes(session)){
      toast(session==="unavailable"?"서버의 GPT 연결 설정이 필요합니다. 기본 기능은 계속 사용할 수 있어요.":"AI 연결을 확인 중입니다. 잠시 후 다시 눌러 주세요.");
      refresh();
      return false;
    }
    openModal("AI 기능은 소유자 전용입니다",
      "<p>사이트 소유자의 ChatGPT 계정으로 로그인하면 AI를 사용할 수 있습니다. 일반 기능은 로그인 없이 열려 있습니다.</p>"+
      "<p>로그인하면 화면이 새로 열립니다. 작성 중인 내용은 먼저 저장해 주세요.</p>");
    const button=entry();
    button.textContent=session==="signin"?"ChatGPT로 로그인":"현재 계정 로그아웃";
    button.className="btn primary";
    document.getElementById("modalBody").append(button);
    return false;
  }
  window.addEventListener("pagehide",reset);
  window.addEventListener("pageshow",e=>{if(e.persisted)refresh()});
  window.addEventListener("DOMContentLoaded",()=>{
    // A visitor who only sees the school chooser need not download Python.
    const choices=document.getElementById("chooser");
    const intent=e=>{if(e.target.closest("[data-level],#resume,#recentClass"))warm()};
    choices.addEventListener("pointerdown",intent);
    choices.addEventListener("focusin",intent);
    const badge=document.createElement("div");
    badge.id="lobbyAccess";
    document.querySelector(".lobby-brand").append(badge);
    refresh();
  },{once:true});
  return {call,status,readyForAI,cancel:reset};
})();
