"use strict";
const Desk=(()=>{
 let clock,watch,watchEnd=0,view="month",query="",filter="",semesterRows=null,rangeKey="";
 const g=()=>Vault.group(),now=()=>new Date(Date.now()+32400000).toISOString(),today=()=>now().slice(0,10);
 const days=(date,other=today())=>Math.round((Date.parse(date)-Date.parse(other))/86400000);
 const monday=d=>plus(d,-((new Date(d).getUTCDay()+6)%7));
 const dayBase=()=>ctx.mode==="demo"?ctx.start:today();
 const due=d=>!d?"날짜 미정":days(d)===0?"오늘 마감":days(d)>0?"D−"+days(d):"기한 "+(-days(d))+"일 지남";
 const timeString=t=>String(t).padStart(2,"0");
 const range=(n,cb)=>Array.from({length:n},(_,i)=>cb(i)).join("");
 const booked=()=>[...g().events,...g().tasks.filter(x=>!x.done&&x.day)].map(x=>({...x,grades:[ctx.grade],source:"개인",applies:"yes",kind:x.category||"개인",title:(x.priority==="높음"?"★ ":"")+x.title}));
 const links=list=>list.map(x=>`<button class="chip" data-go="${esc(x)}">${esc(pages[x]?.[0])}</button>`).join("");
 function nextClass(d){
  const t=now().slice(11,16);
  if(ctx.mode==="demo")return "예시 시간표 · 현재 교시를 계산하지 않습니다";
  if(!Object.keys(g().hours).length)return "수업 시간을 설정하면 현재 교시가 표시됩니다.";
  const list=lessons(d).map(l=>({...l,...g().hours[l.period]})).filter(x=>x.start&&x.end&&!x.hold.length);
  const live=list.find(l=>l.start<=t&&l.end>t),n=list.find(l=>l.start>t);
  const minute=v=>Number(v.slice(0,2))*60+Number(v.slice(3));
  return [live?live.period+"교시 "+live.subject:"",n?"다음 수업 "+n.subject+"까지 "+(minute(n.start)-minute(t))+"분":""].filter(Boolean).join(" · ")||"현재 확인된 수업이 없습니다."
 }
 const lessons=d=>doc.lessons.filter(l=>l.day===d&&l.room===ctx.room).sort((a,b)=>a.period-b.period);
 function meal(d){
  const m=(doc.meals||[]).filter(x=>x.day===d);
  return m.length?m.map(x=>`<p><b>${esc(x.meal)}</b>　${esc(x.dishes.join(" · "))}</p>`).join(""):ctx.mode==="neis"&&!ctx.include_meals?'<button class="chip" data-meal>급식 함께 조회</button>':"<p>조회된 식단이 없습니다.</p>"
 }
 const empty=t=>`<p class="emptyRow">${esc(t)}</p>`;
 function tableFor(d){
  const a=lessons(d);
  return a.length?a.map(l=>`<div class="lesson"><b>${l.period}</b><span>${esc(l.subject)} ${l.hold.length?'<small>확인 필요</small>':""}</span><time>${esc(g().hours[l.period]?.start||"")}</time></div>`).join(""):empty(d<ctx.start||d>ctx.end?"조회 범위 밖입니다. 기간을 바꿔 주세요.":"확인된 수업이 없습니다.")
 }
 function mini(d,events){
  const first=d.slice(0,7)+"-01",pad=new Date(first).getUTCDay();
  const n=new Date(Date.UTC(+d.slice(0,4),+d.slice(5,7),0)).getUTCDate();
  return `<div class="mini">${[..."일월화수목금토"].map(x=>"<span>"+x+"</span>").join("")}${"<i></i>".repeat(pad)}${range(n,i=>{
   const date=plus(first,i);
   return `<button class="${d===date?"today":""} ${events.some(e=>e.day===date)?"dot":""}" data-day="${date}" aria-label="${md(date)} 일정 보기">${i+1}</button>`
  })}</div>`
 }
 function drawTasks(){
  const list=g().tasks.slice().sort((a,b)=>Number(a.done)-Number(b.done)||Number(b.priority==="높음")-Number(a.priority==="높음")||(a.day||"9999").localeCompare(b.day||"9999"));
  $("tasks").innerHTML=list.map(t=>`<div class="task"><label class="tick"><input type="checkbox" data-done="${esc(t.id)}" ${t.done?"checked":""}><span>${t.priority==="높음"?"★ ":""}${esc(t.title)}<small>${esc(t.category)} · ${esc(t.day||"미정")} ${t.done?"완료":esc(due(t.day))}</small></span></label><button data-edit-task="${esc(t.id)}" class="lite">수정</button></div>`).join("")||empty("할 일을 추가하거나 공문에서 기한을 등록하세요.");
 }
 function docsList(){
  const list=Vault.active().filter(d=>Vault.scope(d.ctx)===Vault.scope());
  const pending=list.filter(d=>d.flag);
  return (pending.length?`<p class="caution">발송 전 확인할 통신문 ${pending.length}건</p>`:"")+[...pending,...list.filter(d=>!d.flag)].slice(0,5).map(d=>`<button class="docLink" data-file="${esc(d.id)}"><span>${esc(d.name)}</span><small>${esc(pages[d.page][0])}</small></button>`).join("")||empty("이 학급에서 작업한 문서가 여기에 표시됩니다.")
 }
 function home(){
  $("title").textContent="오늘의 업무";$("subtitle").textContent=ctx.mode==="demo"?"예시 학급 · 4월 13일 기준 시연입니다. 실제 학교 자료는 학교 연결에서 조회하세요.":doc.school.name+" · "+ctx.grade+"학년 "+room(ctx.room)+"의 일정과 할 일";
  document.title="오늘의 업무 · 다음 교시";
  const d=dayBase(),start=monday(d),end=plus(start,6),all=[...doc.events.filter(e=>e.applies!=="no"),...booked()];
  const ev=all.filter(x=>x.day>=start&&x.day<=end).sort((a,b)=>a.day.localeCompare(b.day));
  const current=doc.lessons.filter(l=>l.day>=start&&l.day<=end&&l.room===ctx.room&&!l.hold.length);
  const recent=[...new Set([...Vault.options.fav,...Vault.options.recent.filter(x=>x!=="home"),"plan","exam","notice"])].slice(0,7);
  $("desk").innerHTML=`<div class="overview"><article class="panel dayHead"><div><small>오늘 · 한국 시각</small><h2>${md(today())} <time id="now"></time></h2><p id="nextLesson"></p></div><div class="rowx"><button id="reorder" class="chip">화면 배치</button><button id="clockSetup" class="chip">교시 설정</button><button id="timerBtn" class="chip">수업 타이머</button></div></article>
   <div class="shortcuts"><b>즐겨찾기 · 최근 업무</b>${links(recent)}</div>
   <div class="stack"><article class="panel"><div class="flex"><h2>${ctx.mode==="demo"?"예시 시간표":"우리 반 시간표"}</h2><button class="lite" data-go="plan">진도 보기 →</button></div>
   <div class="pair"><div><h3>${ctx.mode==="demo"?md(d):"오늘"}</h3>${tableFor(d)}</div><div><h3>${ctx.mode==="demo"?md(plus(d,1)):"내일"}</h3>${tableFor(plus(d,1))}</div></div>
   <div class="lunch"><h3>${ctx.mode==="demo"?"예시 학급 급식":"오늘의 급식"}</h3>${meal(d)}</div></article>
   <article class="panel"><div class="flex"><h2>이번 주 수업</h2><button class="lite" data-go="plan">진도 기록</button></div>
   <p>${md(start)} – ${md(end)} · 수업 후보 ${current.length}교시</p>
   ${[...new Set(current.map(l=>l.subject))].map(s=>`<div class="lineStat"><span>${esc(s)}</span><progress aria-label="${esc(s)} 수업 기회" max="${current.length}" value="${current.filter(l=>l.subject===s).length}"></progress><strong>${current.filter(l=>l.subject===s).length}회</strong></div>`).join("")||empty("등록 자료가 없어 진도를 추정하지 않습니다.")}
   ${Object.values(g().plans).filter(p=>p.room===ctx.room).map(p=>`<p>${esc(p.name)} · 직접 기록 ${esc(p.done)}/${esc(p.goal)}차시</p>`).join("")}</article></div>
   <div class="stack"><article class="panel"><div class="flex"><h2>할 일과 공문 마감</h2><button class="chip" id="addTask">＋ 추가</button></div><div id="tasks"></div><button class="lite" id="notify">마감 알림 설정</button></article>
   <article class="panel"><div class="flex"><h2>이어서 작성</h2><button class="lite" id="deskDocs">전체 문서</button></div>${docsList()}</article>
   <article class="panel"><h2>교사 메모</h2><textarea aria-label="개인 메모" id="privateNotes" rows="3" maxlength="4000" placeholder="학생 개인정보는 적지 마세요.">${esc(g().notes)}</textarea><p class="small">현재 학급 전용 · 기기 저장 설정을 따릅니다.</p></article></div>
   <div class="stack"><article class="panel"><div class="flex"><h2>${Number(d.slice(5,7))}월 일정</h2><button class="lite" data-go="calendar">달력 열기 →</button></div>${mini(d,all)}<h3>이번 주 일정</h3>
    ${ev.map(e=>`<button class="eventLine" data-day="${esc(e.day)}"><b>${md(e.day)}</b><span>${esc(e.title)}<small>${esc(e.source)}</small></span></button>`).join("")||empty("조회한 범위 안에 일정이 없습니다.")}
    <button class="btn outline block" id="addDate">＋ 개인 일정 추가</button></article>
   <article class="panel"><h2>수업 도구</h2><div class="rowx"><button class="chip" id="compareRooms">학급별 일정 비교</button><button class="chip" id="rubric">평가 기준표</button><button class="chip" id="checkList">준비물 목록</button><button class="chip" data-go="week">주간 안내장</button></div></article></div></div>`;
  const stacks=[...$("desk").querySelectorAll(".stack")],order=Vault.options.order||0;
  if(order===1)stacks[0].before(stacks[1]);if(order===2)stacks[0].before(stacks[2]);
  $("reorder").onclick=()=>{
   openModal("첫 번째로 볼 업무",'<label>맨 앞에 배치할 묶음<select id="firstCard">'+opts([0,1,2],order,i=>["시간표와 수업","할 일과 문서","일정과 도구"][i])+'</select></label><button id="applyCard" class="btn primary">적용</button>');
   $("applyCard").onclick=()=>{Vault.options.order=+$("firstCard").value;Vault.savePrefs();$("modal").close();home();$("reorder").focus()}
  };
  $("compareRooms").onclick=compare;
  drawTasks();tick();clearInterval(clock);clock=setInterval(tick,15000);
  $("addTask").onclick=()=>edit("tasks");$("addDate").onclick=()=>edit("events");
  $("clockSetup").onclick=hours;$("timerBtn").onclick=timer;$("deskDocs").onclick=()=>Vault.library();
  $("privateNotes").onchange=()=>{g().notes=$("privateNotes").value;Vault.persist()};
  $("privateNotes").oninput=()=>{g().notes=$("privateNotes").value;Vault.queueGroup()};
  $("notify").onclick=async()=>{
   if(!("Notification" in window))return toast("이 브라우저에서 알림을 지원하지 않습니다.");
   if(g().notify){g().notify=false;Vault.persist();toast("마감 알림을 껐습니다.");return}
   try{if(await Notification.requestPermission()!=="granted")return toast("알림 권한을 확인하세요.");g().notify=true;Vault.persist();toast("앱을 열어 둔 동안 내일까지의 마감을 알려 드립니다.");notify()}catch{toast("브라우저의 알림 설정을 확인하세요.")}
  };
  $("checkList").onclick=()=>checklist();$("rubric").onclick=rubric;
  $("tasks").onchange=e=>{const task=g().tasks.find(t=>t.id===e.target.dataset.done);if(task){task.done=e.target.checked;Vault.persist();home()}}
 }
 function tick(){if($("now")){$("now").textContent=now().slice(11,16);$("nextLesson").textContent=nextClass(dayBase())}}
 function compare(){
  const classes=[...new Set([...doc.classes,ctx.room])];
  openModal("학급별 일정 비교",'<p>조회한 시간표와 이 기기에 등록한 학급별 개인 일정입니다. 학교 행사는 학년 기준으로 함께 표시합니다.</p>'+inputField("compareDay","비교할 날짜","date",dayBase()>=ctx.start&&dayBase()<=ctx.end?dayBase():ctx.start,'min="'+ctx.start+'" max="'+ctx.end+'"')+'<div id="comparison"></div>',true);
  const show=()=>{
   const date=$("compareDay").value;
   const events=doc.events.filter(t=>t.day===date&&t.applies!=="no").map(x=>x.title);
   $("comparison").innerHTML='<h3>학년 행사</h3><p>'+esc(events.join(", ")||"조회된 행사 없음")+'</p>'+table(["학급","시간표","개인 일정·미완료 업무"],classes.map(c=>{
    const items=Vault.classItems(c).filter(x=>x.day===date&&!x.done).map(x=>x.title);
    const lessons=doc.lessons.filter(l=>l.day===date&&l.room===c).sort((a,b)=>a.period-b.period).map(l=>l.period+"교시 "+l.subject+(l.hold.length?" (확인 필요)":""));
    return [room(c),lessons.join(" · ")||"자료 없음",items.join(" · ")||"없음"]
   }))
  };$("compareDay").onchange=show;show()
 }
 function notify(){
  if(!ctx||!g().notify||!("Notification" in window)||Notification.permission!=="granted")return;
  const items=g().tasks.filter(t=>!t.done&&t.day&&days(t.day)>=0&&days(t.day)<=1&&t.notified!==today());
  if(items.length)try{new Notification("다음 교시",{body:"내일까지 마감인 업무 "+items.length+"건이 있습니다."});items.forEach(t=>t.notified=today());Vault.persist()}catch{}
 }
 setInterval(notify,60000);
 function hours(){
  openModal("교시별 시간 설정",`<p class="small">학교 시간에 맞춰 직접 설정하세요. 비워 둔 교시는 계산에서 제외합니다.</p><form id="bellForm">${range(Math.max(8,...doc.lessons.map(x=>x.period)),i=>`<div class="rowx"><b>${i+1}교시</b>${["start","end"].map((v,j)=>`<input type="time" aria-label="${i+1}교시 ${j?"종료":"시작"}" value="${esc(g().hours[i+1]?.[v])}">`).join("")}</div>`)}<button class="btn primary">적용</button></form>`);
  $("bellForm").onsubmit=e=>{e.preventDefault();const h={};let previous="";
   for(const [i,row] of [...e.target.querySelectorAll(".rowx")].entries()){
    const [start,end]=[...row.querySelectorAll("input")].map(x=>x.value);if(!start&&!end)continue;
    if(!start||!end||start>=end||start<previous)return toast("교시별 순서와 시작·종료 시각을 확인하세요.");
    h[i+1]={start,end};previous=end
   }
   g().hours=h;Vault.persist();$("modal").close();tick()
  }
 }
 function timer(){
  openModal("수업 타이머",`<output id="countdown" class="timer" aria-label="남은 시간"></output><div class="rowx"><label>시간(분)<input id="minutes" type="number" min="1" max="240" value="5"></label><button class="btn primary" id="startTimer">시작</button><button class="chip" id="stopTimer">초기화</button></div><p>창을 닫아도 이 탭에서 계속 작동합니다.</p>`);
  const run=()=>{
   const left=Math.max(0,Math.ceil((watchEnd-Date.now())/1000));
   if($("countdown"))$("countdown").value=timeString(Math.floor(left/60))+":"+timeString(left%60);
   if(!left&&watchEnd){clearInterval(watch);watchEnd=0;toast("설정한 수업 시간이 끝났습니다.")}
  };
  run();$("startTimer").onclick=()=>{if(!$("minutes").reportValidity()||!+$("minutes").value)return;watchEnd=Date.now()+60000*+$("minutes").value;clearInterval(watch);watch=setInterval(run,500);run()};
  $("stopTimer").onclick=()=>{clearInterval(watch);watchEnd=0;run()}
 }
 function checklist(){
  openModal("수업·행사 준비 목록",`<textarea id="items" aria-label="준비물" placeholder="한 줄에 하나씩 적으세요."></textarea>${inputField("readyDate","준비일","date",dayBase())}<button class="btn primary" id="itemsGo">할 일에 등록</button>`);
  $("itemsGo").onclick=()=>{const a=$("items").value.split("\n").map(x=>x.trim()).filter(Boolean);if(!a.length||!$("readyDate").value)return toast("준비물과 날짜를 적어 주세요.");for(const title of a)g().tasks.push({id:crypto.randomUUID(),title,day:$("readyDate").value,category:"준비물",priority:"보통"});finish()}
 }
 function rubric(){
  openModal("수행평가 기준표",`<p>한 줄에 평가 요소 | 배점 | 충족 기준을 적으세요.</p><textarea id="criteria" aria-label="평가 요소와 배점">${esc(g().criteria||"근거 제시 | 40 | 타당한 근거 두 가지 제시\n과정 설명 | 40 | 풀이 과정이 명확함\n표현 | 20 | 단위를 정확히 사용함")}</textarea><div id="criteriaView"></div><button class="btn primary" id="criteriaSave">저장하고 복사</button>`);
  let txt;
  $("criteria").oninput=()=>{
   const a=$("criteria").value.trim().split("\n").map(l=>l.split("|").map(x=>x.trim()));
   if(a.some(r=>r.length!==3||!r[0]||!r[2]||!(+r[1]>0)||!isFinite(r[1]))){$("criteriaView").textContent="요소·배점·기준을 모두 확인하세요.";$("criteriaSave").disabled=true;return}
   $("criteriaSave").disabled=false;const total=a.reduce((n,r)=>n+Number(r[1]),0);
   txt=a.map(r=>r.join("\t")).join("\n")+"\n총점 "+total;
   $("criteriaView").innerHTML=table(["요소","배점","기준"],a)+"총점 "+total+"점";
  };$("criteria").oninput();$("criteriaSave").onclick=()=>{g().criteria=$("criteria").value;Vault.persist();copyText(txt)}
 }
 function finish(){
  Vault.persist();$("modal").close();if(page==="home")home();if(page==="calendar")calendarView.redraw();toast("개인 작업 공간에 반영했습니다.")
 }
 function edit(key,d={},day=dayBase()){
  const items=g()[key],task=key==="tasks";
  openModal((task?"할 일":"개인 일정")+(d.id?" 수정":" 추가"),`<p class="small">현재 학급의 개인 기록입니다. 학교의 공식 자료는 바뀌지 않습니다.</p><form id="eventEditor">
   ${inputField("itemName","제목","text",d.title||"",'required maxlength="120"')}
   <div class="split">${inputField("itemDay",task?"마감일":"날짜","date",d.day||day,'required min="1900-01-01" max="2199-12-31"')}<label>유형<select id="category">${opts(["개인","수업","공문","평가","행사","준비물"],d.category||"개인")}</select></label></div>
   <div class="split"><label>중요도<select id="priority">${opts(["보통","높음"],d.priority||"보통")}</select></label>
   ${!d.id?`<label>반복<select id="repeat">${opts([0,1,7,14],0,n=>n?n+"일마다":"반복 안 함")}</select></label>`:""}</div>
   ${d.id?"":inputField("repeatN","횟수 (첫날 포함)","number",4,'min="1" max="52" required')}
   <label>업무 담당 · 준비물 · 메모<textarea id="note" maxlength="2000">${esc(d.note||"")}</textarea></label><p role="status" class="caution" id="conflicts"></p>
   <div class="rowx"><button class="btn primary">저장</button>${d.id?'<button type="button" id="delItem" class="lite danger">삭제</button>':""}</div></form>`);
  $("itemDay").oninput=()=>{const a=[...doc.events,...booked()].filter(x=>x.day===$("itemDay").value&&x.id!==d.id);$("conflicts").textContent=a.length?"같은 날짜에 등록된 일정 · "+a.map(x=>x.title).join(", "):""};$("itemDay").oninput();
  if(d.id)$("delItem").onclick=()=>{if(confirm("이 항목을 삭제할까요?")){items.splice(items.findIndex(t=>t.id===d.id),1);log("삭제",d);finish()}};
  $("eventEditor").onsubmit=e=>{
   e.preventDefault();const repeat=+$("repeat")?.value||0;
   const next={title:$("itemName").value.trim(),category:$("category").value,priority:$("priority").value,day:$("itemDay").value,note:$("note").value};
   if(!next.title)return toast("제목을 적어 주세요.");
   if(d.id){const original=items.find(t=>t.id===d.id);log("수정 전",original);Object.assign(original,next,{notified:null});log("수정",original)}
   else for(let i=0;i<(repeat?+$("repeatN").value:1);i++){
    const add={...next,id:crypto.randomUUID(),day:plus(next.day,i*repeat)};items.push(add);log("추가",add)
   }
   finish()
  }
 }
 function log(op,x){g().logs.unshift([new Date().toLocaleString("ko-KR"),op,x.day,x.title].join(" · "));g().logs.length=Math.min(80,g().logs.length)}
 function agenda(rows,mon,day,paint,select){
  if(!$("extraCal")){
   $("calendar").insertAdjacentHTML("afterbegin",`<div id="extraCal" class="rowx"><select id="agendaView" aria-label="달력 보기">${opts(["month","day","week","term"],view,k=>({month:"월간",week:"주간 목록",day:"일간 목록",term:"학기 목록"})[k])}</select><select id="filterGrade" aria-label="학년별 일정"><option value="">전체 학년</option>${opts(Array.from({length:info.max_grade},(_,i)=>i+1),filter,x=>x+"학년")}</select><input id="eventSearch" type="search" aria-label="일정 검색" value="${esc(query)}" placeholder="행사·준비물 검색"><button id="log" class="lite">변경 이력</button></div><div id="agenda"></div>`);
   $("eventSearch").oninput=e=>{query=e.target.value.trim();paint()};
   $("agendaView").onchange=e=>{view=e.target.value;paint()};
   $("filterGrade").onchange=e=>{filter=e.target.value;paint()};
   $("log").onclick=()=>openModal("개인 일정 변경 이력",g().logs.map(x=>`<p>${esc(x)}</p>`).join("")||"변경 기록이 없습니다.");
  }
  const holder=$("agenda");
  let a=day,b=day;
  if(view==="term"){[a,b]=term(day)}
  if(view==="week"){a=monday(day);b=plus(a,6)}
  holder.hidden=view==="month";
  $("monthCells").closest(".cal-grid")?.classList.toggle("list-view",!holder.hidden);
  if(holder.hidden)return;
  const id=JSON.stringify([Vault.scope(),a,b]);
  if(ctx.mode==="neis"&&view!=="day"&&(a<mon+"-01"||b.slice(0,7)>mon)&&rangeKey!==id){
   rangeKey=id;semesterRows=null;
   const needs=[];for(let x=a.slice(0,7);x<=b.slice(0,7);x=plus(x+"-01",32).slice(0,7))needs.push(x);
   Promise.all(needs.map(month=>call("calendar",{level,school_id:ctx.school_id,grade:ctx.grade,month}))).then(rs=>{
    if(rangeKey!==id)return;
    semesterRows=rs.flatMap(r=>r.events);if(rs.some(r=>!["ok","empty"].includes(r.sources.SchoolSchedule.status)))toast("일부 월을 확인하지 못했습니다.");paint()
   }).catch(()=>{if(rangeKey===id){semesterRows=[];holder.textContent="일부 월을 조회할 수 없습니다. 월별로 다시 확인하세요."}})
  }
  const outside=[...(id===rangeKey&&semesterRows||[]),...doc.events,...booked()].filter(e=>e.day.slice(0,7)!==mon&&matches(e));
  const list=[...new Map([...rows,...outside].filter(e=>e.day>=a&&e.day<=b).map(e=>[[e.day,e.title,e.source].join("|"),e])).values()].sort((x,y)=>x.day.localeCompare(y.day));
  
  holder.innerHTML=`<div class="rowx"><button data-pick="${plus(a,-1)}" class="chip">← 이전</button><input aria-label="조회할 기준일" id="agendaDay" type="date" min="1900-01-01" max="2199-12-31" value="${day}"><button data-pick="${plus(b,1)}" class="chip">다음 →</button></div><p>${a} – ${b} · ${list.length}건 ${id===rangeKey&&!semesterRows?"다른 달 조회 중":"· 등록 누락 가능"}</p>`+list.map(e=>`<button class="eventLine" data-pick="${e.day}"><b>${md(e.day)}</b><span>${esc(e.title)} · ${esc(e.source)}</span></button>`).join("");
  $("agendaDay").onchange=e=>{if(e.target.value&&e.target.checkValidity())select(e.target.value)};
  holder.onclick=e=>{const el=e.target.closest("[data-pick]");if(el)select(el.dataset.pick)}
 }
 function term(d){
  const y=Number(d.slice(0,4))-Number(d.slice(5,7)<"03");
  return d<y+"-08-01"?[y+"-03-01",y+"-07-31"]:[y+"-08-01",plus((y+1)+"-03-01",-1)]
 }
 function matches(e){return (!filter||!e.grades.length||e.grades.includes(Number(filter))||e.source==="개인")&&(!query||[e.title,e.note].join(" ").includes(query))}
 function details(d){
  $("dayDetails").insertAdjacentHTML("beforeend",`<h3>급식</h3>${meal(d)}<button class="btn neutral block" id="personalAdd">이날에 일정 추가</button>`);
  $("personalAdd").onclick=()=>edit("events",{},d)
 }
 $("stage").addEventListener("click",e=>{
  const t=e.target.closest("button");if(!t)return;
  const a=t.dataset;
  if(a.go)handleNav(a.go);
  if(a.file)Vault.open(Vault.active().find(x=>x.id===a.file));
  if(a.day){handleNav("calendar");calendarView.go(a.day)}
  if(a.editTask||a.personal){
   const id=a.editTask||a.personal,key=g().tasks.some(x=>x.id===id)?"tasks":"events";edit(key,g()[key].find(x=>x.id===id))
  }
  if(t.hasAttribute("data-meal")){openContext("neis");$("includeMeals").checked=true}
 });
 function leave(){clearInterval(clock);rangeKey="";semesterRows=null;if(page==="calendar"){query="";filter="";view="month"}}
 return {home,leave,details,booked,edit,matches,agenda,term,today,due,monday}
})();
