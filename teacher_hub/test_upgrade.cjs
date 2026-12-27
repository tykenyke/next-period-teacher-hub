// Run with a local hub, playwright-core, axe-core and installed Chrome. No provider request leaves this test.
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path"),os=require("node:os");
const base=process.env.HUB_URL||"http://127.0.0.1:8765", dir=process.env.HUB_SCREEN_DIR;
const screens=[[320,568],[360,800],[390,844],[412,915],[768,1024],[1024,768],[1280,720],[1366,768],[1440,900],[1920,1080],[2560,1440],[844,390],[640,360]];
const errors=[],overflow=[],timings=[],access={},profile=fs.mkdtempSync(path.join(os.tmpdir(),"period-qa-"));
let browser,p,paid=0,requests=0;
async function launch(){
 browser=await chromium.launchPersistentContext(profile,{channel:"chrome",headless:true,bypassCSP:true,locale:"ko-KR",viewport:{width:1440,height:900}});
 await browser.route("**/api/*",r=>{
  const q=r.request(),u=new URL(q.url());
  if(u.pathname==="/api/draft"||(["/api/run","/api/exam","/api/worksheet"].includes(u.pathname)&&q.postDataJSON()?.ai)){
   paid++;return r.fulfill({status:503,json:{error:"모의 연결 장애"}});
  }
  if(u.pathname==="/api/run")requests++;
  return r.continue()
 });
 p=browser.pages()[0];p.on("pageerror",e=>{console.error(e);errors.push(e.message)});
 p.setDefaultTimeout(30000);
}
async function shot(name){if(dir)await p.screenshot({path:path.join(dir,"np-"+p.viewportSize().width+"-"+name+".png")})}
async function axe(key){
 if(!process.argv.includes("--axe"))return;
 if(!await p.evaluate(()=>!!window.axe))await p.addScriptTag({path:require.resolve("axe-core/axe.min.js")});
 const violations=await p.evaluate(async()=>(await axe.run(document,{runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}})).violations.map(v=>[v.id,v.nodes.length,v.nodes.slice(0,6).map(n=>n.target+" "+n.failureSummary.slice(0,138))]));
 access[key]=violations;console.log(key,"axe",violations.map(x=>x.slice(0,2)));if(dir)fs.writeFileSync(path.join(dir,"np-check.json"),JSON.stringify(access,null,2));
}
async function nav(s){
 if(await p.isVisible("#openMenu"))await p.click("#openMenu");
 await p.click('#services [data-page="'+s+'"]');
 await p.waitForSelector(({calendar:"#monthHeading",home:"#desk .overview",exam:".ws-paper.active",worksheet:".ws-paper.active"})[s]||"#out .stats",{state:"attached"});
}
async function dimensions(s){
 const issue=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
 if(issue>0)overflow.push([p.viewportSize().width,s,issue]);
}
async function layouts(){
 await p.goto(base);await p.waitForSelector("#chooseElementary");
 await axe("start");
 for(const [width,height] of screens){await p.setViewportSize({width,height});await dimensions("start")}
 await p.setViewportSize({width:1440,height:900});
 await p.focus("#chooseMiddle");await p.keyboard.press("Enter");await p.waitForSelector("#desk .overview");
 const names=["home","plan","worksheet","exam","calendar","memo","notice","week"];
 for(const name of names){
  await p.setViewportSize({width:1440,height:900});
  if(name!=="home")await nav(name);
  await shot(name);await axe(name);
  for(const [width,height] of screens){
   await p.setViewportSize({width,height});await dimensions(name);
   if(width===390)await shot(name);
   if(width<=795&&!["home","calendar"].includes(name)){
    await p.click('#mobileTabs [data-pane="result"]');await dimensions(name+"-result");
    if(name==="exam"&&width===390){
     const rect=await p.locator(".ws-paper.active [data-edit]").first().boundingBox();
     console.log("390px edit",rect);assert.ok(rect&&rect.width>=43.9&&rect.height>=43.9);
     await p.locator(".ws-paper.active [data-edit]").first().click();await p.waitForSelector("#modal");await p.keyboard.press("Escape");
    }
    await p.click('#mobileTabs [data-pane="form"]')
   }
  }
  console.log("checked",name,overflow)
 }
 await p.setViewportSize({width:390,height:844});await p.click("#openMenu");
 assert.equal(await p.getAttribute("#frame","inert"),"");
 await p.keyboard.press("Shift+Tab");assert.ok(await p.evaluate(()=>document.activeElement.closest("#sidebar")!==null));
 await p.keyboard.press("Tab");assert.equal(await p.evaluate(()=>document.activeElement.id),"closeMenu");
 await p.keyboard.press("Escape");assert.equal(await p.evaluate(()=>document.activeElement.id),"openMenu");
 await p.setViewportSize({width:1440,height:900});
 await p.evaluate(()=>{window.switchTimes=[];document.getElementById("services").addEventListener("click",()=>{let t=performance.now();requestAnimationFrame(()=>requestAnimationFrame(()=>switchTimes.push(Math.round(performance.now()-t))))},true)});
 for(const name of names)await nav(name);
 await p.waitForFunction(()=>switchTimes.length===8);timings.push(...await p.evaluate(()=>switchTimes));
 console.log("menu to two animation frames (ms)",timings,"overflow",overflow);
 for(const theme of ["dark","contrast"]){
  await p.click("#prefs");await p.selectOption("#theme",theme);await p.click("#settings .primary");
  for(const name of names){await nav(name);await axe(theme+"-"+name);await dimensions(theme+"-"+name)}
 }
 await p.click("#prefs");await p.selectOption("#theme","light");await p.selectOption("#textSize","150");await p.click("#settings .primary");
 await p.setViewportSize({width:640,height:360});
 for(const name of names){await nav(name);await dimensions("text150-"+name)}
 assert.deepEqual(overflow,[]);
 console.log("PASS",screens.length,"sizes plus enlarged text");
 for(const file of ["elementary25","cases25","high25"]){
  await p.goto(base+"/web/"+file+".html");
  assert.equal(await p.locator("article.sheet").count(),25);
  assert.equal(await p.inputValue("#caseLevel"),file+".html");
  await p.fill("#q","없는검색어0123");assert.equal(await p.locator("article.sheet:visible").count(),0);
  await p.fill("#q","");assert.equal(await p.locator("article.sheet:visible").count(),1)
 }
 console.log("3 casebooks x 25 examples, search OK");
}
async function workflows(){
 await p.setViewportSize({width:1440,height:900});
 await p.goto(base+"/?level=middle&page=notice");
 await p.waitForSelector("#out .stats");
 await p.fill("#text","행사일 2026년 4월 16일\n참가 동의서 제출 기한 2026년 4월 20일");await p.click("#localRun");await p.waitForSelector("#out .stats");
 assert.match(await p.innerText("#out"),/행사.*(늦|이후|뒤|지났)/);
 assert.ok(!await p.evaluate(()=>JSON.stringify(localStorage).includes("참가 동의서")));
 await nav("week");await p.fill("#text","4월 14일 나침반 지참\n4월 21일 독서록 제출");
 await p.fill("#anchor","2026-04-20");await p.click("#keepWeek");await p.waitForSelector("#letterSheet");
 const letter=await p.innerText("#letterSheet");assert.ok(!letter.includes("나침반")&&letter.includes("독서록"),letter);
 console.log("dates, private opt-out OK");
 await nav("home");await p.click("#reorder");await p.selectOption("#firstCard","1");await p.click("#applyCard");assert.equal(await p.locator(".stack").first().locator("#tasks").count(),1);
 await p.click("#compareRooms");await p.waitForSelector("#comparison td");await p.keyboard.press("Escape");
 await p.click("#addTask");await p.fill("#itemName","준비물 확인");await p.selectOption("#priority","높음");await p.click("#eventEditor .primary");await p.waitForSelector("#tasks :text('준비물 확인')");
 await nav("calendar");await p.selectOption("#agendaView","week");await p.waitForSelector("#agenda");await p.fill("#agendaDay","2026-04-21");await p.waitForSelector("#agenda :text('2026-04-20')");
 await nav("plan");await p.fill("#topic","한글 & <수업> 계획");await p.click("#saveWork");
 await p.fill("#topic","수정한 목표");await p.click("#saveWork");await p.click("#undoWork");
 assert.equal(await p.inputValue("#topic"),"한글 & <수업> 계획");await p.click("#redoWork");assert.equal(await p.inputValue("#topic"),"수정한 목표");
 await p.fill("#topic","다시 열기");await p.reload();await p.waitForSelector("#topic");await p.click("#returnDraft");
 await p.waitForFunction(()=>document.getElementById("topic")?.value==="다시 열기");
 assert.equal(await p.inputValue("#topic"),"다시 열기");await browser.close();await launch();await p.goto(base);await p.click("#resume");await p.waitForSelector("#topic");
 assert.equal(await p.inputValue("#topic"),"다시 열기");
 console.log("tasks, calendar, undo, redo, refresh, browser restart OK");
 await p.click("#showFiles");const [d]=await Promise.all([p.waitForEvent("download"),p.click("#backup")]);
 const backup=await d.path();assert.ok(!fs.readFileSync(backup,"utf8").includes("나침반"));
 p.on("dialog",d=>d.accept());await p.setInputFiles("#archive",backup);await p.waitForFunction(()=>document.querySelectorAll("#shelf article").length>=2);
 await p.locator("#shelf button:text-is('삭제')").last().click();await p.selectOption("#docFilter","bin");await p.click("#shelf button:text-is('복구')");await p.click("#close");
 await p.waitForSelector("#out .stats");await p.fill("#topic","이름: 가상인");await p.click("#aiRun");await p.click("#mask");assert.ok(!(await p.inputValue("#topic")).includes("가상인"));assert.equal(paid,0);
 await p.click("#aiRun");await p.click("#confirmAI");await p.waitForSelector("#basic");assert.equal(paid,1);await p.click("#basic");await p.waitForSelector("#out .stats");
 let start=requests;await p.evaluate(()=>{for(let i=0;i<4;i++)document.getElementById("localRun").click()});await p.waitForSelector("#out .stats");assert.equal(requests-start,1);
 await p.context().setOffline(true);await p.click("#localRun");await p.waitForSelector("#retry");assert.ok(await p.inputValue("#topic"));await p.context().setOffline(false);await p.click("#retry");await p.waitForSelector("#out .stats");
 // The shared-computer view must neither expose nor discard documents on this device.
 await nav("notice");await p.click("#policy");await p.check("#sensitiveSave");await p.click("#settings .primary");
 await p.fill("#text","검사 예시 4월 28일(화)");await p.click("#saveWork");
 await p.click("#policy");await p.selectOption("#modeSave","shared");await p.click("#settings .primary");
 await p.waitForURL(base+"/");await p.waitForSelector("#chooseMiddle");
 assert.equal(await p.locator("#resume").count(),0);
 await p.click("#entryPrefs");await p.selectOption("#modeSave","device");await p.click("#settings .primary");await p.waitForSelector("#resume");
 await p.click("#resume");await p.waitForSelector("#text");assert.match(await p.inputValue("#text"),/검사 예시/);
 console.log("shared computer mode and protected return to personal drafts OK");
 await nav("plan");await p.evaluate(()=>{Storage.prototype.setItem=()=>{throw new DOMException("quota","QuotaExceededError")}});await p.fill("#topic","용량 초과 테스트");await p.click("#saveWork");assert.match(await p.innerText("#saveState"),/실패/);
 console.log("backup, recovery, redaction, AI failure (mock), repeat click, offline retry, quota error OK")
}
(async()=>{try{
 await launch();if(!process.argv.includes("--flow"))await layouts();
 if(!process.argv.includes("--layout"))await workflows();
 assert.deepEqual(errors,[]);assert.equal(Object.values(access).flat().length,0,"axe violations");
 console.log("PASS")
}finally{await browser?.close();fs.rmSync(profile,{recursive:true,force:true})}})().catch(e=>{console.error(e);process.exitCode=1});
