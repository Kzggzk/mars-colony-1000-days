// Offline OpenGL frame server with content-addressed receipts. No interpolated or
// generated in-between images. Each output starts at a known (sol, frame, phase).
import fs from 'node:fs'
import path from 'node:path'
import {parseArgs} from 'node:util'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {studio} from './studio.mjs'
import {atFrame,frameOf,tc,shots} from '../film/timeline.js'
import {directed as wide} from '../film/camera.js'
const {values:arg}=parseArgs({options:{
  out:{type:'string',default:'.cache/plates'},width:{type:'string',default:'3840'},
  height:{type:'string',default:'2160'},samples:{type:'string',default:'2'},
  workers:{type:'string',default:'1'},format:{type:'string',default:'png'},
  ranges:{type:'string'},quality:{type:'string',default:'.985'},task:{type:'string',default:'plates'},
  portrait:{type:'boolean'},check:{type:'boolean'},recheck:{type:'boolean'},timeout:{type:'string',default:'90000'}
}})
const src=JSON.parse(fs.readFileSync('data/state.json'))
const w=+arg.width,h=+arg.height,samples=+arg.samples,workers=+arg.workers,quality=+arg.quality,through=src.days.length
const phone=!!arg.portrait
if(phone)assert(w*16===h*9,'Portrait gate must be exactly 9:16')
const directed=phone?(await import('../film/portrait.js')).portrait:wide
const ext=arg.format,dir=arg.out,task=arg.task,timeout=+arg.timeout
assert.ok(['png','jpg'].includes(ext))
assert([w,h,samples,workers,timeout].every(Number.isInteger)&&workers>=1&&workers<=6&&w>=320&&h>=180&&samples>=0&&samples<=8&&w<=8192&&h<=8192&&quality>0&&quality<=1&&timeout>=10000)
assert(/^[A-Za-z0-9.-]+$/.test(task))
const digest=buffer=>createHash('sha256').update(buffer).digest('hex')
const signature=obj=>digest(JSON.stringify(obj))
const sum=file=>digest(fs.readFileSync(file))
const stamp=()=>new Date().toISOString()
const max=frameOf(through,1),pad=i=>String(i).padStart(5,'0')
const wanted=new Set()
for(const term of (arg.ranges||('0-'+max)).split(',')){
 const m=/^(\d+)(?:-(\d+))?$/.exec(term)
 if(!m)throw Error('ranges are integers or inclusive a-b separated by commas')
 const lo=+m[1],hi=+(m[2]??lo)
 assert(lo>=0&&lo<=hi&&hi<=max,'outside committed state')
 for(let i=lo;i<=hi;i++)wanted.add(i)
}
const files=[...fs.readdirSync('scene').filter(s=>s.endsWith('.js')).sort().map(x=>'scene/'+x),'ui/render.js','ui/polish.js','ui/watch.js','ui/studio.js','film/survey.js','tools/studio.mjs','tools/launch.mjs','tools/render.mjs','node_modules/three/build/three.module.js','node_modules/three/build/three.core.js']
if(phone)files.push('ui/portrait.js')
const inputs=Object.fromEntries([...files,...(phone?['film/portrait.js']:[]),'data/state.json','film/timeline.js','film/camera.js','package-lock.json'].map(k=>[k,sum(k)]))
const settings={w,h,samples,ext,quality,cinema:true,portrait:phone,clock:24,seed:src.seed,three:JSON.parse(fs.readFileSync('node_modules/three/package.json')).version}
const shared=signature([settings,files.map(k=>inputs[k]),src.modules,src.crew,src.events])
const requested=[...wanted].sort((x,y)=>x-y),preflight=stamp(),t0=Date.now()
fs.mkdirSync(dir,{recursive:true});fs.mkdirSync(path.join(dir,'records'),{recursive:true})
const byFrame=f=>path.join(dir,pad(f)+'.'+ext)
const recordFile=f=>path.join(dir,'records',pad(f)+'.json')
const summary=path.join(dir,task+'.json'),history=path.join(dir,task+'.jsonl')
const log=entry=>fs.appendFileSync(history,JSON.stringify({utc:stamp(),...entry})+'\n')
const write=(p,contents)=>{
 const tmp=p+'.'+process.pid+'.part'
 fs.writeFileSync(tmp,contents)
 fs.renameSync(tmp,p)
}
const json=(p,payload)=>write(p,JSON.stringify(payload,null,2)+'\n')
const entries=[],todo=[]
let skipped=0,created=0,retries=0,stop=false,peakRSS=0
function keyFor(f){
 const c=atFrame(f),v=directed(c),prev=c.shot.first===f?v:directed(atFrame(f-1))
 const partial=c.shot.rig==='crown'&&f>=3391&&f<=3427
 const steps=Math.max(w,h)>=3000?40:Math.max(w,h)>=1440?24:12
 const substeps=partial?Array.from({length:steps},(_,i)=>{const frame=f-.5*(i+1)/steps;return directed({...c,frame,seconds:frame/24})}):null
 return signature([shared,c,src.days[c.sol-1],v,prev,substeps])
}
function status(f,key){
 const name=byFrame(f),rec=recordFile(f)
 if(!fs.existsSync(name)||!fs.existsSync(rec))return 'absent'
 try{
   const info=JSON.parse(fs.readFileSync(rec))
   if(info.f!==f||info.key!==key)return 'inputs-changed'
   if(info.bytes!==fs.statSync(name).size||info.sha256!==sum(name))return 'checksum-mismatch'
   const c=atFrame(f)
   if(info.sol!==c.sol||info.width!==w||info.height!==h||!info.verified||info.frameTime!==tc(f)||info.shot!==c.shot.id||info.target!==c.shot.target||info.modules!==src.days[c.sol-1].moduleCount||info.crew!==src.days[c.sol-1].population||Math.abs(info.phase-c.phase)>1e-10||!Number.isFinite(info.phase)||signature(info.cam)!==signature(directed(c)))return 'receipt-mismatch'
   return info
 }catch{return 'read-failed'}
}
const makeCommand=()=>['node','tools/render.mjs',...process.argv.slice(2).filter(k=>!['--check','--recheck'].includes(k))]
const argv=makeCommand().map(s=>s.includes('/')&&path.isAbsolute(s)?path.relative(process.cwd(),s):s)
log({phase:'begin',through,settings,requested:requested.length,command:argv,inputs})
for(const f of requested){
 const key=keyFor(f),r=status(f,key)
 if(typeof r==='string'){todo.push({f,key,reason:r})}
 else{skipped++;entries.push(r)}
}
const startCount=todo.length
console.log('preflight',requested.length,'frames,',skipped,'reused,',startCount,'to render')
if(arg.check&&todo.length)throw Error('Missing or invalid frames: '+todo.slice(0,24).map(x=>x.f+'/'+x.reason).join(','))
process.on('SIGINT',()=>{stop=true})
process.on('SIGTERM',()=>{stop=true})
const versions=new Set()
function verify(report,rec,f,img){
 const c=atFrame(f),day=src.days[c.sol-1]
 assert.equal(rec.mode,'film')
 assert.equal(report.frame,f);assert.equal(report.sol,c.sol);assert.equal(rec.sol,c.sol)
 assert.deepEqual(report.visible,day.active)
 assert.deepEqual(report.crew,src.crew.slice(0,day.population).map(x=>x.id))
 assert.deepEqual(report.ships,src.events.filter(e=>e.start===day.sol&&e.kind==='supply').flatMap(x=>x.targets))
 assert.equal(report.width,w);assert.equal(report.height,h)
 assert.equal(rec.views[0].target,c.shot.target)
 const pose=rec.views[0].preset,v=directed(c)
 for(const k of ['eye','at'])for(let i=0;i<3;i++)assert(Math.abs(v[k][i]-pose[k][i])<1e-8,'camera '+k)
 assert.deepEqual(pose,v,'Browser camera is not identical to the director clock at '+f)
 const impeller=[[216,287],[1526,1624],[1635,1679],[1686,1727]].some(([lo,hi])=>f>=lo&&f<=hi)
 if((impeller&&!phone)||c.shot.id==='04')assert.equal(rec.views[0].exposures,Math.max(w,h)>=3000?81:Math.max(w,h)>=1440?49:25,'missing physical impeller shutter')
 assert(img&&img.length>w*h/1100)
 if(ext==='png'){
   assert.equal(img.toString('ascii',1,4),'PNG');assert.equal(img.readUInt32BE(16),w);assert.equal(img.readUInt32BE(20),h)
   assert.equal(img.toString('ascii',img.length-8,img.length-4),'IEND')
 }else{assert.equal(img.readUInt16BE(0),0xffd8);assert.equal(img.readUInt16BE(img.length-2),0xffd9)}
 if(c.shot.rig==='crown'){
   const view=rec.views[0]
   if(w>=480)assert(view.reflection?.frame===f&&view.reflection.faces===6&&view.reflection.weight>0,'missing reflected return')
   if(f>=3391&&f<=3427)assert.equal(view.exposures,Math.max(w,h)>=3000?41:Math.max(w,h)>=1440?25:13,'moving camera and lock must share their shutter')
 }
 if(c.shot.rig==='latch'){
   const view=rec.views[0]
   if(w>=480)assert.ok(view.reflection?.frame===f&&view.reflection.faces===6,'stale mirror')
   if(f>=11&&f<=26)assert.equal(view.exposures,Math.max(w,h)>=3000?41:Math.max(w,h)>=1440?25:13,'shutter subsamples')
 }
 return {sol:c.sol,shot:c.shot.id,target:c.shot.target,cam:pose,reflection:rec.views[0].reflection,exposures:rec.views[0].exposures,frameTime:tc(f),phase:c.phase,crew:report.crew.length,modules:report.visible.length,ships:report.ships,drawCalls:report.drawCalls,triangles:report.triangles,geometries:report.geometries,width:w,height:h}
}
async function worker(id){
 let render
 try{
  while(todo.length&&!stop){
    const {f,key,reason}=todo.shift()
    for(let attempt=1;attempt<=3;attempt++){
      const start=Date.now()
      let timer
      try{
        if(!render){
          render=await studio({w,h,samples,cinema:true,portrait:phone})
          versions.add(render.browser.version())
          log({phase:'open',id,renderer:await render.page.evaluate(()=>sol1000.app.renderer),browser:render.browser.version()})
        }
        const {img,rec,report}=await Promise.race([
          render.grab(f,'film',null,ext==='png'?'image/png':'image/jpeg',quality),
          new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('capture timeout')),timeout)})
        ])
        const metrics=verify(report,rec,f,img)
        const info={f,key,reason,sha256:digest(img),bytes:img.length,ms:Date.now()-start,renderer:report.renderer,browser:render.browser.version(),utc:stamp(),verified:true,...metrics}
        write(byFrame(f),img)
        assert.equal(sum(byFrame(f)),info.sha256)
        json(recordFile(f),info);entries.push(info);created++
        peakRSS=Math.max(peakRSS,process.memoryUsage().rss)
        log({phase:'frame',id,f,ms:info.ms,bytes:img.length,sha256:info.sha256,key,attempt,reason})
        if(created%24===0||created===startCount)console.log(stamp(),created+'/'+startCount,'latest f'+f,info.ms+'ms',Math.round((Date.now()-t0)/1000)+'s')
        break
      }catch(e){
        retries++
        log({phase:'failure',id,f,attempt,reason:String(e.message).replace(/\/Users\/[^/]+/g,'~').slice(0,400)})
        console.error('frame',f,'attempt',attempt,String(e.message).slice(0,160))
        await render?.close().catch(()=>{});render=null
        if(attempt>=3){stop=true;throw e}
      }finally{clearTimeout(timer)}
    }
  }
 }finally{await render?.close()}
}
const results=await Promise.allSettled(Array.from({length:Math.min(workers,startCount)},(_,k)=>worker(k)))
const failure=results.find(x=>x.status==='rejected')
entries.sort((a,b)=>a.f-b.f)
for(const [k,v] of Object.entries(inputs))assert.equal(sum(k),v,'Input changed while rendering: '+k)
if(arg.recheck)for(const rec of entries)assert.equal(status(rec.f,rec.key).sha256,rec.sha256)
const done=entries.length===requested.length&&!failure&&!stop
const report={version:1,status:done?'PASS':'INCOMPLETE',started:preflight,finished:stamp(),elapsedMs:Date.now()-t0,through,task,settings,workers,inputSha256:inputs,shared,command:argv,browsers:[...new Set(entries.map(e=>e.browser))],devices:[...new Set(entries.map(e=>e.renderer))],requested:requested.length,reused:skipped,created,retries,peakNodeRSS:peakRSS,bytes:entries.reduce((n,e)=>n+e.bytes,0),uniqueImages:new Set(entries.map(e=>e.sha256)).size,sequenceSHA256:signature(entries.map(e=>[e.f,e.sha256,e.key])),rows:entries.map(e=>[e.f,e.sol,e.shot,e.sha256,e.bytes,e.ms])}
json(summary,report);log({...report,rows:undefined})
if(!done)throw failure?.reason??Error('Interrupted. Rerun the same command to verify and resume.')
