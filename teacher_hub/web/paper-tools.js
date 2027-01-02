"use strict";
/* 문항 순서, 학생용·교사용 정답, 지면 설정은 같은 문서 객체에서만 계산한다. */
const paperTools=(()=>{
 const circ="①②③④⑤";
 const nums="㉠㉡㉢㉣㉤";
 const chars="가나다라마";
 const all=()=>result.sheets.flat();
 const validPhoto=x=>typeof x==="string"&&/^data:image\/(?:png|jpeg|webp);base64,/i.test(x);
 const key=q=>!q.choices?.length?q.answer:q.kind==="OX"?q.choices[+q.answer-1]:circ[+q.answer-1];
 const notes=q=>[q.objective&&["출제 의도",q.objective],q.rubric&&["채점",q.rubric]]
  .filter(Boolean).map(([name,t])=>`<p class="pt-guide"><b>${name}</b> ${mathText(t)}</p>`).join("");
 const alter=()=>result.settings.variant==="B";
 const isExam=()=>page==="exam";
 const changed=()=>document.dispatchEvent(new Event("paperchange"));
 const round=n=>Math.round(n*1e8)/1e8;
 const flatten=x=>String(x??"").normalize("NFKC").toLowerCase().replace(/\s/g,"");
 const btn=(k,label,id="")=>`<button type="button" class="btn neutral pt-small" data-act="${k}" ${id?`id="${id}"`:""}>${label}</button>`;
 function typeOptions(h,field){
  return `<details class="pt-details" ${h.ox||h.pairCount?"open":""}><summary>4지선다 · OX · 연결형 설정</summary>
   ${field("pt-choice","선택지 수",`<select id="pt-choice">${opts([5,4],h.choices||5,i=>i+"지선다")}</select>`)}
   <p>선택형 중 마지막 문항을 OX 또는 연결형으로 바꿉니다. 직접 출제에서는 OX 정답을 꼭 지정하세요.</p>
   <div class="split">${["ox","pairCount"].map((k,i)=>field("pt-"+k,["OX 문항 수","연결형 문항 수"][i],`<input type="number" id="pt-${k}" min="0" required value="${+h[k]||0}">`)).join("")}</div>
   <label for="pt-pairs">연결할 짝 · 1문항당 3쌍</label><textarea id="pt-pairs" rows="3" maxlength="4000" placeholder="예각 | 직각보다 작은 각&#10;직각 | 90°인 각&#10;둔각 | 직각보다 크고 180°보다 작은 각">${esc(h.pairs)}</textarea>
   <p>한 줄에 한 쌍씩 적어 주세요. 연결형의 지정 자료는 이 기기에서 조합합니다.</p></details>`;
 }
 function typeValues(){
  return {choices:+$("pt-choice").value,ox:+$("pt-ox").value,pairCount:+$("pt-pairCount").value,pairs:$("pt-pairs").value};
 }
 function pairList(h){
  return (h.pairs||"").trim().split(/\r?\n/).filter(t=>t.trim()).map(t=>t.split("|").map(p=>p.trim()));
 }
 function invalid(v){
  if(!v.layout)return "";
  const {ox,pairCount}=v.layout;
  if(ox+pairCount>v.choice_count)return "OX와 연결형은 선택형 수 안에서 설정하세요.";
  if(pairCount){
   const pairs=pairList(v.layout);
   if(pairs.length!==pairCount*3||pairs.some(p=>p.length!==2||!p[0]||!p[1]))return `‘용어 | 뜻’ 형식으로 연결할 짝 ${pairCount*3}쌍을 입력하세요.`;
   for(let i=0;i<pairs.length;i+=3){
    for(const k of [0,1])if(new Set(pairs.slice(i,i+3).map(p=>flatten(p[k]))).size<3)return "연결할 짝 세 개는 각각 다른 용어와 뜻이어야 합니다.";
   }
  }
  return "";
 }
 function typeHint(v){
  const h=v.layout;
  return invalid(v)||`${h.choices}지선다 ${v.choice_count-h.ox-h.pairCount} · OX ${h.ox} · 연결형 ${h.pairCount} · 총 100점 자동 배점`;
 }
 function convert(q,mode,i,h,manual){
  if(mode==="연결형"){
   const pairs=pairList(h).slice(i*3,i*3+3);
   if(pairs.length!==3)return;
   const order=i%2?[2,0,1]:[1,2,0];
   const lines=pairs.map((row,j)=>`(${chars[j]}) ${row[0]} | ${nums[j]} ${pairs[order[j]][1]}`);
   Object.assign(q,{kind:mode,verified:false,question:"서로 알맞은 짝을 찾아 기호로 연결하세요.",material:["왼쪽 | 오른쪽",...lines].join("\n"),
    choices:[],statements:[],graphic:null,answer:pairs.map((_,j)=>`(${chars[j]})–${nums[order.indexOf(j)]}`).join(", "),
    explanation:pairs.map(p=>p.join(" — ")).join("\n"),objective:"용어와 뜻의 관계를 구분한다.",rubric:"알맞은 연결 1개당 배점의 1/3",review:[]});
  }else if(mode==="OX"){
   const yes=i%2===0, correct=+q.answer-1;
   const proposed=q.choices[yes?correct:(correct+1)%q.choices.length];
   Object.assign(q,{kind:"OX",verified:false,question:manual?"":q.question+`\n제시한 답 ‘${proposed}’이 맞으면 O, 틀리면 X를 고르세요.`,
    explanation:manual?"":`알맞은 답은 ‘${q.choices[correct]}’입니다. ${q.explanation}`,answer:manual?"":yes?"1":"2",choices:["O","X"]});
  }else if(q.choices.length===5&&h.choices===4){
   if(q.answer==="5"){q.choices.splice(3,1);q.answer="4"}
   else q.choices.pop();
  }
 }
 function prepare(){
  const s=result.settings, qs=all(), h=s.layout||{};
  s.count=qs.length;
  s.grade=Number(s.grade)||1;
  qs.forEach((q,i)=>q.number=i+1);
  if(!isExam())return;
  const count=s.choice_count;
  if(!result.typesApplied){
   qs.forEach((q,i)=>{
    if(q.kind!=="선택형")return;
    const from=i-(count-(h.pairCount||0)),pos=from+(h.ox||0);
    convert(q,from>=0?"연결형":pos>=0?"OX":"선택형",from>=0?from:pos,h,result.ai==="manual");
   });
   result.typesApplied=true;
  }
  s.variant=s.variant==="B"?"B":"A";
  s.total=round(qs.reduce((n,q)=>n+(+q.points||0),0));
  s.summary=["선택형","OX","연결형","단답형","서술형"].map(t=>[t,qs.filter(q=>q.kind===t).length])
   .filter(([,n])=>n).map(([t,n])=>t+" "+n).join("  ");
  // Ensure every printable field from a recovered backup uses numbers, never raw HTML.
  qs.forEach(q=>q.points=+q.points||0);
 }
 function commit(focus){
  const qs=all(),s=result.settings;
  if(isExam()){
   s.choice_count=qs.filter(q=>["선택형","OX","연결형"].includes(q.kind)).length;
   s.short_count=qs.filter(q=>q.kind==="단답형").length;
  }
  forms[draftKey()]=result;
  worksheetView.render(focus);
  changed();
  if(focus&&$("out").querySelector(`[data-edit="${focus}"]`))$("out").querySelector(`[data-edit="${focus}"]`).focus({preventScroll:true});
 }
 function format(n){
  const raw=result.pageStyles?.[n]||result.pageStyle||{};
  const limit=(x,a,b)=>Math.max(a,Math.min(b,Number(x)||a));
  return {font:raw.font?limit(raw.font,9,18):0,margin:raw.margin?limit(raw.margin,9,25):0,space:raw.space?limit(raw.space,5,80):0,columns:+raw.columns===1?1:2};
 }
 function style(n){
  const f=format(n);
  return [f.margin&&`--pt-margin:${f.margin}mm`,f.space&&`--pt-space:${f.space}mm`,f.font&&`--pt-font:${f.font}pt`].filter(Boolean).join(";");
 }
 function toggled(){
  // Reversing an indexed option twice is the identity. Never reorder O/X, matching or position-dependent answers.
  const list=all().reverse();
  for(const q of list){
   if(q.kind!=="선택형"||!q.answer||/모두|위의|위에|앞의|①|②|③|④|⑤|[1-5]번/.test([q.question,q.explanation,...q.choices].join(" ")))continue;
   q.choices.reverse();q.answer=String(q.choices.length+1-Number(q.answer));
  }
  result.sheets=[list];result.settings.variant=alter()?"A":"B";commit(1);
  $("ptVariant").focus({preventScroll:true});
 }
 // Independent exact rational comparison for plain arithmetic, including signed and decimal fractions.
 function rational(raw){
  const m=String(raw).trim().replace(/[−–]/g,"-").replace(/\s*[⁄∕/]\s*/g,"/").match(/^([+-]?\d{1,12})(?:\.(\d{1,8})|\/([+-]?\d{1,10}))?$/);
  if(!m)return null;
  const n=BigInt(m[1]+(m[2]||"")),d=m[2]?10n**BigInt(m[2].length):BigInt(m[3]||1);
  if(!d)return null;
  return [n,d];
 }
 function calculate(q){
  if(q.kind==="OX"||q.kind==="연결형")return;
  const text=q.question.trim().replace(/[−–]/g,"-").replace(/\s*[⁄∕/]\s*/g,"/")
   .replace(/ 풀이 과정을 함께 쓰세요\.$/,"")
   .replace(/^다음(?:\s*식)?(?:을|의 값을)?\s*(?:계산|구)(?:해 보세요|하세요|하시오|하여라)[.:：]?\s*/,"");
  const m=text.match(/^([+-]?\d+(?:[./]\d+)?)\s*([×÷+\-])\s*([+-]?\d+(?:[./]\d+)?)\s*(?:[을를]\s*계산(?:하세요|하시오|해 보세요|하여라)|의\s*값(?:은|을\s*구(?:하세요|하시오|해 보세요|하여라))|=\s*)?[.?]?$/);
  if(!m)return;
  const a=rational(m[1]),b=rational(m[3]),v=rational(q.choices?.length?q.choices[Number(q.answer)-1]:q.answer);
  if(!a||!b||!v)return;
  const [x,y]=a,[u,w]=b,[n,d]=v;
  const [top,base]={"+":[x*w+y*u,y*w],"-":[x*w-y*u,y*w],"×":[x*u,y*w],"÷":[x*w,y*u]}[m[2]];
  return !!base&&top*d===n*base;
 }
 function review(q){
  const checked=calculate(q);
  const messages=[...(Array.isArray(q.review)?q.review:[])].map(String)
   .filter(msg=>checked===undefined||!msg.startsWith("자동 검산 범위 밖입니다."));
  if(!q.question.trim()||!String(q.answer).trim())messages.push("문제 또는 정답 미입력");
  if(isExam()&&!(Number.isFinite(q.points)&&q.points>0))messages.push("양수 배점 필요");
  if(q.choices?.length){
   if(!q.choices[+q.answer-1])messages.push("정답 번호 확인");
   const seen=[];
   for(const choice of q.choices){
    const val=rational(choice);
    if(!choice.trim()||seen.some(c=>flatten(c.text)===flatten(choice)||val&&c.val&&val[0]*c.val[1]===val[1]*c.val[0])){
     messages.push("빈 선택지 또는 값이 같은 선택지");break;
    }
    seen.push({text:choice,val});
   }
  }
  if(checked===false)messages.push("계산 결과와 정답 불일치");
  const raw=[q.question,q.material,...(q.choices||[]),q.answer,q.explanation].join(" ");
  if(/\/\s*0(?![\d.\/])|÷\s*0(?![\d.\/])/.test(raw))messages.push("0으로 나누는 식 확인");
  if(/\\(?:d|t)?frac\b/.test(raw.replace(/\\(?:d|t)?frac\s*\{[^{}]+\}\s*\{[^{}]+\}/g,"")))messages.push("분수 괄호 확인");
  if(/(?:정답|해설|모범 답안)\s*[:：]/.test([q.question,q.material,...(q.statements||[])].join(" ")))messages.push("문제에 정답 표시 가능성");
  if(q.photo&&!q.alt?.trim())messages.push("그림 대체 설명 확인");
  if(q.modified&&!messages.length&&checked!==true)messages.push("편집 후 정답과 해설 대조 필요");
  return [...new Set(messages)];
 }
 function issues(){
  const seen=new Map(), rows=[];
  for(const q of all()){
   const id=flatten([q.question,q.material,...(q.statements||[])].join(" "));
   const list=review(q);
   if(id&&seen.has(id))list.push(seen.get(id)+"번 문항과 중복");
   seen.set(id,q.number);
   if(list.length)rows.push([q.number,list.join(" · ")]);
  }
  return rows;
 }
 function reviewGroups(rows){
  const groups=new Map();
  for(const [k,reason] of rows){
   if(!groups.has(reason))groups.set(reason,[]);
   groups.get(reason).push(k);
  }
  return [...groups].sort(([a],[b])=>Number(b.includes("정답 불일치"))-Number(a.includes("정답 불일치")));
 }
 function controls(teacher,n){
  const exam=isExam(),v=exam&&alter(),s=result.settings;
  const checks=issues(),warnings=(result.warnings||[]).filter(w=>!/^교사 확인이 필요한 문항이 \d+개/.test(w)).map(w=>`<div>${esc(w)}</div>`).join("");
  const groups=reviewGroups(checks);
  const mismatch=checks.filter(([,reason])=>reason.includes("정답 불일치")).length;
  const label=mismatch?"정답 불일치 "+mismatch+"문항 · 확인 대상":checks.every(([,reason])=>reason.startsWith("자동 검산 범위 밖입니다."))&&checks.length?"자동 검산 미지원":"교사 확인 필요";
  return `<div class="pt-actions">
   ${v?btn("variant","A형으로 돌아가기","ptVariant"):btn("manage","문항 편집","ptManage")}
   ${exam&&!v?btn("variant","B형 만들기","ptVariant"):""}
   ${exam?btn("layout","쪽 설정")+btn("answer","답안지"):""}
   ${btn("export","문서 저장","ptExport")}
  </div>
  ${v?'<p class="pt-banner">B형 · 문항과 선택지 순서를 바꿨습니다. 내용을 수정하려면 A형으로 돌아가세요.</p>':""}
  ${teacher?'<p class="pt-banner pt-alert" role="status">정답이 포함된 교사용 문서입니다. 학생에게 배포하지 마세요.</p>':""}
  ${checks.length||warnings?`<details class="pt-details pt-alert" id="ptReview" ${mismatch?"open":""}><summary>${label} · ${checks.length?checks.length+"문항":"출제 범위"}</summary>
   ${warnings}${groups.map(([reason,ids])=>`<p><strong>${esc(reason)}</strong></p><div class="pt-actions">${ids.map(k=>v?k+"번":btn("edit-"+k,k+"번 수정")).join(" ")}</div>`).join("")}</details>`:""}`;
 }
 function points(qs){
  let scale=1;
  while(100*scale<qs.length)scale*=10;
  const total=scale*100,base=Math.floor(total/qs.length),r=total%qs.length;
  qs.forEach((q,i)=>q.points=(base+Number(i>=qs.length-r))/scale);
 }
 let memory=[];
 const getBank=()=>window.paperStore?.getBank?.()||memory;
 function setBank(list){
  if(window.paperStore?.setBank)return window.paperStore.setBank(list);
  memory=list;return false;
 }
 function store(q){
  const list=getBank();
  const item={q:structuredClone(q),subject:result.settings.subject,unit:q.sourceUnit||result.settings.unit,grade:result.settings.grade,level,source:page};
  const existing=list.some(i=>i.q.question===q.question&&i.q.material===q.material&&i.subject===item.subject);
  if(existing){toast("같은 문항이 이미 문제은행에 있습니다.");return}
  toast(setBank([item,...list])?"문제은행에 저장했습니다.":"문제은행에 추가했습니다. 현재 탭에서만 유지됩니다.");
 }
 function importItem(item){
  const q=structuredClone(item.q);
  if(!isExam()&&item.source==="exam"){
   if(q.photo||q.graphic)throw Error("그림 문항은 시험지로 가져와 주세요.");
   q.question=[q.material,q.question,...q.statements,...q.choices.map((t,j)=>circ[j]+" "+t)].filter(Boolean).join("\n");
   if(q.choices.length)q.answer=key(q)+" "+q.choices[+q.answer-1];
   q.choices=[];q.material="";q.statements=[];
  }else if(isExam()&&item.source==="worksheet"){
   Object.assign(q,{choices:[],statements:[],material:"",kind:"단답형",points:1});
  }
  if(item.subject!==result.settings.subject||item.grade!==result.settings.grade||item.level!==level){
   q.modified=true;q.verified=false;
  }
  result.sheets.at(-1).push(q);commit(all().length);
 }
 function library(){
  let list=getBank();
  openModal("문제은행",`<label for="ptSearch">교과 · 단원 · 문제 검색</label><input id="ptSearch" type="search" placeholder="검색어">
   <p class="pt-caption">문항을 추가하면 마지막에 이어집니다. 배점과 대상 학년을 확인하세요.</p>
   <div id="ptBank"></div>${btn("manage","문항 편집으로 돌아가기")}`,true);
  $("modalBody").querySelector('[data-act="manage"]').onclick=()=>manage();
  function redraw(){
   const match=flatten($("ptSearch").value);
   $("ptBank").innerHTML=list.map((item,i)=>({item,i})).filter(({item})=>flatten([item.subject,item.unit,item.q.question].join(" ")).includes(match))
    .sort((a,b)=>Number(!!b.item.star)-Number(!!a.item.star)).map(({item,i})=>`<div class="pt-row" data-idx="${i}">
     <div>${esc(item.grade)}학년 · ${esc(item.subject)} · ${esc(item.unit)}<br>${mathText(item.q.question)}</div>
     <div>${btn("add","추가")}${btn("star",item.star?"★ 해제":"☆ 즐겨찾기")}${btn("delete","삭제")}</div></div>`).join("")||'<p class="pt-caption">저장한 문항이 없습니다.</p>';
  }
  $("ptSearch").oninput=redraw;redraw();
  $("ptBank").onclick=e=>{
   const b=e.target.closest("button[data-act]");if(!b)return;
   const i=+b.closest("[data-idx]").dataset.idx;
   try{
    if(b.dataset.act==="add"){importItem(list[i]);manage(all().length);return}
    list=structuredClone(list);
    if(b.dataset.act==="delete"){if(!confirm("문제은행에서 이 문항을 삭제할까요?"))return;list.splice(i,1)}
    else list[i].star=!list[i].star;
    setBank(list);redraw();
   }catch(err){toast(err.message)}
  };
 }

 async function regenerate(i,node){
  const target=result, list=all(),q=list[i];
  if(q.kind==="연결형"){toast("연결형은 직접 입력한 짝으로 구성됩니다. 문항 수정에서 편집하세요.");return}
  const v=formValues(), h=v.layout;
  const row=target.unitText?.split("\n").map(line=>line.split("|").map(t=>t.trim())).find(parts=>parts[0]===q.sourceUnit);
  const request={level,grade:v.grade,unit:row?.[0]||v.unit,subject:v.subject,content:row?(row.slice(2).join("|").replaceAll(";","\n")||row[0]):v.content||v.unit,pages:1,count:1,
   difficulty:q.difficulty||v.difficulty,ai:false,variation:(result.variation||0)+1};
  for(const k of ["semester","academic_year","allow_advanced"])if(v[k]!=null)request[k]=v[k];
  if(isExam())Object.assign(request,{choice_count:+!!q.choices.length,short_count:+(q.kind==="단답형")});
  const before=node.textContent;node.disabled=true;node.textContent="생성 중";
  try{
   const next=(await call(page,request)).sheets[0][0];
   if(result!==target||!node.isConnected||!$("modal").open)return;
   result.variation=request.variation;
   if(row)next.sourceUnit=row[0];
   if(isExam()){
    convert(next,q.kind,i,{...h,choices:q.kind==="선택형"?q.choices.length:h.choices},false);
    next.points=q.points;
   }
   if(list.some(t=>t.question===next.question&&t.material===next.material)){
    $("ptFeedback").textContent="같은 문제가 생성되어 기존 문항을 유지합니다. 한 번 더 시도하거나 직접 수정하세요.";return;
   }
   openModal("새 문항 확인",`<h3>기존 ${i+1}번</h3><p>${mathText(q.question)}</p>
    <h3>새 문항</h3><p>${mathText(next.question)}</p><p>${mathText(next.material||"")}</p>
    <p>${(next.choices||[]).map((c,j)=>circ[j]+" "+mathText(c)).join("　")}</p>
    <p>정답　${mathText(key(next))}</p><p>${mathText(next.explanation)}</p>
    <div class="pt-actions">${btn("keep","기존 문항 유지","ptKeep")}${btn("apply","새 문항 적용","ptReplace")}</div>`);
   $("ptKeep").onclick=()=>manage(i+1);
   $("ptReplace").onclick=()=>{list[i]=next;result.sheets=[list];$("modal").close();commit(i+1)};
  }catch(e){if($("ptFeedback"))$("ptFeedback").textContent=e.message}
  finally{node.disabled=false;node.textContent=before}
 }
 // Largest remainders keep the total unchanged even when ratios do not divide evenly.
 function unitPlan(text,n){
  const rows=text.trim().split(/\n/).filter(x=>x.trim()).map(line=>{
   const [unit,weight,...rest]=line.split("|").map(v=>v.trim());
   return {unit,weight:+weight,content:rest.join("|").replaceAll(";","\n")||unit};
  });
  if(!n)throw Error("직접 입력한 연결형은 단원별 출제 대상에서 제외됩니다.");
  if(rows.length<2||rows.length>n)throw Error("출제 가능한 문항 수 이내에서 단원을 두 개 이상 입력하세요.");
  if(rows.some(r=>!r.unit||r.unit.length>60||!Number.isSafeInteger(r.weight)||r.weight<1||r.weight>10000||r.content.length>1200))
   throw Error("단원은 60자 이내, 비중은 1~10000의 정수, 주요 내용은 1200자 이내로 입력하세요.");
  if(new Set(rows.map(r=>flatten(r.unit))).size!==rows.length)throw Error("중복된 단원은 한 줄로 합쳐 주세요.");
  const sum=rows.reduce((s,r)=>s+r.weight,0);
  rows.forEach(r=>{r.count=Math.floor(n*r.weight/sum);r.remainder=(n*r.weight)%sum});
  const extra=n-rows.reduce((s,r)=>s+r.count,0);
  [...rows].sort((a,b)=>b.remainder-a.remainder).slice(0,extra).forEach(r=>r.count++);
  if(rows.some(r=>r.count===0))throw Error("0문항이 되는 단원이 있습니다. 문항 수나 비중을 조절하세요.");
  return rows;
 }
 function mix(){
  const target=result,list=all(),v=formValues(),s=result.settings;
  const slots=list.map((q,i)=>({q,i})).filter(t=>t.q.kind!=="연결형");
  const seed=result.unitText||[v.unit,"1",v.content.replaceAll("\n",";")].join(" | ")+"\n";
  openModal("단원별 출제",`<form id="ptMixForm">
   <label for="ptMixRows">단원 | 비중 | 주요 내용</label>
   <textarea rows="6" id="ptMixRows" required placeholder="일차함수 | 3 | 기울기와 y절편&#10;일차부등식 | 2 | 일차부등식의 해">${esc(seed)}</textarea>
   <p class="pt-caption">한 줄에 한 단원씩 입력하세요. 3 대 2로 배분하려면 각 비중에 3과 2를 적으세요. 주요 내용은 생략하거나 여러 항목을 세미콜론(;)으로 구분할 수 있습니다.</p>
   <p class="pt-caption">현재 ${slots.length}문항을 기본 출제로 바꿉니다. 연결형은 그대로 두며 나머지 문항은 번호별 유형과 배점을 유지합니다. AI는 호출하지 않습니다.</p>
   <p id="ptMixPlan" role="status"></p>
   <button class="btn primary" id="ptMixPreview">새 문항 미리 보기</button>
   <div id="ptFeedback" role="alert"></div>
   <div id="ptMixOutput"></div></form>`,true);
  const input=$("ptMixRows"),preview=$("ptMixPreview"),out=$("ptMixOutput"),msg=$("ptFeedback");
  const update=()=>{
   out.replaceChildren();msg.textContent="";
   try{
    const rows=unitPlan(input.value,slots.length);
    $("ptMixPlan").textContent=rows.map(r=>r.unit+" "+r.count+"문항").join(" · ");
    preview.disabled=false;
   }catch(e){$("ptMixPlan").textContent=e.message;preview.disabled=true}
  };
  input.oninput=update;update();
  $("ptMixForm").onsubmit=async event=>{
   event.preventDefault();update();if(preview.disabled)return;
   const rows=unitPlan(input.value,slots.length);
   const active=()=>result===target&&input.isConnected&&$("modal").open;
   input.disabled=preview.disabled=true;
   const next=[...list],warnings=new Set();
   let start=0,ox=0;
   try{
    for(const row of rows){
     msg.textContent=`${row.unit} 문항을 구성하는 중…`;
     const slice=slots.slice(start,start+row.count);start+=row.count;
     // The generation API always returns choices first, then short and extended answers.
     const rank=t=>t.q.choices.length?0:t.q.kind==="단답형"?1:2;
     if(isExam())slice.sort((a,b)=>rank(a)-rank(b));
     const tiers=slice.map(t=>t.q.difficulty);
     const request={level,subject:s.subject,grade:s.grade,unit:row.unit,content:row.content,ai:false,
      count:row.count,pages:1,difficulty:v.difficulty,semester:v.semester,academic_year:v.academic_year,allow_advanced:v.allow_advanced};
     if(tiers.every(t=>t&&Object.hasOwn(info.difficulties,t)))request.tier_plan=tiers;
     if(isExam())Object.assign(request,{choice_count:slice.filter(t=>rank(t)===0).length,short_count:slice.filter(t=>rank(t)===1).length});
     const response=await call(page,request);
     if(!active())return;
     for(const w of response.warnings||[])warnings.add(w);
     const generated=response.sheets.flat();
     if(generated.length!==row.count)throw Error("생성된 문항 수를 확인해 주세요.");
     slice.forEach(({q,i},j)=>{
      const fresh=generated[j];
      if(isExam()){convert(fresh,q.kind,q.kind==="OX"?ox++:j,{choices:q.choices.length},false);fresh.points=q.points}
      fresh.sourceUnit=row.unit;next[i]=fresh;
     });
    }
    msg.textContent="현재 문서는 아직 바뀌지 않았습니다. 아래 문항과 정답을 확인하세요.";
    out.innerHTML=`<div class="pt-actions">${btn("apply","새 문항 적용","ptMixApply")}${btn("back","기존 문항 유지","ptMixKeep")}</div>
     ${[...warnings].map(w=>`<p>${esc(w)}</p>`).join("")}
     ${slots.map(({i})=>`<div class="pt-row"><b>${i+1}번 · ${esc(next[i].sourceUnit)}</b>
       <p>${mathText(next[i].question)}</p><p>${mathText(next[i].material||"")}</p>
       ${(next[i].choices||[]).map((t,j)=>circ[j]+" "+mathText(t)).join("　")}
       <p>정답　${mathText(key(next[i]))}</p></div>`).join("")}`;
    $("ptMixKeep").onclick=()=>manage();
    $("ptMixApply").onclick=()=>{
     if(!active())return;
     target.unitText=input.value;target.sheets=[next];target.warnings=[...warnings];target.ai="local";
     target.settings.unit=rows.map(row=>row.unit).join(" · ");
     $("modal").close();commit(1);
     $("resultBadge").textContent="단원별 기본 출제";
    };
    $("ptMixApply").focus();
   }catch(e){msg.textContent="기존 문항을 유지했습니다. "+e.message}
   finally{input.disabled=preview.disabled=false}
  };
 }
 function manage(focus){
  const list=all(), exam=isExam(),s=result.settings;
  openModal("문항 편집",`<div class="pt-actions">
   ${btn("bank","문제은행","ptLibrary")}${btn("mix","단원별 출제","ptMix")}${exam?btn("score","100점 자동 배점","ptScore"):""}
   <strong id="ptTotal">${list.length}문항${exam?" · 총 "+s.total+"점":""}</strong></div>
   <p class="pt-caption">행을 끌거나 위·아래로 옮기세요. 다시 출제는 AI 사용료가 없는 기본 출제 범위에서 지원합니다. 변경 사항은 바로 반영됩니다.</p>
   <div id="ptFeedback" role="alert"></div><div id="ptRows">
   ${list.map((q,i)=>`<div tabindex="-1" class="pt-row" draggable="true" data-index="${i}">
    <div class="pt-stem"><strong>${i+1}. ${esc([q.kind,q.sourceUnit].filter(Boolean).join(" · "))}</strong> ${mathText(q.question||"문제 미입력")}</div>
    <div class="pt-line">
     ${exam?`<label>배점 <input data-score type="number" aria-label="${i+1}번 배점" min="0.000001" max="10000" step="any" required value="${q.points}"></label>`:""}
     ${btn("edit","수정")}${i?btn("up","↑ 위"):""}${i<list.length-1?btn("down","↓ 아래"):""}
     ${btn("repeat","다시 출제")}${btn("store","보관")}${btn("clone","복제")}${list.length>1?btn("remove","삭제"):""}
    </div></div>`).join("")}</div>`,true);
  const rows=$("ptRows");
  rows.querySelectorAll("[data-index]").forEach((row,i)=>{
   row.querySelectorAll("button").forEach(node=>node.setAttribute("aria-label",`${i+1}번 ${node.textContent}`));
  });
  if(focus){rows.children[focus-1]?.focus();rows.children[focus-1]?.scrollIntoView({block:"nearest"})}
  const finish=i=>{result.sheets=[list];commit(i+1);manage(i+1)};
  const move=(from,to)=>{
   if(!Number.isInteger(from)||!Number.isInteger(to)||from===to||!list[from]||!list[to])return;
   list.splice(to,0,list.splice(from,1)[0]);finish(to);
  };
  let drag=null;
  rows.ondragstart=e=>{
   const row=e.target.closest("[data-index]");if(!row)return;
   drag=+row.dataset.index;e.dataTransfer.setData("text/plain",String(drag));e.dataTransfer.effectAllowed="move";
  };
  rows.ondragover=e=>{
   if(drag==null)return;e.preventDefault();
   const row=e.target.closest("[data-index]");
   rows.querySelector(".pt-target")?.classList.remove("pt-target");
   row?.classList.add("pt-target");
  };
  rows.ondragend=()=>{drag=null;rows.querySelector(".pt-target")?.classList.remove("pt-target")};
  rows.ondrop=e=>{e.preventDefault();move(drag,Number(e.target.closest("[data-index]")?.dataset.index));drag=null};
  rows.onchange=e=>{
   const t=e.target;
   if(!t.matches("[data-score]"))return;
   const i=+t.closest("[data-index]").dataset.index;
   if(!t.reportValidity()){t.value=list[i].points;return}
   list[i].points=+t.value;commit(i+1);
   $("ptTotal").textContent=`${list.length}문항 · 총 ${s.total}점`;
  };
  $("ptLibrary").onclick=library;
  $("ptMix").onclick=mix;
  if(exam)$("ptScore").onclick=()=>{points(list);finish(0)};
  rows.onclick=e=>{
   const b=e.target.closest("[data-act]");if(!b)return;
   const i=+b.closest("[data-index]").dataset.index,q=list[i];
   $("ptFeedback").textContent="";
   switch(b.dataset.act){
    case "up":move(i,i-1);break;
    case "down":move(i,i+1);break;
    case "edit":worksheetView.edit(i+1);break;
    case "repeat":regenerate(i,b);break;
    case "store":try{store(q)}catch(err){$("ptFeedback").textContent=err.message}break;
    case "clone":list.splice(i+1,0,structuredClone(q));finish(i+1);break;
    case "remove":if(confirm(`${i+1}번 문항을 삭제할까요?`)){list.splice(i,1);finish(Math.min(i,list.length-1))}break;
   }
  };
 }
 function changeLayout(n){
  const f=format(n);
  openModal("쪽 설정",`<form id="ptLayout">
   <label for="ptScope">적용 범위</label><select id="ptScope"><option value="one">현재 ${n+1}쪽</option><option value="all">모든 쪽</option></select>
   <div class="split">
   <div><label for="ptCols">단 수</label><select id="ptCols">${opts([1,2],f.columns,n=>n+"단")}</select></div>
   <div><label for="ptFont">본문 크기</label><select id="ptFont">${opts([0,9,10,11,12,13,14,16,18],f.font,v=>v?v+"pt":"자동")}</select></div>
   <div><label for="ptMargin">상하좌우 여백</label><select id="ptMargin">${opts([0,9,12,15,18,20,25],f.margin,v=>v?v+"mm":"기본")}</select></div>
   <div><label for="ptSpace">답안 칸 높이</label><select id="ptSpace">${opts([0,8,12,18,25,35,50,70],f.space,v=>v?v+"mm":"기본")}</select></div></div>
   <p class="pt-caption">내용이 넘치면 쪽이 추가될 수 있습니다. 설정은 쪽 번호를 기준으로 유지됩니다. 전체 적용 시 개별 설정이 초기화됩니다.</p>
   <button class="btn primary block">쪽 설정 적용</button></form>`);
  $("ptLayout").onsubmit=e=>{
   e.preventDefault();
   const cfg={columns:+$("ptCols").value,font:+$("ptFont").value,margin:+$("ptMargin").value,space:+$("ptSpace").value};
   if($("ptScope").value==="all"){result.pageStyle=cfg;result.pageStyles={}}
   else (result.pageStyles??={})[n]=cfg;
   $("modal").close();commit(result.sheets[n][0].number);
  };
 }
 function answerSheets(){
  const s=result.settings,qs=all();
  const rows=qs.map(q=>`<div class="pt-bubble"><b>${q.number}</b>
   ${q.choices.length?q.choices.map((c,i)=>`<i>${q.kind==="OX"?esc(c):circ[i]}</i>`).join(""):'<span></span>'}</div>`);
  let body="";
  for(let i=0;i<rows.length;i+=60){
   body+=`<section class="pt-answer"><h3>${esc(s.layout.name)}　${esc(s.subject)} ${s.variant}형 답안지</h3>
    <p>${s.grade}학년　____반　____번　이름 ______________</p>
    <p>선택형은 해당 기호에 표시하고 나머지는 답을 쓰세요. 긴 서술형은 시험지에 작성하세요.</p>
    <div class="pt-bubbles">${rows.slice(i,i+60).join("")}</div><small>${Math.floor(i/60)+1} / ${Math.ceil(rows.length/60)}</small></section>`;
  }
  openModal("학생용 답안지",`<div class="pt-actions">${btn("print","답안지만 인쇄 / PDF","ptPrintAnswers")}</div>
   <p class="pt-caption">OMR 형식의 수기용 답안지입니다. 자동 채점기 호환은 지원하지 않습니다.</p>
   <div class="pt-answer-preview">${body}</div>`,true);
  $("ptPrintAnswers").onclick=()=>{
   const host=document.createElement("div");host.id="ptAnswerPrint";host.innerHTML=body;document.body.append(host);
   $("modal").close();
   try{window.print()}finally{host.remove()}
  };
 }
 function approve(teacher,action){
  const warnings=issues();
  if(teacher&&!confirm("교사용 정답과 해설이 포함됩니다. 학생에게 배포하지 않도록 확인하셨나요?"))return false;
  if(warnings.length&&!confirm(`확인이 필요한 문항이 ${warnings.length}개 있습니다.\n${reviewGroups(warnings).slice(0,4).map(([reason,ids])=>ids.slice(0,5).join(", ")+"번"+(ids.length>5?" 외 "+(ids.length-5)+"개":"")+" · "+reason).join("\n")}\n검토를 마쳤고 그대로 ${action}할까요?`))return false;
  return true;
 }
 function print(teacher){
  if($("wsPrint").disabled){toast("인쇄 범위를 넘는 문항을 먼저 수정하세요.");return}
  if(approve(teacher,"인쇄"))window.print();
 }
 function exporting(teacher){
  openModal("문서 저장",`<p class="pt-caption">${teacher?"교사용 정답·해설":"학생용"} · ${esc(worksheetView.filename())}</p>
    <p>인쇄된 모양은 PDF로 보존할 수 있습니다. DOCX와 HWPX는 편집 가능한 1단 문서로 저장되므로 쪽 배치가 달라질 수 있습니다. HWPX는 한글에서 직접 열어 인쇄하기 전에 점검하세요.</p>
    <div class="pt-actions">${["PDF","TXT","DOCX","HWPX"].map(t=>btn(t,t,"pt"+t)).join("")}</div><p id="ptFeedback" role="status"></p>`);
  $("ptPDF").onclick=()=>{$("modal").close();print(teacher)};
  $("ptTXT").onclick=()=>{if(approve(teacher,"저장"))download(result.plain,worksheetView.filename())};
  for(const type of ["DOCX","HWPX"]){
   const node=$("pt"+type),msg=$("ptFeedback");
   node.onclick=async()=>{
    if(!approve(teacher,"저장"))return;
    node.disabled=true;msg.textContent=type+" 파일을 구성하고 있습니다.";
    try{await paperExport.write(type,result,teacher,worksheetView.filename());msg.textContent=type+" 파일을 만들었습니다. 내려받기 목록을 확인하세요."}
    catch(err){msg.textContent="파일을 만들지 못했습니다. "+err.message}
    finally{node.disabled=false}
   };
  }
 }
 function bind(teacher,current){
  for(const b of $("out").querySelectorAll("[data-act]")){
   b.onclick=()=>{
    const [k,id]=b.dataset.act.split("-");
    if(k==="manage")manage();
    if(k==="layout")changeLayout(current());
    if(k==="variant")toggled();
    if(k==="export")exporting(teacher);
    if(k==="answer")answerSheets();
    if(k==="edit")worksheetView.edit(+id);
   };
  }
 }
 return {controls,format,style,bind,prepare,typeOptions,typeValues,typeHint,invalid,key,notes,changed,commit,print,validPhoto,review};
})();
