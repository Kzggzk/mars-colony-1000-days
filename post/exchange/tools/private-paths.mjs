import {readFileSync,readdirSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {zstdDecompressSync} from 'node:zlib';
import {strict as a} from 'node:assert';
const root=resolve(process.argv[2]||'.');
const summary={status:'PASS',scope:'Expanded Blender data and GLB, including embedded resources. Checks machine and pathname signatures, never records path contents.',files:[]};
function check(b,entry){
 const suspect=['/Users/','/private/','/Volumes/','/Applications/','/home/','/mnt/data/','C:\\Users\\','file:///'];
 for(const q of suspect)if(b.includes(q)){entry.hits++;summary.status='FAIL'}
}
for(const path of readdirSync(root+'/assets').sort()){
 if(!/\.(blend|glb)$/.test(path))continue;
 const b=readFileSync(root+'/assets/'+path),x={name:path,frames:0,checked:0,hits:0};summary.files.push(x);
 if(path.endsWith('.glb')){check(b,x);x.checked=b.length;continue}
 let i=0;while(i+4<=b.length&&b.readUInt32LE(i)===0xfd2fb528){
   const q=zstdDecompressSync(b.subarray(i),{info:true});
   a.ok(q.engine.bytesWritten>0);i+=q.engine.bytesWritten;
   x.checked+=q.buffer.length;x.frames++;check(q.buffer,x);
 }
 a.ok(x.frames>0);a.ok(i===b.length||(b.readUInt32LE(i)&0xfffffff0)===0x184d2a50);
}
writeFileSync(root+'/audit/path-scan.json',JSON.stringify(summary,null,2)+'\n');
console.log(summary.status,summary.files.length,summary.files.reduce((a,b)=>a+b.checked,0));
a.equal(summary.status,'PASS');
