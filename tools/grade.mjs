// Test the actual indexed Float32 terrain, including edges left between
// vertices. Clip each intersecting triangle to a conservative site envelope.
// No import of the terrain noise function or its support query.
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import * as T from 'three'
import {createWorld,layout} from '../scene/index.js'
import {frameOf,atFrame} from '../film/timeline.js'
import {directed} from '../film/camera.js'
const data=JSON.parse(fs.readFileSync('data/state.json')),end=data.days.length
assert(end>=573)
const world=createWorld(T,data)
const sha=b=>createHash('sha256').update(b).digest('hex')
function clip(src,d,bound,sign){
 if(!src.length)return []
 const out=[]
 let a=src.at(-1),A=sign*(a[d]-bound)
 for(const b of src){
  const B=sign*(b[d]-bound)
  if((A<0)!==(B<0))out.push(a.map((v,k)=>v+A*(b[k]-v)/(A-B)))
  if(B>=0)out.push(b)
  a=b;A=B
 }
 return out
}
function examine(obj){
 const p=obj.geometry.attributes.position,id=obj.geometry.index
 assert(p&&id&&p.itemSize===3)
 const samples={}
 // A square contains the actual circle, including its service platform.
 // For other modules test the entire design footprint to the camera envelope.
 const vertices=Array.from({length:p.count},(_,i)=>new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(obj.matrixWorld).toArray())
 const cells=[]
 for(let i=0;i<id.count;i+=3){
  const a=vertices[id.getX(i)],b=vertices[id.getX(i+1)],c=vertices[id.getX(i+2)]
  const x0=Math.min(a[0],b[0],c[0]),x1=Math.max(a[0],b[0],c[0]),z0=Math.min(a[2],b[2],c[2]),z1=Math.max(a[2],b[2],c[2])
  if(x1>=-155&&x0<=190&&z1>=-91&&z0<=120)cells.push({x0,x1,z0,z1,tri:[a,b,c]})
 }
 for(const [key,{x,z,radius}] of Object.entries(layout)){
  const r=key[0]==='D'?16.8:radius
  let min=Infinity,max=-Infinity,faces=0,peak
  for(const {x0,x1,z0,z1,tri} of cells){
   if(x1<x-r||x0>x+r||z1<z-r||z0>z+r)continue
   const sub=clip(clip(clip(clip(tri,0,x-r,1),0,x+r,-1),2,z-r,1),2,z+r,-1)
   if(!sub.length)continue
   faces++
   for(const v of sub){
    min=Math.min(min,v[1])
    if(v[1]>max){max=v[1];peak=v}
   }
  }
  assert(faces>1)
  samples[key]={x,z,r,faces,min,max,peak}
 }
 return {totalFaces:id.count/3,examined:cells.length,samples}
}
const errors=[],surfaces={},dates=[],scans=new Map()
function takeSurvey(g){
 return {coords:g.attributes.position.array.slice(),faces:g.index.array.slice()}
}
function quantity(a,b){
 assert.deepEqual(a.faces,b.faces)
 const xyz=a.coords,other=b.coords
 let affected=0,cut=0,fill=0,net=0,area=0,highest=0,deepest=0
 function vol(points){
  let sum=0
  const o=points[0]
  for(let j=2;j<points.length;j++){
   const u=points[j-1],v=points[j]
   const cross=(u[0]-o[0])*(v[2]-o[2])-(v[0]-o[0])*(u[2]-o[2])
   sum+=Math.abs(cross)*(o[1]+u[1]+v[1])/6
  }
  return sum
 }
 const surf=idx=>{
  const i=3*idx
  assert(xyz[i]===other[i]&&xyz[i+2]===other[i+2])
  const delta=xyz[i+1]-other[i+1]
  highest=Math.max(highest,delta);deepest=Math.min(deepest,delta)
  return [xyz[i],delta,xyz[i+2]]
 }
 for(let k=0;k<a.faces.length;k+=3){
  const q=[surf(a.faces[k]),surf(a.faces[k+1]),surf(a.faces[k+2])]
  if(q.every(v=>v[1]===0))continue
  affected++
  net+=vol(q);area+=vol(q.map(([x,y,z])=>[x,1,z]))
  cut+=vol(clip(q,1,0,1));fill-=vol(clip(q,1,0,-1))
 }
 assert(Math.abs(cut-fill-net)<1e-6&&cut>=0&&fill>=0)
 return {affected,areaOverChangedFacesSqM:area,cutCubicM:cut,fillCubicM:fill,netCubicM:net,maxCutM:highest,maxFillM:-deepest}
}
for(const day of [500,517,518,534,535,573,end,535,518,517,500]){
 const d=data.days[day-1],c=atFrame(frameOf(day,.6)),camera=directed(c)
 world.update(d,c.seconds,{quality:'film',phase:c.phase,selected:c.shot.target,section:camera.section,eye:camera.eye})
 let mesh
 world.scene.traverseVisible(o=>{if(o.name.includes('procedural basalt')){assert(!mesh);mesh=o}})
 assert(mesh)
 const id=sha(mesh.geometry.attributes.position.array)
 if(!surfaces[id]){surfaces[id]=examine(mesh);scans.set(id,takeSurvey(mesh.geometry))}
 const s=surfaces[id].samples,active=d.active.map(k=>s[k])
 const faults=d.active.filter(k=>s[k].max>.05||s[k].min<-.05)
 if(faults.length)errors.push({day,faults})
 dates.push({day,mesh:id,count:active.length,high:Math.max(...active.map(w=>w.max)),low:Math.min(...active.map(w=>w.min)),eastPad:s.D02.max})
}
const [orig,prior,earthwork]=dates
if(orig.mesh!==prior.mesh||orig.mesh===earthwork.mesh)errors.push('wrong grading date')
for(const q of dates)if(q.mesh!==(q.day<518?orig:earthwork).mesh)errors.push('seek '+q.day)
if(orig.mesh!=='e293bb8bd772eb3dde80338c200334ff29dcabb6f8161c4c918f0d60d076df80')errors.push('pre-construction terrain changed')
for(const [k,o] of Object.entries(surfaces[earthwork.mesh].samples))if(o.max>.05||o.min<-.05)errors.push('plan envelope '+k)
const quantities=quantity(scans.get(orig.mesh),scans.get(earthwork.mesh))
world.dispose()
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',errors,quantities,dates,surfaces},null,2))
if(errors.length)process.exitCode=1
