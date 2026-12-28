// Read only. Compare the four actual rubber stop faces, carrier fronts,
// guide beds, and the first four-point contact against the impact location.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end,sound='.cache/sound']=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),cues=JSON.parse(read(sound+'/sound-cues.json'))
const fail=(p,m)=>{if(!p)throw Error(m)},eps=1e-6
fail(state.days.length===+end,'exact prefix')
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const w=createWorld(T,state),meshes=g=>g.children.filter(m=>m.isMesh),report={}
const cast=(g,p,dir,far)=>new T.Raycaster(p,dir,0,far).intersectObjects(meshes(g),false)[0]?.point
for(const name of ['first harvest','fourth harvest','ninth harvest']){
 const cue=cues.find(c=>c.name===name),id=name.startsWith('first')?'G01':name.startsWith('fourth')?'G04':'G09',day=state.modules.find(m=>m.id===id)?.sol+35
 if(!day||day>+end)continue
 fail(cue&&cue.emitter===id&&cue.sol===day&&cue.id===id,'harvest emitter '+name)
 const g=w.objects.get(id),deck=g.getObjectByName('Harvest • extraction deck')
 const first=frameOf(day-1),last=frameOf(Math.min(day+1,+end),1)
 const row=report[id]={day,first,last,rays:0,firstContact:null,impact:cue.frame,maxRailGapM:0,lowestStopGapM:Infinity,maxAfterContactGapM:0,minGapBeforeContactM:Infinity}
 let prev=Infinity
 for(let f=first;f<=last;f++){
  const t=atFrame(f),c=directed(t),d=state.days[t.sol-1]
  w.update(d,t.seconds,{eye:c.eye,section:!!c.section,selected:t.shot.target,quality:'film',phase:t.phase})
  const x0=g.matrixWorld.elements[12],z0=g.matrixWorld.elements[14],stops=[],gaps=[]
  for(const x of [3.853,4.767,5.273,6.187]){
   const pt=(y,z)=>v(x+x0,y,z+z0)
   const staticFace=cast(g,pt(.159,6.9),v(0,0,1),.65),front=cast(deck,pt(.159,7.75),v(0,0,-1),2.2)
   fail(staticFace&&front,'stop face absent f'+f)
   stops.push(staticFace)
   const gap=staticFace.z-front.z;gaps.push(gap);row.rays+=2
   for(const dz of [.04,.55,1.089]){
    const rail=cast(g,v(front.x,.15,front.z-dz),v(0,-1,0),.11)
    const bottom=cast(deck,v(front.x,.045,front.z-dz),v(0,1,0),.12)
    fail(rail&&bottom,'guide or plate missing '+id+' f'+f)
    row.rays+=2;row.maxRailGapM=Math.max(row.maxRailGapM,Math.abs(rail.y-bottom.y))
   }
  }
  const low=Math.min(...gaps),high=Math.max(...gaps)
  fail(low>=-eps&&high-prev<=eps&&high-low<eps,'rubber intrusion/departure '+id+' f'+f)
  prev=high;row.lowestStopGapM=Math.min(row.lowestStopGapM,low)
  if(high<eps&&row.firstContact===null){
   row.firstContact=f
   const center=stops.reduce((a,b)=>a.add(b),v()).multiplyScalar(.25),ear=v(...c.eye),delta=center.clone().sub(ear),dir=v(...c.at).sub(ear)
   const pan=Math.max(-.86,Math.min(.86,1.5*(-dir.z*delta.x+dir.x*delta.z)/(Math.hypot(dir.x,dir.z)*delta.length())+cue.side))
   row.contacts=stops.length;row.positionErrorM=center.distanceTo(v(...cue.source_xyz_m));row.distanceM=delta.length()
   row.panError=Math.abs(cue.pan-pan);row.airErrorS=Math.abs(cue.air_delay_s-row.distanceM/240)
   fail(cue.frame===f&&row.positionErrorM<eps&&Math.abs(cue.distance_m-row.distanceM)<.000006&&row.panError<.000006&&row.airErrorS<.000006,'harvest sound '+id+' f'+f)
  }
  if(row.firstContact===null)row.minGapBeforeContactM=Math.min(row.minGapBeforeContactM,low)
  else row.maxAfterContactGapM=Math.max(row.maxAfterContactGapM,high)
 }
 fail(row.firstContact!==null&&row.maxAfterContactGapM<eps&&row.maxRailGapM<eps,'support '+id)
}
w.dispose()
const sha256=Object.fromEntries(['scene/industry.js','film/timeline.js','film/camera.js','data/state.json',sound+'/sound-cues.json'].map(s=>[s,createHash('sha256').update(read(s)).digest('hex')]))
console.log(JSON.stringify({result:'PASS',epsilonM:eps,report,sha256},null,2))
