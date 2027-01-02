"use strict";
// Drafts are per browser. No NEIS response, credentials or AI session is persisted here.
const Vault=(()=>{
 const prefix="period:v2:", key=prefix+"workspace", prefs=prefix+"settings";
 const defaults={mode:"device",private:false,days:30,theme:"light",size:"100",side:false,fav:[],recent:[],schools:[],shortcut:"k"};
 let options={...defaults}, store={schema:2,docs:[],groups:{},bank:[]}, unavailable=false, conflict=false, failed=false, timer, pending=false, groupTimer, groupDirty=false, restored=false;
 const uid=()=>crypto.randomUUID(), copy=x=>JSON.parse(JSON.stringify(x));
 const privatePage=p=>["notice","memo","week"].includes(p);
 const allowed=p=>options.mode==="device"&&(!privatePage(p)||options.private);
 const scope=(c=ctx)=>JSON.stringify([c.level,c.mode,c.school_id||c.custom_name,c.grade,c.room]);
 const stamp=t=>new Date(t).toLocaleString("ko-KR",{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"});
 const active=()=>store.docs.filter(d=>!d.deleted).sort((a,b)=>b.time-a.time);
 const current=()=>store.docs.find(d=>d.id===forms._ids?.[page]&&!d.deleted);
 const note=t=>{$("saveState").textContent=t};
 const eligible=()=>ctx&&doc&&!["calendar","home"].includes(page)&&$("fields").childElementCount;
 const expire=()=>{
  const limit=Date.now()-options.days*86400000;
  store.docs=store.docs.filter(x=>x.time>=limit);
  for(const [k,v] of Object.entries(store.groups))if(v.updated<limit)delete store.groups[k];
  if((store.bankTime||0)<limit)store.bank=[];
 };
 const showError=()=>{failed=true;note("저장 실패 · 백업 필요");toast("이 기기에 저장하지 못했습니다. 내 문서에서 백업을 내려받으세요.")};
 const durable=()=>options.mode==="device"&&!unavailable&&!conflict;
 function write(){
  if(!durable()){if(unavailable)showError();return false}
  try{
   const existing=localStorage.getItem(key);
   if((existing?JSON.parse(existing).rev:undefined)!==store.rev){
    conflict=true;note("다른 탭 변경 · 저장 중지");toast("다른 탭에서 저장했습니다. 내 문서에서 백업한 뒤 새로고침하세요.");return false
   }
   expire();
   const next={...store,docs:store.docs.filter(x=>allowed(x.page)),rev:uid()};
   localStorage.setItem(key,JSON.stringify(next));store.rev=next.rev;failed=false;
   return true;
  }catch{showError();return false}
 }
 function savePrefs(){
  try{
   const saved=options.mode==="device"?options:{...JSON.parse(localStorage.getItem(prefs)||"{}"),mode:options.mode};
   localStorage.setItem(prefs,JSON.stringify(saved));return true
  }catch{showError();return false}
 }
 function load(){
  try{
   const stored=JSON.parse(localStorage.getItem(prefs)||"{}");
   options={...defaults,...(stored.mode&&stored.mode!=="device"?{mode:stored.mode}:stored)};
   if(options.mode==="device"){
    const old=JSON.parse(localStorage.getItem(key)||"null");
    if(old){
     store=migrate(old);
     const before=store.docs.length;store.docs=store.docs.filter(x=>allowed(x.page));
     if(store.docs.length<before)write();
    }
    const n=store.docs.length+store.bank.length+Object.keys(store.groups).length;
    expire();if(n!==store.docs.length+store.bank.length+Object.keys(store.groups).length)write();
   }
  }catch{unavailable=true;showError()}
  theme();lobby()
 }
 // Only import data created by this workspace. Archived drafts never include executable markup.
 function migrate(raw){
  if(raw.schema===1)raw={schema:2,docs:raw.docs.map(d=>({...d,history:[],redo:[]})),groups:{},bank:[]};
  if(raw.schema!==2||!Array.isArray(raw.docs)||!Array.isArray(raw.bank)||!raw.groups||Array.isArray(raw.groups)||typeof raw.groups!=="object")throw Error("지원하지 않는 백업입니다.");
  if(/"(?:__proto__|prototype|constructor)"\s*:/.test(JSON.stringify(raw)))throw Error("잘못된 필드가 있습니다.");
  for(const d of raw.docs){
   if(!d||!Object.hasOwn(LEVELS,d.ctx?.level)||!Object.hasOwn(pages,d.page)||!d.values||!Number.isFinite(d.time)||
      !Array.isArray(d.history)||!Array.isArray(d.redo)||typeof d.id!=="string"||!["manual","demo","neis"].includes(d.ctx.mode))throw Error("문서 형식을 확인하세요.");
   if(!Number.isInteger(d.ctx.grade)||!/^\d{4}-\d{2}-\d{2}$/.test(d.ctx.start)||!/^\d{4}-\d{2}-\d{2}$/.test(d.ctx.end)||typeof d.ctx.room!=="string"||typeof d.name!=="string"||["calendar","home"].includes(d.page))throw Error("학교나 날짜 형식이 잘못되었습니다.");
   if(d.values.difficulty==="복합 응용")d.values.difficulty="응용";
   if(d.draft&&!Array.isArray(d.draft.sheets))throw Error("문항 형식이 잘못되었습니다.");
  }
  for(const group of Object.values(raw.groups))if(!group||!Array.isArray(group.tasks)||!Array.isArray(group.events)||!Array.isArray(group.logs)||!group.hours||!group.plans||[...group.tasks,...group.events].some(x=>typeof x?.title!=="string"||typeof x?.id!=="string"||!/^\d{4}-\d\d-\d\d$/.test(x.day)))throw Error("일정 형식을 확인하세요.");
  return raw;
 }
 function theme(){
  document.documentElement.dataset.theme=options.theme;
  document.documentElement.style.setProperty("--text-scale",Number(options.size)/100);
  document.body.classList.toggle("mini-nav",!!options.side);
  $("collapse").setAttribute("aria-expanded",String(!options.side));
  $("collapse").setAttribute("aria-label",options.side?"사이드바 열기":"사이드바 접기");
 }
 function lobby(){
  const d=active().find(x=>allowed(x.page));
  $("continue").innerHTML=d?`<button class="resume" id="resume"><span><small>최근 작업 · ${esc(stamp(d.time))}</small><b>${esc(d.school)} · ${esc(d.ctx.grade)}학년 ${esc(room(d.ctx.room))}　${esc(d.name)}</b></span><strong>이어서 열기 →</strong></button>`:"";
  if(d)$("resume").onclick=()=>open(d);
  const recent=options.mode==="device"?options.lastClass:null;
  if(recent&&recent.time>Date.now()-options.days*86400000){
   const button=document.createElement("button");button.id="recentClass";button.className="chip";
   button.textContent="최근 학급 열기 · "+recent.name+" "+recent.ctx.grade+"학년 "+room(recent.ctx.room);
   button.onclick=()=>open({ctx:recent.ctx,page:"home"});$("continue").append(button)
  }
 }
 function classItems(room){
  const g=store.groups[scope({...ctx,room})];
  return g?[...g.events,...g.tasks]:[]
 }
 function group(){return store.groups[scope()]??={updated:Date.now(),tasks:[],events:[],hours:{},plans:{},notes:"",logs:[]}}
 function queueGroup(){groupDirty=true;clearTimeout(groupTimer);groupTimer=setTimeout(persist,420)}
 function flush(){if(groupDirty)persist();capture()}
 function persist(){groupDirty=false;clearTimeout(groupTimer);group().updated=Date.now();if(write())note("기기에 저장됨 · "+stamp(Date.now()))}
 function refresh(){
  const d=current();
  note(conflict?"다른 탭에서 변경됨":unavailable||failed?"저장 실패 · 백업 필요":options.mode!=="device"?"기기 저장 꺼짐":!allowed(page)?"민감 문서 저장 꺼짐":d?"저장됨 · "+stamp(d.time):"기기 자동 저장");
  if($("docTitle"))$("docTitle").textContent=d?.name||"새 문서";
  if($("undoWork"))$("undoWork").disabled=!d?.history.length;
  if($("redoWork"))$("redoWork").disabled=!d?.redo.length;
 }
 function menu(){
  const panel=$("docBar");
  panel.hidden=["calendar","home"].includes(page);
  panel.innerHTML=panel.hidden?"":`<button class="lite" id="docTitle">새 문서</button><button id="undoWork" class="lite" title="실행 취소" aria-label="실행 취소">↶</button><button class="lite" id="redoWork" title="다시 실행" aria-label="다시 실행">↷</button><button id="saveWork" class="lite">지금 저장</button><button class="lite" id="showFiles">내 문서</button>`;
  if(!panel.hidden){
   $("docTitle").onclick=()=>{capture(true);if(current())metadata(current())};
   $("undoWork").onclick=()=>undo(false);$("redoWork").onclick=()=>undo(true);
   $("saveWork").onclick=()=>{if(!allowed(page))return settings();capture(true);refresh()};
   $("showFiles").onclick=()=>library()
  }
  refresh()
 }
 function capture(force=false){
  clearTimeout(timer);
  if(!eligible()||(!pending&&!force))return;
  const values=formValues();forms[page]=values;pending=false;
  let d=current();
  const next=copy({values,draft:isPaper()?forms[draftKey()]||null:null,ctx});
  if(!d||scope(d.ctx)!==scope()){
   const title=values.unit||values.memo_title||pages[page][0];
   d={id:uid(),history:[],redo:[],name:title.slice(0,70),school:doc.school.name,page,folder:"",tags:""};
   store.docs.push(d);(forms._ids??={})[page]=d.id;
  }else{
   const old={values:d.values,draft:d.draft,ctx:d.ctx};
   if(JSON.stringify(old)===JSON.stringify(next)&&d.flag===forms._flag?.[page]){if(failed&&allowed(page))write();refresh();return}
   d.history=[...d.history.slice(-9),old];d.redo=[]
  }
  Object.assign(d,next,{time:Date.now(),flag:forms._flag?.[page]});
  const success=!allowed(page)||write();
  if(success)refresh();
 }
 function schedule(){
  if(!eligible())return;
  pending=true;clearTimeout(timer);
  if(allowed(page))note("저장 중…");
  timer=setTimeout(capture,420);
 }
 function loadForm(d){
  (forms._ids??={})[d.page]=d.id;
  forms[d.page]=copy(d.values);
  delete forms[d.page+"Draft"];
  if(d.draft)forms[d.page+"Draft"]=copy(d.draft);
  handleNav(d.page,false);
 }
 function undo(redo=false,index=-1){
  capture();const d=current();if(!d)return;
  const a=redo?d.redo:d.history,b=redo?d.history:d.redo;
  if(!a.length)return;
  const rev=a.at(index);
  if(JSON.stringify(d.ctx)!==JSON.stringify(rev.ctx)){toast("조회 조건이 다른 버전입니다. 내 문서의 버전에서 사본으로 열어 주세요.");return}
  a.splice(index,1);b.push({values:d.values,draft:d.draft,ctx:d.ctx});
  Object.assign(d,rev,{time:Date.now()});if(allowed(d.page))write();loadForm(d);
 }
 async function open(d){
  flush();const token=++navigation;
  if(ctx)rememberWorkspace();
  const c=copy(d.ctx);
  try{
   const profile=await call("info?level="+c.level);
   const data=await call("context",c);
   if(token!==navigation)return;
   if($("modal").open)$("modal").close();
   restored=true;level=c.level;info=profile;ctx=c;doc=data;forms={};
   $("chooser").hidden=true;$("workspace").hidden=false;
   calendarView.reset();header();if(d.page==="home")handleNav("home",false);else loadForm(d);
   history.pushState(null,"",location.pathname+"?level="+level+"&page="+d.page);
   toast(d.page==="home"?"최근 학급의 자료를 다시 조회했습니다.":"저장한 입력을 복구했습니다. 일정은 다시 확인하세요.");
  }catch(e){toast("문서를 열 수 없습니다. "+e.message)}
 }
 function metadata(d){
  openModal("이름과 분류",`<form id="editMeta">${inputField("docName","문서 이름","text",d.name,'required maxlength="70"')}${inputField("docFolder","폴더로 이동","text",d.folder,'maxlength="60" list="folders"')}<datalist id="folders">${opts([...new Set(store.docs.map(x=>x.folder))],"")}</datalist>${inputField("docTags","태그 · 쉼표로 구분","text",d.tags,'maxlength="100"')}<button class="btn primary">적용</button></form>`);
  $("editMeta").onsubmit=e=>{e.preventDefault();Object.assign(d,{name:$("docName").value,folder:$("docFolder").value,tags:$("docTags").value,time:Date.now()});if(allowed(d.page))write();refresh();library()}
 }
 function library(term=""){
  flush();
  openModal("내 문서",`<div class="rowx"><input id="findDoc" type="search" placeholder="이름, 학교, 과목, 태그, 단원 검색" aria-label="문서 검색" value="${esc(term)}"><select id="docFilter" aria-label="문서 분류"><option value="">전체 업무</option>${opts(Object.keys(pages).filter(k=>!["calendar","home"].includes(k)),"",k=>pages[k][0])}<option value="bin">휴지통</option></select></div><div class="rowx"><button class="lite" id="newDoc">＋ 새 문서</button><button class="lite" id="backup">백업 내보내기</button><button class="lite" id="restore">백업 가져오기</button><input id="archive" type="file" accept=".json" hidden><button class="lite" id="settingsBtn">보관 설정</button></div><p class="small">자주 쓰는 문서는 ‘이름·이동’에서 양식 폴더에 넣고 복제해 사용하세요. 이 브라우저에만 보관합니다. 백업은 민감한 내용이 포함될 수 있는 일반 JSON 파일입니다. 신뢰할 수 있는 본인 파일만 여세요.</p><div id="shelf"></div>`,true);
  const draw=()=>{
   const bin=$("docFilter").value==="bin",query=$("findDoc").value.trim().toLowerCase();
   const list=(bin?store.docs.filter(x=>x.deleted):active()).filter(d=>(bin||!$("docFilter").value||d.page===$("docFilter").value)&&[d.name,d.folder,d.tags,d.school,pages[d.page][0],d.values.unit,d.values.subject].join(" ").toLowerCase().includes(query));
   $("shelf").innerHTML=list.map((d,i)=>`<article class="shelfItem"><div><strong>${esc(d.name)}</strong> <small>${esc(d.folder)} ${esc(d.tags)}</small><p>${esc([pages[d.page][0],d.school,d.ctx.grade+"학년 "+room(d.ctx.room),stamp(d.time),allowed(d.page)?"":"탭에서만 유지"].filter(Boolean).join(" · "))}</p></div><div class="rowx">${(bin?["복구"]:["열기","이름·이동","복제",...(["exam","worksheet"].includes(d.page)?["다른 반용 사본"]:[]),"버전","삭제"]).map(t=>`<button class="lite" data-doc="${i}">${t}</button>`).join("")}</div></article>`).join("")||'<p class="empty">이 조건에 맞는 문서가 없습니다.</p>';
   $("shelf").onclick=e=>{
    const b=e.target.closest("[data-doc]");if(!b)return;
    const d=list[b.dataset.doc],action=b.textContent;
    if(action==="열기")return open(d);
    if(action==="이름·이동")return metadata(d);
    if(action==="다른 반용 사본"){
     openModal("학급별 자료 복제","<p>"+esc(d.school)+" "+d.ctx.grade+"학년 · 문항과 정답이 함께 복사됩니다. 학급별로 편집하고 인쇄 전 반 이름을 확인하세요.</p>"+inputField("copyClass","새 학급 이름","text","",'maxlength="20"')+'<button class="btn primary" id="makeClass">복제하고 열기</button>');
     $("makeClass").onclick=()=>{
      const target=$("copyClass").value.trim();if(!target||target===d.ctx.room)return toast("다른 반 이름을 적어 주세요.");
      const t=copy(d);
      t.id=uid();t.name=d.name+" · "+room(target);t.ctx.room=target;t.time=Date.now();t.history=[];t.redo=[];
      t.ctx.manual_lessons="";t.ctx.manual_events="";
      store.docs.push(t);write();open(t)
     };return
    }
    if(action==="복제")store.docs.push({...copy(d),id:uid(),name:d.name+" 사본",time:Date.now(),deleted:false});
    if(action==="버전"){
     openModal("이전 버전 복원",d.history.map((h,i)=>`<button class="btn outline block" data-rev="${i}">${i+1} · ${esc((h.values.text||h.values.unit||h.values.topic||pages[d.page][0]).slice(0,42))} · 새 사본 열기</button>`).reverse().join("")||"이전 버전이 없습니다.");
     $("modalBody").querySelectorAll("[data-rev]").forEach(btn=>btn.onclick=()=>{const f={...copy(d),...copy(d.history[btn.dataset.rev]),history:[],redo:[],id:uid(),name:d.name+" 복원",time:Date.now()};store.docs.push(f);if(allowed(f.page))write();open(f)});return;
    }
    if(action==="삭제"&&!confirm("‘"+d.name+"’ 문서를 삭제하시겠습니까?\n휴지통으로 이동하며 내 문서에서 복구할 수 있습니다."))return;
    if(["삭제","복구"].includes(action)){d.deleted=!bin;d.time=Date.now()}
    if(allowed(d.page))write();draw();refresh()
   };
  };
  $("findDoc").oninput=$("docFilter").onchange=draw;draw();
  $("settingsBtn").onclick=settings;
  $("newDoc").onclick=()=>{const p=eligible()?page:"worksheet";$("modal").close();if(forms._ids)delete forms._ids[p];delete forms[p];delete forms[p+"Draft"];handleNav(p,false)};
  $("backup").onclick=()=>{
   const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify({...store,docs:store.docs.filter(d=>allowed(d.page))})],{type:"application/json"}));a.download="다음교시-"+(info?.date||iso(new Date()))+".json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
  };
  $("restore").onclick=()=>$("archive").click();
  $("archive").onchange=async e=>{
   try{
    const file=e.target.files[0];if(!file)return;if(file.size>30e6)throw Error();
    const data=migrate(JSON.parse(await file.text()));
    if(!confirm("문서는 사본으로 가져옵니다. 이미 있는 학급의 개인 일정은 유지합니다. 계속할까요?"))return;
    store.docs.push(...data.docs.map(d=>({...d,id:uid(),time:Date.now()})));
    store.groups={...data.groups,...store.groups};store.bank.push(...data.bank);store.bankTime=Date.now();
    if(write())toast("가져왔습니다. 저장이 꺼진 문서는 이 탭에서만 보입니다.");draw()
   }catch{toast("백업의 형식이나 크기를 확인하세요.")}
  };
 }
 function settings(){
  capture();
  openModal("저장 및 화면 설정",`<p class="small">개인 기기에서만 저장하세요. 이 사이트를 같은 브라우저에서 열면 계정과 관계없이 자료를 볼 수 있습니다. 공용 모드는 기존 저장분을 지우지 않습니다.</p>
  <form id="settings"><div class="split"><label>보관 방식<select id="modeSave">${opts(["device","session","shared"],options.mode,k=>({device:"이 기기 자동 저장",session:"저장하지 않기",shared:"공용 컴퓨터"})[k])}</select></label>
  <label>보관 기간<select id="keepDays">${opts([1,7,30,90,180,365],options.days,d=>d+"일")}</select></label></div>
  <label class="tick"><input type="checkbox" id="sensitiveSave" ${options.private?"checked":""}>공문·가정통신문·주간 안내장도 기기에 저장</label><p class="small">기본은 꺼짐입니다. 이 항목을 끄면 해당 문서의 기기 저장본을 제거합니다. 할 일로 직접 등록한 제목과 일정은 따로 관리됩니다.</p>
  <div class="split"><label>화면<select id="theme">${opts(["light","dark","contrast"],options.theme,t=>({light:"밝게",dark:"어둡게",contrast:"고대비"})[t])}</select></label><label>글자 크기<select id="textSize">${opts([100,115,130,150],options.size,n=>n+"%")}</select></label></div>
  <label>통합 검색 단축키<select id="shortcut">${opts(["k","j","/"],options.shortcut,k=>"Ctrl + "+k.toUpperCase())}</select></label>
  <div class="rowx"><button type="submit" class="btn primary">설정 적용</button><button type="button" id="purge" class="lite danger">모든 로컬 자료 삭제</button></div></form>`);
  if(options.mode!=="device"){
   $("sensitiveSave").disabled=true;$("keepDays").disabled=true;
   $("sensitiveSave").closest("label").nextElementSibling.textContent="이 모드에서는 문서를 기기에 기록하지 않습니다. 기기 저장으로 돌아가면 이전 보관 설정이 복원됩니다.";
  }
  $("purge").onclick=()=>{
   if(!confirm("이 브라우저의 다음 교시 문서, 휴지통, 개인 일정과 설정을 모두 삭제할까요? 되돌릴 수 없습니다."))return;
   clearTimeout(timer);clearTimeout(groupTimer);groupDirty=false;pending=false;conflict=true;
   for(const k of Object.keys(localStorage))if(k.startsWith(prefix))localStorage.removeItem(k);
   location.replace("/")
  };
  $("settings").onsubmit=e=>{
   e.preventDefault();const mode=$("modeSave").value;
   const newPrivate=$("sensitiveSave").checked;
   if(options.private&&!newPrivate&&!confirm("민감 문서의 저장본과 이전 버전을 지울까요?"))return;
   if(options.mode!==mode&&!confirm("화면을 다시 엽니다. 기기에 저장하지 않은 입력은 사라집니다. 계속할까요?"))return;
   const reload=options.mode!==mode;
   const before=options;
   options={...options,private:newPrivate,days:+$("keepDays").value,theme:$("theme").value,size:$("textSize").value,shortcut:$("shortcut").value};
   if(reload&&options.mode!=="device"&&mode==="device"){
    try{options={...defaults,...JSON.parse(localStorage.getItem(prefs)||"{}"),mode};if(savePrefs())location.replace("/");else options=before}
    catch{options=before;showError()}
    return
   }
   if(options.mode==="device"&&!write()){
    options=before;
    toast("저장 상태를 확인하세요. 다른 탭을 닫은 뒤 백업과 새로고침이 필요할 수 있습니다.");return
   }
   if(reload&&!savePrefs()){options=before;return}
   options.mode=mode;if(!savePrefs()){options=before;return}
   if(reload){location.replace("/");return}
   $("modal").close();theme();refresh();lobby();
   if($("policy"))$("policy").parentNode.firstChild.textContent=allowed(page)?"이 기기에 자동 저장 중 ":"현재 탭에서만 보관합니다. ";
  };
 }
 function favorite(){
  if(!ctx)return;
  $("starPage").textContent=options.fav.includes(page)?"★ 즐겨찾기 해제":"☆ 즐겨찾기";
  if(ctx.mode==="neis"&&options.mode==="device")options.lastClass={time:Date.now(),name:doc.school.name,ctx:{...ctx,manual_lessons:"",manual_events:""}};
  options.recent=[page,...options.recent.filter(p=>p!==page)].slice(0,5);savePrefs()
 }
 $("starPage").onclick=()=>{options.fav=options.fav.includes(page)?options.fav.filter(p=>p!==page):[...options.fav,page];favorite();toast("즐겨찾기를 변경했습니다.")};
 $("entryPrefs").onclick=$("prefs").onclick=$("saveState").onclick=settings;
 $("collapse").onclick=()=>{options.side=!options.side;theme();savePrefs()};
 $("library").onclick=$("mobDocs").onclick=()=>library();
 document.addEventListener("paperchange",()=>{schedule();capture()});
 window.addEventListener("pagehide",()=>{flush();if(options.mode==="shared"){pending=false;store={schema:2,docs:[],groups:{},bank:[]};workspaces.clear()}});
 document.addEventListener("visibilitychange",()=>{if(document.hidden)flush()});
 window.addEventListener("storage",e=>{if(options.mode!=="device")return;
  if(e.key===prefs&&e.newValue){const opt=JSON.parse(e.newValue);if(opt.mode==="device"&&opt.private===options.private&&opt.days===options.days)return}
  if(e.key===key||e.key===null||e.key===prefs){conflict=true;note("다른 탭 변경 · 저장 중지");toast("다른 탭에서 변경했습니다. 작업을 백업한 뒤 새로고침하세요.")}});
 window.paperStore={getBank:()=>copy(store.bank),setBank:list=>{store.bank=copy(list);store.bankTime=Date.now();return write()}};
 load();
 function suggest(){
  if(restored||!ctx||!doc||!allowed(page))return;
  const saved=active().find(d=>scope(d.ctx)===scope()&&d.page===page);
  if(!saved||current()||$("returnDraft"))return;
  const btn=document.createElement("button");btn.className="chip";btn.id="returnDraft";
  btn.textContent="임시 저장본 복구 · "+stamp(saved.time);btn.onclick=()=>open(saved);$("docBar").prepend(btn)
 }
 return {active,current,open,scope,group,classItems,persist,queueGroup,flush,suggest,schedule,capture,library,menu,settings,lobby,favorite,savePrefs,get options(){return options}};
})();
