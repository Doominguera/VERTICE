import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const html=readFileSync('index.html','utf8');
assert.match(html,/^<!doctype html>/i);assert.match(html,/<\/html>\s*$/i);
const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]);assert.equal(new Set(ids).size,ids.length);
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const nodes=Object.fromEntries(ids.map(id=>[id,{hidden:id!=='home',value:'',textContent:'',showModal(){this.open=true},reset(){this.resetCalled=true}}]));
const buttons=[...html.matchAll(/data-page="([^"]+)"/g)].map(x=>({dataset:{page:x[1]}}));
const context=vm.createContext({document:{getElementById:id=>nodes[id],querySelectorAll:()=>buttons},FormData:class{constructor(target){return Object.entries(target.fields)}}});
new vm.Script(script).runInContext(context,{timeout:1000});
for(const b of buttons){b.onclick();for(const p of ['home','members','admin'])assert.equal(nodes[p].hidden,p!==b.dataset.page)}
console.log('PASS: HTML integrity, embedded JS syntax and navigation');
nodes.oferta.onclick();assert.equal(nodes.checkout.open,true);assert.match(html,/<form method="dialog"><button>Fechar<\/button>/);assert.match(html,/Nenhum pagamento será solicitado/);
console.log('PASS: checkout opening and native dialog close contract');
nodes.contacts.value='A@example.com a@example.com b@example.org c@example.net bad@real.com';nodes.import.onclick();assert.equal(nodes.total.textContent,3);assert.equal(nodes.contacts.value,'');
console.log('PASS: fictional contact import, deduplication and rejection');
let prevented=false;nodes.campaign.fields={title:'Demo',subject:'Test',message:'Text'};nodes.campaign.onsubmit({target:nodes.campaign,preventDefault(){prevented=true}});assert.equal(prevented,true);assert.equal(nodes.campaign.resetCalled,true);assert.match(nodes.drafts.textContent,/^1 /);assert.match(html,/name="title"/);assert.match(html,/min="1" max="50000"/);
console.log('PASS: campaign draft in memory and form constraints');
