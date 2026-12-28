// T01 mechanical chronology and film visibility from actual geometry.
// No latchPose, latchSpec, userData or authored contact times imported.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(state.days.length===+end&&+end>=750,'exact state after gate 750')
const files=['data/state.json','scene/habitat.js','scene/index.js','scene/kit.js','scene/latch.js','film/timeline.js','film/camera.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),tent=w.objects.get('T01'),latch=tent.getObjectByName('T01 • latch'),part=x=>latch.getObjectByName('T01 • '+x)
const keeper=part('keeper'),slide=part('tongue'),pin=part('cam follower'),disk=part('eccentric'),handle=part('hand lever'),lamp=part('latched'),red=part('released'),glass=part('polished face')
const cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),eps=1e-6
const world=(g,x=0,y=0,z=0)=>v(x,y,z).applyMatrix4(g.matrixWorld)
const issue=[],complain=(ok,k,...details)=>{if(!ok)issue.push({k,details})}
const stats={checks:0,rays:0,bearingSamples:0,maxContactSkewM:0,maxPinRailGapM:0,maxAxialGapM:0,maxRadiusErrorM:0,thrustSamples:0,maxThrustGapM:0,maxMirrorErrorM:0,minMirrorFacePixel:1e6,seatLEDsSeen:0,minLEDSeen:7,visibleSlideFrames:0,visibleContactCenter:0,peakFlexRad:0}
const rayHit=(p,d,g)=>{
 ray.set(p,d);stats.rays++
 const h=ray.intersectObject(g,true)[0]
 test(h,'ray miss '+g.name+' '+p.toArray()+' '+d.toArray())
 return h.point
}
const snapshots=[],old=new Map()
const max=(k,x)=>{stats[k]=Math.max(stats[k],Math.abs(x))}
const angle=g=>Math.atan2(g.matrix.elements[1],g.matrix.elements[0])
const apex=glass.geometry.attributes.position
let center=v(0,0,-1),rad=0
for(let i=0;i<apex.count;i++){
 const p=v().fromBufferAttribute(apex,i)
 rad=Math.max(rad,Math.hypot(p.x,p.y));if(p.z>center.z)center=p
 const r=Math.hypot(p.x,p.y,.141+p.z);max('maxMirrorErrorM',r-.141)
}
function measure(time,watch,forward){
 const f=Math.round(time*24),t=atFrame(f),c=directed(t)
 test(t.sol===1,'day outside opening')
 w.update(state.days[0],time,{phase:time*24/71,quality:'film',eye:c.eye,selected:'T01'})
 const gaps=[],fixed=[],mobile=[]
 for(const dy of [-.018,0,.018])for(const dz of [-.007,0,.007]){
  const fx=rayHit(world(latch,.18,dy,.179+dz),v(1,0,0),keeper)
  const mx=rayHit(world(latch,.442,dy,.179+dz),v(-1,0,0),slide)
  fixed.push(fx);mobile.push(mx);gaps.push(fx.x-mx.x);stats.bearingSamples++
 }
 const centerGap=gaps[4],seated=centerGap<=1e-12
 max('maxContactSkewM',Math.max(...gaps)-Math.min(...gaps))
 complain(Math.min(...gaps)>=-eps,'penetration',time,gaps)
 complain(lamp.visible===seated&&red.visible!==seated,'LED',time,centerGap)
 const actual=pin.getWorldPosition(v()),pivot=latch.getWorldPosition(v())
 max('maxRadiusErrorM',actual.distanceTo(pivot)-.104)
 const q=actual.clone();q.z+=.18
 for(const s of [-1,1]){
  const side=rayHit(q,v(s,0,0),slide),roller=rayHit(q.clone().add(v(s*.055,0,0)),v(-s,0,0),pin)
  max('maxPinRailGapM',side.x-roller.x)
 }
 const rear=rayHit(actual.clone().add(v(.001,0,.22)),v(0,0,1),disk),fwd=rayHit(actual.clone().add(v(.001,0,.251)),v(0,0,-1),pin)
 max('maxAxialGapM',rear.z-fwd.z)
 for(let j=0;j<16;j++){
   const a=j*Math.PI/8+.004
   const x=.118*Math.cos(a),y=.118*Math.sin(a)
   const plate=rayHit(world(latch,x,y,.2251),v(0,0,-1),part('escutcheon'))
   const crank=rayHit(world(latch,x,y,.2249),v(0,0,1),disk)
   max('maxThrustGapM',crank.z-plate.z);stats.thrustSamples++
 }
 max('peakFlexRad',angle(handle)-angle(disk))
 const touch=rayHit(world(handle,.145,0,.29),v(0,0,-1),handle)
 const followerEdge=rayHit(q.clone().add(v(.05,0,-.001)),v(-1,0,0),pin)
 const record={time,crank:angle(disk),grip:angle(handle),gapM:centerGap,closed:seated,contact:fixed[4].toArray(),tip:mobile[4].toArray(),follower:actual.toArray(),followerEdge:followerEdge.toArray(),handgripFront:touch.toArray()}
 const stamp=JSON.stringify(record)
 if(forward){
  old.set(time,stamp)
  if(watch||[.42,.88,1.047,42239/48000].includes(time))snapshots.push(record)
 }else complain(old.get(time)===stamp,'seek',time)
 stats.checks++
 if(!watch)return
 viewMatrix(T,cam,c,16/9)
 const blocks=[]
 for(const g of [tent,...w.crewObjects.values()])if(g.visible)g.traverseVisible(m=>{if(m.isMesh)blocks.push(m)})
 const proj=q=>q.clone().project(cam)
 const seen=(p,g)=>{
  const a=proj(p)
  if(Math.max(Math.abs(a.x),Math.abs(a.y),Math.abs(a.z))>=1)return false
  const eye=cam.getWorldPosition(v())
  ray.set(eye,p.clone().sub(eye).normalize());stats.rays++
  const h=ray.intersectObjects(blocks,false)[0]
  return !!h&&(h.object===g||h.object.parent===g)
 }
 const LED=seated?lamp:red
 let visible=0
 for(let j=-3;j<=3;j++)visible+=+seen(world(LED,.082+.031*j,-.185,.161),LED)
 record.leds=visible
 if(f<=30){stats.seatLEDsSeen+=visible;stats.minLEDSeen=Math.min(stats.minLEDSeen,visible)}
 record.visibleKeeper=seen(fixed[4],keeper)
 record.visibleSlide=seen(mobile[4],slide)
 const cap=glass.localToWorld(center.clone())
 record.visibleCrown=seen(cap,glass)
 const left=proj(world(latch,-rad,0,.31)),right=proj(world(latch,rad,0,.31))
 record.mirrorPx=(right.x-left.x)*640
 stats.minMirrorFacePixel=Math.min(stats.minMirrorFacePixel,record.mirrorPx)
 if(record.visibleSlide)stats.visibleSlideFrames++
 if(record.visibleKeeper)stats.visibleContactCenter++
}
const times=[...new Set([...Array.from({length:72},(_,i)=>i/24),...Array.from({length:4*27},(_,i)=>i/96),.42,42239/48000,.88,1.047])].sort((a,b)=>a-b)
for(const t of times)measure(t,Number.isInteger(t*24),true)
for(const t of times.toReversed())measure(t,false,false)
const first=snapshots.find(z=>z.closed),last=snapshots.at(-1)
complain(first.time===.88&&last.closed,'time of closure',first.time)
complain(snapshots.every((r,i)=>!i||r.gapM<=snapshots[i-1].gapM+eps),'reopening')
for(const k of ['maxContactSkewM','maxPinRailGapM','maxAxialGapM','maxRadiusErrorM','maxMirrorErrorM','maxThrustGapM'])complain(stats[k]<eps,k,stats[k])
const rebound=snapshots.filter(r=>r.time>.88&&r.time<1.047)
complain(rebound.every(z=>Math.abs(z.crank)<eps)&&rebound.some(z=>z.grip<0)&&rebound.some(z=>z.grip>0),'damping')
complain(stats.minLEDSeen===7,'indicator sighting')
complain(Math.abs(last.grip)<eps&&last.visibleCrown,'end state')
for(const k of files)test(hashes[k]===sha(k),'changed '+k)
w.dispose()
console.log(JSON.stringify({result:issue.length?'FAIL':'PASS',hashes,stats,issue,snapshots},null,2))
process.exitCode=issue.length?1:0
