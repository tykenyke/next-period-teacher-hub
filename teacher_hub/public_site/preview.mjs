// Serve the same Worker and assets locally, with no access to unrelated files.
import {createServer} from "node:http";
import {readFileSync} from "node:fs";
import {extname, resolve, sep} from "node:path";
import {pathToFileURL} from "node:url";
const root=resolve(process.argv[2],"dist");
const entry=pathToFileURL(root+"/server/index.js").href;
const host="http://127.0.0.1:8796";
const types={".js":"text/javascript",".css":"text/css",".html":"text/html; charset=utf-8",".wasm":"application/wasm",
  ".woff2":"font/woff2",".svg":"image/svg+xml",".json":"application/json"};
const env={NEIS_API_KEY:process.env.NEIS_API_KEY,ASSETS:{fetch(req){
  const path=resolve(root,"client","."+new URL(req.url).pathname);
  if(path.startsWith(resolve(root,"client")+sep)){
    try{return new Response(readFileSync(path),{headers:{"Content-Type":types[extname(path)]||"application/octet-stream"}})}catch{}
  }
  return new Response(null,{status:404});
}}};
createServer(async(req,res)=>{
  try{
    const worker=(await import(entry)).default;
    const options={method:req.method,headers:req.headers};
    if(req.method==="POST"){options.body=req;options.duplex="half"}
    const r=await worker.fetch(new Request(host+req.url,options),env);
    res.writeHead(r.status,Object.fromEntries(r.headers));
    res.end(Buffer.from(await r.arrayBuffer()));
  }catch{res.writeHead(500);res.end()}
}).listen(8796,"127.0.0.1",()=>console.log(host));
