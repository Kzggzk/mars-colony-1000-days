import {frameOf,atFrame} from './timeline.js'
import {busSpec,busPose} from '../scene/bus.js'
import {anchors} from '../scene/layout.js'

// The desk reads the sol-end balance. The ganged contacts, tell-tales and
// sound use the continuous intra-sol mechanism, including the release frame.
export function busTable(state){
 const event=state.events.find(e=>e.id==='E13')
 if(!event)return null
 const id=busSpec.owner,first=frameOf(event.start),reset=frameOf(event.end+1)
 const samples=[]
 for(let f=frameOf(event.start-1);f<=frameOf(event.end+2,1);f++){
  const c=atFrame(f)
  const {gap,closed,online,delta,direction,produced,demand,close,cap}=busPose(state.days[c.sol-1],c.phase,c.seconds)
  samples.push({f,sol:c.sol,gap,closed,online,delta,direction,produced,demand,close,cap})
 }
 const open=samples.find(s=>!s.closed).f
 const bottom=samples.find(s=>s.gap>=busSpec.stroke-1e-9).f
 const seats=samples.find(s=>s.f>=reset&&s.closed).f
 const full=samples.find(s=>s.f>=seats&&s.close===s.cap).f
 const pilot=[]
 // Audible cycle monitor. No extra switching load or energy added to the model.
 for(const [start,n] of [[first-36,6],[seats+6,5]]){
  for(let i=0;i<n;i++){
   const f=start+i*6,upstream=atFrame(f).sol<617
   pilot.push({f,origin:upstream?'P06':id,xyz:upstream?anchors.P06.macro:busSpec.contacts[i%3]})
  }
 }
 return {event:event.id,id,first,reset,open,bottom,seats,full,contacts:busSpec.contacts,stops:busSpec.stops,
         generatorIds:busSpec.feeders.filter(q=>q.linked).map(q=>q.id),pilot,samples}
}
