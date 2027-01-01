'use strict';
const fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const py=fs.readFileSync(__dirname+'/perekin.py','utf8');
const src=py.slice(py.indexOf('function sha256Fallback('),py.indexOf('async function sha256('));
assert.ok(src.includes('F')||src.includes('function sha256Fallback'));
const context=vm.createContext({Uint8Array,Uint32Array,DataView,Math,Array});
vm.runInContext(src+'\nthis.hash=sha256Fallback;',context);
for (const n of [0,1,55,56,57,63,64,65,127,128,129,1024,65536,1024*1024]){
  const buf=crypto.randomBytes(n);
  const input=buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength);
  assert.equal(context.hash(input),crypto.createHash('sha256').update(buf).digest('hex'),'length '+n);
}
assert.equal(context.hash(new TextEncoder().encode('abc').buffer),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
const page=py.match(/<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(page);
console.log('PASS — SHA-256 fallback matches Node crypto (15 cases); browser script parses');
