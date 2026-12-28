// Measure the installed D02 meshes independently of terminalPose and spec.
// Read only. A final optional argument --geometry omits the optional cue pass.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end,mode]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,msg)=>{if(!ok)throw Error(msg)},eps=1e-6
check(state.days.length===+end&&+end>=600,'exact exported prefix')
const files=['data/state.json','scene/layout.js','scene/terminal.js','scene/pad.js','scene/index.js','scene/cabin.js','scene/terrain.js','film/camera.js','film/timeline.js']
const sound='.cache/sound/sound-cues.json'
if(mode!=='--geometry')files.push(sound)
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const cues=mode==='--geometry'?null:JSON.parse(read(sound))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),bx=new T.Box3()
const west=w.objects.get('D01'),east=w.objects.get('D02')
const eastShip=w.vehicles.get('D02'),westShip=w.vehicles.get('D01')
const get=name=>east.getObjectByName('D02 • '+name)
const bay=get('west switchgear'),slider=get('slider'),plate=get('moving contact'),pin=get('stationary contact'),shoe=get('retainer')
const vector=(g,x=0,y=0,z=0)=>v(x,y,z).applyMatrix4(g.matrixWorld)
const direct=g=>g.children.filter(m=>m.isMesh)
const stats={casts:0,frames:0,maxSliderRailGapM:0,maxRodGapM:0,maxBaseGapM:0,maxSwitchCoordErrM:0,maxCuePanErr:0,maxCueDelayErrS:0,maxCueDistanceErrM:0,probes:[],pairs:[],touch:null,landing:null,depart:null}
const issues=[],warnings=[]
function probe(g,start,axis,direction){
 stats.casts++
 const normal=v();normal[axis]=direction
 ray.set(start,normal)
 const hit=ray.intersectObjects(direct(g),false)[0]
 check(hit,'missing surface '+g.name+' '+start.toArray()+' '+axis+' '+direction)
 return hit.point[axis]
}
function bridge(box,bar,axis,sign=1){
 const a=bx.setFromObject(box,true)[sign===1?'max':'min'][axis]
 const b=bx.setFromObject(bar,true)[sign===1?'min':'max'][axis]
 return (b-a)*sign
}
const lamps=Array.from({length:10},(_,i)=>east.getObjectByName('D02-B'+String(i+1).padStart(2,'0')))
function centers(group){
 const blocks=[new T.Box3(),new T.Box3()]
 for(const m of direct(group)){
   const attr=m.geometry.attributes.position
   for(let i=0;i<attr.count;i++){
     const q=v().fromBufferAttribute(attr,i).applyMatrix4(m.matrixWorld)
     blocks[Number(q.x>east.position.x)].expandByPoint(q)
   }
 }
 check(blocks.every(b=>!b.isEmpty()),'missing lamp of pair')
 return blocks.map(b=>b.getCenter(v()))
}
const fl=frameOf(535),fr=frameOf(535,1),lo=frameOf(573),hi=frameOf(573,1),final=frameOf(600,1)
const armed=()=>get('interlock').visible,engaged=()=>get('continuity').visible
const view=(q)=>{const a=q.clone().project(cam);return [480*(1+a.x),270*(1-a.y),a.z]}
const visible=(g,q,mesh)=>{
 const [x,y,z]=view(q)
 if(x<0||x>=960||y<0||y>=540||Math.abs(z)>1)return false
 ray.setFromCamera({x:x/480-1,y:1-y/270},cam)
 stats.casts++
 const hit=ray.intersectObjects(mesh,false)[0]
 if(!hit)return false
 let n=hit.object
 while(n&&n!==g)n=n.parent
 return !!n
}
let switched=false,seated=false,active=false,k=0,previous=.661
const limits=[],states=[]
function verifyCue(label,f,c,q){
 if(!cues)return
 const matches=cues.filter(cue=>cue.name===label)
 if(matches.length!==1){issues.push([label,'missing or duplicate cue']);return}
 const cue=matches[0]
 const e=v(...c.eye),line=v(...c.at).sub(e),delta=q.clone().sub(e),dist=delta.length(),pan=Math.max(-.86,Math.min(.86,1.5*(-line.z*delta.x+line.x*delta.z)/(Math.hypot(line.x,line.z)*dist)+cue.side))
 const coord=q.distanceTo(v(...cue.source_xyz_m)),eDist=Math.abs(dist-cue.distance_m),ePan=Math.abs(pan-cue.pan),eDelay=Math.abs(dist/240-cue.air_delay_s)
 stats.maxSwitchCoordErrM=Math.max(stats.maxSwitchCoordErrM,coord)
 stats.maxCuePanErr=Math.max(stats.maxCuePanErr,ePan);stats.maxCueDistanceErrM=Math.max(stats.maxCueDistanceErrM,eDist)
 stats.maxCueDelayErrS=Math.max(stats.maxCueDelayErrS,eDelay)
 if(cue.emitter!=='D02'||cue.frame!==f||cue.sol!==535||coord>eps||Math.max(eDist,ePan,eDelay)>.000006)issues.push([label,f,cue.frame,coord,eDist,ePan,eDelay])
}
for(let f=fl-1;f<=final;f++){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 w.update(d,t.seconds,{quality:'film',eye:c.eye,phase:t.phase,selected:t.shot.target,section:!!c.section});viewMatrix(T,cam,c,16/9)
 if(!west.visible||east.visible!==(f>=fl)||westShip.visible||eastShip.visible!==(f>=lo&&f<=hi))issues.push(['activation',f])
 if(f<fl)continue
 stats.frames++
 const bq=(x,y,z)=>vector(bay,x,y,z)
 const cal=vector(bay),touch=probe(pin,bq(-.70,.01,.009),'x',1)-probe(plate,bq(.70,.01,.009),'x',-1)
 if(touch< -eps||touch>previous+eps)issues.push(['phase reversal',f,touch])
 previous=touch
 if(!switched&&Math.abs(touch)<eps){
   switched=f;verifyCue('D02 plug',f,c,v(cal.x+.24,cal.y,cal.z))
 }
 const drop=bridge(slider,shoe,'y')
 if(drop< -eps)issues.push(['retainer below cap',f,drop])
 if(!seated&&Math.abs(drop)<eps){
   seated=f;verifyCue('D02 retainer',f,c,bq(-.12,.30,0))
 }
 if(!active&&armed()){
   active=f;verifyCue('D02 armed',f,c,bx.setFromObject(get('interlock'),true).getCenter(v()))
 }
 if(engaged()!==!!switched||armed()===get('inhibit').visible||armed()!==get('perimeter').visible||armed()!==!!active||active&&(!seated||seated>=active)||seated&&(!switched||switched>=seated))issues.push(['contact/indicator',f])
 for(const dx of [-.20,0,.20])for(const dz of [-.168,.168]){
   const a=vector(slider,-.119+dx,-.22,dz),b=vector(slider,-.119+dx,-.58,dz)
   const top=probe(bay,a,'y',-1),base=probe(slider,b,'y',1)
   stats.maxSliderRailGapM=Math.max(stats.maxSliderRailGapM,Math.abs(base-top))
 }
 for(const dx of [-1.7,1.7])for(const dz of [-1.240,-.18,.055]){
   const q=bq(dx,-.95,dz),slab=probe(east,q,'y',-1),base=probe(bay,bq(dx,-1.5,dz),'y',1)
   stats.maxBaseGapM=Math.max(stats.maxBaseGapM,Math.abs(base-slab))
 }
 const gaps=[bridge(get('retainer rod'),shoe,'y',-1),probe(slider,bq(-1.5,.02,.03),'x',1)-probe(get('drawbar'),bq(.11,.02,.03),'x',-1)]
 stats.maxRodGapM=Math.max(stats.maxRodGapM,...gaps.map(Math.abs))
 if(f===fl){
    const rails=get('guide rails')
    if(!rails)issues.push(['no guide object'])
    else{
      const pts=g=>direct(g).flatMap(m=>{
        const attr=m.geometry.attributes.position
        return Array.from({length:attr.count},(_,i)=>v().fromBufferAttribute(attr,i).applyMatrix4(m.matrixWorld))
      })
      const floorFootprint=pts(bay).filter(p=>p.y>=.2024&&p.y<=.3681)
      const clear=pts(rails).filter(p=>p.x<east.position.x)
      stats.minCaseRailGapM=Math.min(...clear.map(p=>p.x))-Math.max(...floorFootprint.map(p=>p.x))
      stats.minDeckRailGapM=east.position.x-Math.max(...clear.map(p=>p.x))-9.91
      if(Math.min(stats.minCaseRailGapM,stats.minDeckRailGapM)<eps)issues.push(['clearance',stats.minCaseRailGapM,stats.minDeckRailGapM])
      const supports=[]
      for(const l of lamps)for(const point of centers(l))for(const off of [-.231,.231]){
        const z=east.position.z+Math.min(9.68,Math.max(-9.68,point.z-east.position.z))
        const q=v(point.x+off,.222,z),surface=probe(east,q,'y',-1),foot=probe(rails,v(q.x,.1,q.z),'y',1)
        supports.push(Math.abs(surface-foot))
      }
      stats.railSupports=supports.length
      stats.maxFootGapM=Math.max(...supports)
      if(stats.maxFootGapM>eps)issues.push(['support',stats.maxFootGapM])
    }
 }
 for(const l of lamps){
   const dark=east.getObjectByName(l.name+' • dark')
   if(!dark||dark.visible===l.visible)issues.push(['lamp overlap',f,l.name])
 }
 const count=lamps.filter(l=>l.visible).length
 if(count<k||count>k+1||count>0&&!armed()||lamps.some((l,i)=>l.visible!==(i<count)))issues.push(['beacon order',f,count])
 if(count>k){
   const row=lamps[count-1],xy=centers(row),all=[]
   east.traverseVisible(m=>{if(m.isMesh)all.push(m)})
   const seen=xy.map(q=>visible(row,q,all))
   for(const [ix,p] of xy.entries())verifyCue(row.name+(ix?' east':' west'),f,c,p)
   stats.pairs.push({f,pair:count,xyz:xy.map(q=>q.toArray()),seen,px:xy.map(view)})
   if(seen.includes(false))warnings.push(['beacon centre obscured',f,count,seen])
 }
 k=count
 if(f<=fr)stats.probes.push({f,sol:t.sol,touch,drop,engaged:engaged(),ready:armed(),count})
 if(f>=lo&&f<=hi){
  const soles=eastShip.getObjectByName('D • unsprung pads')
  const height=bx.setFromObject(soles,true).min.y
  const deck=probe(east,vector(east,3.73,.6,3.73),'y',-1)
  const down=Math.abs(height-deck)<eps
  if(height<deck-eps)issues.push(['below pad',f,height-deck])
  if(down&&stats.touch===null)stats.touch=f
  if(get('on stand').visible&&stats.landing===null)stats.landing=f
  if(down!==get('on stand').visible||down===get('approach').visible)issues.push(['landing-state lights',f,down])
  if(d.arrivals.length!==12||d.ledger.food.delivered!==4300||eastShip.userData.eventId!=='E12')issues.push(['wrong flight',f])
  const slots=eastShip.getObjectByName('D • seat indicators').children.filter(m=>m.name.startsWith('D • station'))
  if(slots.length!==16||slots.some((m,i)=>m.userData.occupant!==(d.arrivals[i]??null)))issues.push(['seat mismatch',f])
 }
 if(f===hi+1){
   if(get('on stand').visible||!get('approach').visible)issues.push(['landing feedback did not reset',f])
   stats.depart=f
 }
 if(c.section===false&&t.shot.rig==='dualPads'){
  const spans=[west,east].map(g=>{
    const vertices=Array.from({length:48},(_,i)=>view(vector(g,16.8*Math.sin(i*Math.PI/24),.1555,16.8*Math.cos(i*Math.PI/24))))
    return [Math.min(...vertices.map(p=>p[0])),Math.max(...vertices.map(p=>p[0])),Math.min(...vertices.map(p=>p[1])),Math.max(...vertices.map(p=>p[1]))]
  })
  if(spans.some(([x0,x1,y0,y1])=>x0<0||x1>=960||y0<0||y1>=540))warnings.push(['dual frame clipped',f,spans])
  limits.push({f,spans,hSeparationPx:Math.max(spans[0][0]-spans[1][1],spans[1][0]-spans[0][1])})
 }
}
if(!switched||!seated||!active||k!==10||!limits.length||!stats.landing||!stats.touch||Math.max(stats.maxSliderRailGapM,stats.maxBaseGapM,stats.maxRodGapM)>eps)issues.push(['contact coverage',switched,seated,active,k,limits.length,stats.touch,stats.landing,stats.maxSliderRailGapM,stats.maxBaseGapM,stats.maxRodGapM])
for(const k of files)check(hashes[k]===sha(k),'source changed '+k)
w.dispose()
const result={result:issues.length?'FAIL':'PASS',hashes,through:+end,eps,switched,seated,armed:active,geometryOnly:!cues,issues,warnings,limits,stats}
console.log(JSON.stringify(result,null,2))
process.exitCode=issues.length?1:0
