import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {AutopilotState,PROPOSAL_SCHEMA,verifyBridge,validEdits} from './worker.mjs';
const db=new DatabaseSync(':memory:');
const sql={exec(q,...args){const st=db.prepare(q);if(/^\s*(SELECT|PRAGMA)/i.test(q))return {toArray:()=>st.all(...args)};return {rowsWritten:Number(st.run(...args).changes)}}};
const ctx={storage:{sql,transactionSync:f=>f()}};
db.exec(PROPOSAL_SCHEMA.replace(',edits TEXT','').replace(',priority INTEGER NOT NULL DEFAULT 2,github_ref TEXT,updated_at TEXT',''));
const state=new AutopilotState(ctx,{});
for(const id of ['2026-12-09:5989545','2026-12-09:5989546'])db.prepare("INSERT INTO audit VALUES (?, '2026-12-09',1,'now','done',NULL)").run(id);
db.exec("INSERT INTO proposals(proposal_id,created_at,day,cycle,area,target_files,problem,proposed_change,validation_criteria,risk_level) VALUES('p','now','day',1,'ui','[]','problem','change','test','low')");
const call=(path,body)=>state.fetch(new Request('https://internal'+path,{method:'POST',body:JSON.stringify(body)}));
assert.equal((await (await call('/proposals',{status:'proposed'})).json()).proposals[0].priority,2);
assert.equal((await call('/proposals/feedback',{proposal_id:'p',status:'applied',github_ref:'https://github.com/Doominguera/VERTICE/pull/1',validation_log:'Merge SHA: '+'a'.repeat(40)})).status,409);
assert.equal((await call('/proposals/feedback',{proposal_id:'p',status:'in_validation',github_ref:'https://github.com/Doominguera/VERTICE/issues/1',validation_log:'test'})).status,200);
assert.equal((await (await call('/proposals',{status:'proposed'})).json()).proposals.length,0);
assert.equal(db.prepare('SELECT count(*) n FROM audit').get().n,2);
assert.equal(await verifyBridge('invalid'),false);
console.log('PASS: additive migration, historical audit, filtered proposals, feedback transition and invalid OIDC rejection');

assert.ok(db.prepare('PRAGMA table_info(proposals)').all().some(c=>c.name==='edits'));
for(const path of ['.github/a.js','autopilot/a.js','src/../a.js','src/secret.js'])assert.equal(validEdits([{path,before:'a',after:'b'}]),false);
assert.equal(validEdits([{path:'index.html',before:'a',after:'b'.repeat(17000)}]),false);
assert.equal(validEdits([{path:'index.html',before:'a',after:'b'}]),true);
console.log('PASS: additive edits migration and declarative replacement allowlist');

