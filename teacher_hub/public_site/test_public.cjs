// Open the deployed URL with a fresh browser. The AI test intercepts all provider requests.
const assert=require("node:assert/strict");
const {chromium}=require("playwright-core");
const origin=process.env.HUB_URL||"http://127.0.0.1:8796";
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 try{
  const p=await browser.newPage({locale:"ko-KR"});
  p.setDefaultTimeout(45000);
  const errors=[];
  let mocked=0;
  p.on("pageerror",err=>errors.push(err.message));
  await p.context().route("**/api/draft",async r=>{
   const body=r.request().postDataJSON();
   assert.equal(new URL(r.request().url()).origin,new URL(origin).origin);
   assert.deepEqual(Object.keys(body).sort(),["context","level","service"]);
   if(body.service==="exam"){
    assert.equal(body.level,"high");
    assert.equal(body.context["학년"],3);
    assert.equal(body.context["과목"],"미적분");
    const plan=Array.from({length:4},(_,i)=>(i+1)+"번 서술형 경시 수준");
    assert.deepEqual(body.context["문항 계획"],plan);
    const questions=plan.map((_,i)=>({question:"x의 "+(i+2)+"제곱을 미분하시오.",material:"",
      statements:[],choices:[],answer:(i+2)+"x^"+(i+1),explanation:"거듭제곱의 미분법"}));
    mocked++;
    return r.fulfill({json:{text:JSON.stringify({questions})}});
   }
   assert.equal(body.service,"plan");
   const n=body.context["공통안 개수"];
   const text=JSON.stringify({core:Array(n).fill("내용 확인"),extension:"활동",caution:"확인"});
   mocked++;
   return r.fulfill({json:{text}});
  });
  let enabled=false;
  await p.context().route("**/api/info",r=>r.fulfill({json:{available:{neis:true},ai:enabled?"ready":"unavailable",model:"gpt-6.3-astra"}}));
  await p.goto(origin);
  const noLogin=async()=>assert.equal(await p.locator('a[href^="/signin-with-chatgpt"],a[href^="/signout-with-chatgpt"]').count(),0);
  await noLogin();
  assert.equal(await p.locator('input[type="password"]').count(),0);
  for(const level of ["Elementary","Middle","High"]){
   await p.click("#choose"+level);
   await p.waitForSelector("#desk .overview");
   await p.click('#services [data-page="plan"]');
   await p.waitForSelector("#out .stats");
   for(const page of ["worksheet","exam","calendar","notice","week","memo"]){
    await p.click('[data-page="'+page+'"]');
    await p.waitForSelector(page==="calendar"?"#monthHeading":page==="exam"||page==="worksheet"?".ws-paper.active":"#out .stats");
   }
   console.log(level,"7 menus OK");
   await p.click("#switchLevel");
  }
  assert.equal(mocked,0);
  await p.click("#chooseMiddle");
  // The tab restores the last service used for this school level.
  await p.click('[data-page="plan"]');
  await p.waitForSelector("#out .stats");
  await p.waitForSelector("#aiRun:disabled");
  await noLogin();
  assert.equal(mocked,0);
  assert.equal(await p.locator('input[type="password"]').count(),0);
  enabled=true;
  await p.goto(origin+"/?level=middle&page=plan");
  await p.waitForSelector("#aiRun:enabled");
  await noLogin();
  await p.waitForSelector("#out .stats");
  await p.click("#aiRun");await p.click("#noAI");
  assert.equal(mocked,0);
  await p.click("#aiRun");await p.click("#confirmAI");
  await p.waitForFunction(()=>document.getElementById("resultBadge").textContent==="AI 초안");
  assert.equal(mocked,1);
  console.log("Public review, cancellation, mock and no key fields OK");
  await p.goto(origin+"/?level=high&page=exam");
  await p.waitForSelector("#aiRun:enabled");
  await noLogin();
  await p.waitForSelector(".ws-paper.active");
  assert.match(await p.innerText("#privacy"),/GPT-6\.3 Astra/);
  await p.selectOption("#sheetGrade","3");
  await p.selectOption("#subject","미적분");
  await p.fill("#unit","미적분과 수열의 종합 추론");
  await p.fill("#content","정적분 부등식의 최적 상수와 등호 조건");
  await p.click("#metaSummary");
  await p.fill("#examMinutes","180");
  await p.click('label:has(input[value="경시 수준"])');
  for(const [name,value] of Object.entries({count:"4",pages:"4",choiceCount:"0",shortCount:"0"})){
   await p.fill("#"+name,value);
  }
  await p.click("#aiRun");await p.click("#confirmAI");
  await p.waitForSelector(".ws-paper.active .ex-stem");
  await p.waitForFunction(()=>document.getElementById("out").textContent.includes("제곱을 미분하시오"));
  assert.equal(await p.locator(".ws-paper").count(),4);
  assert.equal(mocked,2);
  console.log("High school exam, 4 written questions at highest level, 4 pages OK (mock)");
  const scratch=await browser.newPage();
  await scratch.setContent("<h1>Sample school calendar 2026</h1>");
  const pdf=await scratch.pdf();
  await scratch.close();
  const result=await p.evaluate(async bytes=>{
   const input=new File([new Uint8Array(bytes)],"sample.pdf",{type:"application/pdf"});
   return publicHub.call("pdf",input);
  },Array.from(pdf));
  assert.match(result.text,/Sample school calendar/);
  console.log("PDF OK");
  if(process.argv.includes("--live")){
   const observed=await p.evaluate(async()=>{
    const c={level:"elementary",mode:"neis",school_id:"B10-7061058",grade:4,room:"1",start:"2026-04-13",end:"2026-04-24"};
    const list=await publicHub.call("roster",{level:c.level,school_id:c.school_id,grade:c.grade,start:c.start});
    const d=await publicHub.call("context",{...c,include_meals:true});
    const r=await publicHub.call("run",{...c,ai:false,service:"plan",subject:"수학",scope:["1","2"]});
    return {name:d.school.name,rooms:list.classes,counts:r.sections[0].items.map(x=>x.amount),stats:r.stats.slice(1),lessons:d.lessons.length,excluded:d.excluded.length,meals:d.meals.length};
   });
   console.log("Gyodong public data",JSON.stringify(observed));
   assert.equal(observed.name,"서울교동초등학교");assert.ok(observed.rooms.includes("1")&&observed.rooms.includes("2"));
   assert.ok(observed.lessons>0);
   for(const file of ["elementary-presets","case-presets","high-presets"]){
    const data=await p.evaluate(async name=>{
     const {level="middle",school_id,grade,room,start,end}=(await(await fetch("/web/"+name+".json")).json()).P01;
     const doc=await publicHub.call("context",{mode:"neis",level,school_id,grade,room,start,end});
     return Object.fromEntries(Object.entries(doc.sources).map(([k,v])=>[k,[v.status,v.rows]]));
    },file);
    console.log(file,JSON.stringify(data));
    assert.ok(Object.values(data).every(([s])=>["ok","empty"].includes(s)));
   }
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
