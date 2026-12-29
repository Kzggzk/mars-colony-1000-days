// Offline companion to tools/render.mjs. The original stage and shaders
// are compiled directly from the read-only project, with no source edits.
import fs from 'node:fs'
import path from 'node:path'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {parseArgs} from 'node:util'
import assert from 'node:assert/strict'

const {values:o}=parseArgs({options:{root:{type:'string'},camera:{type:'string'},out:{type:'string'},check:{type:'boolean'},'stop-after':{type:'string'}}})
const root=fs.realpathSync(o.root),camera=fs.realpathSync(o.camera),out=path.resolve(o.out)
const here=fileURLToPath(import.meta.url)
const sha=bytes=>createHash('sha256').update(bytes).digest('hex')
const read=p=>fs.readFileSync(p)
const sum=p=>sha(read(p))
const parse=p=>JSON.parse(read(p))
const file=k=>path.join(root,k)
const load=k=>import(pathToFileURL(file(k)).href)
const require=createRequire(file('package.json'))
const pad=f=>String(f).padStart(5,'0')
const sig=v=>sha(JSON.stringify(v))
const write=(name,data)=>{
 const tmp=name+'.partial'
 fs.rmSync(tmp,{force:true});fs.writeFileSync(tmp,data,{flag:'wx'});fs.renameSync(tmp,name)
}
const save=(name,x)=>write(name,JSON.stringify(x,null,2)+'\n')
const print=x=>process.stdout.write(JSON.stringify(x)+'\n')
const stop=Number(o['stop-after']??0)
assert(Number.isSafeInteger(stop)&&stop>=0,'Invalid stop point')
const plateLock='evidence/release/plates/final-4k.json'
const baseline=parse(file(plateLock))
assert.equal(baseline.status,'PASS')
const state=parse(file('data/state.json'))
const {w,h,samples,quality,clock,cinema,seed}=baseline.settings
assert.deepEqual([w,h,samples,clock,cinema,seed],[3840,2160,4,24,true,state.seed])
const expected={...baseline.inputSha256,
 [plateLock]:'a74c3bd7143301c8d17d35cd3dde0d58f0fa819f21cb8001d710b6ff2d358d4c',
 'film/track.js':'db1c8e71e1465cd721e40b4814fc5537c8d40484fc54ac9dc968b295b4805663',
 'ui/take.js':'578d77c7b6c2ac0adcae772d80f4ba04ff05d6f4d02937ac192c449219bce271',
 'tools/finish.py':'e82621d2a4d571b6969ce6416abd4b1b575f7ec3ca1ad9984e2efce98b962936'}
for(const [k,digest] of Object.entries(expected))assert.equal(sum(file(k)),digest,'Unexpected locked input '+k)
assert(Number(process.versions.node.split('.')[0])>=22,'Node 22+ required')
const {atFrame,tc}=await load('film/timeline.js')
const {validateTrack,clipAt}=await load('film/track.js')
assert(fs.statSync(camera).size<=65536,'Camera file too large')
const source=read(camera),given=JSON.parse(source),track=validateTrack(state,given)
assert.deepEqual(track,given,'Save the canonical camera JSON from the viewer')
const {start,last,id,style}=track
const mode=style==='original'?'film':'free'
const settings={...baseline.settings,mode,style,material:'B',inputSHA256:sha(source),
  renderDriverSHA256:sum(here),inputReleaseSHA256:expected[plateLock]}
const session={schema:'sol1000.native.1',settings,track,inputs:expected}
const key=sig(session),sessionFile=path.join(out,'session.json')
const folder=k=>path.join(out,k)
const png=f=>folder('plates/'+pad(f)+'.png')
const meta=f=>folder('records/'+pad(f)+'.json')
const plan=Array.from({length:last-start+1},(_,i)=>{
 const f=start+i,c=atFrame(f),day=state.days[c.sol-1],pose=clipAt(track,f)
 const target=mode==='film'?c.shot.target:id
 assert(day.active.includes(target),'Missing target '+target+' at f'+f)
 const row={f,tc:tc(f),sol:c.sol,phase:c.phase,seconds:c.seconds,shot:c.shot.id,target,pose,
   crew:day.population,modules:day.moduleCount,ledgerSHA256:sig(day),
   originalSHA256:baseline.rows[f][3]}
 return {...row,key:sig([key,row])}
})
if(!fs.existsSync(sessionFile)){
 assert(!o.check,'Missing session')
 fs.mkdirSync(out,{recursive:true})
 assert.deepEqual(fs.readdirSync(out),[],'Use an empty output directory')
 save(sessionFile,session)
}
assert.deepEqual(parse(sessionFile),session,'Changed camera, inputs or driver. Use a new directory.')
for(const name of ['plates','records']){
 const d=folder(name)
 if(!o.check)fs.mkdirSync(d,{recursive:true})
 assert(fs.statSync(d).isDirectory()&&!fs.lstatSync(d).isSymbolicLink())
}
const storedCamera=folder('camera.json')
if(!fs.existsSync(storedCamera)&&!o.check)write(storedCamera,source)
assert.equal(sum(storedCamera),sha(source),'Saved camera differs')

