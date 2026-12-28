// Verify the source contact time, before the intentionally delayed air path.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {lockTable} from '../film/lock.js'
import {latchPose} from '../scene/latch.js'
import {permitTable,lastPermitTable} from '../film/permit.js'
import {finaleTable} from '../film/finale.js'
import {finaleSpec,finalePose} from '../scene/finale.js'
import {windPose} from '../scene/wind-grid.js'
import {receiptTable} from '../film/receipt.js'
import {busTable} from '../film/bus.js'
import {terminalTable} from '../film/terminal.js'
import {compressorTable} from '../film/compressor.js'
import {landingTable} from '../film/contact.js'
import {layout} from '../scene/layout.js'
import {atFrame} from '../film/timeline.js'
const dir=process.argv[2]||'.cache'
const load=p=>JSON.parse(fs.readFileSync(p))
const table=landingTable(load('data/state.json'))
assert.deepEqual(load(dir+'/conform/landings.json'),table)
const path=dir+'/sound/sound-cues.json',cues=load(path)
const exact=[]
const lock=load(dir+'/conform/lock.json')
assert.deepEqual(lock,lockTable())
assert.deepEqual(lock.map(k=>k.sample),[20160,42240,50256])
assert.deepEqual(lock.map(k=>k.visible),[11,22,26])
for(const k of lock){
 const lines=cues.filter(x=>x.name===k.name)
 assert.equal(lines.length,1)
 const c=lines[0]
 assert.equal(c.emitter,'T01')
 assert.equal(c.t,k.t);assert.equal(c.frame,k.nearest);assert.equal(c.firstExposure,k.visible)
 assert.deepEqual(c.source_xyz_m,k.xyz)
 assert.equal(c.emissionSample,k.sample)
 assert.equal(Math.round(c.t*48000),k.sample)
 assert.ok((c.firstExposure-1)*2000<k.sample&&c.firstExposure*2000>=k.sample)
 exact.push([c.name,c.frame,c.emitter,c.emissionSample,c.firstExposure])
}
assert.ok(latchPose(21/24).gap>0&&!latchPose(21/24).locked)
assert.ok(latchPose(22/24).gap===0&&latchPose(22/24).locked)
assert.ok(latchPose(42239/48000).gap>0&&latchPose(42240/48000).gap===0)
function match(name,frame,id,location){
 const list=cues.filter(c=>c.name===name&&c.frame===frame)
 assert.equal(list.length,1,name+' at '+frame)
 const c=list[0]
 assert.equal(c.emitter,id)
 assert.equal(c.sol,atFrame(frame).sol)
 assert.ok(Math.abs(c.t-frame/24)<.0000051)
 if(location)assert.deepEqual(c.source_xyz_m,location)
 exact.push([name,frame,id])
}
for(const [eid,r] of Object.entries(table)){
 const {x,z}=layout[r.id]
 for(const [i,p] of r.feet.entries())match(eid+' strut '+(i+1),r.touch,r.id,p)
 match(eid+' peak compression',r.compress,r.id,[x,1.562-r.travel_m,z])
 match(eid+' suspension settled',r.rebound,r.id,[x,1.562,z])
 match(eid+' ramp',r.ramp,r.id,r.toe)
 if(r.sol>=377){
  assert.ok(r.opening<r.ramp&&r.ramp<r.roll&&r.roll<r.axles[0].f&&r.axles[0].f<=r.axles[1].f&&r.axles[1].f<=r.stop)
  for(const a of r.axles)match(eid+' '+a.key+' wheels',a.f,r.id,a.xyz)
 }
 match(eid+' pallet',r.stop,r.id,r.pallet)
 assert.equal(cues.filter(c=>c.name.startsWith(eid+' strut ')).length,4)
}
const permit=permitTable(load('data/state.json'))
assert.deepEqual(load(dir+'/conform/permit.json'),permit)
if(permit){
 const {id,stop,exit,contact,crew,path}=permit
 assert.deepEqual([id,stop,exit,crew[0],crew.at(-1),crew.length],['D02',2735,2753,'C097','C112',16])
 assert.equal(path.length,88)
 assert.equal(path.filter(p=>p.permitted).length,17)
 assert.equal(path.find(q=>q.gap===0).phase,.9997428571428572)
 assert.ok(path.find(q=>q.f===2745).gap>0)
 assert.ok(path.every(q=>q.permitted===(q.f>=2753) && q.parked===(q.f>=2735)))
 assert.equal(stop,table.E16.stop)
 assert.equal(path.find(q=>q.permitted).f,exit)
 match('E16 exit permit',exit,id,contact)
 assert.equal(cues.filter(c=>c.name==='E16 exit permit').length,1)
}
const full=load('data/state.json')
if(full.days.length===1000){
 const p=lastPermitTable(full)
 assert.deepEqual(load(dir+'/conform/last-permit.json'),p)
 assert.deepEqual([p.event,p.id,p.stop,p.exit,p.crew[0],p.crew.at(-1),p.crew.length],['E18','D02',3107,3125,'C113','C128',16])
 assert.equal(p.stop,table.E18.stop)
 assert.equal(p.path.length,96)
 for(const t of p.path){
   assert.equal(t.parked,t.f>=3107)
   assert.equal(t.permitted,t.f>=3125)
   assert.equal(t.gap===0,t.permitted)
 }
 match('E18 exit permit',p.exit,p.id,p.contact)
 assert.equal(cues.filter(c=>c.name==='E18 exit permit').length,1)
 assert.deepEqual(windPose(full.days[935]).display,['45.76','1397.76','110.22'])
 const z=finaleTable(full)
 assert.deepEqual(load(dir+'/conform/finale.json'),z)
 const shots=z.cues
 assert.equal(shots.length,21)
 assert.deepEqual(shots.filter(x=>x.kind==='out').map(x=>x.firstExposure),[3270,3278,3286,3295,3303,3311,3320,3328])
 assert.deepEqual(shots.filter(x=>x.kind==='out').map(x=>x.emitter),['I07','B04','H08','T01','G08','P03','P06','P10'])
 assert.deepEqual(shots.filter(x=>x.kind==='in').map(x=>x.firstExposure),[3373,3379,3385,3391,3396,3402,3408,3414])
 for(const [i,s] of shots.filter(x=>x.kind==='in').entries()){
   const sample=14054*480+i*24*480
   assert.equal(s.emissionSample,sample)
   assert.equal(s.firstExposure,Math.floor((sample+1999)/2000))
 }
 for(const s of shots){
   const q=cues.filter(x=>x.name===s.name)
   assert.equal(q.length,1)
   const a=q[0]
   assert.equal(a.sol,1000)
   assert.deepEqual([a.t,a.frame,a.firstExposure,a.emissionSample,a.emitter,a.source_xyz_m],[s.t,s.nearest,s.firstExposure,s.emissionSample,s.emitter,s.xyz])
   assert.ok((a.firstExposure-1)*2000<s.emissionSample&&a.firstExposure*2000>=s.emissionSample)
   exact.push([s.name,s.nearest,s.emitter,s.emissionSample,s.firstExposure])
 }
 assert.equal(z.path.length,192)
 for(const k of z.path){
   assert.ok(k.sealed)
   assert.equal(k.locked,k.f<=3390||k.f>=3417)
   assert.equal(k.answer,k.f>=3347)
   assert.equal(k.signals.filter(Boolean).length,shots.filter(s=>s.kind==='out'&&s.firstExposure<=k.f).length)
   assert.equal(k.returns.filter(Boolean).length,shots.filter(s=>s.kind==='in'&&s.firstExposure<=k.f).length)
 }
 const contact=Math.round(finaleSpec.contact*48000)
 assert.equal(contact,6833280)
 for(let t=contact-1;t<=contact;t++){
  const pos=finalePose(full.days.at(-1),t/48000)
  const bolt=latchPose(pos.latchSeconds)
  assert.equal(bolt.locked,t===contact)
  assert.equal(bolt.gap===0,t===contact)
 }
}
const receipt=receiptTable(load('data/state.json'))
assert.deepEqual(load(dir+'/conform/receipt.json'),receipt)
if(receipt){
 const {seat,lock,stop,id,jaw,shoes}=receipt
 assert.deepEqual([seat,lock,stop,shoes.length],[2575,2585,2561,4])
 assert.equal(stop,table.E15.stop)
 assert.equal(cues.filter(c=>c.name.startsWith('E15 shoe')).length,4)
 for(const [i,p] of shoes.entries())match('E15 shoe '+(i+1),seat,id,p)
 match('E15 jaw',lock,id,jaw)
 const g=layout.G09
 match('ninth harvest',2497,'G09',[g.x+5.02,.159,g.z+7.3595])
}
if(load('data/state.json').days.length>=236){
 for(const [n,f] of [['isolation',961],['brake',967],['live',1060]])match('I02 '+n,f,'I02')
 const pulses=cues.filter(c=>c.frame>=967&&c.frame<1060&&c.name==='I01 pulse')
 assert.deepEqual(pulses.map(c=>[c.frame,c.emitter]),Array.from({length:8},(_,i)=>[968+12*i,'I01']))
 assert.equal(cues.filter(c=>c.frame>967&&c.frame<1060&&c.emitter==='I02'&&/pulse|load/.test(c.name)).length,0)
}
if(load('data/state.json').days.length>=638){
 const b=load(dir+'/conform/bus.json')
 assert.deepEqual(b,busTable(load('data/state.json')))
 assert.deepEqual(b.generatorIds,['P04','P05','P06'])
 assert.deepEqual([b.open,b.bottom,b.seats,b.full],[2137,2146,2266,2288])
 for(const [k,id] of b.generatorIds.entries()){
  match(id+' disconnected',b.open,'P07',b.contacts[k])
  match(id+' seated',b.seats,'P07',b.contacts[k])
 }
 for(const [i,q] of b.stops.entries())match('bus stop '+(i+1),b.bottom,'P07',q)
 for(const p of b.pilot)match('bus cycle',p.f,p.origin,p.xyz)
 const taps=cues.filter(c=>c.name==='bus cycle')
 assert.deepEqual(taps.map(c=>c.frame),[2100,2106,2112,2118,2124,2130,2272,2278,2284,2290,2296])
 assert(!taps.some(c=>c.frame>=b.first&&c.frame<=b.seats))
}
if(load('data/state.json').days.length>=535){
 const bank=load(dir+'/conform/terminal.json'),id='D02'
 assert.deepEqual(bank,terminalTable(load('data/state.json')))
 assert.deepEqual(bank.transitions.map(t=>t.frame),[1885,1891,1892])
 assert.deepEqual(bank.circuits.map(t=>t.frame),Array.from({length:20},(_,i)=>1897+(i>>1)))
 for(const t of bank.transitions)match(id+' '+t.name,t.frame,id,t.xyz)
 for(const t of bank.circuits)match(t.name,t.frame,id,t.xyz)
 assert.equal(cues.filter(c=>c.emitter===id&&c.sol===535).length,23)
 assert(!cues.some(c=>c.emitter===id&&c.sol<535))
}
if(load('data/state.json').days.length>=466){
 const bank=load(dir+'/conform/compressor.json')
 assert.deepEqual(bank,compressorTable(load('data/state.json')))
 const {firstOpen,fullyOpen,halt,contact,nominal,axis,stop,electrodes}=bank
 assert.deepEqual([firstOpen,fullyOpen,halt,contact,nominal],[1609,1614,1624,1685,1695])
 for(const [i,p] of electrodes.entries()){
  match('O02 pole '+(i+1)+' opens',firstOpen,'O02',p)
  match('O02 pole '+(i+1)+' seats',contact,'O02',p)
 }
 match('O02 limit',fullyOpen,'O02',stop)
 match('O02 blade signal',1580,'O02',axis)
 assert.equal(cues.find(x=>x.name==='O02 blade signal').stoppedDirectPeak,0)
 assert(!cues.some(c=>c.emitter==='O02'&&c.frame>=halt&&c.frame<contact))
 assert.equal(cues.filter(c=>c.emitter==='O03'&&c.frame>=halt&&c.frame<contact).length,4)
}
for(const [name,id,frame] of [['first harvest','G01',493],['fourth harvest','G04',1451]]){
 if(load('data/state.json').days.length<atFrame(frame).sol)continue
 const {x,y,z}=layout[id]
 assert.ok(atFrame(frame-1).phase<.954&&atFrame(frame).phase>=.954)
 match(name,frame,id,[x+5.02,y+.159,z+7.3595])
}
console.log(JSON.stringify({result:'PASS',cueSha256:createHash('sha256').update(fs.readFileSync(path)).digest('hex'),contacts:exact.length,exact},null,2))
