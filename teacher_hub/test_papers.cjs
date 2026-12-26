// Run after starting serve.py. No AI request or file upload is allowed.
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const {execFileSync}=require("node:child_process");
const base=process.env.HUB_URL||"http://127.0.0.1:8765";
const dir=fs.mkdtempSync(path.join(os.tmpdir(),"hub-papers-"));
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 const errors=[];
 const p=await browser.newPage({viewport:{width:1360,height:920},locale:"ko-KR"});
 p.setDefaultTimeout(25000);
 p.on("pageerror",e=>errors.push(e.message));
 p.on("dialog",d=>d.accept());
 await p.route("**/api/**",r=>{
  if(r.request().method()==="POST"&&(/draft/.test(r.request().url())||r.request().postDataJSON().ai||r.request().postData().includes("data:image/"))){
   errors.push("unexpected post");return r.abort();
  }
  return r.continue();
 });
 const open=async page=>{
  await p.goto(base+"/?level=middle&page="+page,{waitUntil:"domcontentloaded",timeout:45000});
  if(p.viewportSize().width<=390)await p.click("#mobileTabs [data-pane=result]");
  await p.waitForSelector(".ws-paper.active");
 };
 const close=async()=>{await p.keyboard.press("Escape");await p.waitForSelector("dialog[open]",{state:"hidden"})};
 const qs=async()=>p.evaluate(()=>result.sheets.flat());
 const save=async ext=>{
  const [file]=await Promise.all([p.waitForEvent("download"),p.click("#pt"+ext)]);
  await file.saveAs(path.join(dir,"out."+ext.toLowerCase()));
 };
 try{
  await open("exam");
  await p.click(".pt-details:has(#pt-choice) summary");
  await p.selectOption("#pt-choice","4");
  await p.fill("#pt-ox","1");await p.fill("#pt-pairCount","1");
  await p.fill("#pt-pairs","예각 | 90°보다 작은 각\n직각 | 90°인 각\n둔각 | 90°보다 크고 180°보다 작은 각");
  await p.click("#localRun");
  await p.waitForFunction(()=>result?.sheets?.flat().some(q=>q.kind==="연결형"));
  const a=await qs();
  assert.equal(a[0].choices.length,4);
  assert.equal(a.filter(q=>q.kind==="OX").length,1);
  assert.ok(a.some(q=>q.kind==="연결형"&&q.answer.includes("㉢")));
  await p.click("#ptVariant");
  const b=(await qs()).reverse();
  a.forEach((q,i)=>{
   assert.equal(q.question,b[i].question);
   assert.equal(q.choices.length?q.choices[+q.answer-1]:q.answer,b[i].choices.length?b[i].choices[+b[i].answer-1]:b[i].answer);
  });
  await p.click("#ptVariant");
  assert.deepEqual(a,await qs());
  await p.click("#ptManage");
  const first="#ptRows .pt-row:first-child ";
  await p.click(first+"[data-act=clone]");
  assert.equal((await qs()).length,a.length+1);
  await p.click(first+"[data-act=remove]");
  await p.click(first+"[data-act=down]");
  assert.equal((await qs())[0].question,a[1].question);
  await p.fill(first+"[data-score]","3.5");await p.keyboard.press("Tab");
  assert.equal((await qs())[0].points,3.5);
  await p.click("#ptScore");
  assert.equal(await p.evaluate(()=>result.settings.total),100);
  await close();
  await p.click("[data-edit='1']");
  const correct=await p.inputValue("#ex-answer");
  const swap=Math.max(1,Number(correct)-1);
  const answerText=await p.inputValue("#choice"+(Number(correct)-1));
  await p.click("[data-swap='"+swap+"']");
  assert.notEqual(await p.inputValue("#ex-answer"),correct);
  assert.equal(await p.inputValue("#choice"+(+await p.inputValue("#ex-answer")-1)),answerText);
  await p.fill("#ex-question","다음 중 1/2에 해당하는 항목을 고르세요.");
  await p.fill("#ex-explanation","교사용비공개해설");
  await p.click("#editItem .pt-details summary");
  await p.fill("#ex-bars","봄 12, 여름 23, 가을 16");
  await p.click("#ex-graph");await p.click("#applyExam");
  await p.waitForSelector("dialog[open]",{state:"hidden"});
  assert.ok(!(await p.innerText("#out")).includes("교사용비공개해설"));
  await p.click("#ptExport");
  for(const ext of ["DOCX","HWPX","TXT"])await save(ext);
  await close();
  await p.click("button[data-act=answer]");
  assert.equal(await p.locator(".pt-bubble").count(),a.length);
  await p.evaluate(()=>{window.print=()=>{window.omr=document.getElementById("ptAnswerPrint").cloneNode(true)}});
  await p.click("#ptPrintAnswers");
  await p.evaluate(()=>document.body.append(window.omr));
  await p.emulateMedia({media:"print"});
  assert.equal(await p.locator(".pt-bubble:visible").count(),a.length);
  assert.equal(await p.locator(".ws-paper:visible").count(),0);
  await p.pdf({path:path.join(dir,"omr.pdf"),preferCSSPageSize:true,printBackground:true});
  await p.emulateMedia({media:"screen"});
  await p.evaluate(()=>window.omr.remove());
  await p.click("button[data-act=layout]");await p.selectOption("#ptCols","1");
  await p.click("#ptLayout button");
  assert.equal(await p.evaluate(()=>paperTools.format(0).columns),1);
  await p.click("#ptManage");
  await p.click(first+"[data-act=store]");await p.click("#ptLibrary");
  await p.click("#ptBank [data-act=add]");
  assert.equal((await qs()).length,a.length+1);
  await p.click("#ptMix");
  await p.fill("#ptMixRows","도형 | 1\n도형 | 1");
  assert.ok(await p.isDisabled("#ptMixPreview"));
  await p.fill("#ptMixRows","각 | 3 | 예각:90도보다 작은 각;직각:90도인 각;둔각:90도보다 크고 180도보다 작은 각;평각:180도인 각;맞꼭지각:두 직선이 만날 때 서로 마주 보는 두 각\n다각형 | 1 | 삼각형:세 변으로 이루어진 도형;사각형:네 변으로 이루어진 도형;오각형:다섯 변으로 이루어진 도형;육각형:여섯 변으로 이루어진 도형;칠각형:일곱 변으로 이루어진 도형");
  const before=await qs();
  await p.click("#ptMixPreview");
  await p.waitForFunction(()=>document.getElementById("ptMixApply")||document.getElementById("ptFeedback")?.innerText.includes("기존 문항을 유지"));
  assert.equal(await p.locator("#ptMixApply").count(),1,await p.innerText("#ptFeedback"));
  assert.deepEqual(await qs(),before);
  await p.click("#ptMixApply");
  assert.equal((await qs()).filter(q=>q.sourceUnit==="각").length,6);
  assert.equal((await qs()).filter(q=>q.sourceUnit==="다각형").length,2);
  assert.deepEqual((await qs()).map(q=>[q.kind,q.points]),before.map(q=>[q.kind,q.points]));
  await p.setViewportSize({width:390,height:844});
  for(const page of ["worksheet","exam"]){
   await open(page);
   const edit=p.locator(".ws-paper.active [data-edit]").first();
   const {width,height}=await edit.boundingBox();
   assert.ok(width>=44&&height>=44,[page,width,height].join(" "));
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=390));
   await edit.click();await p.waitForSelector("dialog[open]");
   await close();
  }
  assert.deepEqual(errors,[]);
  execFileSync(process.env.HUB_PYTHON||path.join(__dirname,"../.venv/Scripts/python.exe"),["-X","utf8","-c",`
from pathlib import Path
from zipfile import ZipFile
from xml.etree.ElementTree import fromstring
import sys
d=Path(sys.argv[1])
from pypdf import PdfReader
pdf=PdfReader(d/'omr.pdf')
assert len(pdf.pages)==1
marking=pdf.pages[0].extract_text().replace(' ','')
assert '답안지' in marking and '교사용비공개해설' not in marking
for ext,part,formula in [('docx','word/document.xml',b'<m:f>'),('hwpx','Contents/section0.xml',b'<hp:equation')]:
    with ZipFile(d/('out.'+ext)) as z:
        assert z.testzip() is None
        if ext=='hwpx':
            assert z.namelist()[0]=='mimetype' and z.read('mimetype')==b'application/hwp+zip'
        for key in z.namelist():
            if key.endswith(('.xml','.rels','.hpf')): fromstring(z.read(key))
            assert '교사용비공개해설'.encode() not in z.read(key)
        assert formula in z.read(part) and '다음 중'.encode() in z.read(part)
        assert any(k.endswith('.png') for k in z.namelist())
assert '교사용비공개해설' not in (d/'out.txt').read_text(encoding='utf8')
`,dir]);
  console.log("PASS question editor, A/B, score, graph, answer sheet, mobile and file packages",dir);
 }catch(e){
  console.error(e,dir,errors,await p.evaluate(()=>["formError","ptFeedback","ex-error"].map(id=>document.getElementById(id)?.innerText)));
  throw e;
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
