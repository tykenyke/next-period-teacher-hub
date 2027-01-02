// node public_site/test_neis.mjs ../../next-period-public
import {strict as assert} from "node:assert";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const app=(await import(pathToFileURL(resolve(process.argv[2],"dist/server/index.js")))).default;
const env={NEIS_API_KEY:"dummy-private-value"};
const original=global.fetch;
const good={SchoolSchedule:[{head:[{list_total_count:1}]},{row:[{EVENT_NM:"신정",extra:"omit"}]}]};
let scenario, calls=0;
global.fetch=async (url,options)=>{
  assert.equal(new URL(url).searchParams.get("KEY"),env.NEIS_API_KEY);
  assert.equal(options.redirect,"error");
  return scenario(++calls);
};
async function check(day,fn,count,status,expected){
  scenario=fn;calls=0;
  const req=new Request("https://hub.example/api/neis/SchoolSchedule?ATPT_OFCDC_SC_CODE=B10&SD_SCHUL_CODE=7132117&AA_FROM_YMD=20270101&AA_TO_YMD=202701"+day+"&page=1");
  const r=await app.fetch(req,env);
  assert.equal(calls,count);
  assert.equal(r.status,status);
  assert.deepEqual(await r.json(),expected);
  if(status!==200)assert.match(r.headers.get("cache-control"),/no-store/);
}
try{
  const single={total:1,rows:[{EVENT_NM:"신정"}]};
  await check(31,i=>{
    if(i===1)throw new Error(env.NEIS_API_KEY);
    if(i===2)return new Response("unavailable",{status:503});
    return Response.json(good);
  },3,200,single);
  await check(31,null,0,200,single);
  await check(30,()=>new Response("down",{status:502}),3,502,{error:"upstream"});
  await check(30,()=>Response.json(good),1,200,single);
  await check(29,()=>Response.json({RESULT:{CODE:"INFO-200"}}),1,200,{total:0,rows:[]});
  await check(28,()=>Response.json({RESULT:{CODE:"ERROR-335"}}),1,429,{error:"busy"});
  await check(27,()=>new Response("",{status:429}),1,429,{error:"busy"});
  await check(26,()=>Response.json({RESULT:{CODE:"ERROR-290"}}),1,502,{error:"api"});
  await check(25,()=>Response.json({}),1,502,{error:"format"});
  const lesson={ALL_TI_YMD:"20270104",CLASS_NM:"3",ITRT_CNTNT:"수학"};
  const timetable=new Request("https://hub.example/api/neis/elsTimetable?ATPT_OFCDC_SC_CODE=B10&SD_SCHUL_CODE=7132117&GRADE=6&TI_FROM_YMD=20270101&TI_TO_YMD=20270115&page=1");
  calls=0;
  scenario=i=>i<3?new Response("temporary",{status:502}):Response.json({
    elsTimetable:[{head:[{list_total_count:1}]},{row:[lesson]}]
  });
  const latest=await app.fetch(timetable,env);
  assert.equal(calls,3);
  assert.equal(latest.status,200);
  assert.deepEqual(await latest.json(),{total:1,rows:[lesson]});
  console.log("NEIS retries, failure recovery, caching, empty, limits, invalid responses OK");
}finally{global.fetch=original}
