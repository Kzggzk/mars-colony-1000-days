// Inspect holes from the actual finished model. Conduit end topology and
// face identity are tested separately in the surfaces archive.
import assert from 'node:assert/strict'
import {readFileSync,readdirSync} from 'node:fs'
import {createHash} from 'node:crypto'
import * as T from 'three'
import {createWorld} from '../scene/index.js'
import {atFrame,frameOf} from '../film/timeline.js'
import {directed,viewMatrix} from '../film/camera.js'
import {portrait} from '../film/portrait.js'
const sha=k=>createHash('sha256').update(readFileSync(k)).digest('hex')
const inputs=Object.fromEntries(['data/state.json','film/camera.js','film/portrait.js','film/timeline.js','tools/installation.mjs',...readdirSync('scene').sort().filter(n=>n.endsWith('.js')).map(n=>'scene/'+n)].map(k=>[k,sha(k)]))
const state=JSON.parse(readFileSync('data/state.json')),w=createWorld(T,state)
assert.equal(state.days.length,1000)
const at=day=>{
 const c=atFrame(frameOf(day.sol,.75))
 w.update(day,c.seconds,{quality:'film',phase:c.phase,selected:c.shot.target})
 w.scene.updateMatrixWorld(true)
}
at(state.days.at(-1))
const surface=w.scene.children.filter(o=>o.geometry?.attributes?.levelled)
assert.equal(surface.length,1)
const v=(...q)=>new T.Vector3(...q),ground=new T.Raycaster(v(),v(0,-1,0)),el=new T.Box3(),feet=new T.Box3()
const green=state.modules.filter(e=>e.type==='G')
const glands=new Map(),meta=[],summary={result:'PASS',scope:'m. Ground skin by mesh ray tests, conservative box separation of the moving tray and crew at 1 sample per sol, not a load or seal test. Both camera gates include each visible module mesh vertex in the 102-frame whole-field shot. Ground, crew, ships, atmosphere and site-spanning service ribbons are excluded from that projection.',inputs,meta,crewBoxes:0,crewPairs:0,deckBoxes:0,labelChecks:0,firstSeen:{},gates:[]}
assert.equal(green.length,12)
for(const m of green){
 const node=w.objects.get(m.id),plug=node.getObjectByName(m.id+' • cable transit')
 assert.equal(plug.parent,node);assert.equal(node.userData.moduleId,m.id)
 const deck=node.getObjectByName('Harvest • extraction deck'),b=new T.Box3().setFromObject(plug,true)
 assert.ok(!b.isEmpty()&&deck)
 const r={id:m.id,from:m.sol,min:b.min.toArray(),max:b.max.toArray(),grade:[],deckGapX:Infinity,nearestCrew:Infinity}
 for(let k=0;k<25;k++){
  const u=k%5/4,z=Math.floor(k/5)/4
  ground.ray.origin.set(b.min.x+(b.max.x-b.min.x)*u,2,b.min.z+(b.max.z-b.min.z)*z)
  const g=ground.intersectObject(surface[0],false)[0]
  assert(g&&g.point.y>b.min.y&&g.point.y<.14)
  r.grade.push(g.point.y)
 }
 r.minBurial=Math.min(...r.grade)-b.min.y
 r.minLip=.14-Math.max(...r.grade)
 meta.push(r);glands.set(m.id,{node,plug,b,deck,r})
}
for(const day of state.days){
 at(day)
 const built=[]
 for(const {node,plug,b,deck,r}of glands.values()){
  summary.labelChecks++
  assert.equal(plug.visible&&node.visible,day.sol>=r.from)
  if(!node.visible)continue
  built.push({b,r});summary.firstSeen[r.id]??=day.sol
  el.setFromObject(deck,true);const gap=el.min.x-b.max.x
  assert(Number.isFinite(gap)&&gap>1)
  r.deckGapX=Math.min(r.deckGapX,gap);summary.deckBoxes++
 }
 for(const [id,g]of w.crewObjects){
  if(!g.visible)continue
  feet.setFromObject(g,false)
  assert(!feet.isEmpty())
  summary.crewBoxes++
  for(const {b,r}of built){
   const gap=Math.hypot(...['x','y','z'].map(k=>Math.max(b.min[k]-feet.max[k],feet.min[k]-b.max[k],0)))
   assert(gap>0,'contact '+id+' '+r.id+' sol '+day.sol)
   if(gap<r.nearestCrew)Object.assign(r,{nearestCrew:gap,idCrew:id,atSol:day.sol})
   summary.crewPairs++
  }
 }
}
const cam=new T.PerspectiveCamera(),m=new T.Matrix4(),p=v(),mesh=new T.Matrix4()
const sweep=[...Array(102)].map((_,i)=>3264+i)
for(const [aspect,direct]of [[16/9,directed],[9/16,portrait]]){
 const gate={aspect,frames:0,modules:0,vertices:0,maxX:0,maxY:0}
 for (const f of sweep){
  const c=atFrame(f),a=direct(c),vf=viewMatrix(T,cam,a,aspect)
  assert.equal(c.shot.id,'41A')
  w.update(state.days[999],c.seconds,{quality:'film',phase:c.phase,selected:c.shot.target,eye:a.eye})
  w.scene.updateMatrixWorld(true)
  const n0=gate.modules
  for(const [id,g]of w.objects){
   assert(g.visible)
   let count=0
   g.traverseVisible(o=>{
    if(!o.isMesh||o.material?.opacity===0)return
    for(let j=o;j&&j!==g;j=j.parent)if(j.name.endsWith(' • umbilical'))return
    const attr=o.geometry.attributes.position
    const exposures=o.isInstancedMesh?o.count:1
    for(let e=0;e<exposures;e++){
     if(o.isInstancedMesh){o.getMatrixAt(e,mesh);m.multiplyMatrices(vf,o.matrixWorld).multiply(mesh)}
     else m.multiplyMatrices(vf,o.matrixWorld)
     for(let j=0;j<attr.count;j++){
      p.fromBufferAttribute(attr,j).applyMatrix4(m)
      const x=Math.abs(p.x),y=Math.abs(p.y)
      if(!(p.z>=-1&&p.z<=1&&x<1&&y<1))throw Error('frustum '+f+' '+id+' '+o.name+' '+p.toArray())
      if(x>gate.maxX)Object.assign(gate,{maxX:x,atX:[id,f]})
      if(y>gate.maxY)Object.assign(gate,{maxY:y,atY:[id,f]})
     }
     count+=attr.count
    }
   })
   assert(count>0);gate.modules++;gate.vertices+=count
  }
  assert.equal(gate.modules-n0,62)
  gate.frames++
 }
 gate.nearestHorizontalEdgeFraction=(1-gate.maxX)/2
 gate.nearestVerticalEdgeFraction=(1-gate.maxY)/2
 summary.gates.push(gate)
}
for(const [k,h]of Object.entries(inputs))assert.equal(h,sha(k))
w.dispose();console.log(JSON.stringify(summary,null,2))
