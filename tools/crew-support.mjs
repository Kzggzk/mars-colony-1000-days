// Read-only acceptance test. Run from the repository or pass --root PATH --end SOL.
// Uses the rendered meshes, never the production footing, seat or suspension formulas.
import fs from 'node:fs'
import {resolve,join} from 'node:path'
import {pathToFileURL,fileURLToPath} from 'node:url'
import {createRequire} from 'node:module'
import {createHash} from 'node:crypto'
const args=process.argv.slice(2)
const root=resolve(args.includes('--root')?args[args.indexOf('--root')+1]:args[0]&&!args[0].startsWith('-')?args[0]:'.')
const read=s=>fs.readFileSync(join(root,s)),mod=s=>import(pathToFileURL(join(root,s)).href)
const hash=b=>createHash('sha256').update(b).digest('hex')
const src=['data/state.json','data/crew.csv','data/ledger.csv','data/events.csv','film/timeline.js','film/camera.js','scene/index.js','scene/terrain.js','scene/pad.js','scene/crew.js','scene/kit.js','scene/motion.js','scene/cabin.js','scene/layout.js']
const sha256=Object.fromEntries(src.map(s=>[s,hash(read(s))]))
const state=JSON.parse(read('data/state.json')),end=Number(args.includes('--end')?args[args.indexOf('--end')+1]:args[1]&&!args[0].startsWith('-')&&!args[1].startsWith('-')?args[1]:state.days.length)
const EPS=1e-6
const fail=(ok,x)=>{if(!ok)throw Error(x)}
fail(end===state.days.length && end>0 && end<=1000,'Requires an existing exact prefix')
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const T=createRequire(join(root,'package.json'))('three'),v=(...a)=>new T.Vector3(...a),up=v(0,1,0),down=v(0,-1,0)
const near=(x,y)=>Math.abs(x-y)<=EPS,same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const fields=s=>s.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/).map(x=>x.replace(/^"|"$/g,'').replaceAll('""','"'))
function csv(name){
 const [header,...lines]=read('data/'+name+'.csv').toString().trimEnd().split(/\r?\n/),keys=fields(header)
 return lines.map(row=>{const parts=fields(row);fail(parts.length===keys.length,name+' CSV width');return Object.fromEntries(keys.map((k,i)=>[k,parts[i]]))})
}
const roster=csv('crew'),ledger=csv('ledger'),events=csv('events').filter(x=>x.kind==='supply')
const crew=state.crew,flights=state.events.filter(x=>x.kind==='supply')
fail(roster.length===crew.length&&ledger.length===end&&events.length===flights.length,'CSV sizes')
const manifest=new Map(),daily=new Map(),pads=state.modules.filter(x=>x.type==='D').map(x=>x.id)
for(const [i,c] of crew.entries()){
 const r=roster[i],home=state.modules.find(m=>m.id===c.home)
 fail(c.id==='C'+String(i+1).padStart(3,'0')&&c.sol>=1&&c.sol<=end&&(!i||c.sol>=crew[i-1].sol),'non-sequential '+c.id)
 fail(r.id===c.id&&+r.sol===c.sol&&r.home===c.home&&r.event===c.event,'CSV identity '+c.id)
 fail(home&&home.sol<=c.sol&&['H','T'].includes(home.type),'home '+c.id)
 fail(c.sol===1?c.event==='INITIAL':flights.some(e=>e.id===c.event&&e.start===c.sol),'arrival event '+c.id)
 if(!manifest.has(c.event))manifest.set(c.event,[])
 manifest.get(c.event).push(c.id)
}
fail(manifest.get('INITIAL')?.length===4,'initial crew')
for(const [i,e] of flights.entries()){
 const r=events[i],pad=e.targets[0]
 fail(e.start<=end&&e.start===e.end&&e.targets.length===1&&pads.includes(pad)&&!daily.has(e.start),'flight '+e.id)
 fail(e.people>0&&e.people<=16&&manifest.get(e.id)?.length===e.people,'capacity '+e.id)
 fail(r.id===e.id&&+r.start===e.start&&+r.end===e.end&&r.targets===pad&&+r.people===e.people&&+r.food===e.food,'event CSV '+e.id)
 daily.set(e.start,e)
}
for(const [i,d] of state.days.entries()){
 const r=ledger[i],e=daily.get(i+1),arrivals=i===0?manifest.get('INITIAL'):manifest.get(e?.id)||[]
 const n=i===0?4:state.days[i-1].population+arrivals.length
 fail(d.sol===i+1&&+r.sol===d.sol&&d.population===n&&+r.population===n&&n<=d.beds,'population S'+(i+1))
 fail(same(d.arrivals,arrivals)&&(!e||(d.eventIds.includes(e.id)&&d.active.includes(e.targets[0]))),'daily roster S'+d.sol)
 fail(d.ledger.food.delivered===(e?.food||0)&&+r.food_delivered===d.ledger.food.delivered,'delivery S'+d.sol)
 const beds=new Map()
 for(const c of crew.slice(0,n)){
  const count=(beds.get(c.home)||0)+1;beds.set(c.home,count)
  fail(d.active.includes(c.home)&&count<=(c.home[0]==='T'?4:12),'housing '+c.id+' S'+d.sol)
 }
}
const w=createWorld(T,state)
fail(same([...w.crewObjects.keys()],crew.map(c=>c.id))&&same([...w.vehicles.keys()].sort(),[...pads].sort()),'world IDs')
const crewNodes=[]
w.scene.traverse(m=>{if(m.userData.crewId)crewNodes.push(m)})
fail(crewNodes.length===crew.length&&crewNodes.every(m=>m===w.crewObjects.get(m.userData.crewId)),'missing or duplicate crew mesh')
const terrain=w.scene.getObjectByName('Arcadia • procedural basalt / regolith')
const stones=w.scene.children.filter(m=>m.isInstancedMesh&&/^(Basalt fragments|Fragment fans)/.test(m.name))
fail(terrain&&stones.length,'terrain or stones missing')
const staticSet=[terrain,...stones],cached=new Map(),boots=new Map()
function bootVertices(g){
 const all=new Map()
 for(const m of g.children.filter(m=>m.isMesh)){
  const p=m.geometry.attributes.position
  for(let i=0;i<p.count;i++){
   const q=v().fromBufferAttribute(p,i).applyMatrix4(m.matrix)
   if(q.y<.19)all.set(q.toArray().join('/'),[q,m,i])
  }
 }
 return [-1,1].flatMap(s=>{
  const sole=[...all.values()].filter(([q])=>q.x*s>0),min=Math.min(...sole.map(([q])=>q.y))
  const four=sole.filter(([q])=>q.y<min+EPS)
  fail(four.length===4,'degenerate shoe '+g.name)
  return four.map(([,m,i])=>({m,i}))
 })
}
for(const [id,g] of w.crewObjects)boots.set(id,bootVertices(g))
const ships=new Map()
for(const [id,ship] of w.vehicles){
 const body=ship.getObjectByName('D • sprung cabin'),seats=body.getObjectByName('D • seat indicators').children.filter(m=>/^D • station /.test(m.name))
 const deck=body.children.filter(m=>m.isMesh)
 fail(seats.length===16&&deck.length,'missing proper seat indicators or deck '+id)
 ships.set(id,{ship,body,seats,deck})
}
const ray=(o,dir,far,list)=>new T.Raycaster(o,dir,0,far).intersectObjects(list,false)[0]
const offset=(p,h)=>v(p.x,p.y+h,p.z)
const last=frameOf(end,1),ref=new Map(),surfacePoints=[],seenSols=new Set()
const report={end,range:[0,last],frames:last+1,crew:crew.length,pads,epsilonM:EPS,
 terrain:{ids:0,personFrames:0,corners:0,staticRays:0,solidRays:0,maxAbsGapM:0,maxDriftM:0},
 cabin:{personFrames:0,corners:0,plateRays:0,maxAbsGapM:0,minPlateSlabGapM:null,maxPlateSlabGapM:null,maxDriftM:0},
 flights:{},sha256:{...sha256,checker:hash(fs.readFileSync(fileURLToPath(import.meta.url)))}}
