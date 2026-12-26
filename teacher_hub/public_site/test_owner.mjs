// Test the built Worker with local identities. Only --live sends a single example to OpenAI.
import {strict as assert} from "node:assert";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const app=(await import(pathToFileURL(resolve(process.argv[2],"dist/server/index.js")))).default;
const origin="https://hub.example";
const own="owner@example.invalid";
const env={AI_OWNER_EMAIL:own,OPENAI_API_KEY:"mocked-key-not-real"};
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
const previous=global.fetch;
let calls=0;
global.fetch=async (url,opts)=>{
  assert.equal(url,"https://api.openai.com/v1/responses");
  assert.equal(opts.headers.Authorization,"Bearer "+env.OPENAI_API_KEY);
  assert.ok(!opts.body.includes(own));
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
  if(calls>1)return new Response(env.OPENAI_API_KEY,{status:403});
  const text=JSON.stringify({core:["두 점을 비교한다."],extension:"추가",caution:"확인"});
  return Response.json({status:"completed",output:[{type:"reasoning"},{type:"message",content:[{type:"output_text",text}]}]});
};
try{
  for(const [input,status] of [[request(null),401],[request("viewer@example.invalid"),403],
    [request(own,task,"https://other.example"),403],[request(own,{...task,model:"other"}),400],
    [request(own,{...task,service:"exam"}),400],[request(own,{...task,service:"__proto__"}),400]]){
    assert.equal((await app.fetch(input,env)).status,status);
  }
  assert.equal((await app.fetch(request(own),{})).status,403);
  assert.equal((await app.fetch(request(own),{AI_OWNER_EMAIL:own})).status,503);
  assert.equal(calls,0);
  const ok=await app.fetch(request(own),env);
  assert.equal(ok.status,200);
  assert.match(ok.headers.get("cache-control"),/no-store/);
  assert.deepEqual(JSON.parse((await ok.json()).text).core,["두 점을 비교한다."]);
  const failed=await app.fetch(request(own),env);
  assert.equal(failed.status,502);
  assert.ok(!(await failed.text()).includes(env.OPENAI_API_KEY));
  assert.equal(calls,2);
  console.log("Owner, signed-out, other account, input, origin and error handling passed");
}finally{global.fetch=previous}
if(process.argv.includes("--live")){
  assert.ok(process.env.OPENAI_API_KEY);
  const r=await app.fetch(request(own),{...env,OPENAI_API_KEY:process.env.OPENAI_API_KEY});
  assert.equal(r.status,200);
  const plan=JSON.parse((await r.json()).text);
  assert.equal(plan.core.length,1);
  assert.ok(plan.core[0]&&plan.caution&&plan.extension);
  console.log("Real GPT plan, one lesson, HTTP",r.status);
}
