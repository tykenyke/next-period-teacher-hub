// A single-use mailbox for live NEIS requests. Neither workers nor clients
// can provide an upstream URL. No response is reusable by a later query.
const waitMs=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const MAX_AGE=20000;

async function liveLink(request,env){
  const db=env.DB;
  if(request.method!=="POST"||!db||!env.NEIS_LINK_TOKEN||
      request.headers.get("Authorization")!=="Bearer "+env.NEIS_LINK_TOKEN)return failure("denied",403);
  if(Number(request.headers.get("Content-Length"))>1800000)return failure("size",413);
  const body=await request.json();
  if(body.op==="poll"){
    const start=Date.now();
    await db.batch([
      db.prepare("DELETE FROM neis_live WHERE created < ?").bind(start-MAX_AGE),
      db.prepare("INSERT OR REPLACE INTO neis_live(id,created) VALUES('online',?)").bind(start)
    ]);
    for(let n=0;n<15;n++){
      const pending=await db.prepare(
        "SELECT id FROM neis_live WHERE taken=0 AND job IS NOT NULL AND created>=? LIMIT 1"
      ).bind(Date.now()-MAX_AGE).first();
      if(pending){
        const claimed=await db.prepare(
          "UPDATE neis_live SET taken=1 WHERE id IN (SELECT id FROM neis_live WHERE taken=0 AND job IS NOT NULL AND created>=? ORDER BY created LIMIT 8) RETURNING id,job"
        ).bind(Date.now()-MAX_AGE).all();
        if(claimed.results.length)return json({jobs:claimed.results.map(({id,job})=>({id,...JSON.parse(job)}))});
      }
      if(Date.now()-start>12000)break;
      await waitMs(750);
    }
    return json({jobs:[]});
  }
  if(body.op!=="reply"||!/^[-a-f0-9]{36}$/.test(body.id)||!body.result)return failure("query",400);
  const encoded=JSON.stringify(body.result);
  if(encoded.length>1500000||encoded.includes(env.NEIS_API_KEY)||encoded.includes(env.NEIS_LINK_TOKEN))return failure("invalid",400);
  const result=await db.prepare(
    "UPDATE neis_live SET reply=? WHERE id=? AND taken=1 AND reply IS NULL AND created>=?"
  ).bind(encoded,body.id,Date.now()-MAX_AGE).run();
  return json({accepted:result.meta.changes===1});
}

async function viaLink(db,name,params){
  const id=crypto.randomUUID(), start=Date.now();
  const job=JSON.stringify({name,params:Object.fromEntries(params)});
  const added=await db.prepare(
    "INSERT INTO neis_live(id,created,job) SELECT ?,?,? WHERE EXISTS (SELECT 1 FROM neis_live WHERE id='online' AND created>=?) AND (SELECT count(*) FROM neis_live WHERE created>=?)<60"
  ).bind(id,start,job,start-MAX_AGE,start-MAX_AGE).run();
  if(added.meta.changes!==1)return null;
  try{
    for(let n=0;n<20&&Date.now()-start<8200;n++){
      await waitMs(n<6?240:450);
      const row=await db.prepare("SELECT reply FROM neis_live WHERE id=?").bind(id).first();
      if(!row)break;
      if(row.reply)return JSON.parse(row.reply);
    }
    return null;
  }finally{
    await db.prepare("DELETE FROM neis_live WHERE id=?").bind(id).run();
  }
}
