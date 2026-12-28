// One spatial authority for the film, the interactive viewer and sound positions.
import {permitSpec} from '../scene/permit.js'
import {overviewFit} from './survey.js'
import {layout,anchors} from '../scene/layout.js'
import {landingPose,cargoKinematics} from '../scene/motion.js'
import {cabinView} from '../scene/cabin.js'
import {atFrame,shots} from './timeline.js'
const mix=(a,b,u)=>a+(b-a)*u
const lerp=(a,b,u)=>a.map((v,i)=>mix(v,b[i],u))
const add=(a,b)=>a.map((v,i)=>v+b[i])
const pace=t=>t*t*(3-2*t)*.78+t*.22
const mag=x=>Math.hypot(...x)
const minus=(a,b)=>a.map((v,i)=>v-b[i])
function camera(eye,at,mm=35,aperture=6,section=false){
 return {eye,at,mm,aperture,section,focus:mag(minus(eye,at))}
}
export function directed(clock){
 const {u,seconds,shot}=clock,{target:id,mm,rig}=shot
 const a=anchors[id],c=a.center,s=pace(u),m=s-.5
 const point=(pos,look=c,ap=6,section=false)=>camera(pos,look,mm,ap,section)
 const move=(lo,hi,look=c,ap=6,section=false)=>point(lerp(lo,hi,s),look,ap,section)
 const rel=(lo,hi,look=c,ap=6)=>move(add(c,lo),add(c,hi),look,ap)
 switch(rig){
  case 'latch':{
   // First read the grip, then the lock sensor. Rack focus to the crown
   // only after the handgrip has stopped moving.
   const time=clock.frame,f=pace(Math.min(1,Math.max(0,(time-11)/22)))
   const t=Math.max(0,(time-29)/42),push=t*t*(3-2*t)
   const p=point([1.825-.51*s-.384*push,1.98-.24*s,9.14-.205*s-1.028*push],
      [1.041-.007*f-.183*push,1.746-.058*f+.014*push,7.264-.043*f+.074*push],7.1)
   // Move the sensor, not the microphone axis. A positive gate shift
   // excludes the trailing digit of the hatch's other ID from the frame.
   p.shiftX=1.51*(1-f)
   return p
  }
  case 'machine':{
    const aim=add(a.axis,[.132,.024,.174])
    return move(add(a.close,[-.89,.086,.79]),add(a.close,[-.186,-.104,.165]),aim,4.5)
  }
  case 'harvest':{
    const o=[layout[id].x-24,0,layout[id].z]
    const p=move(add(o,[32.25,2.38,9.50]),add(o,[31.67,1.42,9.87]),add(o,[29.02,.76,5.98]),6.3)
    if(id==='G09')p.shiftX=-3.24
    return p
  }
  case 'power':return move(add(a.powerEye,[.6,.18,.3]),a.powerEye,a.power,6.3)
  case 'switch':return move(add(a.close,[1.18,.3,.51]),add(a.close,[.35,.2,.24]),a.macro,6.3)
  case 'street':return rel([14,2.4,17],[8,.2,17],add(c,[0,-.45,0]),7)
  case 'aisle':
  case 'inside':{
    // Author the two head-bob axes on a picometre grid. ECMAScript engines
    // otherwise disagree by a last bit of sin() on this path. Keep exact
    // pose equality between the live view, the editor and frame receipts.
    const step=seconds*7.82,bob=(angle,m)=>Math.round(Math.sin(angle)*m*1e12)/1e12
    return point(add(a.eye,[s*3.5,bob(step,.017),bob(step*.5,.023)]),add(a.pov,[0,-.05,.1*m]),4)
  }
  case 'garden':return rel([16,8,16],[7,4,19],add(c,[.4,-.3,.1]))
  case 'wellOpen':return point(lerp(add(a.front,[2.8,1.4,1.6]),add(a.front,[-3.2,-.9,-.9]),pace((clock.frame-864)/95)),c,7)
  case 'clutch':{
   const follow=shot.id==='14A'?1-u*.35:(clock.frame-912)/71
   return point(lerp(add(a.clutchEye,[.14,.28,.46]),add(a.clutchEye,[-.27,-.06,-.12]),pace(Math.min(1,follow))),a.clutch,6.3)
  }
  case 'reserve':return move(add(a.reserveEye,[.32,.19,.45]),add(a.reserveEye,[-.55,-.05,.26]),a.reserve,6.3)
  case 'wells':return rel([6,12.5,43],[11,10,42],add(c,[12.2,-1,0]),8)
  case 'rotor':{
    const v=shot.id==='22A'?1-s*.36:pace((clock.frame-1580)/54)
    const target=add(a.rotor,[.30,.125,0]),eye=add(a.rotorEye,[0,0,-.04])
    return point(lerp(add(eye,[.1,.05,.06]),eye,v),target,7.1)
  }
  case 'oxygenLine':return move(add(a.lineEye,[.3,.05,.8]),a.lineEye,a.line,8)
  case 'oxygenGrid':return point(add(a.oxygenEye,[.68,-.10,.41]),add(a.oxygenGrid,[1.49,0,0]),8)
  case 'manifest':{
    const {altitude,suspension}=landingPose(clock.phase)
    const o=[layout[id].x,altitude+suspension,layout[id].z]
    return point(lerp(add(o,[3.35,13.44,7.22]),add(o,[2.31,10.29,7.44]),s),add(o,[0,5.64,.19]),8,true)
  }
  case 'front':if(shot.id==='20A')return point(lerp(add(a.front,[2.8,1.4,1.6]),add(a.front,[-3.2,-.9,-.9]),pace((clock.frame-1526)/81)),c,7)
    if(id==='I01')return move(add(a.front,[3.5,2,4]),add(a.front,[-1.71,.4,2.1]),add(c,[0,.92,0]),7)
    return move(add(a.front,[2.8,1.4,1.6]),add(a.front,[-3.2,-.9,-.9]),c,7)
  case 'waybill':{
    const o=[layout[id].x,0,layout[id].z]
    return move(add(o,[1.37,3.32,8.54]),add(o,[.41,3.22,6.16]),add(o,[0,3.17,-.21]),7.1,true)
  }
  case 'dock':return rel([-22,9,29],[-19,6,31],add(c,[0,1.7+9.4*Math.pow(Math.max(0,1-u/.66),2),0]))
  case 'approach':{
    const o=[layout[id].x,0,layout[id].z]
    const rise=14.35*Math.pow(Math.max(0,1-clock.phase/.61),2)
    return move(add(o,[17,6.3,31]),add(o,[13.6,3.85,27]),add(o,[0,4.86+rise,0]),8)
  }
  case 'freight':{
    const o=[layout[id].x,0,layout[id].z]
    return move(add(o,[6.75,2.68,12.44]),add(o,[5.42,1.08,11.43]),add(o,lerp([0,1.85,4.69],[0,1.07,6.41],s)),7.1)
  }
  case 'landing':return rel([23,13,33],[19,6,34],add(c,[0,1.7+9.5*Math.pow(Math.max(0,1-u/.66),2),0]))
  case 'cabin':return cabinView(id,clock.phase,shot.slot,shot.crewId,clock.sol>=872?clock.seconds:undefined)
  case 'tower':{
    const follow=shot.id==='15B'?0:10*Math.pow(Math.max(0,1-u/.66),2)
    return rel([11,30,22],[9,28,23],add(c,[0,1.2+follow,1.1]))
  }
  case 'cut':{
    const k=clock.frame-shot.first
    const travel=pace(Math.min(1,k/41))
    const exit=pace(Math.min(1,Math.max(0,(k-44)/51)))
    const eye=lerp(add(a.section,[2,.6,2]),add(a.collar,[1.23,3.13,9.72]),travel)
    const end=lerp(add(a.shaft,[2.4,.62,0]),add(a.collar,[-.64,.14,0]),travel)
    return point(add(eye,[exit*3.8,-exit*1.5,exit*.04]),lerp(end,add(a.refuge,[-1,0,0]),exit),6.3,k>=7)
  }
  case 'connect':return move(add(a.close,[.24,.14,.3]),a.close,a.macro,6.3)
  case 'beacons':return rel([15,22,28],[9.5,21,26],add(c,[0,-2.1,3.5]),8)
  case 'dualPads':return move([257,116,110],[254,114,96],[122,0,45],10)
  case 'padShadow':{
    const o=[layout[id].x,0,layout[id].z]
    return move(add(o,[21,48,20]),add(o,[18.5,37,17.5]),add(o,[0,2.35+landingPose(clock.phase).altitude*.55,3.3]),9)
  }
  case 'billSide':{
    const q=cargoKinematics(clock.phase)
    const aim=[layout[id].x+.736,q.y+.975*Math.cos(q.pitch),layout[id].z+q.z+.975*Math.sin(q.pitch)]
    return point(add(aim,lerp([2.66,.38,.56],[2.04,.22,.16],s)),aim,8.5)
  }
  case 'shoe':{
    const o=[layout[id].x,0,layout[id].z]
    return move(add(o,[6.9,.844,8.522]),add(o,[6.21,1.44,10.44]),add(o,lerp([2.02,1.29,2.46],[0,1.46,5.71],s)),8)
  }
  case 'pad':return rel([-30,22,26],[-21,14,33],add(c,[0,-.6,0]))
  case 'rack':{
    const t=shot.id==='27A'?pace((clock.frame-2054)/81):s
    return point(add(c,lerp([17,10,21],[1,8,25],t)),add(c,[0,.25,0]))
  }
  case 'tripBank':{
    const t=(clock.frame<2256?pace((clock.frame-2116)/39):1-pace((clock.frame-2256)/13))
    // Keep all seven breakers and their ID plates in frame. The sensor
    // shift leaves the camera centre (and the acoustic receiver) in place.
    return {...point(add(a.tripEye,[.10-.25*t,.11-.12*t,.3-.17*t]),a.trip,8),shiftX:-6.55}
  }
  case 'busBank':return move(add(a.busEye,[.61,.34,1.9]),add(a.busEye,[.04,.07,1.55]),a.bus,9)
  case 'storage':return move(add(a.storeEye,[-.63,.08,.095]),add(a.storeEye,[-.12,-.06,-.11]),add(a.store,[-.421,.045,.04]),9)
  case 'verge':{
    const o=[layout[id].x,0,layout[id].z]
    return move(add(o,[16.91,2.37,14.1]),add(o,[16.38,3.57,13.5]),add(o,[0,3.67+2.42*Math.max(0,1-s/.36),1.68+s*1.4]),9.8)
  }
  case 'roster':{
    const {altitude,suspension}=landingPose(clock.phase)
    const o=[layout[id].x,altitude+suspension,layout[id].z]
    if(shot.id==='34A')return point(lerp(add(o,[-1.98,14.14,3.16]),add(o,[-1.50,13.56,3.49]),s),add(o,[.04,5.86,.05]),8.5,true)
    return point(lerp(add(o,[-.13,15.63,3.54]),add(o,[.28,14.54,3.92]),s),add(o,[0,5.61,.16]),9,true)
  }
  case 'handover':{
    const o=[layout[id].x,0,layout[id].z]
    return move(add(o,[-6.88,3.94,18.92]),add(o,[-6.48,3.46,18.31]),add(o,[0,4.03-.27*s,4.17+.92*s]),8)
  }
  case 'permit':{
    const q=permitSpec.face
    return move(add(q,[.56,.39,6.30]),add(q,[.18,.16,5.61]),q,9)
  }
  case 'homesEast':return rel([15.7,3.33,17.2],[13.2,2.16,16.77],add(c,[-.93,-.84,2.05]),8)
  case 'sampleLab':return point(lerp(add(a.cellsEye,[.65,.32,.51]),add(a.cellsEye,[-.57,-.1,-.24]),s),a.cells,9,true)
  case 'storm':return point(add(c,[13,4.7,24]),add(c,[-2,.25,0]),8)
  case 'residents':return move([-8.35,3.4,43.2],[-5.5,2.98,42.1],[0,2.05,29.29],7.1)
  case 'bunks':return move([-24.55,7.9,40.5],[-24,7.35,39.6],[-24,2.76,23.55],8,true)
  case 'twoHomes':return move([-14,15,63],[-10,16.6,64],[-12,2.3,23.5],9)
  case 'camp':return move([48,48,82],[21,55,90],[6,1,4],10)
  case 'shoeSide':{
    const o=[layout[id].x,0,layout[id].z],{altitude}=landingPose(clock.phase)
    return move(add(o,[12.5,3.1,15.2]),add(o,[11.75,1.96,14.56]),add(o,[.48,4.1+altitude*.876,1.15+2.6*s]),9)
  }
  case 'offload':{
    const o=[layout[id].x,0,layout[id].z]
    return move(add(o,[5.97,2.04,10.42]),add(o,[5.55,1.68,10.57]),add(o,[.27,1.64-.73*s,4.86+1.83*s]),8.5)
  }
  case 'coupler':return move([128.94,.85,103.80],[128.69,.72,103.68],[126.79,.862,102.22],8)
  case 'water':return move([-122,60,-59],[-119,63,-35],[-60,1.7,-48],11)
  case 'balance':return move(add(a.waterEye,[.32,.22,.63]),add(a.waterEye,[-.12,.17,.1]),a.waterGrid,7.1)
  case 'laboratory':return point(lerp(add(c,[18,5,15]),add(c,[7,9,19]),pace((clock.frame-1796)/75)),c,5)
  case 'earthwork':return move([57,59,101],[60,58.8,98],[132,0,64],9)
  case 'homes':return point(lerp([46,18,101],[46,24,62],pace((clock.frame-2384)/111)),[1,5,57],9)
  case 'newBerth':return point(lerp(add(c,[4.3,5.6,16.5]),add(c,[2.28,5.32,15.7]),s),add(c,[0,.25,-.25]),8,true)
  case 'nursery':return point(lerp(add(c,[4.7,8.34,17.9]),add(c,[-4.2,8.95,17.3]),pace((clock.frame-2443)/52)),add(c,[.4,-1.66,1.76]),8,true)
  case 'line':return move([13,4,123],[13,10,101],[2,3,57],8)
  case 'seventh':return move(add(a.front,[6.3,3.44,6.12]),add(a.front,[3.7,2.31,4.41]),add(c,[.12,.74,.66]),8)
  case 'weatherGrid':return move(add(a.gridEye,[.04,.23,3.44]),add(a.gridEye,[-.67,-.23,2.92]),a.grid,8.8)
  case 'firstYield':return move(add(a.yieldEye,[.67,.21,.82]),add(a.yieldEye,[-.18,-.09,.32]),a.yieldMeter,8)
  case 'eighteen':{
    const {altitude}=landingPose(clock.phase)
    return move(add(c,[-15.8,7.39,-24.1]),add(c,[-11.56,3.9,-23.74]),add(c,[0,1.96+altitude*.83,.3]),9.8)
  }
  case 'lastHomes':return move([-16.2,12.44,133.6],[-8.51,10.05,130.61],[-12,2.06,98.71],8)
  case 'foodBelt':return move([108.32,31.03,-104.27],[99.91,28.95,-107.75],[37,2.4,-55],11)
  case 'vacancy':return move([24.9,12.33,116.43],[28.9,10.91,115.45],[24,2.56,96.06],9,true)
  case 'reveal':return move([52,200,334],[22,232,317],[33,1,2],11)
  case 'crown':{
    // Slow push into the actual crown, then ease back far enough to show
    // the travelling follower. Preserve a physical view during all 8 returns.
    const hold=pace(Math.min(1,(clock.frame-3366)/32))
    const raw=Math.min(1,Math.max(0,(clock.frame-3398)/29))
    const pull=raw*raw*(3-2*raw)
    const drift=pace(Math.min(1,Math.max(0,(clock.frame-3427)/28)))
    const start=lerp([.872,1.717,7.637],[.845,1.693,7.563],hold)
    const depth=(Math.pow(4.4,pull)-1)/3.4
    const pos=lerp(start,[1.263,1.826,8.466],depth)
    return point(add(pos,[.048*drift,-.007*drift,.047*drift]),lerp([.83,1.704,7.291],[1.014,1.687,7.236],depth),11)
  }
  default:throw Error('Unknown rig '+rig)
 }
}
export function inspection(kind,id,day,aspect=1.6){
 const a=anchors[id]??anchors.T01
 if(kind==='whole'){
   const {eye,at,mm}=overviewFit(day,aspect)
   return camera(eye,at,mm,11)
 }
 if(id==='L06'&&kind==='macro')return camera(a.cellsEye,a.cells,Math.min(51,54*aspect,71/aspect),9,true)
 if(id==='P10'&&kind==='macro')return camera(a.gridEye,a.grid,Math.min(40,41*aspect,57/aspect),8)
 if(id==='I06'&&kind==='macro')return camera(a.waterEye,a.waterGrid,Math.min(46,44*aspect,68/aspect),8)
 if(id==='P07'&&kind==='macro')return camera(a.tripEye,a.trip,34*Math.min(1,aspect,1.82/aspect),8)
 if(id==='P07'&&kind==='pov')return camera([139.55,1.68,39.41],a.store,34*Math.min(1,aspect,1.82/aspect),7)
 if(kind==='macro')return camera(a.close,a.macro,44,5)
 if(kind==='pov')return camera(a.eye,a.pov,21,4.5)
 if(kind==='section')return camera(a.section,add(a.center,[0,id[0]==='B'?-3.8:-.8,0]),24,8,true)
 if(kind==='bird')return camera(add(a.center,[0,44,.15]),a.center,30,7)
 if(kind==='inspection'&&id[0]==='D')return camera(a.front,add(a.center,[0,2.5,0]),26)
 return camera(a.front,a.center,28)
}
export function cameraAt(frame){return directed(atFrame(frame))}
export function viewMatrix(three,cam,preset,aspect){
 cam.position.fromArray(preset.eye)
 cam.up.fromArray(preset.up??[0,1,0])
 cam.aspect=aspect
 cam.filmGauge=36
 cam.filmOffset=preset.shiftX??0
 // A portrait device uses the 20.25 mm side of the 16:9 gate.
 const gate=36/Math.max(1,aspect)
 cam.fov=2*Math.atan(gate/(2*preset.mm))*180/Math.PI
 cam.lookAt(...preset.at)
 cam.near=Math.max(.022,Math.min(4,preset.focus*.012))
 cam.far=3600
 cam.updateProjectionMatrix();cam.updateMatrixWorld()
 return new three.Matrix4().multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse)
}
export function positionTable(){
 return shots.map(s=>({id:s.id,sol:s.lo,through:s.hi,frame:s.first,end:s.last,mm:s.mm,start:cameraAt(s.first),finish:cameraAt(s.last)}))
}

