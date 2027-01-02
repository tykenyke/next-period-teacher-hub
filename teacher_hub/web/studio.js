"use strict";
const Studio=(()=>{
 const blocks=["supplies","homework","assessment"],labels=["준비물","숙제와 과제","평가 일정"];
 const mask=/\b01[016789][ -]?\d{3,4}[ -]?\d{4}\b|\b\d{6}[- ]?[1-8]\d{6}\b|[\w.+-]+@[\w.-]+\.\w+|(?:학생|이름|성명)\s*[:：]\s*[가-힣]{2,5}|[가-힣]+(?:로|길)\s+\d+(?:-\d+)?/g;
 const year=d=>+d.slice(0,4)-Number(d.slice(5,7)<"03");
 let resetWeek=false,lastDay="",runTimer,previous,active=false;
 const extra=(id,label,value)=>`<label class="field">${label}<textarea id="${id}" maxlength="3000" rows="2">${esc(value)}</textarea></label>`;
 function mount(v){
  const add=s=>$("fields").insertAdjacentHTML("beforeend",s);
  if(page==="plan")window.Progress?.mount(v);
  if(isPaper())course(v);
  if(page==="memo"){
   $("fields").insertAdjacentHTML("afterbegin",inputField("memo_title","공문 제목","text",v.memo_title||"",'maxlength="100" placeholder="내 문서와 마감 관리에 표시"')+inputField("memo_owner","담당 업무","text",v.memo_owner||"",'maxlength="80" placeholder="예) 현장체험학습 담당"'));
  }
  if(page==="notice"||page==="memo"){
   add(`<p class="small">${Vault.options.mode==="device"&&Vault.options.private?"이 기기에 자동 저장 중":"현재 탭에서만 보관합니다."} <button type="button" class="lite" id="policy">저장 설정</button></p>`);
   $("policy").onclick=Vault.settings;
   if("TextDetector" in window){
    add('<label class="pdf">기기에서 사진 글자 읽기<input id="scanImage" type="file" accept="image/jpeg,image/png,image/webp"></label><p class="small">자동 인식한 날짜와 글자를 원본과 비교해 주세요. 사진은 이 기기에서 읽습니다.</p>');
    $("scanImage").onchange=async e=>{
     const file=e.target.files[0],target=$("text"),prior=target.value;if(!file)return;
     if(file.size>7000000)return toast("7MB 이하의 사진을 선택하세요.");
     let image;
     try{
      image=await createImageBitmap(file);
      const lines=await new TextDetector().detect(image);
      if(!target.isConnected||target.value!==prior)return;
      const text=lines.map(x=>x.rawValue).join("\n");
      if(!text||text.length>target.maxLength)throw Error();
      if(!prior||confirm("사진에서 인식한 내용으로 기존 본문을 바꿀까요?")){Vault.capture(true);target.value=text;dirty()}
     }catch{toast("기기에서 글자를 읽지 못했어요. 본문을 직접 붙여넣어 주세요.")}finally{image?.close()}
    }
   }
  }
  if(page==="week"){
   lastDay=$("anchor").value;
   add(`<label class="field">안내장 양식<select id="week_style">${opts(["간략형","표준형","상세형"],v.week_style||"표준형")}</select></label>
   ${blocks.map((id,i)=>extra(id,labels[i],v[id])).join("")}
   <label class="tick"><input type="checkbox" id="weekMeals" ${v.include_meals?"checked":""} ${ctx.mode!=="neis"?"disabled":""}>나이스 급식 포함 · 학교 연결 시</label>
   <div class="rowx"><button type="button" class="chip" id="lastWeek">이전 안내장 복제</button><button type="button" class="chip" id="addEventText">등록한 마감·평가 불러오기</button></div>`);
   $("anchor").onchange=()=>{const d=$("anchor").value;if(d&&d!==lastDay&&$("anchor").checkValidity())startWeek(formValues(),d)};
   $("lastWeek").onclick=()=>{
    const old=Vault.active().filter(x=>x.page==="week"&&Vault.scope(x.ctx)===Vault.scope()&&x.values.anchor<$("anchor").value).sort((a,b)=>b.values.anchor.localeCompare(a.values.anchor))[0];
    if(!old)return toast("이 학급에 저장한 이전 주 안내장이 없습니다.");
    startWeek(old.values,$("anchor").value);
   };
   $("addEventText").onclick=()=>{
    const a=$("anchor").value;if(!a)return;
    const items=Desk.booked().filter(x=>x.day>=a&&x.day<=plus(a,6)&&["평가","공문"].includes(x.kind));
    if(!items.length)return toast("이 기간에 직접 등록한 마감이나 평가가 없습니다.");
    $("text").value+=items.map(x=>"\n"+x.day+" "+x.title).join("");dirty()
   };
   if(resetWeek){resetWeek=false;startWeek(formValues(),lastDay)}
  }
 }
 function startWeek(v,d){
  const origin=$("anchor"),before=lastDay;let decided=false;
  const apply=mode=>{decided=true;
   const next={...v,anchor:d};
   for(const k of ["text",...blocks]){
    if(mode==="reset")next[k]="";
    else if(mode==="filter")next[k]=(v[k]||"").split("\n").filter(line=>{
     const dates=[...line.matchAll(/(?:(\d{4})[년./-]\s*)?(\d{1,2})[월./-]\s*(\d{1,2})/g)];
     return dates.length&&dates.every(m=>{const dt=[m[1]||d.slice(0,4),m[2].padStart(2,"0"),m[3].padStart(2,"0")].join("-");return dt>=d&&dt<=plus(d,6)})
    }).join("\n")
   }
   $("modal").close();forms.week=next;
   if(page==="week"){renderForm();dirty();execute(false,true)}else handleNav("week")
  };
  if(!["text",...blocks].some(k=>v[k]))return apply("keep");
  openModal("안내 기간이 바뀌었습니다",`<p>${esc(d)}부터 안내합니다. 기간 밖 날짜가 있는 줄은 배포 전에 제외합니다. 관련 줄만 선택하면 날짜 없는 메모도 빠집니다.</p><div class="rowx"><button id="relevant" class="btn primary">기간 안의 줄만</button><button id="keepWeek" class="chip">입력 유지</button><button id="clearWeek" class="chip">초기화</button></div>`);
  $("modal").addEventListener("close",()=>{if(!decided&&origin?.isConnected){origin.value=before;dirty();execute(false,true)}},{once:true});
  $("keepWeek").onclick=()=>apply("keep");
  $("clearWeek").onclick=()=>{if(confirm("입력한 주간 안내장 내용을 초기화하시겠습니까?"))apply("reset")};
  $("relevant").onclick=()=>apply("filter")
 }
 function course(v){
  const y=v.academic_year||year(info.date);
  const levels=Object.keys(info.difficulties);
  $("unit").closest(".field").insertAdjacentHTML("beforebegin",`<details class="boxHelp" id="syllabus"><summary>학기·단원 찾기 <small>학교별 편성 예시</small></summary>
   <div class="split">${inputField("academicYear","학년도","number",y,'min="1900" max="2199"')}<label>학기<select id="semester">${opts(["",1,2],v.semester||"",x=>x?x+"학기":"전체")}</select></label></div>
   <label>단원 예시<select id="unitPick"></select></label><p id="target" class="small"></p>
   <label class="tick"><input id="advanced" type="checkbox" ${v.allow_advanced?"checked":""}>선행 내용 허용</label></details>`);
  $("fields").insertAdjacentHTML("beforeend",`<details class="boxHelp"><summary>난이도별 비율 설정</summary>
   <p class="small">혼합에서만 사용합니다. 상대적인 비율을 적으면 총 문항 수에 맞춥니다. 모두 0이면 자동 분배합니다.</p>
   <div class="split proportions">${levels.map((t,i)=>inputField("mix"+i,t,"number",v._mix?.[i]||0,'min="0" max="100"')).join("")}</div>
   <p id="mixSummary"></p></details>`);
  function refresh(){
   const grade=+$("sheetGrade").value,semester=+$("semester").value;
   const canonical=s=>s.normalize("NFKC").replace(/\s+/g,"");
   const subject=canonical($("subject").value==="직접 입력"?$("customSubject").value:$("subject").value);
   const pool=info.curriculum.filter(x=>canonical(x.subject)===subject);
   let list=pool.filter(x=>x.grade===grade&&(!semester||semester===x.semester));
   const elective=!list.length&&level==="high"&&pool.length&&subject!=="수학";
   if(elective)list=[...new Map(pool.map(x=>[x.unit,x])).values()];
   const selected=list.find(x=>x.unit===$("unit").value.trim()&&x.content===$("content").value.trim());
   const row=selected||list.find(x=>x.unit===$("unit").value.trim());
   const picker=$("unitPick");
   picker.replaceChildren(new Option(list.length?"단원 선택 또는 직접 입력":"등록된 예시 없음 · 직접 입력",""));
   for(const x of list){
    const prefix=elective?"":!semester?x.semester+"학기 · ":"";
    const course=x.course?x.course+" · ":"";
    picker.add(new Option(prefix+course+x.unit+(x.local?"":" (AI·직접)"),x.unit,false,x===row));
   }
   const latest=+$("academicYear").value>=2024+(level==="elementary"?Math.floor((grade-1)/2):grade);
   $("target").textContent=(latest?"2022 개정 · ":"2015 개정 · ")+(elective?"학교별 개설 학기가 다를 수 있습니다. ":"")+
    (row?[latest?row.standard:"학교별 성취기준 확인",row.goal,"선수 학습 · "+row.prerequisite,row.local?"기본 출제 지원":"AI 또는 직접 출제"].join(" / "):
    list.length?list.length+"개 예시 · 단원을 선택하면 아래 단원과 주요 내용이 바뀝니다.":"학교 교과서에 맞게 아래에 직접 입력하세요.");
   picker.onchange=()=>{
    const r=list[picker.selectedIndex-1];if(!r)return;
    if(!semester&&list.some(x=>x!==r&&x.unit===r.unit))$("semester").value=String(r.semester);
    $("unit").value=r.unit;$("content").value=r.content;refresh();dirty()
   }
  }
  for(const k of ["subject","customSubject","sheetGrade","semester","academicYear","unit"])$(k)?.addEventListener("input",refresh);
  refresh();
  if(v.difficulty==="복합 응용")$("editor").elements.difficulty.value="응용";
  $("fields").querySelectorAll(".proportions input").forEach(el=>el.oninput=()=>{$("editor").elements.difficulty.value="혼합"});
 }
 function distribution(mix,total){
  const sum=mix.reduce((a,b)=>a+b,0);
  if(!sum||!Number.isSafeInteger(total)||total<=0)return [];
  const tiers=Object.keys(info.difficulties),parts=mix.map((v,i)=>({i,q:v*total/sum,n:Math.floor(v*total/sum)}));
  const left=total-parts.reduce((s,p)=>s+p.n,0);
  parts.slice().sort((a,b)=>(b.q-b.n)-(a.q-a.n)).slice(0,left).forEach(p=>p.n++);
  $("mixSummary").textContent=parts.filter(p=>p.n).map(p=>tiers[p.i]+" "+p.n+"개").join(" · ");
  return parts.flatMap(p=>Array(p.n).fill(tiers[p.i]))
 }
 function values(v){
  if(isPaper()&&$("semester")){
   const _mix=Object.keys(info.difficulties).map((_,i)=>Math.max(0,+$("mix"+i).value||0));
   return {...v,academic_year:+$("academicYear").value,semester:+$("semester").value||null,allow_advanced:$("advanced").checked,_mix}
  }
  if(page==="week"&&$("week_style")){for(const k of [...blocks,"week_style"])v[k]=$(k).value;v.include_meals=$("weekMeals").checked}
  if(page==="memo")for(const k of ["memo_title","memo_owner"])v[k]=$(k)?.value||"";
  return v
 }
 function payload(v){
  const {_mix,memo_title,memo_owner,...p}=v;
  if(_mix&&v.difficulty==="혼합")p.tier_plan=distribution(_mix,v.count);
  return p
 }
 function review(v){
  const visible=Object.entries(v).filter(([k,x])=>typeof x==="string"&&x.trim()&&!["memo_title","memo_owner"].includes(k));
  const content=visible.map(([,s])=>s).join("\n");
  const sensitive=content.match(mask);
  const n=isPaper()?Math.ceil(v.count/info.ai_batch):1;
  openModal("AI 전송 전 확인",`<div class="review"><p><b>${esc(info.model)} · 최대 ${n}회 요청</b></p>
   <p>아래 입력과 학년, 수업 조건, 필요한 일정 정보가 ${window.publicHub?"다음 교시 서버를 거쳐 OpenAI에 전달됩니다. AI 사용료는 운영자가 부담합니다.":"OpenAI에 전달됩니다. 사용량에 따라 비용이 발생합니다."}</p>
   <pre>${esc(content.replace(mask,"[가림]"))}</pre>
   ${sensitive?`<p class="danger">개인정보로 보이는 부분 ${sensitive.length}곳을 발견했습니다. 원문을 가린 뒤 다시 확인하세요.</p><button id="mask" class="btn primary">가림 적용 후 돌아가기</button>`:`<p class="small">자동 탐지하지 못한 이름, 주소와 비공개 자료가 없는지 확인하세요.</p><button id="confirmAI" class="btn primary">확인하고 AI 실행</button>`}
   <button class="lite" id="noAI">돌아가기</button></div>`);
  $("noAI").onclick=()=>$("modal").close();
  if(sensitive)$("mask").onclick=()=>{
   for(const [k,val] of visible)if($(k)&&$(k).tagName!=="SELECT")$(k).value=val.replace(mask,"[가림]");
   $("modal").close();dirty()
  };
  else $("confirmAI").onclick=()=>{$("modal").close();execute(true,false,true)}
 }
 function progress(ai,v){
  active=ai;if(!ai)return;
  const now=Date.now();previous=page;
  $("out").insertAdjacentHTML("beforeend",`<div class="review" role="status"><p id="elapsed"></p><progress aria-label="생성 진행 중"></progress><button class="chip" id="cancelAI">생성 중단</button><p class="small">이미 전송된 요청에는 비용이 발생할 수 있습니다.</p></div>`);
  const paint=()=>{if($("elapsed"))$("elapsed").textContent=(isPaper()?v.count+"문항 · "+Math.ceil(v.count/info.ai_batch)+"회 요청 예정 · ":"")+Math.floor((Date.now()-now)/1000)+"초 경과"};
  paint();runTimer=setInterval(paint,1000);
  $("cancelAI").onclick=()=>{version++;abort();busy=false;$("aiRun").disabled=false;$("localRun").disabled=false;clearResult("생성을 중단했습니다.");failed(Error("입력은 그대로 두었습니다."),true)};
  Support.pane("result")
 }
 function stop(){clearInterval(runTimer);active=false}
 function abort(){if(active){requestController?.abort();window.publicHub?.cancel?.()}stop()}
 function failed(err,ai){
  showError(err.message);
  $("out").insertAdjacentHTML("afterbegin",`<div class="caution" role="alert">${esc(err.message)} <button class="chip" id="retry">다시 시도</button> <button class="chip" id="basic">기본 기능 사용</button></div>`);
  $("retry").onclick=()=>execute(ai);$("basic").onclick=()=>execute(false)
 }
 function after(r){
  if(page==="plan")window.Progress?.after(r);
  if(page==="memo"){
   const list=(r.deadlines||[]).filter(x=>x.day&&x.role!=="행사");
   $("out").insertAdjacentHTML("afterbegin",`<div class="review"><b>기한 원문 선택</b><p>정정 및 연장 여부를 확인하고 등록할 마감을 직접 선택하세요.</p>
    ${list.map((x,i)=>`<button class="docLink" data-deadline="${i}"><span>${esc(x.role)} · ${esc(x.raw)}</span><b>${esc(Desk.due(x.day))}</b></button>`).join("")}
    <button class="chip" id="saveDue">선택한 마감일을 할 일에 등록</button></div>`);
   $("out").querySelectorAll("[data-deadline]").forEach(b=>b.onclick=()=>{$("anchor").value=list[b.dataset.deadline].day;dirty();execute(false)});
   $("saveDue").onclick=()=>{if(!$("anchor").value)return toast("원문 기한을 선택하거나 공식 마감일을 입력하세요.");Desk.edit("tasks",{title:$("memo_title").value||"공문 제출",category:"공문",day:$("anchor").value,priority:"높음",note:$("memo_owner").value})}
  }
  if(page==="week"){
   if(r.outside?.length)$("out").insertAdjacentHTML("afterbegin",`<p class="caution" role="alert">⚠ 기간 밖이거나 잘못된 날짜 ${r.outside.length}건 · 해당 줄은 배포용에서 제외했습니다.</p>`);
   if(r.letter){
    $("out").insertAdjacentHTML("beforeend",`<div class="review"><button class="chip" id="weekPrint">배포용만 인쇄</button><p class="small">학교 일정이 바뀌면 다시 조회해 검토하세요.</p><div id="letterSheet">${esc(r.letter)}</div></div>`);
    $("weekPrint").onclick=()=>{document.body.classList.add("print-letter");window.print()};
   }
  }
  if(page==="notice"&&r.issues?.length)notice(r);

 }
 function notice(r){
  const issues=r.issues,original=$("text").value,base=Array.from(original.trim()),flag=issues.some(x=>x.level==="bad"||x.level==="warn");
  (forms._flag??={}).notice=flag;
  const safe=[],taken=new Set();
  for(const [i,x] of issues.entries()){
   const end=x.start+Array.from(x.raw).length;
   if(base.slice(x.start,end).join("")!==x.raw||taken.has(x.start))continue;
   if(x.replacement){taken.add(x.start);safe.push(i)}
  }
  const sorted=issues.slice().sort((a,b)=>a.start-b.start);
  let cursor=0,marked="";
  for(const x of sorted){
   if(x.start<cursor||base.slice(x.start,x.start+Array.from(x.raw).length).join("")!==x.raw)continue;
   marked+=esc(base.slice(cursor,x.start).join(""))+`<mark class="${x.level==="bad"?"wrong":x.level==="warn"?"maybe":"match"}">${esc(x.raw)}</mark>`;cursor=x.start+Array.from(x.raw).length
  }
  $("out").insertAdjacentHTML("afterbegin",`<section class="review"><b>원문 대조</b><div class="rowx">${[["bad","✕ 수정 필요"],["warn","△ 확인 필요"],["good","✓ 대조 완료"]].map(([k,label])=>`<span class="pill ${k==="bad"?"bad":k==="warn"?"warm":""}">${label} ${issues.filter(x=>x.level===k).length}</span>`).join("")}</div>
  <details ${flag?"open":""}><summary>표시한 원문 보기</summary><pre>${marked+esc(base.slice(cursor).join(""))}</pre></details>
  ${safe.map(i=>`<label class="tick"><input type="checkbox" value="${i}" name="applyFix"><span>${esc(issues[i].label)} · <del>${esc(issues[i].raw)}</del> → <b>${esc(issues[i].replacement)}</b></span></label>`).join("")}
  ${safe.length?'<div class="rowx"><button id="selectedFix" class="chip">선택 수정</button><button id="everyFix" class="chip">제안 전체 수정</button></div>':""}</section>`);
  function replace(ids){
   if(!ids.length)return toast("적용할 제안을 선택하세요.");
   if(original!==$("text").value)return showError("본문이 바뀌었습니다. 다시 점검하세요.");
   Vault.capture(true);
   let bound=base.length;
   for(const x of ids.map(i=>issues[i]).sort((a,b)=>b.start-a.start)){
    const length=Array.from(x.raw).length;
    if(x.start+length>bound)return showError("수정 위치가 겹칩니다. 하나씩 적용하세요.");
    base.splice(x.start,length,x.replacement);bound=x.start
   }
   $("text").value=original.slice(0,original.length-original.trimStart().length)+base.join("")+original.slice(original.trimEnd().length);
   dirty();execute(false)
  }
  if(safe.length){
   $("selectedFix").onclick=()=>replace([...document.querySelectorAll("[name=applyFix]:checked")].map(el=>+el.value));
   $("everyFix").onclick=()=>replace(safe)
  }
 }
 window.addEventListener("afterprint",()=>document.body.classList.remove("print-letter"));
 return {mount,values,after,payload,review,abort,progress,failed,stop,startWeek,weekChanged:()=>{resetWeek=true}}
})();
