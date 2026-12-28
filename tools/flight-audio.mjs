// Read-only independent measurements from nozzle, feet and cabin assemblies.
// node flight-audio.mjs PATH END [CONFORM_DIR SOUND_DIR]
import {createRequire} from 'node:module'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,through,conform='.cache/conform',sound='.cache/sound']=process.argv.slice(2)
const path=k=>resolve(root,k),load=k=>JSON.parse(readFileSync(path(k))),mod=k=>import(pathToFileURL(path(k)))
const state=load('data/state.json'),assert=(x,s)=>{if(!x)throw Error(s)}
assert(state.days.length===+through,'Require exact cutoff')
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const T=createRequire(path('package.json'))('three'),v=(...a)=>new T.Vector3(...a),w=createWorld(T,state),EPS=1e-6
const file=[join(conform,'plume.json'),join(conform,'landings.json'),join(sound,'flight.json'),join(sound,'sound-cues.json')]
const [plume,landings,air,cues]=file.map(load)
const xyz=(o,a)=>a.clone().applyMatrix4(o.matrixWorld)
const shells=(g,limit)=>{
 const all=[]
 for(const m of g.children.filter(x=>x.isMesh)){
  const p=m.geometry.attributes.position
  for(let i=0;i<p.count;i++){
   const a=v().fromBufferAttribute(p,i).applyMatrix4(m.matrix)
   if(a.y<limit)all.push(a)
  }
 }
 return all
}
function four(pts){
 const result=[]
 for(const dx of [-1,1])for(const dz of [-1,1]){
  const box=new T.Box3().setFromPoints(pts.filter(a=>dx*a.x>0&&dz*a.z>0))
  assert(!box.isEmpty(),'missing nozzle or foot quadrant')
  result.push(box.getCenter(v()))
 }
 return result
}
const byEvent={}
let index=0
for(const e of state.events.filter(e=>e.kind==='supply')){
 const [pad]=e.targets,ship=w.vehicles.get(pad),land=w.objects.get(pad),feet=ship.getObjectByName('D • unsprung pads'),body=ship.getObjectByName('D • sprung cabin'),cover=ship.getObjectByName('D • pressure shell')
 const jet=ship.children.find(g=>g.isGroup&&!g.name&&g.children.length===1)
 const rims=four(shells(cover,.82)),centre=rims.reduce((p,q)=>p.add(q),v()).multiplyScalar(.25)
 const soles=four(shells(feet,.22)),deck=land.children.filter(m=>m.isMesh)
 const from=frameOf(e.start),to=frameOf(e.start,1),log=landings[e.id]
 const q=byEvent[e.id]={pad,from,to,frames:0,nozzleErrorM:0,maxDistanceErrorM:0,maxPanError:0,maxAirErrorS:0,maxSlopeError:0,maxFootErrorM:0,firstGround:null,firstJetOff:null,cuts:[],framesInside:0}
 let prev=null
 for(let f=from;f<=to;f++,index++){
  const t=atFrame(f),cam=directed(t),d=state.days[t.sol-1],a=air[index],p=plume[index]
  w.update(d,t.seconds,{eye:cam.eye,phase:t.phase,quality:'film',selected:t.shot.target,section:!!cam.section})
  const at=xyz(cover,centre),ear=v(...cam.eye),delta=at.clone().sub(ear),dir=v(...cam.at).sub(ear),dist=delta.length()
  const pan=Math.max(-.85,Math.min(.85,1.5*(-dir.z*delta.x+dir.x*delta.z)/(Math.hypot(dir.x,dir.z)*dist)))
  const inside=body.getObjectByName('D • cabin liner').visible,cut=!prev||prev.rig!==a.rig
  assert(d.sol===e.start&&p.f===f&&a.frame===f&&p.id===pad&&p.event===e.id&&a.event===e.id&&t.shot.rig===a.rig&&a.rig===p.rig,'mapping f'+f)
  assert(inside===(a.rig==='cabin')&&a.occlusion>=Number(inside),'listener f'+f)
  assert(jet.visible===p.thrust&&p.thrust===a.thrust,'plume mismatch f'+f)
  if(!jet.visible&&q.firstJetOff===null)q.firstJetOff=f
  assert(ear.distanceTo(v(...a.listener))<EPS&&ear.distanceTo(v(...p.ear))<EPS,'ear '+f)
  q.nozzleErrorM=Math.max(q.nozzleErrorM,at.distanceTo(v(...a.xyz)),at.distanceTo(v(...p.xyz)))
  q.maxDistanceErrorM=Math.max(q.maxDistanceErrorM,Math.abs(a.distance_m-dist))
  q.maxPanError=Math.max(q.maxPanError,Math.abs(a.azimuth_pan-pan),Math.abs(a.received_pan-pan*(inside?.4:1)))
  q.maxAirErrorS=Math.max(q.maxAirErrorS,Math.abs(a.air_s-dist/240))
  const slope=cut?0:(dist-prev.dist)*24/240
  q.maxSlopeError=Math.max(q.maxSlopeError,Math.abs(slope-a.pathSlope))
  if(cut)q.cuts.push({f,rig:a.rig,dist,delayS:a.air_s,pathSlope:a.pathSlope,occlusion:a.occlusion})
  if(inside)q.framesInside++
  prev={rig:a.rig,dist}
  const gaps=soles.map(s=>{
   const u=xyz(feet,s),h=new T.Raycaster(v(u.x,.60,u.z),v(0,-1,0),0,.65).intersectObjects(deck,false)[0]
   assert(h,'pad below foot f'+f)
   return u.y-h.point.y
  })
  assert(Math.min(...gaps)>-EPS,'pad penetration f'+f)
  if(Math.min(...gaps)<EPS){
   assert(Math.max(...gaps)<EPS,'asynchronous foot contact f'+f)
   if(q.firstGround===null){
    q.firstGround=f
    const impacts=cues.filter(x=>x.name.startsWith(e.id+' strut '))
    assert(impacts.length===4&&impacts.every(x=>x.frame===f&&x.emitter===pad),'impact timing '+e.id)
    for(const foot of soles){
     const s=xyz(feet,foot)
     q.maxFootErrorM=Math.max(q.maxFootErrorM,Math.min(...impacts.map(x=>s.distanceTo(v(...x.source_xyz_m)))))
    }
   }
  }
  q.frames++
 }
 assert(q.firstGround===log.touch&&q.firstJetOff===log.touch,'touchdown '+e.id)
 for(const [k,x] of Object.entries(q))if(/Error/.test(k))assert(x<EPS,e.id+' '+k+' '+x)
}
assert(index===air.length&&index===plume.length,'extra or missing flight samples')
const sha256=Object.fromEntries([...file,'data/state.json','scene/pad.js','scene/crew.js','scene/cabin.js','film/timeline.js','film/camera.js','ui/render.js','tools/mix.py'].map(k=>[k,createHash('sha256').update(readFileSync(path(k))).digest('hex')]))
console.log(JSON.stringify({result:'PASS',frames:index,bounds:EPS,byEvent,sha256},null,2))
w.dispose()
