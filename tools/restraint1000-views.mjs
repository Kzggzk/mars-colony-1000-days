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
const files=['ui/watch.js','data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/motion.js','scene/crew.js','scene/pad.js','scene/cabin.js','scene/receipt.js','scene/restraints.js','scene/helmet.js','scene/permit.js','scene/kit.js']
const hash=b=>createHash('sha256').update(b).digest('hex'),sha=k=>hash(read(k))
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...x)=>new T.Vector3(...x)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),mesh=g=>g.children.filter(m=>m.isMesh)
const ship=w.vehicles.get('D02'),body=ship.getObjectByName('D • sprung cabin'),deck=mesh(body)
const spot=(g,x,y,z)=>v(x,y,z).applyMatrix4(g.matrixWorld)
const stats={frames:0,personFrames:0,casts:0,bearingFaces:0,shimFaces:0,shoulderFaces:0,staticPairs:0,animatedPairs:0,edgeTests:0,plateMounts:0,minHeadSpacing:100,nearby:0,headRays:0,plateStrokes:0,openSeatRays:0,maxBracketGapM:0,maxShimGapM:0,maxShoulderGapM:0,maxPlateGapM:0,minLabelMarginPx:1e8}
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
const rigs=new Map(),spans=new Map(),issuesByType={},headPos=[]
function addErr(type,detail){
 issuesByType[type]=(issuesByType[type]||0)+1
 if(issuesByType[type]<=4)errors.push({type,detail})
}
function checkSuit(g,id,f,rig){
 const dynamic=rigs.has(id),toLocal=g.matrixWorld.clone().invert()
 if(!dynamic)rigs.set(id,split(makeGeo(mesh(rig),toLocal)))
 const tree=rigs.get(id)
 const groups=[['head',mesh(g.children[1])],['left-arm',mesh(g.children[2])],['right-arm',mesh(g.children[3])]]
 if(!dynamic)groups.push(['torso',mesh(g)])
 for(const [part,objs] of groups){
   const rows=makeGeo(objs,toLocal)
   for(const row of rows){
     const hit=intersect(tree,row,part!=='torso')
     if(hit)addErr('rig intersects '+part,{id,f,hit})
   }
 }
}
const hit=(list,o,x,y,z,why)=>{
 ray.set(o,v(x,y,z));stats.casts++
 const first=ray.intersectObjects(list,false)[0]
 test(first,'unmeasurable support '+why+' '+o.toArray()+' '+[x,y,z])
 return first.point
}
function supports(g,id,mount,rig,f){
 const lumbar=mount.getObjectByName('D • lumbar '+id),scale=g.scale.y,o=g.getWorldPosition(v())
 const along=(x,y,z,d,list)=>hit(list,v(o.x+x,y+body.getWorldPosition(v()).y,o.z+z),0,0,d,id).z
 for(const x of [-.092,0,.092])for(const y of [5.649,5.656,5.663]){
  const a=along(x,y,-.418,1,mesh(lumbar)),b=along(x,y,-.26,-1,mesh(lumbar)),c=along(x,y,-.36,-1,deck),d=along(x,y,-.42,1,mesh(g))
  max('maxShimGapM',a-c);max('maxShimGapM',b-d);stats.shimFaces+=2
 }
 for(const side of [-1,1]){
   for(const dx of [-.014,0,.014])for(const y of [5.448,5.492,5.536]){
    const x=side*.33*scale+dx
    const a=along(x,y,-.44,1,mesh(mount)),b=along(x,y,-.298,-1,mesh(mount))
    const c=along(x,y,-.38,-1,deck),d=along(x,y,-.458,1,mesh(rig))
    max('maxBracketGapM',a-c);max('maxBracketGapM',b-d);stats.bearingFaces+=2
   }
   // The shoulder is faceted. Measure its summit, not a ray displaced
   // 11 microns along the sloping face, which is necessarily below the top.
   let summit=v(0,-Infinity,0)
   for(const item of mesh(g)){
     const p=item.geometry.attributes.position
     for(let j=0;j<p.count;j++){
       const q=v().fromBufferAttribute(p,j)
       if(q.x*side>.238&&Math.abs(q.z)<.122&&q.y>summit.y)summit=q
     }
   }
   const y=spot(g,summit.x,summit.y,summit.z).y
   const z=hit(mesh(rig),spot(g,summit.x,1.3,summit.z),0,1,0,id).y
   max('maxShoulderGapM',z-y);stats.shoulderFaces++
 }
}
const {quartet}=await mod('ui/watch.js')
const first=frameOf(967),last=frameOf(967,1)
const views={}
for(const screen of ['film','monitor'])
for(let f=first;f<=last;f++){
 const t=atFrame(f),d=state.days[t.sol-1],panels=quartet(state,d,'D02',t,16/9)
 const shot=panels.find(p=>p.preset.section===true)
 test(shot?.target==='D02'&&shot.value==='16 / 16 席','monitor unavailable '+f)
 const c=screen==='monitor'?shot.preset:directed(t),onboard=d.arrivals.map(k=>w.crewObjects.get(k))
 w.update(d,t.seconds,{eye:c.eye,phase:t.phase,quality:'film',section:!!c.section,selected:t.shot.target})
 viewMatrix(T,cam,c,16/9)
 test(onboard.length===16&&onboard.every(q=>q.visible&&q.userData.onBoard),'manifest '+f)
 const assembly=body.getObjectByName('D • passenger restraints E18'),plate=body.getObjectByName('D • roster E18'),cut=screen==='monitor'||t.shot.rig==='roster'
 if(f===first||f===last||f===3125)views[screen+':'+f]={cut,panels:panels.map(p=>[p.target,p.title,p.value]),c}
 test(assembly?.visible&&assembly.children.length===16,'assembly missing')
 if(cut)test(body.getObjectByName('D • supply hold')?.visible,'missing cut')
 let visible=[]
 if(cut){
  for(const q of [ship,...onboard])q.traverseVisible(m=>{if(m.isMesh)visible.push(m)})
 }
 const sight=(p,want,tag)=>{
  const uv=p.clone().project(cam),border=Math.min(480*(1-Math.abs(uv.x)),270*(1-Math.abs(uv.y)))
  if(tag==='roster')stats.minLabelMarginPx=Math.min(stats.minLabelMarginPx,border)
  const origin=cam.getWorldPosition(v());ray.set(origin,p.clone().sub(origin).normalize())
  const q=ray.intersectObjects(visible,false)[0];stats.casts++
  if(!q||!want.includes(q.object)||border<=0)addErr('obstruction '+tag,{f,object:q?.object.parent.name,border})
 }
 const heads=[]
 for(const g of onboard){
  const id=g.name,mount=assembly.getObjectByName('D • support '+id),rig=mount.getObjectByName('D • shoulder rig '+id)
  test(rig&&rig.visible,'missing frame '+id)
  checkSuit(g,id,f,rig);supports(g,id,mount,rig,f);stats.personFrames++
  const head=g.getObjectByName('Helmet'),p=new T.Box3().setFromObject(head,true).getCenter(v())
  for(const other of heads)stats.minHeadSpacing=Math.min(stats.minHeadSpacing,p.distanceTo(other))
  heads.push(p)
  if(cut){sight(p,mesh(head),'helmet '+id);stats.headRays++}
  const seq=spans.get(id)||[];seq.push({f,x:head.rotation.x,y:head.rotation.y,z:head.rotation.z});spans.set(id,seq)
 }
 if(cut&&plate?.visible){
   for(const m of mesh(plate).filter(m=>m.material.isMeshBasicMaterial)){
     const p=m.geometry.attributes.position
     test(p.count%24===0,'unexpected stroke mesh')
     for(let n=0;n<p.count;n+=24){
       const centre=v()
       for(let j=0;j<24;j++)centre.add(v().fromBufferAttribute(p,n+j))
       sight(centre.multiplyScalar(1/24).applyMatrix4(m.matrixWorld),[m],'roster');stats.plateStrokes++
     }
   }
   for(const seat of body.getObjectByName('D • seat indicators').children.filter(x=>x.name.startsWith('D • station ')&&!x.visible)){
     sight(spot(seat,0,4.731,0),deck,'unoccupied');stats.openSeatRays++
   }
   for(const x of [-1.17,0,1.17])for(const y of [-.165,0,.165]){
    const below=spot(plate,x,y,-.09),over=spot(plate,x,y,.124)
    const h1=hit(mesh(plate),below,0,1,0,'plate'),h2=hit(deck,over,0,-1,0,'deck')
    max('maxPlateGapM',h1.y-h2.y);stats.plateMounts++
   }
 }
 stats.frames++
 if(cut){
   const seats=body.getObjectByName('D • seat indicators').children.filter(m=>m.name.startsWith('D • station '))
   test(seats.length===16&&seats.every((m,i)=>m.visible&&m.userData.occupant===d.arrivals[i]),'occupied stations')
   const ids=d.arrivals
   for(let i=0;i<16;i++){
     const occ=w.crewObjects.get(ids[i]),station=seats[i]
     const a=occ.getWorldPosition(v()),b=station.getWorldPosition(v())
     test(Math.hypot(a.x-b.x,a.z-b.z)<1e-6,'seat mismatch')
   }
 }

}
if(!stats.plateMounts)stats.minLabelMarginPx=null
if(stats.headRays<16*(last-first+1))addErr('No cutaway',stats.headRays)
for(const key of ['maxBracketGapM','maxShimGapM','maxShoulderGapM','maxPlateGapM'])if(stats[key]>slop)addErr(key,stats[key])
for(const k of files)test(hashes[k]===sha(k),'changed input '+k)
w.dispose()
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',hashes,first,last,views,stats,issuesByType,errors,angles:Object.fromEntries(spans)},null,2));process.exitCode=errors.length?1:0
