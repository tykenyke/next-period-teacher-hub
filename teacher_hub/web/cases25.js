(()=>{
"use strict";
const $=v=>document.getElementById(v);
const all=sel=>Array.from(document.querySelectorAll(sel));
const cards=all('article.sheet'),links=all('#links a'),filters=all('button[data-filter]');
const selector=document.createElement("div");
selector.style.cssText="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0 12px";
selector.innerHTML='<label>학교급 <select aria-label="사례집 학교급" id="caseLevel"><option value="elementary25.html">초등학교</option><option value="cases25.html">중학교</option><option value="high25.html">고등학교</option></select></label><small>공개자료로 업무 과정을 시연한 예시입니다. 실제 학교 도입 여부는 확인하지 않았습니다.</small>';
($("q").closest("form")||$("q").parentElement).before(selector);
$("caseLevel").value=location.pathname.split("/").pop();
$("caseLevel").onchange=e=>{location.href=e.target.value};
let kind='all',current='',shown=[],timer;
// 저장된 결과는 수집 당시에 사용한 기능이다. 현재 앱의 학습지 설정으로 연결한다.
const worksheetFilter=document.querySelector('button[data-filter="concept"]');
if(worksheetFilter)worksheetFilter.textContent="학습지 주제 · 이전 사례";
for(const link of all('article[id^="case-R"] a.run'))link.textContent="이 주제로 학습지 만들기 ↗";
const urlCase=()=>location.hash.slice(1).toUpperCase();
if(location.protocol==="https:"||["127.0.0.1","localhost"].includes(location.hostname)){
 const kind=location.pathname.endsWith("elementary25.html")?"elementary":location.pathname.endsWith("high25.html")?"high":"middle";
 fetch("/api/info?include_registry=false&level="+kind).then(r=>r.ok?r.json():null).then(info=>{
  if(info?.available?.neis)document.body.classList.add("hosted");
 }).catch(()=>{});
}
function speak(s){
 clearTimeout(timer);$('msg').textContent=s;$('msg').hidden=false;
 timer=setTimeout(()=>$('msg').hidden=true,2400);
}
function select(id,move=false,remember=true){
 current=id;
 for(const c of cards)c.hidden=c.id!=="case-"+id;
 for(const a of links){
  if(a.dataset.id===id){
   a.setAttribute("aria-current","true");
   const parent=$('links');
   const rect=a.getBoundingClientRect(),bounds=parent.getBoundingClientRect();
   if(rect.top<bounds.top||rect.bottom>bounds.bottom)parent.scrollTop+=rect.top-bounds.top-30;
  }else a.removeAttribute("aria-current");
 }
 $("pick").value=id;
 if(!id)return;
 const card=$("case-"+id);
 if(remember && id!==urlCase()){
  try{history.replaceState(null,"","#"+id)}catch{location.hash=id}
 }
 if(move){
  card.querySelector('h2').focus({preventScroll:true});
  const top=card.getBoundingClientRect().top;
  if(top<0||top>window.innerHeight*.48)window.scrollBy({top:top-14,behavior:'instant'});
 }
}
function update(preferred=current){
 const word=$("q").value.replace(/\s+/gu,"").toLowerCase(),region=$("region").value;
 shown=[];$("pick").replaceChildren();
 for(const a of links){
  const cat=a.closest("section").dataset.group;
  const pool=(a.textContent+a.dataset.keywords).replace(/\s+/gu,"").toLowerCase();
  a.hidden=!((kind==="all"||kind===cat)&&(!region||region===a.dataset.region)&&pool.includes(word));
  if(!a.hidden){
   shown.push(a.dataset.id);
   const tag=document.createElement("option");
   tag.value=a.dataset.id;
   tag.textContent=a.dataset.id+" · "+a.querySelector("strong").textContent+" · "+a.querySelector("small").textContent;
   $("pick").append(tag);
  }
 }
 for(const group of all("[data-group]"))group.hidden=!group.querySelector("a:not([hidden])");
 for(const b of filters)b.setAttribute("aria-pressed",String(b.dataset.filter===kind));
 $("matches").textContent=shown.length+"개 사례";
 $("nothing").hidden=!!shown.length;$("pick").disabled=!shown.length;
 const id=shown.includes(preferred)?preferred:shown[0]||'';
 select(id);
 for(const b of all("[data-delta]"))b.disabled=shown.length<2;
}
function reset(preferred){
 kind="all";$("q").value="";$("region").value="";update(preferred);
}
$("q").addEventListener("input",()=>update());
$("region").addEventListener("change",()=>update());
$("pick").addEventListener("change",e=>select(e.target.value));
$("clear").addEventListener("click",()=>reset(current));
$("restart").addEventListener("click",()=>reset(""));
$("guide").setAttribute("aria-expanded","false");
$("guide").addEventListener("click",()=>{
 $("methods").hidden=!$("methods").hidden;
 $("guide").setAttribute("aria-expanded",String(!$("methods").hidden));
});
for(const b of filters)b.addEventListener("click",()=>{kind=b.dataset.filter;update()});
for(const a of links)a.addEventListener("click",ev=>{
 if(ev.metaKey||ev.ctrlKey||ev.shiftKey||ev.altKey)return;
 ev.preventDefault();select(a.dataset.id,true);
});
for(const btn of all("[data-delta]"))btn.onclick=()=>{
 if(shown.length)select(shown[(shown.indexOf(current)+Number(btn.dataset.delta)+shown.length)%shown.length],true);
};
for(const btn of all("[data-copy]"))btn.onclick=async()=>{
 const v=$(btn.dataset.copy).textContent;
 try{await navigator.clipboard.writeText(v);speak("복사했습니다.");}
 catch{
  const box=document.createElement("textarea");
  box.value=v;box.style.position="fixed";box.style.top="5px";document.body.append(box);box.select();
  let ok=false;
  try{ok=document.execCommand("copy")}catch{}
  if(!ok){window.prompt("선택된 글을 복사해 주세요.",v)}else speak("복사했습니다.");
  box.remove();btn.focus({preventScroll:true});
 }
};
for(const btn of all("[data-print]"))btn.onclick=()=>{
 document.body.classList.toggle("single",btn.dataset.print==="one");window.print();
};
window.addEventListener("afterprint",()=>document.body.classList.remove("single"));
window.addEventListener("hashchange",()=>{const u=urlCase();if($("case-"+u))reset(u)});
reset(urlCase());
})();
