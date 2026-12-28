// Four shoes meet the underside simultaneously. The retaining jaw then
// closes around the right forward edge of the stationary cargo platform.
import {receiptSpec as r,receiptPose} from '../scene/receipt.js'
import {frameOf,atFrame} from './timeline.js'
import {touchdown} from './contact.js'
export function receiptTable(state){
 const event=state.events.find(e=>e.id===r.event)
 if(!event)return null
 const stop=touchdown(event).stop,seat=frameOf(event.start,r.lifting[1]),lock=frameOf(event.start,r.locking[1])
 const path=[]
 for(let f=stop;f<=frameOf(event.start,1);f++){
   const c=atFrame(f),pose=receiptPose(c.phase)
   if(!Number.isFinite(pose.angle))throw Error('Invalid clamp angle')
   path.push({f,phase:c.phase,...pose,angle:pose.angle===0?0:pose.angle})
 }
 if(path.find(v=>v.engaged)?.f!==seat||path.find(v=>v.locked)?.f!==lock||
    path[0].lift!==0||path[0].phase!==r.lifting[0]||
    path.find(v=>v.locked).phase!==r.locking[1]||
    path.find(v=>v.engaged).phase!==r.lifting[1])throw Error('Contact out of phase')
 return {event:event.id,sol:event.start,id:r.pad,stop,seat,lock,shoes:r.shoes,pivot:r.pivot,jaw:r.jaw,flightKg:event.food,path}
}
