// Independent test for original unsupported rounded treads. The 67.5-degree
// separating axis is sufficient to prove a gap, without estimating a bevel.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(state.days.length===750,'only 750')
const files=['data/state.json','scene/terrain.js','scene/habitat.js','scene/index.js','scene/shelter.js','scene/kit.js','film/timeline.js','scene/layout.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js')
const w=createWorld(T,state),land=w.scene.getObjectByName('Arcadia • procedural basalt / regolith')
const ray=new T.Raycaster(),level=(x,z)=>{ray.set(v(x,1,z),v(0,-1,0));return ray.intersectObject(land,false)[0].point.y}
const sample=s=>{const t=atFrame(frameOf(s,1));w.update(state.days[s-1],t.seconds,{phase:t.phase,quality:'film'})}
const box=pts=>new T.Box3().setFromPoints(pts)
const direction=v(0,-Math.cos(3*Math.PI/8),Math.sin(3*Math.PI/8))
const list=[],pole={}
sample(750)
for(const [id,g] of w.objects){
 if(!'THLB'.includes(id[0]))continue
 const depth=({T:6.965,H:5.685,L:5.685,B:6.75})[id[0]]+g.position.z
 const pts=[[],[],[]],parts=[]
 g.traverseVisible(m=>{
 if(!m.isMesh)return
 const {position:p,color:c}=m.geometry.attributes
 if(!c)return
 const q=Array.from({length:p.count},(_,i)=>v().fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld))
 const idx=m.geometry.index.array
 const type=new Array(q.length).fill(-1)
 const col=i=>new T.Color(c.getX(i),c.getY(i),c.getZ(i)).getHexString()
 for(let i=0;i<q.length;){
  const kind=col(i);let j=i+1
  while(j<q.length&&col(j)===kind)j++
  if(kind==='2d393e'&&j-i===96){
   const run=q.slice(i,j),b=box(run),center=b.getCenter(v())
   for(let n=0;n<3;n++)if(Math.abs(center.x-g.position.x)<1e-5&&Math.abs(center.y-(.31-n*.104))<1e-5&&Math.abs(center.z-(depth+.2+n*.315))<1e-5){
    pts[n]=run;type.fill(n,i,j)
   }
  }
  i=j
 }
 for(let k=0;k<idx.length;k+=3){
  const ids=[idx[k],idx[k+1],idx[k+2]]
  const tri=ids.map(i=>q[i]),b=box(tri),c0=ids[0]
  if(id==='T01'&&b.min.x< -4.54&&b.max.x> -4.60&&b.min.z<4.54&&b.max.z>4.48&&new T.Color(c.getX(c0),c.getY(c0),c.getZ(c0)).getHexString()==='728087'){
    const core=new T.Box3(v(-4.60,.04,4.48),v(-4.54,3.89,4.54))
    if(core.intersectsTriangle(new T.Triangle(...tri))){pole.cableTrianglesInside=(pole.cableTrianglesInside||0)+1;pole.example=tri.map(a=>a.toArray())}
  }
  if(ids.every(i=>type[i]===-1))parts.push({b,tri})
 }
 })
 const counts=pts.map(a=>a.length),next=pts.slice(1).map((p,i)=>Math.min(...p.map(q=>q.dot(direction)))-Math.max(...pts[i].map(q=>q.dot(direction))))
 const lowers=pts.slice(1).map((a,i)=>{
  const b=box(a),c=b.getCenter(v())
  const others=parts.filter(o=>b.intersectsTriangle(new T.Triangle(...o.tri)))
  return {floor:b.min.y,aboveGroundAtCenter:b.min.y-level(c.x+.01,c.z),otherTrianglesMeetingBox:others.length,topTrimOnly:others.every(o=>o.b.min.y>b.max.y-.00301)}
 })
 list.push({id,counts,separatingDistanceM:next,lowers})
}
sample(1)
ray.set(v(-4.57,-.2,4.51),v(0,1,0))
pole.base=ray.intersectObjects(w.objects.get('T01').children.filter(o=>o.isMesh),false)[0]?.point.y
pole.groundAtCenter=level(-4.57,4.51);pole.gap=pole.base-pole.groundAtCenter
test(list.length===19,'19 airlocks')
for(const k of files)test(hashes[k]===sha(k),'input changed '+k)
w.dispose()
const failures=list.filter(r=>r.counts.every(n=>n===96)&&r.separatingDistanceM.every(d=>d>1e-6)&&r.lowers.every(o=>o.aboveGroundAtCenter>1e-6&&o.topTrimOnly)).map(r=>r.id)
console.log(JSON.stringify({result:failures.length||pole.gap>1e-6||pole.cableTrianglesInside?'FAIL':'PASS',failures,hashes,axis:direction.toArray(),pole,list},null,2))

process.exitCode=failures.length||pole.gap>1e-6||pole.cableTrianglesInside?1:0
