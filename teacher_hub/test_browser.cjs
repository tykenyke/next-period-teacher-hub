// Optional end-to-end checks. Set NODE_PATH to a playwright-core installation.
// Start serve.py --port 8765 first. This test requests one public school and makes no paid calls.
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const path=require("node:path");
const snap=process.env.HUB_SCREEN_DIR;
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe",headless:true});
 try{
  const p=await b.newPage({viewport:{width:1440,height:970},locale:"ko-KR"});
  const errors=[];p.on("pageerror",err=>errors.push(err.message));
  const checked=[];
  p.setDefaultTimeout(15000);
  const snapTo=async name=>{if(snap)await p.screenshot({path:path.join(snap,name+".png"),fullPage:true})};
  const next=async page=>{await p.click('[data-page="'+page+'"]');await p.waitForSelector(".stats")};
  const check=async (css,q)=>assert.ok((await p.innerText(css)).includes(q),css+" missing "+q);
  await p.goto("http://127.0.0.1:8765/");
  await p.click("#chooseMiddle");await next("plan");
  await p.waitForSelector(".stats");await p.evaluate(()=>document.fonts.ready);
  await check(".stats","6차시");await check("#sourceLabel","예시");
  await snapTo("home");checked.push("initial");
  await p.click(".bar:first-of-type summary");await check(".bar[open]","4/13");
  await p.click("#plus");assert.equal(await p.inputValue("#required"),"7");
  await p.click("#localRun");await check(await p.waitForSelector(".notes").then(()=>".notes"),"추가");
  checked.push("expand and change goal");
  await p.click('[data-page="worksheet"]');await p.waitForSelector(".ws-paper.active");
  await check("#out","일차함수");assert.equal(await p.locator(".ws-item").count(),8);checked.push("worksheet");
  await next("memo");await p.fill("#anchor","2026-04-21");await p.click("#localRun");await p.waitForSelector(".stats");await check("#out","4/20(월)");checked.push("deadline");
  await next("notice");await check("#out","목요일");await snapTo("notice");checked.push("weekday");
  await next("week");await check("#out","과학 탐구 발표회");
  assert.ok(!(await p.innerText(".set.letter")).includes("진로 설명회"));
  const [download]=await Promise.all([p.waitForEvent("download"),p.click("#shareFile")]);
  assert.equal(download.suggestedFilename(),"주간 안내장_배포용_2026-04-13.txt");checked.push("weekly export");
  await p.click("#change");await p.fill("#query","삼성중학교");assert.ok((await p.locator("#matches button").count())>1);
  await p.fill("#query","D10-7281004");await p.click("#matches button");await p.fill("#from","2026-04-13");await p.fill("#to","2026-04-24");
  await snapTo("school");await p.click("#pickApply");
  await p.waitForSelector("#modal",{state:"hidden",timeout:80000});
  await check("#schoolLabel","경서중학교");await next("plan");await check("#out","7/7반");await check("#out","2차시");
  await snapTo("real");checked.push("registry and actual NEIS");
  await p.click("#openData");await p.selectOption("#focusRoom","4");await check("#lessonTable","수학");
  await p.click('[data-tab="events"]');await check("#modal","학생공연관람");await p.click("#close");checked.push("source view");
  await p.click("#change");await p.click('[data-tab="manual"]');await p.fill("#freeName","가상학교");await p.fill("#room","가");
  await p.fill("#from","2026-04-13");await p.fill("#to","2026-04-24");await p.click("#pickApply");await p.waitForSelector("#manualLessons");
  await p.fill("#manualLessons","월 | 가 | 3 | 수학\n화 | 가 | 4 | 수학\n2026-04-23\t나\t2\t수학");
  await p.fill("#manualEvents","2026-04-14 | 현장체험학습 | 2");await p.click("#manualApply");
  await p.waitForSelector("#modal",{state:"hidden"});await p.waitForSelector(".stats");await check("#out","2/2반");await check("#out","요일별 기본 시간표");await check("#out","현장체험학습");checked.push("manual schedule and event");
  for(const w of [320,390,768,1024,1280]){
   await p.setViewportSize({width:w,height:820});
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"overflow "+w);
   if(w===390)await snapTo("mobile");
  }
  await p.setViewportSize({width:390,height:820});await p.click("#openMenu");
  await p.click('[data-page="notice"]');await p.fill("#text","<img src=x onerror=alert(1)> 4월 14일(월) 과학 발표회");await p.click("#localRun");
  await p.waitForSelector(".stats");await check("#out","화요일");assert.equal(await p.locator("#out img").count(),0);
  await p.click("#openData");await p.click('[data-tab="manual"]');await p.fill("#manualEvents","잘못된 행");await p.click("#manualApply");
  await p.waitForFunction(()=>document.getElementById("dialogError")?.textContent?.includes("열 3개"));await p.click("#close");
  checked.push("five widths, mobile, invalid input");
  assert.deepEqual(errors,[]);console.log("PASS",checked.length,checked);
 }finally{await b.close()}
})().catch(err=>{console.error(err.message);process.exitCode=1});
