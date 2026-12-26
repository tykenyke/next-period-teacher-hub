// Exercise both school levels without sending test prompts to OpenAI.
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const fs=require("node:fs"),os=require("node:os"),path=require("node:path");
const {execFileSync}=require("node:child_process");
const base=process.env.HUB_URL||"http://127.0.0.1:8765";
const folder=fs.mkdtempSync(path.join(os.tmpdir(),"hub-sheets-"));
(async()=>{
 const br=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 const errors=[],files=[];
 try{
  const p=await br.newPage({viewport:{width:1330,height:980},locale:"ko-KR"});
  p.setDefaultTimeout(20000);
  p.on("pageerror",e=>errors.push(e.message));
  let ai=0;
  await p.route("**/api/worksheet",route=>{
   const data=route.request().postDataJSON();
   if(!data.ai)return route.continue();
   ai++;
   assert.equal(data.unit,"물의 상태 변화");
   assert.deepEqual(Object.keys(data).sort(),["academic_year","ai","allow_advanced","content","count","difficulty","grade","level","pages","semester","subject",...(data.difficulty==="혼합"?["tier_plan"]:[]),"unit"]);
   return route.fulfill({json:{ai:"ok",settings:data,sheets:[[{number:1,question:"물이 수증기로 변하는 현상은?",answer:"증발",explanation:"액체에서 기체로 변합니다."}]]}});
  });
  const visible=()=>p.waitForSelector(".ws-paper.active");
  async function pdf(name,count,expected,forbidden){
   await p.evaluate(()=>document.fonts.ready);
   await p.emulateMedia({media:"print"});
   assert.equal(await p.locator(".ws-paper:visible").count(),count);
   const bad=await p.evaluate(()=>[...document.querySelectorAll(".ws-item,.ws-paper,.ws-items")].filter(el=>el.scrollHeight>el.clientHeight+3).map(el=>[el.className,el.scrollHeight,el.clientHeight]));
   assert.deepEqual(bad,[],name);
   const file=path.join(folder,name+".pdf");
   await p.pdf({path:file,preferCSSPageSize:true,printBackground:true});
   await p.emulateMedia({media:"screen"});
   files.push([file,count,expected,forbidden]);
  }
  const contains=async(sel,t)=>assert.ok((await p.innerText(sel)).includes(t),t);
  for(const [level,max] of [["middle",3],["elementary",6]]){
   await p.goto(base+"/?level="+level+"&page=worksheet");
   await visible();
   assert.equal(await p.locator("#sheetGrade option").count(),max);
   assert.equal(await p.locator(".ws-item").count(),8);
   assert.equal(await p.locator("#anchor,#text").count(),0);
   await pdf(level,2,"학생용 학습지","교사용 정답");
   await p.click("#wsTeacher");
   await pdf(level+"-key",2,"교사용 정답","학생용 학습지");
   await p.click("#wsStudent");
   for(const width of [320,375,430,768,900,1100,1280]){
    await p.setViewportSize({width,height:950});
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"overflow "+width);
   }
  }
  const contextLabel=await p.innerText("#classLabel");
  await p.selectOption("#sheetGrade","6");
  await p.fill("#subject","과학");await p.fill("#unit","물의 상태 변화");
  await p.fill("#content","증발: 물이 수증기로 변하는 현상\n응결");
  await p.locator(".ws-level label").filter({hasText:"기초"}).click();
  await p.fill("#pages","1");await p.fill("#count","10");await p.click("#localRun");
  await visible();assert.equal(await p.locator(".ws-item").count(),10);assert.ok(await p.isEnabled("#print"));
  await p.fill("#pages","3");await p.click("#localRun");await visible();
  assert.equal(await p.innerText("#classLabel"),contextLabel);
  await contains(".ws-paper.active","6학년");await contains(".ws-paper.active","수증기");
  assert.deepEqual(await p.locator(".ws-items").evaluateAll(nodes=>nodes.map(node=>node.childElementCount)),[4,3,3]);
  await p.click("#wsNext");await contains("#wsPosition","2 / 3");
  await p.click('[data-edit="5"]');
  await p.fill("#ws-question","물방울이 맺히는 현상을 설명하세요.");
  await p.fill("#ws-answer","교사용정답확인");await p.fill("#ws-explanation","교사용해설확인");
  await p.click("#editItem .primary");await contains(".ws-paper.active","물방울");
  const saved=await Promise.all([p.waitForEvent("download"),p.click("#download")]);
  const text=fs.readFileSync(await saved[0].path(),"utf8");
  assert.ok(text.includes("물방울")&&text.includes("10.")&&!text.includes("교사용정답확인"));
  await pdf("student",3,"물방울","교사용정답확인");
  await p.click("#wsTeacher");await contains(".ws-paper.active","교사용정답확인");
  await pdf("key",3,"교사용정답확인","물방울이 맺히는 현상을 설명하세요.");
  await p.click("[data-page=plan]");await p.click("[data-page=worksheet]");await visible();
  await p.click("#wsNext");await contains(".ws-paper.active","물방울");
  await p.click("#switchLevel");await p.click("#chooseMiddle");
  await p.click("[data-page=worksheet]");await visible();await contains(".ws-paper.active","일차함수");
  await p.click("#switchLevel");await p.click("#chooseElementary");await p.click("[data-page=worksheet]");await visible();
  await p.click("#wsNext");await contains(".ws-paper.active","물방울");
  assert.equal(ai,0);
  await p.fill("#pages","1");await p.fill("#count","1");await p.fill("#content","증발");
  if(await p.isEnabled("#aiRun")){
   await p.click("#aiRun");await p.click("#confirmAI");await visible();await contains("#resultBadge","AI 초안");
   await contains("#out","수증기로 변하는 현상");assert.equal(ai,1);
  }
  await p.click("#reset");await visible();
  await p.fill("#pages","10");await p.fill("#count","40");await p.click("#localRun");await visible();
  await pdf("max",10,"40문제","정답·해설");
  await p.fill("#unit","긴단원".repeat(20));await p.fill("#subject","과학".repeat(12));
  await p.fill("#content","잎:빛을 받아 양분을 만드는 부분\n뿌리:흙에서 물을 흡수하는 부분\n줄기:뿌리에서 잎으로 물이 이동하는 통로\n꽃:식물의 생식 기관\n열매:씨를 보호하는 부분\n씨:싹이 트는 부분");await p.selectOption("#sheetGrade","1");
  await p.fill("#pages","1");await p.fill("#count","6");await p.click("#localRun");await visible();
  for(let n=1;n<=6;n++){
   await p.click('[data-edit="'+n+'"]');
   await p.fill("#ws-question","질문".repeat(79)+n);await p.fill("#ws-answer","예시".repeat(45));await p.fill("#ws-explanation","해설".repeat(65));await p.click("#editItem .primary");
  }
  await pdf("dense",1,"질문질문","해설해설");
  await p.click("#wsTeacher");await pdf("dense-key",1,"해설해설","질문질문");
  assert.deepEqual(errors,[]);
  const python=process.env.HUB_PYTHON||path.resolve(__dirname,"../.venv/Scripts/python.exe");
  const out=execFileSync(python,["-X","utf8","-c",String.raw`
import sys,json,pymupdf,re
for filename,count,required,banned in json.load(sys.stdin):
    with pymupdf.open(filename) as pdf:
        assert len(pdf)==count,(filename,len(pdf),count)
        assert all(abs(p.rect.width-595)<1 and abs(p.rect.height-842)<1 for p in pdf)
        compact=lambda s:re.sub(r"\s+","",s)
        text=compact("".join(page.get_text() for page in pdf))
        assert compact(required) in text and compact(banned) not in text,(filename,text[-200:])
        assert all(f"{i+1}/{count}" in compact(p.get_text()) for i,p in enumerate(pdf))
        assert "수정" not in text and "학습지설정" not in text
        if count==2:
            for page in pdf:
                lines=[b[1] for b in page.get_text("blocks") if re.match(r"^0[1-8]\b",b[4])]
                assert len(lines)==4 and lines[-1]-lines[0]>350,lines
print("A4 and answer separation OK")
`],{input:JSON.stringify(files),encoding:"utf8"});
  console.log("PASS",files.length,"PDF files",out,folder);
 }finally{await br.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
