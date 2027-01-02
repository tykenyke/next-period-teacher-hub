// Run against a Streamlit instance. Only public school metadata leaves the browser.
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const base=(process.env.HUB_URL||"http://127.0.0.1:8501").replace(/\/$/,"");
const schools=("B10-7132117 C10-7171010 D10-7240054 E10-7351009 F10-7402281 G10-7430031 "+
  "H10-7491219 I10-9300227 J10-7531270 K10-7832045 M10-8011010 N10-8140036 "+
  "P10-8362058 Q10-8632003 R10-8750627 S10-9131005 T10-9296185 B10-7010958").split(" ");
const cases=schools.map((id,i)=>[id,i%3,"2026-11-09","2026-11-15"]);
cases.push([schools[16],1,"2026-11-01","2026-11-30"],[schools[0],0,"2026-12-01","2027-01-15"]);
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||
    "C:/Program Files/Google/Chrome/Application/chrome.exe"});
  try{
    const p=await browser.newPage({locale:"ko-KR",timezoneId:"Asia/Seoul"});
    p.setDefaultTimeout(90000);
    const errors=[];
    p.on("pageerror",e=>errors.push(e.message));
    p.on("request",r=>{
      const u=new URL(r.url());
      if(u.hostname==="open.neis.go.kr"||u.pathname.startsWith("/api/neis/")||
        u.pathname.startsWith("/api/school-link"))errors.push("Unexpected school transport");
    });
    for(const [school,k,from,to] of cases){
      const grade=k===0?6:2, level=["elementary","middle","high"][k];
      const query=new URLSearchParams({level,page:"plan",school,grade,room:1,from,to});
      await p.goto(base+"/?"+query);
      const ui=p.frameLocator("iframe[title$=next_period]");
      await ui.locator("#out .stats").waitFor();
      const read=()=>ui.locator("#sourceLabel").evaluate(()=>({
        school:doc.school.id,name:doc.school.name,grade:doc.grade,level:doc.level,
        start:doc.start,end:doc.end,sources:doc.sources,fetched:doc.fetched
      }));
      const actual=await read();
      assert.deepEqual([actual.school,actual.level,actual.grade,actual.start,actual.end],[school,level,grade,from,to]);
      const tt=["elsTimetable","misTimetable","hisTimetable"][k];
      const counts=["classInfo","SchoolSchedule",tt,"mealServiceDietInfo"].map(name=>{
        const s=actual.sources[name];
        assert.ok(["ok","empty"].includes(s.status),school+" "+name+" "+s.status);
        return s.rows;
      });
      assert.ok(counts[0]&&counts[2]&&counts[3]);
      assert.doesNotMatch(await ui.locator("#alert").innerText(),/보관본|누락 감지|응답 지연|조회 실패/);
      if(from!=="2026-11-09"){
        assert.ok(counts[2]>1000);
        await p.waitForTimeout(1050);
        await ui.locator("#reloadSchool").click();
        await ui.locator("#reloadSchool:enabled").waitFor();
        await ui.locator("#out .stats").waitFor();
        const fresh=await read();
        assert.notEqual(fresh.fetched,actual.fetched);
        assert.equal(fresh.sources[tt].status,"ok");
        assert.equal(fresh.sources[tt].rows,counts[2]);
      }
      console.log(actual.name,from,to,counts.join(" "),await ui.locator("#sourceLabel").innerText());
    }
    assert.deepEqual(errors,[]);
    console.log("Streamlit checks passed:",cases.length);
  }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
