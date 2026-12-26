// 8765 포트의 통합 앱에서 실행한다. --live 옵션은 공개 나이스 자료도 대조한다.
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const base=process.env.HUB_URL||"http://127.0.0.1:8765";
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 try{
  const p=await browser.newPage({viewport:{width:1360,height:880},locale:"ko-KR"});
  const errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  p.setDefaultTimeout(30000);
  await p.route("**/api/{run,exam,worksheet}",r=>{
   if(r.request().postDataJSON().ai){errors.push("unexpected AI request");return r.abort()}
   return r.continue();
  });
  const goto=async(name,selector)=>{
   await p.click("[data-page="+name+"]");
   await p.waitForSelector(selector);
  };
  const generate=async(count,mode)=>{
   await p.fill("#pages","1");
   await p.fill("#count",String(count));
   if(mode==="exam"){
    await p.fill("#choiceCount",String(count-1));
    await p.fill("#shortCount","1");
   }
   await p.click("#localRun");
   await p.waitForSelector(".ws-paper.active,#formError:not([hidden])");
   assert.equal(await p.locator("[data-edit]").count(),count,await p.innerText("#formError"));
   assert.ok(await p.isEnabled("#wsPrint"));
  };
  const print=async(n,expected)=>{
   await p.evaluate(()=>document.fonts.ready);
   await p.emulateMedia({media:"print"});
   const sheets=await p.locator(".ws-paper:visible").count();
   assert.equal(sheets,expected);
   const overflow=await p.evaluate(()=>[...document.querySelectorAll(".ws-paper,.ws-item,.ws-items,.ex-col")].filter(el=>el.scrollHeight>el.clientHeight+3||el.scrollWidth>el.clientWidth+3).map(el=>[el.className,el.scrollHeight,el.clientHeight]));
   assert.deepEqual(overflow,[]);
   const ids=await p.locator("[data-edit]").evaluateAll(nodes=>nodes.map(e=>+e.dataset.edit));
   assert.deepEqual(ids,Array.from({length:n},(_,i)=>i+1));
   const pdf=await p.pdf({preferCSSPageSize:true,printBackground:true});
   assert.equal((pdf.toString("latin1").match(/\/Type\s*\/Page\b/g)||[]).length,sheets);
   await p.emulateMedia({media:"screen"});
  };
  await p.goto(base);
  await p.click("#chooseHigh");await p.waitForSelector("#desk:visible");
  await goto("plan",".stats");
  await p.setViewportSize({width:390,height:860});
  await p.click("[data-pane=result]");await p.waitForSelector("#prgAdd:visible");
  await p.click("[data-pane=form]");await p.waitForSelector("#topic:visible");
  await p.setViewportSize({width:1360,height:880});
  assert.match(await p.innerText("#schoolLabel"),/예시고등학교/);
  assert.equal(await p.inputValue("#subject"),"대수");
  for(const name of ["memo","notice","week"])await goto(name,".stats");
  await goto("calendar","#monthHeading");
  await p.click('[data-date="2026-04-16"]');
  assert.match(await p.innerText("#dayDetails"),/진로 탐구 발표회/);
  for(const name of ["worksheet","exam"]){
   await goto(name,".ws-paper.active");
   assert.equal(await p.locator("#sheetGrade option").count(),3);
   assert.equal(await p.inputValue("#unit"),"등차수열");
   assert.deepEqual(await p.locator(".ws-level input").evaluateAll(nodes=>nodes.map(el=>el.value)),
    ["기초","기본","표준","응용","심화","고난도","최상위","경시 수준","혼합"]);
   for(const sel of ["#count","#pages",...(name==="exam"?["#choiceCount","#shortCount"]:[])]){
    assert.equal(await p.getAttribute(sel,"max"),null);
   }
   await p.locator(".ws-level label").filter({hasText:"기초"}).click();
   await generate(10,name);await print(10,1);
   if(name==="worksheet"){
    await generate(20,name);await print(20,1);
    await p.click("#wsTeacher");await print(20,1);
   }
   await p.locator(".ws-level label").filter({hasText:"경시 수준"}).click();
   await generate(121,name);
   const pages=await p.locator(".ws-paper").count();
   assert.ok(pages>1);
   const distribution=()=>p.locator(".ws-paper").evaluateAll(els=>els.map(e=>e.querySelectorAll("[data-edit]").length));
   const student=await distribution();
   await print(121,pages);
   await p.click("#wsTeacher");await print(121,pages);
   assert.deepEqual(await distribution(),student);
   await p.click("#wsNext");assert.match(await p.innerText("#wsPosition"),/^2 \//);
   console.log(name,121,"items",pages,"A4 pages");
   if(name==="exam"){
    await p.click("#manualExam");
    const scores=await p.locator(".ex-item small").allTextContents();
    assert.equal(scores.length,121);
    assert.ok(Math.abs(scores.reduce((sum,t)=>sum+Number(t.slice(1,-2)),0)-100)<1e-8);
   }
  }
  await p.click("#switchLevel");await p.click("#chooseMiddle");await p.waitForSelector("#desk:visible");
  await goto("plan",".stats");
  assert.equal(await p.inputValue("#subject"),"수학");
  await p.click("#switchLevel");await p.click("#chooseHigh");await p.waitForSelector(".ws-paper.active");
  assert.equal(await p.inputValue("#count"),"121");
  await p.goto(base+"/web/high25.html");
  await p.waitForSelector("#links a");
  assert.equal(await p.locator("#links a").count(),25);
  await p.click('[data-filter="worksheet"]');
  assert.equal(await p.locator("#links a:visible").count(),5);
  if(process.argv.includes("--live")){
   await p.goto(base+"/?level=high&case=R02");
   await p.waitForSelector(".ws-paper.active",{timeout:45000});
   assert.equal(await p.inputValue("#unit"),"등차수열");
   await p.click("#change");
   await p.fill("#query","B10-7010083");await p.click("#matches button");
   await p.selectOption("#grade","2");
   await p.fill("#from","2026-04-13");await p.fill("#to","2026-04-17");
   await p.click("#pickApply");await p.waitForSelector("#modal",{state:"hidden",timeout:50000});
   assert.equal(await p.innerText("#schoolLabel"),"서울고등학교");
   await p.click("#openData");await p.waitForSelector("#lessonTable tr");
   assert.match(await p.innerText("#modal"),/학급 미지정 수업/);
   await p.click('[data-tab="source"]');assert.match(await p.innerText("#modal"),/시간표/);
   assert.ok(await p.evaluate(()=>Object.hasOwn(doc.sources,"hisTimetable")));
   await p.keyboard.press("Escape");
   await goto("calendar","#monthHeading");await p.waitForSelector("#monthRefresh:enabled",{timeout:40000});
   assert.match(await p.innerText("#monthHeading"),/2026년 4월/);
  }
  assert.deepEqual(errors,[]);
  console.log("PASS",process.argv.includes("--live")?"with NEIS":"offline");
 }catch(e){console.error(e.message);throw e}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
