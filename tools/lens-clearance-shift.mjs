// Read-only near-plane and same-shot line-of-sight sweep. No procedural motion imports.
// node tools/lens-clearance-shift.mjs ROOT END FIRST LAST [--portrait]
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end,from,through]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,m)=>{if(!ok)throw Error(m)}
check(state.days.length===+end,'exact prefix')
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const phone=process.argv[6]==='--portrait'
check(process.argv.length===6||phone&&process.argv.length===7,'unknown lens option')
const mobile=phone?(await mod('film/portrait.js')).portrait:null
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),aspect=phone?9/16:16/9,first=+from,last=+through
check(first>=0&&first<=last&&last<=frameOf(+end,1),'invalid interval')
const files=['data/state.json','scene/oxygen.js','scene/industry.js','scene/crew.js','scene/pad.js','scene/cabin.js','scene/index.js','scene/layout.js','scene/footing.js','scene/habitat.js','scene/latch.js','.cache/conform/lens-shift.json','film/camera.js','film/timeline.js']
files.push('tools/lens-clearance-shift.mjs')
if(phone)files.push('film/portrait.js','.cache/conform/portrait.csv')
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const stats={},old=new Map(),issues=[]
const box=new T.Box3(),maxSeek=10,tri=new T.Triangle(),probe=v(),eyeLocal=v(),mprev=v(),solid=new T.Box3()
const sphereCenter=v(),delta=v(),inv=new T.Matrix4(),R=new T.Ray()
const offsets=new Map(JSON.parse(read('.cache/conform/lens-shift.json')).map(a=>[a.frame,a.shiftX_mm]))
const chart=phone?String(read('.cache/conform/portrait.csv')).trim().split('\n').slice(1).map(s=>s.split(',')):null
if(phone)check(chart.length===frameOf(+end,1)+1,'incomplete chart')
const shifted=[]
let casts=0
function path(g){
 const ids=[];for(let node=g;node;node=node.parent)if(node.name)ids.unshift(node.name)
 return ids.join(' / ')
}
for(let f=first;f<=last;f++){
 const t=atFrame(f),c=phone?mobile(t):directed(t),d=state.days[t.sol-1]
 if(phone){
   const [idx,id,sol,lens,,sec]=chart[f]
   check(+idx===f&&id===t.shot.id&&+sol===t.sol&&Math.abs(+lens-c.mm)<1e-10&&!!+sec===!!c.section,'bad chart '+f)
 }
 w.update(d,t.seconds,{quality:'film',selected:t.shot.target,phase:t.phase,eye:c.eye,section:!!c.section})
 viewMatrix(T,cam,c,aspect)
 const shot=t.shot.id,eye=cam.position,legacy=cam.near*Math.hypot(1,Math.sqrt(1+aspect**2)*Math.tan(T.MathUtils.degToRad(cam.fov/2)))
 // Recompute the asymmetric frustum from focal length and physical mm.
 const offset=phone?+chart[f][4]:offsets.get(f)??0, h=cam.near*Math.tan(cam.fov*Math.PI/360), boost=Math.abs(offset)*cam.near/cam.getFilmWidth()
 const radius=Math.max(legacy,Math.hypot(cam.near,h,h*aspect+boost))
 let direct=0
 for(const x of [-1,1])for(const y of [-1,1])direct=Math.max(direct,v(x,y,-1).unproject(cam).distanceTo(eye))
 check(Math.abs(offset-cam.filmOffset)<1e-9&&Math.abs(direct-radius)<1e-9,'wrong near plane '+f)
 if(offset)shifted.push({f,offsetMM:offset,legacy,radius,direct})
 const s=stats[shot]??={first:f,last:f,rig:t.shot.rig,rays:0,nearestM:Infinity,minClearanceM:Infinity}
 s.last=f
 let best=maxSeek,closest='beyond search radius'
 function inspect(m){
  if(!m.isMesh||m.isInstancedMesh)return
  const g=m.geometry
  if(!g.boundingBox)g.computeBoundingBox()
  box.copy(g.boundingBox).applyMatrix4(m.matrixWorld)
  const before=old.get(m)
  inv.copy(m.matrixWorld).invert();eyeLocal.copy(eye).applyMatrix4(inv)
  const travel=before&&before.f===f-1&&before.shot===shot
  let length=0
  if(travel){
   mprev.copy(before.pt).applyMatrix4(m.matrixWorld)
   delta.subVectors(eye,mprev);length=delta.length()
   if(length>1e-9)R.set(mprev,delta.normalize())
  }
  old.set(m,{f,shot,pt:eyeLocal.clone()})
  if(box.distanceToPoint(eye)>best+length)return
  const p=g.attributes.position,idx=g.index?.array
  for(let k=0;k<(idx?.length??p.count);k+=3){
   const a=idx?idx[k]:k,b=idx?idx[k+1]:k+1,c=idx?idx[k+2]:k+2
   tri.a.fromBufferAttribute(p,a).applyMatrix4(m.matrixWorld)
   tri.b.fromBufferAttribute(p,b).applyMatrix4(m.matrixWorld)
   tri.c.fromBufferAttribute(p,c).applyMatrix4(m.matrixWorld)
   solid.makeEmpty().expandByPoint(tri.a).expandByPoint(tri.b).expandByPoint(tri.c)
   if(solid.distanceToPoint(eye)>best+length)continue
   if(length>1e-9){
    casts++;s.rays++
    if(R.intersectTriangle(tri.a,tri.b,tri.c,false,probe)&&probe.distanceTo(mprev)<=length)issues.push({f,shot,what:'relative path crosses triangle',mesh:path(m)})
   }
   const dist=tri.closestPointToPoint(eye,probe).distanceTo(eye)
   if(dist<best){best=dist;closest=path(m)}
  }
 }
 for(const g of w.objects.values())if(g.visible)g.traverseVisible(inspect)
 for(const g of w.crewObjects.values())if(g.visible)g.traverseVisible(inspect)
 if(best<s.nearestM)s.nearestM=best
 if(best-radius<s.minClearanceM)Object.assign(s,{minClearanceM:best-radius,at:f,nearSphereM:radius,closest})
 if(best<=radius)issues.push({f,shot,what:'camera to near corner sphere',closest,best,radius})
}
for(const k of files)check(sha(k)===hashes[k],'source changed '+k)
w.dispose()
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',first,last,casts,aspect,scope:'visible non-instanced hardware and personnel; straight relative camera centre chord within each shot; near-plane corner sphere at every actual frame; 10 m capped search',shifted,stats,issues,hashes},null,2))
process.exitCode=issues.length?1:0
