// Sample the same kinematic model as the picture. Film frames (not arbitrary
// percentages of the shot's edit length) are the clock for mechanical impacts.
import {atFrame,frameOf} from './timeline.js'
import {landingPose,cargoKinematics,rampSpec} from '../scene/motion.js'
import {layout} from '../scene/layout.js'
export function touchdown(event){
 const id=event.targets[0],pad=layout[id],a=frameOf(event.start),b=frameOf(event.start,1)
 const samples=Array.from({length:b-a+1},(_,i)=>{
   const f=a+i,phase=atFrame(f).phase
   return {f,phase,...landingPose(phase),cargo:cargoKinematics(phase)}
 })
 const ground=samples.find(s=>s.altitude<1e-12)
 const compression=samples.filter(s=>s.f>=ground.f).reduce((a,b)=>a.suspension<b.suspension?a:b)
 const settled=samples.find(s=>s.f>compression.f&&Math.abs(s.suspension)<1e-12)
 const gate=samples.find(s=>s.gate>=Math.PI/2+rampSpec.angle-1e-12)
 const pallet=samples.find(s=>s.cargo.progress>=1-1e-12)
 const opening=samples.find(s=>s.gate>1e-9).f
 const roll=samples.find(s=>s.cargo.progress>1e-10).f
 const axles=['front','rear'].map(key=>{
   const pose=samples.find(s=>s.cargo[key].surface==='apron')
   const arc=pose.cargo[key]
   return {key,f:pose.f,xyz:[pad.x,arc.contactY,pad.z+arc.contactZ]}
 })
 const toeZ=rampSpec.hingeZ+rampSpec.length*Math.cos(rampSpec.angle)
 const feet=Array.from({length:4},(_,i)=>{
    const t=Math.PI/4+i*Math.PI/2
    return [pad.x+Math.sin(t)*5.27,rampSpec.padY,pad.z+Math.cos(t)*5.27]
 })
 return {id,event:event.id,sol:event.start,opening,roll,axles,touch:ground.f,feet,compress:compression.f,travel_m:-compression.suspension,rebound:settled.f,ramp:gate.f,toe:[pad.x,rampSpec.padY,pad.z+toeZ],stop:pallet.f,pallet:[pad.x,pallet.cargo.y,pad.z+pallet.cargo.z]}
}
export function landingTable(state){
 return Object.fromEntries(state.events.filter(e=>e.kind==='supply').map(e=>[e.id,touchdown(e)]))
}
