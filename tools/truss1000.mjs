// Read-only visibility, support & triangle intersection test for D02 yokes.
// No production animation, rig or suit dimension functions imported.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end='1000']=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(+end===1000&&+end===state.days.length,'requires exact prefix through E16')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/motion.js','scene/crew.js','scene/pad.js','scene/cabin.js','scene/receipt.js','scene/restraints.js','scene/helmet.js','scene/permit.js','scene/kit.js']
const hash=b=>createHash('sha256').update(b).digest('hex'),sha=k=>hash(read(k))
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...x)=>new T.Vector3(...x)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),mesh=g=>g.children.filter(m=>m.isMesh)

const spot=(g,x,y,z)=>v(x,y,z).applyMatrix4(g.matrixWorld)
const stats={frames:0,personFrames:0,staticPairs:0,animatedPairs:0,edgeTests:0,personPairs:0,closePairs:0,vertexPoses:0}
const errors=[],max=(k,x)=>{stats[k]=Math.max(stats[k],Math.abs(x))}
const inv=new T.Matrix4(),mat=new T.Matrix4(),slop=1e-6,axis=v(),tmp=v(),edge=new T.Ray()
const makeGeo=(objs,worldToSuit)=>{
 const rows=[]
 for(const m of objs){
  const {index,attributes:{position:p}}=m.geometry
  mat.multiplyMatrices(worldToSuit,m.matrixWorld)
  const pts=Array.from({length:p.count},(_,i)=>v().fromBufferAttribute(p,i).applyMatrix4(mat))
  const idx=index?.array||pts.map((q,n)=>n)
  for(let i=0;i<idx.length;i+=3){
   const points=[pts[idx[i]],pts[idx[i+1]],pts[idx[i+2]]]
   rows.push({face:i/3,tri:points,b:new T.Box3().setFromPoints(points)})
  }
 }
 return rows
}
function split(rows){
 const b=new T.Box3()
 for(const x of rows)b.union(x.b)
 if(rows.length<=8)return {b,rows}
 const dims=b.getSize(v()),k=dims.x>dims.y&&dims.x>dims.z?'x':dims.y>dims.z?'y':'z'
 rows.sort((a,c)=>a.b.max[k]+a.b.min[k]-c.b.max[k]-c.b.min[k])
 const n=rows.length>>1
 return {b,left:split(rows.slice(0,n)),right:split(rows.slice(n))}
}
function touch(a,b,i){
 const p=a[i],q=a[(i+1)%3]
 axis.subVectors(q,p)
 const len=axis.length()
 if(len<slop)return null
 axis.multiplyScalar(1/len)
 stats.edgeTests++
 edge.set(p,axis)
 if(!edge.intersectTriangle(...b,false,tmp))return null
 const along=tmp.distanceTo(p)
 return along>slop&&along<len-slop?tmp.toArray():null
}
function intersect(node,a,dynamic){
 if(!node.b.intersectsBox(a.b))return null
 if(!node.rows)return intersect(node.left,a,dynamic)||intersect(node.right,a,dynamic)
 for(const b of node.rows){
   if(!b.b.intersectsBox(a.b))continue
   stats[dynamic?'animatedPairs':'staticPairs']++
   for(let k=0;k<3;k++){
     const p=touch(a.tri,b.tri,k)||touch(b.tri,a.tri,k)
     if(p)return p
   }
 }
 return null
}
const {cabinView}=await mod('scene/cabin.js')
const rows=[]
for(const e of state.events.filter(e=>e.kind==='supply')){
 const f=frameOf(e.start),t=atFrame(f),d=state.days[t.sol-1],pad=e.targets[0],ship=w.vehicles.get(pad),body=ship.getObjectByName('D • sprung cabin')
 const c=cabinView(pad,t.phase,0,d.arrivals[0],t.seconds)
 w.update(d,t.seconds,{eye:c.eye,phase:t.phase,quality:'film',section:false,selected:pad})
 const local=body.matrixWorld.clone().invert(),assembly=body.getObjectByName('D • passenger restraints '+e.id),liner=body.getObjectByName('D • cabin liner')
 test(liner.visible,'POV visibility '+e.id)
 const targets=['D • cabin liner','D • pressure shell','D • load-bearing section'].map(s=>[s,split(makeGeo(mesh(body.getObjectByName(s)),local))])
 const back=makeGeo(mesh(body),local).filter(r=>r.b.max.y>=4.8&&r.b.min.y>=4.66&&r.b.max.y<=5.76)
 const sets={back}
 if(assembly)for(const id of d.arrivals){const gear=assembly.getObjectByName('D • support '+id);sets[id]=makeGeo(mesh(gear),local)}
 const hits={}
 for(const [name,tri] of Object.entries(sets))for(const [target,tree]of targets){
   for(const a of tri){
     const p=intersect(tree,a,false)
     if(!p)continue
     const label=name+' ↔ '+target
     hits[label]??={n:0,first:p}
     hits[label].n++
   }
 }
 const rays={}
 if(!rows.length||assembly){
  const byType={back:mesh(body)}
  if(assembly)for(const i of [0,3])byType[d.arrivals[i]]=mesh(assembly.getObjectByName('D • support '+d.arrivals[i]))
  for(const [name,group] of Object.entries(byType)){
   const stat=rays[name]={rays:0,worst:null}
   for(const side of [-1,1])for(const xm of [1.849-1e-5,1.82494,1.818,1.823,1.82,1.81,1.804,1.799,1.786,1.781,1.779,1.755])for(const y of [5.249,5.289,5.357,5.425,5.445,5.493,5.561,5.629,5.669,5.712,5.74]){
    const x=xm*side
    const cast=(objs,z,dz)=>{
      ray.set(body.localToWorld(v(x,y,z)),v(0,0,dz))
      const a=ray.intersectObjects(objs,false)[0]
      if(!a)return null
      return {z:body.worldToLocal(a.point.clone()).z,face:a.faceIndex,rgb:new T.Color().fromBufferAttribute(a.object.geometry.attributes.color,a.face.a).getHexString()}
    }
    const plate=cast(group,-2.45,1),wall=cast(mesh(liner),-1.4,-1)
    if(!plate||!wall||plate.z>-1.6)continue
    const gap=plate.z-wall.z
    stat.rays++
    if(!stat.worst||stat.worst.gap>gap)stat.worst={x,y,gap,plate,wall}
   }
  }
 }
 rows.push({id:e.id,pad,f,people:d.arrivals.length,triangles:back.length,hits,rays})
}
for(const k of files)test(hashes[k]===sha(k),'changed input '+k)
test(rows.length===10,'missing arrivals')
w.dispose()
console.log(JSON.stringify({result:rows.every(x=>Object.keys(x.hits).length===0)?'PASS':'REVIEW',hashes,stats,rows},null,2))
