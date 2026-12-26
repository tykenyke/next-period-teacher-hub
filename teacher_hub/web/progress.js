"use strict";
// 수업 기회는 매번 시간표에서 다시 계산한다. 완료 차시는 교사가 기록한 값만 더한다.
window.Progress=(()=>{
 let state, track;
 const same=(l,sub)=>l.subject.split(" / ").includes(sub);
 const sum=list=>list.reduce((a,b)=>a+b,0);
 const today=()=>ctx.mode==="demo"?ctx.start:info.date||new Date().toISOString().slice(0,10);
 const clamp=day=>day<ctx.start?ctx.start:day>ctx.end?ctx.end:day;
 const monday=day=>plus(day,-((new Date(day+"T00:00:00Z").getUTCDay()+6)%7));
 const count=(n)=>n===null?"미기록":n+"차시";
 const dateField=(id,day)=>`<input type="date" id="${id}" min="${ctx.start}" max="${ctx.end}" value="${day}" required>`;
 const plans=()=>Vault.group().plans;
 const key=(r,u=state.unit)=>JSON.stringify([doc.year,state.subject,r,u]);
 const entry=(r)=>plans()[key(r)];
 const units=()=>[...new Set(Object.values(plans()).filter(p=>p.year===doc.year&&p.subject===state.subject).map(p=>p.name))];
 const lessons=(data,r)=>data.lessons.filter(l=>l.room===r&&same(l,state.subject));
 const days=(ls)=>ls.filter(l=>!l.hold.length);
 const choice=(r)=>esc(room(r));
 function span(){
  const d=state.day;
  if(state.view==="week"){const m=monday(d);return [clamp(m),clamp(plus(m,6))]}
  if(state.view==="month"){
   const first=d.slice(0,8)+"01", next=plus(first,32).slice(0,8)+"01";
   return [clamp(first),clamp(plus(next,-1))]
  }
  if(doc.terms?.[state.view]){
   const t=doc.terms[state.view];return [clamp(t.first),clamp(t.last)]
  }
  return [ctx.start,ctx.end];
 }
 function summary(r){
  const [first,last]=span();
  const inView=d=>d>=first&&d<=last;
  const e=entry(r), logs=Object.entries(e?.logs||{}), byView=logs.filter(([d])=>inView(d));
  const done=logs.length?sum(logs.map(([,n])=>n)):null;
  const part=byView.length?sum(byView.map(([,n])=>n)):null;
  const rows=lessons(doc,r).filter(l=>inView(l.day)), available=days(rows);
  const goal=Number(e?.goal)||state.goal;
  const remaining=done===null?null:Math.max(0,goal-done);
  const lastRecord=logs.map(([d])=>d).sort().at(-1);
  const future=available.filter(l=>l.day>=today()&&(!lastRecord||l.day>lastRecord));
  return {r,goal,done,part,remaining,available,future,held:rows.length-available.length,known:rows.length>0}
 }
 function mount(){
  if(page!=="plan")return;
  $("fields").insertAdjacentHTML("beforeend",`<button id="prgOpen" class="prgOpen" type="button">${icon("calendar")} 시간표 직접 조정 <span>교시 변경·맞교환</span></button>`);
  $("prgOpen").onclick=()=>{
   const v=formValues();
   if(!v.subject.trim()||!v.scope?.length)return showError("과목을 적고 비교할 반을 선택하세요.");
   prepare(v);editor()
  }
 }
 function prepare(v){
  const subject=v.subject.trim(), id=JSON.stringify([Vault.scope(),doc.year,subject]);
  if(state?.id!==id){
   state={subject,id,unit:"",day:clamp(today()),view:"all"};
   state.unit=units()[0]||"";
  }
  state.day=clamp(state.day);
  if(!["all","week","month"].includes(state.view)&&!doc.terms?.[state.view])state.view="all";
  state.rooms=v.scope?.length?v.scope:doc.classes;
  state.goal=v.required||1;
  state.topic=v.topic?.trim()||"";
  if(ctx.mode==="demo"&&state.topic===LEVELS[level].examples.plan.topic)state.topic="";
 }
 function after(){
  if(page!=="plan")return;
  prepare(formValues());
  const parent=$("out"), anchor=parent.querySelector(".set.bars")||parent.querySelector(".stats");
  if(!anchor)return;
  track=document.createElement("section");track.className="prg";track.setAttribute("aria-label","수업 진도 기록");
  anchor.after(track);draw()
 }
 function draw(){
  if(!track?.isConnected)return;
  const names=units(), views={all:"조회 기간",week:"주간",month:"월간"};
  for(const sem of doc.semesters||[])if(doc.terms?.[sem])views[sem]=sem+"학기";
  const [first,last]=span(), list=state.rooms.map(summary);
  const all=list.every(l=>l.done!==null);
  const least=all?Math.min(...list.map(l=>l.done)):0;
  const gap=all&&list.length>1?Math.max(...list.map(l=>l.done))-least:null;
  const comparison=gap===null?"비교 보류":gap+"차시";
  const verdict=list.length<2?"공동 평가 범위를 비교하려면 둘 이상의 반을 선택하세요.":!all?"모든 반의 실제 진도를 기록하면 공통 범위를 제안합니다.":!least?"모든 반에서 마친 차시가 아직 없습니다.":`‘${esc(state.unit)}’ 단원에서 처음 ${least}차시까지 검토해 보세요. 수업 순서와 학습 내용이 같은지 확인하세요.`;
  track.innerHTML=`<div class="prgRow"><h3>단원별 진도</h3><button id="prgAdd" class="lite">＋ 단원 설정</button></div>
   <div class="prgFilters"><label>기록 단원<select id="prgPick">${names.length?opts(names,state.unit):'<option value="">단원 미설정</option>'}</select></label>
   <label>보기<select id="prgView">${opts(Object.keys(views),state.view,k=>views[k])}</select></label>
   <label>기준일${dateField("prgDay",state.day)}</label></div>
   <p>${md(first)} ~ ${md(last)} · ${esc(state.subject)} 수업 기회와 선택 단원의 직접 기록</p>
   ${["1","2"].includes(state.view)?"<p>조회 기간 안에서 학교 시간표에 등록된 해당 학기의 첫날과 마지막 날입니다.</p>":""}
   <div class="prgList">${list.map((l,i)=>{
    const ratio=l.done===null?0:Math.min(100,Math.round(l.done/l.goal*100));
    const future=l.remaining&&l.future.length?l.future.slice(0,l.remaining).slice(0,3):[];
    const recommendation=future.length?"보충 검토 · "+future.map(f=>md(f.day)+" "+f.period+"교시").join(" / "):"";
    const short=l.known&&l.remaining!==null?Math.max(0,l.remaining-l.future.length):0;
    return `<div class="prgItem"><div class="prgRow"><strong>${choice(l.r)}</strong><span>누적 ${count(l.done)} · 목표 ${l.goal}차시</span><button data-prg="${i}" class="lite" aria-label="${choice(l.r)} 진도 기록">기록</button></div>
    <div class="prgMeter"><i style="width:${ratio}%"></i></div>
    <p>기간 내 기회 ${l.known?l.available.length+"차시":"미확인"}${l.held?" · 보류 "+l.held+"차시":""} · 기간 내 완료 ${count(l.part)}${l.remaining===null?"":" · 단원 잔여 "+l.remaining+"차시"}</p>
    ${recommendation?"<p>"+recommendation+"</p>":""}${short?"<p class='prgWarn'>이 기간의 남은 교시로는 "+short+"차시 부족합니다.</p>":""}</div>`
   }).join("")}</div>
   <p class="prgNote"><b>실제 격차 ${comparison} · 공동 평가 범위</b><br>${verdict}</p>
   <details><summary>기록 및 보충 기준</summary><p>누적과 목표는 해당 학년도 단원 전체 기준입니다. 여러 단원을 가르친 날에는 나누어 적어 주세요. 보충 후보는 오늘(예시 학급은 첫날)부터 조회 기간 안에서 마지막 기록일을 지난 같은 과목 시간 중 행사·휴업 등으로 보류되지 않은 교시입니다. 다른 단원과 중복되는지 직접 확인하세요.</p></details>
   <div class="prgRow"><button class="lite" id="prgEdit">시간표 변경</button><button class="lite" id="prgTopic">수업안에 반영</button><button class="lite" id="prgSheet">학습지 만들기 →</button></div>`;
  $("prgPick").onchange=e=>{state.unit=e.target.value;draw()};
  $("prgView").onchange=e=>{state.view=e.target.value;draw()};
  $("prgDay").onchange=e=>{if(e.target.reportValidity()){state.day=e.target.value;draw()}};
  $("prgEdit").onclick=()=>editor();
  $("prgAdd").onclick=()=>record(state.rooms[0],true);
  track.querySelectorAll("[data-prg]").forEach((b,i)=>b.onclick=()=>record(list[i].r,false));
  $("prgTopic").onclick=()=>{
   if(!state.unit)return record(state.rooms[0],true);
   const prefix="["+state.unit+"] ";
   if(!$("topic").value.startsWith(prefix))$("topic").value=(prefix+state.topic).slice(0,1000);
   if(least)$("required").value=Math.min(least,1500);
   dirty();$("topic").focus();toast("학습 목표와 공통 차시를 확인한 뒤 수업안을 만드세요.")
  };
  $("prgSheet").onclick=()=>{
   if(!state.unit)return record(state.rooms[0],true);
   Vault.capture();
   if(forms.worksheetDraft&&!confirm("기존 학습지 대신 이 단원으로 새 학습지 설정을 여시겠어요?"))return;
   delete forms.worksheetDraft;if(forms._ids)delete forms._ids.worksheet;
   forms.worksheet={grade:ctx.grade,subject:state.subject.slice(0,24),unit:state.unit,content:state.topic||state.unit};
   handleNav("worksheet")
  }
 }
 function record(r,create){
  const name=create?"":state.unit;
  const initial=plans()[key(r,name)];
  openModal(create?"단원별 목표 설정":room(r)+" 수업 기록",`<form class="prgDialog" id="prgLog">
   <p>${doc.year}학년도 · ${ctx.grade}학년 · ${esc(state.subject)}${create?" · 선택한 반 전체의 초기 목표를 설정합니다.":" · 선택한 반의 목표와 완료 차시를 입력합니다."}</p>
   <label>단원명<input maxlength="60" id="prgName" placeholder="예) 분수의 덧셈" value="${esc(name)}" required ${name?"readonly":""}></label>
   <label>단원 전체 목표 차시<input type="number" min="1" max="1500" required id="prgGoal" value="${Number(initial?.goal)||state.goal}"></label>
   ${create?"":`<div class="prgFilters"><label>수업 날짜${dateField("prgDate",state.day)}</label><label>이날 완료한 차시<input type="number" min="0" max="30" id="prgDone" placeholder="미기록"></label></div>
   <p id="prgHistory"></p><p>같은 날의 기록을 다시 쓰면 기존 값이 바뀝니다. 빈칸으로 저장하면 해당 날짜의 기록만 지워집니다.</p>`}
   <p id="prgError" role="alert" class="prgWarn"></p><button type="submit" class="btn">${create?"목표 설정":"기록 반영"}</button></form>`);
  if(!create){
   const update=()=>{$("prgDone").value=initial?.logs?.[$("prgDate").value]??""};
   $("prgDate").onchange=update;update();
   $("prgHistory").textContent="기존 기록 · "+(Object.entries(initial?.logs||{}).sort().map(([d,n])=>md(d)+" "+n+"차시").join(", ")||"없음");
  }
  $("prgLog").onsubmit=e=>{
   e.preventDefault();
   const name=$("prgName").value.trim();
   if(!name)return $("prgError").textContent="단원명을 적어 주세요.";
   if(create&&units().includes(name))return $("prgError").textContent="이미 있는 단원입니다. 목록에서 단원을 선택한 뒤 반별 기록을 누르세요.";
   const day=$("prgDate")?.value, n=$("prgDone")?.value;
   if(day&&n!==""&&day>today()&&ctx.mode!=="demo")return $("prgError").textContent="미래 수업은 실제 완료로 기록할 수 없습니다.";
   for(const room of create?state.rooms:[r]){
    const id=key(room,name), logs={...plans()[id]?.logs};
    if(day){if(n==="")delete logs[day];else logs[day]=Number(n);state.day=day}
    plans()[id]={year:doc.year,subject:state.subject,room,name,goal:Number($("prgGoal").value),logs,done:sum(Object.values(logs))};
   }
   state.unit=name;
   Vault.persist();$("modal").close();draw();
  }
 }
 function editor(){
  let day=state.day, roomID=state.rooms.includes(ctx.room)?ctx.room:state.rooms[0];
  let selected=null, dragging=null, serial=0;
  openModal("시간표 직접 조정",`<div class="prgDialog">
    <div class="prgFilters"><label>반<select id="prgRoom">${opts(state.rooms,roomID,room)}</select></label>
     <label>기준일${dateField("prgTop",day)}</label>
     <button id="prgManual" class="lite">여러 교시 입력 →</button></div>
    <p>바꿀 수업을 누르거나 두 교시를 끌어 맞바꾸세요. 교사 보완 자료로만 반영되며 학교 원본에는 영향이 없습니다.</p>
    <div id="prgGrid"></div>
    <form id="prgChange"><div class="prgFilters">
     <label>수업 날짜${dateField("prgWhen",day)}</label>
     <label>교시<input id="prgPeriod" min="1" max="30" type="number" required value="1"></label>
     <label>과목<input id="prgSub" list="subjects" maxlength="80" required></label></div>
     <div class="prgRow"><button class="btn outline" type="submit">변경 전후 비교</button><button class="lite" type="button" id="prgSwap" disabled>선택한 두 교시 교환</button></div></form>
    <div role="status" id="prgDiff"></div><p id="dialogError" class="prgWarn" role="alert"></p></div>`,true);
  const reset=()=>{
   ++serial;
   $("prgDiff").replaceChildren();$("dialogError").textContent="";
  };
  function paint(){
   reset();selected=null;$("prgSwap").disabled=true;
   const first=monday(day), dates=Array.from({length:7},(_,i)=>plus(first,i)).filter(d=>d===clamp(d));
   const rows=doc.lessons.filter(l=>l.room===roomID&&dates.includes(l.day));
   const grid=$("prgGrid");
   grid.innerHTML=dates.map(d=>`<div><b>${md(d)}</b>${rows.map((l,i)=>l.day===d?`<button type="button" data-slot="${i}" draggable="true" aria-pressed="false" class="${l.hold.length?"prgHeld":same(l,state.subject)?"prgClass":""}" title="${esc(l.source+" · "+(l.hold.join(", ")||l.subject))}">${l.period}교시 ${esc(l.subject)}${l.hold.length?" · 보류":""}</button>`:"").join("")||"<small>등록 없음</small>"}</div>`).join("");
   let previous;
   $("prgSwap").onclick=()=>{if(previous&&selected)swap(previous,selected)};
   for(const b of grid.querySelectorAll("[data-slot]")){
    const slot=rows[b.dataset.slot];
    b.onclick=()=>{
     reset();previous=selected;selected=slot;
     $("prgSwap").disabled=!previous||previous===selected;
     for(const child of grid.querySelectorAll("[data-slot]"))child.setAttribute("aria-pressed",String(child===b||rows[child.dataset.slot]===previous));
     $("prgWhen").value=slot.day;$("prgPeriod").value=slot.period;$("prgSub").value=slot.subject;
     if(previous&&previous!==slot)$("prgSwap").textContent=previous.day.slice(5)+" "+previous.period+"교시 ↔ "+slot.day.slice(5)+" "+slot.period+"교시 교환";
    };
    b.ondragstart=e=>{dragging=slot;e.dataTransfer.setData("text/plain",slot.subject)};
    b.ondragend=()=>{dragging=null};
    b.ondragover=e=>{if(dragging&&dragging!==slot)e.preventDefault()};
    b.ondrop=e=>{e.preventDefault();if(dragging&&dragging!==slot)swap(dragging,slot)};
   }
   $("prgWhen").value=day;$("prgPeriod").value=1;$("prgSub").value=state.subject;
  }
  function swap(a,b){
   if(a.subject.includes(" / ")||b.subject.includes(" / ")){
    reset();$("dialogError").textContent="과목이 겹친 시간은 실제 과목을 직접 입력해 주세요.";return
   }
   preview([{...a,subject:b.subject},{...b,subject:a.subject}]);
  }
  async function preview(changes){
   reset();const token=serial, target=$("prgDiff");
   if([roomID,...changes.map(c=>c.subject)].some(x=>!x||/[|\t\n]/.test(x)))return $("dialogError").textContent="반과 과목에 세로선이나 탭을 뺀 이름을 적어 주세요.";
   const keep=(ctx.manual_lessons||"").split("\n").filter(line=>{
    const [d,r,p]=line.split(/\t|\|/).map(v=>v.trim());
    return line.trim()&&!changes.some(c=>c.day===d&&roomID===r&&c.period===Number(p));
   });
   const manual_lessons=[...keep,...changes.map(l=>[l.day,roomID,l.period,l.subject].join("|"))].join("\n");
   const next={...ctx,manual_lessons};
   target.textContent="일정과 겹치는 교시를 확인하고 있습니다.";
   try{
    const nextDoc=await call("context",next);
    if(token!==serial||!target.isConnected)return;
    const amount=data=>{const ls=lessons(data,roomID);return ls.length?days(ls).length+"차시":"미확인"};
    const locate=(data,c)=>data.lessons.find(l=>l.day===c.day&&l.period===c.period&&l.room===roomID);
    target.innerHTML=`<div class="prgNote"><b>${choice(roomID)} · 조회 기간 ${esc(state.subject)} 후보 ${amount(doc)} → ${amount(nextDoc)}</b>
     ${changes.map(c=>{
      const after=locate(nextDoc,c);
      return `<p>${md(c.day)} ${c.period}교시 &nbsp; ${esc(locate(doc,c)?.subject||"등록 없음")} → ${esc(after?.subject||"미확인")} ${after?.hold.length?" · 보류 ("+esc(after.hold.join(", "))+")":""}</p>`
     }).join("")}<p>실제 완료 기록은 유지됩니다.</p></div><button class="btn" id="prgApply">시간표에 반영하고 다시 계산</button>`;
    $("prgApply").onclick=()=>setWorkspace(next,$("prgApply"),false,true);
    target.scrollIntoView({block:"nearest"})
   }catch(e){if(token===serial&&target.isConnected){target.textContent="";niceError(e)}}
  }
  $("prgTop").onchange=e=>{if(e.target.reportValidity()){day=e.target.value;paint()}};
  $("prgRoom").onchange=e=>{roomID=e.target.value;paint()};
  $("prgManual").onclick=()=>openData("manual");
  $("prgChange").oninput=reset;
  $("prgChange").onsubmit=e=>{
   e.preventDefault();
   preview([{day:$("prgWhen").value,room:roomID,period:Number($("prgPeriod").value),subject:$("prgSub").value.trim()}])
  };
  paint();
 }
 return {mount,after};
})();
