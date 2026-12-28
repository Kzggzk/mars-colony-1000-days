// T01 outer latch and return relay commissioning. Never opens the pressure door.
import {finaleSpec as F,finalePose} from '../scene/finale.js'
import {latchSpec,latchPose} from '../scene/latch.js'
import {atFrame,frameOf,FPS} from './timeline.js'
import {lockTable} from './lock.js'
const SR=48000
export function finaleTable(state) {
 const day=state.days[999]
 if(!day)return null
 const start=frameOf(1000),last=frameOf(1000,1)
 const [guide,catcher,settled]=lockTable()
 const cues=[]
 function pulse(name,id,at,point,shape,gain,mass,kind){
   const emissionSample=Math.round(at*SR),nearest=Math.round(emissionSample*FPS/SR),firstExposure=Math.ceil(emissionSample*FPS/SR)
   if(Math.abs(emissionSample/SR-at)>1e-12||atFrame(nearest).sol!==1000||!day.active.includes(id))throw Error('Final clock or site '+name)
   cues.push({name,emitter:id,t:emissionSample/SR,emissionSample,nearest,firstExposure,xyz:point,shape,gain,mass,kind})
 }
 for(const [j,p] of F.relays.entries()){
   pulse(p.id+' outward',p.id,p.at,p.point,'relay',.485+.018*j,1.23-.047*j,'out')
   pulse(p.id+' repeat',F.receiver,p.echoAt,p.echo,'relay',.135-.006*j,.86+.038*j,'in')
 }
 pulse('P10 array answer',F.reply.id,F.reply.at,F.reply.point,'foot',.94,2.75,'answer')
 pulse('T01 withdraw','T01',F.release,F.contactPoint,'steel',.074,.96,'bolt')
 pulse('T01 final guide','T01',F.guide,guide.xyz,guide.shape,.087,1,'bolt')
 pulse('T01 final contact','T01',F.contact,catcher.xyz,catcher.shape,catcher.gain,1,'bolt')
 pulse('T01 final settle','T01',F.settle,settled.xyz,settled.shape,.108,1,'bolt')
 cues.sort((a,b)=>a.emissionSample-b.emissionSample)
 const path=[]
 for(let f=start;f<=last;f++){
   const c=atFrame(f),motion=finalePose(day,c.seconds),lock=latchPose(motion.latchSeconds)
   if(!motion.sealed||c.sol!==1000||lock.gap<0||lock.gap>latchSpec.stroke+1e-9)throw Error('Outer interlock geometry')
   path.push({f,signals:motion.signals,answer:motion.answered,returns:motion.echoes,elapsed:motion.latchSeconds,
     gap:lock.gap,angle:lock.lever,locked:lock.locked,sealed:motion.sealed})
 }
 return {sol:1000,start,last,relays:F.relays,reply:F.reply,cues,path}
}
