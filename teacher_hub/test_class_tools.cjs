const {strict:assert}=require("node:assert");
const {chromium}=require("playwright-core");
const base=process.env.HUB_URL||"http://127.0.0.1:8765";
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 try{
  const p=await browser.newPage({locale:"ko-KR",reducedMotion:"reduce"});
  const errors=[],click=s=>p.click(s),read=s=>p.innerText(s),tool=s=>click('[data-tool="'+s+'"]');
  p.on("pageerror",e=>errors.push(e.message));
  p.setDefaultTimeout(10000);
  const overflow=async()=>assert.equal(await p.evaluate(()=>[document.documentElement,document.querySelector("#modal"),document.querySelector(".class-tools")].some(x=>x.scrollWidth>x.clientWidth+1)),false);
  await p.goto(base+"/?level=elementary&page=home");
  await p.waitForSelector("#desk .overview",{timeout:60000});
  for(const width of [320,390,768,1280]){
   await p.setViewportSize({width,height:740});
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
   await p.locator("#classTools").scrollIntoViewIfNeeded();
   const rect=await p.locator("#classTools").boundingBox();
   assert.ok(rect.x>=0&&rect.x+rect.width<=width+1)
  }
  await click("#classTools");
  await click('[data-time="30"]');assert.equal(await read("#countdown"),"00:30");
  await p.fill("#seconds","12");await click("#startTimer");await click("#startTimer");
  assert.equal(await read("#timerState"),"일시정지");
  await p.keyboard.press("Escape");await click('#services [data-page="calendar"]');
  await click("#classTools");assert.equal(await read("#timerState"),"일시정지");
  p.once("dialog",d=>d.dismiss());await click("#stopTimer");assert.equal(await read("#timerState"),"일시정지");
  p.once("dialog",d=>d.accept());await click("#stopTimer");assert.equal(await read("#timerState"),"준비");
  await p.fill("#seconds","1");await click("#startTimer");
  await p.waitForFunction(()=>document.querySelector("#timerState").textContent==="시간 종료");
  for(const width of [320,390,768,1280]){
   await p.setViewportSize({width,height:740});await overflow()
  }
  console.log("Timer reset, switch, expiry, widths OK");
  await p.setViewportSize({width:320,height:680});
  await tool("numbers");await p.fill("#lastNumber","5");await p.fill("#skipNumbers","3, 5");
  const seen=[];
  for(let i=0;i<3;i++){await click("#pickPanel .primary");seen.push(await read("#pickedNumber"))}
  assert.deepEqual(seen.sort(),["1번","2번","4번"]);await overflow();
  await click("#pickPanel .primary");assert.match(await read("#numberMessage"),/모두/);
  await tool("seats");await click("#seatPanel .primary");
  assert.deepEqual((await p.locator("#seatGrid span").allTextContents()).sort(),["1","2","4"]);await overflow();
  await tool("lots");await p.fill("#lotItems","A\nB");await click("#spinWheel");
  await p.waitForFunction(()=>["A","B"].includes(document.querySelector("#lotResult").value));await overflow();
  await click("#drawLot");const first=await read("#lotResult");await click("#drawLot");
  assert.notEqual(await read("#lotResult"),first);await click("#drawLot");assert.match(await read("#lotResult"),/모두/);
  console.log("Number exclusion, no replacement, seating, wheel, lots OK");
  await tool("timer");await click('[data-time="30"]');await click("#startTimer");await p.keyboard.press("Escape");
  await p.setViewportSize({width:1400,height:900});
  await click("#switchLevel");await click("#chooseMiddle");await p.waitForSelector("#desk .overview");
  assert.equal(await read("#classTools"),"수업 도구");
  await click("#classTools");assert.equal(await read("#countdown"),"05:00");
  console.log("School change cleared timer OK");
  await p.keyboard.press("Escape");await click("#addTask");await p.fill("#itemName","실습 물품 준비");await click("#eventEditor .primary");
  await click("[data-edit-task]");
  p.once("dialog",d=>d.dismiss());await click("#delItem");assert.equal(await p.locator("#delItem").isVisible(),true);
  p.once("dialog",d=>d.accept());await click("#delItem");assert.equal(await p.locator("[data-edit-task]").count(),0);
  assert.deepEqual(errors,[]);console.log("Task deletion confirmation OK")
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1})
