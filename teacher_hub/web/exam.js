"use strict";
const examView=(()=>{
 const circles="①②③④⑤", letters="ㄱㄴㄷㄹㅁ";
 const subjects=["국어","수학","영어","과학","사회","역사","도덕","정보","음악","미술","체육","기술·가정","실과"];
 const style=s=>["국어","영어","수학","과학","사회"].find(name=>s.includes(name))||Object.keys(info.subject_styles).find(k=>info.subject_styles[k].some(name=>s.startsWith(name)))||"일반";
 const label={국어:"읽기 지문",영어:"영어 지문·대화",수학:"수식·그래프",과학:"탐구 자료·보기",사회:"도표·자료 분석",일반:"교과 자료"};
 function example(subject,grade){
  const key=level==="high"&&(subject==="대수"||subject==="수학")?"등차수열":subject==="수학"&&level==="elementary"?(grade>=5?"곱셈":"덧셈"):subject;
  return info.exam_examples[key]||["",""];
 }
 function defaults(v){
  if(v.subject)return v;
  const subject=level==="high"?"대수":"수학",grade=ctx.grade;
  const [unit,content]=example(subject,grade);
  return {subject,grade,unit,content};
 }
 function subjectField(subject,field){
  const list=[...new Set([...subjects,...doc.subjects,...(level==="high"?Object.values(info.subject_styles).flat():[])])],custom=!list.includes(subject);
  return field("subject","교과목",`<select id="subject">${opts([...list,"직접 입력"],custom?"직접 입력":subject)}</select>
   <input id="customSubject" aria-label="직접 입력할 교과목" placeholder="교과목 입력" maxlength="24" value="${custom?esc(subject):""}" ${custom?"required":"hidden disabled"}>`);
 }
 function headingFields(v,field){
  const h=v.layout||{};
  return `<div id="examExamples"><span id="paperStyle"></span><button type="button" id="exampleFill">과목 예시 채우기</button></div>
   <div id="examHeader">
   ${field("examName","시험명",`<input id="examName" list="examNames" maxlength="36" required value="${esc(h.name??(level==="elementary"?"단원평가":"1학기 중간고사"))}"><datalist id="examNames">${opts(["단원평가","수행평가","1학기 중간고사","1학기 기말고사","2학기 중간고사","2학기 기말고사"],"")}</datalist>`)}
   <details class="exam-meta"><summary id="metaSummary"></summary>
    <div class="split">
     ${field("examTheme","머리말 양식",`<select id="examTheme">${opts(["영역형","학교 시험형"],h.theme||"영역형")}</select>`)}
     ${field("examMinutes","시험 시간(분)",`<input id="examMinutes" type="number" min="1" max="240" required value="${esc(h.minutes??(level==="elementary"?40:level==="high"?50:45))}">`)}
     ${field("examPeriod","교시",`<select id="examPeriod">${opts(["표시 안 함",...Array.from({length:9},(_,i)=>"제 "+(i+1)+"교시")],h.period||"제 1교시")}</select>`)}
     ${field("examDate","시행일",`<input id="examDate" type="date" value="${esc(h.date)}">`)}
    </div>
    ${field("examSchool","학교명 <small>선택</small>",`<input id="examSchool" maxlength="32" placeholder="인쇄할 때만 사용합니다" value="${esc(h.school??(ctx.mode==="demo"?"":doc.school.name))}">`)}
   </details></div>`;
 }
 function typeFields(v,field){
  const amount=(id,title,n)=>field(id,title,`<input type="number" min="0" required id="${id}" value="${esc(n)}">`);
  return `<div class="exam-types">
   ${amount("choiceCount","선택형",v.choice_count??6)}${amount("shortCount","단답형",v.short_count??1)}
   ${field("longCount","서술형",'<output id="longCount"></output>')}</div>
   <div id="examPoints"></div>
   ${paperTools.typeOptions(v.layout||{},field)}
   <details class="ws-help"><summary>출제 방법과 기본 예시 범위</summary>
    <p>AI는 입력한 단원과 주요 내용으로 출제합니다. 기본 출제는 수학 계산과 등차수열, 과학 실험, 사회 인구 자료, 국어와 영어 지문 예시(행사 안내문 포함)를 지원합니다. 그 외 과목은 서술형으로 만들거나, ‘용어:뜻’을 한 줄에 하나씩 5쌍 이상 입력하세요. 문항 수가 용어 수를 넘으면 짝 찾기와 복습 문제도 만듭니다.</p>
    <p>직접 출제하면 빈 문항에 지문, 표, 사진과 선택지를 넣을 수 있습니다. 시험명과 인쇄 정보, 첨부한 그림은 AI에 전송하지 않습니다.</p>
   </details>`;
 }
 function subject(){return $("subject").value==="직접 입력"?$("customSubject").value.trim():$("subject").value}
 function layout(){
  return {name:$("examName").value.trim(),theme:$("examTheme").value,period:$("examPeriod").value,
   date:$("examDate").value,school:$("examSchool").value.trim(),minutes:Number($("examMinutes").value),
   ...paperTools.typeValues()};
 }
 function read(){
  return {subject:subject(),choice_count:Number($("choiceCount").value),short_count:Number($("shortCount").value),layout:layout()};
 }
 function headingHint(){
  const h=layout();
  $("metaSummary").textContent=[h.theme,h.period==="표시 안 함"?"":h.period,h.minutes+"분","인쇄 설정"].filter(Boolean).join(" · ");
 }
 function hint(){
  const v=read(),n=Number($("count").value),rest=n-v.choice_count-v.short_count;
  $("longCount").textContent=rest>=0?rest:"–";
  $("paperStyle").textContent=label[style(v.subject)];
  $("exampleFill").hidden=!example(v.subject,Number($("sheetGrade").value))[0];
  $("examPoints").textContent=paperTools.typeHint(v);
  headingHint();
 }
 function fill(){
  const [unit,content]=example(subject(),Number($("sheetGrade").value));
  $("unit").value=unit;$("content").value=content;
 }
 function bind(){
  const fields=$("fields");
  $("count").oninput=()=>adjustCounts(Number($("count").value));
  let last=example(subject(),Number($("sheetGrade").value));
  function switchSubject(){
   const custom=$("subject").value==="직접 입력";
   $("customSubject").disabled=$("customSubject").hidden=!custom;
   $("customSubject").required=custom;
   if((!$("unit").value&&!$("content").value)||($("unit").value===last[0]&&$("content").value===last[1]))fill();
   last=example(subject(),Number($("sheetGrade").value));
  }
  $("subject").oninput=$("sheetGrade").oninput=switchSubject;
  $("exampleFill").onclick=()=>{fill();dirty()};
  $("examHeader").oninput=e=>{
   e.stopPropagation();headingHint();
   if(result?.sheets){
    result.settings.layout=layout();
    worksheetView.render();paperTools.changed();
   }
  };
  const button=document.createElement("button");
  button.id="manualExam";button.type="button";button.className="btn neutral block";button.textContent="빈 시험지에 직접 출제";
  fields.append(button);
  button.onclick=manual;
 }
 function adjustCounts(n){
  if(!Number.isSafeInteger(n)||n<1)return;
  $("choiceCount").value=Math.min(Number($("choiceCount").value),n);
  $("shortCount").value=Math.min(Number($("shortCount").value),n-Number($("choiceCount").value));
 }
 function manual(){
  const v=formValues();
  for(const input of $("fields").querySelectorAll("input:enabled,select"))if(!input.reportValidity())return;
  if(!v.unit.trim()){$("unit").reportValidity();return}
  if(!v.content.trim())v.content=v.unit;
  if(!worksheetView.validate(v))return;
  let scale=1;
  while(100*scale<v.count)scale*=10;
  const total=100*scale;
  const list=Array.from({length:v.count},(_,i)=>{
   const kind=i<v.choice_count?"선택형":i<v.choice_count+v.short_count?"단답형":"서술형";
   return {number:i+1,kind,question:"",material:"",statements:[],choices:kind==="선택형"?Array(5).fill(""):[],
    answer:"",explanation:"",points:(Math.floor(total/v.count)+Number(i>=v.count-total%v.count))/scale};
  });
  const sheets=[list]; // 미리보기에서 학생용과 정답지를 같은 번호로 나눈다.
  dirty();forms.exam=v;
  forms.examDraft={ai:"manual",settings:{...v,level,style:style(v.subject)},sheets};
  showResult(forms.examDraft);
  Support.pane("result");
  paperTools.changed();
  if(window.innerWidth<796)document.querySelector(".result").scrollIntoView({block:"start"});
 }
 function head(s,n,teacher){
  const h=s.layout,area=s.style==="과학"?"과학탐구":s.style==="사회"?"사회탐구":s.subject;
  const title=teacher?esc(s.subject)+" 정답 · 해설":esc(area)+" 영역";
  const school=esc([h.school,h.date?.replaceAll("-","."),h.name,s.variant+"형"].filter(Boolean).join("  ·  "));
  const summary=esc(s.summary);
  const time=esc((h.period==="표시 안 함"?"":h.period+"  ·  ")+h.minutes+"분");
  const identity=teacher?"교사용  ·  총 "+s.total+"점":"반 ______  번호 ______  이름 ______________";
  const sample=esc(LEVELS[s.level].title+" "+s.grade+"학년");
  if(h.theme==="학교 시험형"){
   return `<div class="ex-school"><div class="ex-banner">${school}</div>
    <div class="ex-gridhead"><b>${sample}</b><strong>${esc(s.subject)}${teacher?" 정답·해설":""}</strong><b>${time}</b>
     <span>${mathText(s.unit)}</span><span>${summary}</span><span>총 ${s.count}문항 · ${s.total}점</span>
    </div><div class="ex-id"><span>${identity}</span><span>${teacher?"채점용":"점수 __________"}</span></div></div>`;
  }
  return `<div class="ex-domain"><div class="ex-name">${school}</div>
   <div class="ex-title"><span>${time}</span><h3>${title}</h3><b>${n+1}</b></div>
   <div class="ex-line"><span>${sample}　${mathText(s.unit)}</span><span>${identity}</span></div>
   <div class="ex-line"><span>${summary}</span><span>총 ${s.count}문항　${s.total}점</span></div></div>`;
 }
 function graph(g){
  if(!g||typeof g!=="object")return "";
  if(g.type==="line"){
   if(![g.a,g.b].every(Number.isFinite))return "";
   const high=g.a+g.b,low=g.b,scale=79/Math.max(1,Math.abs(high),Math.abs(low));
   const y0=high<0?16:low<0?58:99;
   const factor=Math.min(scale,40/Math.abs(high||1),40/Math.abs(low||1));
   const y=x=>y0-(g.a*x+g.b)*factor;
   return `<svg class="ex-graph" viewBox="0 0 240 120" role="img" aria-label="두 점 (0, ${low}), (1, ${high})를 지나는 직선">
    <path d="M12 ${y0} H222 m-6 -3 6 3 -6 3 M64 112V6l-3 6m3-6 3 6" stroke="currentColor" fill="none"/>
    <path d="M64 ${y(1)}H162V${y0}" stroke="#666" stroke-dasharray="3 3" fill="none"/>
    <path d="M${64-9.8} ${y(-.1)}L171.8 ${y(1.1)}" stroke="#111" stroke-width="1.8"/>
    <circle cx="64" cy="${y(0)}" r="2.6"/><circle cx="162" cy="${y(1)}" r="2.6"/>
    <text x="53" y="${y0+12}">O</text><text x="229" y="${y0+4}">x</text><text x="49" y="10">y</text>
    <text x="14" y="${y(0)+3}">(0, ${low})</text><text x="173" y="${y(1)+4}">(1, ${high})</text></svg>`;
  }
  if(!Array.isArray(g.values)||!Array.isArray(g.labels)||g.values.length!==g.labels.length||!g.values.every(Number.isFinite))return "";
  const unit=72/Math.max(1,...g.values);
  return `<svg class="ex-graph" viewBox="0 0 240 120" role="img" aria-label="${esc(g.labels.map((t,i)=>t+" "+g.values[i]).join(", "))}">
   <path d="M12 10V97H230" stroke="#111" fill="none"/>
   ${g.values.map((v,i)=>`<rect x="${33+i*70}" y="${97-unit*v}" width="36" height="${unit*v}" fill="${["#c9d9e0","#91acb9","#577985"][i]}" stroke="#283d42"/>
    <text text-anchor="middle" x="${51+i*70}" y="${92-unit*v}">${v}</text><text text-anchor="middle" x="${51+i*70}" y="112">${esc(g.labels[i])}</text>`).join("")}</svg>`;
 }
 function material(q,s){
  const lines=q.material.split("\n").filter(l=>l.trim());
  let html="",table=false;
  for(const line of lines){
   if(line.includes("|")){
    if(!table)html+="<table>";
    const cell=table?"td":"th";
    html+="<tr>"+line.replace(/^\||\|$/g,"").split("|").map(c=>`<${cell}>${mathText(c.trim())}</${cell}>`).join("")+"</tr>";
    table=true;
   }else{
    if(table){html+="</table>";table=false}
    html+="<div>"+mathText(line)+"</div>";
   }
  }
  if(table)html+="</table>";
  const fig=paperTools.validPhoto(q.photo)?`<img class="ex-photo" src="${esc(q.photo)}" alt="${esc(q.alt||"문항 자료")}">`:graph(q.graphic);
  if(!fig&&!html)return "";
  const name={국어:"지문",영어:"Reading",과학:"탐구 자료",사회:"자료",수학:"",일반:"제시 자료"}[s.style];
  return `<div class="ex-source">${name?`<b>${name}</b>`:""}${html}${fig}</div>`;
 }
 function item(q,s,teacher){
  const num=`<b class="ex-number">${q.number}.</b>`;
  const pts=`<small>[${q.points}점]</small>`;
  const edit=s.variant==="B"?"":`<button type="button" data-edit="${q.number}" aria-label="${q.number}번 문항 수정">수정</button>`;
  if(teacher)return `<section class="ex-item ex-key">${edit}<div>${num} ${esc(q.kind)} ${pts}</div>
    <strong>${mathText(paperTools.key(q)||"미입력")}</strong><div>${mathText(q.explanation)}</div>${paperTools.notes(q)}</section>`;
  const prompt=`<div class="ex-stem">${num} ${mathText(q.question)} ${pts}</div>`;
  const source=material(q,s);
  const before=source&&["국어","영어"].includes(s.style);
  const view=q.statements.length?`<div class="ex-view"><b>&lt; 보 기 &gt;</b>${q.statements.map((t,i)=>`<div>${letters[i]}. ${mathText(t)}</div>`).join("")}</div>`:"";
  const compact=q.choices.every(c=>c.length<=5);
  const answer=q.choices.length?`<div class="ex-options ${compact?"compact":""}">${q.choices.map((t,i)=>`<div><i>${circles[i]}</i><span>${mathText(t)}</span></div>`).join("")}</div>`:
   q.kind==="서술형"&&result.answerGrid?worksheetView.organizer(s.subject):
   `<div class="ex-write ${q.kind==="서술형"?"long":""}">${q.kind==="서술형"?"풀이 / 답":"답"}<span></span></div>`;
  return `<section class="ex-item">${edit}${before?num+(s.style==="국어"?" 다음 글을 읽고 물음에 답하시오.":" 다음 자료를 읽고 물음에 답하시오.")+source+`<div class="ex-stem">${mathText(q.question)} ${pts}</div>`:prompt+source}${view}${answer}</section>`;
 }
 function paper(s,items,n,teacher){
  const mid=paperTools.format(n).columns===1?items.length:Math.ceil(items.length/2);
  const cols=[items.slice(0,mid),items.slice(mid)].filter(c=>c.length);
  return `<div class="exam-frame"><article style="${paperTools.style(n)}" class="ws-paper exam-paper ${s.layout.theme==="학교 시험형"?"school":""}" aria-label="${teacher?"교사용 정답·해설":"학생용 시험지"} ${n+1}쪽">
   ${head(s,n,teacher)}
   <div class="ex-body">${cols.map(c=>`<div class="ex-col">${c.map(q=>item(q,s,teacher)).join("")}</div>`).join("")}</div>
   <div class="ex-foot"><span>${esc(s.subject)}　${s.grade}학년</span><b><i>${n+1}</i><i>${s.pages}</i></b><span>${n+1===s.pages?"끝":"다음 쪽에 계속"}</span></div>
   </article></div>`;
 }
 function plain(s,sheets,teacher){
  return sheets.map((qs,i)=>[[s.layout.school,s.layout.name,s.variant+"형",s.subject+" "+s.grade+"학년",teacher?"정답·해설":"시험지",s.total+"점",(i+1)+" / "+s.pages].filter(Boolean).join(" · "),
   ...qs.map(q=>[q.number+". ["+q.points+"점] "+(teacher?(paperTools.key(q)||"미입력"):q.question),
   ...(teacher?[q.explanation,q.objective,q.rubric]:[q.material,q.photo||q.graphic?"[그림은 PDF 참조]":"",...q.statements.map((t,j)=>letters[j]+". "+t),...q.choices.map((t,j)=>circles[j]+" "+t)])].filter(Boolean).join("\n"))].join("\n\n")).join("\n\f\n");
 }
 function edit(q,render){
  const multiple=!!q.choices.length;
  const box=(id,title,text,max,rows=2)=>`<div class="field"><label for="ex-${id}">${title}</label><textarea id="ex-${id}" maxlength="${max}" rows="${rows}">${esc(text)}</textarea></div>`;
  openModal(q.number+"번 문항 수정 · "+q.kind,`<form id="editItem" class="exam-edit">
   <div class="field"><label for="ex-points">배점</label><input type="number" id="ex-points" min="0.000001" max="10000" step="any" required value="${q.points}"></div>
   ${box("question","문제",q.question,240)}
   ${box("material","지문·자료 <small>표는 열을 | 기호로, 행을 줄바꿈으로 구분하세요.</small>",q.material,1200,4)}
   <div class="field"><label for="ex-photo">그림·사진 <small>PNG, JPG, WebP · 최대 4MB · 인물 사진은 피하세요.</small></label><input type="file" id="ex-photo" accept="image/png,image/jpeg,image/webp">
   <div id="ex-figure"></div><button class="subtle" type="button" id="ex-remove">그림 지우기</button></div>
   <label for="ex-alt">그림 대체 설명</label><input id="ex-alt" maxlength="160" value="${esc(q.alt||"")}">
   <details class="pt-details"><summary>그래프 · 수식 입력</summary>
    <label for="ex-bars">막대그래프 자료 (항목 3개)</label>
    <input id="ex-bars" placeholder="봄 12, 여름 23, 가을 16" maxlength="90">
    <button type="button" class="btn neutral" id="ex-graph">그래프 적용</button>
    <p>분자는 위에, 분모는 아래에 표시합니다. 입력 예시 <code>1/2</code> → ${mathText("1/2")}　<code>(a+b)/(c+d)</code> → ${mathText("(a+b)/(c+d)")}<br>그림과 그래프 중 하나를 넣을 수 있습니다.</p>
   </details>
   ${box("statements","보기 <small>선택 사항 · 한 줄에 한 문장, 최대 5줄</small>",q.statements.join("\n"),650)}
   ${multiple?q.choices.map((c,i)=>`<div class="ex-choice"><label for="choice${i}">${circles[i]}</label><input id="choice${i}" maxlength="160" required value="${esc(c)}" ${q.kind==="OX"?"readonly":""}>${q.kind==="선택형"&&i?`<button type="button" class="btn neutral" data-swap="${i}" aria-label="${i+1}번째 선택지를 위로">↑</button>`:""}</div>`).join(""):""}
   ${multiple?`<div class="field"><label for="ex-answer">정답</label><select id="ex-answer" required><option value="">정답 선택</option>${opts(q.choices.map((_,i)=>i+1),q.answer,i=>circles[i-1])}</select></div>`:box("answer","정답 또는 모범 답안",q.answer,320)}
   ${box("explanation","해설 또는 채점 기준",q.explanation,320,3)}
   ${box("objective","출제 의도",q.objective,200)}
   ${box("rubric","채점 기준 · 부분 점수",q.rubric,320)}
   <div id="mathPreview"></div><p id="ex-error" role="alert"></p><div class="flex"><button type="button" class="btn neutral" id="cancelEdit">취소</button><button id="applyExam" class="btn primary">수정 적용</button></div></form>`,true);
  const formulaPreview=()=>{
   const sample=Array.from($("editItem").querySelectorAll("textarea,input:not([type=file])")).map(node=>mathText(node.value)).filter(t=>t.includes("math-frac"));
   $("mathPreview").hidden=!sample.length;
   $("mathPreview").innerHTML=sample.map(t=>"<div>"+t+"</div>").join("");
  };
  $("editItem").oninput=formulaPreview;formulaPreview();
  $("editItem").querySelectorAll("[data-swap]").forEach(b=>b.onclick=()=>{
   const i=Number(b.dataset.swap),a=$("choice"+(i-1)),d=$("choice"+i),answer=$("ex-answer");
   [a.value,d.value]=[d.value,a.value];
   if(+answer.value===i+1)answer.value=String(i);
   else if(+answer.value===i)answer.value=String(i+1);
   a.focus();formulaPreview();
  });
  let photo=paperTools.validPhoto(q.photo)?q.photo:null,graphic=q.graphic;
  const preview=()=>{
   $("ex-figure").innerHTML=photo?`<img class="ex-photo" alt="문항 그림" src="${esc(photo)}">`:graph(graphic);
   $("ex-remove").hidden=!(photo||graphic);
  };
  preview();
  $("ex-remove").onclick=()=>{if(!confirm("이 문항의 그림을 삭제하시겠습니까?"))return;photo=null;graphic=null;$("ex-photo").value="";preview()};
  const error=$("ex-error"),save=$("applyExam");
  $("ex-graph").onclick=()=>{
   const pairs=$("ex-bars").value.split(",").map(t=>t.trim().match(/^(.{1,6})\s+(\d{1,5}(?:\.\d{1,2})?)$/));
   if(pairs.length!==3||pairs.some(p=>!p)||new Set(pairs.map(p=>p[1])).size!==3){
    error.textContent="서로 다른 이름과 0 이상의 수를 세 쌍 적어 주세요. 예) 봄 12, 여름 23, 가을 16";return;
   }
   photo=null;graphic={type:"bar",labels:pairs.map(p=>p[1]),values:pairs.map(p=>+p[2])};
   $("ex-photo").value="";error.textContent="";preview();
  };
  $("ex-photo").onchange=async e=>{
   const file=e.target.files[0];if(!file)return;
   error.textContent="";
   if(file.size>4*1024*1024||!["image/png","image/jpeg","image/webp"].includes(file.type)){
    error.textContent="4MB 이하의 PNG, JPG, WebP 그림을 선택하세요.";return;
   }
   save.disabled=true;
   try{
    const data=await new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result);r.onerror=no;r.readAsDataURL(file)});
    const img=new Image();img.src=data;await img.decode();
    if(!save.isConnected)return;
    const canvas=document.createElement("canvas"),ratio=Math.min(1,1400/Math.max(img.naturalWidth,img.naturalHeight));
    canvas.width=Math.max(1,Math.round(img.naturalWidth*ratio));canvas.height=Math.max(1,Math.round(img.naturalHeight*ratio));
    canvas.getContext("2d").drawImage(img,0,0,canvas.width,canvas.height);
    photo=canvas.toDataURL("image/webp",.92);graphic=null;preview();
   }catch{error.textContent="그림을 열지 못했습니다."}
   finally{save.disabled=false}
  };
  $("cancelEdit").onclick=()=>$("modal").close();
  $("editItem").onsubmit=e=>{
   e.preventDefault();
   const value=k=>$("ex-"+k).value.trim();
   const statements=value("statements").split("\n").map(t=>t.trim()).filter(Boolean);
   const choices=q.choices.map((_,i)=>$("choice"+i).value.trim());
   if(!value("question")||!value("answer")){error.textContent="문제와 정답을 입력하세요.";return}
   if(statements.length>5||choices.some(t=>!t)||new Set(choices).size!==choices.length){
    error.textContent="보기는 다섯 줄까지, 선택지는 모두 서로 다르게 입력하세요.";return;
   }
   Object.assign(q,{question:value("question"),material:value("material"),explanation:value("explanation"),
    answer:value("answer"),photo,graphic,choices,statements,alt:value("alt"),points:+value("points"),
    objective:value("objective"),rubric:value("rubric"),modified:true,verified:false});
   $("modal").close();render();
  };
 }
 let observer,expanded=false;
 function leave(){observer?.disconnect();observer=null;expanded=false}
 function fits(sheet){
  return ![sheet,...sheet.querySelectorAll(".ex-col")].some(c=>c.scrollHeight>c.clientHeight+2||c.scrollWidth>c.clientWidth+2);
 }
 function fit(){
  observer?.disconnect();
  const stack=document.querySelector(".ws-stack");
  const frames=Array.from(stack.children);
  const bad=[];
  stack.classList.add("measuring");
  for(const [i,frame] of frames.entries()){
   const sheet=frame.firstElementChild;
   let size=paperTools.format(i).font||(level==="elementary"&&result.settings.grade<=2?13:11.5);
   while(size>=8.5){
    sheet.style.setProperty("--ex-size",size+"pt");
    if(fits(sheet))break;
    size-=.5;
   }
   if(size<8.5)bad.push(i+1);
  }
  stack.classList.remove("measuring");
  stack.classList.toggle("overflowing",bad.length>0);
  if(bad.length){
   const note=$("out").querySelector(".ws-note");
   note.classList.add("ex-warning");
   note.textContent=bad.join(", ")+"쪽이 인쇄 범위를 넘습니다. 수정 버튼에서 해당 지문이나 선택지를 줄여 주세요.";
   stack.before(note);
  }
  $("print").disabled=$("wsPrint").disabled=!!bad.length;
  const sizeFrames=()=>{
   const w=stack.clientWidth-2*parseFloat(getComputedStyle(stack).paddingLeft);
   if(!w||w<0)return;
   if(!stack.isConnected||!$("exZoom"))return;
   stack.classList.toggle("enlarged",expanded);
   $("exZoom").setAttribute("aria-pressed",String(expanded));
   $("exZoom").textContent=expanded?"한 쪽 보기":"확대 보기";
   for(const frame of frames){
    const sheet=frame.firstElementChild;
    const ratio=expanded?Math.max(1,w/sheet.offsetWidth*1.22):Math.min(1,w/sheet.offsetWidth);
    frame.style.width=sheet.offsetWidth*ratio+"px";
    frame.style.setProperty("--preview",ratio);
    frame.style.height=sheet.offsetHeight*ratio+"px";
   }
  };
  $("exZoom").onclick=()=>{expanded=!expanded;stack.scrollLeft=0;sizeFrames()};
  sizeFrames();
  observer=new ResizeObserver(sizeFrames);observer.observe(stack);
 }
 function turn(n){
  document.querySelectorAll(".exam-frame").forEach((f,i)=>f.classList.toggle("on",n===i));
 }
 return {style,adjustCounts,defaults,subjectField,headingFields,typeFields,read,hint,bind,paper,plain,edit,fit,fits,turn,leave,graph};
})();
