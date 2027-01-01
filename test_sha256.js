'use strict';
const fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const py=fs.readFileSync(__dirname+'/perekin.py','utf8');
const src=py.slice(py.indexOf('function sha256State('),py.indexOf('async function sha256('));
assert.ok(src.includes('F')||src.includes('function sha256Fallback'));
const context=vm.createContext({Uint8Array,Uint32Array,DataView,Math,Array,setTimeout});
vm.runInContext(src+'\nthis.hash=sha256Fallback;this.state=sha256State;this.fileHash=sha256File;',context);
for (const n of [0,1,55,56,57,63,64,65,127,128,129,1024,65536,1024*1024]){
  const buf=crypto.randomBytes(n);
  const input=buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength);
  assert.equal(context.hash(input),crypto.createHash('sha256').update(buf).digest('hex'),'length '+n);
}
assert.equal(context.hash(new TextEncoder().encode('abc').buffer),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
const page=py.match(/<script>([\s\S]*?)<\/script>/)[1];
new vm.Script(page);
console.log('PASS — SHA-256 fallback matches Node crypto (15 cases); browser script parses');

(async()=>{
 for(const n of [0,1,55,56,63,64,65,129,1048575,1048576,1048577,3145731]){
  const buf=crypto.randomBytes(n), expected=crypto.createHash('sha256').update(buf).digest('hex');
  const state=context.state();
  for(let i=0;i<n;i+=37)state.update(buf.subarray(i,i+37));
  assert.equal(state.finish(),expected,'incremental '+n);
  assert.equal(await context.fileHash(new Blob([buf])),expected,'file '+n);
 }
 console.log('PASS — incremental SHA-256 and chunked Blob hashing');
})().catch(e=>{console.error(e);process.exitCode=1});
