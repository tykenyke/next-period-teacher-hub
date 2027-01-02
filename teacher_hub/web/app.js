"use strict";
const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const shapes = {
 home:"M3 10 12 3l9 7v11h-6v-7H9v7H3z",folder:"M2 6h7l2 2h11v12H2zM2 7V4h7l2 2h9v2",
 tune:"M3 6h6m4 0h8M3 12h12m4 0h2M3 18h3m4 0h11M9 4h4v4H9zM15 10h4v4h-4zM6 16h4v4H6z",search:"M17 17l5 5M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
 warning:"M10.25 4.05a2 2 0 0 1 3.5 0l8.1 14.1A1.9 1.9 0 0 1 20.2 21H3.8a1.9 1.9 0 0 1-1.65-2.85zM12 9v5m0 3v.15",
 exam:"M5 3h14v18H5zM8 8h8M8 12h2m3 0h3m-8 4h2m3 0h3",
 switch:"M4 8h16l-4-4M20 16H4l4 4",forward:"M4 12h16m-7-7 7 7-7 7",left:"m15 6-6 6 6 6",
 bars:"M4 4v16h16 M8 15h10 M8 10h7 M8 5h12",
 book:"M12 6C9 3 5 4 2.5 4.5V19c3-.5 6-.5 9.5 1 3.5-1.5 6.5-1.5 9.5-1V4.5C18 4 15 3 12 6Zm0 0v14",
 clipboard:"M9 5H6a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-3M9 3h6v4H9zM8.5 12h7M8.5 16h4",
 checkfile:"M14 3H5v18h14V8Zm0 0v5h5M8 14l2.5 2.5L16 11",
 send:"m3 10 18-7-7 18-3-8-8-3Zm8 3L21 3",
 calendar:"M4 5h16v16H4zM4 10h16M8 3v4m8-4v4M8 14h1m3 0h1m3 0h1m-9 3h1m3 0h1",
 school:"m2 10 10-7 10 7M4 9v12h16V9m-11 12v-6h6v6M11 10h2",
 down:"m6 9 6 6 6-6",right:"m9 6 6 6-6 6",x:"M6 6l12 12M6 18 18 6",menu:"M3 6h18M3 12h18M3 18h18",
 lock:"M6 10h12a1 1 0 0 1 1 1v9H5v-9a1 1 0 0 1 1-1M8 10V7a4 4 0 0 1 8 0v3M12 14v2",
 grid:"M3 4h18v16H3zM3 10h18M3 15h18M9 10v10m6-10v10",
 reset:"M4 11a8 8 0 1 1 2 6M4 5v6h6",check:"m4 12 5 5L20 6",
 spark:"M10 3q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9Zm9 0v6m-3-3h6m-3 10v4m-2-2h4",
 copy:"M9 8h11v13H9zM5 16H4V3h11v1",save:"M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
 print:"M6 8V3h12v5M6 17H3V9h18v8h-3M6 14h12v7H6zm11-3h1",
 help:"M12 2a10 10 0 1 1 0 20 10 10 0 1 1 0-20ZM9 9a3 3 0 1 1 5 2c-1 1-2 1-2 3m0 3v.1",
 info:"M12 2a10 10 0 1 1 0 20 10 10 0 1 1 0-20Zm0 9v6m0-10v.1",
};
const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="'+shapes[name]+'"/></svg>';
document.querySelectorAll("[data-ico]").forEach(el=>el.innerHTML=icon(el.dataset.ico));
const pages={
 home:["오늘의 업무","수업과 마감, 이어서 할 일을 한곳에서 확인하세요."],
 calendar:["학사일정 달력","학교 전체 일정과 우리 학년 행사를 월별로 확인하세요."],
 plan:["반별 진도 조정","같은 과목의 수업 기회를 반별로 살펴보고 공동 수업안을 준비하세요.","수업 설정","AI 수업안 만들기","시수만 계산"],
 exam:["시험지 만들기","과목별 양식과 문항 구성을 정하고 시험지와 정답·해설을 따로 출력하세요.","시험지 설정","AI로 시험지 만들기","기본 시험지 만들기"],
 worksheet:["학습지 만들기","수업에 맞는 문제를 만들고 학생용 학습지와 교사용 정답을 따로 인쇄하세요.","학습지 설정","AI로 학습지 만들기","기본 학습지 만들기"],
 memo:["공문 마감 관리","제출 대상과 정정 기한을 읽고, 학급 수업일을 기준으로 안내·회수 일정을 잡으세요.","공문 내용","AI로 할 일 추출","날짜와 수업일만 점검"],
 notice:["가정통신문 점검","행사일과 신청 기한을 구분하고, 학년·교시·급식을 대조하세요.","발송 전 원문","AI로 문맥까지 점검","공개 자료로 점검"],
 week:["주간 안내장","학년 행사와 우리 반의 교시를 모아 보호자용 안내문을 준비하세요.","안내 범위","AI 안내장 만들기","일정으로 초안 만들기"]
};
const middleExamples={
 plan:{topic:"일차함수의 기울기와 그래프의 관계를 이해하고, 두 점의 좌표로 기울기를 구한다.",subject:"수학",required:6},
 worksheet:{subject:"수학",unit:"일차함수",content:"기울기, y절편, 함숫값"},
 memo:{text:"2학년 담임교사는 진로 활동 계획서를 2026년 4월 17일까지 반드시 제출해야 합니다.\n정정: 제출 기한은 2026년 4월 21일로 연장합니다."},
 notice:{text:"2학년 현장체험학습은 2026년 4월 16일(수) 3교시에 실시합니다.\n신청서 제출 마감은 2026년 4월 14일(화)입니다."},
 week:{text:"가정에서 현장체험학습 준비물을 함께 확인해 주세요.",anchor:"2026-04-13"}
};
const elementaryExamples={
 plan:{topic:"같은 크기의 종이를 접어 이등변삼각형의 두 밑각의 크기를 비교하고, 그 이유를 설명한다.",subject:"수학",required:6},
 worksheet:{subject:"수학",unit:"분수의 덧셈과 뺄셈",content:"분모가 같은 분수의 덧셈, 분모가 같은 분수의 뺄셈"},
 memo:{text:"4학년 담임은 독서 나눔 활동 계획서를 2026년 4월 17일까지 제출해 주세요.\n정정 안내에 따라 최종 제출 기한은 2026년 4월 21일입니다."},
 notice:{text:"4학년 현장체험학습을 2026년 4월 17일(금)에 진행합니다.\n참가 동의서는 2026년 4월 14일(화)까지 제출해 주세요."},
 week:{text:"독서 나눔에 소개할 책 한 권과 현장체험학습 준비물을 함께 확인해 주세요.",anchor:"2026-04-13"}
};
const highExamples={
 plan:{topic:"등차수열의 일반항을 구하고, 등차수열의 합을 이용하여 문제를 해결한다.",subject:"대수",required:6},
 worksheet:{subject:"대수",unit:"등차수열",content:"일반항, 공차, 수열의 합"},
 memo:{text:"2학년 담임교사는 선택과목 희망 조사 결과를 2026년 4월 17일까지 제출해 주세요.\n정정: 제출 기한은 2026년 4월 21일로 연장합니다."},
 notice:{text:"2학년 진로 탐구 발표회가 2026년 4월 16일(목) 3교시에 열립니다.\n참가 신청 마감은 2026년 4월 14일(화)입니다."},
 week:{text:"선택과목 설명회에서 질문할 내용과 진로 탐구 발표 자료를 준비해 주세요.",anchor:"2026-04-13"}
};
const LEVELS={elementary:{title:"초등학교",grade:4,examples:elementaryExamples,book:"/web/elementary25.html",presets:"/web/elementary-presets.json"},
 middle:{title:"중학교",grade:2,examples:middleExamples,book:"/web/cases25.html",presets:"/web/case-presets.json"},
 high:{title:"고등학교",grade:2,examples:highExamples,book:"/web/high25.html",presets:"/web/high-presets.json"}};
