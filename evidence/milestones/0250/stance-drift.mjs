// Independent displacement regression. World frame while on terrain and vehicle
// cabin frame while on board. Do not compare across transfers between the two.
import {createRequire} from 'node:module'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const root=resolve(process.argv[2]||'.'),path=k=>join(root,k),mod=k=>import(pathToFileURL(path(k)).href)
const {createWorld}=await mod('scene/index.js'),{atFrame}=await mod('film/timeline.js')
const T=createRequire(path('package.json'))('three'),state=JSON.parse(readFileSync(path('data/state.json')))
if(state.days.length!==250)throw Error('Requires Sol 250')
const w=createWorld(T,state),body=w.vehicles.get('D01').getObjectByName('D • sprung cabin'),ref=new Map()
const sole=new Map()
for(const [k,g] of w.crewObjects){
 const all=new Map()
 for(const m of g.children.filter(q=>q.isMesh)){
  const p=m.geometry.attributes.position
  for(let i=0;i<p.count;i++){
   const x=new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(m.matrix)
   if(x.y<.009)all.set(x.toArray().join('/'),x)
  }
 }
 if(all.size!==8)throw Error('boot geometry '+k)
 sole.set(k,[...all.values()])
}
const range=[0,1086],stats={exterior:{frames:0,corners:0,maxDriftM:0},cabin:{frames:0,corners:0,maxDriftM:0}}
const expected=new Map(state.crew.map(rec=>[rec.id,rec]))
for(let f=range[0];f<=range[1];f++){
 const t=atFrame(f);if(t.sol>250)throw Error('scope')
 const d=state.days[t.sol-1]
 w.update(d,t.seconds,{quality:'film',phase:t.phase,selected:t.shot.target})
 const inv=body.matrixWorld.clone().invert()
 let count=0
 for(const [k,g] of w.crewObjects){
  const rec=expected.get(k)
  if(g.visible!==(rec.sol<=d.sol))throw Error('visibility '+k+' f'+f)
  if(!g.visible)continue
  count++
  const onboard=rec.sol>1&&d.sol===rec.sol
  if(g.userData.onBoard!==onboard)throw Error('transfer '+k+' f'+f)
  const tag=onboard?'cabin':'exterior',key=tag+k,slot=stats[tag]
  const mx=onboard?inv.clone().multiply(g.matrixWorld):g.matrixWorld
  const points=sole.get(k).map(p=>p.clone().applyMatrix4(mx))
  if(!ref.has(key))ref.set(key,points)
  const deltas=points.map((p,i)=>p.distanceTo(ref.get(key)[i]))
  slot.frames++;slot.corners+=deltas.length
  slot.maxDriftM=Math.max(...deltas,slot.maxDriftM)
 }
 if(count!==d.population)throw Error('manifest')
}
const ok=Object.values(stats).every(q=>q.maxDriftM<1e-6)&&atFrame(range[1]).sol===250
const sha256=Object.fromEntries(['data/state.json','scene/crew.js','scene/terrain.js','scene/pad.js','film/timeline.js'].map(k=>[k,createHash('sha256').update(readFileSync(path(k))).digest('hex')]))
console.log(JSON.stringify({result:ok?'PASS':'FAIL',range,frames:range[1]+1,stats,sha256},null,2))
w.dispose();process.exitCode=ok?0:1
