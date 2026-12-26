"use strict";
window.publicHub=(()=>{
  let worker, nextId=0, key="";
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
  function call(url,payload){
    warm();
    return new Promise((resolve,reject)=>{
      const id=++nextId;
      jobs.set(id,{resolve,reject});
      worker.postMessage({id,url,payload,key:payload?.ai?key:""});
    });
  }
  function status(el){
    el.innerHTML='<span><b class="on"></b>나이스</span><button type="button" id="aiSetting"></button>';
    const btn=document.getElementById("aiSetting");
    btn.textContent=key?"AI 연결 해제":"AI 키 설정";
    btn.onclick=()=>{
      if(key){key="";status(el);toast("이 탭의 키를 지웠습니다.");}
      else setup(false);
    };
  }
  function setup(run){
    const d=document.createElement("dialog");
    d.className="ai-setup";
    d.innerHTML='<form method="dialog" autocomplete="off"><h2>내 계정으로 AI 사용</h2>'+
      '<p>기본 문항 만들기, 일정 조회와 문서 점검은 키 없이 이용할 수 있어요.</p>'+
      '<label for="ownKey">개인 OpenAI API 키</label><input type="password" id="ownKey" autocomplete="off" required placeholder="sk-…" pattern="sk-[a-zA-Z0-9_\\-]{12,}">'+
      '<p class="small">이 탭의 메모리에만 보관하며 새로고침하면 사라집니다. AI 실행 시 키와 필요한 입력 내용이 OpenAI로 직접 전송되고 본인 계정에 요금이 발생할 수 있습니다. 개인정보를 먼저 지워 주세요.</p>'+
      '<div class="flex"><button class="btn neutral" value="cancel" formnovalidate>취소</button><button class="btn primary" value="ok">'+(run?"연결하고 실행":"이 탭에서 사용")+'</button></div></form>';
    document.body.append(d);
    d.onclose=()=>{
      const ok=d.returnValue==="ok";
      if(ok)key=d.querySelector("input").value.trim();
      d.remove();
      if(!ok)return;
      status(document.getElementById("status"));
      if(run)execute(true);
    };
    d.showModal();
  }
  window.addEventListener("pagehide",()=>{key="";reset()});
  window.addEventListener("pageshow",e=>{if(e.persisted)status(document.getElementById("status"))});
  window.addEventListener("DOMContentLoaded",()=>{
    warm();
    const note=document.createElement("small");
    note.textContent="기본 기능은 바로 사용할 수 있어요. AI는 개인 OpenAI API 키가 필요합니다.";
    document.getElementById("privacy").after(note);
  },{once:true});
  return {call,status,readyForAI(){if(key)return true;setup(true);return false}};
})();
