// Default tests use synthetic NEIS responses. --live reads the public school calendar.
const assert=require("node:assert/strict");
const {chromium}=require("playwright-core");
const live=process.argv.includes("--live");
const host=process.env.HUB_URL||"http://127.0.0.1:8796";
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 try{
  const p=await browser.newPage({locale:"ko-KR",timezoneId:"Asia/Seoul"});
  p.setDefaultTimeout(110000);
  const errors=[];
  p.on("pageerror",e=>errors.push(e.message));
  let mode="down";
  if(!live)await p.context().route("**/api/neis/**",r=>{
   const u=new URL(r.request().url()),q=u.searchParams;
   if(!u.pathname.endsWith("/SchoolSchedule"))return r.fulfill({status:502,json:{error:"upstream"}});
   const day=q.get("AA_FROM_YMD");
   const short=q.get("AA_TO_YMD")==="20270114";
   if(!short&&mode==="down")return r.fulfill({status:502,json:{error:"upstream"}});
   const rows=mode==="empty"?[]:[{ATPT_OFCDC_SC_CODE:"B10",SD_SCHUL_CODE:q.get("SD_SCHUL_CODE"),AA_YMD:day,
    EVENT_NM:short?"조회 기간의 일정":"월간 일정",FR_GRADE_EVENT_YN:"Y"}];
   return r.fulfill({json:{rows,total:rows.length}});
  });
  await p.goto(host+"/?level=elementary&page=calendar");
  await p.click("#context");
  await p.fill("#query","서울인헌초등학교");
  await p.click('#matches [data-id="B10-7132117"]');
  await p.fill("#from","2027-01-01");await p.fill("#to","2027-01-14");
  await p.click("#pickApply");
  await p.waitForSelector("#modal",{state:"hidden"});
  async function result(){
   await p.waitForSelector("#monthRefresh:enabled");
   const text=await p.innerText("#calMeta");
   console.log(text);
   assert.match(text,live?/서울인헌초등학교/:/서울(인헌|교동)초등학교/);
   return text;
  }
  if(live){
   assert.match(await result(),/나이스 학사일정 (?:[1-9]|보관본)/);
   assert.match(await p.innerText("#monthCells"),/신정/);
   assert.ok(await p.locator(".cal-badge").count()>=6);
  }else{
   assert.match(await result(),/나이스 학사일정 보관본/);
   assert.equal(await p.locator(".cal-badge").count(),6);
   mode="ok";await p.click("#retryMonth");
   assert.match(await result(),/나이스 학사일정 1건/);
   assert.equal(await p.locator(".cal-badge").count(),1);
   mode="down";
   await p.click("#context");
   await p.fill("#query","서울교동초등학교");
   await p.click('#matches [data-id="B10-7061058"]');
   await p.click("#pickApply");
   await p.waitForSelector("#modal",{state:"hidden"});
   await p.waitForSelector("#monthRefresh:enabled");
   assert.match(await p.innerText("#calMeta"),/서울교동초등학교.*2027-01-01 ~ 2027-01-14/);
   assert.match(await p.innerText("#monthCells"),/조회 기간의 일정/);
   await p.click("#monthNext");
   const failure=await result();
   assert.match(failure,/확인하지 못했습니다/);assert.doesNotMatch(failure,/0건/);
   assert.doesNotMatch(await p.innerText("#dayDetails"),/표시할 일정이 없습니다/);
   assert.equal(await p.locator(".cal-badge").count(),0);
   mode="ok";await p.click("#retryMonth");
   assert.match(await result(),/나이스 학사일정 1건/);
   mode="down";await p.click("#monthRefresh");
   assert.match(await result(),/이전 학사일정/);
   assert.equal(await p.locator(".cal-badge").count(),1);
   mode="empty";await p.click("#retryMonth");
   assert.match(await result(),/등록되어 있지 않습니다/);
   assert.equal(await p.locator(".cal-badge").count(),0);
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
