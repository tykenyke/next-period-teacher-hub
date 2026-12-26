// Run from teacher_hub with the local server and the NEIS key. AI requests are blocked.
const {chromium}=require("playwright-core");
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const base=process.env.HUB_URL||"http://127.0.0.1:8765";
const shots=process.env.HUB_SCREEN_DIR;
const read=name=>JSON.parse(fs.readFileSync(path.join(__dirname,name),"utf8"));
const cases=read("notice_checks/evidence.json").cases;
const expected={
 X01:["급식 3건","2026-07-02","자료 없음 1건","카레덮밥"],
 X02:["급식 3건","2026-11-24","자료 없음 1건","2차 정기시험"],
 X03:["비름나물무침","분모자마라찜닭","표기 차이"],
 X04:["건강한닭야채죽","얼큰한김치어묵국","표기 차이"],
 X05:["같은 표기가 있는 날짜 2024-12-06","같은 표기가 있는 날짜 2024-12-05","차이 2건"],
 X06:["양송이크림스프","핫도그샌드위치","표기 차이"],
 X07:["미니십원빵","우유크림카스테라","표기 차이"],
 X90:["2교시 · 역사","3교시 · 미술"],
 X91:["파인애플","표기 확인","차이 0건"]
};
(async()=>{
 const br=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 const errors=[];
 try{
  const profile=await br.newContext({locale:"ko-KR",viewport:{width:1400,height:960}});
  profile.on("page",p=>p.on("pageerror",e=>errors.push(e.message)));
  await profile.route("**/api/run",r=>{if(r.request().postDataJSON().ai){errors.push("Unexpected GPT call");return r.abort()}return r.continue()});
  const book=await profile.newPage();
  const shot=async(p,name,fullPage=false)=>{if(!shots)return;await p.evaluate(()=>document.fonts.ready);await p.screenshot({path:path.join(shots,name+".png"),fullPage})};
  const width=async p=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"horizontal overflow");
  await book.goto(base+"/web/notice-checks.html");
  assert.equal(await book.locator("article").count(),cases.length);
  assert.equal(await book.locator("article.correction").count(),5);
  assert.equal(await book.locator(".call a").count(),25);
  assert.equal(await book.locator('a[href*="KEY="]').count(),0);
  assert.equal(await book.locator("a.go").count(),cases.length);
  await shot(book,"checked-notices");
  for(const w of [320,375,744,1024,1400]){
   await book.setViewportSize({width:w,height:890});await width(book);
   await book.locator("article summary").first().click();await width(book);
   await book.locator("article summary").first().click();
  }
  for(const c of cases){
   const [p]=await Promise.all([profile.waitForEvent("page"),book.locator("#"+c.id+" .go").click()]);
   p.setDefaultTimeout(65000);
   await p.waitForSelector(".stats");
   assert.equal(await p.innerText("#schoolLabel"),c.name);
   assert.equal(await p.inputValue("#text"),c.preset.text);
   assert.equal(await p.locator("#caseHint a").getAttribute("href"),"/web/notice-checks.html#"+c.id);
   const out=await p.innerText("#out");
   for(const q of expected[c.id])assert.ok(out.includes(q),c.id+" missing "+q+" in "+out.slice(0,450));
   if(c.id==="X05")await shot(p,"swapped-menu",true);
   await p.setViewportSize({width:360,height:820});await width(p);
   await p.close();console.log(c.id,c.name,"대조 통과");
  }
  for(const [kind,id,name] of [["elementary","N04","관기초등학교"],["middle","W02","문산중학교"]]){
   await book.goto(base+"/?level="+kind+"&case="+id+"&page=calendar");
   await book.waitForSelector("#monthRefresh:enabled",{timeout:90000});
   assert.equal(await book.innerText("#schoolLabel"),name);
   assert.equal(await book.locator("#calendar").isVisible(),true);
   const events=await book.locator(".cal-badge").count();
   assert.ok(events>0);
   const general=await book.innerText("#calMeta");
   if(kind==="elementary"){
    await book.click('[data-date="2026-10-20"]');
    assert.ok((await book.innerText("#dayDetails")).includes("독도교육 주간"));
    assert.ok(await book.locator(".print-extra").count());
   }
   await shot(book,kind+"-calendar",true);
   await book.emulateMedia({media:"print"});
   assert.equal(await book.locator(".cal-badge:visible").count(),events);
   assert.equal(await book.locator(".cal-more:visible").count(),0);
   await book.emulateMedia({media:"screen"});
   const [file]=await Promise.all([book.waitForEvent("download"),book.click("#exportCal")]);
   const ics=fs.readFileSync(await file.path(),"utf8");
   assert.equal((ics.match(/BEGIN:VEVENT/g)||[]).length,events);
   const ids=ics.match(/^UID:.+/gm);
   assert.equal(new Set(ids).size,events);
   await book.click('[data-scope="grade"]');
   const [filtered]=await Promise.all([book.waitForEvent("download"),book.click("#exportCal")]);
   const lines=fs.readFileSync(await filtered.path(),"utf8").match(/^UID:.+/gm);
   assert.ok(lines.length&&lines.every(s=>ids.includes(s)));
   console.log("월간 직접 링크·인쇄·일정 저장",general);
  }
  assert.deepEqual(errors,[]);
  console.log("검증 자료, 9개 사례, 학교급별 달력 통과 · 신규 AI 호출 0");
 }finally{await br.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
