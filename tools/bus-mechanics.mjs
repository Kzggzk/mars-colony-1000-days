// Read actual meshes and luminous segments in both playback directions.
// No import of electrical controller, interpolation or audio cue tables.
// node bus-mechanics.mjs ROOT END
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end='700']=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,why)=>{if(!ok)throw Error(why)}
check(+end>=700&&+end===state.days.length,'requires exact prefix through E14')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/power.js','scene/bus.js','scene/industry.js','scene/kit.js']
const hash=b=>createHash('sha256').update(b).digest('hex'),sha=k=>hash(read(k))
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...x)=>new T.Vector3(...x)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),p7=w.objects.get('P07'),bank=p7.getObjectByName('P07 • seven feeders'),cam=new T.PerspectiveCamera(),ray=new T.Raycaster()
const node=n=>bank.getObjectByName('P • '+n),mesh=g=>g.children.filter(o=>o.isMesh)
const eps=1e-6,trace=[],ids=Array.from({length:7},(_,i)=>'P0'+(i+1))
const stats={frames:0,backward:0,extraSeeks:0,casts:0,contacts:0,ramChecks:0,stopChecks:0,shoeChecks:0,local:0,segments:0,panels:0,readable:0,lamps:0,maxRamGapM:0,maxShoeGapM:0,maxStopErrorM:0,maxContactSkewM:0,maxBarErrorM:0,maxGaugeErrorM:0,maxLeverRad:0,minMarginPx:1e9,minDigitHeightPx:1e9}
const signatures=new Map(),issues=[]
const point=(g,a,b,c)=>v(a,b,c).applyMatrix4(g.matrixWorld),bound=g=>new T.Box3().setFromObject(g,true)
const eye=()=>cam.getWorldPosition(v()),project=q=>{let p=q.clone().project(cam);return [(p.x+1)*480,(1-p.y)*270,p.z]}
const cached=new Map(),face=(group,x,z,sign,start=sign>0?.21:3.6)=>{
 if(!cached.has(group))cached.set(group,mesh(group))
 ray.set(point(bank,x,start,z),v(0,sign,0));let hit=ray.intersectObjects(cached.get(group),false)[0];stats.casts++
 // Avoid a cylinder cap centre shared by all triangular fans.
 if(!hit){ray.ray.origin.z+=1e-7;hit=ray.intersectObjects(cached.get(group),false)[0];stats.casts++}
 check(hit,'missing face '+group.name+' x='+x+' z='+z+' y='+start+' direction='+sign)
 return hit.point.y
}
const strobes=g=>g.children.filter(q=>q.isGroup&&Math.abs(q.position.y-1.798)<1e-7&&Math.abs(q.position.z-6.715)<1e-7)
const rocker=g=>g.children.find(q=>q.isGroup&&Math.abs(q.position.y-1.5)<1e-7&&Math.abs(q.position.z-6.739)<1e-7)
const visibleColor=g=>{
 const m=mesh(g)[0].geometry.attributes.color
 return m.getX(0)<m.getY(0)
}
const issue=(ok,f,tag,...detail)=>{if(!ok)issues.push({f,tag,detail})}
const max=(k,value)=>{stats[k]=Math.max(stats[k],Math.abs(value))}
const compare=(k,x,f,desc)=>{max(k,x);issue(Math.abs(x)<eps,f,desc,x)}
const panel=node('grid display'),digits=mesh(node('battery segments'))[0],ink=digits.geometry.attributes.color
const pos=digits.geometry.attributes.position,stride=ink.count/(18*7)
check(stride===24&&pos.count===ink.count,'digit mesh topology')
const digitAt=[],codes=[63,6,91,79,102,109,125,7,127,111]
for(let i=0;i<126;i++){
 const q=v()
 for(let j=0;j<stride;j++)q.add(v().fromBufferAttribute(pos,i*stride+j))
 digitAt.push(q.multiplyScalar(1/stride))
}
const pointers=['battery discharge','battery idle','battery charge'].map(node),pulse=node('battery flow')
function witness(q,target,f,tag,meshes){
 const [x,y,z]=project(q),margin=Math.min(x,y,960-x,540-y)
 stats.minMarginPx=Math.min(margin,stats.minMarginPx)
 issue(margin>0&&z>0&&z<1,f,'out of frame '+tag,x,y,z)
 const start=eye()
 ray.set(start,q.clone().sub(start).normalize());stats.casts++
 const first=ray.intersectObjects(meshes,false)[0]?.object
 issue(first===target,f,'occluded '+tag,first?.parent.name)
}
function display(d,t,sight){
 const f=t.frame,energy=d.ledger.energy
 let result=[]
 const testSight=sight&&t.shot.rig==='storage'
 for(let i=0;i<18;i++){
  let code=0
  for(let j=0;j<7;j++){
   const n=i*7+j,lit=x=>Math.max(ink.getX(x),ink.getY(x),ink.getZ(x))>.15
   const on=lit(n*stride)
   for(let h=1;h<stride;h++)check(lit(n*stride+h)===on,'partial segment f'+f)
   if(on)code|=1<<j
   if(testSight){
     const xyz=digitAt[n].clone().applyMatrix4(digits.matrixWorld)
     witness(xyz,digits,f,'BAT/GEN/LOAD #'+(n+1),sight);stats.readable++
   }
   stats.segments++
  }
  if(testSight){
    const yy=k=>project(digitAt[i*7+k].clone().applyMatrix4(digits.matrixWorld))[1]
    stats.minDigitHeightPx=Math.min(stats.minDigitHeightPx,yy(3)-yy(0))
  }
  const val=codes.indexOf(code)
  check(val>=0||code===0,'invalid glyph '+code+' f'+f)
  result.push(code===0?' ':String(val))
 }
 const values=[0,6,12].map(i=>Number(result.slice(i,i+6).join(''))/10)
 for(const [i,v] of [energy.close,energy.produced,energy.demand].entries())issue(Math.abs(values[i]-v)<=.0500001,f,'incorrect meter '+i,values[i],v)
 const fill=bound(node('battery fill')),width=fill.max.x-fill.min.x
 compare('maxBarErrorM',width-3.2*energy.close/energy.cap,f,'battery fill')
 const dir=Math.sign(energy.close-energy.open)
 issue(pointers.every((o,i)=>o.visible===(i-1===dir))&&pulse.visible===(dir!==0),f,'battery arrow mode',dir)
 const mark=pulse.visible?(pulse.position.x+.605)/.229:null
 if(mark!==null)issue(Math.abs(Math.round(mark)-mark)<eps&&mark>=-eps&&mark<=9+eps&&Math.sign(pulse.matrix.elements[0])===dir,f,'pulse orientation or position',mark)
 stats.panels++
 return {values,width,dir,mark}
}
function checkBank(d,t,sight){
 const f=t.frame,gaps=[],closed=[],x0=-4.98,tie=node('bus link'),local=[]
 for(const [i,id] of ids.entries()){
  const fixed=node(id+' fixed'),shoe=node(id+' shoe'),ram=node(id+' piston')
  const g=w.objects.get(id),x=x0+i*1.02,gang=i>=3&&i<=5
  const z0=bank.position.z,pts=[[0,0],[.101,0],[-.101,0],[0,.101],[0,-.101]]
  const distances=pts.map(([dx,dz])=>face(fixed,x+dx,dz,1)-face(shoe,x+dx,dz,-1))
  const gap=distances[0],latched=Math.abs(gap)<eps
  stats.contacts+=pts.length;max('maxContactSkewM',Math.max(...distances)-Math.min(...distances))
  issue(gap>=-eps&&gap<=.48+eps&&(gang||latched),f,'stroke '+id,gap)
  const hi=node(id+' connected'),lo=node(id+' isolated'),lamp=latched?hi:lo
  issue(hi.visible===latched&&lo.visible!==latched&&visibleColor(lamp)===latched,f,'remote status '+id)
  const readLocal=strobes(g).filter(a=>a.visible)
  check(readLocal.length===1,'local status exclusivity '+id+' '+f)
  issue(visibleColor(readLocal[0])===latched,f,'local status '+id,gap)
  const lever=rocker(g),angle=Math.atan2(lever.matrix.elements[6],lever.matrix.elements[5])
  compare('maxLeverRad',angle-.18-2.76*gap/.48,f,'rocker '+id)
  const on=!d.offline.includes(id)
  for(const name of ['BASE','PV']){
   const part=n=>g.getObjectByName('P • '+name+' '+n),bar=part('daily energy'),tip=part('index'),wire=part('circuit')
   const target=on?(name==='BASE'?1:1-d.dust):0
   const b=bound(bar),tipX=tip.getWorldPosition(v()).x
   compare('maxGaugeErrorM',(b.max.x-b.min.x)-4*target,f,'daily gauge '+id+' '+name)
   compare('maxGaugeErrorM',b.max.x-tipX,f,'tip '+id+' '+name)
   issue(bar.visible===(target>0),f,'gauge on '+id+' '+name)
   issue(wire.visible===latched,f,'live circuit '+id+' '+name,gap)
   local.push([angle,bar.visible,wire.visible,tipX]);stats.local++
  }
  if(sight&&(t.shot.rig==='busBank'||(t.shot.rig==='tripBank'&&gang))){
   const lm=mesh(lamp)[0]
   witness(bound(lm).getCenter(v()),lm,f,id+' lamp',sight);stats.lamps++
  }
  if(gang){
   for(const Dx of [-.137,0,.137]){
    const shoeBottom=face(shoe,x+Dx,0,1),beamTop=face(tie,x+Dx,0,-1)
    compare('maxShoeGapM',shoeBottom-beamTop,f,'shoe backing '+id);stats.shoeChecks++
   }
  }
  if(ram)for(const dx of [-.05,0,.05]){
    const bottom=face(ram,x+dx,0,1),top=face(ram,x+dx,0,-1)
    const driven=face(gang?tie:shoe,x+dx,0,1),body=face(bank,x+dx,0,-1,bottom+.045)
    compare('maxRamGapM',top-driven,f,'ram head '+id)
    compare('maxRamGapM',bottom-body,f,'ram foot '+id)
    stats.ramChecks+=2
  }
  if(i===3||i===5){
   const stop=node('open stop '+(i===3?1:2))
   for(const dx of [-.091,0,.091]){
    const remains=face(tie,x+dx,0,1)-face(stop,x+dx,0,-1)
    compare('maxStopErrorM',remains+gap-.48,f,'end stop '+id)
    issue(remains>=-eps,f,'overtravel '+id,remains)
    stats.stopChecks++
   }
  }
  gaps.push(gap);closed.push(+latched)
 }
 max('maxContactSkewM',Math.max(...gaps.slice(3,6))-Math.min(...gaps.slice(3,6)))
 return {gaps,closed:closed.join(''),local}
}
const begin=frameOf(616),last=frameOf(+end,1),start=frameOf(631),reset=frameOf(637)
const sample=(f,mode)=>{
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 check(t.sol<=+end&&frameOf(t.sol,t.phase)===f,'time roundtrip '+f)
 w.update(d,t.seconds,{eye:c.eye,phase:t.phase,quality:'film',section:!!c.section,selected:t.shot.target})
 viewMatrix(T,cam,c,16/9)
 const forward=mode==='frames'
 stats[mode]++
 if(t.sol<617){issue(!p7.visible,f,'premature station');return}
 issue(p7.visible&&bank.visible,f,'missing switchboard')
 let sight=null
 if(forward&&['tripBank','busBank','storage'].includes(t.shot.rig)){
   sight=[];p7.traverseVisible(m=>{if(m.isMesh)sight.push(m)})
 }
 const q=checkBank(d,t,sight),info=display(d,t,sight),gap=q.gaps[3]
 if(f<=start||f>=reset+10)issue(gap<eps,f,'not closed')
 else if(f>=start+10&&f<=reset)issue(Math.abs(gap-.48)<eps,f,'not seated at stop')
 else issue(gap>eps&&gap<.48-eps,f,'abrupt motion')
 const summary={f,sol:t.sol,rig:t.shot.rig,gap,closed:q.closed,...info}
 const digest=hash(JSON.stringify([summary,q,cam.matrixWorld.toArray()]))
 if(forward){
  const prev=trace.at(-1)
  if(prev&&((f>start&&f<=start+10)||(f>reset&&f<=reset+10)))issue((gap-prev.gap)*(f<=start+10?1:-1)>0,f,'nonmonotone motion')
  if(prev&&prev.mark!==null&&info.mark!==null&&prev.dir===info.dir){
    const step=(info.mark-prev.mark)*(-info.dir)
    issue([0,1,-9].some(x=>Math.abs(x-step)<eps),f,'pulse reverses or skips',prev.mark,info.mark)
  }
  trace.push(summary);signatures.set(f,digest)
 }else issue(signatures.get(f)===digest,f,'reverse mismatch')
}
for(let f=begin;f<=last;f++)sample(f,'frames')
for(let f=last;f>=begin;f--)sample(f,'backward')
for(const n of [670,637,636,617,616,670,669,631,638,700,637,630,631,636,638,670,671,700])for(const p of [0,.5,1])sample(frameOf(n,p),'extraSeeks')
issue(stats.maxContactSkewM<eps,0,'pole skew')
issue(stats.lamps&&stats.readable,0,'no filmed corroboration')
for(const k of files)check(hashes[k]===sha(k),'changed input '+k)
w.dispose()
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',hashes,begin,last,start,reset,stats,issues,trace},null,2))
process.exitCode=issues.length?1:0
