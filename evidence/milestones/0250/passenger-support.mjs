// Independent real boot, platform and seat-deck probes for D01 and exterior checks.
import fs from 'node:fs'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash} from 'node:crypto'
const root=resolve(process.argv[2]||'.'), read=k=>fs.readFileSync(join(root,k))
const T=createRequire(join(root,'package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const mod=k=>import(pathToFileURL(join(root,k)).href)
const {createWorld}=await mod('scene/index.js'),{atFrame}=await mod('film/timeline.js')
const state=JSON.parse(read('data/state.json'));if(state.days.length!==250)throw Error('Require Sol 250')
const world=createWorld(T,state),body=world.vehicles.get('D01').getObjectByName('D • sprung cabin')
const terrain=world.scene.getObjectByName('Arcadia • procedural basalt / regolith')
const geometry=g=>g.children.filter(x=>x.isMesh)
function bottoms(g){
 const all=new Map()
 for(const m of geometry(g)){
  const p=m.geometry.attributes.position
  for(let i=0;i<p.count;i++){
   const q=v().fromBufferAttribute(p,i).applyMatrix4(m.matrix)
   if(q.y<.19)all.set(q.toArray().join('/'),q)
  }
 }
 const left=[],right=[]
 for(const p of all.values())(p.x<0?left:right).push(p)
 return [left,right].map(a=>{const min=Math.min(...a.map(q=>q.y)); return a.filter(q=>q.y<min+1e-6)})
}
const soles=new Map([...world.crewObjects].map(([k,g])=>[k,bottoms(g)]))
const ray=(p,dir,list,far=.6)=>new T.Raycaster(p,dir,0,far).intersectObjects(list,false)[0]
const replay=f=>{const t=atFrame(f);if(t.sol>250)throw Error('scope');world.update(state.days[t.sol-1],t.seconds,{quality:'film',phase:t.phase,selected:t.shot.target})}
const report={sha256:Object.fromEntries(['scene/crew.js','scene/pad.js','scene/terrain.js','data/state.json'].map(s=>[s,createHash('sha256').update(read(s)).digest('hex')])),flight:{},exterior:{}}
const errors=[]
for(const [name,lo,hi,passengers] of [['E02',552,623,8],['E04',816,863,12]]){
 const cabin=geometry(body)
 const q=report.flight[name]={passengerFrames:0,boots:0,corners:0,maxSoleGapM:0,maxBelowPlateGapM:-Infinity,minBelowPlateGapM:Infinity,missingCorners:0}
 for(let f=lo;f<=hi;f++){
  replay(f)
  let count=0
  for(const [k,g] of world.crewObjects){
   if(!g.userData.onBoard||!g.visible)continue
   count++;q.passengerFrames++
   for(const foot of soles.get(k)){
    q.boots++
    if(foot.length<3)errors.push('degenerate boot '+k)
    for(const p of foot){
     q.corners++
     const a=p.clone().applyMatrix4(g.matrixWorld)
     const top=ray(a.clone().add(v(0,.031,0)),v(0,-1,0),cabin,.08)
     const slab=ray(a.clone().add(v(0,-.041,0)),v(0,-1,0),cabin,.16)
     const underside=ray(a.clone().add(v(0,-.090,0)),v(0,1,0),cabin,.09)
     if(!top||!slab||!underside){q.missingCorners++;continue}
     q.maxSoleGapM=Math.max(q.maxSoleGapM,Math.abs(a.y-top.point.y))
     q.maxBelowPlateGapM=Math.max(q.maxBelowPlateGapM,underside.point.y-slab.point.y)
     q.minBelowPlateGapM=Math.min(q.minBelowPlateGapM,underside.point.y-slab.point.y)
    }
   }
  }
  if(count!==passengers)errors.push(name+' manifest f'+f)
 }
 if(q.missingCorners||q.maxSoleGapM>1e-6||q.maxBelowPlateGapM>1e-6)errors.push(name+' boot/platform contact')
}
for(const f of [0,1086]){
 replay(f)
 const solids=[terrain,...world.scene.children.filter(m=>m.isInstancedMesh&&/^(Basalt fragments|Fragment fans)/.test(m.name))]
 for(const g of world.objects.values())if(g.visible)g.traverseVisible(m=>{if(m.isMesh)solids.push(m)})
 const q=report.exterior[f]={boots:0,fullyAbove:0,fullyBelow:0,minGapM:Infinity,maxGapM:-Infinity,byCrew:{}}
 for(const [k,g] of world.crewObjects){
  if(g.userData.onBoard||!g.visible)continue
  const legs=q.byCrew[k]=[]
  for(const foot of soles.get(k)){
   const gaps=[]
   for(const p of foot){
    const a=p.clone().applyMatrix4(g.matrixWorld),ground=ray(a.clone().add(v(0,.37,0)),v(0,-1,0),solids)
    if(!ground)throw Error('no support '+k)
    gaps.push(a.y-ground.point.y)
   }
   const low=Math.min(...gaps),high=Math.max(...gaps)
   q.boots++;if(low>.001)q.fullyAbove++;if(high<-.001)q.fullyBelow++
   q.maxGapM=Math.max(q.maxGapM,high);q.minGapM=Math.min(q.minGapM,low)
   legs.push([low,high])
  }
 }
 if(q.boots!==2*state.days[atFrame(f).sol-1].population||q.maxGapM>1e-6||q.minGapM< -1e-6||
    q.fullyAbove||q.fullyBelow)errors.push('external boots f'+f)
}
world.dispose()
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',errors,...report},null,2))
process.exitCode=errors.length?1:0
