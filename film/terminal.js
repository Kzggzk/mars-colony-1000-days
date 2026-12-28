import {frameOf,atFrame} from './timeline.js'
import {terminalPose,terminalSpec} from '../scene/terminal.js'
import {anchors} from '../scene/layout.js'

// Physical contacts and a monitoring channel. Beacon clicks sonify the two
// switched circuits. A silent LED does not radiate an impact of its own.
export function terminalTable(state){
 const ev=state.events.find(e=>e.id==='E11')
 if(!ev)return null
 const id=ev.targets[0],first=frameOf(ev.start),last=frameOf(ev.start,1),samples=[]
 for(let f=first;f<=last;f++){
  const {sol,phase,seconds}=atFrame(f)
  samples.push({f,phase,...terminalPose(sol,phase,seconds)})
 }
 const v=terminalSpec,arm=v.origin.map((n,i)=>n+[1.186,-.16,.354][i])
 const steps=[['plug','engaged',v.contact],['retainer','locked',v.detent],['armed','armed',arm]]
 const transitions=steps.map(([name,status,xyz])=>({name,frame:samples.find(t=>t[status]).f,xyz}))
 const circuits=v.beacons.flatMap(({id,left,right},i)=>[left,right].map((xyz,side)=>({
   name:id+(side?' east':' west'),frame:samples.find(t=>t.pairs>=i+1).f,xyz
 })))
 return {id,sol:ev.start,event:ev.id,first,last,origin:anchors[id].macro,transitions,circuits,samples}
}