function measured(row,actual){
 const {pose,f}=row,{eye,forward,focus,aperture,focal,gate,aspect,near,far}=actual.camera
 const delta=pose.at.map((v,i)=>v-pose.eye[i]),distance=Math.hypot(...delta)
 const close=(a,b)=>assert(Number.isFinite(a)&&Math.abs(a-b)<1e-8,'camera mismatch f'+f)
 eye.forEach((x,i)=>close(x,pose.eye[i]))
 forward.forEach((x,i)=>close(x,delta[i]/distance))
 close(focus,pose.focus);close(aperture,pose.aperture);close(focal,pose.mm)
 close(gate,36);close(aspect,w/h);close(near,Math.max(.022,Math.min(4,pose.focus*.012)));close(far,3600)
 const m=actual.gl
 assert.deepEqual([m.w,m.h,m.targetW,m.targetH,m.samples,m.msaa,m.finish,m.aces,m.shadows,m.halfFloat,m.depth,m.hdr],
    [w,h,w,h,samples,samples,'B',true,true,true,true,true],'Not the 4K HDR film path')
 assert(m.calls>0&&m.triangles>0&&m.exposures>=1&&m.error===0,'incomplete render')
}
function validatePNG(image){
 assert.equal(image.subarray(0,8).toString('hex'),'89504e470d0a1a0a')
 assert.equal(image.readUInt32BE(16),w);assert.equal(image.readUInt32BE(20),h)
 assert(image.length>w*h/1100&&image.subarray(-8).toString('hex')==='49454e44ae426082','truncated PNG')
}
function receipt(row){
 const p=png(row.f),u=meta(row.f)
 if(!fs.existsSync(p)||!fs.existsSync(u))return null
 try{
   const img=read(p),receipt=parse(u),{record,recordSHA256}=receipt
   assert.equal(recordSHA256,sig(record));assert.deepEqual(record.plan,row)
   validatePNG(img);assert.equal(record.sha256,sha(img));assert.equal(record.bytes,img.length)
   measured(row,record)
   return record
 }catch{return null}
}
const records=plan.map(receipt),pending=records.flatMap((val,i)=>val?[]:[i])
print({task:'native-4k',start,last,count:plan.length,needed:pending.map(i=>plan[i].f),reused:plan.length-pending.length})
if(o.check&&pending.length)throw Error('Missing or damaged frame f'+plan[pending[0]].f)
let made=0,stopped=false
process.on('SIGINT',()=>{stopped=true})
process.on('SIGTERM',()=>{stopped=true})
async function render(){
 // tools/launch.mjs resolves its private profile under the process CWD.
 // Isolate it from the source tree and remove it after the browser exits.
 const work=fs.mkdtempSync(folder('.work-')),before=process.cwd()
 let browser
 try{
   process.chdir(work)
   const {build}=require('esbuild')
   const project=await build({absWorkingDir:root,entryPoints:['ui/studio.js'],bundle:true,minify:true,platform:'browser',
     write:false,format:'iife',legalComments:'inline',charset:'utf8'})
   const js=project.outputFiles[0].text
   const script='<!doctype html><meta charset="utf-8"><style>*{margin:0}body{background:#111}canvas{display:block}</style><canvas></canvas><script>'+js.replace(/<\/script/ig,'<\\/script')+'</script>'
   fs.writeFileSync('studio.html',script)
   const {launch,openLocal}=await load('tools/launch.mjs')
   browser=await launch()
   const version=browser.version()
   const site=await openLocal(browser,{w,h,file:'studio.html',query:'w='+w+'&h='+h+'&cinema&samples='+samples})
   const {page,network,errors}=site
   const platform=await page.evaluate(()=>window.sol1000.app.renderer)
   for(const cached of records)if(cached){
      assert.equal(cached.browser,version,'Browser changed during restart')
      assert.equal(cached.renderer,platform,'GPU changed during restart')
   }
   for(let i=0;i<=pending.at(-1)&&!stopped;i++){
     const row=plan[i],{f,target,pose}=row
     // Walk the real camera from its first frame on every restart. Cached
     // frames seed the GPU in order and are never republished as new data.
     const result=await page.evaluate(({f,mode,id,pose,save})=>{
       const {app,grab}=window.sol1000,{r,cam,world}=app,gl=r.getContext()
       const original=r.render
       let target=null,lens=null
       // Observe the live scene framebuffer and final lens uniforms. Forward
       // the exact scene/camera arguments. Do not replace any shader or pass.
       r.render=function(scene,camera){
         const rt=r.getRenderTarget()
         if(scene===world.scene&&camera===cam&&rt?.depthTexture){
           target={targetW:rt.width,targetH:rt.height,samples:rt.samples,msaa:gl.getParameter(gl.SAMPLES),
             halfFloat:rt.texture.type===1016,depth:!!rt.depthTexture.isDepthTexture}
         }
         if(!rt){
           const u=scene.children[0]?.material?.uniforms
           if(u?.params&&u?.stop)lens={focus:u.params.value.z,aperture:u.stop.value,focal:u.params.value.w}
         }
         return original.call(this,scene,camera)
       }
       let shot
       try{shot=grab(f,mode,id,'image/png',.985,pose)}finally{r.render=original}
       const {report,rec}=shot
       if(!lens||!target)throw Error('Missing HDR target or lens '+JSON.stringify({target,lens}))
       const camera={...lens,eye:cam.position.toArray(),up:cam.up.toArray(),forward:cam.getWorldDirection(cam.position.clone()).toArray(),
        quaternion:cam.quaternion.toArray(),near:cam.near,far:cam.far,aspect:cam.aspect,gate:cam.filmGauge,
        shift:cam.filmOffset,fov:cam.fov,projection:cam.projectionMatrix.toArray(),view:cam.matrixWorldInverse.toArray()}
       const a={...target,w:report.width,h:report.height,hdr:!!gl.getExtension('EXT_color_buffer_float'),
        aces:r.toneMapping===4&&r.toneMappingExposure===1,shadows:r.shadowMap.enabled&&r.shadowMap.type===2,
        finish:world.finish,materials:world.finishReport().programVariants,calls:report.drawCalls,triangles:report.triangles,
        points:report.pointSprites,exposures:rec.views[0].exposures,error:gl.getError()}
       return {...shot,camera,gl:a}
     },{f,mode,id,pose,save:!records[i]})
     assert.deepEqual([errors,network],[[],[]],'Browser error or external request')
     const {report,rec,gl,camera}=result,day=state.days[row.sol-1],img=Buffer.from(result.img,'base64')
     validatePNG(img)
     assert.deepEqual([report.frame,rec.frame,rec.sol,report.sol,rec.phase,rec.mode,result.tc],[f,f,row.sol,row.sol,row.phase,mode,row.tc])
     assert.equal(rec.views[0].target,target);assert.deepEqual(rec.views[0].preset,pose)
     assert.deepEqual(report.visible,day.active)
     assert.deepEqual(report.crew,state.crew.slice(0,day.population).map(x=>x.id))
     assert.deepEqual(report.ships,state.events.filter(e=>e.start===day.sol&&e.kind==='supply').flatMap(e=>e.targets))
     const record={plan:row,sha256:sha(img),bytes:img.length,camera,gl,browser:version,renderer:platform,networkRequests:network.length}
     measured(row,record)
     if(records[i]){
        assert.equal(records[i].sha256,record.sha256,'Restart differs at f'+f+'; use a fresh directory')
        continue
     }
     write(png(f),img);save(meta(f),{record,recordSHA256:sig(record)})
     assert.deepEqual(receipt(row),record);records[i]=record;made++
     if(made===1||made%8===0||made===pending.length)print({f,made,sha256:record.sha256})
     if(stop&&made===stop)stopped=true
   }
   await site.ctx.close()
 }finally{
   try{await browser?.close()}finally{process.chdir(before);fs.rmSync(work,{recursive:true,force:true})}
 }
}
if(pending.length)await render()
if(stopped||records.some(r=>!r)){
 print({status:'INCOMPLETE',made})
 process.exitCode=3
}else{
 const result={schema:'sol1000.native.frames.1',start,last,count:records.length,settings,sessionSHA256:sum(sessionFile),
  range:[start,last+1],firstTC:tc(start),lastTC:tc(last),cameraSHA256:sha(source),records,
  distinctImages:new Set(records.map(r=>r.sha256)).size,
  sequenceSHA256:sig(records.map(r=>[r.plan.f,r.sha256,r.plan.key]))}
 if(o.check)assert.deepEqual(parse(folder('frames.json')),result,'Summary mismatch')
 else save(folder('frames.json'),result)
 print({status:'PASS',made,frames:records.length,sequenceSHA256:result.sequenceSHA256})
}
