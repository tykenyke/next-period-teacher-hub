// SQLite runs the same schema and prepared statements as the live mailbox.
import {DatabaseSync} from "node:sqlite";
import {readFileSync} from "node:fs";
import {strict as assert} from "node:assert";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const dist=resolve(process.argv[2],"dist");
const app=(await import(pathToFileURL(dist+"/server/index.js"))).default;
const sqlite=new DatabaseSync(":memory:");
sqlite.exec(readFileSync(dist+"/drizzle/0000_neis_live.sql","utf8"));
class Statement{
  constructor(sql){this.sql=sqlite.prepare(sql);this.args=[]}
  bind(...args){this.args=args;return this}
  first(){return this.sql.get(...this.args)}
  run(){return {meta:this.sql.run(...this.args)}}
  all(){return {results:this.sql.all(...this.args)}}
}
const env={DB:{prepare:sql=>new Statement(sql),batch:list=>list.map(s=>s.run())},
           NEIS_API_KEY:"dummy-secret",NEIS_LINK_TOKEN:"dummy-agent"};
const root="https://hub.example/api/";
const post=(body,key=env.NEIS_LINK_TOKEN)=>app.fetch(new Request(root+"school-link",{
  method:"POST",headers:{Authorization:"Bearer "+key},body:JSON.stringify(body)}),env);
const query=()=>app.fetch(new Request(root+"neis/classInfo?ATPT_OFCDC_SC_CODE=C10&SD_SCHUL_CODE=7171010&AY=2026&GRADE=2&page=1"),env);
const original=global.fetch;
let calls=0;
global.fetch=async()=>{calls++;return Response.json({RESULT:{CODE:"INFO-200"}})};
try{
  assert.equal((await post({op:"poll"},"wrong")).status,403);
  assert.deepEqual(await (await query()).json(),{rows:[],total:0});
  assert.equal(calls,1);
  const seen=new Set();
  for(const value of ["1","2"]){
    const poll=post({op:"poll"});
    await new Promise(resolve=>setImmediate(resolve));
    assert.ok(sqlite.prepare("SELECT 1 FROM neis_live WHERE id='online'").get());
    const response=query();
    const {jobs}=await (await poll).json();
    assert.equal(jobs.length,1);
    const {id,name,params}=jobs[0];
    assert.equal(name,"classInfo");
    assert.equal(params.KEY,undefined);
    assert.ok(!seen.has(id));seen.add(id);
    const data={op:"reply",id,result:{total:1,rows:[{CLASS_NM:value,private:"omit"}]}};
    assert.deepEqual(await (await post(data)).json(),{accepted:true});
    assert.deepEqual(await (await post(data)).json(),{accepted:false});
    const r=await response;
    assert.match(r.headers.get("Server-Timing"),/^link/);
    assert.deepEqual(await r.json(),{total:1,rows:[{CLASS_NM:value}]});
    assert.equal(sqlite.prepare("SELECT count(*) n FROM neis_live WHERE job IS NOT NULL").get().n,0);
  }
  assert.equal(calls,1);
  console.log("Live connector authentication, fresh replies, cleanup, offline direct query OK");
}finally{global.fetch=original;sqlite.close()}
