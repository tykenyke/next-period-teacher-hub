"use strict";
const Desk=(()=>{
 let clock,view="month",query="",filter="",semesterRows=null,rangeKey="";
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
  const saved=doc.sources?.mealServiceDietInfo?.archived_at;
  const note=saved?'<p class="small">'+esc(saved.slice(0,10))+' 보관본 · 최신 식단을 확인하세요.</p>':"";
  return m.length?note+m.map(x=>`<p><b>${esc(x.meal)}</b>　${esc(x.dishes.join(" · "))}</p>`).join(""):ctx.mode==="neis"&&!ctx.include_meals?'<button class="chip" data-meal>급식 함께 조회</button>':"<p>조회된 식단이 없습니다.</p>"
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
  $("desk").innerHTML=`<div class="overview"><article class="panel dayHead"><div><small>오늘 · 한국 시각</small><h2>${md(today())} <time id="now"></time></h2><p id="nextLesson"></p></div><div class="rowx"><button id="reorder" class="chip">화면 배치</button><button id="clockSetup" class="chip">교시 설정</button></div></article>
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
   <article class="panel"><h2>수업 준비</h2><div class="rowx"><button class="chip" id="compareRooms">학급별 일정 비교</button><button class="chip" id="rubric">평가 기준표</button><button class="chip" id="checkList">준비물 목록</button><button class="chip" data-go="week">주간 안내장</button></div></article></div></div>`;
  const stacks=[...$("desk").querySelectorAll(".stack")],order=Vault.options.order||0;
  if(order===1)stacks[0].before(stacks[1]);if(order===2)stacks[0].before(stacks[2]);
  $("reorder").onclick=()=>{
   openModal("첫 번째로 볼 업무",'<label>맨 앞에 배치할 묶음<select id="firstCard">'+opts([0,1,2],order,i=>["시간표와 수업","할 일과 문서","일정과 도구"][i])+'</select></label><button id="applyCard" class="btn primary">적용</button>');
   $("applyCard").onclick=()=>{Vault.options.order=+$("firstCard").value;Vault.savePrefs();$("modal").close();home();$("reorder").focus()}
  };
  $("compareRooms").onclick=compare;
  drawTasks();tick();clearInterval(clock);clock=setInterval(tick,15000);
  $("addTask").onclick=()=>edit("tasks");$("addDate").onclick=()=>edit("events");
  $("clockSetup").onclick=hours;$("deskDocs").onclick=()=>Vault.library();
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
 // Tools live only in this tab, scoped to the current school and class.
 const toolsButton=document.createElement("button");
 toolsButton.id="classTools";toolsButton.className="lite";toolsButton.textContent="수업 도구";
 toolsButton.setAttribute("aria-haspopup","dialog");$("saveState").before(toolsButton);
 let toolbox,toolScope,timerTick;
 function syncTools(){
  if(toolbox&&(!ctx||Vault.scope()!==toolScope)){
   clearInterval(timerTick);toolbox.remove();toolbox=null;toolsButton.textContent="수업 도구"
  }
 }
 toolsButton.onclick=()=>{
  syncTools();
  openModal("수업 도구","");
  if(!toolbox){toolScope=Vault.scope();toolbox=createTools()}
  $("modalBody").append(toolbox);
  toolbox.querySelector('[aria-pressed="true"]').focus({preventScroll:true})
 };
 function createTools(){
  const panel=document.createElement("div");
  panel.className="class-tools";
  const by=id=>panel.querySelector("#"+id);
  panel.innerHTML=`
   <div class="tool-nav" role="group" aria-label="수업 도구 선택">
    <button data-tool="timer" aria-pressed="true">타이머</button><button data-tool="numbers" aria-pressed="false">번호 뽑기</button>
    <button data-tool="seats" aria-pressed="false">자리 배치</button><button data-tool="lots" aria-pressed="false">룰렛·제비</button>
   </div>
   <form id="timerTool">
    <div class="tool-screen"><div role="timer" aria-label="남은 시간" id="countdown">05:00</div><p id="timerState" role="status">준비</p></div>
    <div class="tool-fields"><label>분<input id="minutes" type="number" min="0" max="240" value="5" required></label>
     <label>초<input id="seconds" type="number" min="0" max="59" value="0" required></label></div>
    <div class="tool-row" id="timerQuick">${[30,60,180,300].map(s=>`<button type="button" class="chip" data-time="${s}">${s<60?s+"초":s/60+"분"}</button>`).join("")}</div>
    <div class="tool-row"><button class="btn primary" id="startTimer">시작</button><button class="chip" type="button" id="stopTimer">초기화</button></div>
    <p class="small">이 탭에서 창을 닫거나 업무를 바꿔도 계속됩니다. 학급을 바꾸거나 새로고침하면 종료됩니다.</p>
   </form>
   <form id="numberTool" hidden>
    <div class="tool-fields"><label>마지막 번호<input id="lastNumber" type="number" min="1" max="100" value="25" required></label>
     <label>제외할 번호<input id="skipNumbers" inputmode="text" placeholder="예) 3, 15"></label></div>
    <p class="small" id="numberHint">1번부터 마지막 번호까지 한 명씩 중복 없이 뽑습니다.</p>
    <div id="pickPanel">
     <div class="tool-screen"><output id="pickedNumber">?</output><p id="pickedHistory"></p></div>
     <div class="tool-row"><button class="btn primary">번호 뽑기</button><button type="button" id="resetNumbers" class="chip">기록 초기화</button></div>
    </div>
    <div id="seatPanel" hidden>
     <label>한 줄의 자리 수<input id="seatColumns" type="number" min="1" max="8" value="5" required></label>
     <button class="btn primary block">무작위 자리 배치</button>
     <div id="seatResult" hidden><p>칠판</p><div id="seatGrid"></div></div>
    </div>
    <p class="caution" id="numberMessage" role="status"></p>
   </form>
   <form id="lotTool" hidden>
    <label>선택지 · 한 줄에 하나씩<textarea id="lotItems" rows="4" maxlength="1200">1모둠\n2모둠\n3모둠\n4모둠</textarea></label>
    <p class="small">이름 대신 번호를 쓰세요. 룰렛은 매번 전체에서, 제비는 남은 항목에서 뽑습니다.</p>
    <div class="tool-row"><button class="btn primary" id="spinWheel">룰렛 돌리기</button><button type="button" class="chip" id="drawLot">제비뽑기</button></div>
    <div id="wheelFrame" hidden><div id="toolWheel" aria-hidden="true"></div></div>
    <output class="tool-screen" id="lotResult">선택지를 적고 뽑아 보세요.</output>
    <p id="lotHistory"></p><button type="button" hidden id="resetLots" class="lite">제비 기록 초기화</button>
   </form>`;
  let tab="timer";
  for(const button of panel.querySelectorAll("[data-tool]"))button.onclick=()=>{
   tab=button.dataset.tool;
   for(const b of panel.querySelectorAll("[data-tool]"))b.setAttribute("aria-pressed",String(b===button));
   by("timerTool").hidden=tab!=="timer";by("numberTool").hidden=!["numbers","seats"].includes(tab);
   by("lotTool").hidden=tab!=="lots";by("pickPanel").hidden=tab!=="numbers";
   by("seatPanel").hidden=by("seatColumns").disabled=tab!=="seats";
   by("numberMessage").textContent="";
   by("numberHint").textContent=tab==="seats"?"1번부터 마지막 번호까지 섞어 칠판 쪽부터 배치합니다.":"1번부터 마지막 번호까지 한 명씩 중복 없이 뽑습니다."
  };
  setupTimer(by);setupNumbers(by);setupLots(by);
  return panel
 }
 function setupTimer(by){
  let until=0,left=0,finished=false;
  const m=by("minutes"),s=by("seconds");
  const duration=()=>60*Number(m.value)+Number(s.value);
  function render(){
   const running=until>0,paused=!running&&left>0;
   const value=finished?0:left||duration();
   const label=timeString(Math.floor(value/60))+":"+timeString(value%60);
   by("countdown").textContent=m.validity.valid&&s.validity.valid&&value<=14400?label:"--:--";
   by("timerState").textContent=running?"진행 중":paused?"일시정지":finished?"시간 종료":"준비";
   by("startTimer").textContent=running?"일시정지":paused?"이어하기":finished?"다시 시작":"시작";
   const lock=running||paused;
   m.disabled=s.disabled=lock;
   for(const b of by("timerQuick").children)b.disabled=lock;
   toolsButton.textContent="수업 도구"+(lock?" · "+label+(paused?" 정지":""):finished?" · 종료":"")
  }
  function update(){
   const was=left;
   left=Math.max(0,Math.ceil((until-Date.now())/1000));
   if(!left){clearInterval(timerTick);until=0;finished=true;toast("설정한 수업 시간이 끝났습니다.")}
   if(was!==left||finished)render()
  }
  m.oninput=s.oninput=()=>{finished=false;s.setCustomValidity("");render()};
  for(const b of by("timerQuick").children)b.onclick=()=>{
   m.value=Math.floor(+b.dataset.time/60);s.value=+b.dataset.time%60;m.oninput()
  };
  by("timerTool").onsubmit=e=>{
   e.preventDefault();
   if(until){update();clearInterval(timerTick);until=0;render();return}
   left=left||duration();
   if(left<1||left>14400){left=0;s.setCustomValidity("1초부터 240분까지 지정하세요.");s.reportValidity();return}
   finished=false;until=Date.now()+left*1000;render();timerTick=setInterval(update,250)
  };
  by("stopTimer").onclick=()=>{
   if((left||finished)&&!confirm("타이머를 처음 설정한 시간으로 되돌릴까요?"))return;
   clearInterval(timerTick);until=left=0;finished=false;
   s.setCustomValidity("");render()
  }
 }
 function setupNumbers(by){
  let picked=[],pool="";
  const last=by("lastNumber"),skip=by("skipNumbers"),msg=by("numberMessage");
  function reset(){
   picked=[];by("pickedNumber").value="?";by("pickedHistory").textContent=""
  }
  by("resetNumbers").onclick=()=>{if(picked.length&&confirm("지금까지 뽑은 번호 기록을 모두 지울까요?"))reset()};
  by("numberTool").oninput=()=>{by("seatResult").hidden=true;msg.textContent=""};
  by("numberTool").onsubmit=e=>{
   e.preventDefault();msg.textContent="";
   const excluded=skip.value.trim().split(/[,，\s]+/).filter(Boolean);
   if(excluded.some(v=>!/^\d+$/.test(v)||+v<1||+v>+last.value)){msg.textContent="제외할 번호를 범위 안에서 쉼표로 구분하세요.";return}
   const skipSet=new Set(excluded.map(Number));
   const numbers=Array.from({length:+last.value},(_,i)=>i+1).filter(n=>!skipSet.has(n));
   if(!numbers.length){msg.textContent="참여할 번호를 하나 이상 남겨 주세요.";return}
   if(!by("seatPanel").hidden){
    const grid=by("seatGrid");
    for(let i=numbers.length-1;i>0;i--){
     const j=Math.floor(Math.random()*(i+1));[numbers[i],numbers[j]]=[numbers[j],numbers[i]]
    }
    grid.style.gridTemplateColumns="repeat("+by("seatColumns").value+",minmax(0,1fr))";
    grid.innerHTML=numbers.map(n=>"<span>"+n+"</span>").join("");
    by("seatResult").hidden=false;
    msg.textContent=numbers.length+"명 배치 완료";return
   }
   if(pool!==numbers.join()){
    if(picked.length&&!confirm("번호 범위가 바뀌었습니다. 기존 뽑기 기록을 지우고 다시 시작할까요?"))return;
    pool=numbers.join();reset()
   }
   const remaining=numbers.filter(n=>!picked.includes(n));
   if(!remaining.length){msg.textContent="모두 뽑았습니다. 기록을 초기화하면 다시 뽑을 수 있습니다.";return}
   const selected=remaining[Math.floor(Math.random()*remaining.length)];picked.push(selected);
   by("pickedNumber").value=selected+"번";
   by("pickedHistory").textContent="남은 인원 "+(remaining.length-1)+"명 · 뽑은 순서 "+picked.join(", ")
  }
 }
 function setupLots(by){
  const items=by("lotItems"),frame=by("wheelFrame"),wheel=by("toolWheel"),result=by("lotResult");
  let drawn=[],lastList="";
  const reset=()=>{drawn=[];by("lotHistory").textContent="";by("resetLots").hidden=true;result.value="선택지를 적고 뽑아 보세요."};
  by("resetLots").onclick=()=>{if(confirm("제비뽑기 기록을 모두 지울까요?"))reset()};
  items.oninput=()=>{frame.hidden=true;result.value="선택지를 적고 뽑아 보세요."};
  const choices=()=>items.value.split("\n").map(x=>x.trim()).filter(Boolean);
  by("drawLot").onclick=()=>{
   const list=choices();
   if(list.length<2){result.value="선택지를 두 개 이상 적어 주세요.";return}
   if(lastList!==list.join("\n")){
    if(drawn.length&&!confirm("선택지가 바뀌었습니다. 기존 제비 기록을 지우고 다시 뽑을까요?"))return;
    reset();lastList=list.join("\n")
   }
   frame.hidden=true;
   const bag=list.map((_,i)=>i).filter(i=>!drawn.includes(i));
   if(!bag.length){result.value="모두 뽑았습니다.";return}
   const i=bag[Math.floor(Math.random()*bag.length)];drawn.push(i);
   result.value=list[i];by("lotHistory").textContent="남은 제비 "+(bag.length-1)+"장 · 뽑은 순서 "+drawn.map(j=>list[j]).join(", ");
   by("resetLots").hidden=false
  };
  by("lotTool").onsubmit=e=>{
   e.preventDefault();
   const list=choices();
   if(list.length<2||list.length>12){result.value="룰렛은 선택지 2~12개로 돌릴 수 있습니다.";return}
   const index=Math.floor(Math.random()*list.length),step=360/list.length,angle=1440-(index+.5)*step;
   const colors=["#c0ecdc","#e0e5ff","#ffe5af","#f4d3df","#cfeaf7"];
   wheel.style.background="conic-gradient("+list.map((_,i)=>colors[i===list.length-1&&!(i%5)?1:i%5]+" "+(step*i)+"deg "+(step*(i+1))+"deg").join(",")+")";
   wheel.innerHTML=list.map((text,i)=>{
    const a=(i+.5)*step*Math.PI/180;
    return `<strong style="left:${50+34*Math.sin(a)}%;top:${50-34*Math.cos(a)}%">${esc(Array.from(text).slice(0,list.length>8?2:3).join(""))}</strong>`
   }).join("");
   for(const label of wheel.children)label.style.transform="translate(-50%,-50%) rotate("+(-angle)+"deg)";
   frame.hidden=false;result.value="돌리는 중…";
   result.scrollIntoView({block:"nearest"});
   items.disabled=by("spinWheel").disabled=by("drawLot").disabled=by("resetLots").disabled=true;
   wheel.style.transform="rotate("+angle+"deg)";
   wheel.animate([{transform:"rotate(0deg)"},{transform:wheel.style.transform}],
    {duration:matchMedia("(prefers-reduced-motion: reduce)").matches?0:1450,easing:"cubic-bezier(.12,.55,.17,1)"}).finished.catch(()=>{}).then(()=>{
     result.value=list[index];items.disabled=by("spinWheel").disabled=by("drawLot").disabled=by("resetLots").disabled=false
    })
  }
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
  if(d.id)$("delItem").onclick=()=>{const i=items.findIndex(t=>t.id===d.id);if(i>=0&&confirm((task?"할 일":"개인 일정")+" ‘"+d.title+"’을 정말 삭제하시겠습니까?")){items.splice(i,1);log("삭제",d);finish()}};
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
 function leave(){queueMicrotask(syncTools);clearInterval(clock);rangeKey="";semesterRows=null;if(page==="calendar"){query="";filter="";view="month"}}
 return {home,leave,details,booked,edit,matches,agenda,term,today,due,monday}
})();
