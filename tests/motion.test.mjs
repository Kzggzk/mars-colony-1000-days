import {cargoKinematics,landingPose,rampSpec} from '../scene/motion.js'
import {test} from 'node:test'
import {strict as assert} from 'node:assert'
import {atFrame,frameOf} from '../film/timeline.js'
import fs from 'node:fs'
const flights=JSON.parse(fs.readFileSync('data/state.json')).events.filter(e=>e.kind==='supply')
// Independent distance to the *finite* surfaces, including both ends of the ramp.
function gap({y,z}){
 let min=Infinity
 const path=[[-2,2.32],[3.16,2.32],[3.16+Math.sqrt(3.30**2-(2.32-.2145)**2),.2145],[20,.2145]]
 for(let i=1;i<path.length;i++){
   const [z1,y1]=path[i-1],[z2,y2]=path[i],dy=y2-y1,dz=z2-z1
   const u=Math.min(1,Math.max(0,((y-y1)*dy+(z-z1)*dz)/(dy*dy+dz*dz)))
   min=Math.min(min,Math.hypot(y-y1-u*dy,z-z1-u*dz))
 }
 return min-.1425
}
function check(t){
 const {rear,front,progress}=cargoKinematics(t)
 for(const v of [rear,front])assert.ok(Math.abs(gap(v))<1e-8,JSON.stringify([v,t,gap(v)]))
 assert.ok(Math.abs(Math.hypot(rear.y-front.y,front.z-rear.z)-.74)<1e-8)
 if(progress>0){const l=landingPose(t);assert.ok(l.gate>=Math.PI/2+rampSpec.angle-1e-8);assert.ok(l.altitude===0&&Math.abs(l.suspension)<1e-9)}
}
test('each wheel contacts a finite support and the wheelbase remains rigid',()=>{
 for(let i=0;i<=10000;i++)check(.75+.25*i/10000)
 for(const e of flights) for(let f=frameOf(e.start);f<=frameOf(e.start,1);f++)check(atFrame(f).phase)
})
