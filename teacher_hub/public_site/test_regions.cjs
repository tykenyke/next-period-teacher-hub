// Public school data only. No authentication or AI requests.
const assert=require("node:assert/strict");
const {chromium}=require("playwright-core");
const base=process.env.HUB_URL||"http://127.0.0.1:8796";
const cases=[
  ["elementary","H10-7491219","고헌초등학교",6,"elsTimetable",10],
  ["middle","T10-9296185","노형중학교",2,"misTimetable",15],
  ["high","G10-7430031","대전고등학교",2,"hisTimetable",12]
];
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
  try{
    const p=await browser.newPage({locale:"ko-KR",timezoneId:"Asia/Seoul"});
    p.setDefaultTimeout(80000);
    const errors=[],seen=[];
    p.on("pageerror",e=>errors.push(e.message));
    p.on("response",r=>{
      const u=new URL(r.url());
      if(!u.pathname.startsWith("/api/neis/"))return;
      const headers=r.headers();
      seen.push({api:u.pathname.split("/").pop(),page:u.searchParams.get("page"),
                 live:headers["x-neis-source"],time:headers["x-neis-fetched"],status:r.status()});
    });
    for(const [level,school,name,grade,timetable,classes] of cases){
      seen.length=0;
      const long=level==="middle";
      const query=new URLSearchParams({level,page:"plan",school,grade,room:1,
        from:long?"2026-11-01":"2026-11-09",to:long?"2026-11-30":"2026-11-15"});
      await p.goto(base+"/?"+query);
      await p.waitForSelector("#out .stats");
      assert.equal(await p.innerText("#schoolLabel"),name);
      const status=await p.innerText("#alert");
      assert.doesNotMatch(status,/보관본|이전 조회|연결 실패|누락 감지|응답 지연|조회 실패/);
      assert.ok(status.includes("학급 "+classes+"건"),status);
      assert.match(status,/시간표 [1-9]/);
      assert.match(status,/급식 [1-9]/);
      assert.match(status,/학사일정 [1-9]/);
      for(const endpoint of ["classInfo","SchoolSchedule",timetable,"mealServiceDietInfo"])
        assert.ok(seen.some(x=>x.api===endpoint),endpoint);
      if(long)assert.ok(seen.some(x=>x.api===timetable&&x.page==="2"));
      const before=seen.length;
      await p.click("#reloadSchool");
      await p.waitForFunction(()=>document.querySelector("#reloadSchool")?.disabled===false);
      await p.waitForSelector("#out .stats");
      assert.ok(seen.length>=before*2);
      assert.ok(seen.every(x=>x.status===200&&x.live==="live"&&x.time));
      assert.notEqual(seen[0].time,seen[before].time);
      assert.doesNotMatch(await p.innerText("#out"),/계산을 보류|보관본|일부 기간 누락/);
      console.log(name,seen.length,"live requests",status.match(/학급 [^\n]+/)?.[0]);
    }
    assert.deepEqual(errors,[]);
  }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
