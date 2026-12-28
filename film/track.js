// Camera interchange: the clock is always the original zero-based film frame.
// No external URLs, object graphs, plugins or scripts are accepted as tracks.
import {FPS,atFrame,frameOf,tc} from './timeline.js'
import {directed} from './camera.js'
import {cabinView} from '../scene/cabin.js'
export const schema='sol1000.camera.1'
export function trackFromView(state,rec,style='orbit',duration=4){
 const {frame}=rec,{target,preset,member,aboard}=rec.views[0]
 const max=frameOf(state.days.length,1)
 const last=Math.min(max,frame+duration*FPS-1,style==='cabin'?frameOf(rec.sol,1):max)
 return validateTrack(state,{schema,seed:state.seed,start:frame,last,tc:tc(frame),fps:FPS,sol:rec.sol,id:target,style,
   ...(style==='cabin'&&aboard?{crewId:member}:{}),origin:structuredClone(preset)})
}
export function validateTrack(state,track){
 const {start,last,id,origin,style,seed,fps,crewId}=track??{}
 const max=frameOf(state.days.length,1)
 const validVec=v=>Array.isArray(v)&&v.length===3&&v.every(x=>Number.isFinite(x)&&Math.abs(x)<=2000)
 const inRange=(v,lo,hi)=>Number.isFinite(v)&&v>=lo&&v<=hi
 if(track?.schema!==schema||seed!==state.seed||fps!==FPS||!Number.isInteger(start)||!Number.isInteger(last)||start<0||last<start||last>max||last-start>=FPS*6||
 !['orbit','lock','original','cabin'].includes(style)||!state.days[atFrame(start).sol-1].active.includes(id)||track.sol!==atFrame(start).sol||track.tc!==tc(start)||
 !validVec(origin?.eye)||!validVec(origin?.at)||!inRange(origin.mm,10,200)||!inRange(origin.aperture,.7,40)||!inRange(origin.focus,.005,3000)||typeof origin.section!=='boolean'||
 Math.hypot(...origin.eye.map((x,i)=>x-origin.at[i]))<.01)throw Error('轨迹格式、时码、坐标或已投运目标不符合当前工程。')
 if(origin.shiftX!==undefined&&!inRange(origin.shiftX,-18,18))throw Error('镜头水平移轴不在 36 mm 画幅内。')
 if(origin.up!==undefined){
   const v=origin.up
   if(!validVec(v)||Math.abs(Math.hypot(...v)-1)>1e-5)throw Error('机位上方向量无效。')
   const f=origin.eye.map((x,i)=>x-origin.at[i])
   if(Math.abs(f.reduce((t,a,i)=>t+a*v[i],0))/Math.hypot(...f)>.9999999)throw Error('机位视线与上方向重合。')
 }
 const take={schema,start,last,id,origin:{eye:origin.eye,at:origin.at,focus:origin.focus,mm:origin.mm,aperture:origin.aperture,section:origin.section,...(origin.shiftX!==undefined?{shiftX:origin.shiftX}:{}),...(origin.up?{up:origin.up}:{})},style,seed,fps,sol:track.sol,tc:tc(start)}
 if(style==='cabin'){
   const d=state.days[track.sol-1],slot=d.arrivals.indexOf(crewId)
   if(atFrame(last).sol!==track.sol||slot<0||!state.events.some(e=>e.start===d.sol&&e.kind==='supply'&&e.targets[0]===id))throw Error('随船轨迹必须位于该成员的接驳日。')
   take.crewId=crewId;take.slot=slot
   const fixed=clipAt(take,start)
   if(Math.hypot(...origin.eye.map((v,i)=>v-fixed.eye[i]))>1e-6||Math.hypot(...origin.at.map((v,i)=>v-fixed.at[i]))>1e-6)throw Error('机位与该乘员座位不符。')
 }
 return take
}
export function clipAt(track,frame){
 if(frame<track.start||frame>track.last||!Number.isInteger(frame))throw RangeError('Outside camera take')
 if(track.style==='original')return directed(atFrame(frame))
 if(track.style==='cabin')return cabinView(track.id,atFrame(frame).phase,track.slot,track.crewId,track.sol>=872?frame/FPS:undefined)
 const p=track.origin
 if(track.style==='lock')return p
 const t=(frame-track.start)/Math.max(1,track.last-track.start)
 const a=t*t*(3-2*t)*Math.PI/15,x=p.eye[0]-p.at[0],z=p.eye[2]-p.at[2]
 return {...p,eye:[p.at[0]+x*Math.cos(a)+z*Math.sin(a),p.eye[1],p.at[2]+z*Math.cos(a)-x*Math.sin(a)]}
}
