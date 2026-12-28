// Run after npm run build. Uses an isolated Chromium context with network disabled.
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync,readFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {launch,openLocal} from './launch.mjs'
import {atFrame} from '../film/timeline.js'
import {makeField,blockSize,rate} from '../film/field.js'
import {trackFromView,clipAt} from '../film/track.js'
import {measureLag} from '../ui/edits.js'
const filename=process.argv[2]||'index.html',base=process.argv[3]||'.cache/listen'
const sha=x=>createHash('sha256').update(x).digest('hex')
const read=k=>JSON.parse(readFileSync(k))
const state=read('data/state.json'),model=makeField(state,read('film/site.json'))
const result={status:'RUNNING',hash:sha(readFileSync(filename)),clock:24,rate,contacts:model.impacts.length,probes:[],runs:[],viewports:[],exports:[]}
mkdirSync(base,{recursive:true})
const browser=await launch()
try{
 const {page:p,ctx,errors,network}=await openLocal(browser,{w:1490,h:960,file:filename,hash:'frame=20&sound=site'})
 result.browser=browser.version()
 const check=async()=>{
   const x=await p.evaluate(()=>{const t=window.sol1000;return {q:t.localSound.detail(),rec:t.app.record}})
   const {q,rec}=x,v=rec.views[0]
   assert.equal(q.frame,rec.frame);assert.deepEqual(q.eye,v.preset.eye)
   const independent=model.probe(rec.frame,v.preset,v.target)
   for(const k of ['dist','pan','ms','highMs','gain','walls'])assert(Math.abs(independent[k]-q[k])<=1e-10,'Listener '+k)
   result.probes.push({mode:rec.mode,target:v.target,member:v.member,screens:rec.views.length,...q})
   return x
 }
 const init=await check()
 assert.equal(init.q.directArrival,42647)
 await p.locator('#siteRead').click()
 assert.match(await p.locator('#dialogBody').innerText(),/240 和 250 m\/s/)
 await p.locator('dialog [data-act="close"]').click()
 for(const v of [[20,'film'],[981,'inspection'],[981,'multi'],[1629,'macro'],[2710,'film'],[3000,'section'],[3358,'whole']]){
   await p.evaluate(([f,kind])=>{const t=sol1000;t.seek(f);t.mode(kind)},v)
   await check()
 }
 await p.evaluate(()=>{const t=sol1000;t.seek(3083);t.pick('C128');t.mode('pov')})
 const seat=await check()
 assert(seat.rec.views[0].aboard&&seat.rec.views[0].member==='C128')
 await p.evaluate(()=>{const t=sol1000;t.mode('film');t.seek(4)})
 await p.locator('#play').click()
 await p.waitForFunction(()=>sol1000.ui.frame>27)
 const run=await p.evaluate(()=>{const t=sol1000,v=t.localSound.stats();return {view:t.ui.frame,mutedOriginal:document.querySelector('#soundtrack').paused,...v}})
 assert(run.playing&&run.mutedOriginal&&run.emitted>16&&run.head>run.view&&run.active>0)
 assert(Math.abs(4+24*(run.time-run.origin)-run.view)<5)
 result.runs.push(run)
 await p.locator('#audio').click()
 assert(await p.evaluate(()=>sol1000.ui.muted))
 await p.locator('#audio').click()
 await p.locator('#play').click()
 assert.equal(await p.evaluate(()=>sol1000.localSound.stats().active),0)
 await p.keyboard.press('s')
 assert(!await p.evaluate(()=>sol1000.ui.site))
 await p.keyboard.press('s')
 assert(await p.evaluate(()=>sol1000.ui.site))
 await p.evaluate(()=>sol1000.seek(2150))
 await p.keyboard.press('j')
 await p.waitForFunction(()=>sol1000.ui.frame<2145)
 assert(!await p.evaluate(()=>sol1000.localSound.stats().playing))
 await p.keyboard.press('k')
 for(const w of [1440,1080,850,720,620,500,421,414,390,360,320]){
  await p.setViewportSize({width:w,height:w<=700?815:860})
  const bounds=await p.evaluate(()=>{const root=document.querySelector('#transport'),rect=root.getBoundingClientRect()
    let right=-100,gap=999
    for(const obj of root.children)if(obj.offsetWidth&&!obj.classList.contains('spacer')){
     const r=obj.getBoundingClientRect()
     gap=Math.min(gap,r.left-right);right=r.right
    }
    return {w:innerWidth,documentWidth:document.documentElement.scrollWidth,rowWidth:root.scrollWidth,inner:root.offsetWidth,rowEnd:right,gap,button:document.querySelector('#listen').offsetWidth,readout:document.querySelector('#siteRead').offsetWidth}
  })
  result.viewports.push(bounds)
  assert(bounds.button>=23&&bounds.readout>50&&bounds.documentWidth<=w&&bounds.rowWidth<=bounds.inner+1&&bounds.rowEnd<=w+1&&bounds.gap>=-1,JSON.stringify(bounds))
 }
 await p.setViewportSize({width:1440,height:900})
 for(const [first,style] of [[0,'original'],[208,'orbit'],[3076,'cabin']]){
   await p.evaluate(([f,mode])=>{
     const t=sol1000;t.mode('film');t.seek(f)
     if(mode==='cabin'){t.pick('C128');t.mode('pov')}
   },[first,style])
   const {rec}=await check()
   const track=trackFromView(state,rec,style,2),len=track.last-track.start+1
   await p.locator('#take').click()
   assert.equal(await p.locator('#trackSound').inputValue(),'site')
   await p.selectOption('#trackTime','2')
   await p.selectOption('#trackType',style)
   const wait=p.waitForEvent('download',{timeout:85000})
   await p.locator('button[data-act="mp4"]').click()
   const down=await wait,mp4=base+'/'+style+'.mp4'
   await down.saveAs(mp4)
   const exported=await p.evaluate(()=>sol1000.lastExport)
   assert.equal(exported.frames,len);assert.equal(exported.sound,'site')
   const bytes=execFileSync('ffmpeg',['-v','error','-xerror','-i',mp4,'-map','0:a:0','-ac','2','-ar','48000','-f','f32le','-'],{maxBuffer:1<<25})
   const decoded=new Float32Array(bytes.buffer,bytes.byteOffset,bytes.length/4)
   const ref=[new Float32Array(len*blockSize),new Float32Array(len*blockSize)]
   for(let f=first;f<=track.last;f++){
    const p=clipAt(track,f),q=clipAt(track,Math.min(f+1,track.last)),clock=atFrame(f)
    const channels=model.block(f,p,q,{cut:style==='original'&&f===clock.shot.last,fromCut:style==='original'&&clock.shot.first===f})
    for(let k=0;k<2;k++)ref[k].set(channels[k],(f-first)*blockSize)
   }
   const counts=execFileSync('ffmpeg',['-v','error','-xerror','-i',mp4,'-map','0:v:0','-vf','scale=4:4,format=gray','-f','rawvideo','-'])
   assert.equal(counts.length/16,len)
   const tests=ref.map((r,k)=>measureLag(r,decoded.filter((_,i)=>i%2===k)))
   for(const measured of tests)assert(measured.correlation>.91&&measured.lag<=1,JSON.stringify(measured))
   result.exports.push({first,last:track.last,style,filename:style+'.mp4',sha256:sha(readFileSync(mp4)),exported,decodedSamples:decoded.length/2,syncAfterEdit:tests})
 }
 assert.deepEqual(errors,[]);assert.deepEqual(network,[])
 result.network=network;result.errors=errors;result.status='PASS'
 await ctx.close()
}finally{await browser.close();writeFileSync(base+'/field-browser.json',JSON.stringify(result,null,2)+'\n')}
console.log(result.status,result.probes.length,result.viewports.length,result.exports.length)
