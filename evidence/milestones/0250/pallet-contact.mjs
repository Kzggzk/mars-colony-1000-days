// Independent contacts on the instrumented cargo meshes. Only E02/E04 at Sol 250.
import {createRequire} from 'node:module'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const root=resolve(process.argv[2]||'.'), path=k=>join(root,k), mod=k=>import(pathToFileURL(path(k)).href)
const {createWorld}=await mod('scene/index.js'),{atFrame}=await mod('film/timeline.js')
const T=createRequire(path('package.json'))('three'),vec=(...q)=>new T.Vector3(...q)
const source=JSON.parse(readFileSync(path('data/state.json')))
if(source.days.length!==250)throw Error('Require exact Sol 250')
const world=createWorld(T,source),cart=world.vehicles.get('D01').getObjectByName('Cargo pallet')
const deck=cart.children.filter(m=>m.isMesh)
const sha=k=>createHash('sha256').update(readFileSync(path(k))).digest('hex')
const seen=new Map(), report={sha256:Object.fromEntries(['scene/pad.js','scene/motion.js','scene/kit.js','data/state.json'].map(k=>[k,sha(k)])),frames:0,probes:{},overheadM:Infinity},errors=[]
const eps=1e-6
function find(part){
 if(!seen.has(part)){
  const named=cart.getObjectByName('Cargo '+part)
  if(!named)throw Error('Missing '+part)
  const nodes=named.isMesh?deck.filter(m=>m.name===named.name):named.children.filter(m=>m.isMesh)
  seen.set(part,nodes)
 }
 return seen.get(part)
}
const project=(part,point,dir)=>{
 const ray=new T.Raycaster(cart.localToWorld(point.clone()),dir.clone().transformDirection(cart.matrixWorld))
 const p=ray.intersectObjects(find(part),false)[0]?.point
 if(!p)throw Error('no hit '+part+' '+point.toArray()+' '+dir.toArray())
 return cart.worldToLocal(p)
}
function contact(label,a,b){
 const d=a.distanceTo(b),bucket=report.probes[label]??={pairs:0,maxAbsErrorM:0}
 bucket.pairs++;bucket.maxAbsErrorM=Math.max(bucket.maxAbsErrorM,d)
 if(d>eps&&!errors.includes(label))errors.push(label)
}
function joinFaces(a,b,x,y,z){
 const top=project(a,vec(x,y+.006,z),vec(0,-1,0)),bottom=project(b,vec(x,y-.006,z),vec(0,1,0))
 contact(a+' / '+b,top,bottom)
}
for(const [lo,hi] of [[552,623],[816,863]])for(let f=lo;f<=hi;f++){
 const {shot,seconds,sol,phase}=atFrame(f)
 world.update(source.days[sol-1],seconds,{selected:shot.target,phase,quality:'film'})
 report.frames++
 for(const sx of [-1,1])for(const sz of [-1,1]){
  const x=sx*.593304,z=sz*.277
  joinFaces('deck','foot pads',x,.190,z)
  joinFaces('foot pads','lower case',x,.207224,z)
  joinFaces('lower case','stack pads',x,.966776,z)
  joinFaces('stack pads','upper case',x,.983224,z)
  joinFaces('upper case','clamp rails',x,1.742776,z)
  joinFaces('clamp rails','tie downs',sx*.383,1.786776,z)
  joinFaces('deck','tie downs',sx*.383,.19,sz*.461)
  const track=sz*.370
  joinFaces('axle blocks','deck',sx*.443,.122,track)
  const wheel=sz>0?'front axle':'rear axle'
  const axle=project('spindles',vec(sx*.551,.008,track),vec(-sx,0,0))
  const inside=project(wheel,vec(sx*.504,.008,track),vec(sx,0,0))
  contact('spindle / tyre',axle,inside)
  const tireTop=project(wheel,vec(sx*.576,.155,track),vec(0,-1,0))
  const wing=project('deck',vec(sx*.576,.155,track),vec(0,1,0))
  report.overheadM=Math.min(report.overheadM,wing.y-tireTop.y)
  if([lo,hi,hi-6].includes(f)){
   for(let k=0;k<128;k++){
    const a=(k+.5)*2*Math.PI/128,u=vec(0,Math.cos(a),Math.sin(a)),ctr=vec(sx*.443,0,track)
    const bore=project('axle blocks',ctr,u)
    const spindle=project('spindles',ctr.clone().addScaledVector(u,.067),u.clone().negate())
    contact('journal / bore',spindle,bore)
   }
  }
 }
}
if(!(report.overheadM>0))errors.push('wheel / deck collision')
world.dispose()
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',errors,...report},null,2))
process.exitCode=errors.length?1:0
