// Browser check for the December / January boundary, owner and document actions.
const assert=require("node:assert/strict");
const {chromium}=require("playwright-core");
const live=process.argv.includes("--live");
const base=process.env.HUB_URL||"http://127.0.0.1:8796";
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 try{
  const p=await browser.newPage({locale:"ko-KR",timezoneId:"Asia/Seoul"});
  p.setDefaultTimeout(90000);
  const errors=[],messages=[];
  p.on("pageerror",err=>errors.push(err.message));
  p.on("dialog",async d=>{messages.push(d.message());await d.dismiss()});
  if(!live){
   await p.context().route("**/api/info",r=>r.fulfill({json:{available:{neis:true},ai:"ready"}}));
   await p.context().route("**/api/neis/**",r=>r.fulfill({status:502,json:{error:"upstream"}}));
   await p.context().route("**/signout-with-chatgpt*",r=>{errors.push("unexpected sign-out");return r.abort()});
  }
  await p.goto(base+"/?level=elementary&page=plan");
  await p.waitForSelector("#topic");
  if(!live){
   await p.click('#status a[href^="/signout-with-chatgpt"]');
   assert.match(messages.pop(),/로그아웃/);
   await p.fill("#topic","취소 확인");await p.click("#saveWork");await p.click("#reset");
   assert.match(messages.pop(),/초기화/);assert.equal(await p.inputValue("#topic"),"취소 확인");
   await p.click("#showFiles");
   const button=p.locator("#shelf button:text-is('삭제')").first();
   await button.click();assert.match(messages.pop(),/삭제/);assert.ok(await button.isVisible());
   await p.click("#close");
  }
  await p.click("#context");await p.fill("#query","서울인헌초등학교");
  await p.click('#matches [data-id="B10-7132117"]');await p.selectOption("#grade","6");
  await p.fill("#from","2026-12-01");await p.fill("#to","2027-01-02");await p.fill("#room","3");
  await p.check("#includeMeals");await p.click("#pickApply");
  await p.waitForSelector("#modal",{state:"hidden"});
  await p.waitForSelector("#out .stats");
  assert.match(await p.innerText("#context"),/6학년 3반/);
  const result=await p.innerText("#out");
  console.log(await p.innerText("#alert"),result.slice(0,300));
  assert.match(result,/3반\s*17차시/);
  if(!live){
   assert.match(result,/보관본/);
   await p.fill("#topic","재조회 후 유지");await p.click("#reloadSchool");
   await p.waitForSelector("#out .stats");
   assert.equal(await p.inputValue("#topic"),"재조회 후 유지");
  }
  await p.click('[data-page="worksheet"]');
  await p.selectOption("#sheetGrade","6");
  await p.fill("#subject","수학");
  await p.click("#syllabus summary");
  await p.selectOption("#semester","2");
  const units=await p.locator("#unitPick option").allTextContents();
  console.log(units);
  assert.ok(units.length>=7);
  assert.ok(units.some(x=>x.includes("비례배분")));
  assert.ok(units.some(x=>x.includes("소수의 나눗셈")));
  await p.selectOption("#unitPick","분수의 곱셈과 나눗셈");
  await p.fill("#count","15");await p.click("#localRun");
  await p.waitForSelector(".ws-paper.active");
  assert.doesNotMatch(await p.innerText("#out"),/자동 검산 범위 밖|교사 확인이 필요한 문항이 15개/);
  assert.deepEqual(errors,[]);
  console.log("3반 17차시, 2학기 단원, 15문항 OK",live?"live":"outage and cancellations");
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
