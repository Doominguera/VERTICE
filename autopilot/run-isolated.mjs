import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
assert.throws(()=>fs.writeFileSync('/work/.sandbox-probe','x'),e=>['EROFS','EACCES'].includes(e.code));
assert.throws(()=>fs.writeFileSync('/trusted-tests/.sandbox-probe','x'),e=>['EROFS','EACCES'].includes(e.code));
console.log('PASS: sandbox work and trusted mounts reject writes');
function check(file){const r=spawnSync(process.execPath,['--check',file],{stdio:'inherit',timeout:5000});assert.equal(r.status,0)}
function walk(dir){if(!fs.existsSync(dir))return;for(const e of fs.readdirSync(dir,{withFileTypes:true})){const p=path.join(dir,e.name);if(e.isSymbolicLink())throw Error('symlink');if(e.isDirectory())walk(p);else if(/\.m?js$/.test(p))check(p)}}
for(const dir of ['src','assets','tests'])walk(dir);
const r=spawnSync(process.execPath,['/trusted-tests/app-ui.test.mjs'],{stdio:'inherit',timeout:10000});assert.equal(r.status,0);
