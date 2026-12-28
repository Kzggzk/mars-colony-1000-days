// Read-only storm test. Measures the real world lights and meter geometry,
// independently recomputes energy, harvest, and same-day clear-sky controls.
// node storm-measure.mjs ROOT END
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),load=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),files=['SPEC.md','data/state.json','scene/terrain.js','scene/atmosphere.js','scene/power.js','scene/index.js','scene/industry.js','film/timeline.js','film/camera.js']
const sha=s=>createHash('sha256').update(read(s)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const fail=(ok,reason)=>{if(!ok)throw Error(reason)}
fail(+end===state.days.length&&+end<=1000,'Use the existing exact cutoff')
const {createWorld}=await load('scene/index.js'),{frameOf,atFrame}=await load('film/timeline.js'),{directed,viewMatrix}=await load('film/camera.js')
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a),w=createWorld(T,state),cam=new T.PerspectiveCamera()
const sun=w.scene.children.find(m=>m.isDirectionalLight),hem=w.scene.children.find(m=>m.isHemisphereLight)
const EPS=1e-6,near=(a,b,k,s)=>fail(typeof a==='number'&&Math.abs(a-b)<EPS,k+' S'+s+' '+a+' vs '+b)
const rules=[['E07',348,355,365,.9,'P04'],['E17',928,936,945,.96,'P10']].filter(x=>x[1]<=+end)
const report={through:+end,hashes,ledgerDays:0,physicalFrames:0,meterPairs:0,houseReadings:0,storms:{}}
for(const [id,start,peak,last,depth,pad] of rules){
 const e=state.events.find(x=>x.id===id)
 fail(e?.kind==='storm'&&e.start===start&&e.end===last&&e.peak===peak&&e.peakDust===depth&&e.targets.join()===pad,'storm declaration '+id)
 report.storms[id]={start,peak,last,depth,pad,days:[],views:[]}
}
const time=88775.244,base=40*time/3600*.86,pv=200*.22*2.6,ration=.62*time/86400
for(const [i,d] of state.days.entries()){
 const s=i+1
 fail(d.sol===s,'calendar gap')
 const rule=rules.find(x=>s>=x[1]-1&&s<=x[3]+1)
 const [id,start,peak,last,depth,target]=rule||[]
 const dusty=rule&&s>=start&&s<=last
 const dust=dusty?depth*Math.min((s-start+1)/(peak-start+1),(last-s+1)/(last-peak+1)):0
 fail(!rule||d.eventIds.includes(id)===!!dusty,'misplaced event '+s)
 const installed=state.modules.filter(m=>m.sol<=s),enabled=installed.filter(m=>!d.offline.includes(m.id))
 const count=(arr,t)=>arr.filter(m=>m.type===t).length
 const P=count(enabled,'P'),G=count(enabled,'G'),N=state.crew.filter(c=>c.sol<=s).length
 const ripe=enabled.filter(m=>m.type==='G'&&s-m.sol>=35).length
 const solar=P*pv*(1-dust),steady=P*base,crop=ripe*2*ration*(1-.45*dust),M=installed.length
 const equipment=6*M+120*G+12*d.ledger.oxygen.produced+2.2*d.ledger.water.produced
 const clearDemand=33*N+equipment,thermal=13*N*dust,demand=clearDemand+thermal
 for(const [key,value,expected] of [['dust',d.dust,dust],['population',d.population,N],['modules',d.moduleCount,M],['mature',d.mature,ripe],['pv',d.solar,solar],['base',d.basePower,steady],['harvest',d.ledger.food.produced,crop],['plant',d.powerLoads.greenhouse,120*G],['resident',d.powerLoads.residents,33*N+thermal],['demand',d.ledger.energy.demand,demand],['generation',d.ledger.energy.produced,solar+steady]])near(value,expected,key,s)
 report.ledgerDays++
 if(!rule)continue
 const row={s,dust,N,M,P,G,ripe,solar,steady,crop,demand,thermal,water:d.ledger.water.produced,clear:{solar:P*pv,crop:ripe*2*ration,demand:clearDemand}}
 const out=report.storms[id]
 out.days.push(row)
 if(!d.active.includes(target))continue
 const first=frameOf(s),final=frameOf(s,1)
 for(let f=first;f<=final;f++){
  const t=atFrame(f),preset=directed(t)
  fail(t.sol===s,'timeline '+f)
  w.update(d,t.seconds,{quality:'film',phase:t.phase,selected:t.shot.target,eye:preset.eye,section:!!preset.section})
  report.physicalFrames++
  const meters={}
  for(const m of installed.filter(x=>x.type==='P')){
   const g=w.objects.get(m.id),off=d.offline.includes(m.id)
   fail(g.visible,'power station '+m.id)
   for(const [label,r,kwh] of [['PV',off?0:1-dust,pv],['BASE',off?0:1,base]]){
    const bar=g.getObjectByName('P • '+label+' daily energy'),tip=g.getObjectByName('P • '+label+' index'),cable=g.getObjectByName('P • '+label+' circuit')
    fail(bar&&tip&&cable&&bar.visible===(r>0)&&cable.visible===(r>0),'circuit '+m.id+' '+f)
    const box=new T.Box3().setFromObject(bar,true)
    const width=box.max.x-box.min.x,x=tip.getWorldPosition(v()).x
    near(width/4,r,label+' geometry '+m.id,s)
    near(x,box.max.x,label+' index '+m.id,s)
    near(bar.userData.kWh,kwh*r,label+' station energy '+m.id,s)
    if(m.id===target)meters[label]=width
   }
   report.meterPairs++
  }
  for(const m of installed.filter(x=>x.type==='G')){
   const house=w.objects.get(m.id),works=!d.offline.includes(m.id)&&s-m.sol>=35
   near(house.userData.yieldKg,works?2*ration*(1-.45*dust):0,'yield in '+m.id,s)
   report.houseReadings++
  }
  fail(sun.visible&&hem.visible&&w.scene.fog.isFogExp2,'missing sun or dust f'+f)
  const fog=w.scene.fog.density
  const light={sun:sun.intensity,ambient:hem.intensity,fog,through25:Math.exp(-((fog*25)**2)),through150:Math.exp(-((fog*150)**2))}
  const phase=first===final?.8:(f-first)/(final-first),old=s>1?state.days[s-2].dust:dust
  const optical=preset.section?dust:old+(dust-old)*phase
  near(w.scene.userData.atmosphere.dust,optical,'visible dust',s)
  near(w.scene.userData.atmosphere.ledgerDust,dust,'displayed dust',s)
  near(light.sun,w.scene.userData.atmosphere.direct,'main light',s)
  near(fog,w.scene.userData.atmosphere.extinction,'extinction',s)
  fail(Object.values(light).every(q=>Number.isFinite(q)&&q>=0),'lighting f'+f)
  const prior=out.lastOptical
  if(prior&&prior.dust!==optical){
   const sign=Math.sign(optical-prior.dust)
   fail((light.sun-prior.sun)*sign<0&&(light.fog-prior.fog)*sign>0&&(light.through150-prior.through150)*sign<0,'optical direction f'+f)
  }
  out.lastOptical={dust:optical,...light}
  if(f===first)row.beginLight={dust:optical,...light}
  if(f===final)Object.assign(row,light,{visibleDust:optical})
  if(f===first){
   row.from=first;row.to=final;row.rig=t.shot.rig;row.target=t.shot.target;row.widthsM=meters
   viewMatrix(T,cam,preset,16/9)
   const station=w.objects.get(target),project=q=>{const p=q.project(cam);return [480*(1+p.x),270*(1-p.y)].map(a=>+a.toFixed(2))}
   row.barPixels={};for(const name of ['PV','BASE']){
    const bar=station.getObjectByName('P • '+name+' daily energy'),tip=station.getObjectByName('P • '+name+' index')
    row.barPixels[name]=[project(bar.getWorldPosition(v())),project(tip.getWorldPosition(v()))]
   }
   row.view=out.views.findIndex(a=>JSON.stringify(a)===JSON.stringify(preset))
   if(row.view<0){row.view=out.views.length;out.views.push(preset)}
  }
 }
}
for(const [id,e] of Object.entries(report.storms)){
 for(let i=1;i<e.days.length;i++){
  const a=e.days[i-1],b=e.days[i]
  if(a.dust===b.dust)continue
  const sign=Math.sign(b.dust-a.dust)
  fail((b.sun-a.sun)*sign<0&&(b.fog-a.fog)*sign>0&&(b.through150-a.through150)*sign<0,'optical direction '+id+' '+b.s)
 }
}
for(const s of files)fail(hashes[s]===sha(s),'source changed '+s)
w.dispose()
console.log(JSON.stringify({result:'PASS',...report},null,2))