const demoFor=schoolLevel=>({level:schoolLevel,mode:"demo",school_id:"",grade:LEVELS[schoolLevel].grade,room:"1",start:"2026-04-13",end:"2026-04-24",custom_name:"",manual_lessons:"",manual_events:""});
let page="plan", info, ctx, level, doc, result=null, forms={}, version=0, busy=false, toastTimer;
let navigation=0;
const workspaces=new Map();
const levelButtons=[...document.querySelectorAll("[data-level]")];
const iso = d=>d.toISOString().slice(0,10);
const plus = (s,k)=>{const t=new Date(s+"T00:00:00Z");t.setUTCDate(t.getUTCDate()+k);return iso(t)};
const pretty = s=>s.replaceAll("-",". ");
const md = s=>Number(s.slice(5,7))+"/"+Number(s.slice(8,10))+" ("+"일월화수목금토"[new Date(s+"T00:00:00Z").getUTCDay()]+")";
const room = c=>/반$/.test(c)?c:c+"반";
const opts=(values,sel,fn=t=>t)=>values.map(t=>'<option value="'+esc(t)+'" '+(String(sel)===String(t)?"selected":"")+'>'+esc(fn(t))+'</option>').join("");
const shortDate=s=>s.slice(0,4)+"."+s.slice(5,7)+"."+s.slice(8,10);
function toast(t){
 $("toast").textContent=t;$("toast").hidden=false;
 clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").hidden=true,3500)
}
let requestController;
async function call(url,payload,signal){
 if(window.publicHub)return window.publicHub.call(url,payload,signal);
 const cfg=payload===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Teacher-Client":"local"},body:JSON.stringify(payload)};
 const r=await fetch("/api/"+url,{...cfg,signal:signal?AbortSignal.any([signal,AbortSignal.timeout(payload?.ai?600000:95000)]):AbortSignal.timeout(95000)});
 const data=await r.json();
 if(!r.ok)throw new Error(data.error||"처리 중 문제가 발생했습니다.");
 return data;
}
const statusLabels={busy:"조회 한도",upstream:"응답 지연",unavailable:"연결 불가",ok:"조회",empty:"미등록",manual:"직접 입력",demo:"예시",network:"연결 실패",no_key:"키 없음",mismatch:"자료 불일치",partial:"누락 감지",format:"형식 오류",api:"응답 오류"};
const apiTitles={mealServiceDietInfo:"급식",classInfo:"학급",SchoolSchedule:"학사일정",hisTimetable:"시간표",misTimetable:"시간표",elsTimetable:"시간표"};
function dataStatus(){
 const causes=new Map(Object.entries({
  DNS:"나이스 서버 주소를 찾을 수 없습니다",TIMEOUT:"나이스 응답 시간이 초과되었습니다",
  TLS_VERIFY:"나이스 서버 인증서 확인에 실패했습니다",TLS:"나이스 보안 연결에 실패했습니다",
  NON_JSON:"나이스가 예상과 다른 형식으로 응답했습니다",RESET:"나이스 연결이 끊겼습니다",
  REFUSED:"나이스 연결이 거부되었습니다",CONNECTION:"나이스 서버에 연결할 수 없습니다",
  HTTP_5XX:"나이스 서버가 오류를 반환했습니다"
 }));
 const reasons=new Set();
 const relayed=new Set();
 const summary=Object.entries(doc.sources).map(([k,v])=>{
  if(v.status==="network"&&causes.has(v.diagnostic))reasons.add(causes.get(v.diagnostic));
  for(const reason of v.live_relay||[])if(causes.has(reason))relayed.add(causes.get(reason));
  const count=k.endsWith("Timetable")?v.rows-(v.closed_slots||0)-(v.invalid||0)-(v.duplicates||0):v.rows;
  const label=statusLabels[v.status]||"확인 필요";
  const total=Number(count||0).toLocaleString()+"건";
  if(["ok","demo"].includes(v.status))return apiTitles[k]+" "+total;
  return apiTitles[k]+" "+label+(v.status==="partial"?" "+total:"");
 }).join(" · ");
 const route=relayed.size?" · 직접 조회 중 "+[...relayed].join(". ")+". 보조 경로로 나이스를 실시간 조회했습니다.":"";
 const sources=Object.values(doc.sources);
 const direct=sources.some(v=>v.official_origin)&&!relayed.size&&sources.every(v=>["ok","empty"].includes(v.status));
 return summary+(direct?" · 나이스 공식 서버 직접 조회 완료 (PC 중계 없음)":"")+route+(reasons.size?" · "+[...reasons].join(". ")+". 잠시 후 학교 자료를 다시 조회하세요.":"");
}
function header(){
 $("levelTitle").textContent=LEVELS[level].title+" 교사 업무 도우미";
 $("casebook").title=LEVELS[level].title+" 25개교 사례집";
 $("schoolLabel").textContent=doc.school.name;
 $("classLabel").textContent=ctx.grade+"학년 "+room(ctx.room);
 $("dateLabel").textContent=shortDate(ctx.start)+" – "+shortDate(ctx.end);
 $("sourceLabel").className="pill"+(ctx.mode==="demo"?" warm":"");
 $("sourceLabel").textContent=({demo:"예시 자료",manual:"직접 입력",neis:"NEIS 조회"})[ctx.mode]+(ctx.mode!=="manual"&&(doc.manual.events||doc.manual.lessons)?" + 보완":"");
 $("change").textContent=ctx.mode==="demo"?"학교 연결":"학교 변경";
 const noRoom=ctx.mode==="neis"&&!doc.classes.includes(ctx.room);
 $("alert").classList.remove("neis-ok");
 $("alert").hidden=!(ctx.mode==="neis"||ctx.mode==="manual"&&!doc.lessons.length&&!doc.events.length);
 $("alert").innerHTML=(noRoom?esc(room(ctx.room))+'은(는) 목록에서 찾지 못했습니다. 상단에서 반 이름을 다시 확인하세요.<br>':'')+esc(dataStatus())+(doc.unassigned?.length?'<br>학급 미지정 수업 '+doc.unassigned.length+'건은 시수에서 제외했습니다. 시간표·일정 보기에서 확인하세요.':'')+'<br>비어 있는 자료는 <button id="fixData"><u>직접 보완</u></button>할 수 있습니다. 빈 시간표가 휴업을 뜻하지는 않습니다.';
 $("fixData").onclick=()=>openData("manual");Support.dataAlert();
 const sources=Object.values(doc.sources);
 if(ctx.mode==="neis"){
  const ok=sources.every(s=>["ok","empty"].includes(s.status));
  $("sourceLabel").textContent=(ok?"NEIS 조회 ":"NEIS 확인 필요 ")+(doc.fetched||"").slice(11,19)
    +(doc.manual.events||doc.manual.lessons?" + 보완":"");
  $("alert").classList.toggle("neis-ok",ok&&!noRoom);
  const retry=document.createElement("button");
  retry.type="button";retry.id="reloadSchool";retry.className="chip";retry.textContent="학교 자료 다시 조회";
  retry.onclick=async()=>{
   const target=ctx;
   retry.disabled=true;retry.textContent="학교 자료 조회 중…";
   try{
    const data=await call("context?fresh=true",target);
    if(ctx!==target||!retry.isConnected||data.school.id!==target.school_id||data.grade!==target.grade||data.level!==target.level||data.start!==target.start||data.end!==target.end)return;
    doc=data;header();
    if(page==="plan"&&!busy){
     const values=formValues(),scope=values.scope?.filter(c=>data.classes.includes(c));
     forms.plan={...values,scope:scope?.length?scope:data.classes};
     handleNav(page,false);
    }else if(page==="calendar")calendarView.open();
    else if(page==="home")Desk.home();
    else toast("학교 자료를 다시 조회했습니다. 최신 결과를 보려면 다시 실행하세요.");
   }catch{
    if(ctx!==target||!retry.isConnected)return;
    $("alert").classList.remove("neis-ok");
    $("sourceLabel").textContent="재조회 실패 · 이전 조회 "+(doc.fetched||"").slice(11,19);
    if(page==="plan"&&!busy)clearResult("학교 자료를 다시 조회해 주세요.");
    toast("학교 자료를 갱신하지 못했습니다. 화면의 건수는 이전 조회 결과입니다.");
   }
   finally{retry.disabled=false;retry.textContent="학교 자료 다시 조회"}
  };
  $("alert").append(" ",retry);
 }
 if(window.publicHub)window.publicHub.status($("status"));
 else $("status").innerHTML=["neis","ai"].map((key,i)=>'<span><b class="'+(info.available[key]?'on':'')+'"></b>'+(i?'GPT':'NEIS')+(info.available[key]?'':' 미설정')+'</span>').join("");
}
const isPaper=()=>page==="worksheet"||page==="exam";
const draftKey=()=>page+"Draft";
function formValues(){
 if(isPaper())return Studio.values(worksheetView.read());
 const v={};
 for(const id of ["topic","subject","text","anchor","required"]){
  if($(id))v[id]=id==="required"?Number($(id).value):$(id).value;
 }
 if($("chips"))v.scope=[...$("chips").querySelectorAll("input:checked")].map(x=>x.value);
 return Studio.values(v);
}
function clearResult(msg="입력 내용을 확인한 뒤 실행하세요."){
 result=null;
 $("out").innerHTML='<div class="empty">'+icon(["memo","notice"].includes(page)?"checkfile":"book")+'<strong>'+esc(msg)+'</strong><p>결과가 이곳에 표시됩니다.</p></div>';
 $("resultBadge").hidden=true;
 ["download","copy","print"].forEach(k=>$(k).disabled=true);
}
function renderForm(){
 const s=pages[page], ctxExample=ctx.mode==="demo";
 const values=forms[page]??(ctxExample?LEVELS[level].examples[page]:null)??{};
 $("title").textContent=s[0];document.title=s[0]+" · "+LEVELS[level].title+" · 다음 교시";$("subtitle").textContent=s[1];$("formTitle").textContent=s[2];
 $("aiRun").querySelector("span").textContent=s[3];$("localRun").querySelector("span").textContent=s[4];
 $("aiRun").disabled=!info.available.ai;$("formError").hidden=true;
 const model=info.model==="gpt-6.3-astra"?"GPT-6.3 Astra":info.model;
 const provider=(window.publicHub?"다음 교시 서버를 거쳐 ":"")+(model?"OpenAI("+model+")":"OpenAI");
 const aiDisabledReason=window.publicHub?.aiDisabledReason||"AI 서비스가 설정되지 않았습니다. 기본 기능은 계속 사용할 수 있습니다.";
 $("privacy").querySelector("span").textContent=info.available.ai?"AI 실행 시 본문과 필요한 수업 정보가 "+provider+"로 전송됩니다. 이름·연락처 등 개인정보는 먼저 지워 주세요.":aiDisabledReason;
 const field=(id,title,box,extra="")=>'<div class="field"><label for="'+id+'">'+title+'</label>'+box+(extra?'<small>'+extra+'</small>':'')+'</div>';
 let fields="";
 const timetableSubject=values.subject|| (doc.subjects.includes("수학")?"수학":doc.subjects[0]||"수학");
 const subject=field("subject","교과목",'<input id="subject" required maxlength="80" autocomplete="off" list="subjects" value="'+esc(timetableSubject)+'"><datalist id="subjects">'+opts(doc.subjects,"")+'</datalist>');
 const anchor=(label,optional=false)=>field("anchor",label,'<input type="date" id="anchor" '+(!optional?'required min="'+ctx.start+'" max="'+ctx.end+'"':'')+' value="'+esc(values.anchor??(optional?"":ctx.start))+'">', optional?"직접 정한 날짜가 AI 판독보다 우선합니다.":"");
 if(isPaper()){
  fields=worksheetView.fields(values,timetableSubject,field);
  if(info.available.ai)$("privacy").querySelector("span").textContent="AI로 만들면 출제 조건이 "+provider+"로 전송됩니다. 개인정보는 적지 마세요.";
 }
 if(page==="plan"){
  fields='<div class="split planform">'+subject+field("required","목표 차시",'<div class="stepper"><button id="minus" type="button" aria-label="목표 차시 줄이기">−</button><input id="required" type="number" required min="1" max="1500" value="'+esc(values.required||6)+'"><button id="plus" type="button" aria-label="목표 차시 늘리기">+</button></div>')+'</div>';
  const selected=values.scope||doc.classes;
  fields+='<div class="field"><div class="flex"><span class="fieldname">비교할 학급</span><button type="button" id="toggleAll" class="subtle">전체 선택</button></div><div class="chips" id="chips">'+doc.classes.map(c=>'<label><input type="checkbox" value="'+esc(c)+'" '+(selected.includes(c)?"checked":"")+'><span>'+icon("check")+esc(room(c))+'</span></label>').join("")+'</div></div>';
 }
 if(page==="plan")fields+=field("topic","학습 목표",'<textarea id="topic" rows="4" maxlength="1000" placeholder="이 기간에 함께 다룰 핵심 내용을 적어 주세요.">'+esc(values.topic)+'</textarea>');
 if(page==="week")fields=anchor("안내 시작일 <small>최대 7일</small>");
 if(["week","memo","notice"].includes(page)){
  const names={week:"담임 전달 사항 <small>선택</small>",memo:"공문 원문",notice:"가정통신문 원문"};
  const documents=["memo","notice"].includes(page);
  fields+=field("text",names[page],'<textarea id="text" rows="'+(documents?9:5)+'" maxlength="12000" '+(page==="week"?"":"required")+' placeholder="'+(documents?"일정, 대상과 제출 방법을 포함한 문장을 붙여넣으세요.":"직접 확인한 준비물이나 전달 사항만 입력하세요.")+'">'+esc(values.text)+'</textarea>'+(documents?'<label class="pdf" for="pdf">PDF 본문 불러오기<input id="pdf" type="file" accept="application/pdf,.pdf"></label>':""),documents?"텍스트 PDF만 지원합니다. 추출 후 표와 날짜를 확인하세요.":"");
 }
 if(page==="notice")fields+='<div class="meal-guide"><strong>급식도 함께 점검하기</strong><p>학교를 연결하고 한 줄에 날짜와 끼니를 적으세요. 메뉴는 ‘4월 16일 중식 메뉴: 카레라이스’처럼 한 가지씩 확인할 수 있어요.</p>'+(level==="middle"?'<a href="/web/notice-checks.html" target="_blank" rel="noopener">실제 통신문과 나이스 대조 보기 ↗</a>':"")+'</div>';
 if(page==="memo")fields+=anchor("공식 마감일 <small>선택</small>",true);
 $("fields").innerHTML=fields;
 if(isPaper())worksheetView.bind();
 Studio.mount(values);
 if($("pdf"))$("pdf").onchange=readPDF;
 if($("required")){
  const step=n=>{$("required").value=Math.min(1500,Math.max(1,Number($("required").value)+n));dirty()};
  $("minus").onclick=()=>step(-1);$("plus").onclick=()=>step(1);
  $("toggleAll").onclick=()=>{const inputs=[...$("chips").querySelectorAll("input")],next=!inputs.every(x=>x.checked);inputs.forEach(x=>x.checked=next);dirty()};
  updateAll();
 }
 clearResult();
}
function updateAll(){
 if($("toggleAll"))$("toggleAll").textContent=$("chips").querySelector("input:not(:checked)")?"전체 선택":"전체 해제";
}
async function readPDF(){
 const file=$("pdf").files[0],area=$("text"),prior=area.value;
 if(!file)return;
 if(file.size>7000000)return toast("7MB 이하의 PDF를 선택하세요.");
 try{
  let data;
  if(window.publicHub){
   toast("이 기기에서 PDF를 읽고 있습니다.");
   data=await call("pdf",file);
  }else{
   const r=await fetch("/api/pdf",{method:"POST",headers:{"X-Teacher-Client":"local","Content-Type":"application/pdf"},body:file});
   data=await r.json();if(!r.ok)throw Error(data.error);
  }
  if(!area.isConnected||area.value!==prior)return toast("입력이 변경되어 내용을 덮어쓰지 않았습니다.");
  if(prior&&!confirm("현재 본문을 PDF에서 읽은 글로 바꿀까요?"))return;
  if(area.isConnected){Vault.capture(true);area.value=data.text;dirty();toast(data.pages+"쪽을 불러왔습니다. 날짜와 순서를 확인하세요.")}
 }catch(err){toast(err.message)}
}
function dirty(){
 Vault.schedule();Studio.abort();
 if(isPaper()){delete forms[draftKey()];worksheetView.hint()}
 $("caseHint").hidden=true;
 updateAll();version++;busy=false;
 $("aiRun").disabled=!info.available.ai;$("localRun").disabled=false;
 $("formError").hidden=true;
 if(result||$("out").querySelector(".spin"))clearResult("입력이 바뀌었습니다. 다시 실행하세요.");
}
$("fields").addEventListener("input",dirty);
function correctionHTML(item,index){
 const c=item.correction;
 return `<div class="item bad date-error">
   <div class="flex"><strong>${icon("warning")}${esc(item.label)}</strong><span class="pill bad">${esc(item.tag)}</span></div>
   <div class="date-compare">
    <div><span>통신문에 적힌 날짜</span><del>${esc(c.before)}</del></div>
    ${icon("forward")}
    <div><span>${esc(c.source)}</span><b>${esc(c.after)}</b></div>
   </div>
   <p>${esc(c.reason)} <strong>${esc(c.action)}</strong></p>
   ${item.details.length?'<p class="date-details">'+esc(item.details.join("\n"))+'</p>':""}
   <div class="date-actions">
    <button type="button" class="btn" data-fix-date="${index}">날짜 수정 후 다시 점검</button>
    <button type="button" class="btn ghost" data-view-schedule>${icon("calendar")}학사일정 확인</button>
   </div>
  </div>`;
}

