import {test} from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {makeField,pathTo,blockSize,rate} from '../film/field.js'
import {atFrame,FRAMES} from '../film/timeline.js'
import {directed} from '../film/camera.js'
import {layout} from '../scene/layout.js'
const state=JSON.parse(fs.readFileSync('data/state.json'))
const data=JSON.parse(fs.readFileSync('film/site.json'))
const fx=makeField(state,data),d=state.days[0],eye=(z,x=0)=>({eye:[x,1,0],at:[x,1,z]})
const e=a=>a.reduce((sum,x)=>sum+x*x,0)
test('Every site contact has an active source on the day of the sample',()=>{
 assert.equal(rate,48000);assert.equal(blockSize,2000)
 assert.equal(fx.impacts.length,278)
 for(const q of fx.impacts){
  const f=Math.floor(q.sample/blockSize)
  assert.ok(f>=0&&f<FRAMES, q.label)
  const day=state.days[atFrame(f).sol-1]
  assert.ok(day.active.includes(q.id),q.label+' / '+q.id)
  assert.ok(Number.isFinite(q.mass)&&q.mass>0)
 }
 for(const q of [[[-1,'T01','steel',[0,0,0],1,1,'bad sample']],[[0,'T01','broken',[0,0,0],1,1,'bad shape']],[[0,'I13','foot',[0,0,0],1,1,'bad source']],[[0,'T01','foot',[0,NaN,0],1,1,'bad position']]]){
  assert.throws(()=>makeField(state,q))
 }
})
test('Right handed azimuth and exact travel time at both acoustic speeds',()=>{
 const p=eye(-1),q=pathTo(p,[24,1,0],'T01',d)
 assert.equal(q.dist,24);assert.equal(q.ms,100);assert.equal(q.highMs,96)
 assert.ok(q.pan>0&&pathTo(eye(1),[24,1,0],'T01',d).pan<0)
 assert.equal(pathTo(p,p.eye,'T01',d).pan,0)
 const point=fx.probe(20,directed(atFrame(20)),'T01')
 assert.equal(point.sample,42240);assert.equal(point.directArrival,42647)
 assert.ok(Math.abs(point.dist-2.03748616438)<1e-8)
})
test('Cylinder between source and receiver suppresses the high band and excludes self',()=>{
 const station=layout.H01,ear={eye:[station.x-20,.3,station.z],at:[station.x,.3,station.z]}
 const source=[station.x+20,.3,station.z]
 const open=pathTo(ear,source,'T01',{active:[]}),wall=pathTo(ear,source,'T01',{active:['H01']})
 assert.equal(wall.walls,1)
 assert.ok(wall.high<open.high*.52&&wall.gain<open.gain*.74)
 assert.equal(pathTo(ear,source,'H01',{active:['H01']}).walls,0)
})
test('Pure direct path starts only after travel time, follows the source side, and drops with range',()=>{
 const click=[[500,'T01','steel',[24,1,0],1,.22,'test-only']]
 const engine=makeField(state,click)
 const read=(p,next=p)=>{
   const out=[[],[]]
   for(let i=1;i<=8;i++)engine.block(i,p,next,{airOnly:true,isolate:'T01'}).forEach((q,k)=>out[k].push(...q))
   return out
 }
 const a=read(eye(-1)),b=read(eye(1)),far=read(eye(-1,-20))
 assert.equal(2000+a[1].findIndex(x=>x!==0),500+4608+1)
 assert.ok(e(a[1])>e(a[0])*20)
 assert.deepEqual(a[0],b[1]);assert.deepEqual(a[1],b[0])
 assert.ok(e(far[1])<e(a[1])*.58)
 const k=3,p=eye(-1),v=eye(-1,1.9)
 assert.notDeepEqual(engine.block(k,p,p),engine.block(k,p,v))
 assert.deepEqual(engine.block(k,p,p,{cut:true}),engine.block(k,p,v,{cut:true}))
 assert.equal(engine.block(k,p,v,{cut:true})[0].at(-1),0)
})
test('Whole acoustic timeline is bounded, audible, seekable, and repeatable including a final jump',()=>{
 const frames=[0,10,20,21,404,566,970,1320,1612,1629,1674,1812,2185,2714,3084,3370,3417,3455]
 let inv=0,peak=0,energy=0,n=0
 const read=f=>{
   const c=atFrame(f)
   return fx.block(f,directed(c),directed(atFrame(f+1)),{cut:f===c.shot.last,fromCut:f===c.shot.first})
 }
 const expected=new Map()
 for(let f=0;f<FRAMES;f++){
   const out=read(f)
   if(frames.includes(f))expected.set(f,out)
   for(const ch of out){
    assert.equal(ch.length,blockSize)
    let power=0
    for(let j=0;j<ch.length;j++){const a=ch[j];peak=Math.max(peak,Math.abs(a));power+=a*a;n++;if(!Number.isFinite(a))inv++}
    assert.ok(power>0,'missing acoustic block at '+f)
    energy+=power
   }
 }
 assert.equal(n,2*blockSize*FRAMES);assert.equal(inv,0)
 assert.ok(peak<.827&&peak>.13&&Math.sqrt(energy/n)>.004)
 for(const f of frames.reverse())assert.deepEqual(read(f),expected.get(f))
 assert.throws(()=>fx.block(-1,eye(1)));assert.throws(()=>fx.block(FRAMES,eye(1)))
 console.log('Field bounds',JSON.stringify({n,peak,rms:Math.sqrt(energy/n),repeated:frames.length}))
})
