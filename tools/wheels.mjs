import {studio} from './studio.mjs'
import {atFrame,tc,frameOf} from '../film/timeline.js'
import {cargoKinematics,landingPose,rampSpec} from '../scene/motion.js'
import fs from 'node:fs'
const out=process.argv[2]||'.cache/wheels'
fs.mkdirSync(out,{recursive:true})
const s=await studio({w:1280,h:720}),data=[]
try{
 for(let f=frameOf(88,.72);f<=frameOf(88,1);f++){
  const a=atFrame(f),k=cargoKinematics(a.phase),v=landingPose(a.phase)
  const eye=[117.10,1.65,-26.65],at=[112,1.65,-27.55]
  const {img}=await s.grab(f,'free','D01','image/jpeg',.982,{eye,at,mm:24,aperture:9,focus:5.2})
  fs.writeFileSync(out+'/'+f+'.jpg',img)
  data.push({f,tc:tc(f),phase:a.phase,k,v})
 }
 fs.writeFileSync(out+'/contact.json',JSON.stringify({rampSpec,data},null,2)+'\n')
 console.log('wheel intervals',data.length,'max gap m',Math.max(...data.flatMap(x=>[Math.abs(x.k.front.gap),Math.abs(x.k.rear.gap)])))
}finally{await s.close()}
