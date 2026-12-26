// Start serve.py first. Local generation only, including print and image attachments.
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const path=require('node:path'),os=require('node:os'),fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const base=process.env.HUB_URL||"http://127.0.0.1:8765";
const dir=fs.mkdtempSync(path.join(os.tmpdir(),"hub-exams-"));
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 const errors=[],pdfs=[];
 try{
  const p=await browser.newPage({viewport:{width:1380,height:920},locale:"ko-KR"});
  p.on("pageerror",e=>errors.push(e.message));
  p.setDefaultTimeout(20000);
  await p.route("**/api/{exam,worksheet,run}",r=>{
   const v=r.request().postDataJSON();
   if(v.ai||v.layout||v.school||v.photo){errors.push("unexpected data");return r.abort()}
   return r.continue();
  });
  const ready=async()=>{await p.waitForSelector(".ws-paper.active,#formError:not([hidden])");assert.ok(await p.locator('.ws-paper.active').count(),await p.innerText("#formError"));await p.evaluate(()=>document.fonts.ready)};
  const local=async()=>{await p.click("#localRun");await ready()};
  const pdf=async(name,n,teacher=false)=>{
   assert.equal(await p.isEnabled("#wsPrint"),true,name);
   await p.emulateMedia({media:"print"});
   assert.equal(await p.locator(".ws-paper:visible").count(),n);
   assert.equal(await p.locator("[data-edit]:visible").count(),0);
   const bad=await p.evaluate(()=>[...document.querySelectorAll('.ws-paper,.ex-col,.ws-item')].filter(el=>el.scrollHeight-el.clientHeight>3||el.scrollWidth-el.clientWidth>3).map(el=>[el.className,el.scrollHeight,el.clientHeight]));
   assert.deepEqual(bad,[],name);
   const file=path.join(dir,name+".pdf");
   await p.pdf({path:file,preferCSSPageSize:true,printBackground:true});
   pdfs.push([file,n,teacher]);await p.emulateMedia({media:"screen"});
  };
  const open=async(level,type="exam")=>{await p.goto(base+"/?level="+level+"&page="+type);await ready()};
  await open("elementary");
  await p.selectOption("#sheetGrade","6");assert.match(await p.inputValue("#unit"),/곱셈/);
  await local();assert.ok(await p.locator(".math-frac").count()>12);
  await p.selectOption("#answerStyle","정리표");assert.equal(await p.locator(".ex-item .answer-grid").count(),1);
  await pdf("초등 수학",2);
  await p.click("#wsTeacher");await pdf("초등 수학 정답",2,true);
  await p.click("#wsStudent");await p.click('[data-edit="1"]');
  await p.fill("#ex-question","1/2 × 1/3, 3/4 ÷ 1/2, □/6, −3/5, ½, \\frac{7}{11} 및 2026/03/02");
  await p.fill("#ex-explanation","교사전용표식");
  await p.click("#applyExam");
  assert.equal(await p.locator(".ex-stem").first().locator(".math-frac").count(),8);
  assert.ok((await p.locator(".ex-stem").first().innerText()).includes("2026/03/02"));
  assert.equal(await p.locator(".math-frac").first().evaluate(el=>el.children[0].getBoundingClientRect().bottom<=el.children[1].getBoundingClientRect().top+.1),true);
  assert.ok(!(await p.innerText("#out")).includes("교사전용표식"));
  await p.click("[data-page=worksheet]");await ready();await pdf("초등 분수 덧셈",2);
  await p.click("#wsTeacher");await pdf("초등 분수 덧셈 정답",2,true);
  await p.selectOption("#sheetGrade","6");await p.fill("#unit","분수의 곱셈과 나눗셈");await p.fill("#content","분수의 곱셈, 분수의 나눗셈");
  await p.fill("#pages","4");await p.fill("#count","20");await local();
  await p.selectOption("#answerStyle","정리표");assert.equal(await p.locator(".ws-item .answer-grid").count(),20);
  await pdf("초등 분수 정리표",4);await p.selectOption("#answerStyle","밑줄");
  await pdf("초등 분수 곱셈",4);await p.click("#wsTeacher");await pdf("초등 분수 곱셈 정답",4,true);
  await p.click("[data-page=exam]");await ready();await p.click("#wsTeacher");
  assert.ok((await p.innerText("#out")).includes("교사전용표식"));
  await open("middle");
  for(const sub of ["수학","국어","과학","영어","사회"]){
   if(sub!=="수학"){await p.selectOption("#subject",sub);await local()}
   if(sub==="사회"){await p.click("#metaSummary");await p.selectOption("#examTheme","학교 시험형")}
   assert.equal(await p.locator(".ex-col").count(),4);
   assert.equal(await p.locator(".ex-options").count(),6);
   assert.equal(await p.locator(".ex-options>div").count(),30);
   assert.equal(await p.locator(".ex-write").count(),2);
   if(sub==="국어"){assert.equal(await p.locator(".ex-source").count(),8);await p.selectOption("#answerStyle","정리표")}
   if(sub==="영어")assert.ok(await p.locator(".ex-source table").count());
   if(sub==="과학")assert.ok(await p.locator(".ex-view").count());
   if(["수학","사회"].includes(sub))assert.ok(await p.locator(".ex-graph").count());
   await pdf("중등 "+sub,2);await p.click("#wsTeacher");await pdf("중등 "+sub+" 정답",2,true);
   await p.click("#wsStudent");
  }
  for(const width of [320,390,768,980,1380]){
   await p.setViewportSize({width,height:860});
   await p.click("#exZoom");
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"overflow "+width);
   await p.click("#exZoom");
  }
  await p.selectOption("#subject","미술");
  await p.fill("#unit","점과 선");await p.fill("#pages","1");await p.fill("#count","2");
  await p.fill("#choiceCount","1");await p.fill("#shortCount","1");
  await p.click("#manualExam");await ready();await p.click('[data-edit="1"]');
  await p.fill("#ex-question","<img src=x> 아래 자료에 나타난 조형 요소는?");
  await p.fill("#ex-material","자료 | 단위\n점 | 개");
  await p.locator("#ex-photo").setInputFiles(path.join(__dirname,"preview.png"));
  await p.waitForSelector("#ex-figure img");
  const options=["선","질감","색","면","점"];
  for(let j=0;j<5;j++)await p.fill("#choice"+j,options[j]);
  await p.selectOption("#ex-answer","5");await p.fill("#ex-explanation","교사전용표식");await p.click("#applyExam");
  assert.equal(await p.locator("#out .ex-photo").count(),1);
  assert.equal(await p.locator(".ex-stem img").count(),0);
  await p.click('[data-edit="2"]');await p.fill("#ex-question","가장 작은 조형 요소는?");await p.fill("#ex-answer","점");await p.click("#applyExam");
  await pdf("직접 출제",1);await p.click("#wsTeacher");await pdf("직접 출제 정답",1,true);
  await p.click("#wsStudent");await p.click('[data-edit="1"]');
  await p.fill("#ex-material","긴 지문입니다.\n".repeat(120));await p.click("#applyExam");
  assert.ok(await p.isDisabled("#wsPrint"));assert.ok(await p.isDisabled("#print"));
  assert.deepEqual(errors,[]);
  const python=process.env.HUB_PYTHON||path.resolve(__dirname,"../.venv/Scripts/python.exe");
  execFileSync(python,["-X","utf8","-c",[
   "import sys,pymupdf,json",
   "for path,count,key in json.load(sys.stdin):",
   "    with pymupdf.open(path) as doc:",
   "        assert len(doc)==count,(path,len(doc))",
   "        for page in doc:",
   "            assert abs(page.rect.width-595)<1 and abs(page.rect.height-842)<1",
   "            text=''.join(page.get_text().split())",
   "            assert ('정답·해설' in text)==key,(path,text[:60])",
   "            assert key or '교사전용표식' not in text",
   "            assert '문항수정' not in text and '시험지설정' not in text"
  ].join("\n")],{input:JSON.stringify(pdfs)});
  console.log("PASS",pdfs.length,"PDFs",dir);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
