"use strict";
const worksheetView = (()=>{
 const cases={
  elementary:[
   ["길이 재기","미터와 센티미터의 관계, 길이의 단위 바꾸기"],
   ["두 자리 수","십의 자리와 일의 자리, 10개씩 묶어 세기"],
   ["분수의 덧셈","분모가 같은 분수의 덧셈"],
   ["약수와 배수","약수와 배수의 관계, 곱셈식으로 설명하기"],
   ["비와 비율","기준량과 비교하는 양, 백분율로 나타내기"]],
  middle:[
   ["물질의 구성","화학식의 아래첨자, 원자의 종류와 개수"],
   ["일차부등식","부등식의 해, 경계값의 포함 여부"],
   ["식의 계산","통분, 분수 계수의 동류항 정리"],
   ["물질의 특성","밀도 비교, 물체가 뜨고 가라앉는 조건"],
   ["대푯값","평균과 중앙값, 극단적인 값이 미치는 영향"]]
 };
 function preset(id,grade,subject){
  const [unit,content]=cases[level][Number(id.slice(1))-1];
  return {grade,subject,unit,content};
 }
 function toolbar(on){
  $("toolsPane").classList.toggle("worksheet",on);
  $("toolsPane").classList.toggle("exam",page==="exam");
  examView.leave();
  $("outputTitle").textContent=on?"미리보기":"검토 결과";
  for(const [id,label,other] of [["copy","선택한 자료 전체 복사","검토 결과 복사"],["download","선택한 자료 전체 TXT 저장","텍스트 파일 저장"],["print","선택한 자료 전체 인쇄 또는 PDF 저장","검토 결과 인쇄"]]){
   $(id).title=on?label:other;$(id).setAttribute("aria-label",$(id).title);
  }
 }
 function fields(v,subject,field){
  const exam=page==="exam";
  if(exam){v=examView.defaults(v);subject=v.subject}
  const grades=Array.from({length:info.max_grade},(_,i)=>i+1);
  const subjects=[...new Set([...doc.subjects,...(level==="high"?Object.values(info.subject_styles).flat():[]),"국어","수학","사회","과학","영어","도덕","음악","미술","체육","정보"])];
  const example=LEVELS[level].examples.worksheet;
  const step=(id,label,n)=>field(id,label,'<div class="stepper"><button type="button" data-step="-1" aria-label="'+label+' 줄이기">−</button>'+
   '<input id="'+id+'" type="number" inputmode="numeric" required min="1" value="'+esc(n)+'"><button type="button" data-step="1" aria-label="'+label+' 늘리기">+</button></div>');
  return '<div class="split">'+
   field("sheetGrade","학년",'<select id="sheetGrade">'+opts(grades,v.grade??ctx.grade,g=>(level==="elementary"?"초등 ":level==="high"?"고등 ":"중등 ")+g+"학년")+'</select>')+
   (exam?examView.subjectField(subject,field):field("subject","교과목",'<input id="subject" list="subjects" autocomplete="off" required maxlength="24" value="'+esc(subject)+'"><datalist id="subjects">'+opts(subjects,"")+'</datalist>'))+'</div>'+
   (exam?examView.headingFields(v,field):"")+
   field("unit","단원",'<input id="unit" required maxlength="60" value="'+esc(v.unit)+'" placeholder="예) '+esc(example.unit)+'">')+
   field("content","포함할 주요 내용",'<textarea id="content" required maxlength="1200" rows="3" placeholder="예) '+esc(example.content)+'">'+esc(v.content)+'</textarea>',"쉼표나 줄바꿈으로 구분하세요.")+
   '<fieldset class="ws-level"><legend>난이도</legend><div>'+[...Object.keys(info.difficulties),"혼합"].map(t=>'<label><input type="radio" name="difficulty" value="'+t+'" '+((v.difficulty||"혼합")===t?"checked":"")+'><span>'+t+'</span></label>').join("")+'</div><small id="tierHint"></small></fieldset>'+
   '<div class="split ws-counts">'+step("pages","쪽수",v.pages??2)+step("count","전체 문제 수",v.count??8)+'</div>'+
   '<div id="distribution" role="status"></div>'+
   (exam?examView.typeFields(v,field):
   '<details class="ws-help"><summary>AI와 기본 학습지의 차이</summary><p>기본 학습지는 지원하는 단원의 출제 규칙을 사용합니다. 단원 예시를 고르거나 ‘증발: 물이 수증기로 변하는 현상’처럼 낱말과 뜻을 문항 수만큼 입력하세요. AI 출제는 확인 후 입력 내용을 전송해 새 문제와 모범 답안을 만듭니다. 두 방식 모두 인쇄 전에 문제와 정답을 대조하세요.</p></details>');
 }
 function read(){
  return {grade:Number($("sheetGrade").value),subject:$("subject").value,unit:$("unit").value,
   content:$("content").value,difficulty:$("editor").elements.difficulty.value,
   pages:Number($("pages").value),count:Number($("count").value),...(page==="exam"?examView.read():{})};
 }
 function layout(v){
  const {pages,count,choice_count,short_count}=v;
  const issue=paperTools.invalid(v);if(issue)return issue;
  if(page==="exam"&&choice_count+short_count>count)return "선택형과 단답형의 합이 전체 문제 수보다 많습니다.";
  if(!Number.isSafeInteger(pages)||pages<1)return "쪽수는 1 이상의 정수로 설정하세요.";
  if(!Number.isSafeInteger(count)||count<1)return "전체 문제 수는 1 이상의 정수로 설정하세요.";
  if(count<pages)return "쪽마다 한 문제 이상 필요해요. 쪽수를 "+count+" 이하로 줄여 주세요.";
  return "";
 }
 function hint(){
  if(page==="exam")examView.hint();
  const v=read(),error=layout(v),node=$("distribution");
  node.classList.toggle("bad",!!error);
  const range=Math.floor(v.count/v.pages)+(v.count%v.pages?"~"+Math.ceil(v.count/v.pages):"");
  $("tierHint").textContent=info.difficulties[v.difficulty]||"기초부터 경시 수준까지 순서대로 배치합니다.";
  node.textContent=error||"A4 "+v.pages+"쪽 · 쪽당 "+range+"문제 예정 · 정답지 별도. 지면이 부족하면 자동으로 쪽을 추가합니다.";
  if(!error&&info.available.ai&&v.count>info.ai_batch)node.textContent+=" AI 출제 시 "+Math.ceil(v.count/info.ai_batch)+"회로 나눠 요청하며 사용료가 발생합니다.";
 }
 function bind(){
  if(page==="exam")examView.bind();
  // 단원이나 문항 수 입력 중 Enter를 눌러도 유료 출제를 실행하지 않는다.
  $("fields").querySelectorAll("input:not([type=radio])").forEach(input=>{
   input.onkeydown=e=>{if(e.key==="Enter"&&!e.isComposing)e.preventDefault()};
  });
  $("fields").querySelectorAll("[data-step]").forEach(b=>b.onclick=()=>{
   const input=b.parentElement.querySelector("input");
   if(b.dataset.step==="1")input.stepUp();else input.stepDown();
   if(page==="exam"&&input.id==="count")examView.adjustCounts(Number(input.value));
   dirty();
  });
  hint();
 }
 function validate(v){
  const e=layout(v);
  if(e){showError(e);return false}
  for(const [id,label] of [["subject","교과목"],["unit","단원"],["content","주요 내용"]]){
   if(!v[id].trim()){showError(label+"을 입력하세요.");$(id).focus();return false}
  }
  return true;
 }
 let teacher=false,current=0;
 const kind=()=>teacher?"정답·해설":"학생용";
 const grade=s=>LEVELS[s.level].title+" "+s.grade+"학년";
 function filename(){
  const s=result.settings;
  return (grade(s)+"_"+s.subject+"_"+(s.layout?.name||"학습지")+"_"+s.unit+"_"+(s.variant?s.variant+"형_":"")+kind()).replace(/[\\/:*?"<>|]/g,"_");
 }
 let originalTitle;
 window.addEventListener("beforeprint",()=>{
  if(isPaper()&&result?.sheets){originalTitle=document.title;document.title=filename()}
 });
 window.addEventListener("afterprint",()=>{
  if(originalTitle&&isPaper())document.title=originalTitle;
  originalTitle=null;
 });
 function organizer(subject){
  const style=examView.style(subject);
  const [first,last]=style==="수학"?["풀이 과정","답"]:
   style==="과학"?["관찰 결과","해석"]:
   style==="사회"?["자료 분석","결론"]:
   style==="영어"?["Answer","Evidence"]:["생각","근거"];
  return '<div class="answer-grid"><div><b>'+first+'</b><span></span></div><div><b>'+last+'</b><span></span></div></div>';
 }
 function paper(s,items,n,teacher,split=result.twoColumns.has(n)){
  const name=teacher?"교사용 정답·해설":"학생용 학습지";
  // 한 쪽에서 반복되는 교사용 안내는 한 번만 조판한다. 개별 기준은 문항 아래에 남긴다.
  const common=key=>teacher&&items.length>1&&items.every(q=>q[key]===items[0][key])?items[0][key]:null;
  const shared={objective:common("objective"),rubric:common("rubric")};
  const notes=q=>paperTools.notes({objective:shared.objective?null:q.objective,rubric:shared.rubric?null:q.rubric});
  const heading='<div class="ws-head"><div class="ws-strap"><span>'+esc(grade(s))+' &nbsp; / &nbsp; '+esc(s.subject)+'</span><span>'+name+'</span></div>'+
   '<h3>'+mathText(s.unit)+'</h3><div class="ws-byline"><span>총 '+s.count+'문제 &nbsp;·&nbsp; '+esc(s.difficulty)+'</span>'+
   (teacher?'<span>문제 번호는 학생용과 같습니다.</span>':'<span>반 ______ &nbsp; 번호 ______ &nbsp; 이름 ______________</span>')+'</div>'+(teacher?paperTools.notes(shared):"")+'</div>';
  const questions=items.map(q=>'<div class="ws-item'+((teacher?q.answer.length+q.explanation.length:q.question.length)>105?" dense":"")+'"><b>'+String(q.number).padStart(2,"0")+'</b><div class="ws-question">'+
   (teacher?'<strong>'+mathText(q.answer)+'</strong><p>'+mathText(q.explanation)+'</p>'+notes(q):'<span>'+mathText(q.question)+'</span>'+(result.answerGrid?organizer(s.subject):'<div class="ws-space"></div>'))+
   '</div><button type="button" data-edit="'+q.number+'" aria-label="'+q.number+'번 문항 수정">수정</button></div>').join("");
  return '<article class="ws-paper'+(teacher?" answers":"")+(items.length>6?" compact":"")+(s.level==="elementary"&&s.grade<=2?" junior":"")+'" aria-label="'+name+' '+(n+1)+'쪽">'+heading+
   '<div class="ws-items'+(split?' two-columns':'')+'" style="--rows:'+items.length+';--half:'+Math.ceil(items.length/2)+'">'+questions+'</div><div class="ws-page-no">− &nbsp; '+(n+1)+' / '+s.pages+' &nbsp; −</div></article>';
 }
 function plain(s,sheets){
  return sheets.map((items,n)=>[grade(s)+" "+s.subject+" · "+s.unit+" ["+kind()+"]   "+(n+1)+" / "+s.pages,
   teacher?"정답·해설":"반 ______   번호 ______   이름 ______________",
   ...items.map(q=>q.number+". "+(teacher?q.answer+"\n"+q.explanation:q.question+"\n\n_________________________"))].join("\n\n")).join("\n\n\f\n\n");
 }
 function edit(num){
  const q=result.sheets.flat().find(q=>q.number===num);
  if(page==="exam")return examView.edit(q,()=>paperTools.commit(num));
  const names=[["question","문제",320],["answer","정답 또는 예시 답안",320],["explanation","해설 또는 채점 기준",320]];
  openModal(num+"번 문항 수정",'<form id="editItem">'+names.map(([k,label,max])=>'<div class="field"><label for="ws-'+k+'">'+label+'</label><textarea id="ws-'+k+'" maxlength="'+max+'" required rows="3">'+esc(q[k])+'</textarea></div>').join("")+
   '<div id="mathPreview"></div><div class="flex"><button id="cancelEdit" class="btn neutral" type="button">취소</button><button class="btn primary">수정 적용</button></div></form>');
  const preview=()=>{
   const sample=names.map(([k,label])=>'<div><small>'+label+'</small> '+mathText($("ws-"+k).value)+'</div>').join("");
   $("mathPreview").hidden=!sample.includes("math-frac");$("mathPreview").innerHTML=sample;
  };
  $("editItem").oninput=preview;preview();
  $("cancelEdit").onclick=()=>$("modal").close();
  $("editItem").onsubmit=e=>{
   e.preventDefault();
   const data={};
   for(const [k] of names){
    const node=$("ws-"+k);
    if(!node.value.trim()){node.value="";node.reportValidity();return}
    data[k]=node.value.trim().replace(/\s+/g," ");
   }
   Object.assign(q,data,{modified:true,verified:false});$("modal").close();paperTools.commit(num);toast("수정한 내용을 인쇄와 저장에 반영했습니다.");
  };
 }
 // 같은 문항은 학생용과 정답지에서 같은 쪽에 둔다. 설정한 쪽수 안에
 // 들어가지 않으면 글자와 그림의 실제 높이를 재어 문항 단위로 넘긴다.
 function paginate(exam,focus){
  const s=result.settings, all=result.sheets.flat();
  result.requestedPages??=s.pages;
  const probe=document.createElement("div"),sheets=[];
  probe.className="paper-probe";
  probe.setAttribute("aria-hidden","true");
  document.body.append(probe);
  result.twoColumns=new Set();
  function fits(items,split){
   for(const key of [false,true]){
    probe.innerHTML=(exam?examView.paper:paper)(s,items,sheets.length,key,split);
    const sheet=probe.querySelector(".ws-paper");
    if(exam){
     if(!examView.fits(sheet))return false;
    }else{
     const grid=sheet.querySelector(".ws-items");
     if(grid.scrollHeight>grid.clientHeight||grid.scrollWidth>grid.clientWidth+1||sheet.scrollHeight>sheet.clientHeight+1)return false;
    }
   }
   return true;
  }
  try{
   for(let pos=0;pos<all.length;){
    const target=Math.ceil((all.length-pos)/Math.max(1,result.requestedPages-sheets.length));
    let low=1,high=Math.min(8,target);
    let split=false;
    const trySize=n=>{
     const items=all.slice(pos,pos+n);
     if(fits(items,false)){split=false;return true}
     if(!exam&&fits(items,true)){split=true;return true}
     return false;
    };
    // 배수로 탐색한 뒤 한 쪽에 들어가는 마지막 문항을 찾는다.
    while(high>low&&trySize(high)){
     low=high;high=Math.min(target,2*low);
    }
    while(high-low>1){
     const n=Math.floor((low+high)/2);
     if(trySize(n))low=n;else high=n;
    }
    if(split)result.twoColumns.add(sheets.length);
    sheets.push(all.slice(pos,pos+low));pos+=low;
   }
  }finally{probe.remove()}
  result.sheets=sheets;s.pages=sheets.length;
  current=focus?Math.max(0,sheets.findIndex(items=>items.some(q=>q.number===focus))):Math.min(current,s.pages-1);
 }
 // 한 탭 안에서 같은 원고로 돌아올 때만 측정 결과를 재사용한다.
 // 복구한 문서와 편집한 문항은 학생용·정답지의 높이를 모두 다시 측정한다.
 const measured=new WeakSet();
 function render(focus,measure=true){
  const exam=page==="exam";
  if(measure){
   measured.delete(result);
   paperTools.prepare();paginate(exam,focus);
   if(document.fonts.status==="loaded")measured.add(result)
  }
  const {sheets,settings:s}=result;
  result.plain=exam?examView.plain(s,sheets,teacher):plain(s,sheets);
  $("out").innerHTML='<div class="ws-controls"><div class="ws-tabs" role="group" aria-label="출력할 자료">'+
   '<button id="wsStudent" aria-pressed="'+!teacher+'">학생용</button><button id="wsTeacher" aria-pressed="'+teacher+'">정답·해설</button></div>'+
   '<button id="wsPrint" class="btn primary">'+icon("print")+'인쇄 / PDF 저장</button></div>'+
   '<div class="ws-pager"><span>'+s.pages+'쪽 &nbsp;·&nbsp; '+s.count+'문제</span>'+(exam?'<button id="exZoom" class="subtle" aria-pressed="false">확대 보기</button>':"")+'<div><button class="icon-button" id="wsPrev" aria-label="이전 쪽">'+icon("left")+'</button><strong id="wsPosition"></strong><button class="icon-button" id="wsNext" aria-label="다음 쪽">'+icon("right")+'</button></div></div>'+
   (!teacher&&(!exam||s.count>s.choice_count+s.short_count)?'<div class="answer-settings"><label for="answerStyle">'+(exam?'서술형 답안':'답안 공간')+'</label><select id="answerStyle">'+opts(["밑줄","정리표"],result.answerGrid?"정리표":"밑줄")+'</select></div>':"")+
   (s.pages>result.requestedPages?'<p class="ws-auto" role="status">문항이 잘리지 않도록 요청한 '+result.requestedPages+'쪽을 '+s.pages+'쪽으로 나눴습니다.</p>':"")+
   paperTools.controls(teacher,current)+
   '<div class="ws-stack">'+sheets.map((items,n)=>(exam?examView.paper:paper)(s,items,n,teacher)).join("")+'</div>'+
   '<p class="ws-note">'+(teacher?"교사용 정답·해설":exam?"학생용 시험지":"학생용 학습지")+' 전체 '+s.pages+'쪽을 인쇄하거나 저장합니다. 배포 전 문항과 정답을 확인하세요.</p>';
  if($("answerStyle"))$("answerStyle").onchange=()=>{result.answerGrid=$("answerStyle").value==="정리표";paperTools.commit()};
  $("wsStudent").onclick=()=>{teacher=false;render(null,false)};
  $("wsTeacher").onclick=()=>{teacher=true;render(null,false)};
  $("wsPrev").onclick=()=>turn(current-1);
  $("wsNext").onclick=()=>turn(current+1);
  $("wsPrint").onclick=print;
  paperTools.bind(teacher,()=>current);
  $("out").querySelectorAll("[data-edit]").forEach(b=>b.onclick=()=>edit(+b.dataset.edit));
  if(exam)examView.fit();
  turn(current);
 }
 function turn(n){
  current=n;
  $("out").querySelectorAll(".ws-paper").forEach((node,i)=>node.classList.toggle("active",i===n));
  if(page==="exam")examView.turn(n);
  $("wsPosition").textContent=(n+1)+" / "+result.sheets.length;
  $("wsPrev").disabled=n===0;$("wsNext").disabled=n===result.sheets.length-1;
 }
 function show(){teacher=false;current=0;render(null,!measured.has(result)||document.fonts.status!=="loaded")}
 function print(){paperTools.print(teacher)}
 return {fields,read,bind,show,toolbar,validate,hint,filename,preset,render,organizer,edit,print};
})();
