// Inspect compressed Blender projects, glTF buffers, previews, notices and source.
// Never include leaked values or the current machine's identifiers in the receipt.
import {readFileSync,readdirSync,writeFileSync,existsSync,lstatSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {hostname,userInfo,homedir} from 'node:os'
import {createHash} from 'node:crypto'
import {zstdDecompressSync,inflateSync} from 'node:zlib'
import assert from 'node:assert/strict'
const root=resolve(process.argv[2]||'.'),verify=process.argv.includes('--check')
const hash=b=>createHash('sha256').update(b).digest('hex')
const sep=String.fromCharCode(47),back=String.fromCharCode(92)
const flags=['Users','private','Volumes','Applications','home','mnt/data','var/folders','private/var','root','var/mobile','opt/homebrew','opt/local','Volumes/Data'].map(x=>sep+x+sep)
flags.push('file:'+sep+sep+sep,back+'Users'+back,back+'Documents and Settings'+back)
const user=process.env.EXCHANGE_TEST_USER||userInfo().username
const privateIds=[homedir(),hostname()].filter(x=>x.length>4&&!['localhost','localhost.localdomain'].includes(x))
if(user.length>=3)for(const s of [sep,back,'@',':'])privateIds.push(s+user+sep,s+user+back)
const signatures=[]
for(const f of [...flags,...privateIds]){
 for(const v of new Set([f,f.toLowerCase(),encodeURIComponent(f)])){
  signatures.push(Buffer.from(v),Buffer.from(v,'utf16le'),Buffer.from(v,'utf16le').swap16())
 }
}
const username=user.length>=3?Buffer.from(user):null
const issues=[]
function inspect(buf,kind,x,text=false){
 if(signatures.some(p=>buf.includes(p)))issues.push({entry:x.name,kind,reason:'system-or-account-path'})
 // Avoid treating chance three-byte hits in compressed pixels as a login name.
 if(username){
  let i=-1
  while((i=buf.indexOf(username,i+1))>=0){
   const l=buf[i-1],r=buf[i+username.length]
   const bound=b=>b===undefined||b===0||[9,10,13,32,34,39,47,58,64,92].includes(b)
   if(bound(l)&&bound(r)&&(text||(!l&&!r)||l===47||l===92||r===64)){
    issues.push({entry:x.name,kind,reason:'account-token'});break
   }
  }
 }
}
const pngMagic=Buffer.from('89504e470d0a1a0a','hex')
function png(buf,start,x,main){
 let i=start+8,ended=false
 while(i+12<=buf.length){
  const n=buf.readUInt32BE(i),key=buf.toString('ascii',i+4,i+8),stop=i+n+12
  assert(stop<=buf.length,'PNG range')
  const p=buf.subarray(i+8,stop-4)
  if(key!=='IDAT'){
   inspect(p,'png-'+key,x,['tEXt','iTXt','zTXt'].includes(key))
   if(['tEXt','iTXt','zTXt'].includes(key)){
    const split=p.indexOf(0);assert(split>0)
    if(p.toString('latin1',0,split).toLowerCase()==='file')issues.push({entry:x.name,kind:key,reason:'filename-stamp'})
   }
   if(['zTXt','iCCP','iTXt'].includes(key)){
    const end=p.indexOf(0);assert(end>=1);let at=end+2,deflated=key!=='iTXt'||p[end+1]===1
    if(key==='iTXt'){
     at=end+3
     for(let k=0;k<2;k++){const z=p.indexOf(0,at);assert(z>=at);at=z+1}
    }
    if(deflated){const data=inflateSync(p.subarray(at),{maxOutputLength:64*1024**2});inspect(data,'png-inflated-'+key,x,true);x.inflatedMetadata+=data.length}
   }
  }
  i=stop
  if(key==='IEND'){ended=true;break}
 }
 assert(ended&&(!main||i===buf.length),'PNG incomplete or trailing bytes')
 x.pngStreams++;return i
}
function findImages(buf,x){
 let off=0
 while((off=buf.indexOf(pngMagic,off))>=0)off=png(buf,off,x,false)
}
function expand(b,x){
 let i=0;const all=[]
 while(i<b.length){
  const from=i,magic=b.readUInt32LE(i);i+=4
  if((magic&0xfffffff0)===0x184d2a50){
   const n=b.readUInt32LE(i);i+=4;assert(i+n<=b.length)
   inspect(b.subarray(i,i+n),'zstd-skippable',x)
   x.skippableBytes+=n+8;x.skippableFrames++;i+=n;continue
  }
  assert.equal(magic,0xfd2fb528,'expected Zstandard frame')
  const flg=b[i++],single=!!(flg&32),sz=[single?1:0,2,4,8][flg>>6]
  assert(!(flg&8));i+=(single?0:1)+[0,1,2,4][flg&3]
  let known=null
  if(sz){known=sz===8?Number(b.readBigUInt64LE(i)):b.readUIntLE(i,sz);if(sz===2)known+=256}
  i+=sz
  for(;;){
   const bh=b.readUIntLE(i,3);i+=3;const type=(bh>>1)&3
   assert.notEqual(type,3);i+=type===1?1:bh>>3;assert(i<=b.length)
   if(bh&1)break
  }
  if(flg&4)i+=4
  assert(i<=b.length)
  const q=zstdDecompressSync(b.subarray(from,i),{maxOutputLength:512*1024**2})
  if(known!==null)assert.equal(known,q.length)
  x.frames++;x.frameBytes+=i-from;all.push(q)
 }
 assert(x.frames>0&&x.frameBytes+x.skippableBytes===b.length)
 const plain=Buffer.concat(all)
 assert.equal(plain.toString('ascii',0,7),'BLENDER')
 x.expandedSHA256=hash(plain);x.checked=plain.length
 // Search after concatenation, including paths spanning adjacent frame boundaries.
 inspect(plain,'expanded-zstd',x);findImages(plain,x)
}
function glb(b,x){
 assert.equal(b.readUInt32LE(0),0x46546c67);assert.equal(b.readUInt32LE(4),2)
 assert.equal(b.readUInt32LE(8),b.length)
 const len=b.readUInt32LE(12);assert.equal(b.readUInt32LE(16),0x4e4f534a)
 const obj=JSON.parse(b.toString('utf8',20,20+len))
 inspect(Buffer.from(JSON.stringify(obj)),'glb-json',x,true)
 const ext=[...(obj.images||[]),...(obj.buffers||[])].filter(v=>v.uri)
 for(const v of ext){
  assert(v.uri.startsWith('data:'),'external glTF resource')
  const comma=v.uri.indexOf(',');assert(comma>=0)
  const data=Buffer.from(v.uri.slice(comma+1),v.uri.slice(0,comma).endsWith(';base64')?'base64':'utf8')
  inspect(data,'glb-inline',x);findImages(data,x)
 }
 x.embeddedImages=(obj.images||[]).length
 findImages(b,x)
}
const entries=[]
const directories=['assets','previews','audit','tools']
for(const fn of ['README.md','index.html','manifest.json','SHA256SUMS'])if(existsSync(join(root,fn)))entries.push(fn)
for(const sub of directories)if(existsSync(join(root,sub))){
 for(const p of readdirSync(join(root,sub)).sort())if(!p.startsWith('.')&&/\.(md|mjs|sh|py|json|png|blend|glb)$/.test(p))entries.push(sub+'/'+p)
}
const summary={status:'PASS',scope:'Full Blender Zstandard frame stream and skippable blocks, glTF contents, previews including PNG metadata, archive documents and tools. No machine identifiers are recorded.',files:[],otherFiles:[]}
for(const name of entries.sort()){
 const f=join(root,name)
 assert(lstatSync(f).isFile())
 const b=readFileSync(f),binary=/\.(blend|glb|png)$/.test(name)
 const x={name,bytes:b.length,frames:0,checked:b.length,skippableFrames:0,skippableBytes:0,frameBytes:0,pngStreams:0,inflatedMetadata:0,hits:0}
 const n=issues.length
 inspect(Buffer.from(name),'member',x,true)
 inspect(b,'member',x,!binary)
 if(name.endsWith('.blend'))expand(b,x)
 else if(name.endsWith('.glb'))glb(b,x)
 else if(name.endsWith('.png')){assert(b.subarray(0,8).equals(pngMagic));png(b,0,x,true)}
 else if(name.endsWith('.json'))inspect(Buffer.from(JSON.stringify(JSON.parse(b.toString('utf8')))),'decoded-json',x,true)
 x.hits=issues.length-n
 if(binary){x.sha256=hash(b);summary.files.push(x)}
 else if(!['audit/path-scan.json','manifest.json','index.html','SHA256SUMS'].includes(name))summary.otherFiles.push(name)
}
assert.equal(summary.files.filter(x=>x.name.endsWith('.blend')).length,6)
assert.equal(summary.files.filter(x=>x.name.endsWith('.glb')).length,6)
assert.equal(summary.files.filter(x=>x.name.endsWith('.png')).length,6)
if(issues.length)summary.status='FAIL'
const report=process.env.EXCHANGE_AUDIT_JSON
if(report)writeFileSync(report,JSON.stringify({...summary,issues,entriesChecked:entries.length},null,2)+'\n')
if(!verify&&summary.status==='PASS')writeFileSync(join(root,'audit/path-scan.json'),JSON.stringify(summary,null,2)+'\n')
console.log(JSON.stringify({status:summary.status,entries:entries.length,frames:summary.files.reduce((s,x)=>s+x.frames,0),expandedBytes:summary.files.reduce((s,x)=>s+(x.frames?x.checked:0),0),issues}))
if(issues.length)process.exitCode=1
