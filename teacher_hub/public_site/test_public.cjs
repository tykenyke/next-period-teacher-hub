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
  await p.context().route("https://api.openai.com/**",async r=>{
   const headers={"access-control-allow-origin":"*","access-control-allow-headers":"authorization, content-type","access-control-allow-methods":"POST"};
   if(r.request().method()==="OPTIONS")return r.fulfill({headers,status:204});
   const body=r.request().postDataJSON();
   const n=JSON.parse(body.input[1].content.split("\n")[1])["공통안 개수"];
   const text=JSON.stringify({core:Array(n).fill("내용 확인"),extension:"활동",caution:"확인"});
   mocked++;
   return r.fulfill({headers,json:{status:"completed",output:[{content:[{type:"output_text",text}]}]}});
  });
  await p.goto(origin);
  for(const level of ["Elementary","Middle","High"]){
   await p.click("#choose"+level);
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
  await p.click("#aiRun");
  await p.fill("#ownKey","sk-local-test-0000000000000000");
  await p.click(".ai-setup button[value=ok]");
  await p.waitForFunction(()=>document.getElementById("resultBadge").textContent==="AI 초안");
  assert.equal(mocked,1);
  await p.click("#aiSetting");
  console.log("AI mock OK");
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
