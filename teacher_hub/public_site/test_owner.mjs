// Public access and billing controls. Only --live sends a single example to OpenAI.
import {strict as assert} from "node:assert";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const app=(await import(pathToFileURL(resolve(process.argv[2],"dist/server/index.js")))).default;
const origin="https://hub.example";
const streamlitOrigin="https://next-period-teacher.streamlit.app";
const own="owner@example.invalid";
const env={OPENAI_API_KEY:"mocked-key-not-real"};
const task={level:"middle",service:"plan",context:{"학년":2,"과목":"수학","목표":"일차함수의 기울기를 두 점으로 구하기","후보시수":[1],"공통안 개수":1}};
function request(user,body=task,from=origin){
  const text=JSON.stringify(body);
  const headers={"Content-Type":"application/json","Content-Length":String(Buffer.byteLength(text)),Origin:from,"X-Teacher-Client":"public"};
  if(user){
    headers["oai-authenticated-user-id"]="unit-test";
    headers["oai-authenticated-user-email"]=user;
  }
  return new Request(origin+"/api/draft",{method:"POST",headers,body:text});
}
function streamlit(body=task,from=streamlitOrigin,site){
  const r=request(null,body,from);
  r.headers.set("X-Teacher-Client","streamlit");
  if(site!==undefined)r.headers.set("Sec-Fetch-Site",site);
  return r;
}
const previous=global.fetch;
let calls=0;
let mode="ok",release;
const blocked=new Promise(resolve=>{release=resolve});
global.fetch=async (url,opts)=>{
  assert.equal(url,"https://api.openai.com/v1/responses");
  assert.equal(opts.headers.Authorization,"Bearer "+env.OPENAI_API_KEY);
  assert.equal(opts.redirect,"error");
  assert.ok(!opts.body.includes("@example.invalid"));
  assert.ok(!opts.body.includes(env.OPENAI_API_KEY));
  const job=JSON.parse(opts.body);
  assert.equal(job.model,"gpt-6.3-astra");
  assert.equal(job.store,false);
  assert.equal(job.text.format.name,"plan_draft");
  assert.equal(job.text.format.strict,true);
  assert.ok(job.text.format.schema.properties.core);
  assert.equal(job.input[0].role,"system");
  assert.ok(job.input[0].content.includes("한국 중학교"));
  assert.equal(job.input[1].role,"user");
  assert.ok(job.input[1].content.includes(task.context["목표"]));
  calls++;
  if(mode==="error")return new Response(env.OPENAI_API_KEY,{status:403});
  if(mode==="busy")await blocked;
  const text=JSON.stringify({core:["두 점을 비교한다."],extension:"추가",caution:mode==="leak"?env.OPENAI_API_KEY:"확인"});
  return Response.json({status:"completed",output:[{type:"reasoning"},{type:"message",content:[{type:"output_text",text}]}]});
};
try{
  const cross=request(null),noHeader=request(null),wrongSize=request(null);
  cross.headers.set("Sec-Fetch-Site","cross-site");
  noHeader.headers.delete("X-Teacher-Client");
  wrongSize.headers.set("Content-Length","1");
  const privateTask={...task,context:{...task.context,"목표":"연락처 010-1234-5678"}};
  for(const [input,status] of [[cross,403],[noHeader,403],[wrongSize,413],
    [request(null,task,streamlitOrigin),403],[streamlit(task,origin),403],
    [streamlit(task,streamlitOrigin+".invalid"),403],[streamlit(task,streamlitOrigin+"/"),403],
    [streamlit(task,streamlitOrigin,"same-origin"),403],[streamlit(task,streamlitOrigin,"cross-site"),403],
    [streamlit({...task,model:"other"}),400],[streamlit(privateTask),400],[request(null,privateTask),400],
    [streamlit({...task,context:{...task.context,"목표":"a".repeat(128001)}}),413],
    [new Request(origin+"/api/draft"),405],
    [request(own,task,"https://other.example"),403],[request(own,{...task,model:"other"}),400],
    [request(null,{...task,context:{...task.context,system:"other"}}),400],
    [request(null,{...task,context:{...task.context,"공통안 개수":2}}),400],
    [request(own,{...task,service:"exam"}),400],[request(own,{...task,service:"__proto__"}),400]]){
    assert.equal((await app.fetch(input,env)).status,status);
  }
  assert.equal((await app.fetch(request(null),{})).status,503);
  assert.equal((await app.fetch(streamlit(),{})).status,503);
  assert.equal((await app.fetch(request(own),{AI_OWNER_EMAIL:own})).status,503);
  assert.equal(calls,0);
  for(const user of [null,own,"viewer@example.invalid","forged@example.invalid"]){
    for(const secrets of [{},env]){
      const info=await app.fetch(new Request(origin+"/api/info",{headers:request(user).headers}),secrets);
      const state=await info.json();
      assert.equal(state.ai,secrets===env?"ready":"unavailable");
      assert.ok(!JSON.stringify(state).includes(env.OPENAI_API_KEY));
    }
    const ok=await app.fetch(request(user),env);
    assert.equal(ok.status,200);
    assert.match(ok.headers.get("cache-control"),/no-store/);
    assert.deepEqual(JSON.parse((await ok.json()).text).core,["두 점을 비교한다."]);
  }
  const approved=await app.fetch(streamlit(),env);
  assert.equal(approved.status,200);
  assert.equal(approved.headers.get("Access-Control-Allow-Origin"),null);
  assert.deepEqual(JSON.parse((await approved.json()).text).core,["두 점을 비교한다."]);
  for(mode of ["error","leak"])for(const input of [request(null),streamlit()]){
    const failed=await app.fetch(input,env);
    assert.equal(failed.status,502);
    assert.ok(!(await failed.text()).includes(env.OPENAI_API_KEY));
  }
  assert.equal(calls,9);
  mode="busy";
  const pending=Array.from({length:3},()=>app.fetch(request(null),env));
  await new Promise(resolve=>setImmediate(resolve));
  try{assert.equal((await app.fetch(streamlit(),env)).status,429)}finally{release()}
  assert.ok((await Promise.all(pending)).every(r=>r.ok));
  mode="ok";
  while(calls<90)assert.equal((await app.fetch(request(null),env)).status,200);
  assert.equal((await app.fetch(request(null),env)).status,429);
  assert.equal((await app.fetch(streamlit(),env)).status,429);
  console.log("Public and Streamlit drafts, origin, schema, shared limits and redaction passed");
}finally{global.fetch=previous}
if(process.argv.includes("--live")){
  assert.ok(process.env.OPENAI_API_KEY);
  const fresh=(await import(pathToFileURL(resolve(process.argv[2],"dist/server/index.js")).href+"?live")).default;
  const r=await fresh.fetch(request(null),{OPENAI_API_KEY:process.env.OPENAI_API_KEY});
  assert.equal(r.status,200);
  const plan=JSON.parse((await r.json()).text);
  assert.equal(plan.core.length,1);
  assert.ok(plan.core[0]&&plan.caution&&plan.extension);
  console.log("Real GPT plan, one lesson, HTTP",r.status);
}
