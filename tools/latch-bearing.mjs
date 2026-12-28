// Read actual fixed bore and rotating drum profiles in the common axial plane.
// Full signed clearance via all 80 inner face normals and all drum vertices.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(state.days.length===+end&&+end>=750,'exact state after gate 750')
const files=['data/state.json','scene/habitat.js','scene/index.js','scene/kit.js','scene/latch.js','film/timeline.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),w=createWorld(T,state)
const latch=w.objects.get('T01').getObjectByName('T01 • latch'),part=x=>latch.getObjectByName('T01 • '+x)
const ring=part('escutcheon'),rotor=part('eccentric')
const sample=t=>w.update(state.days[0],t,{phase:t*24/71,quality:'film'})
sample(0)
function section(g,z){
 const pts=[]
 for(const m of g.children){
  if(!m.isMesh)continue
  const p=m.geometry.attributes.position
  for(let k=0;k<p.count;k++){
   const q=v().fromBufferAttribute(p,k),r=Math.hypot(q.x,q.y)
   if(Math.abs(q.z-z)<1e-6&&r>.115&&r<.123&&!pts.some(a=>a.distanceTo(q)<1e-6))pts.push(q)
  }
 }
 return pts.sort((a,b)=>Math.atan2(a.y,a.x)-Math.atan2(b.y,b.x))
}
let bore=section(ring,.2345),rim=section(rotor,.225),records=[],worst={minClearanceM:1},n=0
test(bore.length>=72&&rim.length>=72,'profile not found: '+bore.length+' vs '+rim.length)
const bearings=bore.map((p,j)=>{
 const q=bore[(j+1)%bore.length],normal=v(q.y-p.y,p.x-q.x,0).normalize()
 return {normal,depth:p.dot(normal)}
})
for(let i=0;i<=26*4;i++){
 sample(i/96)
 const points=rim.map(p=>p.clone().applyMatrix4(rotor.matrix))
 let min=1,where,axis
 for(const {depth,normal} of bearings)for(const p of points){
  n++
  const gap=depth-p.dot(normal)
  if(gap<min){min=gap;where=p.toArray();axis=normal.toArray()}
 }
 const row={frame:i/4,minClearanceM:min,angle:Math.atan2(rotor.matrix.elements[1],rotor.matrix.elements[0]),where,axis}
 if(min<worst.minClearanceM)worst=row
 if(!(i%4))records.push(row)
}
for(const k of files)test(hashes[k]===sha(k),'changed '+k)
w.dispose()
const failed=worst.minClearanceM< -1e-6
console.log(JSON.stringify({result:failed?'FAIL':'PASS',hashes,bore:bore.length,rim:rim.length,n,worst,records},null,2))
process.exitCode=failed?1:0
