// Offline optical A/B. Render normal geometry, light up ONE unseen building
// with a diagnostic material, then restore and require the original bytes.
// No fixture, calibration colour or test flag is present in the viewer build.
import * as T from 'three'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {studio} from './studio.mjs'
import {cameraAt,viewMatrix} from '../film/camera.js'
import {frameOf} from '../film/timeline.js'
import {layout} from '../scene/layout.js'
import {latchSpec} from '../scene/latch.js'
const state=JSON.parse(readFileSync('data/state.json'))
const last=Number(process.argv[2]||state.days.length),where=process.argv[3]
assert.ok(last>=750&&last<=state.days.length)
const pose=cameraAt(71),cam=new T.PerspectiveCamera(),w=1920,h=1080
const digest=b=>createHash('sha256').update(b).digest('hex')
const files=['data/state.json','scene/latch.js','ui/render.js','ui/polish.js','film/camera.js','tools/polish-proof.mjs']
const out={sol:last,hashes:Object.fromEntries(files.map(k=>[k,digest(readFileSync(k))])),pose,
  test:'temporary emissive override on an active building BEHIND the viewer, then restore and compare pixels',checks:[]}
viewMatrix(T,cam,pose,w/h)
const r=latchSpec.radius,centre=new T.Vector3(...latchSpec.apex).add(new T.Vector3(0,0,-r))
function predicted(xyz){
 // Solve the specular half-vector condition on the actual convex surface.
 const object=new T.Vector3(...xyz),p=centre.clone()
 for(let i=0;i<18;i++){
   const n=object.clone().sub(p).normalize().add(cam.position.clone().sub(p).normalize()).normalize()
   p.copy(centre).addScaledVector(n,r)
 }
 const q=p.clone().project(cam)
 return [(q.x+1)*w/2,(1-q.y)*h/2]
}
const s=await studio({w,h,cinema:true})
try{
 const f=frameOf(last,1)
 const grab=async(i=f)=>s.grab(i,'free','T01','image/png',1,pose)
 const opening=await grab(71),full=await grab()
 assert.equal(full.rec.views[0].reflection.frame,f)
 assert.equal(full.rec.views[0].reflection.faces,6)
 assert.ok(full.rec.views[0].reflection.weight===1)
 assert.notEqual(digest(opening.img),digest(full.img))
 out.first=digest(opening.img);out.clean=digest(full.img);out.probe=full.rec.views[0].reflection
 if(where){
   mkdirSync(where,{recursive:true})
   writeFileSync(where+'/first.png',opening.img);writeFileSync(where+'/built.png',full.img)
 }
 for(const id of ['H02','H01','H03']){
   const site=layout[id],aim=[site.x,3.1,site.z]
   const expected=predicted(aim)
   assert.ok(new T.Vector3(...aim).applyMatrix4(cam.matrixWorldInverse).z>0)
   const info=await s.page.evaluate(({id,w,h,f,pose,expected})=>{
     const {app,grab}=window.sol1000,g=app.world.objects.get(id)
     const gl=app.r.getContext(),read=()=>{
       const v=new Uint8Array(4*w*h)
       gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,v)
       return v
     }
     const a=read(),prev=[]
     let b
     try{
       g.traverseVisible(m=>{
         if(!m.isMesh||!m.material?.emissive)return
         prev.push([m,m.material])
         m.material=m.material.clone()
         m.material.emissive.setRGB(6,.002,11);m.material.emissiveIntensity=1
       })
       grab(f,'free','T01',null,1,pose);b=read()
     }finally{
       for(const [m,orig] of prev){m.material.dispose();m.material=orig}
     }
     let pixels=0,l=w,u=h,maxX=0,maxY=0,sumX=0,sumY=0,near=Infinity
     for(let y=0;y<h;y++)for(let x=0;x<w;x++){
       const i=((h-1-y)*w+x)*4
       if(Math.abs(a[i+2]-b[i+2])<35||b[i+2]-b[i+1]<38)continue
       pixels++;sumX+=x;sumY+=y;l=Math.min(l,x);u=Math.min(u,y);maxX=Math.max(maxX,x);maxY=Math.max(maxY,y)
       near=Math.min(near,Math.hypot(expected[0]-x-.5,expected[1]-y-.5))
     }
     return {id,changedMaterials:prev.length,pixels,bounds:[l,u,maxX,maxY],centroid:[sumX/pixels,sumY/pixels],expected,nearestPx:near}
   },{id,f,w,h,pose,expected})
   const restored=await grab()
   info.restored=digest(restored.img)
   console.error(JSON.stringify(info))
   assert.equal(info.restored,out.clean,'persistent material or render history')
   assert.ok(info.pixels>90&&info.nearestPx<1,id+' not at reflected location')
   out.checks.push(info)
 }
 // Compare with the actual turned-around camera, not the world X axis.
 const reverse=cam.clone();reverse.position.copy(centre);reverse.lookAt(centre.clone().add(new T.Vector3(0,0,1)));reverse.updateMatrixWorld()
 for(const q of out.checks){
   const s=layout[q.id]
   q.directReverseX=new T.Vector3(s.x,3.1,s.z).project(reverse).x
 }
 for(const [a,b] of [[0,1],[1,2],[0,2]]){
   const l=out.checks[a],r=out.checks[b]
   assert.ok((l.centroid[0]-r.centroid[0])*(l.expected[0]-r.expected[0])>0)
   assert.ok((l.centroid[0]-r.centroid[0])*(l.directReverseX-r.directReverseX)<0)
   assert.ok(l.bounds[2]<r.bounds[0])
 }
 assert.equal(s.errors.length+s.network.length,0)
 console.log(JSON.stringify({result:'PASS',...out},null,2))
}finally{await s.close()}
