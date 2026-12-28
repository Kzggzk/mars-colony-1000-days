// Read-only D01 cargo and ramp geometry review, E02 + E04. No motion-helper imports.
// node work/review/guide-geometry.mjs outputs/mars-colony-1000-days
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
const root=resolve(process.argv[2]||'.'), file=s=>join(root,s), sha=s=>createHash('sha256').update(fs.readFileSync(file(s))).digest('hex')
const load=s=>JSON.parse(fs.readFileSync(file(s)))
const T=createRequire(file('package.json'))('three')
const read=s=>import(pathToFileURL(file(s)).href)
const {createWorld}=await read('scene/index.js'),{atFrame}=await read('film/timeline.js')
const data=load('data/state.json')
if(data.days.length!==250)throw Error('Require the exact 250-sol snapshot')
const w=createWorld(T,data),D=w.objects.get('D01'),V=w.vehicles.get('D01')
const ref=n=>{let q=V.getObjectByName(n);if(!q)throw Error('missing '+n);return q}
const body=ref('D • sprung cabin'),skin=ref('D • pressure shell'),guide=ref('Cargo guides'),cargo=ref('Cargo pallet')
const axles=['Cargo front axle','Cargo rear axle'].map(ref)
const tol=1e-6, v=(...a)=>new T.Vector3(...a),mat=(a,b)=>b.matrixWorld.clone().invert().multiply(a.matrixWorld)
const meshes=g=>g.children.filter(m=>m.isMesh)
const cast=(g,p,dir,far=100)=>new T.Raycaster(p,dir,0,far).intersectObjects(meshes(g),false)[0]
function vertices(group){
 const points=new Map()
 for(const m of meshes(group)){
  const arr=m.geometry.attributes.position
  for(let i=0;i<arr.count;i++){
   const p=new T.Vector3().fromBufferAttribute(arr,i).applyMatrix4(m.matrix)
   points.set(p.toArray().join('/'),p)
  }
 }
 if(!points.size)throw Error('empty '+group.name)
 return [...points.values()]
}
const board=vertices(guide),parcel=vertices(cargo),tyres=axles.map(a=>vertices(a).filter(p=>Math.hypot(p.y,p.z)>.14))
const tips=[-1,1].map(s=>{
 const points=board.filter(p=>Math.abs(p.z)<tol&&p.x*s>.4&&p.x*s<.76)
 const end=Math.max(...points.map(p=>p.y))
 const corners=points.filter(p=>Math.abs(p.y-end)<tol)
 if(corners.length<2||end<3.)throw Error('Missing load-bearing rail head')
 return corners.reduce((a,b)=>a.add(b),v()).multiplyScalar(1/corners.length)
})
const floor=q=>{const m=cast(D,v(q.x,.50,q.z),v(0,-1,0));if(!m)throw Error('no pad below');return m.point.y}
const dist=(q,a,b)=>new T.Line3(a,b).closestPointToPoint(q,true,v()).distanceTo(q)
const simple=q=>q.toArray().map(x=>+x.toFixed(8))
// A slice through empty space falsifies load support even when both cases
// share a common parent and follow an identical rigid-body transform.
function unsupportedIntervals(assembly){
 const intervals=[]
 assembly.traverse(m=>{
  if(!m.isMesh)return
  const rel=mat(m,assembly),p=m.geometry.attributes.position,ii=m.geometry.index?.array
  const yy=Array.from({length:p.count},(_,i)=>new T.Vector3().fromBufferAttribute(p,i).applyMatrix4(rel).y)
  for(let i=0;i<(ii?.length??p.count);i+=3){
   const tri=[0,1,2].map(j=>yy[ii?ii[i+j]:i+j])
   const a=Math.max(.9,Math.min(...tri)),b=Math.min(1.05,Math.max(...tri))
   if(a<=b)intervals.push([a,b])
  }
 })
 intervals.sort((a,b)=>a[0]-b[0])
 const gaps=[];let y=.9
 for(const [low,high] of intervals){
  if(low-y>tol)gaps.push({from:y,to:low,gapM:low-y})
  y=Math.max(y,high)
 }
 if(1.05-y>tol)gaps.push({from:y,to:1.05,gapM:1.05-y})
 return gaps
}
const inputSha256=Object.fromEntries(['scene/pad.js','scene/motion.js','film/timeline.js','scene/kit.js','data/state.json'].map(s=>[s,sha(s)]))
const errors=[],reports={}
for(const [event,lo,hi] of [['E02',552,623],['E04',816,863]]){
 const report={frames:[lo,hi],rampVertices:board.length,wheelVertices:tyres.map(g=>g.length),firstRailContact:null,firstBottomBreach:null,
   firstHingeBreach:null,hingeIntrusionM:0,minimumRampGapM:Infinity,firstWheelVertexMotion:null,firstAxleMotion:null,firstSpin:null,
   wheelbaseErrorM:0,trackErrorM:0,worstTyrePenetrationM:0,parcelVerticalClearanceM:Infinity,doorSideClearanceM:Infinity,headerClearanceM:Infinity,
   maxWaitingTranslationM:0,maxWaitingWheelVertexMotionM:0,rayTests:0,rows:[]}
 let baseline,home,priorZ
 for(let f=lo;f<=hi;f++){
  const t=atFrame(f),d=data.days[t.sol-1]
  if(!d.eventIds.includes(event))throw Error('unexpected event '+event+' '+f)
  w.update(d,t.seconds,{phase:t.phase,quality:'film',selected:'D01'})
  const by=body.matrixWorld.elements[13],baseMat=mat(guide,body),worldMat=guide.matrixWorld
  if(f===lo||f>=hi-19){
   const gaps=unsupportedIntervals(cargo)
   report.loadSamples=(report.loadSamples??0)+1
   if(gaps.length&&!report.unsupportedLoad)report.unsupportedLoad={f,gaps}
  }
  const edges=tips.map(q=>q.clone().applyMatrix4(worldMat)),hinge=guide.getWorldPosition(v())
  const edgeGap=edges.map(q=>q.y-floor(q))
  if(edgeGap.every(x=>Math.abs(x)<tol)&&report.firstRailContact===null)report.firstRailContact=f
  let low=Infinity
  for(const p of board){
   const q=p.clone().applyMatrix4(worldMat),r=p.clone().applyMatrix4(baseMat)
   if(q.y<1.0){
    const gap=q.y-floor(q);report.rayTests++;low=Math.min(low,gap)
    if(gap<report.minimumRampGapM){report.minimumRampGapM=gap;report.lowAt={f,boardXYZ:simple(p),worldXYZ:simple(q)}}
    if(gap < -tol&&report.firstBottomBreach===null)report.firstBottomBreach=f
   }
   if(r.z>2.99&&r.z<3.16-tol&&r.y<2.32-tol&&r.y>1.978+tol){
    const hi=cast(skin,v(q.x,by+2.58,q.z),v(0,-1,0),.61)
    const lo=cast(skin,v(q.x,by+1.945,q.z),v(0,1,0),.39)
    report.rayTests+=2
    if(hi&&lo&&hi.point.y>q.y+tol&&lo.point.y<q.y-tol){
      if(report.firstHingeBreach===null)report.firstHingeBreach=f
      if(3.16-r.z>report.hingeIntrusionM){
       report.hingeIntrusionM=3.16-r.z;report.hingeAt={f,cabinXYZ:simple(r),top:hi.point.y-by,bottom:lo.point.y-by}
      }
    }
   }
  }
  // Observe wheel vertices in cabin coordinates so ship descent and suspension do not count as rolling.
  const poses=axles.map(a=>mat(a,body))
  const centers=poses.map(m=>v().applyMatrix4(m))
  const wheels=poses.map((m,i)=>tyres[i].map(q=>q.clone().applyMatrix4(m)))
  if(!baseline){baseline=wheels;home=centers}
  const drift=Math.max(...centers.map((c,i)=>home[i].distanceTo(c)))
  const spinMotion=Math.max(...wheels.flatMap((list,i)=>list.map((q,j)=>q.clone().sub(centers[i]).distanceTo(baseline[i][j].clone().sub(home[i])))))
  const totalMotion=Math.max(...wheels.flatMap((list,i)=>list.map((q,j)=>q.distanceTo(baseline[i][j]))))
  if(drift>tol&&report.firstAxleMotion===null)report.firstAxleMotion=f
  if(totalMotion>tol&&report.firstWheelVertexMotion===null)report.firstWheelVertexMotion=f
  if(spinMotion>tol&&report.firstSpin===null)report.firstSpin=f
  if(report.firstRailContact===null||f<=report.firstRailContact){
    report.maxWaitingTranslationM=Math.max(report.maxWaitingTranslationM,drift)
    report.maxWaitingWheelVertexMotionM=Math.max(report.maxWaitingWheelVertexMotionM,totalMotion)
  }
  report.wheelbaseErrorM=Math.max(report.wheelbaseErrorM,Math.abs(centers[0].distanceTo(centers[1])-.74))
  const cz=(centers[0].z+centers[1].z)/2
  if(priorZ!==undefined&&cz<priorZ-tol)errors.push(event+' backwards cargo f'+f)
  priorZ=cz
  const tip=edges[0].clone().lerp(edges[1],.5),a=hinge.clone(),b=tip.clone();a.z-=3.5;b.z+=3.5
  const worldBody=body.matrixWorld
  const routeY=q=>q.z<=hinge.z?hinge.y:q.z>=tip.z?tip.y:hinge.y+(tip.y-hinge.y)*(q.z-hinge.z)/(tip.z-hinge.z)
  if(report.firstRailContact!==null){
   for(let i=0;i<2;i++){
    const c=centers[i].clone().applyMatrix4(worldBody)
    const gap=Math.min(dist(c,a,hinge),dist(c,hinge,tip),dist(c,tip,b))-.1425
    report.trackErrorM=Math.max(report.trackErrorM,Math.abs(gap))
    for(const p of wheels[i]){
      const q=p.clone().applyMatrix4(worldBody)
      report.worstTyrePenetrationM=Math.max(report.worstTyrePenetrationM,routeY(q)-q.y)
    }
   }
  }
  if(f===lo||f>=hi-19)for(const p of parcel){
   const q=p.clone().applyMatrix4(cargo.matrixWorld)
   if(report.firstRailContact!==null)report.parcelVerticalClearanceM=Math.min(report.parcelVerticalClearanceM,q.y-routeY(q))
   if(Math.abs(p.x)>.48&&q.z-D.position.z<3.28&&q.y-by>2.38&&q.y-by<4.4){
     const s=Math.sign(p.x),h=cast(skin,v(D.position.x,q.y,q.z),v(s,0,0),1.6)
     report.rayTests++
     if(h)report.doorSideClearanceM=Math.min(report.doorSideClearanceM,h.distance-Math.abs(q.x-D.position.x))
   }
   if(q.y-by>3.86&&q.z-D.position.z<3.3){
    const top=cast(skin,v(q.x,by+3.80,q.z),v(0,1,0),1.8)
    report.rayTests++
    if(top)report.headerClearanceM=Math.min(report.headerClearanceM,top.point.y-q.y)
   }
  }
  if(Math.min(...edgeGap)<.45||f===lo)report.rows.push({f,sol:d.sol,edgeGapM:Math.min(...edgeGap),lowM:low,
   zM:cz,axleTranslationM:drift,vertexShiftM:totalMotion,spinDisplacementM:spinMotion})
 }
 if(report.firstRailContact===null||report.firstBottomBreach!==null||report.firstHingeBreach!==null)errors.push(event+' guide contact or intrusion')
 if(report.unsupportedLoad)errors.push(event+' unsupported upper case')
 if([report.firstAxleMotion,report.firstWheelVertexMotion,report.firstSpin].some(n=>n===null||n<=report.firstRailContact))
  errors.push(event+' wheel moved before or at first seated frame')
 if(report.wheelbaseErrorM>tol||report.trackErrorM>tol||report.worstTyrePenetrationM>tol)errors.push(event+' wheel contact')
 if([report.parcelVerticalClearanceM,report.doorSideClearanceM,report.headerClearanceM].some(s=>!Number.isFinite(s)||s<=0))
  errors.push(event+' cargo envelope')
 reports[event]=report
}
w.dispose()
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',inputSha256,toleranceM:tol,errors,reports},null,2))
process.exitCode=errors.length?1:0
