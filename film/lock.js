// The event record is continuous. At 24 fps the first fully seated
// exposure is f22, after contact at t=.880 s (48 kHz sample 42240).
import {latchSpec as spec,latchPose} from '../scene/latch.js'
const {axis:[x,y,z],guide,contactTime,settle,contact}=spec
const a=latchPose(guide)
export function lockTable(){
 return [
   ['guide',guide,'relay',[x+a.px+spec.followerR,y+a.py,z+.179],.117],
   ['contact',contactTime,'clamp',contact,.438],
   ['settle',settle,'steel',[x+.145,y,z+.277],.119]
 ].map(([name,t,shape,xyz,gain])=>({name:'T01 '+name,t,shape,xyz,gain,
  sample:Math.round(t*48000),nearest:Math.round(t*24),visible:Math.ceil(t*24)}))
}
