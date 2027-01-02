"use strict";
const Support=(()=>{
 let connect=false,rosterVersion=0;
 const guides={
  home:["학교 연결에서 학교명과 주소를 확인하고 학급을 선택합니다.","교시 설정에서 시작·종료 시각을 입력하면 다음 수업까지의 시간을 볼 수 있습니다.","할 일과 준비물을 등록하세요. 개인 일정은 달력에도 표시됩니다."],
  plan:["과목과 비교할 반, 목표 차시를 정하세요.","시수만 계산한 뒤 반별 막대를 열고 빠진 수업과 보류 이유를 확인하세요.","실제로 마친 차시를 별도로 기록하고 공통 범위를 정하세요."],
  exam:["시험 이름과 학년, 과목을 고르세요. 인쇄 설정에서 날짜와 시간을 바꿀 수 있습니다.","단원을 고르고 전체 문제 수와 유형을 정하세요. 남는 문항은 서술형입니다.","기본 시험지나 AI 출제로 시작해 문항별 수정 후 학생용과 정답·해설을 따로 확인하세요."],
  worksheet:["학년과 교과를 선택한 뒤 학기·단원 찾기에서 예시를 고르세요.","주요 내용을 입력하고 난이도와 분량을 정하세요. 혼합은 단계별 비율을 조절할 수 있습니다.","문항과 해설을 검토한 후 인쇄 또는 PDF 저장을 누르세요."],
  memo:["학생 정보를 지우고 본문을 붙여넣거나 텍스트 PDF를 여세요.","기한의 원문과 정정 여부를 확인하세요. 교사가 지정한 마감일이 우선입니다.","등록할 기한을 선택하고 사전 안내일과 회수일을 확인하세요. 할 일에 등록하면 홈에서 관리할 수 있습니다."],
  notice:["연결한 학교와 학년, 날짜 범위를 먼저 확인하세요.","본문에 행사·신청·제출일을 구분해 적고 공개 자료로 점검하세요.","수정 필요 항목과 원문 근거를 검토하세요. 제안을 적용하면 다시 검사합니다. 학사일정과 다른 경우 학교의 최신 공지가 우선입니다."],
  calendar:["월과 학년을 고르세요. 미등록일에는 학교 공지도 확인하세요.","날짜를 선택해 시간표와 급식, 개인 일정을 확인하세요. 화살표 키로 날짜를 옮길 수 있습니다.","안내장으로 이동하거나 월간 일정을 내려받으세요. 공식 일정은 바뀌지 않습니다."],
  week:["안내 시작일을 정하세요. 최대 7일, 조회 종료일까지 반영됩니다.","요일별 준비물과 숙제를 적고 필요하면 급식을 포함하세요.","제외된 날짜를 확인하고 배포용 문서만 복사하세요. 학교 일정이 바뀌면 재조회하세요."]
 };
 function help(p=page||"home"){
  openModal("사용법과 자주 묻는 질문",`<label>업무 선택<select id="guidePage">${opts(Object.keys(guides),p,x=>pages[x][0])}</select></label>
   <ol class="steps">${guides[p].map(x=>`<li>${x}</li>`).join("")}</ol>
   <div class="rowx"><button id="tourGo" class="btn primary">${level?"이 업무로 이동":"초등 예시로 시작"}</button>${level?'<button class="chip" id="sourcesHelp">자료 출처와 계산 기준</button>':""}</div>
   <details class="boxHelp"><summary>왜 시간이 비어 있나요?</summary><p>학교와 학년도, 반 이름을 확인하고 ‘시간표·일정 보기’의 조회 근거를 확인하세요. 등록 전인 자료와 연결 실패는 다릅니다. 직접 보완한 수업은 현재 작업에만 반영됩니다.</p></details>
   <details class="boxHelp"><summary>어디에 저장되나요?</summary><p>기기 자동 저장은 이 브라우저에만 남습니다. 공문·통신문·주간 안내장은 별도로 허용해야 합니다. 내 문서에서 버전을 복구하거나 백업을 보관하세요. 공용 PC에서는 입력하기 전에 공용 모드를 선택하세요.</p></details>
   <details class="boxHelp"><summary>AI가 꼭 필요한가요?</summary><p>기본 만들기와 일정 대조는 AI를 사용하지 않습니다. AI 버튼을 누른 뒤 전송에 동의할 때만 유료 요청이 진행됩니다. 공개 앱은 사이트 소유자만 AI를 쓸 수 있습니다.</p></details>
   <details class="boxHelp"><summary>새로워진 기능</summary><p>오늘의 업무, 내 문서, 교육과정 예시, 통신문 원문 비교, 개인 달력과 인쇄 편집을 추가했습니다.</p></details>`);
  $("guidePage").onchange=e=>help(e.target.value);
  $("tourGo").onclick=()=>{$("modal").close();if(level)handleNav(p);else{mode(false);enterLevel("elementary","",true,p)}};
  if($("sourcesHelp"))$("sourcesHelp").onclick=guide
 }
 function pane(p){
  $("toolsPane").dataset.pane=p;
  $("mobileTabs").querySelectorAll("button").forEach(el=>el.setAttribute("aria-pressed",String(el.dataset.pane===p)))
 }
 $("mobileTabs").onclick=e=>{if(e.target.dataset.pane){pane(e.target.dataset.pane);$("mobileTabs").scrollIntoView({block:"start"})}};
 function mode(real){
  connect=real;$("tryClass").setAttribute("aria-pressed",String(!real));$("connectClass").setAttribute("aria-pressed",String(real));
  $("welcomeStatus").textContent=real?"학교급을 선택하고 학교명과 주소를 확인해 주세요.":"실제 학교가 아닌 2026년 4월 예시 자료로 시작합니다."
 }
 $("tryClass").onclick=()=>mode(false);$("connectClass").onclick=()=>mode(true);
 $("quickHelp").onclick=()=>help("home");$("how").onclick=()=>help();
 function dataAlert(){
  const n=doc.excluded?.length||0;
  if(n){
   const closed=doc.excluded.filter(x=>x.category==="closed").length;
   const labels=[];
   if(closed)labels.push("휴업일·공휴일의 빈 교시 "+closed+"칸");
   if(n>closed)labels.push("정보가 부족한 자료 "+(n-closed)+"건");
   $("alert").insertAdjacentHTML("afterbegin",`<p>계산에서 제외한 항목 · ${labels.join(" · ")} <button id="whySkip"><u>제외 자료와 영향 보기</u></button></p>`);
  }
  if(n)$("whySkip").onclick=()=>openModal("시수 계산에서 제외한 자료",table(["날짜","학급","교시","제외 이유","계산에 미치는 영향"],doc.excluded.map(x=>[x.day||"미정",x.room||"미정",x.period||"미정",x.reason,x.impact]))+'<button class="btn primary" id="fixMissing">시간표 직접 보완</button>',true)||($("fixMissing").onclick=()=>openData("manual"));
  if(doc.stale){$("sourceLabel").textContent="이전 조회 자료";$("alert").hidden=false;$("alert").insertAdjacentHTML("afterbegin","<strong>⚠ 연결 실패 · 마지막 정상 자료입니다. 최신 시간표를 확인하세요.</strong>")}
  $("sourceLabel").title=(doc.fetched||"")+" "+(doc.semesters||[]).map(t=>t+"학기").join(" ");
 }
 function school(tab,chosen,select){
  $("from").closest(".split").insertAdjacentHTML("beforebegin",`<div class="rowx"><button type="button" class="chip" id="setWeek">이번 주</button><button type="button" class="chip" id="setMonth">선택 월</button><button type="button" class="chip" id="setTerm">학기 범위</button></div><p class="small">학기 범위는 3~7월, 8~2월 예시입니다. 학교 편성에 맞게 날짜를 조정하세요.</p>`);
  const use=(a,b)=>{$("from").value=a;$("to").value=b;$("from").dispatchEvent(new Event("change"))};
  $("setWeek").onclick=()=>{const a=Desk.monday(info.date);use(a,plus(a,6))};
  $("setMonth").onclick=()=>{const a=($("from").value||info.date).slice(0,7)+"-01";use(a,plus(plus(a,32).slice(0,7)+"-01",-1))};
  $("setTerm").onclick=()=>use(...Desk.term($("from").value||info.date));
  if(tab!=="neis")return;
  const fav=()=>Vault.options.schools.filter(x=>x.level===level);
  $("picked").insertAdjacentHTML("afterend",`<div class="rowx"><button type="button" id="pin" class="lite">☆ 학교 즐겨찾기</button><select aria-label="즐겨찾는 학교" id="pinned"></select></div><span class="small" id="rosterState" role="status"></span><label class="tick"><input type="checkbox" id="includeMeals" ${ctx.mode!=="neis"||ctx.include_meals?"checked":""}>급식 함께 조회</label>`);
  function paint(){
   $("pinned").innerHTML='<option value="">즐겨찾는 학교</option>'+fav().map(x=>`<option value="${esc(x.id)}">${esc(x.name)}</option>`).join("")
  }
  $("pinned").onchange=e=>{if(e.target.value){$("regional").value="";$("query").value="";select(e.target.value)}};
  $("pin").onclick=()=>{
   const pick=info.registry.schools.find(s=>s.id===chosen());if(!pick)return niceError("먼저 학교를 선택하세요.");
   const a=Vault.options.schools,index=a.findIndex(x=>x.id===pick.id);
   if(index<0)a.push({id:pick.id,name:pick.name,level});else a.splice(index,1);
   Vault.savePrefs();paint();roster(pick)
  };paint();
  $("grade").onchange=$("from").onchange=()=>roster(info.registry.schools.find(s=>s.id===chosen()))
 }
 async function roster(pick){
  const task=++rosterVersion;
  $("knownRooms").replaceChildren();$("rosterState").textContent="";
  $("pin").textContent=Vault.options.schools.some(x=>x.id===pick?.id)?"★ 즐겨찾기 해제":"☆ 학교 즐겨찾기";
  if(!pick||!$("from").value)return;
  const place=$("rosterState");place.textContent="학급 목록을 확인합니다…";
  try{
   const r=await call("roster",{level,school_id:pick.id,grade:+$("grade").value,start:$("from").value});
   if(task!==rosterVersion||!place.isConnected)return;
   $("knownRooms").innerHTML=opts(r.classes,"");place.textContent=r.classes.length?r.year+"학년도 · "+r.classes.length+"개 반 확인"+(r.status==="archive"?" (보관본)":""):r.status==="empty"?"등록된 학급이 없습니다. 반 이름을 직접 입력하세요.":"학급 조회 지연 · 반 이름을 직접 입력해도 됩니다.";
   if(r.classes.length&&!r.classes.includes($("room").value)&&document.activeElement!==$("room"))$("room").value=r.classes[0];
  }catch{place.textContent="학급 목록을 읽지 못했습니다. 반 이름을 직접 적어 주세요."}
 }
 function find(){
  if(!ctx)return;
  openModal("통합 검색",'<input type="search" aria-label="통합 검색" id="findAll" placeholder="업무, 문서, 할 일, 일정, 과목 검색"><div id="hits"></div>',true);
  const rows=[
   ...Object.keys(pages).map(x=>["업무",pages[x][0],()=>handleNav(x)]),
   ...Vault.active().map(d=>["내 문서",d.school+" · "+d.name+" "+d.tags,()=>Vault.open(d)]),
   ...[...Desk.booked(),...doc.events].map(e=>["일정",e.day+" · "+e.title,()=>{handleNav("calendar");calendarView.go(e.day)}]),
   ...doc.lessons.map(e=>["수업",e.day+" "+room(e.room)+" "+e.period+"교시 "+e.subject,()=>openData("lessons")])
  ];
  $("findAll").oninput=e=>{
   const terms=e.target.value.trim().toLowerCase().split(/\s+/);
   const hit=rows.filter(r=>terms.every(t=>r.slice(0,2).join(" ").toLowerCase().includes(t))).slice(0,60);
   $("hits").innerHTML=hit.map(([k,t],i)=>`<button class="docLink" data-hit="${i}"><span>${esc(t)}</span><small>${k}</small></button>`).join("")||"검색 결과가 없습니다.";
   $("hits").onclick=ev=>{const b=ev.target.closest("button");if(b){$("modal").close();hit[b.dataset.hit][2]()}}
  };$("findAll").dispatchEvent(new Event("input"));$("findAll").focus()
 }
 $("finder").onclick=find;
 document.addEventListener("keydown",e=>{
  if(e.ctrlKey&&ctx&&!$("modal").open&&e.key.toLowerCase()===Vault.options.shortcut){e.preventDefault();find()}
 });
 document.addEventListener("focusin",e=>{
  if(e.target.matches("textarea,input")&&innerWidth<796)e.target.scrollIntoView({block:"nearest"})
 });
 return {help,school,dataAlert,roster,pane,get connect(){return connect}}
})();
