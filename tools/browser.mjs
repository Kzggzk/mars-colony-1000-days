// Test the user-facing single file through controls in an offline, fresh context.
import {openLocal,launch} from './launch.mjs'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {atFrame,frameOf,FPS} from '../film/timeline.js'
const file=process.argv[2]||'index.html',out=process.argv[3]||'.cache/browser-proof'
const baseline=JSON.parse(fs.readFileSync('data/state.json')),limit=baseline.days.length
fs.mkdirSync(out,{recursive:true})
const digest=src=>createHash('sha256').update(fs.readFileSync(src)).digest('hex')
const report={entrySha:digest(file),through:limit,checks:[],downloads:{},layouts:[]}
const b=await launch()
try{
 const session=await openLocal(b,{file,w:1440,h:900})
 const {page:p,errors,network}=session
 p.setDefaultTimeout(9500)
 const log=(name,detail=null)=>{report.checks.push({name,detail});console.log(name,detail?JSON.stringify(detail).slice(0,110):'ok')}
 const inspect=()=>p.evaluate(()=>{const {ui,app}=sol1000;return {sol:ui.day.sol,playing:ui.playing,mode:ui.mode,id:ui.id,member:ui.member?.id,tab:ui.tab,rate:ui.rate,views:app.record.views.length,...app.census()}})
 const shot=async name=>{await p.screenshot({path:path.join(out,name+'.jpg'),quality:93})}
 const click=async s=>p.locator(s).first().click()
 const search=async q=>{await p.locator('#find').fill(q);await p.locator('#find').press('Enter')}
 const dom='#space'
 const control=async q=>p.locator(q).first().textContent()
 const download=async(selector,timeout=40000)=>{
   const [download]=await Promise.all([p.waitForEvent('download',{timeout}),click(selector)])
   const f=path.join(out,download.suggestedFilename())
   await download.saveAs(f)
   assert.equal(await download.failure(),null)
   report.downloads[path.basename(f)]={bytes:fs.statSync(f).size,sha256:digest(f)}
   return f
 }
 const check=async sol=>{
   const r=await inspect(),d=baseline.days[sol-1]
   assert.equal(r.sol,sol);assert.equal(r.crew.length,d.population);assert.deepEqual(r.visible,d.active)
   assert.equal(r.frame,Math.floor(r.frame));assert.equal(r.sol,atFrame(r.frame).sol)
   return r
 }
 const boot=await check(1)
 report.renderer=boot.renderer;report.version=b.version()
 assert.deepEqual(boot.crew,['C001','C002','C003','C004'])
 await shot('01-first')
 log('Boot in flight mode',{modules:boot.visible,crew:boot.crew.length})
 await click('#screening')
 await p.waitForFunction(()=>sol1000.ui.frame>28)
 await p.keyboard.press('Space')
 let a=await check(1)
 assert(!a.playing);assert.equal(a.mode,'film')
 const sound=await p.evaluate(()=>{let t=document.querySelector('audio');return [t.currentTime,t.duration,t.readyState,t.muted]})
 console.log("Audio probe",sound, "frame",a.frame)
 assert(sound[0]>0&&!sound[3]&&Math.abs(sound[1]-(frameOf(limit,1)+1)/FPS)<.12)
 log('Film clock with local audio',sound)
 await p.keyboard.press('ArrowRight')
 assert.equal((await inspect()).frame,a.frame+1)
 await click('#transport [data-act=prev]');assert.equal((await inspect()).frame,a.frame)
 await click('#cc');assert.equal(await control('#cc'),'EN')
 await click('#audio');assert(await p.evaluate(()=>document.querySelector('audio').muted))
 await click('#audio');await click('#screening')
 assert.equal((await inspect()).mode,'whole')
 await click('#panel [data-loop="water"]')
 assert((await control('#panel')).includes('实际供应'))
 const csv=await download('[data-act=csv]')
 assert.equal(fs.readFileSync(csv,'utf8').replace(/^\uFEFF/,''),fs.readFileSync('data/ledger.csv','utf8'))
 log('Unrounded daily export',{rows:limit})
 await search('G01')
 a=await check(40);assert.equal(a.id,'G01');assert.equal(a.tab,'object')
 await search('C005');a=await check(88)
 assert.equal(a.member,'C005');assert.equal(a.id,'D01');assert.equal(a.mode,'section')
 await shot('02-passenger')
 await click('#panel [data-cabin="C005"]')
 assert.equal((await inspect()).frame,frameOf(88))
 const seatProbe=()=>p.evaluate(()=>{
  const {app}=sol1000,v=app.record.views[0],world=app.world
  return {name:v.member,aboard:v.aboard,eye:v.preset.eye,at:v.preset.at,hidden:[...world.crewObjects].filter(([_,person])=>person.visible&&!person.getObjectByName('Helmet').visible).map(([key])=>key)}
 })
 const seat0=await seatProbe()
 assert(seat0.aboard&&seat0.name==='C005')
 assert.deepEqual(seat0.hidden,['C005'])
 await click('#take')
 assert.equal(await p.locator('#trackType').inputValue(),'cabin')
 const flightTrack=await download('[data-act=track]')
 const cabinShot=JSON.parse(fs.readFileSync(flightTrack))
 assert.equal(cabinShot.last,frameOf(88,1))
 assert.equal(cabinShot.crewId,'C005')
 assert.equal(cabinShot.slot,0)
 await click('#modal [data-act=close]')
 await click('#transport [data-act=next]')
 assert((await seatProbe()).eye[1]<seat0.eye[1])
 await click('#transport [data-act=prev]')
 assert.deepEqual(await seatProbe(),seat0)
 await click('#viewbar [data-mode=section]')
 assert.deepEqual((await seatProbe()).hidden,[])
 log('Seat-bound lens, helmet occlusion and round trip',cabinShot.crewId)
 await click('[data-act=nextDay]');a=await check(89)
 assert.equal(a.id,'H01');assert.equal(a.member,'C005')
 await click('#panel [data-mode=pov]')
 const boots=await seatProbe()
 assert(!boots.aboard&&boots.name==='C005')
 assert.deepEqual(boots.hidden,['C005'])
 assert(Math.abs(boots.eye[1]-1.5)<.35)
 await shot('02-surface')
 if(limit>=264){
   await search('C034')
   await click('#panel [data-cabin="C034"]')
   await check(264)
   const passenger=await seatProbe()
   assert.equal(passenger.name,'C034')
   await shot('02-cabin')
   await click('#returnCam')
   const filmSeat=await seatProbe()
   assert.deepEqual(filmSeat.eye,passenger.eye)
   assert.deepEqual(filmSeat.at,passenger.at)
   log('C034 eye matches film in shot 15A',passenger.eye)
   await search('C005')
 }
 await search(baseline.crew.at(-1).id)
 const member=await check(baseline.crew.at(-1).sol)
 assert.equal(member.member,baseline.crew.at(-1).id)
 log('Indexed crew and arrival-to-home transfer',member.member)
 await search('E01');a=await check(40);assert.equal(a.frame,frameOf(40));assert.equal(a.mode,'film')
 await click('#panel [data-firstcrop]');await p.waitForFunction(()=>sol1000.ui.day.sol===75)
 await click('#play')
 a=await check(75);assert(!a.playing)
 await click('#tabs [data-tab="life"]')
 await p.locator('#jump').fill(String(limit));await p.locator('#jump').press('Enter')
 a=await check(limit)
 await click('#screening')
 assert.equal((await inspect()).mode,'whole')
 await shot('03-latest')
 const t=await p.evaluate(()=>sol1000.app.project('T01')),box=await p.locator(dom).boundingBox()
 assert(t[0]>.03&&t[0]<.97&&t[1]>.06&&t[1]<.94)
 await p.mouse.click(box.x+t[0]*box.width,box.y+t[1]*box.height)
 a=await inspect()
 assert.equal(a.tab,'object');assert.equal(a.id,'T01')
 const frame=a.frame
 for(const [i,kind] of ['whole','inspection','pov','macro','section','multi'].entries()){
   await click('#viewbar [data-mode='+kind+']')
   const v=await check(limit)
   assert.equal(v.mode,kind);assert.equal(v.frame,frame);assert.equal(v.views,i===5?4:1)
 }
 await shot('04-quads')
 log('Ray-pick and six same-frame views',{target:a.id,frame})
 await click('#viewbar [data-mode=inspection]')
 await click('#tabs [data-tab=test]')
 a=await check(limit);assert.equal(a.views,2);assert.equal(a.rate,90)
 const sr=await p.evaluate(()=>{const u=sol1000.ui;const b=u.variant.days.find(d=>!d.feasible);return {at:b?.sol,missing:u.variant.days.at(-1).cumulativeShortfall}})
 if(limit===1000)assert(sr.at&&sr.missing.water>0)
 await shot('05-compare')
 await click('[data-rate="93"]')
 assert(await p.evaluate(()=>JSON.stringify(sol1000.state)===JSON.stringify(sol1000.ui.variant)))
 await p.locator('#rate').focus();await p.keyboard.press('ArrowLeft')
 assert.equal((await inspect()).rate,92.9)
 const slider=p.locator('#rate')
 await slider.scrollIntoViewIfNeeded()
 const trackBox=await slider.boundingBox(),rates=[]
 const slide=async u=>{
   await p.mouse.move(trackBox.x+trackBox.width*u,trackBox.y+trackBox.height/2)
   rates.push((await inspect()).rate)
 }
 await slide(.68);await p.mouse.down()
 for(const pos of [.55,.38,.22,.36,.58,.8])await slide(pos)
 await p.mouse.up()
 assert.ok(rates[0]>rates[1]&&rates[1]>rates[2]&&rates[2]>rates[3]&&rates[3]<rates[4]&&rates[4]<rates[5]&&rates[5]<rates[6],JSON.stringify(rates))
 assert.ok((await control('#rateValue')).includes(String(rates[6])))
 log('Continuous unbroken range drag',rates)
 await click('[data-rate="90"]')
 const variant=await download('[data-act=variant]')
 assert.notEqual(digest(variant),digest(csv))
 await click('#tabs [data-tab=life]')
 log('Counterfactual, restoring the control and CSV',sr)
 const target=limit>=200?'B01':'T01'
 await search(target)
 await p.locator('#jump').fill(limit>=200?'151':'14');await p.locator('#jump').press('Enter')
 await click('[data-mode="section"]')
 await shot('06-section')
 const vp=await p.locator(dom).boundingBox()
 const x=vp.x+vp.width*.52,y=vp.y+vp.height*.58
 await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+47,y+18,{steps:6});await p.mouse.up()
 await p.mouse.wheel(0,-90)
 await p.waitForTimeout(170)
 a=await inspect();assert.equal(a.mode,'free')
 const current=await p.evaluate(()=>sol1000.app.record)
 await click('#take');await p.selectOption('#trackTime','2')
 const track=await download('[data-act=track]')
 const json=JSON.parse(fs.readFileSync(track))
 assert.deepEqual(json.origin,current.views[0].preset)
 assert.equal(json.start,a.frame)
 const png=await download('[data-act=png]')
 const pb=fs.readFileSync(png)
 assert.equal(pb.toString('ascii',1,4),'PNG');assert.equal(pb.readUInt32BE(16),a.width)
 const mp4=await download('[data-act=mp4]',95000)
 const alignment=await p.evaluate(()=>sol1000.lastExport);log('Encoder priming',alignment)
 const bytes=execFileSync('ffmpeg',['-v','error','-xerror','-i',mp4,'-map','0:v:0','-vf','scale=24:12','-pix_fmt','gray','-f','rawvideo','pipe:1'])
 const frames=bytes.length/(24*12)
 assert.equal(frames,json.last-json.start+1)
 const pcm=execFileSync('ffmpeg',['-v','error','-xerror','-i',mp4,'-map','0:a:0','-ac','1','-ar','48000','-f','s16le','pipe:1'])
 assert(Math.abs(pcm.length/2-frames*2000)<=3100)
 log('Offline custom camera MP4, PNG and editable track',{frames,audioSamples:pcm.length/2})
 await click('#returnCam')
 assert.equal((await inspect()).frame,a.frame)
 assert.equal((await inspect()).mode,'film')
 await click('#take')
 await p.locator('#takeFile').setInputFiles(track)
 await p.waitForFunction(()=>sol1000.ui.shot&&sol1000.ui.playing)
 const began=await inspect()
 assert.equal(began.mode,'free')
 await p.waitForFunction(f=>sol1000.ui.frame>f&&sol1000.ui.mode==='film',json.last)
 await click('#play')
 const after=await inspect()
 assert(after.frame>json.last&&after.frame<=json.last+18)
 assert.equal(after.mode,'film')
 log('Import and automatic rejoin',{at:after.frame,expected:json.last+1})
 await click('#screening');await search('1')
 for(const [width,height] of [[1440,900],[1280,720],[1024,768],[820,1180],[932,430],[430,932],[390,844],[375,812],[360,740],[320,720]]){
  await p.setViewportSize({width,height});await p.waitForTimeout(125)
  const sizes=await p.evaluate(()=>Object.fromEntries(['#shell','header','#stage','#transport','#panel'].map(sel=>{const el=document.querySelector(sel);return [sel,[el.clientWidth,el.scrollWidth,el.clientHeight]]})))
  report.layouts.push({width,height,sizes})
  for(const [k,[w,s,h]] of Object.entries(sizes))assert(s<=w+1&&h>0,JSON.stringify([width,k,w,s,h]))
  if(width===390)await shot('07-phone')
 }
 log('Phone, tablet and desktop geometry',report.layouts.length)
 assert.deepEqual(network,[]);assert.deepEqual(errors,[])
 report.network=network;report.browserErrors=errors;report.result='PASS'
} catch(err){
 report.result='FAIL';report.reason=err.message
 const page=b.contexts()[0]?.pages()[0]
 if(page)await page.screenshot({path:path.join(out,'failure.jpg')}).catch(()=>{})
 throw err
}finally{
 fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(report,null,2)+'\n')
 await b.close()
}
