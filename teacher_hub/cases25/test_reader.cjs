// Run with Node + playwright-core and the local app running on port 8765.
const {chromium}=require("playwright-core");
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{pathToFileURL}=require("node:url");
const hub=process.env.CASES_HUB||process.cwd();
const place=path.join(hub,"cases25");
const primary=process.argv.includes("--elementary");
const {cases}=JSON.parse(fs.readFileSync(path.join(place,primary?'elementary.json':'cases.json'),'utf8'));
const root=process.env.HUB_URL||"http://127.0.0.1:8765";
const logDir=process.env.HUB_SCREEN_DIR;
(async()=>{
 const br=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 let ai=0;const problems=[];
 try{
  const context=await br.newContext({viewport:{width:1360,height:905},locale:"ko-KR"});
  context.on('page',p=>p.on('pageerror',e=>problems.push(e.message)));
  await context.route('**/api/run',route=>{
   if(route.request().postDataJSON().ai===true){ai++;return route.abort()}
   return route.continue();
  });
  const home=await context.newPage();
  await home.goto(root);await home.click(primary?"#chooseElementary":"#chooseMiddle");
  await home.waitForSelector(primary?'#schoolLabel:text-is("예시초등학교")':'#schoolLabel:text-is("예시중학교")');
  if(logDir)await home.screenshot({path:path.join(logDir,'hub-nav.png')});
  const [book]=await Promise.all([context.waitForEvent('page'),home.click("#casebook")]);
  await book.waitForSelector('article:visible');
  assert.equal(await book.locator('article:visible').count(),1);
  for(const category of ['plan','concept','notice','memo','week']){
   await book.click('[data-filter="'+category+'"]');
   assert.equal(await book.locator('#links a:visible').count(),5);
  }
  await book.click('#clear');
  const target=cases.find(c=>c.id==="M02").school;
  await book.fill("#q",target.name);assert.equal(await book.locator("article:visible").getAttribute('id'),'case-M02');
  await book.selectOption('#region',target.region==="경기"?"서울":"경기");assert(await book.locator("#nothing").isVisible());await book.click('#restart');
  await book.selectOption('#region','대구');assert.equal(await book.locator("#links a:visible").count(),cases.filter(c=>c.school.region==="대구").length);
  await book.click('#clear');await book.click('#guide');assert(await book.locator('#methods').isVisible());await book.click('#guide');
  await book.evaluate(()=>{window.print=()=>{}});
  await book.locator("article:visible [data-print='one']").click();
  await book.emulateMedia({media:"print"});
  assert.equal(await book.locator("article:visible").count(),1);
  await book.evaluate(()=>window.dispatchEvent(new Event("afterprint")));
  assert.equal(await book.locator("article:visible").count(),25);
  await book.emulateMedia({media:"screen"});
  console.log('검색·필터·인쇄·메뉴 통과');
  for(const [idx,c] of cases.entries()){
   const id=c.id,t=c.task;
   await book.locator('a[data-id="'+id+'"]').click();
   assert.equal(await book.locator("article:visible").getAttribute("id"),"case-"+id);
   await book.locator('article:visible details summary').first().click();
   assert.equal(await book.locator("article:visible .checked li").count(),c.checks.length);
   await book.locator("article:visible details summary").last().click();
   assert((await book.locator('#result-'+id).textContent()).includes(c.school.name));
   const [practice]=await Promise.all([context.waitForEvent("page"),book.locator('article:visible a.run').click()]);
   try{
    await practice.waitForSelector("#caseHint:not([hidden])",{timeout:75000});
    assert.equal(await practice.locator("#schoolLabel").textContent(),c.school.name);
    assert.equal(await practice.locator('#classLabel').textContent(),t.grade+"학년 "+t.room+"반");
    assert.equal(await practice.locator('#services [aria-current=page]').getAttribute("data-page"),t.service==="concept"?"worksheet":t.service);
    if(t.service==='concept'){
      assert.equal(await practice.inputValue('#sheetGrade'),String(t.grade));
      assert.equal(await practice.inputValue('#subject'),t.subject);
      assert.ok(await practice.inputValue('#unit'));
      assert.ok(await practice.inputValue('#content'));
      assert.equal(await practice.locator('#text').count(),0);
     }else for(const k of ['subject','topic','required','anchor','text']){
     if(t[k]!==undefined)assert.equal(await practice.locator('#'+k).inputValue(),String(t[k]),id+' '+k);
    }
    if(t.service==="plan")assert.equal(await practice.locator("#chips input:checked").count(),(primary?c.table:c.expected).length);
    if(!['plan','week','concept'].includes(t.service))await practice.click('#localRun');
    await practice.waitForSelector('#resultBadge:not([hidden])',{timeout:30000});
    const txt=await practice.locator('#out').innerText();
    if(t.service==='concept')assert.equal(await practice.locator('.ws-item').count(),8);
     else if(primary||t.service!=='memo')for(const pair of c.output.stats)assert(txt.includes(pair[1]),id+' '+pair[1]);
    if(logDir&&['N03','P02','M02','R01'].includes(id))await practice.screenshot({path:path.join(logDir,id+'-app.png')});
   }finally{await practice.close()}
   console.log(id,c.school.name,"실습 화면 통과");
  }
  const offline=await context.newPage();
  await offline.setViewportSize({width:375,height:812});
  await offline.goto(pathToFileURL(path.join(place,primary?'elementary.html':'index.html')).href+"#W02");
  await offline.evaluate(()=>document.fonts.ready);
  assert.equal(await offline.locator("article:visible").getAttribute("id"),"case-W02");
  assert.equal(await offline.locator('a.run:visible').count(),0);
  for(const c of cases){
   await offline.selectOption("#pick",c.id);
   assert.equal(await offline.locator('article:visible').getAttribute('id'),'case-'+c.id);
   await offline.locator("article:visible details summary").first().click();
   await offline.locator("article:visible details summary").last().click();
   assert(await offline.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'폭 '+c.id);
  }
  console.log("모바일 25건 통과");
  assert.equal(ai,0);assert.deepEqual(problems,[]);
  console.log("자동 GPT 호출 0건 · 페이지 오류 0건");
 }finally{await br.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