function bindCorrections(response){
 const corrections=response.sections.flatMap(s=>s.items).filter(it=>it.correction);
 for(const b of $("out").querySelectorAll("[data-fix-date]")){
  b.onclick=()=>{
   const c=corrections[Number(b.dataset.fixDate)].correction;
   const field=$("text"),text=field.value;
   // 서버가 앞뒤 공백을 뺀 유니코드 문자 수로 보낸 위치를 입력란의 UTF-16 위치로 바꾼다.
   const trimmed=text.trimStart();
   const start=text.length-trimmed.length+Array.from(trimmed).slice(0,c.start).join("").length;
   if(text!==forms.notice.text||!text.startsWith(c.raw,start)){
    dirty();return showError("본문이 달라졌습니다. 다시 점검한 후 수정하세요.");
   }
   field.setRangeText(c.replacement,start,start+c.raw.length,"select");
   dirty();
   toast("입력란의 행사일만 수정했습니다. 공개 자료로 다시 점검합니다.");
   execute(false);
  };
 }
 for(const b of $("out").querySelectorAll("[data-view-schedule]"))b.onclick=()=>openData("events");
}

function resultHTML(r){
 const fixes=[];
 const stats=r.stats.map(([name,value])=>'<div><span>'+esc(name)+'</span><b class="'+(value.length>6?'long':'')+'">'+esc(value)+'</b></div>').join("");
 let blocks="";
 for(const s of r.sections){
  let inside="";
  if(s.kind==="bars"){
   const limit=s.items[0].goal;
   inside='<div class="flex"><h3>'+esc(s.label)+'</h3><span class="goal">목표 '+limit+'차시</span></div>';
   inside+=s.items.map(x=>'<details class="bar"><summary><span>'+esc(x.label)+'</span><span class="track"><b class="'+x.tone+'" style="width:'+x.amount/x.max*100+'%"></b><i style="left:calc('+x.goal/x.max*100+'% - 1px)"></i></span><span>'+esc(x.tag)+'</span>'+icon("down")+'</summary><p>'+esc(x.body)+'</p></details>').join("");
   inside+='<p class="small">반별 막대를 누르면 후보 날짜와 교시를 볼 수 있습니다.</p>';
  }else{
   const rest=s.items.filter(it=>!it.correction);
   fixes.push(...s.items.filter(it=>it.correction));
   if(!rest.length)continue;
   inside='<h3>'+esc(s.label)+'</h3>';
   inside+=rest.map(it=>'<div class="item '+it.tone+'">'+(it.label||it.tag?'<div class="flex"><strong>'+esc(it.label)+'</strong>'+(it.tag?'<span class="pill '+it.tone+'">'+esc(it.tag)+'</span>':'')+'</div>':'')+(it.body?'<p>'+(page==="plan"?mathText(it.body):esc(it.body))+'</p>':'')+'</div>').join("");
  }
  blocks+='<div class="set '+s.kind+'">'+inside+'</div>';
 }
 const warnings=r.warnings.length?'<div class="notes">'+r.warnings.map(w=>'<p>'+esc(w)+'</p>').join("")+'</div>':'';
 const printHeading='<div class="printOnly">'+esc(doc.school.name+" · "+ctx.grade+"학년 · "+ctx.start+" ~ "+ctx.end)+'</div>';
 const heading=fixes.length?'<h3 class="result-title urgent" role="alert">'+esc(r.title)+'</h3>':'<h3 class="result-title">'+esc(r.title)+'</h3>';
 const details=fixes.length?fixes.map(correctionHTML).join("")+blocks+warnings:warnings+blocks;
 return printHeading+heading+'<p class="caption">'+esc(r.caption)+'</p><div class="stats'+(fixes.length?' with-errors':'')+'">'+stats+'</div>'+details+
  (r.letter?'<div class="share"><button class="btn outline" id="shareCopy">'+icon("copy")+"안내문만 복사"+'</button><button class="btn outline" id="shareFile">'+icon("save")+'배포용 TXT</button></div>':'')+
  '<div class="source">'+icon("info")+esc(r.source)+'</div>';
}
async function execute(ai=false,auto=false,confirmed=false){
 if(busy||!doc||["home","calendar"].includes(page))return;
 if(!$("editor").reportValidity())return;
 const v=formValues();forms[page]=v;
 if(v.scope&&!v.scope.length)return showError("비교할 반을 하나 이상 선택하세요.");
 if(ai&&page==="plan"&&!v.topic.trim())return showError("공동 수업안의 학습 목표를 입력해 주세요.");
 if(v.anchor==="")v.anchor=null;
 if(isPaper()&&!worksheetView.validate(v))return;
 if(ai&&window.publicHub&&!window.publicHub.readyForAI())return showError(window.publicHub.aiDisabledReason);
 if(ai&&!confirmed)return Studio.review(v);
 if(!auto)Vault.capture(true);
 const token=++version;
 requestController=new AbortController();
 const former=result;
 busy=true;$("formError").hidden=true;
 $("aiRun").disabled=true;$("localRun").disabled=true;
 clearResult();
 const message=isPaper()?"학년과 난이도에 맞춰 문항을 구성하고 있습니다.":ai?"근거와 입력 내용을 대조하고 있습니다.":"공개 자료와 교사 입력을 확인하고 있습니다.";
 $("out").innerHTML='<div class="empty"><span class="spin"></span>'+message+'</div>';
 try{
  Studio.progress(ai,v);
  const {layout,...request}=Studio.payload(v);
  const response=isPaper()?await call(page,{...request,level,ai},requestController.signal):await call("run",{...ctx,...request,service:page,ai},requestController.signal);
  if(token!==version)return;
  if(isPaper()){
   if(page==="exam")response.settings.layout=layout;
   forms[draftKey()]=response;
  }
  showResult(response);
  if(!auto){Vault.capture(true);Support.pane("result")}
  if(!auto&&window.innerWidth<796)document.querySelector(".result").scrollIntoView({block:"start"});
 }catch(err){
  if(token===version){if(former)showResult(former);else clearResult("입력 자료를 확인하세요.");Studio.failed(err,ai)}
 }finally{if(token===version){Studio.stop();busy=false;$("aiRun").disabled=!info.available.ai;$("localRun").disabled=false}}
}
function showResult(response){
 result=response;
 if(isPaper())worksheetView.show();
 else $("out").innerHTML=resultHTML(response);
 if(page==="notice")bindCorrections(response);
 $("resultBadge").hidden=false;$("resultBadge").textContent=response.ai==="manual"?"직접 출제":response.ai==="ok"?"AI 초안":response.ai==="local"?(isPaper()?"기본 문항":"로컬 계산"):"확인 필요";
 $("resultBadge").className="pill "+(response.ai==="ok"?"":response.ai==="local"?"muted":"warm");
 ["download","copy","print"].forEach(k=>$(k).disabled=k==="print"&&!!$("wsPrint")?.disabled);
 Studio.after(response);
 if($("shareCopy")){
  $("shareCopy").onclick=()=>copyText(response.letter);
  $("shareFile").onclick=()=>download(response.letter,"배포용");
 }
}
function showError(t){$("formError").textContent=t;$("formError").hidden=false}
async function copyText(t){
 try{await navigator.clipboard.writeText(t);toast("복사했습니다.")}
 catch{openModal("복사할 내용",'<textarea id="toCopy" rows="10" readonly>'+esc(t)+'</textarea>');$("toCopy").select()}
}
function download(t,kind){
 const url=URL.createObjectURL(new Blob(["\uFEFF",t],{type:"text/plain;charset=utf-8"}));
 const a=document.createElement("a");a.href=url;a.download=(isPaper()?kind:pages[page][0]+"_"+kind+"_"+ctx.start)+".txt";a.click();setTimeout(()=>URL.revokeObjectURL(url),8000)
}
$("copy").onclick=()=>result&&copyText(result.plain);
$("download").onclick=()=>result&&download(result.plain,isPaper()?worksheetView.filename():"검토용");
$("print").onclick=()=>result&&(isPaper()?worksheetView.print():window.print());
$("editor").onsubmit=e=>{e.preventDefault();execute(true)};
$("localRun").onclick=()=>execute(false);