const ground=report.terrain,cabin=report.cabin
// Pose and mesh revision are checked every frame. Only reuse a ray hit while
// the actual supporting surface, matrix and set of sampled feet are unchanged.
function unchanged(m,extra=0){
 const p=m.geometry.attributes.position,a=m.geometry.index,b=m.instanceMatrix,k=cached.get(m)
 if(k&&k.p===p&&k.pv===p.version&&k.a===a&&k.av===a?.version&&k.b===b&&k.bv===b?.version&&k.count===m.count&&k.extra===extra&&k.m.equals(m.matrixWorld))return true
 cached.set(m,{m:m.matrixWorld.clone(),p,pv:p.version,a,av:a?.version,b,bv:b?.version,count:m.count,extra})
 return false
}
function checkGround(begin){
 const changed=staticSet.map(m=>{fail(m.visible,'hidden ground '+m.name);return !unchanged(m)}).some(Boolean)
 for(let i=changed?0:begin;i<surfacePoints.length;i++){
  const {p,key}=surfacePoints[i],hit=ray(offset(p,.37),down,.6,staticSet)
  ground.staticRays++
  fail(hit&&hit.object===terrain&&near(p.y,hit.point.y),'ground '+key+' gap '+(p.y-hit?.point.y)+' mesh '+hit?.object.name)
  ground.maxAbsGapM=Math.max(ground.maxAbsGapM,Math.abs(p.y-hit.point.y))
 }
}
const bounds=new T.Box3()
function checkSolid(m){
 if(!m.isMesh||unchanged(m,surfacePoints.length))return
 if(m.isInstancedMesh){m.computeBoundingBox();bounds.copy(m.boundingBox)}
 else{m.geometry.computeBoundingBox();bounds.copy(m.geometry.boundingBox)}
 bounds.applyMatrix4(m.matrixWorld)
 for(const {p,key} of surfacePoints){
  if(p.y+.37<bounds.min.y||p.y-EPS>bounds.max.y||p.x<bounds.min.x||p.x>bounds.max.x||p.z<bounds.min.z||p.z>bounds.max.z)continue
  ground.solidRays++
  const hit=ray(offset(p,.37),down,.37+EPS,[m])
  fail(!hit||hit.point.y<=p.y+EPS,'hardware at '+key+' intrusion '+(hit?.point.y-p.y)+' '+m.name)
 }
}
function checkCabin(p,deck,key){
 const top=ray(offset(p,.031),down,.08,deck),slab=ray(offset(p,-.041),down,.16,deck),underside=ray(offset(p,-.090),up,.09,deck)
 fail(top&&slab&&underside,'missing deck contact '+key)
 const gap=Math.abs(top.point.y-p.y),joint=underside.point.y-slab.point.y
 fail(gap<=EPS&&joint<=EPS&&joint>=-.001&&near(top.point.y-underside.point.y,.052),'plate '+key+' gap '+gap+' joint '+joint)
 cabin.maxAbsGapM=Math.max(cabin.maxAbsGapM,gap)
 cabin.minPlateSlabGapM=Math.min(cabin.minPlateSlabGapM??Infinity,joint)
 cabin.maxPlateSlabGapM=Math.max(cabin.maxPlateSlabGapM??-Infinity,joint)
 cabin.plateRays+=3
}
for(let f=0;f<=last;f++){
 const t=atFrame(f),d=state.days[t.sol-1],e=daily.get(t.sol),pad=e?.targets[0],cam=directed(t)
 fail(d&&t.sol<=end&&f>=frameOf(t.sol)&&f<=frameOf(t.sol,1),'scope f'+f)
 seenSols.add(t.sol)
 w.update(d,t.seconds,{quality:'film',phase:t.phase,selected:t.shot.target,eye:cam.eye,section:!!cam.section})
 const begin=surfacePoints.length,flight=e?ships.get(pad):null,inv=flight?.body.matrixWorld.clone().invert()
 let board=0,count=0
 if(e){
  const q=report.flights[e.id]??={sol:t.sol,pad,first:f,last:f,frames:0,people:e.people,foodKg:e.food,passengerFrames:0,firstId:d.arrivals[0],lastId:d.arrivals.at(-1)}
  q.last=f;q.frames++
 }
 for(const [id,{ship,seats}] of ships){
  const active=d.active.includes(id),on=id===pad,u=ship.userData
  fail(w.objects.get(id).visible===active&&ship.visible===on&&u.eventId===(on?e.id:null)&&u.people===(on?e.people:0)&&u.food===(on?e.food:0),'ship '+id+' f'+f)
  if(active)for(const [i,s] of seats.entries()){
   const occ=(on&&d.arrivals[i])||null
   fail(s.userData.occupant===occ&&s.visible===!!occ,'seat '+id+' '+i+' f'+f)
  }
 }
 for(const c of crew){
  const g=w.crewObjects.get(c.id),u=g.userData,k=c.id+' f'+f,on=!!e&&c.event===e.id
  fail(g.name===c.id&&u.crewId===c.id&&u.home===c.home&&g.visible===(c.sol<=d.sol)&&u.onBoard===on,'identity '+k)
  if(!g.visible)continue
  count++
  const tag=(on?e.id:'terrain')+'/'+c.id,slot=on?cabin:ground
  if(on){
   const seat=flight.seats[board++],pos=g.getWorldPosition(v()),station=seat.getWorldPosition(v())
   fail(seat.userData.occupant===c.id&&near(pos.x,station.x)&&near(pos.z,station.z),'wrong physical seat '+k)
   report.flights[e.id].passengerFrames++
  }
  const points=boots.get(c.id).map(({m,i})=>{
   fail(m.visible&&m.parent===g,'hidden soles '+k)
   return v().fromBufferAttribute(m.geometry.attributes.position,i).applyMatrix4(m.matrixWorld)
  })
  const first=!ref.has(tag),local=on?points.map(p=>p.clone().applyMatrix4(inv)):points
  if(first){ref.set(tag,local);if(!on)ground.ids++}
  for(const [j,p] of points.entries()){
   const delta=local[j].distanceTo(ref.get(tag)[j])
   fail(delta<=EPS,'drift '+k+' corner '+j+' by '+delta)
   slot.maxDriftM=Math.max(slot.maxDriftM,delta)
   if(on)checkCabin(p,flight.deck,k)
   else if(first)surfacePoints.push({p,key:k+' corner '+j})
  }
  slot.personFrames++;slot.corners+=points.length
 }
 fail(count===d.population&&board===(e?.people||0),'headcount f'+f)
 checkGround(begin)
 for(const m of w.objects.values())if(m.visible)m.traverseVisible(checkSolid)
}
fail(seenSols.size===end&&flights.length===Object.keys(report.flights).length,'incomplete timeline')
fail(ground.ids===crew.filter(c=>c.sol<end||c.sol===1).length,'exterior coverage')
for(const e of flights){
 const q=report.flights[e.id]
 fail(q.first===frameOf(e.start)&&q.last===frameOf(e.start,1)&&q.passengerFrames===e.people*q.frames,'flight coverage '+e.id)
}
for(const s of src)fail(sha256[s]===hash(read(s)),'source changed '+s)
w.dispose()
console.log(JSON.stringify({result:'PASS',...report},null,2))
