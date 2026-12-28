// Independent probes for E15. Do not import poses, electrical outputs, preset constants or driver state.
// node receipt0800.mjs REPO
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const root=resolve(process.argv[2]),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,reason)=>{if(!ok)throw Error(reason)},hash=b=>createHash('sha256').update(b).digest('hex')
test(state.days.length===800&&state.events.at(-1).id==='E15','exact date required')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/cabin.js','scene/motion.js','scene/pad.js','scene/receipt.js','scene/ice.js','scene/distribution.js','scene/kit.js','scene/crew.js','scene/habitat.js','scene/industry.js']
const hashes=Object.fromEntries(files.map(k=>[k,hash(read(k))]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const world=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),issues=[],signature=new Map()
const pad=world.objects.get('D02'),ship=world.vehicles.get('D02'),tag=ship.getObjectByName('D02 • batch E15'),rack=pad.getObjectByName('D02 • E15 receiver')
const cart=ship.getObjectByName('Cargo pallet'),deck=cart.getObjectByName('Cargo deck'),jaw=rack.getObjectByName('E15 • jaw'),arm=rack.getObjectByName('E15 • retaining arm')
const board=world.objects.get('I06').getObjectByName('I06 • distribution'),display=board.getObjectByName('I06 • water digits')
const report={first:frameOf(751),last:frameOf(800,1),checkedFrames:0,reverseFrames:0,jumpChecks:0,cargoStrokes:0,digitRays:0,counterRays:0,countSegments:0,rays:0,comparedSegments:0,strokesLost:0,displayHidden:0,minMarginAt540:1000,maxCartDriftM:0,maxDeckGapM:0,maxTagGapM:0,maxFootGapM:0,maxShoeGapM:0,maxJawErrorM:0,maxJawPenetrationM:0,maxPistonGapM:0,lighting:0,soleSamples:0,contactSamples:0,displaySamples:0}
const counts=board.getObjectByName("I06 • station counts").children.find(o=>o.isMesh)
const trace=[],readings=[],EPS=1e-6,meshes=g=>g.children.filter(m=>m.isMesh),bounds=g=>new T.Box3().setFromObject(g,true)
const err=(ok,frame,reason,detail)=>{if(!ok&&issues.length<30)issues.push({frame,reason,detail})}
const max=(k,a)=>{report[k]=Math.max(report[k]||0,Math.abs(a))}
const point=(m,x,y,z)=>v(x,y,z).applyMatrix4(m.matrixWorld)
let oldShoe=Infinity,oldAngle=-Infinity,stopPos=null,previous=null,seat=null,lock=null,stop=null,green=null,firstMove=null,firstPivot=null
const hit=(ms,x,y,z,dx,dy,dz)=>{ray.set(v(x,y,z),v(dx,dy,dz));report.rays++;const h=ray.intersectObjects(ms,false)[0];test(h,'missing intersection at '+[x,y,z]+' on '+ms[0]?.name);return h.point}
function sight(mesh,M,pos,type,f){
 let p=pos.clone().project(cam)
 const border=Math.min((1-Math.abs(p.x))*480,(1-Math.abs(p.y))*270)
 report.minMarginAt540=Math.min(report.minMarginAt540,border)
 ray.set(cam.position,pos.clone().sub(cam.position).normalize());report.rays++
 const h=ray.intersectObjects(M,false)[0]
 if(h?.object!==mesh||border<0){
   report[type==='cart'?'strokesLost':'displayHidden']++
   err(false,f,'blocked '+type,{border,mesh:h?.object?.name,part:h?.object?.parent.name,at:pos.toArray()})
 }
}
const naturalCodes=['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg']
function readWater(d,t,watch,f){
 const m=meshes(display)[0],col=m.geometry.attributes.color,p=m.geometry.attributes.position
 const list=[];if(watch)world.objects.get('I06').traverseVisible(q=>{if(q.isMesh)list.push(q)})
 const n=p.count/140;test(n===24,'5 x 7 x 4')
 const values=[]
 for(let j=0;j<4;j++){
   let s=''
   for(let i=0;i<5;i++){
     let lit=''
     for(let b=0;b<7;b++){
       const k=((j*5+i)*7+b)*24;let light=0,point=v()
       for(let m=0;m<24;m++){
         point.add(v().fromBufferAttribute(p,k+m))
         light+=Math.max(col.getX(k+m),col.getY(k+m),col.getZ(k+m))
       }
       if(light>24*.25)lit+='abcdefg'[b]
       if(watch){sight(m,list,point.multiplyScalar(1/24).applyMatrix4(m.matrixWorld),'water',f);report.digitRays++}
       report.comparedSegments++
     }
     const index=naturalCodes.indexOf(lit)
     test(!lit||index>=0,'invalid lit segments '+lit)
     s+=lit?String(index):' '
   }
   values.push((+s)/10)
 }
 const G=d.active.filter(k=>k.startsWith('G')).length,I=d.active.filter(k=>k.startsWith('I')).length
 const net=1.4*d.population+1.5*G,required=[net,d.ledger.water.produced,32*I,0]
 const countColor=counts.geometry.attributes.color,countPoint=counts.geometry.attributes.position
 let visibleCount=''
 test(countColor.count===3*7*24,'station count grid')
 for(let q=0;q<3;q++){
   let segments=''
   for(let bit=0;bit<7;bit++){
     const idx=(7*q+bit)*24,mid=v();let intensity=0
     for(let i=idx;i<idx+24;i++){
      mid.add(v().fromBufferAttribute(countPoint,i))
      intensity+=Math.max(countColor.getX(i),countColor.getY(i),countColor.getZ(i))
     }
     if(intensity/24>.25)segments+='abcdefg'[bit]
     if(watch){sight(counts,list,mid.multiplyScalar(1/24).applyMatrix4(counts.matrixWorld),'water',f);report.counterRays++}
     report.countSegments++
   }
   test(!segments||naturalCodes.includes(segments),'invalid station count')
   visibleCount+=segments?String(naturalCodes.indexOf(segments)):' '
 }
 err(visibleCount===String(G).padStart(2,' ')+String(I),f,'wrong counter',{G,I,visibleCount})
 err(values.every((x,i)=>Math.abs(x-required[i])<.050001),f,'water digits',{values,required})
 if(d.sol===765||d.sol===779||d.sol===780||watch||d.sol===800)readings.push({f,sol:d.sol,n:d.population,G,I,values,visibleCount,watch})
 report.displaySamples++
 if(d.sol===800||d.sol===765){
  const [x0,y0,z0]=board.getWorldPosition(v()).toArray()
  const group=meshes(world.objects.get('I06')),bp=meshes(board)
  for(const sx of [-1,1])for(const dx of [-.218,0,.218])for(const dz of [-.16,0,.16]){
   const x=x0+1.1395*sx+dx,z=z0-.175+dz
   const a=hit(group,x,.282,z,0,-1,0),b=hit(bp,x,.225,z,0,1,0)
   max('maxFootGapM',a.y-b.y);report.soleSamples++
  }
 }
 return values
}
function sample(f,reverse=false,extra=false){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t),s=d.sol,arrival=s===780
 test(f>=0&&s<=800&&frameOf(s,t.phase)===f,'inverse frame '+f)
 world.update(d,t.seconds,{quality:'film',selected:t.shot.target,phase:t.phase,section:!!c.section,eye:c.eye});viewMatrix(T,cam,c,16/9)
 const values=[]
 for(const [id,m] of world.objects){
  test(m.visible===d.active.includes(id),'unavailable '+id+' at '+f)
  if(m.visible&&['D02','G09','G10','I06','H07','H08','T01'].includes(id))m.traverseVisible(g=>{if(g.isMesh)values.push([g.name,...g.matrixWorld.elements])})
 }
 for(const [id,m]of world.crewObjects){
  if(!m.visible)continue
  test(m.userData.onBoard===(arrival&&d.arrivals.includes(id)),'aboard '+id)
  values.push([id,m.userData.home,m.userData.onBoard,...m.matrixWorld.elements])
 }
 if(s>=751){
   test(ship.visible===arrival&&rack.visible===arrival&&tag.visible===arrival,'stale assembly '+f)
   test(world.vehicles.get('D01').visible===false,'second ship')
 }
 if(s>=765){
   if(!reverse)readWater(d,t,t.shot.rig==='balance',f)
   values.push(hash(Buffer.from(meshes(display)[0].geometry.attributes.color.array.buffer)),hash(Buffer.from(counts.geometry.attributes.color.array.buffer)))
 }
 const h=hash(JSON.stringify(values))
 if(reverse){
   err(signature.get(f)===h,f,'reversal',h)
   report[extra?'jumpChecks':'reverseFrames']++;return
 }
 signature.set(f,h);report.checkedFrames++
 if(!arrival)return
 test(tag.userData.flightTotalKg===5600&&tag.userData.flightPassengers===12&&tag.userData.crewRange==='C085-096','cargo tag')
 const units=rack.children.filter(m=>m.name.includes('jack'))
 test(units.length===4,'jack count')
 const tagX=tag.getWorldPosition(v()),at=cart.getWorldPosition(v())
 const j=jaw.getWorldPosition(v()),isGreen=rack.getObjectByName('E15 • locked').visible
 test(isGreen!==rack.getObjectByName('E15 • pending').visible,'dual/unlit lamp')
 let tops=[],gaps=[],endGap=null
 for(const unit of units){
  const root=unit.getWorldPosition(v()),foot=meshes(unit),shoe=unit.children.find(a=>a.name.includes('shoe'))
  const h=bounds(shoe),plate=hit(meshes(pad),root.x,.227,root.z,0,-1,0)
  max('maxDeckGapM',bounds(foot[0]).min.y-plate.y)
  const rods=unit.children.filter(x=>x.isGroup&&x!==shoe).map(g=>bounds(g))
  max('maxPistonGapM',h.min.y-Math.max(...rods.map(b=>b.max.y)))
  tops.push(h.max.y)
  if(at.z>=102.172999){
   for(const dx of [-.019,0,.019])for(const dz of [-.054,0,.054]){
     const x=root.x+dx,z=root.z+dz
     const lower=hit([deck],x,.5,z,0,1,0),top=hit(meshes(shoe),x,.525,z,0,-1,0)
     const gap=lower.y-top.y;gaps.push(gap);report.contactSamples++
     err(gap>=-EPS,f,'shoe through deck',gap)
   }
  }
 }
 err(Math.max(...tops)-Math.min(...tops)<EPS,f,'uneven jack',tops)
 if(tops[0]>.341+EPS&&firstMove==null)firstMove=f
 if(arm.rotation.z>-1.1+EPS&&firstPivot==null)firstPivot=f
 if(gaps.length){
  if(!stopPos){stopPos=at.clone();stop=f}
  max('maxCartDriftM',stopPos.distanceTo(at))
  const gap=Math.max(...gaps)
  err(gap<=oldShoe+EPS&&arm.rotation.z>=oldAngle-EPS,f,'reverse motion',{gap})
  oldShoe=gap;oldAngle=arm.rotation.z
  if(gap<EPS&&seat==null)seat=f
  if(seat!==null)max('maxShoeGapM',gap)
  const jawBottom=bounds(jaw).min.y
  const surface=hit([deck],126.741,.62,102.618,0,-1,0)
  endGap=jawBottom-surface.y
  if(endGap<-EPS)max('maxJawPenetrationM',endGap)
  if(Math.abs(endGap)<EPS&&lock==null)lock=f
  if(isGreen&&green==null)green=f
  err((Math.abs(endGap)<EPS)===isGreen,f,'false lamp',{endGap,isGreen})
  if(isGreen){
    max('maxJawErrorM',endGap)
    for(const dx of [-.012,.012])for(const dz of [-.036,.036]){
     const x=j.x+dx,z=j.z+dz
     const a=hit(meshes(jaw),x,.54,z,0,1,0),b=hit([deck],x,.569,z,0,-1,0)
     max('maxJawErrorM',a.y-b.y);report.contactSamples++
    }
  }
  report.lighting++
 }
 if(t.shot.rig==='coupler'){
   const list=[];pad.traverseVisible(m=>{if(m.isMesh)list.push(m)})
   for(const m of meshes(tag).filter(a=>a.material.isMeshBasicMaterial)){
    const p=m.geometry.attributes.position;test(p.count%24===0,'nonbox strokes')
    for(let i=0;i<p.count;i+=24){
      const q=v()
      for(let k=0;k<24;k++)q.add(v().fromBufferAttribute(p,i+k))
      sight(m,list,q.multiplyScalar(1/24).applyMatrix4(m.matrixWorld),'cart',f);report.cargoStrokes++
    }
   }
   for(const [which,dy] of [['lower',-.22],['upper',.466]]){
    const carton=meshes(cart).filter(m=>m.name==='Cargo '+which+' case')
    for(const dz of [-.24,0,.24]){
      const a=hit(meshes(tag),tagX.x-.05,tagX.y+dy,tagX.z+dz,1,0,0)
      const b=hit(carton,tagX.x,tagX.y+dy,tagX.z+dz,-1,0,0)
      max('maxTagGapM',a.x-b.x)
    }
   }
 }
 trace.push({f,phase:t.phase,cart:at.toArray(),top:tops[0],gap:gaps.length?Math.max(...gaps):null,angle:arm.rotation.z,jaw:j.toArray(),endGap,isGreen})
}
for(let i=report.first;i<=report.last;i++)sample(i)
for(let i=report.last;i>=report.first;i--)sample(i,true)
for(const i of [green,report.last,report.first,stop,seat,stop-1,green,frameOf(779),frameOf(780),frameOf(781),green-1])sample(i,true,true)
for(const k of Object.keys(report).filter(k=>/^max.*M$/.test(k)))err(report[k]<EPS,0,k,report[k])
err(stop<firstMove&&firstMove<seat&&seat<firstPivot&&firstPivot<lock&&lock===green,0,'wrong contact sequence',{stop,firstMove,seat,firstPivot,lock,green})
for(const k of files)test(hashes[k]===hash(read(k)),'source changed '+k)
world.dispose()
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',hashes,report,events:{stop,firstMove,seat,firstPivot,lock,green},issues,readings,trace},null,2))
process.exitCode=issues.length?1:0
