import {atFrame,frameOf} from './timeline.js'
import {compressorPose,compressorSpec} from '../scene/oxygen.js'
import {anchors} from '../scene/layout.js'
import {directed} from './camera.js'

// The motor signal follows blade angle and actual contact geometry. Audio
// never uses the network's production as a proxy for one compressor output.
export function compressorTable(state){
 const event=state.events.find(e=>e.id==='E09')
 if(!event)return null
 const id=event.targets[0],rec=state.modules.find(r=>r.id===id),a=anchors[id]
 const samples=[]
 for(let f=frameOf(event.start)-28;f<frameOf(466);f++){
   const clock=atFrame(f),day=state.days[clock.sol-1]
   const pose=compressorPose(rec,event,day,clock.seconds,{offline:day.offline.includes(id),phase:clock.phase})
   samples.push({f,sol:day.sol,rig:clock.shot.rig,eye:directed(clock).eye,...pose})
 }
 const {offset,stroke}=compressorSpec
 const firstOpen=samples.find(s=>!s.closed).f
 const fullyOpen=samples.find(s=>s.gap>=stroke-1e-9).f
 const halt=samples.find(s=>s.speed<1e-9).f
 const contact=samples.find(s=>s.f>halt&&s.closed).f
 const nominal=samples.find(s=>s.f>contact&&s.speed>=1-1e-9).f
 const electrodes=[-offset,offset].map(dx=>a.breaker.map((x,i)=>i?x:x+dx))
 const stop=a.breaker.map((x,i)=>i===1?x-stroke:x)
 return {id,event:event.id,firstOpen,fullyOpen,halt,contact,nominal,blades:8,axis:a.axis,electrodes,stop,samples}
}
