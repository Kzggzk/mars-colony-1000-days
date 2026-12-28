import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {landingTable} from '../film/contact.js'
import {atFrame} from '../film/timeline.js'
import {landingPose,cargoKinematics,rampSpec} from '../scene/motion.js'
const state=JSON.parse(readFileSync(new URL('../data/state.json',import.meta.url)))
const contacts=landingTable(state)
const pose=f=>landingPose(atFrame(f).phase), cargo=f=>cargoKinematics(atFrame(f).phase)
for(const e of state.events.filter(e=>e.kind==='supply')){
 test(e.id+' contact, compression, rebound, ramp and wheels',()=>{
   const r=contacts[e.id]
   assert.equal(r.id,e.targets[0])
   if(e.id==='E02')assert.equal(r.touch,594)
   if(e.id==='E04')assert.equal(r.touch,844)
   assert.equal(r.feet.length,4)
   assert.equal(new Set(r.feet.map(p=>p.join(','))).size,4)
   for(const p of r.feet)assert.equal(p[1],rampSpec.padY)
   assert.ok(pose(r.touch-1).altitude>0)
   assert.equal(pose(r.touch).altitude,0)
   assert.ok(r.touch<=r.compress&&r.compress<r.rebound&&r.rebound<=r.ramp&&r.ramp<r.stop)
   assert.ok(r.travel_m>0&&r.travel_m<.14)
   for(let f=r.touch;f<=r.stop;f++){
      assert.equal(atFrame(f).sol,e.start)
      assert.equal(pose(f).altitude,0)
      assert.ok(pose(f).suspension>=-r.travel_m)
      if(f>=r.rebound)assert.ok(Math.abs(pose(f).suspension)<1e-12)
   }
   const theta=Math.PI/2+rampSpec.angle
   assert.ok(pose(r.ramp-1).gate<theta-1e-12&&Math.abs(pose(r.ramp).gate-theta)<1e-12)
   assert.equal(cargo(r.ramp).progress,0)
   assert.ok(cargo(r.stop-1).progress<1)
   const park=cargo(r.stop)
   assert.equal(park.progress,1)
   for(const wheel of [park.rear,park.front]){
     assert.equal(wheel.surface,'apron')
     assert.ok(Math.abs(wheel.gap)<1e-8)
   }
 })
}
