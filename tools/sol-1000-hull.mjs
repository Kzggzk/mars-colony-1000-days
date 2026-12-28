// Both pads, all ten flights extension of the reviewer triangle bench. No source or gates changed.
// Read-only visibility, support & triangle intersection test for D02 yokes.
// No production animation, rig or suit dimension functions imported.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end='1000']=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(+end===1000&&+end===state.days.length,'requires exact prefix through E18')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/motion.js','scene/crew.js','scene/pad.js','scene/cabin.js','scene/receipt.js','scene/restraints.js','scene/helmet.js','scene/permit.js','scene/kit.js']
const hash=b=>createHash('sha256').update(b).digest('hex'),sha=k=>hash(read(k))
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...x)=>new T.Vector3(...x)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),mesh=g=>g?g.children.filter(m=>m.isMesh):[]

const spot=(g,x,y,z)=>v(x,y,z).applyMatrix4(g.matrixWorld)
const aggregate=[];for(const sol of [88,177,264,377,466,573,670,780,872,967]){
const flight=state.events.find(e=>e.kind==="supply"&&e.start===sol);
const ship=w.vehicles.get(flight.targets[0]),body=ship.getObjectByName('D • sprung cabin'),deck=mesh(body)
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
   rows.push({tri:points,b:new T.Box3().setFromPoints(points)})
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
// Independent shell-to-body intersection in the moving ship coordinates.
// Wearables are checked in restraint1000-full. Here use the whole liner and shell and neighboring suits.
const first=frameOf(sol),last=frameOf(sol,1),sceneNames=['D • cabin liner','D • pressure shell','D • load-bearing section']
const structures=sceneNames.map(k=>body.getObjectByName(k)),fixed=new Map()
const reports={},witness=[],firstHits=[],clearance=v(),maxAt=[]
function checkSet(tree,rows,label,who,f,dynamic){
 const stat=reports[label]??={hits:0,extremes:[]}
 let one=false
 for(const a of rows){
  const hit=intersect(tree,a,dynamic)
  if(hit){stat.hits++;one=true;if(stat.extremes.length<4)stat.extremes.push({who,f,hit})}
 }
 if(one)errors.push({label,who,f})
}
const bound=rows=>{const b=new T.Box3();for(const r of rows)b.union(r.b);return b}
for(let f=first;f<=last;f++){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 w.update(d,t.seconds,{eye:c.eye,phase:t.phase,quality:'film',section:!!c.section,selected:t.shot.target})
 const local=body.matrixWorld.clone().invert(),assembly=body.getObjectByName('D • passenger restraints '+flight.id)
 if(f===first)for(const a of structures)fixed.set(a.name,split(makeGeo(mesh(a),local)))
 const persons=[]
 for(const id of d.arrivals){
   const g=w.crewObjects.get(id)
   const gear=assembly?.getObjectByName('D • support '+id),brace=gear?.getObjectByName('D • shoulder rig '+id),pad=gear?.getObjectByName('D • lumbar '+id)
   test(!!gear===(sol>=670)&&!!brace===!!gear&&!!pad===!!gear,'restraint coverage '+id)
   const moving=makeGeo([g.getObjectByName('Helmet'),g.children[2],g.children[3]].flatMap(mesh),local)
   if(f===first){
    const parts=[...mesh(g),...mesh(gear),...mesh(pad),...mesh(brace)],staticGeo=makeGeo(parts,local)
    reports['fixed-'+id]={box:bound(staticGeo)}
    for(const [k,tree] of fixed)checkSet(tree,staticGeo,k+' vs suit and restraint',id,f,false)
   }
   for(const [k,tree]of fixed)checkSet(tree,moving,k+' vs head and arms',id,f,true)
   const b=bound(moving).union(reports['fixed-'+id].box)
   for(const q of persons){
    stats.personPairs++
    if(!b.intersectsBox(q.box))continue
    stats.closePairs++
    if(!q.solid)q.solid=split([...q.moving,...makeGeo(q.fixed,local)])
    checkSet(q.solid,[...moving,...makeGeo([...mesh(g),...mesh(gear),...mesh(pad),...mesh(brace)],local)],'neighbor',id+'-'+q.id,f,true)
   }
   persons.push({id,box:b,moving,fixed:[...mesh(g),...mesh(gear),...mesh(pad),...mesh(brace)]})
   stats.personFrames++;stats.vertexPoses+=moving.length*3
 }
 stats.frames++
}
for(const k of files)test(hashes[k]===sha(k),'changed input '+k)
aggregate.push({result:errors.length?'REVIEW':'PASS',sol,pad:flight.targets[0],event:flight.id,first,last,stats,reports,errors:errors.slice(0,14),issueFrames:errors.length})
}
w.dispose()
console.log(JSON.stringify({result:aggregate.every(s=>s.result==='PASS')?'PASS':'REVIEW',hashes,aggregate},null,2))
