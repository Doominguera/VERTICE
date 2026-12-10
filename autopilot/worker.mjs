export const DAILY_LIMIT=5;
export function phase(date) {
 const local=new Date(date.getTime()-10800000), day=local.toISOString().slice(0,10), m=local.getUTCHours()*60+local.getUTCMinutes();
 for(let i=0;i<5;i++){const start=i*250;if(m>=start&&m<start+240)return {day,cycle:i+1,phase:"active"};if(i<4&&m>=start+240&&m<start+250)return {day,cycle:i+1,phase:"pause"};}
 return {day,cycle:0,phase:"idle"};
}
export async function pulse(env,date=new Date(),test=false){
 const s=phase(date), now=date.toISOString();
 if((!test&&env.AUTOPILOT_ENABLED!=="true")||env.AUTOPILOT_FREE_TIER_CONFIRMED!=="true")return {state:"disabled"};
 if(s.phase!=="active"&&!test)return s;
 if(test&&s.cycle===0)s.cycle=1;
 const slot=Math.floor(date.getTime()/300000), key=s.day+":"+slot;
 const claim=await env.DB.prepare("INSERT OR IGNORE INTO audit(id,day,cycle,stamp,state) SELECT ?,?,?,?,'claimed' WHERE (SELECT count(*) FROM audit WHERE day=?)<"+DAILY_LIMIT+" AND NOT EXISTS(SELECT 1 FROM audit WHERE day=? AND cycle=?) AND NOT EXISTS(SELECT 1 FROM audit WHERE day=? AND state IN ('quota','failed','claimed'))").bind(key,s.day,s.cycle,now,s.day,s.day,s.cycle,s.day).run();
 if(!claim.meta.changes)return {state:"limited",...s};
 try{
 const model=env.AUTOPILOT_MODEL||"gemini-3.1-flash-lite", start=Date.now();
 if(!env.GEMINI_API_KEY)throw Error("missing key");
 let r; for(let attempt=0;attempt<2;attempt++){try{r=await fetch("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",{method:"POST",headers:{"x-goog-api-key":env.GEMINI_API_KEY,"Content-Type":"application/json"},body:JSON.stringify({contents:[{parts:[{text:"Return exactly INVENTORY to request an update to the operational inventory."}]}],generationConfig:{maxOutputTokens:32}}),signal:AbortSignal.timeout(20000)});if(r.status<500||attempt===1)break;}catch(e){if(attempt===1)throw e;} await new Promise(resolve=>setTimeout(resolve,1000*2**attempt));}
 if(!r.ok){await env.DB.prepare("UPDATE audit SET state=?,detail=? WHERE id=?").bind(r.status===429?"quota":"failed",JSON.stringify({http:r.status,model}),key).run();return {state:"failed",http:r.status};}
 const j=await r.json(), answer=j.candidates?.[0]?.content?.parts?.[0]?.text?.trim();
 if(answer!=="INVENTORY")throw Error("invalid task");
 const detail=JSON.stringify({model,http:r.status,latency:Date.now()-start,answer,usage:j.usageMetadata});
 await env.DB.batch([env.DB.prepare("INSERT INTO inventory(id,stamp,cycle) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET stamp=excluded.stamp,cycle=excluded.cycle").bind("latest",now,s.cycle),env.DB.prepare("UPDATE audit SET state='done',detail=? WHERE id=?").bind(detail,key)]);
 return {state:"done",...s};
 }catch(e){await env.DB.prepare("UPDATE audit SET state='failed',detail=? WHERE id=?").bind("execution failure",key).run();return {state:"failed"};}
}
export class AutopilotState {
 constructor(ctx,env){
  this.ctx=ctx;this.env=env;
  const sql=ctx.storage.sql;
  sql.exec("CREATE TABLE IF NOT EXISTS audit(id TEXT PRIMARY KEY,day TEXT NOT NULL,cycle INTEGER NOT NULL,stamp TEXT NOT NULL,state TEXT NOT NULL,detail TEXT)");
  sql.exec("CREATE TABLE IF NOT EXISTS inventory(id TEXT PRIMARY KEY,stamp TEXT NOT NULL,cycle INTEGER NOT NULL)");
  const prepare=(query)=>({bind:(...args)=>({query,args,run:async()=>{const cur=sql.exec(query,...args);return {meta:{changes:cur.rowsWritten}}}}),all:async()=>({results:sql.exec(query).toArray()})});
  this.db={prepare,batch:async(items)=>ctx.storage.transactionSync(()=>items.map(item=>sql.exec(item.query,...item.args).rowsWritten))};
 }
 async fetch(req){
  const url=new URL(req.url);
  if(url.pathname==="/pulse"){
   const body=await req.json();
   return Response.json(await pulse({...this.env,...body.config,DB:this.db},new Date(body.date),body.test));
  }
  const config=await req.json();
  const rows=await this.db.prepare("SELECT * FROM audit ORDER BY stamp DESC LIMIT 10").all();
  return Response.json({AUTOPILOT_ENABLED:config.AUTOPILOT_ENABLED==="true",daily_limit:DAILY_LIMIT,cron:"*/5 * * * *",storage:"Durable Object SQLite",model:config.AUTOPILOT_MODEL,...phase(new Date()),audit:rows.results});
 }
}
function state(env){return env.STATE.get(env.STATE.idFromName("singleton"))}
function config(env){return {AUTOPILOT_ENABLED:env.AUTOPILOT_ENABLED,AUTOPILOT_FREE_TIER_CONFIRMED:env.AUTOPILOT_FREE_TIER_CONFIRMED,AUTOPILOT_MODEL:env.AUTOPILOT_MODEL}}
function remotePulse(env,date,test=false){return state(env).fetch("https://internal/pulse",{method:"POST",body:JSON.stringify({date:date.toISOString(),test,config:config(env)})})}
export default {scheduled(event,env,ctx){ctx.waitUntil(remotePulse(env,new Date(event.scheduledTime)));},async fetch(req,env){const path=new URL(req.url).pathname;if(!["/status","/pulse-test"].includes(path))return new Response("Not found",{status:404});if(!env.STATUS_TOKEN||req.headers.get("Authorization")!=="Bearer "+env.STATUS_TOKEN)return new Response("Unauthorized",{status:401});if(path==="/pulse-test"){if(req.method!=="POST")return new Response("Method not allowed",{status:405});return remotePulse(env,new Date(),true);}return state(env).fetch("https://internal/status",{method:"POST",body:JSON.stringify(config(env))});}};
