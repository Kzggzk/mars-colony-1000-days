// Fixed site cameras for fault trees and arrival inspection. Explicit frame
// values describe moving parts. All power and matter values are sol balances.
import {anchors,layout} from '../scene/layout.js'
import {busPose} from '../scene/bus.js'
import {terminalPose} from '../scene/terminal.js'
import {landingPose,cargoKinematics,cabinSpec} from '../scene/motion.js'
import {compressorPose} from '../scene/oxygen.js'
import {finalePose,finaleSpec} from '../scene/finale.js'
import {windPose} from '../scene/wind-grid.js'
import {latchPose} from '../scene/latch.js'
import {directed} from '../film/camera.js'
import {atFrame} from '../film/timeline.js'
import {permitPose,permitSpec,lastPermitSpec} from '../scene/permit.js'
import {cabinView} from '../scene/cabin.js'
import {FPS} from '../film/timeline.js'
const add=(a,b)=>a.map((x,i)=>x+b[i])
const pct=x=>(100*x).toFixed(0)+'%'
const dist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]))
export function quartet(state,d,id,c,aspect){
 const stationary=(target,title,value,eye,at,mm,section=false)=>{
   const a=anchors[target]
   const origin=typeof eye==='string'?a[eye]:eye,focus=typeof at==='string'?a[at]:at
   const lens=Math.max(10,Math.min(120,mm*Math.min(1,aspect,1.82/aspect)))
   const preset={eye:origin,at:focus,mm:lens,focus:dist(origin,focus),section,aperture:9}
   return {kind:'monitor',target,title,value,preset}
 }
 const active=d.active,has=x=>active.includes(x)
 const order=k=>active.filter(x=>x.startsWith(k)&&!d.offline.includes(x))
 const A=anchors[id]
 if(!A||c.sol!==d.sol||c.frame!==Math.round(c.seconds*FPS))throw Error('Monitor clock')
 const L=d.ledger
 if(id==='T01'&&d.sol===1000){
   const q=finalePose(d,c.seconds),lock=latchPose(q.latchSeconds)
   const last=finaleSpec.reply.point
   return [
     stationary('T01','联调信号',q.signals.filter(Boolean).length+' / 8 站',[35,222,368],[33,1,3],32),
     stationary('P10','最东端',q.answered?'应答':'待命',add(last,[6.1,4.18,23]),last,36),
     {kind:'monitor',target:'T01',title:'镜面 · H01',value:q.echoes.filter(Boolean).length+' / 8 回传',preset:directed(atFrame(3384))},
     {kind:'monitor',target:'T01',title:'外联锁',value:lock.locked?'已闭合':(1000*lock.gap).toFixed(2)+' mm',preset:directed(atFrame(3440))}
   ]
 }
 if(id==='P10'&&has('P10')){
   const q=windPose(d)
   return [
     stationary(id,'额外遮光',pct(d.dust),A.stormEye,A.storm,34),
     stationary(id,'全站净电',q.display[2]+' kWh',A.gridEye,A.grid,38),
     stationary(id,'热控增量',q.display[1]+' kWh',add(A.thermalEye,[-1.8,0,.2]),A.thermal,35),
     stationary('G10','全站产粮',L.food.produced.toFixed(3)+' kg','eye','pov',24)
   ]
 }
 if(id.startsWith('P')&&has('P07')){
  const bank=busPose(d,c.phase,c.seconds),a=anchors.P07,n=order('P').length
  const tripped=['P04','P05','P06'].includes(id)?id:'P04'
  const peer=['P01','P02','P03'].includes(id)?id:'P03'
  const status=key=>d.offline.includes(key)?'0.0':(L.energy.produced/n).toFixed(1)
  return [
   stationary(tripped,'日发电',status(tripped)+' kWh','powerEye','power',27.8),
   stationary('P07','三路联动','触隙 '+(1000*bank.gap).toFixed(1)+' mm',add(a.tripEye,[.04,.07,.36]),a.trip,34.8),
   stationary(peer,'对照路',status(peer)+' kWh / sol','powerEye','power',27.8),
   stationary('P07','日末储电',bank.close.toFixed(1)+' kWh',add(a.storeEye,[.15,.045,.52]),add(a.store,[.18,.06,0]),35.2)
  ]
 }
 if(id.startsWith('D')&&d.arrivals.length&&state.events.some(e=>e.start===d.sol&&e.kind==='supply'&&e.targets[0]===id)){
   const a=layout[id],o=[a.x,0,a.z],pos=v=>add(o,v)
   const s=landingPose(c.phase),q=cargoKinematics(c.phase)
   const ride=s.altitude+s.suspension
   if(id===permitSpec.pad&&[permitSpec,lastPermitSpec].some(q=>d.eventIds.includes(q.event))){
    const slot=d.arrivals.length-1,member=d.arrivals[slot]
    const z=permitPose(c.phase),face=add(permitSpec.face,[0,ride,0])
    return [
      stationary(id,'卸货区',z.parked?'首车停稳':s.altitude>0?'离地 '+s.altitude.toFixed(2)+' m':'首车 '+pct(q.progress),pos([-7,4.1,19.8]),pos([0,3.7+ride*.74,4.4]),28),
      stationary(id,'舱内剖视',d.arrivals.length+' / '+cabinSpec.capacity+' 席',pos([-1.78,ride+14.3,3.44]),pos([0,ride+5.86,.05]),31,true),
      {kind:'monitor',target:id,member,title:member,value:'头盔视点',preset:cabinView(id,c.phase,slot,member,c.seconds)},
      stationary(id,'出舱许可',z.permitted?'EXIT · 触极':'HOLD · '+(z.gap*1000).toFixed(2)+' mm',add(face,[.26,.2,5.71]),face,36)
    ]
   }
   return [
     stationary(id,'空域',d.arrivals.length+' 人本日到达',pos([27,22,38]),pos([0,10,0]),28),
     stationary(id,'舱内剖视',d.arrivals.length+' / '+cabinSpec.capacity+' 席',pos([0,ride+16.25,3.88]),pos([0,ride+5.39,.16]),33,true),
     stationary(id,'落架','离地 '+s.altitude.toFixed(3)+' m',pos([7.6,1.25,8.4]),pos([2.96,1.66,3.12]),28),
     stationary(id,'卸载','首车行程 '+pct(q.progress),pos([5.6,2.5,10.03]),pos([0,1.9,5.78]),27)
   ]
 }
 if(id==='D02'){
  const t=terminalPose(d.sol,c.phase,c.seconds),a=anchors.D02
  return [
   stationary('D01','第一坪','地面站 01','front','center',26),
   stationary('D02','第二坪','地面站 02','front','center',26),
   stationary('D02','接电',t.armed?'已通电':t.engaged?'已接触':'推进中',a.close,a.macro,38),
   stationary('D02','引导灯',t.pairs+' / 10 对',add(a.center,[12,23,27]),add(a.center,[0,-1.95,3.1]),28)
  ]
 }
 if(id.startsWith('O')&&has('O03')){
  const e=state.events.find(e=>e.id==='E09'),key=id==='O03'?'O02':id
  const rec=state.modules.find(x=>x.id===key)
  const pose=compressorPose(rec,key==='O02'?e:null,d,c.seconds,{offline:d.offline.includes(key),phase:c.phase})
  return [
   stationary(key,'接触器','触隙 '+(1000*pose.gap).toFixed(1)+' mm','breakEye','breaker',36),
   stationary(key,'压缩机','转速 '+pct(pose.speed),'rotorEye','rotor',33),
   stationary('O03','全网在役',order('O').length+' 台','lineEye','line',29),
   stationary('O03','总产氧',L.oxygen.produced.toFixed(2)+' kg / sol','oxygenEye','oxygenGrid',29)
  ]
 }
 if(id.startsWith('I')&&has('I02')){
  const key=id==='I01'?'I02':id
  return [
   stationary(key,'驱动',d.offline.includes(key)?'停机日':'在役日','driveEye','drive',33),
   stationary('I01','对照井',d.offline.includes('I01')?'停机日':'在役日','driveEye','drive',33),
   stationary(key,'取冰上限',order('I').length*32+' kg / sol','front','center',28),
   stationary(key,'总水仓',L.water.close.toFixed(1)+' kg','gaugeEye','waterColumn',27)
  ]
 }
 return null
}