const pair=await crypto.subtle.generateKey({name:'RSASSA-PKCS1-v1_5',modulusLength:2048,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['sign','verify']);
const jwk={...await crypto.subtle.exportKey('jwk',pair.publicKey),kid:'test'};
const now=Date.now(),sec=Math.floor(now/1000),wf='Doominguera/VERTICE/.github/workflows/autopilot-codev-validator.yml@refs/heads/main';
const claims={iss:'https://token.actions.githubusercontent.com',aud:'vertice-codev',repository:'Doominguera/VERTICE',repository_id:'1490530289',ref:'refs/heads/main',workflow_ref:wf,job_workflow_ref:wf,event_name:'workflow_run',iat:sec,nbf:sec-1,exp:sec+300};
const enc=o=>Buffer.from(JSON.stringify(o)).toString('base64url');
async function jwt(c){const s=enc({alg:'RS256',kid:'test'})+'.'+enc(c);return s+'.'+Buffer.from(await crypto.subtle.sign('RSASSA-PKCS1-v1_5',pair.privateKey,new TextEncoder().encode(s))).toString('base64url')}
const originalFetch=globalThis.fetch;
try{globalThis.fetch=async url=>{assert.equal(url,'https://token.actions.githubusercontent.com/.well-known/jwks');return Response.json({keys:[jwk]})};const good=await jwt(claims);assert.equal(await verifyBridge(good,now),true);assert.equal(await verifyBridge(await jwt({...claims,aud:'wrong'}),now),false);assert.equal(await verifyBridge(await jwt({...claims,exp:sec-1}),now),false);const parts=good.split('.');parts[2]=(parts[2][0]==='A'?'B':'A')+parts[2].slice(1);assert.equal(await verifyBridge(parts.join('.'),now),false)}finally{globalThis.fetch=originalFetch}
console.log('PASS: real RS256 signature, wrong audience, expired and tampered JWT rejection');

const {loadBridgeKeys}=await import('./worker.mjs');
try{
 globalThis.fetch=async u=>u.endsWith('/jwks')?new Response(null,{status:302,headers:{Location:'/keys'}}):Response.json({keys:[jwk]});
 assert.equal((await loadBridgeKeys())[0].kid,'test');
 globalThis.fetch=async()=>new Response(null,{status:302,headers:{Location:'https://example.org/keys'}});
 await assert.rejects(loadBridgeKeys(),/jwks_redirect_rejected/);
 globalThis.fetch=async u=>u.endsWith('/jwks')?new Response('',{status:404}):u.endsWith('openid-configuration')?Response.json({jwks_uri:'https://token.actions.githubusercontent.com/keys'}):Response.json({keys:[jwk]});
 assert.equal((await loadBridgeKeys())[0].kid,'test');
}finally{globalThis.fetch=originalFetch}
console.log('PASS: JWKS same-origin redirect, external rejection and discovery fallback');

const pr='https://github.com/Doominguera/VERTICE/pull/1';
const fb=(status,github_ref=pr,validation_log='test',proposal_id='p')=>call('/proposals/feedback',{proposal_id,status,github_ref,validation_log});
assert.equal((await fb('validated','https://example.org/pull/1')).status,400);
assert.equal((await fb('validated')).status,200);
assert.equal((await fb('rejected')).status,409);
assert.equal((await fb('applied')).status,400);
assert.equal((await fb('applied',pr,'Merge SHA: '+'a'.repeat(40))).status,200);
assert.equal((await fb('in_validation')).status,409);
db.exec("INSERT INTO proposals(proposal_id,created_at,day,cycle,area,target_files,problem,proposed_change,validation_criteria,risk_level) VALUES('q','now','day',1,'ui','[]','other','change','test','low')");
assert.equal((await fb('rejected',pr,'failed','q')).status,200);
assert.equal((await fb('validated',pr,'test','q')).status,409);
console.log('PASS: feedback validated applied rejected and invalid references/transitions');

const {normalizeEdits,checkHealth,domExcerpt,validProposal}=await import('./worker.mjs');
const edit={path:'index.html',before:'<nav>',after:'<nav aria-label="Main">'};
const spec={area:'ui',problem:'p',proposed_change:'c',validation_criteria:'v',risk_level:'low',priority:1,target_files:['index.html']};
let a={proposal:{...spec},edits:[edit]};assert.equal(normalizeEdits(a),'root');assert.deepEqual(a.proposal.edits,[edit]);assert.ok(validProposal(a.proposal));
for(const edits of [[{...edit,path:'.github/a.js'}],[{...edit,after:'x'.repeat(17000)}],Array(6).fill(edit)]){a={proposal:{...spec},edits};assert.equal(normalizeEdits(a),'edits_discarded_invalid');assert.ok(validProposal(a.proposal));assert.equal(a.proposal.edits,undefined);}
a={proposal:{...spec,edits:[edit]},edits:[]};assert.equal(normalizeEdits(a),'nested');assert.deepEqual(a.proposal.edits,[edit]);
a={proposal:{...spec,edits:null},edits:[edit]};assert.equal(normalizeEdits(a),'edits_discarded_invalid');assert.ok(validProposal(a.proposal));
console.log('PASS: root edits normalization, invalid edits preserve proposal, nested precedence');
try{
 globalThis.fetch=async()=>new Response('<nav>VÉRTICE</nav>');assert.equal((await checkHealth()).health.content_ok,true);
 globalThis.fetch=async u=>u.endsWith('/')?new Response(null,{status:302,headers:{Location:'/home'}}):new Response('VÉRTICE');assert.equal((await checkHealth()).health.content_ok,true);
 globalThis.fetch=async()=>new Response(null,{status:302,headers:{Location:'https://example.org/'}});assert.equal((await checkHealth()).health.error,'health_redirect_rejected');
 globalThis.fetch=async()=>{throw new TypeError('private detail')};assert.equal((await checkHealth()).health.error,'health_fetch_failed:TypeError');
 globalThis.fetch=async()=>new Response('',{status:503});assert.equal((await checkHealth()).health.error,'health_http_failed:503');
 assert.equal(domExcerpt('<nav class="x">VÉRTICE</nav>'),'<nav class="x">');
}finally{globalThis.fetch=originalFetch}
console.log('PASS: health success, same-origin redirect, external rejection, safe errors and literal DOM excerpt');

assert.equal(domExcerpt('<nav>one</nav><nav>two</nav><button id="unique">x</button>'),'<button id="unique">');
console.log('PASS: DOM excerpt excludes nonunique tags');
