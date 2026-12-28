// Measure both faces of every new support. No support lookup from the renderer.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(state.days.length===+end&&+end>=750,'exact state after gate 750')
const files=['data/state.json','scene/terrain.js','scene/habitat.js','scene/index.js','scene/shelter.js','scene/kit.js','scene/footing.js','film/timeline.js','scene/layout.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js')
const w=createWorld(T,state),land=w.scene.getObjectByName('Arcadia • procedural basalt / regolith')
const ray=new T.Raycaster(),up=v(0,1,0),down=v(0,-1,0),tp=land.geometry.attributes.position,ix=land.geometry.index.array,eps=1e-6
const sample=s=>{const t=atFrame(frameOf(s,1));test(t.sol===s&&s<=+end,'date');w.update(state.days[s-1],t.seconds,{phase:t.phase,quality:'film'})}
const issues=[],checks=[],measurements=[],stats={solePoints:0,treadPoints:0,maxSoleGapM:0,maxTreadGapM:0,maxAreaError:0,minimumHeightM:1e6,independentSoles:0}
function near(k,n,label,tol=eps){stats[k]=Math.max(Math.abs(n),stats[k]);if(Math.abs(n)>tol)issues.push({k,n,label})}
const point=(p,i,g)=>v().fromBufferAttribute(p,i).applyMatrix4(g.matrixWorld)
function localFaces(b){
 const area=b.clone().expandByScalar(.03),tri=[]
 for(let i=0;i<ix.length;i+=3){
  const dx=tp.getX(ix[i]),dz=tp.getZ(ix[i])
  if(dx<area.min.x-6||dx>area.max.x+6||dz<area.min.z-6||dz>area.max.z+6)continue
  tri.push([0,1,2].map(k=>point(tp,ix[i+k],land)))
 }
 return tri
}
function ground(local,p){
 const hit=v();ray.set(v(p.x,.8,p.z),down)
 for(const tri of local)if(ray.ray.intersectTriangle(...tri,false,hit))return hit.y
 throw Error('outside land '+p.toArray())
}
function probe(g,id,name,rows){
 const base=g.getObjectByName(id+' • '+name)
 test(base&&base.visible,'no support '+id+' '+name)
 const others=[]
 g.traverseVisible(o=>{if(o.isMesh&&o.parent!==base)others.push(o)})
 const bb=new T.Box3().setFromObject(base,true),tri=localFaces(bb)
 const units=rows.map(([x,z,spanX,spanZ,y])=>({x:x+g.position.x,z:z+g.position.z,spanX,spanZ,y,top:0,bottom:0}))
 base.traverseVisible(m=>{
  if(!m.isMesh)return
  const p=m.geometry.attributes.position,i=m.geometry.index?.array
  for(let k=0;k<(i?.length??p.count);k+=3){
   const abc=[0,1,2].map(j=>point(p,i?i[k+j]:k+j,m))
   const tr=new T.Triangle(...abc),n=tr.getNormal(v()),mid=tr.getMidpoint(v())
   if(Math.abs(n.y)<.5)continue
   const q=units.find(r=>Math.abs(mid.x-r.x)<r.spanX/2+eps&&Math.abs(mid.z-r.z)<r.spanZ/2+eps)
   test(q,'unknown shoe '+mid.toArray())
   if(n.y<0){
    q.bottom+=tr.getArea()*Math.abs(n.y)
    for(const p of [...abc,mid]){
      const h=ground(tri,p)
      near('maxSoleGapM',p.y-h,id+' lower')
      stats.minimumHeightM=Math.min(stats.minimumHeightM,q.y-h)
      stats.solePoints++
    }
   } else {
    q.top+=tr.getArea()*n.y
    for(const p of [...abc,mid]){
     near('maxTreadGapM',p.y-q.y,id+' upper level')
     if(name==='stair shoes'){
       ray.set(v(p.x,p.y-.008,p.z),up)
       const hit=ray.intersectObjects(others,false)[0]
       test(hit,'missing tread '+id)
       near('maxTreadGapM',hit.point.y-p.y,id+' upper face')
       stats.treadPoints++
     }
    }
   }
  }
 })
 for(const q of units){
  for(const tag of ['top','bottom'])near('maxAreaError',q[tag]-q.spanX*q.spanZ,id+' '+name+' '+tag)
  stats.independentSoles++
 }
 checks.push({id,name,count:units.length,minTop:Math.min(...units.map(o=>o.top)),minBase:Math.min(...units.map(o=>o.bottom))})
 if(name==='beacon shoe'){
  const {x,z,y}=units[0]
  for(const dx of [-.024,0,.024])for(const dz of [-.025,0,.025]){
   ray.set(v(x+dx,y-.01,z+dz),up)
   near('maxTreadGapM',ray.intersectObjects(others,false)[0].point.y-y,'mast support')
   ray.set(v(x+dx,3.52,z+dz),down)
   const mast=ray.intersectObjects(others.filter(o=>!o.material.isMeshBasicMaterial),false)[0]
   ray.set(v(x+dx,3.45,z+dz),up)
   const lamp=ray.intersectObjects(others.filter(o=>o.material.isMeshBasicMaterial),false)[0]
   near('maxTreadGapM',lamp.point.y-mast.point.y,'lamp mount')
   stats.treadPoints+=2
  }
  // A separating axis through the diagonal stay gives a lower bound on separation.
  const distances=[],mast=[]
  for(const m of g.children.filter(o=>o.isMesh)){
   const p=m.geometry.attributes.position,c=m.geometry.attributes.color
   for(let j=0;j<p.count;j++){
    const a=point(p,j,m),color=new T.Color(c.getX(j),c.getY(j),c.getZ(j)).getHexString()
    if(color==='728087'&&a.x< -3.7&&a.x> -5.4&&Math.abs(a.x+a.z)<.055&&a.y<2.05)distances.push((a.x+a.z)/Math.SQRT2)
    if(color==='2d393e'&&Math.abs(a.x-x)<.046&&Math.abs(a.z-z)<.047)mast.push((a.x+a.z)/Math.SQRT2)
   }
  }
  test(distances.length>12&&mast.length>=24,'unsupported annotation')
  const distance=Math.min(...distances)-Math.max(...mast)
  if(distance<eps)issues.push({id,distance})
  measurements.push({stayPoints:distances.length,mastPoints:mast.length,projectedClearanceM:distance})
 }
}
const eligible=state.modules.filter(r=>'THLB'.includes(r.type))
for(const [day,group] of [[+end,eligible],[1,[state.modules[0]]],[+end,eligible]]){
 sample(day)
 for(const {id} of group){
  const g=w.objects.get(id),z=({T:6.965,H:5.685,L:5.685,B:6.75})[id[0]]
  probe(g,id,'stair shoes',[0,1,2].flatMap(i=>[-.752,0,.752].map(x=>[x,z+.2+i*.315,.155,.24,.247-i*.104])))
  if(id==='T01')probe(g,id,'beacon shoe',[[-4.91,4.51,.31,.31,.075]])
 }
}
test(stats.minimumHeightM>0&&eligible.length>=19,'no sole thickness')
for(const k of files)test(hashes[k]===sha(k),'changed '+k)
w.dispose()
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',hashes,through:+end,sites:eligible.length,units:9*eligible.length+1,stats,measurements,checks,issues},null,2))
process.exitCode=issues.length?1:0
