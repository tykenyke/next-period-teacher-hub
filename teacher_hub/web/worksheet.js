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
  const grades=Array.from({length:level==="elementary"?6:3},(_,i)=>i+1);
  const subjects=[...new Set([...doc.subjects,"국어","수학","사회","과학","영어","도덕","음악","미술","체육","정보"])];
  const example=LEVELS[level].examples.worksheet;
  const step=(id,label,n,max)=>field(id,label,'<div class="stepper"><button type="button" data-step="-1" aria-label="'+label+' 줄이기">−</button>'+
   '<input id="'+id+'" type="number" inputmode="numeric" required min="1" max="'+max+'" value="'+esc(n)+'"><button type="button" data-step="1" aria-label="'+label+' 늘리기">+</button></div>');
  return '<div class="split">'+
   field("sheetGrade","학년",'<select id="sheetGrade">'+opts(grades,v.grade??ctx.grade,g=>(level==="elementary"?"초등 ":"중등 ")+g+"학년")+'</select>')+
   (exam?examView.subjectField(subject,field):field("subject","교과목",'<input id="subject" list="subjects" autocomplete="off" required maxlength="24" value="'+esc(subject)+'"><datalist id="subjects">'+opts(subjects,"")+'</datalist>'))+'</div>'+
   (exam?examView.headingFields(v,field):"")+
   field("unit","단원",'<input id="unit" required maxlength="60" value="'+esc(v.unit)+'" placeholder="예) '+esc(example.unit)+'">')+
   field("content","포함할 주요 내용",'<textarea id="content" required maxlength="1200" rows="3" placeholder="예) '+esc(example.content)+'">'+esc(v.content)+'</textarea>',"쉼표나 줄바꿈으로 구분하세요.")+
   '<fieldset class="ws-level"><legend>난이도</legend><div>'+["기초","표준","심화","혼합"].map(t=>'<label><input type="radio" name="difficulty" value="'+t+'" '+((v.difficulty||"혼합")===t?"checked":"")+'><span>'+t+'</span></label>').join("")+'</div></fieldset>'+
   '<div class="split ws-counts">'+step("pages","쪽수",v.pages??2,10)+step("count","전체 문제 수",v.count??8,40)+'</div>'+
   '<div id="distribution" role="status"></div>'+
   (exam?examView.typeFields(v,field):
   '<details class="ws-help"><summary>AI와 기본 학습지의 차이</summary><p>AI는 입력한 내용에 맞춰 새 문제와 모범 답안을 만듭니다. 기본 학습지는 인터넷 없이 만들 수 있어요. 분모가 같은 분수의 덧셈·뺄셈, 분수의 곱셈·나눗셈과 일차함수 예시에는 계산 문제와 풀이를, 다른 주제에는 생각을 쓰는 질문과 채점 기준을 제공합니다. “증발: 물이 수증기로 변하는 현상”처럼 낱말과 뜻을 적어도 됩니다.</p></details>');
 }
 function read(){
  return {grade:Number($("sheetGrade").value),subject:$("subject").value,unit:$("unit").value,
   content:$("content").value,difficulty:$("editor").elements.difficulty.value,
   pages:Number($("pages").value),count:Number($("count").value),...(page==="exam"?examView.read():{})};
 }
 function layout({pages,count,choice_count,short_count}){
  if(page==="exam"&&choice_count+short_count>count)return "선택형과 단답형의 합이 전체 문제 수보다 많습니다.";
  if(!Number.isInteger(pages)||pages<1||pages>10)return "쪽수는 1~10쪽으로 설정하세요.";
  if(!Number.isInteger(count)||count<1||count>40)return "전체 문제 수는 1~40개로 설정하세요.";
  if(count<pages)return "쪽마다 한 문제 이상 필요해요. 쪽수를 "+count+" 이하로 줄여 주세요.";
  if(count>pages*6)return "한 쪽에 최대 6문제입니다. "+Math.ceil(count/6)+"쪽 이상으로 늘려 주세요.";
  return "";
 }
 function hint(){
  if(page==="exam")examView.hint();
  const v=read(),error=layout(v),node=$("distribution");
  node.classList.toggle("bad",!!error);
  const range=Math.floor(v.count/v.pages)+(v.count%v.pages?"~"+Math.ceil(v.count/v.pages):"");
  node.textContent=error||"A4 "+v.pages+"쪽  ·  한 쪽에 "+range+"문제  ·  정답지 별도";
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
  return (grade(s)+"_"+s.subject+"_"+(s.layout?.name||"학습지")+"_"+s.unit+"_"+kind()).replace(/[\\/:*?"<>|]/g,"_");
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
  const [first,last]=subject.includes("수학")?["풀이 과정","답"]:
   subject.includes("과학")?["관찰 결과","해석"]:
   subject.includes("사회")||subject.includes("역사")?["자료 분석","결론"]:
   subject.includes("영어")?["Answer","Evidence"]:["생각","근거"];
  return '<div class="answer-grid"><div><b>'+first+'</b><span></span></div><div><b>'+last+'</b><span></span></div></div>';
 }
 function paper(s,items,n){
  const name=teacher?"교사용 정답·해설":"학생용 학습지";
  const heading='<div class="ws-head"><div class="ws-strap"><span>'+esc(grade(s))+' &nbsp; / &nbsp; '+esc(s.subject)+'</span><span>'+name+'</span></div>'+
   '<h3>'+mathText(s.unit)+'</h3><div class="ws-byline"><span>총 '+s.count+'문제 &nbsp;·&nbsp; '+s.difficulty+'</span>'+
   (teacher?'<span>문제 번호는 학생용과 같습니다.</span>':'<span>반 ______ &nbsp; 번호 ______ &nbsp; 이름 ______________</span>')+'</div></div>';
  const questions=items.map(q=>'<div class="ws-item'+((teacher?q.answer.length+q.explanation.length:q.question.length)>105?" dense":"")+'"><b>'+String(q.number).padStart(2,"0")+'</b><div class="ws-question">'+
   (teacher?'<strong>'+mathText(q.answer)+'</strong><p>'+mathText(q.explanation)+'</p>':'<span>'+mathText(q.question)+'</span>'+(result.answerGrid?organizer(s.subject):'<div class="ws-space"></div>'))+
   '</div><button type="button" data-edit="'+q.number+'" aria-label="'+q.number+'번 문항 수정">수정</button></div>').join("");
  return '<article class="ws-paper'+(teacher?" answers":"")+(s.level==="elementary"&&s.grade<=2?" junior":"")+'" aria-label="'+name+' '+(n+1)+'쪽">'+heading+
   '<div class="ws-items" style="--rows:'+items.length+'">'+questions+'</div><div class="ws-page-no">− &nbsp; '+(n+1)+' / '+s.pages+' &nbsp; −</div></article>';
 }
 function plain(s,sheets){
  return sheets.map((items,n)=>[grade(s)+" "+s.subject+" · "+s.unit+" ["+kind()+"]   "+(n+1)+" / "+s.pages,
   teacher?"정답·해설":"반 ______   번호 ______   이름 ______________",
   ...items.map(q=>q.number+". "+(teacher?q.answer+"\n"+q.explanation:q.question+"\n\n_________________________"))].join("\n\n")).join("\n\n\f\n\n");
 }
 function edit(num){
  const q=result.sheets.flat().find(q=>q.number===num);
  if(page==="exam")return examView.edit(q,render);
  const names=[["question","문제",160],["answer","정답 또는 예시 답안",90],["explanation","해설 또는 채점 기준",130]];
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
   Object.assign(q,data);$("modal").close();render();toast("수정한 내용을 인쇄와 저장에 반영했습니다.");
  };
 }
 function render(){
  const {sheets,settings:s}=result;
  const exam=page==="exam";
  result.plain=exam?examView.plain(s,sheets,teacher):plain(s,sheets);
  $("out").innerHTML='<div class="ws-controls"><div class="ws-tabs" role="group" aria-label="출력할 자료">'+
   '<button id="wsStudent" aria-pressed="'+!teacher+'">학생용</button><button id="wsTeacher" aria-pressed="'+teacher+'">정답·해설</button></div>'+
   '<button id="wsPrint" class="btn primary">'+icon("print")+'인쇄 / PDF 저장</button></div>'+
   '<div class="ws-pager"><span>'+s.pages+'쪽 &nbsp;·&nbsp; '+s.count+'문제</span>'+(exam?'<button id="exZoom" class="subtle" aria-pressed="false">확대 보기</button>':"")+'<div><button class="icon-button" id="wsPrev" aria-label="이전 쪽">'+icon("left")+'</button><strong id="wsPosition"></strong><button class="icon-button" id="wsNext" aria-label="다음 쪽">'+icon("right")+'</button></div></div>'+
   (!teacher&&(!exam||s.count>s.choice_count+s.short_count)?'<div class="answer-settings"><label for="answerStyle">'+(exam?'서술형 답안':'답안 공간')+'</label><select id="answerStyle">'+opts(["밑줄","정리표"],result.answerGrid?"정리표":"밑줄")+'</select></div>':"")+
   '<div class="ws-stack">'+sheets.map((items,n)=>exam?examView.paper(s,items,n,teacher):paper(s,items,n)).join("")+'</div>'+
   '<p class="ws-note">'+(teacher?"교사용 정답·해설":exam?"학생용 시험지":"학생용 학습지")+' 전체 '+s.pages+'쪽을 인쇄하거나 저장합니다. 배포 전 문항과 정답을 확인하세요.</p>';
  if($("answerStyle"))$("answerStyle").onchange=()=>{result.answerGrid=$("answerStyle").value==="정리표";render()};
  $("wsStudent").onclick=()=>{teacher=false;render()};
  $("wsTeacher").onclick=()=>{teacher=true;render()};
  $("wsPrev").onclick=()=>turn(current-1);
  $("wsNext").onclick=()=>turn(current+1);
  $("wsPrint").onclick=()=>window.print();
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
 function show(){teacher=false;current=0;render()}
 return {fields,read,bind,show,toolbar,validate,hint,filename,preset,render,organizer};
})();