let menuOrigin;
function toggleMenu(on){
 const was=$("sidebar").classList.contains("shown");
 if(on)menuOrigin=document.activeElement;
 $("sidebar").classList.toggle("shown",on);$("shade").hidden=!on;
 $("frame").inert=on;$("openMenu").setAttribute("aria-expanded",String(on));
 if(on)$("closeMenu").focus()
 else if(was)(menuOrigin?.getClientRects().length?menuOrigin:$("openMenu")).focus()
}
$("openMenu").onclick=()=>toggleMenu(true);
$("closeMenu").onclick=$("shade").onclick=()=>toggleMenu(false);
$("mobMenu").onclick=()=>toggleMenu(true);
document.addEventListener("keydown",e=>{
 if($("shade").hidden)return;
 if(e.key==="Escape")toggleMenu(false);
 if(e.key==="Tab"){
  const links=[...$("sidebar").querySelectorAll("a[href],button:not(:disabled)")].filter(x=>x.getClientRects().length);
  const edge=e.shiftKey?links[0]:links.at(-1);
  if(document.activeElement===edge||!$("sidebar").contains(document.activeElement)){e.preventDefault();(e.shiftKey?links.at(-1):links[0]).focus()}
 }
});
matchMedia("(max-width:1060px)").addEventListener("change",()=>toggleMenu(false));
function openModal(title,html,wide=false){
 toggleMenu(false);$("modalTitle").textContent=title;$("modalBody").innerHTML=html;$("modal").className=wide?"wide":"";
 if(!$("modal").open)$("modal").showModal();
 $("modal").scrollTop=0;
}
$("close").onclick=()=>$("modal").close();
$("modal").addEventListener("click",e=>{if(e.target===$("modal")){
 const r=$("modal").getBoundingClientRect();
 if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$("modal").close()
}});
function tabs(labels,current){
 return '<div class="tabs">'+Object.entries(labels).map(([id,label])=>'<button type="button" data-tab="'+id+'" aria-pressed="'+(id===current)+'">'+label+'</button>').join("")+'</div>'
}
function tabClick(cb){$("modalBody").querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>cb(b.dataset.tab))}
function handleNav(next,keep=true){
 $("caseHint").hidden=true;
 if(keep&&doc){Vault.flush();if($("fields").childElementCount)forms[page]=formValues()}
 Studio.abort();Desk.leave();
 page=next;version++;busy=false;
 if(keep&&level)history.replaceState(null,"",location.pathname+"?level="+level+"&page="+page);
 document.querySelectorAll("[data-page]").forEach(el=>{if(el.dataset.page===page)el.setAttribute("aria-current","page");else el.removeAttribute("aria-current")});
 toggleMenu(false);window.scrollTo(0,0);
 const calendar=page==="calendar";
 Vault.menu();Vault.suggest();Vault.favorite();Support.pane("form");
 $("desk").hidden=page!=="home";$("mobileTabs").hidden=calendar||page==="home";
 worksheetView.toolbar(isPaper());
 $("toolsPane").hidden=calendar||page==="home";$("calendar").hidden=!calendar;
 if(page==="home"){
  calendarView.leave();$("fields").replaceChildren();clearResult();Desk.home();return
 }
 $("localRun").disabled=false;
 if(calendar){
  $("title").textContent=pages.calendar[0];$("subtitle").textContent=pages.calendar[1];
  document.title="학사일정 달력 · "+LEVELS[level].title+" · 다음 교시";
  $("fields").replaceChildren();clearResult();calendarView.open();return;
 }
 calendarView.leave();
 renderForm();
 if(isPaper()&&forms[draftKey()])showResult(forms[draftKey()]);
 else if(((ctx.mode==="demo"||page==="exam")&&(!isPaper()||!forms[page]))||page==="plan"||page==="week")execute(false,true);
}
$("services").addEventListener("click",e=>{let b=e.target.closest("[data-page]");if(b&&doc){if(page!==b.dataset.page)handleNav(b.dataset.page);else toggleMenu(false)}});
$("reset").onclick=()=>{
 if(!confirm("현재 입력과 결과를 초기화하시겠습니까?\n저장하지 않은 수정 내용은 사라질 수 있습니다."))return;
 Vault.capture(true);if(forms._ids)delete forms._ids[page];delete forms[page];if(isPaper())delete forms[draftKey()];handleNav(page,false)
};
function niceError(e){
 if($("dialogError"))$("dialogError").textContent=e.message||String(e);
}
function inputField(id,label,type,val,extra=""){
 return '<div class="field"><label for="'+id+'">'+label+'</label><input type="'+type+'" id="'+id+'" value="'+esc(val)+'" '+extra+'></div>';
}
async function setWorkspace(next,btn,fresh=false,keep=false){
 const before=btn.textContent, parent=btn.closest("form")||$("modalBody");
 if(parent.classList.contains("is-busy"))return;
 const formState=()=>($("picked")?.textContent||"")+JSON.stringify([...parent.querySelectorAll("input,select,textarea")].map(e=>[e.id,e.value,e.checked]));
 const hold=formState();
 parent.classList.add("is-busy");btn.disabled=true;btn.textContent="자료를 읽고 있습니다…";
 try{
  const data=await call("context"+(fresh?"?fresh=true":""),next);
  if(!btn.isConnected||!$("modal").open)return;
  if(hold!==formState())return niceError("조회 중 조건이 바뀌었습니다. 현재 조건으로 다시 조회하세요.");
  Vault.flush();
  if(keep&&$("fields").childElementCount)forms[page]=formValues();
  if(!keep)forms={};
  if(keep)for(const v of Object.values(forms)){
   if(!v)continue;
   delete v.scope;
   if(v.anchor&&(v.anchor<next.start||v.anchor>next.end))delete v.anchor;
  }
  if(keep&&forms.week&&(ctx.start!==next.start||ctx.end!==next.end))Studio.weekChanged();
  ctx=next;doc=data;header();$("modal").close();calendarView.reset();handleNav(page,false);
  if(!$("alert").hidden&&ctx.mode==="manual"&&!ctx.manual_lessons&&!ctx.manual_events)openData("manual");
 }catch(e){niceError(e)}
 finally{parent.classList.remove("is-busy");btn.disabled=false;btn.textContent=before}
}
function openContext(tab=ctx.mode==="demo"?"neis":ctx.mode){
 if(!info)return;
 const same=tab===ctx.mode;
 let chosen=same?ctx.school_id:"";
 const first=same?ctx.start:info.date;
 let last=same?ctx.end:plus(first,13);
 if(first.slice(5)<"03-01"&&last.slice(5)>="03-01")last=plus(first.slice(0,4)+"-03-01",-1);
 const regional=Object.entries(info.offices).map(([k,v])=>'<option value="'+k+'">'+esc(v)+'</option>').join("");
 let html=tabs({neis:"학교 검색",manual:"직접 입력",demo:"예시 자료"},tab);
 if(tab==="demo"){
  html+='<div class="details"><h3>예시'+LEVELS[level].title+' '+LEVELS[level].grade+'학년</h3><p>2026년 4월 13일~24일의 가상 시간표와 가상 문서를 사용합니다. 실제 학교 자료와 구분됩니다. 예시 전환 시 현재 입력이 초기화됩니다.</p></div><button id="demoApply" class="btn primary block">예시 학급 열기</button><div class="dialogError" id="dialogError"></div>';
  openModal("학교와 학급 설정",html);tabClick(openContext);
  $("demoApply").onclick=()=>setWorkspace(demoFor(level),$("demoApply"));return;
 }
 html+='<form id="schoolForm">';
 if(tab==="neis"){
  html+='<div class="search"><select aria-label="교육청" id="regional"><option value="">전국</option>'+regional+'</select><input type="search" id="query" aria-label="학교 검색" autocomplete="off" placeholder="학교명, 주소 또는 학교 코드"></div><div class="flex"><span class="hint" id="numResults"></span><button type="button" class="subtle" id="refresh">'+icon("reset")+'목록 갱신</button></div><div id="matches" aria-label="검색 결과"></div><p id="picked" class="choice"></p>';
 }else{
  html+=inputField("freeName","학교명","text",ctx.mode==="manual"?ctx.custom_name:"",'placeholder="직접 입력 학교" maxlength="80"')+'<p class="small">학교 코드가 없어도 가능합니다. 다음 화면에서 교시·일정을 직접 입력하세요.</p>';
 }
 html+='<div class="split group"><div class="field"><label for="grade">학년</label><select id="grade">'+opts(Array.from({length:info.max_grade},(_,i)=>i+1),ctx.grade,t=>t+"학년")+'</select></div>'+inputField("room","반 이름 (숫자·문자)","text",same?ctx.room:"1",'required maxlength="40" list="knownRooms"')+'<datalist id="knownRooms">'+opts(same?doc.classes:[],"")+'</datalist></div>';
 html+='<div class="split">'+inputField("from","시작일","date",first,"required")+inputField("to","종료일","date",last,"required")+'</div><p class="small">같은 학년도 안에서 최대 366일을 나누어 조회합니다. 학교나 학급을 변경하면 새 작업으로 시작합니다.</p>';
 if(tab==="neis")html+='<p class="small" id="registryDate"></p>';
 html+='<div id="dialogError" class="dialogError" role="alert"></div><button type="submit" class="btn primary block" id="pickApply">'+(tab==="neis"?"학교 자료 조회":"직접 입력 시작")+'</button></form>';
 openModal(LEVELS[level].title+" · 학교와 학급 설정",html);tabClick(openContext);
 Support.school(tab,()=>chosen,id=>{chosen=id;showMatches()});
 if(tab==="neis"){
  function highlight(){
   const pick=info.registry.schools.find(x=>x.id===chosen);
   $("picked").textContent=pick?"선택한 학교 · "+pick.name+"  ("+pick.id+")":"목록에서 학교를 선택하세요.";
   $("pickApply").disabled=!pick;Support.roster(pick);
   $("matches").querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.id===chosen)))
  }
  function showMatches(){
   const region=$("regional").value, query=$("query").value.trim().toLowerCase().replaceAll(" ","");
   const found=info.registry.schools.filter(x=>(!region||x.office===region)&&(!query||(x.name+x.address+x.id).toLowerCase().replaceAll(" ","").includes(query)));
   found.sort((a,b)=>Number(a.id!==chosen)-Number(b.id!==chosen)||Number(b.name===query)-Number(a.name===query)||Number(b.name.startsWith(query))-Number(a.name.startsWith(query)));
   $("matches").innerHTML=found.slice(0,80).map(x=>'<button type="button" data-id="'+esc(x.id)+'">'+esc(x.name)+'<span>'+esc(x.address||x.region)+" · "+esc(x.id)+'</span></button>').join("")||'<p class="small">일치하는 학교가 없습니다. 직접 입력을 이용할 수 있습니다.</p>';
   $("matches").scrollTop=0;
   $("numResults").textContent=found.length.toLocaleString()+"건"+(found.length>80?" · 상위 80건 표시":"");
   $("registryDate").textContent="학교기본정보 · "+(info.registry.fetched||"").slice(0,10)+" 조회 · "+info.registry.schools.length.toLocaleString()+"건";
   highlight();
  }
  function changeSearch(){chosen="";showMatches()}
  $("regional").onchange=changeSearch;$("query").oninput=changeSearch;
  $("matches").onclick=e=>{let b=e.target.closest("button");if(b){chosen=b.dataset.id;highlight()}};
  $("refresh").onclick=async()=>{
   const b=$("refresh");b.disabled=true;
   try{const registry=await call("refresh?level="+level,{});if(b.isConnected){info.registry=registry;showMatches();$("dialogError").textContent="목록을 갱신했습니다."}}
   catch(e){if(b.isConnected)niceError(e)}
   finally{b.disabled=false}
  };
  showMatches();$("query").focus();
 }
 $("schoolForm").onsubmit=async e=>{
  e.preventDefault();
  const start=$("from").value,end=$("to").value,grade=Number($("grade").value),name=$("freeName")?.value.trim()||"";
  const diff=(new Date(end)-new Date(start))/86400000;
  if(diff<0||diff>365)return niceError("시작일부터 종료일까지 1~366일을 선택하세요.");
  const year=(s)=>Number(s.slice(0,4))-Number(s.slice(5,7)<"03");
  if(tab==="neis"&&year(start)!==year(end))return niceError("학년도가 바뀌는 3월 1일을 기준으로 나누어 조회하세요.");
  if(tab==="neis"&&!chosen)return niceError("학교를 선택하세요.");
  let keep=same&&$("room").value.trim()===ctx.room&&chosen===ctx.school_id&&grade===ctx.grade&&name===ctx.custom_name;
  const inside=text=>text.split("\n").filter(l=>{const key=l.trim().slice(0,10);return /^[월화수목금토일]/.test(key)||start<=key&&key<=end}).join("\n");
  const next={level,mode:tab,grade,school_id:chosen,custom_name:name,room:$("room").value.trim(),start,end,manual_lessons:keep?inside(ctx.manual_lessons):"",manual_events:keep?inside(ctx.manual_events):""};
  next.include_meals=!!$("includeMeals")?.checked;
  await setWorkspace(next,$("pickApply"),true,keep);
 };
}
function labelDate(s){return s.slice(0,4)+"-"+s.slice(4,6)+"-"+s.slice(6,8)}
function table(cols,rows){
 return '<div class="table-wrap"><table><thead><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map((c,i)=>'<td data-label="'+esc(cols[i])+'">'+esc(c)+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
}
function openData(tab="lessons"){
 if(!doc)return;
 let html=tabs({lessons:"시간표",events:"학사일정",manual:"직접 보완",source:"조회 근거"},tab);
 html+='<p><strong>'+esc(doc.school.name)+' · '+ctx.grade+'학년</strong></p><p class="hint">'+esc(ctx.start+' ~ '+ctx.end+' · '+dataStatus())+'</p>';
 if(tab==="lessons"){
  html+='<div class="field group"><label for="focusRoom">확인할 반</label><select id="focusRoom">'+opts([...new Set([ctx.room,...doc.classes])],ctx.room,room)+'</select></div><div id="lessonTable"></div>';
  if(doc.unassigned?.length)html+='<details class="group"><summary>학급 미지정 수업 '+doc.unassigned.length+'건 · 시수 제외</summary><p>수강 학급은 학교의 수강 명단으로 확인하세요.</p>'+table(["날짜","교시","과목","강의실","학과·과정"],doc.unassigned.map(r=>[md(r.day),r.period,r.subject,r.location,r.course]))+'</details>';
 }else if(tab==="events"){
  html+='<button id="goToCalendar" class="btn outline group">'+icon("calendar")+'월간 달력 보기</button>';
  html+=doc.events.length?table(["날짜","행사명","대상 학년","참고","출처"],doc.events.map(e=>[md(e.day),e.title,e.grades.join(", ")||"미정",e.applies==="no"?"타 학년":e.applies==="unknown"?"확인 필요":e.kind==="해당없음"?"":e.kind,e.source])):'<p class="important group">일정 자료가 없습니다. 행사나 휴업이 없는 날로 단정할 수 없습니다.</p>';
 }else if(tab==="manual"){
  html+='<form id="manualForm"><div class="field group"><label for="manualLessons">시간표 · 날짜 또는 요일 | 반 | 교시 | 과목</label><textarea spellcheck="false" id="manualLessons" rows="6" placeholder="'+ctx.start+' | '+esc(ctx.room)+' | 2 | 수학&#10;화 | '+esc(ctx.room)+' | 4 | 영어">'+esc(ctx.manual_lessons)+'</textarea><small>한 줄에 한 교시입니다. 엑셀 4열도 붙여넣을 수 있습니다. “화 | 1 | 4 | 영어”는 공개 시간표가 없는 1반의 화요일에만 반복됩니다. 날짜를 직접 지정한 교시는 원본과 요일 입력보다 우선합니다.</small></div>';
  html+='<div class="field"><label for="manualEvents">학사일정 · 날짜 | 행사명 | 학년</label><textarea spellcheck="false" id="manualEvents" rows="4" placeholder="'+ctx.end+' | 현장체험학습 | 1,2">'+esc(ctx.manual_events)+'</textarea><small>학년은 1~'+info.max_grade+'학년의 숫자, 전체, 미정 중에서 선택하세요. 복수 학년은 쉼표로 구분합니다. 입력한 일정은 원본에 추가됩니다.</small></div><p class="important">보완한 내용은 학교의 원본을 바꾸지 않습니다. 저장한 문서와 함께 복구할 수 있습니다. 학생 이름이나 개인정보를 입력하지 마세요.</p><div id="dialogError" class="dialogError" role="alert"></div><button type="submit" class="btn primary block" id="manualApply">우리 반 자료에 반영</button></form>';
 }else{
  html+='<div class="details"><h3>'+esc(ctx.mode==="neis"?doc.school.id+" · "+doc.school.address:"학교 공개 API와 구분되는 자료입니다.")+'</h3><p>'+esc(doc.fetched?"조회 시각 "+doc.fetched.slice(0,16).replace("T"," ")+" (한국 시각)":"나이스 학교 조회를 수행하지 않았습니다.")+'</p>';
  html+=table(["자료","호출 결과","원본 행","최신 적재일"],Object.entries(doc.sources).map(([api,v])=>[apiTitles[api]||api,statusLabels[v.status]||"오류",v.rows,v.loaded?labelDate(v.loaded):"—"]));
  html+='<p class="group">교사가 추가한 교시 '+doc.manual.lessons+'건 · 교사가 추가한 일정 '+doc.manual.events+'건</p><p>같은 반·일자·교시의 중복 행은 하나로 계산합니다. 서로 다른 과목이 겹치거나 시험·체험학습 등과 겹친 교시는 보류됩니다. 실제 수업 변경은 학교 안에서 확인하세요.</p></div>';
 }
 openModal("학급 자료",html,true);tabClick(openData);
 if(tab==="events")$("goToCalendar").onclick=()=>{$("modal").close();handleNav("calendar")};
 if(tab==="lessons"){
  function fill(){
   const data=doc.lessons.filter(l=>l.room===$("focusRoom").value);
   $("lessonTable").innerHTML=data.length?table(["날짜","교시","과목","보류 사유","출처"],data.map(l=>[md(l.day),l.period,l.subject,l.hold.join(", ")||"—",l.source+(l.replaces?" (원본 "+l.replaces.join(" / ")+")":"")])):'<p class="important">확인된 교시가 없습니다. 직접 보완 탭에서 과목을 입력할 수 있습니다.</p>';
  }
  $("focusRoom").onchange=fill;fill();
 }
 if(tab==="manual")$("manualForm").onsubmit=e=>{
   e.preventDefault();
   const next={...ctx,manual_lessons:$("manualLessons").value,manual_events:$("manualEvents").value};
   setWorkspace(next,$("manualApply"),false,true);
 };
}
function guide(){
 const links=[["학교기본정보","17020190531110010104913"],["학급정보","15320190408174919197546"],[LEVELS[level].title+" 시간표",level==="elementary"?"15020190408160341416743":level==="high"?"18620200826103326268120":"15120190408165334348844"],["학사일정","17220190722175038389180"],["급식식단정보","17320190722180924242823"]];
 openModal("사용법과 자료 출처",'<div class="details">'+
 '<h3>1. 학교를 연결하세요</h3><p>학교명과 주소를 확인한 뒤 학년, 반, 기간을 고르세요. 반 이름은 숫자와 문자 모두 지원합니다. 같은 학교·학년을 다시 조회하면 최신 자료를 확인합니다. 수업이나 일정이 비어 있으면 시간표·일정 보기에서 직접 보완할 수 있습니다.</p>'+
 '<h3>2. 수업 또는 학급 업무를 고르세요</h3><p>반별 시수는 선택한 기간의 시간표에 등장한 교시 기준입니다. 학습지와 시험지의 학년은 현재 학급과 별도로 정할 수 있습니다. 시험지에서 과목별 예시를 고르고 선택형과 단답형 수를 정하면 남은 문항은 서술형이 됩니다. 주요 내용을 쉼표나 줄바꿈으로 구분하고, 문항을 검토한 뒤 학생용과 정답·해설을 각각 인쇄하거나 PDF로 저장하세요. 문서에서 날짜를 찾지 못하면 네 자리 연도로 보완해 주세요.</p>'+
 '<h3>3. 학사일정과 급식을 대조하세요</h3><p>학사일정 달력은 업무 조회 기간과 독립적으로 월별 일정을 보여 줍니다. 전교 일정과 선택 학년을 바꿔 보고, 날짜를 선택해 시간표와 주간 안내장을 확인하세요. 일정이 없거나 학교에서 아직 등록하지 않은 경우도 있습니다.</p>'+
 '<p>가정통신문의 급식 날짜와 끼니는 같은 줄에 적고, 하루에 여러 끼니를 먹을 때는 끼니마다 한 줄씩 나누세요. 메뉴명을 확인할 때는 ‘4월 16일 중식 메뉴: 카레라이스’ 형식으로 적으세요. 식단 표기 차이는 학교의 최신 공지로 확인하세요.</p>'+
 '<h3>4. 교사가 검토한 후 사용하세요</h3><p>AI 버튼만 OpenAI API를 호출하며 사용료가 발생할 수 있습니다. 나이스에는 학교·학년·날짜 등 공개자료 조회 조건만 요청합니다. 실명과 개인 상담 내용, 비공개 문서는 입력하지 마세요. 검토한 초안은 복사하거나 TXT로 저장할 수 있습니다. 자동 발송하거나 나이스 기록을 변경하지 않습니다.</p>'+
 '<h3>공개 데이터와 조사 근거</h3><p class="links">'+links.map(([label,id])=>'<a href="https://open.neis.go.kr/portal/data/service/selectServicePage.do?infId=OPEN'+id+'&infSeq=2" target="_blank" rel="noreferrer">'+label+'</a>').join("")+'</p>'+
 (level==="high"?'<p>고등학교 1~3학년의 시간표는 나이스 고등학교시간표에서 가져옵니다. 학급이 지정되지 않은 수업은 시간표·일정 보기에서 별도로 확인하세요. 개인별 선택과목은 학교 수강 명단과 대조해 주세요.</p>':level==="elementary"?'<p>초등학교 1~6학년의 학급과 학사일정은 나이스에서 가져옵니다. 등록 방식에 따라 과목명이나 대상 학년이 다를 수 있습니다. 초등학교 자료와 중학교 자료는 학교급별로 따로 조회합니다.</p>':
 '<p>OECD TALIS 2024 공개파일의 한국 중학교 교사 3,098명 중 문항별 유효 응답을 가중 집계했습니다. 과도한 행정업무 스트레스 49.6%, 이해도 점검을 위한 다양한 난이도 질문 66.1%는 관련 업무 지표입니다. 이 앱의 이용 의향은 조사하지 않았습니다. <a href="https://www.oecd.org/en/data/datasets/talis-2024-database.html" target="_blank" rel="noreferrer">조사 자료</a></p>')+
 '<p>예시 학급은 가상 자료입니다. 입력 자료는 브라우저 탭 안에서만 편집하고, 공개자료 조회 결과는 서버 메모리에서 잠시 재사용합니다.</p></div>',true)
}
$("casebook").onclick=()=>window.open(LEVELS[level].book,"_blank","noopener");
$("help").onclick=()=>Support.help();
$("openData").onclick=()=>openData();
for(const k of ["change","context","period"])$(k).onclick=()=>openContext();
async function openCase(id,token,view){
 const evidence=level==="middle"&&/^X\d{2}$/.test(id);
 if(!evidence&&!/^[PRMNW]0[1-5]$/.test(id))return false;
 const source=evidence?{book:"/web/notice-checks.html",presets:"/web/notice-presets.json"}:LEVELS[level];
 if(!info.available.neis){
  location.replace(source.book+"#"+id);
  return true;
 }
 const response=await fetch(source.presets);
 if(!response.ok||token!==navigation)return false;
 const task=(await response.json())[id];
 if(token!==navigation||!task)return false;
 const {service:original,school_id,grade,room,start,end,mode,level:kind,...form}=task;
 const service=original==="concept"?"worksheet":original;
 if(!Object.hasOwn(pages,service))return false;
 if(kind&&kind!==level)return false;
 const next={...demoFor(level),mode:"neis",school_id,grade,room,start,end};
 const data=await call("context?fresh=true",next);
 if(token!==navigation)return false;
 ctx=next;doc=data;forms={[service]:original==="concept"?worksheetView.preset(id,grade,form.subject):service==="worksheet"?{...form,grade}:form};
 header();
 if(view==="calendar"){handleNav("calendar",false);return true}
 handleNav(service,false);
 const hint=$("caseHint");
 const origin=original==="concept"?"이전 사례의 교과와 학습 주제를 학습지 설정으로 옮겼습니다. ":evidence?"학교가 공개한 최초 문서의 관련 내용을 요약했습니다. ":level!=="middle"?"실제 나이스 자료에 교사용 예시 입력을 결합했습니다. ":service==="notice"||service==="memo"?"공개 문서의 날짜를 정리한 시연입니다. ":"";
 hint.textContent=id+" · "+origin+"현재 나이스 조회 결과는 수집 당시와 다를 수 있습니다. ";
 const link=document.createElement("a");
 link.href=source.book+"#"+id;link.target="_blank";link.rel="noopener";
 link.textContent=evidence?"원문·정정 근거 보기 ↗":"저장된 사례와 비교 ↗";hint.append(link);hint.hidden=false;
 if(evidence||service==="worksheet")execute(false,true);
 return true;
}
const lobbyDefault=$("welcomeStatus").textContent;
function rememberWorkspace(){
 Vault.flush();
 if(!level||!doc||$("workspace").hidden)return;
 if(page!=="calendar"&&$("fields").childElementCount)forms[page]=formValues();
 workspaces.set(level,{ctx,doc,forms,page,info});
}
function chooseLevel(push=false){
 rememberWorkspace();Studio.abort();Desk.leave();Vault.lobby();navigation++;version++;busy=false;
 if($("modal").open)$("modal").close();
 toggleMenu(false);calendarView.reset();
 $("workspace").hidden=true;$("chooser").hidden=false;
 doc=null;ctx=null;info=null;level=null;result=null;forms={};
 $("fields").replaceChildren();$("out").replaceChildren();$("modalBody").replaceChildren();
 $("welcomeStatus").textContent=workspaces.size?"이 탭에서 작업한 학교급을 선택하면 입력하던 내용이 이어집니다.":lobbyDefault;
 $("welcomeStatus").classList.remove("failed");
 levelButtons.forEach(b=>b.disabled=false);
 if(push)history.pushState(null,"",location.pathname);
 document.title="다음 교시 · 학교급 선택";window.scrollTo(0,0);$("welcomeTitle").focus({preventScroll:true});
}
async function enterLevel(kind,preset="",push=false,view="",lookup=null){
 if(!Object.hasOwn(LEVELS,kind))return;
 if(!$("workspace").hidden)chooseLevel(false);
 const token=++navigation;
 level=kind;
 $("welcomeStatus").classList.remove("failed");
 $("welcomeStatus").textContent=LEVELS[level].title+" 자료를 준비하고 있습니다…"+(window.publicHub&&!workspaces.size?" 처음 열 때는 조금 더 걸릴 수 있어요.":"");
 levelButtons.forEach(b=>b.disabled=true);
 try{
  const saved=!preset&&workspaces.get(level);
  const profile=saved?.info||await call("info?level="+level);
  if(token!==navigation)return;
  info=profile;
  if(preset&&await openCase(preset,token,view)){
   if(token!==navigation||!doc)return;
  }else{
   if(token!==navigation)return;
   const next=saved?.ctx||lookup||demoFor(level);
   const data=saved?.doc||await call(lookup?"context?fresh=true":"context",next);
   if(token!==navigation)return;
   ctx=next;doc=data;forms=saved?.forms||{};
   header();handleNav(Object.hasOwn(pages,view)?view:saved?.page||"home",false);
  }
  $("chooser").hidden=true;$("workspace").hidden=false;
  if(push)history.pushState(null,"",location.pathname+"?level="+kind+"&page="+page);
  $("title").setAttribute("tabindex","-1");$("title").focus({preventScroll:true});
  window.scrollTo(0,0);
  if(push&&Support.connect)openContext("neis");
 }catch(e){
  if(token!==navigation)return;
  $("welcomeStatus").textContent="자료를 열지 못했습니다. "+e.message+" 학교급을 다시 선택해 주세요.";
  $("welcomeStatus").classList.add("failed");
 }finally{if(token===navigation)levelButtons.forEach(b=>b.disabled=false)}
}
function route(){
 const params=new URLSearchParams(location.search);
 const id=params.get("case")||"",kind=params.get("level")||(id?"middle":"");
 if(!Object.hasOwn(LEVELS,kind))return chooseLevel();
 const view=params.get("page");
 let lookup=null;
 // A link can reopen a public school query, never a draft or a paid request.
 if(!id&&view==="plan"&&params.has("school")){
  const school_id=params.get("school"),grade=Number(params.get("grade")),room=params.get("room")||"1";
  const start=params.get("from"),end=params.get("to");
  if(/^[A-Z]10-[A-Za-z0-9]{7}$/.test(school_id)&&Number.isInteger(grade)&&grade>=1&&grade<=(kind==="elementary"?6:3)
     &&/^\d{1,3}$/.test(room)&&[start,end].every(d=>/^\d{4}-\d{2}-\d{2}$/.test(d))&&start<=end){
   lookup={...demoFor(kind),mode:"neis",school_id,grade,room,start,end,include_meals:true};
  }
 }
 enterLevel(kind,id,false,view,lookup);
}
levelButtons.forEach(b=>b.addEventListener("click",()=>enterLevel(b.dataset.level,"",true)));
$("switchLevel").onclick=()=>chooseLevel(true);
window.addEventListener("popstate",route);
window.addEventListener("DOMContentLoaded",()=>{
 if(window.publicHub?.ready)window.publicHub.ready.then(route);
 else route();
},{once:true});
