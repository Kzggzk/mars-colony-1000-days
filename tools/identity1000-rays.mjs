// Depth witness at prescribed 4K pixels. Read only the dated scene and camera observations.
import {readFileSync as read,readdirSync} from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash} from 'node:crypto'
const [root,pack=process.argv[2]]=process.argv.slice(2), src=k=>resolve(root,k), mod=k=>import(pathToFileURL(src(k))), sha=k=>createHash('sha256').update(read(src(k))).digest('hex')
const T=createRequire(resolve(pack,'package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const files=['data/state.json',...readdirSync(src('scene')).filter(k=>k.endsWith('.js')).map(k=>'scene/'+k)]
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const test=(ok,why)=>{if(!ok)throw Error(why)}
const request=JSON.parse(read(0)),state=JSON.parse(read(src('data/state.json')))
test(request.end<=1000&&state.days.length<=1000&&state.days.length>=request.end,'end')
const {createWorld}=await mod('scene/index.js')
const world=createWorld(T,state),ray=new T.Raycaster(),camera=new T.PerspectiveCamera(),output=[]
for(const frame of request.frames){
 const {f,sol,preset:p,selected,phase,seconds,samples}=frame,day=state.days[sol-1]
 test(sol<=request.end&&day.sol===sol,'invalid prefix')
 const flight=state.events.find(e=>e.start===sol&&e.kind==='supply')
 const ship=flight?world.vehicles.get(flight.targets[0]):null
 world.update(day,seconds,{quality:'film',phase,selected,section:!!p.section,eye:p.eye})
 camera.position.fromArray(p.eye);camera.up.fromArray(p.up??[0,1,0]);camera.lookAt(...p.at)
 camera.aspect=request.w/request.h;camera.near=Math.max(.022,Math.min(4,p.focus*.012));camera.far=3600
 camera.filmGauge=36;camera.filmOffset=p.shiftX||0;camera.setFocalLength(p.mm);camera.updateProjectionMatrix();camera.updateMatrixWorld()
 const moving=ship?.getObjectByName('Cargo pallet')
 const keyOf=mesh=>{
  for(let g=mesh;g;g=g.parent){
   if(g===moving)return flight.id+'-CART'
   if(g===ship)return flight.id+'-SHIP'
   if(g.name.endsWith(' • umbilical'))return 'CABLE'
   if(g.userData.crewId)return g.userData.crewId
   if(g.userData.moduleId)return g.userData.moduleId
  }
  return 'ENV'
 }
 const surfaces=[]
 world.scene.traverseVisible(o=>{
  if(!o.isMesh||o.isInstancedMesh||o.name==='Dust-scattering sky'||o.name.includes('Ambient contact'))return
  const mat=o.material
  if(!mat||mat.opacity===0||mat.transparent&&(!mat.depthTest||(!mat.depthWrite&&mat.opacity>=.99)))return
  if(!o.geometry.boundingBox)o.geometry.computeBoundingBox()
  const box=o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld)
  surfaces.push({o,box,owner:keyOf(o)})
 })
 const counts={},mismatches={},witness={},pairs=[],h=v()
 let total=0
 for(const [x,y,code]of samples){
  ray.setFromCamera({x:2*(x+.5)/request.w-1,y:1-2*(y+.5)/request.h},camera)
  const scale=ray.ray.direction.dot(camera.getWorldDirection(v()))
  ray.near=camera.near/scale;ray.far=camera.far/scale
  let win=null,nearest=Infinity
  const candidates=[]
  for(const s of surfaces){
   if(!ray.ray.intersectsBox(s.box))continue
   const lo=s.box.containsPoint(ray.ray.origin)?0:ray.ray.intersectBox(s.box,h).distanceTo(ray.ray.origin)
   candidates.push([lo,s])
  }
  candidates.sort((a,b)=>a[0]-b[0])
  for(const [lo,s]of candidates){
   if(lo>nearest)break
   const hit=ray.intersectObject(s.o,false)[0]
   if(hit&&hit.distance<nearest){nearest=hit.distance;win={...s,hit};ray.far=hit.distance}
  }
  const seen=win?.owner??'NONE';total++
  counts[seen]=(counts[seen]||0)+1
  let info
  if(!witness[seen]||code!==seen){
   const path=[]
   for(let e=win?.o;e;e=e.parent)if(e.name)path.unshift(e.name)
   info={x,y,code,seen,path,distance:win?.hit.distance,xyz:win?.hit.point.toArray(),face:win?.hit.faceIndex}
   if(!witness[seen])witness[seen]=info
  }
  if(code!==seen){
   const k=code+'>'+seen;mismatches[k]=(mismatches[k]||0)+1
   if(pairs.length<5)pairs.push(info)
  }
 }
 output.push({f,sol,total,counts,witness,mismatches,pairs})
}
for(const k of files)test(sha(k)===hashes[k],'changed '+k)
world.dispose()
console.log(JSON.stringify({hashes,actualEnd:state.days.length,output}))
