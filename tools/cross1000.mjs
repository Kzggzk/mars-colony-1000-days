// Read actual visors and physical instruments, including a strict rewind and a return from a 90% comparison.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const root=resolve(process.argv[2]),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,m)=>{if(!ok)throw Error(m)},hash=b=>createHash('sha256').update(b).digest('hex')
const alternate=readFileSync(process.argv[3]),alt=JSON.parse(alternate)
test(state.days.length===1000&&alt.days.length===1000&&alt.recovery===.9&&state.recovery===.93,'prefix')
const files=['data/state.json','film/timeline.js','film/track.js','film/camera.js','scene/index.js','scene/layout.js','scene/motion.js','scene/pad.js','scene/permit.js','scene/industry.js','scene/helmet.js','scene/cabin.js','scene/crew.js','scene/kit.js','scene/ice.js','scene/distribution.js','scene/oxygen.js','scene/bus.js','ui/render.js','scene/wind-grid.js','scene/finale.js','scene/latch.js']
const hashes=Object.fromEntries(files.map(k=>[k,hash(read(k))]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld,cabinView}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,inspection}=await mod('film/camera.js'),{validateTrack,clipAt,trackFromView}=await mod('film/track.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster()
const first=frameOf(901),start=frameOf(967),end=frameOf(967,1),last=frameOf(1000,1)
const g=w.crewObjects.get('C128'),head=g.getObjectByName('Helmet'),ship=w.vehicles.get('D02'),body=ship.getObjectByName('D • sprung cabin'),permit=ship.getObjectByName('D02 • E18 permit')
const stats={forward:0,reverse:0,revisits:0,comparison:0,returns:0,inspections:0,eyeChecks:0,trackChecks:0,originalChecks:0,hiddenChecks:0,segments:0,maxHeadError:0,maxTrackError:0,maxCameraError:0,maxOmittedClockError:0,maxGroundDrift:0,maxOriginalDelta:0,lastSeen:0}
const sig=new Map(),obs={},controls=[],seq=[],max=(k,x)=>{stats[k]=Math.max(Math.abs(x),stats[k])}
const dist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i])),mesh=o=>o.children.filter(m=>m.isMesh)
const code=[63,6,91,79,102,109,125,7,127,111]
const readout=(root,name,n)=>{
 const p=mesh(root.getObjectByName(name))[0].geometry.attributes.color
 const stride=p.count/(n*7);test(Number.isInteger(stride),'stride')
 let s=''
 for(let j=0;j<n;j++){
  let value=0
  for(let i=0;i<7;i++){
   const q=(7*j+i)*stride,lit=z=>Math.max(p.getX(z),p.getY(z),p.getZ(z))>.17
   const on=lit(q);for(let k=1;k<stride;k++)test(lit(k+q)===on,'half-lit')
   if(on)value|=1<<i;stats.segments++
  }
  const d=code.indexOf(value);test(!value||d>=0,'invalid segment');s+=value?d:' '
 }
 return s
}
function dials(d){
 const grid=w.objects.get('I06'),net=readout(grid,'I06 • water digits',20)
 const counts=readout(grid,'I06 • station counts',3)
 const battery=readout(w.objects.get('P07'),'P • battery segments',18)
 const gas=readout(w.objects.get('O03'),'O • network segments',17)
 const o=d.ledger.oxygen,e=d.ledger.energy,a=d.ledger.water
 const count=t=>d.active.filter(k=>k[0]===t).length
 const nums=(s,n)=>Array.from({length:s.length/n},(_,i)=>Number(s.slice(i*n,(i+1)*n))/10)
 const chk=(x,y)=>test(x.length===y.length&&x.every((z,i)=>Math.abs(y[i]-z)<=.050001),'dial disagreement '+d.sol+' '+x+' '+y)
 const water=nums(net,5),power=nums(battery,6);chk(water,[a.demand-a.recycled,a.produced,d.waterCapacity,a.shortfall]);chk(power,[e.close,e.produced,e.demand])
 test(counts===String(count('G')).padStart(2,' ')+count('I'),'G/I counter')
 test(gas===String(count('O'))+count('O')+[d.oxygenCapacity,o.demand,o.produced].map(x=>String(Math.round(100*x)).padStart(4,'0').padStart(5,' ')).join(''),'oxygen display')
 let storm=[]
 if(d.sol>=916){
  const p10=w.objects.get('P10')
  const raw=readout(p10,'P10 • ledger digits',18)
  const readings=[d.solar,13*d.population*d.dust,e.produced-e.demand]
  for(let r=0;r<3;r++){
   const t=raw.slice(r*6,r*6+6),expected=String(Math.abs(Math.round(readings[r]*100))).padStart(3,'0').padStart(6,' ')
   test(t===expected,'P10 digit '+d.sol+' '+r+' '+t+' '+expected)
   storm.push(Number(t)/100)
  }
  test(p10.getObjectByName('P10 • debit').visible===(readings[2]<-.005),'negative '+d.sol)
  const flow=p10.getObjectByName('P10 • heat column'),wheel=p10.getObjectByName('P10 • circulation wheel')
  test(flow.visible===(d.dust>0),'gauge visibility '+d.sol)
  if(d.dust>0){
   const b=new T.Box3().setFromObject(flow,true)
   test(Math.abs(b.max.y-(.837+1.726*d.dust))<1e-6&&Math.abs(b.min.y-.837)<1e-6,'gauge height '+d.sol)
  }
  test(Math.abs(wheel.rotation.z-2.44*w.scene.userData.absoluteSeconds)<1e-8,'fan '+d.sol)
 }
 return {water,power,counts,gas,storm}
}
function update(f,c,d,selected){
 w.update(d,f/24,{selected,phase:atFrame(f).phase,section:!!c.section,eye:c.eye,quality:'film'})
 test(w.scene.userData.sol===d.sol&&w.scene.userData.absoluteSeconds===f/24,'world date')
}
const tracks=[]
for(let slot=0;slot<16;slot++){
 const member='C'+String(113+slot).padStart(3,'0'),t=atFrame(start),preset=cabinView('D02',t.phase,slot,member,t.seconds)
 const raw=trackFromView(state,{frame:start,sol:967,views:[{target:'D02',member,aboard:true,preset}]},'cabin',6)
 const clip=validateTrack(state,JSON.parse(JSON.stringify(raw)))
 test(clip.crewId===member&&clip.slot===slot&&clip.last===end,'wrong seat range')
 tracks.push(clip)
}
for(const [name,edit]of Object.entries({wrongDay:q=>q.sol--,wrongSeat:q=>q.crewId='C113',wrongPad:q=>q.id='D01',beyondFlight:q=>q.last++,wrongClock:q=>q.tc='00:00:00:00',misplacedEye:q=>q.origin.eye[2]+=.001})){
 const bad=structuredClone(tracks.at(-1));edit(bad)
 try{validateTrack(state,bad);throw Error('accepted '+name)}catch(e){if(e.message.startsWith('accepted '))throw e;controls.push(name)}
}
let ground
function snapshot(f,mode){
 const t=atFrame(f),c=directed(t),d=(mode==='comparison'?alt:state).days[t.sol-1]
 test(t.sol>=901&&t.sol<=1000,'range')
 update(f,c,d,t.shot.target)
 const controls=dials(d);stats[mode]++
 test([...w.objects].filter(([k,m])=>m.visible).map(([k])=>k).join()===d.active.join(),'activation order')
 test([...w.crewObjects.values()].filter(m=>m.visible).length===d.population,'people')
 test(g.visible===(d.sol>=967)&&g.userData.onBoard===(d.sol===967)&&g.userData.home==='H11'&&ship.visible===(d.sol===967)&&permit.visible===(d.sol===967),'C128 status')
 for(const person of state.crew){
  const o=w.crewObjects.get(person.id),arrived=person.sol<=d.sol
  test(o.visible===arrived,'existence '+person.id+' '+d.sol)
  test(o.userData.home===person.home,'home '+person.id)
  if(arrived)test(o.userData.onBoard===d.arrivals.includes(person.id),'assignment '+person.id)
 }
 const people=[...w.crewObjects].filter(([id,m])=>m.visible).map(([id,m])=>[id,m.matrixWorld.elements,m.getObjectByName('Helmet').matrixWorld.elements,m.getObjectByName('Helmet').visible,m.userData.onBoard])
 const modules=['H10','H11','H12','P10','G12','I07','O07','D02','T01','H01'].map(id=>{
   let arr=[];w.objects.get(id).traverseVisible(o=>{if(o.isMesh)arr.push([o.parent.name,o.matrixWorld.elements])});return [id,arr]
 })
 const digest=hash(JSON.stringify({c,controls,people,modules}))
 if(mode==='forward')sig.set(f,digest)
 else if(mode!=='comparison')test(sig.get(f)===digest,'state drift '+mode+' '+f)
 if(mode==='forward'||mode==='comparison'){
  if([901,903,904,915,916,923,924,927,928,935,936,937,940,941,945,946,955,958,959,966,967,968,987,988,999,1000].includes(t.sol))obs[t.sol+'-'+mode]={f,...controls}
 }
 if(t.sol>967){
  if(!ground)ground=g.getWorldPosition(v())
  max('maxGroundDrift',ground.distanceTo(g.getWorldPosition(v())))
 }
 if(t.sol===967&&mode==='forward'){
  const seatData=[]
  for(const clip of tracks){
   const person=w.crewObjects.get(clip.crewId),eye=person.getObjectByName('Helmet').localToWorld(v(0,.213,0)).toArray()
   const tracked=clipAt(clip,f),local=cabinView('D02',t.phase,clip.slot,clip.crewId,t.seconds)
   max('maxHeadError',dist(eye,local.eye));max('maxTrackError',dist(eye,tracked.eye));stats.trackChecks++;stats.eyeChecks++
   seatData.push(eye)
  }
  const on=clipAt(tracks[15],f)
  if(t.shot.rig==='cabin'){
   max('maxCameraError',dist(c.eye,seatData[15]));max('maxCameraError',dist(c.at,on.at));stats.originalChecks++
  }
  max('maxOmittedClockError',dist(cabinView('D02',t.phase,15,'C128').eye,on.eye))
  const original=g.matrixWorld.toArray()
  for(const kind of ['whole','inspection','section','pov']){
    const preset=kind==='pov'?on:inspection(kind,'D02',d,16/9)
    update(f,preset,d,'D02')
    test(g.visible&&g.userData.onBoard&&JSON.stringify(original)===JSON.stringify(g.matrixWorld.elements),'crew moved when switching '+kind)
    for(const clip of tracks){
      const p=w.crewObjects.get(clip.crewId)
      test(p.getObjectByName('Helmet').visible===(kind!=='pov'||clip.slot!==15),'helmet mask '+kind+' '+f)
      stats.hiddenChecks++
    }
    stats.inspections++
  }
  seq.push({f,seat16:seatData[15],cabinY:body.getWorldPosition(v()).y,rig:t.shot.rig})
 }
}
for(let f=first;f<=last;f++)snapshot(f,'forward')
for(let f=last;f>=first;f--)snapshot(f,'reverse')
for(let f=first;f<=last;f++){snapshot(f,'comparison');snapshot(f,'returns')}
for(const f of [last,start-1,start,end,end+1,end,end-1,start,first,last,start,end,first])snapshot(f,'revisits')
test(stats.maxHeadError<1e-7&&stats.maxTrackError<1e-7&&stats.maxCameraError<1e-7&&stats.originalChecks>0&&stats.maxGroundDrift<1e-7,'track or body drift')
test(stats.maxOmittedClockError>.001,'negative control')
for(const k of files)test(hashes[k]===hash(read(k)),'changed input '+k)
w.dispose()
console.log(JSON.stringify({result:'PASS',hashes,variant:hash(alternate),first,start,end,last,stats,controls,ground:ground.toArray(),obs,seq},null,2))
