// Output is an authorization to exit. It is not a second arrival or
// a claim that the passengers have already moved to their homes.
import {frameOf,atFrame} from './timeline.js'
import {permitSpec as firstSpec,lastPermitSpec,permitPose} from '../scene/permit.js'
import {touchdown} from './contact.js'

export function lastPermitTable(state){return permitTable(state,lastPermitSpec)}
export function permitTable(state,permitSpec=firstSpec){
 const ev=state.events.find(e=>e.id===permitSpec.event)
 if(!ev)return null
 const d=state.days[ev.start-1],{id,ramp,stop}=touchdown(ev),exit=frameOf(ev.start,permitSpec.end)
 const path=[]
 for(let f=frameOf(ev.start);f<=frameOf(ev.start,1);f++){
   const c=atFrame(f),k=permitPose(c.phase)
   if(k.parked!==(f>=stop)||k.permitted!==(f>=exit)||k.gap<0||k.gap>permitSpec.stroke||k.permitted!==(k.gap===0))throw Error('Premature exit '+f)
   path.push({f,phase:c.phase,...k})
 }
 if(path.find(p=>p.permitted).phase!==permitSpec.end||stop<=ramp||exit<=stop||
   path.find(p=>p.parked).phase!==permitSpec.start||ev.people!==d.arrivals.length||
   ev.people!==permitSpec.lights.length||ev.people!==permitSpec.sides.length)throw Error('Unregistered occupant or mechanical clock')
 const {face,contact,sides,lights,stroke}=permitSpec
 return {id,event:ev.id,sol:ev.start,ramp,stop,exit,crew:d.arrivals,face,stroke,contact,sides,lights,path}
}
