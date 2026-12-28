// Real mounted tag: test backing against both cases, clearance to door,
// screen rays and relative motion. No pose helper imports.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end,event='E12']=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,msg)=>{if(!ok)throw Error(msg)},eps=1e-6
check(state.days.length===+end&&+end>=600,'exact exported prefix')
const files=['data/state.json','scene/layout.js','scene/pad.js','scene/motion.js','scene/index.js','scene/cabin.js','film/camera.js','film/timeline.js','ui/render.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),prior=cam.clone(),ray=new T.Raycaster(),bx=new T.Box3()
const e=state.events.find(e=>e.id===event)
check(e?.kind==='supply'&&e.start<=+end,'not a flight')
const ship=w.vehicles.get(e.targets[0]),cart=ship.getObjectByName('Cargo pallet'),tag=cart.getObjectByName('D02 • batch '+event),shell=ship.getObjectByName('D • pressure shell')
check(tag&&tag.userData.eventId===e.id&&tag.userData.flightTotalKg===e.food&&tag.userData.flightPassengers===e.people,'wrong tag')
const cartMeshes=cart.children.filter(o=>o.isMesh),tagMeshes=tag.children.filter(o=>o.isMesh)
const skin=shell.children.filter(o=>o.isMesh),caseMeshes=cartMeshes.filter(m=>/Cargo (upper|lower) case/.test(m.name))
const pos=(g,x,y,z)=>v(x,y,z).applyMatrix4(g.matrixWorld),direct=(g,x,y,z)=>v(x,y,z).transformDirection(g.matrixWorld)
const view=(q,sceneCam=cam)=>{const a=q.clone().project(sceneCam);return v(480*(1+a.x),270*(1-a.y),0)}
const stats={frames:0,mountRays:0,doorRays:0,sightRays:0,maxMountGapM:0,minClearanceM:Infinity,maxCentreDriftPx:0,minTagWidthPx:Infinity,maxTagWidthPx:0,projections:[]}
const first=frameOf(e.start),last=frameOf(e.start,1),issues=[]
const points=tagMeshes.flatMap(m=>{
 const p=m.geometry.attributes.position
 return Array.from({length:p.count},(_,i)=>v().fromBufferAttribute(p,i).applyMatrix4(m.matrix))
})
const samples=[]
for(let x=-5;x<=5;x++)for(let y=-3;y<=3;y++)samples.push(v(.06*x,.083*y,.003))
let prev=null,prevN=0
for(let f=first;f<=last;f++){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 w.update(d,t.seconds,{quality:'film',eye:c.eye,phase:t.phase,selected:t.shot.target,section:!!c.section});viewMatrix(T,cam,c,16/9)
 stats.frames++
 if(!ship.visible||!cart.visible||!tag.visible||cart.children.filter(m=>m.name.startsWith('D02 • batch ')&&m.visible).length!==1)issues.push(['manifest not unique',f])
 for(const z of [-.27,0,.27])for(const y of [.714,.811,1.166,1.249]){
   ray.set(pos(cart,.795,y,z),direct(cart,-1,0,0))
   const face=ray.intersectObjects(caseMeshes,false)[0]
   ray.set(pos(cart,.68,y,z),direct(cart,1,0,0))
   const backing=ray.intersectObjects(tagMeshes,false)[0]
   stats.mountRays+=2
   check(face&&backing,'case or mount not found '+f)
   stats.maxMountGapM=Math.max(stats.maxMountGapM,face.point.distanceTo(backing.point))
 }
 const included=points.map(q=>q.clone().applyMatrix4(tag.matrixWorld)).filter(p=>p.z-ship.parent.position.z<3.35)
 if(included.length){
   const extreme=new T.Box3().setFromPoints(included)
   for(let j=0;j<=4;j++)for(let k=0;k<=4;k++){
     const y=extreme.min.y+(extreme.max.y-extreme.min.y)*j/4,z=extreme.min.z+(extreme.max.z-extreme.min.z)*k/4
     ray.set(v(ship.parent.position.x,y,z),v(1,0,0))
     const hit=ray.intersectObjects(skin,false)[0]
     stats.doorRays++
     if(hit)stats.minClearanceM=Math.min(stats.minClearanceM,hit.point.x-extreme.max.x)
   }
 }
 if(t.shot.rig!=='billSide')continue
 const all=[]
 for(const o of [...w.objects.values(),...w.crewObjects.values()])if(o.visible)o.traverseVisible(m=>{if(m.isMesh)all.push(m)})
 let seen=0,onlyStatic=0,relative=0
 for(const q of samples){
   const world=q.clone().applyMatrix4(tag.matrixWorld),pixel=view(world)
   if(pixel.x<0||pixel.x>=960||pixel.y<0||pixel.y>=540)continue
   ray.setFromCamera({x:pixel.x/480-1,y:1-pixel.y/270},cam)
   const hit=ray.intersectObjects(all,false)[0]
   if(hit&&hit.object.parent===tag)seen++
   stats.sightRays++
   if(prev){
     onlyStatic=Math.max(onlyStatic,pixel.distanceTo(view(world,prior)))
     relative=Math.max(relative,pixel.distanceTo(view(q.clone().applyMatrix4(prev),prior)))
   }
 }
 if(seen!==samples.length)issues.push(['tag occluded',f,seen])
 const center=view(pos(tag,0,0,0)),width=view(pos(tag,-.35,0,0)).distanceTo(view(pos(tag,.35,0,0)))
 const centreDrift=prev?center.distanceTo(prevN):0
 stats.minTagWidthPx=Math.min(stats.minTagWidthPx,width)
 stats.maxTagWidthPx=Math.max(stats.maxTagWidthPx,width)
 stats.maxCentreDriftPx=Math.max(stats.maxCentreDriftPx,centreDrift)
 stats.projections.push({f,seen,width,centreDrift,onlyStatic,relative})
 prevN=center;prev=tag.matrixWorld.clone();prior.copy(cam)
}
if(stats.minClearanceM<=0||!Number.isFinite(stats.minClearanceM)||stats.maxMountGapM>eps||!stats.projections.length)issues.push(['contact or clearance',stats.maxMountGapM,stats.minClearanceM,stats.projections.length])
for(const k of files)check(hashes[k]===sha(k),'source changed '+k)
w.dispose()
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',through:+end,event,first,last,hashes,stats,issues},null,2))
process.exitCode=issues.length?1:0
