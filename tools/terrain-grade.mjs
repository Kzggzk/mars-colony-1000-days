// No terrain.height function. Intersect the actual float mesh and every
// instanced rock with the two pad polygons and static reserved footprints.
// Never advance the schedule to look at an uncommissioned site.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,msg)=>{if(!ok)throw Error(msg)}
check(state.days.length===+end&&+end>=600,'exact prefix required')
const files=['data/state.json','scene/terrain.js','scene/index.js','scene/layout.js','scene/pad.js','scene/service.js','film/timeline.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld,layout}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js')
const w=createWorld(T,state),mesh=w.scene.getObjectByName('Arcadia • procedural basalt / regolith')
const rocks=w.scene.children.filter(s=>s.isInstancedMesh&&/Basalt fragments|Fragment fans/.test(s.name))
const geom=mesh.geometry,pos=geom.attributes.position,idx=geom.index.array
const sample=(sol)=>{
 const t=atFrame(frameOf(sol,1))
 check(t.sol===sol&&sol<=+end,'time mismatch')
 w.update(state.days[sol-1],t.seconds,{phase:t.phase,quality:'film'})
}
const pad=(id,R,N,tag)=>({id,tag,R,N,x:layout[id].x,z:layout[id].z,bx:R,bz:R,planes:Array.from({length:N},(_,j)=>[Math.sin((j+.5)*Math.PI*2/N),Math.cos((j+.5)*Math.PI*2/N),R*Math.cos(Math.PI/N)])})
const size={T:[6,9],H:[8,6],G:[8,6],L:[8,6],P:[11,8],I:[7,4.8],O:[7,4.8],B:[12,13]}
const site=id=>{
 const [bx,bz]=size[id[0]]
 return {id,tag:'reserve',x:layout[id].x,z:layout[id].z,bx,bz,planes:[[1,0,bx],[-1,0,bx],[0,1,bz],[0,-1,bz]]}
}
const pads=['D01','D02'].flatMap(i=>[pad(i,9.91,96,'core'),pad(i,16.51,48,'apron'),pad(i,16.8,48,'base')])
const reserved=Object.keys(layout).filter(i=>i[0]!=='D'&&!state.days[+end-1].active.includes(i)).map(site)
const mat=new T.Matrix4(),tmp=new T.Matrix4(),samplers=new Map()
const filter=s=>{
 const points=[]
 for(let i=0;i<idx.length;i+=3){
   const a=idx[i],b=idx[i+1],c=idx[i+2]
   if(Math.abs(pos.getX(a)-s.x)>s.bx+6||Math.abs(pos.getZ(a)-s.z)>s.bz+6)continue
   points.push([a,b,c])
 }
 samplers.set(s,points)
}
for(const s of [...pads,...reserved])filter(s)
function clip(polygon,s){
 for(const [nx,nz,w] of s.planes){
   if(!polygon.length)break
   const out=[]
   const delta=p=>w-(p.x-s.x)*nx-(p.z-s.z)*nz
   for(let i=0;i<polygon.length;i++){
     const a=polygon[i],b=polygon[(i+1)%polygon.length],da=delta(a),db=delta(b)
     if(da>=0)out.push(a)
     if((da<0)!==(db<0))out.push(a.clone().lerp(b,da/(da-db)))
   }
   polygon=out
 }
 return polygon
}
function survey(s){
 let terrainMin=Infinity,terrainMax=-Infinity,maxSlope=0,area=0,highAt,highSlopeAt,n=0
 for(const indices of samplers.get(s)){
   const tri=indices.map(i=>v().fromBufferAttribute(pos,i).applyMatrix4(mesh.matrixWorld))
   const poly=clip(tri,s)
   if(poly.length<3)continue
   const normal=new T.Triangle(...tri).getNormal(v()),slope=Math.hypot(normal.x,normal.z)/Math.abs(normal.y)
   if(slope>maxSlope){maxSlope=slope;highSlopeAt=poly[0].toArray()}
   for(let i=1;i<poly.length-1;i++)area+=Math.abs((poly[i].x-poly[0].x)*(poly[i+1].z-poly[0].z)-(poly[i].z-poly[0].z)*(poly[i+1].x-poly[0].x))*.5
   n++
   for(const q of poly){
     if(q.y>terrainMax){terrainMax=q.y;highAt=q.toArray()}
     terrainMin=Math.min(terrainMin,q.y)
   }
 }
 const expected=s.R?.5*s.N*s.R*s.R*Math.sin(2*Math.PI/s.N):4*s.bx*s.bz
 check(Math.abs(area-expected)<1e-4,s.id+' area mismatch '+area+' '+expected)
 let maxRock=-Infinity,rockAt,count=0
 for(const m of rocks){
   const g=m.geometry,a=g.attributes.position,ii=g.index?.array
   if(!g.boundingSphere)g.computeBoundingSphere()
   for(let i=0;i<m.count;i++){
     m.getMatrixAt(i,tmp);mat.multiplyMatrices(m.matrixWorld,tmp)
     const bs=g.boundingSphere.clone().applyMatrix4(mat),c=bs.center
     if(Math.abs(c.x-s.x)>s.bx+bs.radius||Math.abs(c.z-s.z)>s.bz+bs.radius)continue
     count++
     const pts=Array.from({length:a.count},(_,k)=>v().fromBufferAttribute(a,k).applyMatrix4(mat))
     for(let k=0;k<(ii?.length??a.count);k+=3){
       const poly=clip([0,1,2].map(j=>pts[ii?ii[k+j]:k+j]),s)
       for(const q of poly)if(q.y>maxRock){maxRock=q.y;rockAt=[m.name,i,...q.toArray()]}
     }
   }
 }
 const top=Math.max(terrainMax,maxRock),y=s.tag==='core'?.2145:s.tag==='apron'?.2025:s.tag==='base'?.1555:null
 return {id:s.id,tag:s.tag,triangles:n,areaM2:area,terrainMin,terrainMax,terrainRangeM:terrainMax-terrainMin,maxSlopePct:100*maxSlope,maxSlopeDegrees:180/Math.PI*Math.atan(maxSlope),highAt,highSlopeAt,rockCandidates:count,maxRock,rockAt,top,slabTop:y,clearanceM:y===null?null:y-top}
}
function signature(){
 const h=createHash('sha256')
 for(const a of [pos.array,geom.attributes.normal.array,...rocks.map(m=>m.instanceMatrix.array)])h.update(a)
 return h.digest('hex')
}
const signs={},checks={}
for(const day of [500,517,518,534,535,573,600,517,573]){
 sample(day);const sig=signature()
 if(signs[day])check(signs[day]===sig,'nonrepeatable geometry '+day)
 signs[day]=sig
 if(!checks[sig])checks[sig]={day,pads:pads.map(survey)}
}
const sites=reserved.map(survey)
const issues=[]
for(const day of [535,573,600])for(const p of checks[signs[day]].pads)if(p.clearanceM<=0)issues.push({day,site:p.id,zone:p.tag,clearance:p.clearanceM})
for(const file of files)check(sha(file)===hashes[file],'input changed '+file)
w.dispose()
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',end:+end,hashes,signs,checks,issues,sites,scope:'true terraced triangles and instanced rocks clipped to polygons. Reserved sites only static layout boxes, no later days'},null,2))
process.exitCode=issues.length?1:0
