// Forward and reverse sweep, independent of the DOM and of on-screen counters.
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import * as T from 'three'
import {createWorld,layout,anchors} from '../scene/index.js'
import {atFrame,frameOf} from '../film/timeline.js'
import {directed} from '../film/camera.js'
const raw=fs.readFileSync('data/state.json'),state=JSON.parse(raw)
const n=Number(process.argv[2]||state.days.length)
assert.equal(n,state.days.length)
const hash=raw=>createHash('sha256').update(raw).digest('hex')
const inputSha256=Object.fromEntries(['data/state.json',...fs.readdirSync('scene').sort().filter(x=>x.endsWith('.js')).map(x=>'scene/'+x),'film/camera.js','film/timeline.js','tools/world-audit.mjs'].map(k=>[k,hash(fs.readFileSync(k))]))
const w=createWorld(T,state)
assert.equal(w.objects.size,state.modules.length)
assert.equal(w.crewObjects.size,state.crew.length)
const ids=new Set(),positions=new Set()
for(const r of [...state.modules,...state.crew]){
 const g=(r.id[0]==='C'?w.crewObjects:w.objects).get(r.id)
 assert.ok(g&&g.parent&&g.name===r.id)
 assert.ok(!ids.has(r.id));ids.add(r.id)
 if(r.type){
  const a=layout[r.id],k=[a.x,a.y,a.z].join('/')
  assert(!positions.has(k));positions.add(k)
  assert.equal(g.userData.commissioned,r.sol)
  assert.deepEqual(g.position.toArray(),[a.x,a.y,a.z])
  for(const p of ['center','macro','eye','pov','close','section','front'])assert.ok(anchors[r.id][p].every(Number.isFinite))
 }else assert.equal(g.userData.home,r.home)
}
function sweep(day){
 const clock=atFrame(frameOf(day.sol,.64)),preset=directed(clock),target=clock.shot.target
 assert.equal(clock.sol,day.sol);assert.ok(day.active.includes(target),target+' @'+day.sol)
 w.update(day,clock.seconds,{phase:clock.phase,quality:'film',selected:target,section:preset.section,eye:preset.eye})
 const visible=[],offline=[],crew=[],ships=[],passengers=[],registry=[]
 for(const [id,g] of w.objects)if(g.visible){
  assert.equal(g.userData.active,true);assert.equal(g.userData.moduleId,id)
  visible.push(id);if(g.userData.offline)offline.push(id)
  let mesh=0
  g.traverseVisible(o=>{if(o.isMesh){mesh++;assert(o.matrixWorld.elements.every(Number.isFinite))}})
  assert(mesh>0,'empty '+id);registry.push([id,mesh])
 }
 for(const [id,g] of w.crewObjects)if(g.visible){
  crew.push(id);if(g.userData.onBoard)passengers.push(id)
  assert(g.matrixWorld.elements.every(Number.isFinite))
  assert(visible.includes(g.userData.home));registry.push([id,...g.position.toArray(),g.userData.onBoard])
 }
 for(const [id,g] of w.vehicles)if(g.visible){ships.push(id);registry.push([id,g.userData.eventId,g.userData.people,g.userData.food,...g.position.toArray()])}
 const supply=state.events.find(e=>e.start===day.sol&&e.kind==='supply')
 assert.deepEqual(visible,day.active)
 assert.deepEqual(offline.sort(),[...day.offline].sort())
 assert.deepEqual(crew,state.crew.filter(r=>r.sol<=day.sol).map(r=>r.id))
 assert.equal(crew.length,day.population)
 assert.deepEqual(passengers,supply?day.arrivals:[])
 assert.deepEqual(ships,supply?supply.targets:[])
 return hash(JSON.stringify([registry,offline,ships,preset,clock.frame]))
}
const daily=state.days.map(sweep)
function census(){
 const sets=new Map(),digests=new Set()
 let mesh=0,submittedTriangles=0,instances=0,distinctTriangles=0,baseVertices=0
 w.scene.traverseVisible(o=>{
   if(!o.isMesh)return
   const g=o.geometry,v=g.attributes.position,index=g.index,ct=o.isInstancedMesh?o.count:1,t=(index?index.count:v.count)/3
   assert.ok(Number.isInteger(t)&&ct>=0)
   mesh++;instances+=ct;submittedTriangles+=t*ct
   if(sets.has(g))return
   const h=createHash('sha256').update(v.array)
   if(index)h.update(index.array)
   const sig=h.digest('hex')
   sets.set(g,sig)
   if(!digests.has(sig)){digests.add(sig);distinctTriangles+=t;baseVertices+=v.count}
 })
 return {meshNodes:mesh,meshInstances:instances,sceneTrianglesBeforeFrustum:submittedTriangles,geometryBuffers:sets.size,distinctPositionIndexStreams:digests.size,distinctStreamTriangles:distinctTriangles,distinctStreamVertices:baseVertices,note:'CPU scene graph with visible ancestors, before camera culling. Includes terrain, excludes point sprites. Geometry uniqueness uses position plus index bytes. No claim of pixels visible, engineering parts, or population.'}
}
const last=census()
for(let i=n-1;i>=0;i--)assert.equal(sweep(state.days[i]),daily[i],'reverse seek @'+(i+1))
const first=census()
let total=0
for(let f=0;f<=frameOf(n,1);f++){
 const c=atFrame(f),p=directed(c)
 assert([...p.eye,...p.at,p.mm,p.focus,p.aperture].every(Number.isFinite))
 assert(state.days[c.sol-1].active.includes(c.shot.target))
 assert.ok(p.focus>.01&&p.mm>0);total++
}
w.dispose()
console.log(JSON.stringify({result:'PASS',days:n,framesWithCamera:total,sweeps:2,scope:'One sample per sol in each direction; active module meshes, offline IDs, crew, passenger positions, ships, lens and camera targets. All frame camera targets also checked.',sequenceSHA256:hash(daily.join('\n')),first,last,inputSha256},null,2))
