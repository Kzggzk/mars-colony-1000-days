// Read only. Decode lit mesh segments, measure strip lengths and breaker faces.
// No compressor controller, pose function, labels or metadata are used as truth.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),eps=1e-6
function check(ok,why){if(!ok)throw Error(why)}
check(state.days.length===+end&&+end>=466,'invalid checked prefix')
const deps=['data/state.json','scene/oxygen.js','scene/industry.js','scene/index.js','scene/layout.js','film/camera.js','film/timeline.js']
const sha=s=>createHash('sha256').update(read(s)).digest('hex')
const hashes=Object.fromEntries(deps.map(s=>[s,sha(s)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const w=createWorld(T,state),meshes=g=>g.children.filter(m=>m.isMesh),stats={panels:0,segments:0,strips:0,castCount:0,intervals:0,maxBarErrM:0,maxRamErrM:0,maxBridgeSkewM:0,maxRotorSkewRad:0}
const digits=[63,6,91,79,102,109,125,7,127,111],last={},observations={},trace=[],through=frameOf(+end,1)
const box=new T.Box3(),ray=new T.Raycaster(),sample=new T.Vector3()
function probe(g,start,sign){
  stats.castCount++
  ray.set(start,v(0,sign,0))
  const h=ray.intersectObjects(meshes(g),false)[0]
  check(h,'missing hardware '+g.name+' '+start.toArray()+' '+sign)
  return h.point.y
}
function readout(group,day,context){
  const find=n=>group.getObjectByName('O • '+n)
  const colors=meshes(find('network segments'))[0].geometry.attributes.color
  const n=colors.count/119
  check(Number.isInteger(n)&&n>0,'network geometry '+context)
  const decoded=[]
  for(let digit=0;digit<17;digit++){
    let code=0
    for(let i=0;i<7;i++){
      const pos=(digit*7+i)*n
      const on=k=>Math.max(colors.getX(k),colors.getY(k),colors.getZ(k))>.15
      const lit=on(pos)
      for(let j=1;j<n;j++)check(on(pos+j)===lit,'partial segment '+context)
      if(lit)code|=1<<i
      stats.segments++
    }
    const d=digits.indexOf(code)
    check(code===0||d>=0,'unrecognised digit '+context)
    decoded.push(code===0?' ':String(d))
  }
  const all=day.active.filter(i=>i[0]==='O'),online=all.filter(i=>!day.offline.includes(i))
  const capacity=online.length*24.65979,demand=day.ledger.oxygen.demand,output=day.ledger.oxygen.produced
  const expected=String(online.length)+all.length+[capacity,demand,output].map(a=>String(Math.round(a*100)).padStart(4,'0').padStart(5,' ')).join('')
  check(decoded.join('')===expected,'panel '+context+' '+decoded.join('')+' != '+expected)
  stats.panels++
  for(let k=0;k<3;k++){
    const g=find(['CAP','REQ','OUT'][k]+' scale'),q=[capacity,demand,output][k]
    const width=g.visible?box.setFromObject(g,true).getSize(sample).x:0
    const err=Math.abs(width-1.968*q/(all.length*24.65979))
    check(err<eps,'scale geometry '+context)
    stats.strips++;stats.maxBarErrM=Math.max(stats.maxBarErrM,err)
  }
  return decoded.join('')
}
function hardware(g,day,id,f){
  const obj=name=>g.getObjectByName('O • '+name),breaker=obj('breaker housing')
  const at=(x,y)=>v(x,y,0).applyMatrix4(breaker.matrixWorld)
  const pole=obj('fixed poles'),blade=obj('moving bridge'),rod=obj('actuator rod')
  const gaps=[-.18,.18].map(x=>probe(pole,at(x,-.2),1)-probe(blade,at(x,.22),-1))
  const gap=gaps[0],ramErr=Math.max(Math.abs(probe(blade,at(.019,-1),1)-probe(rod,at(.019,0),-1)),Math.abs(probe(rod,at(.019,-1),1)-probe(breaker,at(.019,-.2),-1)))
  const skew=Math.abs(gap-gaps[1])
  stats.maxRamErrM=Math.max(ramErr,stats.maxRamErrM);stats.maxBridgeSkewM=Math.max(stats.maxBridgeSkewM,skew)
  check(ramErr<eps&&skew<eps&&gap>=-eps&&gap<=.39+eps,'pole mismatch '+id+' '+f+' '+gap+' '+ramErr)
  const closed=gap<eps
  const glows=[];g.traverse(o=>{if(o.name==='O • intake running')glows.push(o.visible)})
  check(obj('closed lamp').visible===closed&&obj('isolated lamp').visible!==closed&&glows.length===2&&glows.every(a=>a===closed),'falsified lamp '+id+' '+f)
  const angle=o=>Math.atan2(o.matrix.elements[1],o.matrix.elements[0])
  const a=angle(obj('main rotor')),b=angle(obj('auxiliary rotor')),skewRad=Math.abs(a-b)
  stats.maxRotorSkewRad=Math.max(stats.maxRotorSkewRad,skewRad)
  check(skewRad<eps,'intake skew '+id+' '+f)
  const da=last[id]===undefined?null:Math.atan2(Math.sin(a-last[id]),Math.cos(a-last[id]))
  last[id]=a
  if(da!==null){
    stats.intervals++
    const mustStop=id==='O02'&&f>=1625&&f<=1685
    check(mustStop?Math.abs(da)<1e-10:da<0&&da>-.3,'spin mismatch '+id+' '+f+' '+da)
  }
  if(id!=='O02'||f<=1608||f>=1685)check(closed,'unexpected open '+id+' '+f)
  else if(f>=1614&&f<=1680)check(Math.abs(gap-.39)<eps,'incomplete travel '+f)
  else check(!closed&&gap<.39,'bad travel '+f)
  return {id,gap,da,closed}
}
for(let f=0;f<=through;f++){
  const t=atFrame(f),c=directed(t),day=state.days[t.sol-1]
  w.update(day,t.seconds,{eye:c.eye,section:!!c.section,selected:t.shot.target,quality:'film',phase:t.phase})
  for(const id of day.active.filter(i=>i[0]==='O')){
    const g=w.objects.get(id)
    check(g?.visible,'hidden unit '+id+' '+f)
    const digits=readout(g,day,id+' '+f),h=hardware(g,day,id,f)
    if(id==='O02'&&f>=1607&&f<=1696)trace.push({f,sol:t.sol,...h})
    if([216,287,1607,1614,1624,1656,1679,1680,1685,1695,1696,1727,1728,through].includes(f)&&!observations[f])observations[f]={sol:t.sol,target:t.shot.target,digits}
  }
}
for(const {f,gap,da} of trace){
 const p=trace[f-1608]
 if(f>=1609&&f<=1614)check(gap>p.gap,'nonopening '+f)
 if(f>=1681&&f<=1685)check(gap<p.gap,'nonclosing '+f)
 if(f>=1609&&f<=1624)check(Math.abs(da)<Math.abs(p.da),'coast '+f)
 if(f>=1686&&f<=1695)check(Math.abs(da)>Math.abs(p.da),'spinup '+f)
}
w.dispose()
check(deps.every(s=>sha(s)===hashes[s]),'inconsistent inputs')
console.log(JSON.stringify({result:'PASS',through:+end,frames:through+1,epsilon:eps,scope:'active instrument meshes only; network totals are common to all units',stats,observations,trace,hashes},null,2))
