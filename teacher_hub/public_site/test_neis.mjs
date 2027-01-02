// node public_site/test_neis.mjs ../../next-period-public
import {strict as assert} from "node:assert";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const {default:app,validated}=await import(pathToFileURL(resolve(process.argv[2],"dist/server/index.js")));
// Exhaustive offline request validation. This does not make live API calls.
for(const [file,api,last] of [["elementary_schools","elsTimetable",6],["schools","misTimetable",3],["high_schools","hisTimetable",3]]){
  const {schools}=JSON.parse(readFileSync(resolve(process.argv[2],"hub/data/"+file+".json"),"utf8"));
  assert.equal(new Set(schools.map(s=>s.office)).size,17);
  for(const school of schools){
    const common={page:1,ATPT_OFCDC_SC_CODE:school.office,SD_SCHUL_CODE:school.code};
    for(const [resource,kind] of [["SchoolSchedule","AA"],["mealServiceDietInfo","MLSV"]]){
      assert.ok(validated(resource,new URLSearchParams({...common,[kind+"_FROM_YMD"]:"20261109",[kind+"_TO_YMD"]:"20261115"})),school.id);
    }
    for(let grade=1;grade<=last;grade++){
      assert.ok(validated("classInfo",new URLSearchParams({...common,GRADE:grade,AY:"2026"})),school.id);
      assert.ok(validated(api,new URLSearchParams({...common,GRADE:grade,TI_FROM_YMD:"20261109",TI_TO_YMD:"20261115"})),school.id);
    }
  }
  console.log(api,schools.length,"registered schools, all grades: request validation OK");
}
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
  await check(31,()=>Response.json(good),1,200,single);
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
  assert.equal(latest.headers.get("X-NEIS-Source"),"live");
  assert.match(latest.headers.get("Server-Timing"),/http502.*http502.*ok/);
  assert.match(latest.headers.get("Cache-Control"),/no-store/);
  console.log("NEIS retries, failure recovery, live, empty, limits, invalid responses OK");
}finally{global.fetch=original}
