"use strict";
// 업무 화면의 조회 기간을 그대로 두고, 달력을 넘길 때에는 학사일정만 조회한다.
const calendarView=(()=>{
 let mon="",focusDay="",filter="all",rows=[],meta,stamp="",ticket=0,scope="";
 const pad=n=>String(n).padStart(2,"0");
 const key=d=>d.slice(0,7);
 const first=()=>mon+"-01";
 const end=()=>iso(new Date(Date.UTC(Number(mon.slice(0,4)),Number(mon.slice(5)),0)));
 const prettyMonth=()=>mon.slice(0,4)+"년 "+Number(mon.slice(5))+"월";
 const failed=()=>ctx.mode==="neis"&&!!meta&&!["ok","empty"].includes(meta.status);
 const fetchedAt=()=>stamp.slice(0,16).replace("T"," ");
 const describe=e=>e.applies==="unknown"?"대상 학년 확인 필요":e.grades.length===info.max_grade?"전교생":e.grades.join("·")+"학년";
 const type=e=>/휴업|공휴|휴교|휴무|대체휴일|방학중/.test(e.kind+e.title)?"holiday":e.applies==="unknown"?"unsure":e.applies==="no"?"other":"mine";
 const visible=()=>[...rows,...Desk.booked().filter(e=>key(e.day)===mon)].filter(e=>(filter==="all"||e.applies!=="no")&&Desk.matches(e));
 const btn=(id,label,ico)=>'<button type="button" class="cal-icon" id="'+id+'" title="'+label+'" aria-label="'+label+'">'+icon(ico)+'</button>';
 const selectDay=(day,jump=false)=>{
  focusDay=day;
  for(const b of $("monthCells").querySelectorAll("[data-date]")){
   b.setAttribute("aria-pressed",String(b.dataset.date===day));b.tabIndex=b.dataset.date===day?0:-1;
   if(jump&&b.dataset.date===day)b.focus({preventScroll:true});
  }
  details();Desk.agenda(visible(),mon,focusDay,paint,go);
 };
 function showForm(){
  $("calendar").innerHTML='<div class="cal-page">'+
  '<div class="cal-bar"><div class="cal-step">'+btn("monthPrev","이전 달","left")+
  '<label class="cal-picker" for="monthPicker"><strong id="monthHeading"></strong>'+icon("down")+'<input type="month" aria-label="연도와 월 선택" id="monthPicker" min="1900-01" max="2199-12"></label>'+
  btn("monthNext","다음 달","right")+'<button id="today" class="cal-action">오늘</button><button id="workMonth" class="cal-action">조회 기간</button></div>'+
  '<div class="cal-buttons"><div class="cal-filters" role="group" aria-label="대상 필터"><button data-scope="all">전교 일정</button><button data-scope="grade">'+ctx.grade+'학년</button></div>'+
  (ctx.mode==="neis"?btn("monthRefresh","학사일정 새로고침","reset"):"")+btn("exportCal","선택 월의 일정 저장 (.ics)","save")+btn("printCal","학사일정 인쇄","print")+'</div></div>'+
  '<div class="cal-meta" id="calMeta" role="status"></div>'+
  '<div class="cal-area"><div class="cal-surface"><div class="cal-days" aria-hidden="true">'+Array.from("일월화수목금토",x=>'<span>'+x+'</span>').join("")+'</div>'+
  '<div id="monthCells" class="cal-cells" role="group" aria-labelledby="monthHeading"></div>'+
  '<div class="cal-legend"><span class="mine">우리 학년</span><span class="other">다른 학년</span><span class="holiday">휴일·휴업</span><span class="unsure">학년 미정</span></div></div>'+
  '<div class="cal-detail" id="dayDetails" aria-live="polite"></div></div>'+
  '<div class="cal-foot" id="monthSource"></div></div>';
  $("monthPrev").onclick=()=>move(-1);$("monthNext").onclick=()=>move(1);
  $("today").onclick=()=>go(info.date);
  $("workMonth").onclick=()=>go(ctx.start);
  $("monthPicker").onchange=ev=>{if(ev.target.validity.valid&&/^\d{4}-\d{2}$/.test(ev.target.value))go(ev.target.value+"-01");else ev.target.value=mon};
  $("monthPicker").onclick=ev=>{try{ev.target.showPicker()}catch{}};
  if($("monthRefresh"))$("monthRefresh").onclick=()=>draw(true);
  $("exportCal").onclick=downloadCalendar;
  $("printCal").onclick=()=>window.print();
  for(const b of $("calendar").querySelectorAll("[data-scope]"))b.onclick=()=>{filter=b.dataset.scope;paint()};
  $("monthCells").onclick=ev=>{
   const b=ev.target.closest("[data-date]");if(!b)return;selectDay(b.dataset.date)
  };
  $("monthCells").onkeydown=ev=>{
   const offset={ArrowRight:1,ArrowLeft:-1,ArrowUp:-7,ArrowDown:7}[ev.key];
   if(!offset||!ev.target.closest("[data-date]"))return;
   ev.preventDefault();const next=plus(focusDay,offset);
   if(key(next)===mon)selectDay(next,true);else go(next,true)
  };
 }
 function go(day,jump=false){
  if(key(day)<"1900-01"||key(day)>"2199-12")return;
  if(key(day)===mon){selectDay(day,jump);return}
  mon=key(day);focusDay=day;draw(false,jump)
 }
 function move(delta){
  const d=new Date(first()+"T00:00:00Z");
  d.setUTCMonth(d.getUTCMonth()+delta);
  go(iso(d));
 }
 function sourceMessage(){
  if(ctx.mode==="demo")return "가상 학사일정은 2026년 4월 13~24일만 제공됩니다.";
  if(ctx.mode==="manual")return "직접 입력한 일정만 표시합니다. 업무 조회 기간을 바꾸려면 상단 날짜를 누르세요.";
  if(!meta)return "나이스에서 학사일정을 조회하고 있습니다.";
  if(meta.status==="empty")return "이달의 나이스 학사일정이 등록되어 있지 않습니다.";
  if(meta.status==="archive")return "실시간 조회 실패 · "+fetchedAt()+" 기준 나이스 학사일정 보관본입니다. 최신 공지와 대조하세요.";
  if(meta.status==="stale")return "새로고침 실패 · "+fetchedAt()+"에 조회한 이전 학사일정입니다. 변경 여부를 확인하세요.";
  if(meta.status==="window")return "월간 조회 실패 · "+fetchedAt()+"에 조회한 "+meta.start+" ~ "+meta.end+" 기간의 학사일정만 표시합니다.";
  if(meta.status!=="ok"){
   const why=meta.status==="upstream"?"나이스 연결 지연":statusLabels[meta.status]||"연결 확인 필요";
   return why+" · "+prettyMonth()+" 학사일정을 확인하지 못했습니다. "+(meta.status==="busy"?"잠시 후 다시 조회해 주세요.":"일정 유무는 아직 알 수 없습니다.");
  }
  return "나이스 학사일정 "+meta.rows+"건"+(meta.invalid?" 중 형식이 불완전한 "+meta.invalid+"건 제외":"");
 }
 function detailLine(e){
  const note=e.note&&e.note!==e.title?'<p>'+esc(e.note)+'</p>':"";
  return '<li class="'+type(e)+'"><strong>'+esc(e.title)+'</strong><small>'+esc(describe(e))+(e.kind&&e.kind!=="해당없음"?" · "+esc(e.kind):"")+' · '+esc(e.source)+'</small>'+note+(e.source==="개인"?'<button class="lite" data-personal="'+esc(e.id)+'">수정</button>':"")+'</li>';
 }
 function details(){
  const day=focusDay;
  const current=visible().filter(e=>e.day===day);
  const outside=day<ctx.start||day>ctx.end;
  const lessons=outside?[]:doc.lessons.filter(r=>r.day===day&&r.room===ctx.room);
  const dayLabel=md(day).replace(" (","일 (").replace("/","월 ");
  const otherCount=rows.filter(e=>e.day===day&&!current.includes(e)).length;
  const uncertain=ctx.mode==="neis"&&(!meta||failed());
  const empty=uncertain?(meta?"최신 학사일정을 확인하지 못했습니다.":"조회 중입니다."):outside&&ctx.mode!=="neis"?"입력한 기간 밖입니다.":"표시할 일정이 없습니다.";
  let html='<div class="selected-head"><h2>'+esc(dayLabel)+'</h2>'+(day===info.date?'<span class="pill">오늘</span>':"")+'</div>'+
    '<h3>학사일정'+(current.length||!uncertain?' <b>'+current.length+'</b>':'')+'</h3>'+
    (current.length?'<ul class="cal-events">'+current.map(detailLine).join("")+'</ul>':'<p class="cal-muted">'+empty+'</p>')+
    (otherCount?'<p class="cal-muted">필터로 숨긴 '+(filter==="grade"&&rows.filter(e=>e.day===day&&!current.includes(e)).every(e=>e.applies==="no")?"다른 학년":"학교")+' 일정 '+otherCount+'건</p>':"");
  html+='<div class="day-periods"><h3>'+esc(ctx.grade+"학년 "+room(ctx.room))+' 시간표</h3>';
  if(lessons.length){
   html+='<ol>'+lessons.map(l=>'<li><b>'+l.period+'교시</b><span>'+esc(l.subject)+'</span>'+(l.hold.length?'<small>확인 필요</small>':"")+'</li>').join("")+'</ol>';
  }else html+='<p class="cal-muted">'+(outside?'시간표 조회 기간 밖입니다.':'조회된 교시가 없습니다.')+'</p>';
  if(!outside)html+='<button id="startWeek" class="btn outline block">'+icon("send")+'이날부터 주간 안내장</button>';
  else if(ctx.mode==="neis")html+='<button class="btn outline block" id="useDate">이 날짜로 조회 설정</button>';
  else if(ctx.mode==="demo")html+='<button class="btn outline block" id="backDemo">예시 기간으로 이동</button>';
  html+='</div>';
  $("dayDetails").innerHTML=html;Desk.details(day);
  if($("startWeek"))$("startWeek").onclick=()=>{
   const prior=forms.week??(ctx.mode==="demo"?LEVELS[level].examples.week:{});
   Studio.startWeek(prior,day)
  };
  if($("useDate"))$("useDate").onclick=()=>{
   openContext("neis");$("from").value=day;
   const t=plus(day,6);const march=new Date(day+"T00:00:00Z").getUTCFullYear()+"-03-01";
   $("to").value=day<march&&t>=march?plus(march,-1):t;
  };
  if($("backDemo"))$("backDemo").onclick=()=>go(ctx.start)
 }
 function paint(){
  const list=visible(),slots=new Map();
  for(const e of list){if(!slots.has(e.day))slots.set(e.day,[]);slots.get(e.day).push(e)}
  const left=new Date(first()+"T00:00:00Z").getUTCDay(),days=Number(end().slice(8));
  let html="";
  for(let i=0;i<Math.ceil((days+left)/7)*7;i++){
   const n=i-left+1;
   if(n<1||n>days){html+='<span class="out-month" aria-hidden="true">'+Number(plus(first(),n-1).slice(8))+'</span>';continue}
   const day=mon+"-"+pad(n),events=slots.get(day)||[],today=day===info.date;
   const sub=events.map((e,i)=>'<span class="cal-badge '+type(e)+(i>=2?' print-extra':'')+'" title="'+esc(e.title)+'">'+esc(e.title)+'</span>').join("");
   const label=[md(day),...events.map(e=>e.title+" "+describe(e))].join(" · ");
   html+='<button type="button" data-date="'+day+'" aria-description="'+esc(label)+'" '+(today?'aria-current="date" ':"")+'aria-pressed="'+(day===focusDay)+'" tabindex="'+(day===focusDay?0:-1)+'"><b>'+n+'</b><span class="cal-chips">'+sub+(events.length>2?'<span class="cal-more">+'+(events.length-2)+'</span>':"")+'</span></button>';
  }
  $("monthCells").innerHTML=html;
  for(const b of $("calendar").querySelectorAll("[data-scope]"))b.setAttribute("aria-pressed",String(filter===b.dataset.scope));
  const count=failed()?(list.length?"  ·  확인 가능한 일정 "+list.length+"건":""):meta||ctx.mode!=="neis"?"  ·  "+list.length+"건 표시":"";
  $("calMeta").textContent=doc.school.name+"  ·  "+sourceMessage()+count;
  $("calMeta").classList.toggle("cal-warn",failed());
  if(failed()){
   const retry=document.createElement("button");
   retry.type="button";retry.id="retryMonth";retry.className="cal-action";retry.textContent="다시 조회";
   retry.onclick=()=>{$("monthRefresh").focus();draw(true)};
   $("calMeta").append(" ",retry);
  }
  $("exportCal").disabled=!list.length;$("printCal").disabled=ctx.mode==="neis"&&(!meta||failed()&&!list.length);
  $("monthSource").textContent=(ctx.mode==="neis"?"SchoolSchedule"+(stamp?" · "+fetchedAt()+" 조회 (한국 시각)":"")+(meta?.loaded?" · "+labelDate(meta.loaded)+" 적재":"")+"  |  ":"")+
   "등록 내역이 없어도 행사가 있을 수 있습니다. 학년 미정 일정은 두 필터에 모두 표시됩니다.";
  details();Desk.agenda(list,mon,focusDay,paint,go);
 }
 async function draw(fresh=false,jump=false){
  const seq=++ticket;
  rows=doc.events.filter(e=>key(e.day)===mon&&(ctx.mode!=="neis"||e.source==="교사"));
  meta=null;stamp="";
  $("monthHeading").textContent=prettyMonth();$("monthPicker").value=mon;
  $("monthPrev").disabled=mon==="1900-01";$("monthNext").disabled=mon==="2199-12";
  if($("monthRefresh"))$("monthRefresh").disabled=true;
  paint();if(jump)selectDay(focusDay,true);
  if(ctx.mode!=="neis")return;
  try{
   const response=await call("calendar"+(fresh?"?fresh=true":""),{level,school_id:ctx.school_id,grade:ctx.grade,month:mon});
   if(seq!==ticket)return;
   if(response.month!==mon||response.school.id!==ctx.school_id||response.level!==level||response.grade!==ctx.grade)throw Error("학교 및 기간 확인");
   meta=response.sources.SchoolSchedule;
   if(["ok","empty","stale","archive"].includes(meta.status)){
    rows=[...rows,...response.events];stamp=response.fetched;
   }
  }catch{if(seq===ticket)meta={status:"network"}}
  if(seq!==ticket)return;
  // A separate school lookup may already cover part of this month. Keep
  // manual entries separate and never represent a partial range as complete.
  if(["network","upstream","busy","unavailable","api"].includes(meta.status)
    &&doc.school.id===ctx.school_id&&doc.level===level&&doc.grade===ctx.grade
    &&["ok","stale"].includes(doc.sources.SchoolSchedule?.status)
    &&Date.now()-Date.parse(doc.fetched)<86400000){
   const known=doc.events.filter(e=>e.source==="NEIS"&&key(e.day)===mon&&e.day>=doc.start&&e.day<=doc.end);
   if(known.length){
    rows.push(...known);stamp=doc.fetched;
    meta={status:"window",start:doc.start>first()?doc.start:first(),end:doc.end<end()?doc.end:end()};
   }
  }
  const keep=$("monthCells").contains(document.activeElement);
  $("monthRefresh").disabled=false;paint();if(keep)selectDay(focusDay,true)
 }
 function downloadCalendar(){
  const lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Next Period//School Dates//KO","CALSCALE:GREGORIAN"];
  const safe=v=>String(v).replace(/\\/g,"\\\\").replace(/\r\n|\r|\n/g,"\\n").replace(/[,;]/g,"\\$&");
  const compact=s=>s.replaceAll("-","");
  const now=new Date().toISOString().replace(/[-:]/g,"").slice(0,15)+"Z";
  const occurrence=new Map();
  for(const e of visible()){
   const day=compact(e.day);
   const basis=[day,doc.school.id||doc.school.name,e.title,e.grades,e.source,e.note||""].join("|");
   let code=0;
   for(const c of basis)code=(Math.imul(code,31)+c.codePointAt(0))>>>0;
   const num=(occurrence.get(code)||0)+1;occurrence.set(code,num);
   lines.push("BEGIN:VEVENT","UID:"+level+"-"+day+"-"+code+"-"+num+"@nextperiod.local","DTSTAMP:"+now,
    "DTSTART;VALUE=DATE:"+day,"DTEND;VALUE=DATE:"+compact(plus(e.day,1)),
    "SUMMARY:"+safe((ctx.mode==="demo"?"[예시] ":e.source==="NEIS 보관본"?"[보관본 "+stamp.slice(0,10)+"] ":"")+e.title),
    "DESCRIPTION:"+safe(doc.school.name+" · "+describe(e)+" · "+e.source+(e.note?"\n"+e.note:"")),"END:VEVENT");
  }
  lines.push("END:VCALENDAR");
  const bytes=new TextEncoder();
  const folded=lines.map(line=>{
   let str="",len=0;
   for(const c of line){const n=bytes.encode(c).length;if(len+n>75){str+="\r\n ";len=1}str+=c;len+=n}
   return str;
  }).join("\r\n")+"\r\n";
  const url=URL.createObjectURL(new Blob([folded],{type:"text/calendar;charset=utf-8"}));
  const a=document.createElement("a");a.href=url;a.download=doc.school.name+"_학사일정_"+mon+".ics";a.click();
  setTimeout(()=>URL.revokeObjectURL(url),8000)
 }
 function leave(){ticket++;$("calendar").replaceChildren()}
 function reset(){leave();scope="";mon="";filter="all"}
 function open(){
  const next=[level,ctx.mode,ctx.school_id,ctx.grade,ctx.start,ctx.end].join("|");
  if(!mon||scope!==next){
   scope=next;filter="all";focusDay=ctx.start<=info.date&&info.date<=ctx.end?info.date:ctx.start;mon=key(focusDay);
  }
  showForm();draw()
 }
 return {open,leave,reset,go,redraw:paint};
})();
