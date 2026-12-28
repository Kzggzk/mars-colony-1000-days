// Day-end delivery, physical phase and pad are deliberately distinct.
import {landingPose,cargoKinematics} from '../scene/motion.js'
import {terminalPose,terminalSpec} from '../scene/terminal.js'
import {atFrame,tc} from '../film/timeline.js'
import {landingTable} from '../film/contact.js'
import {receiptPose} from '../scene/receipt.js'
import {receiptTable} from '../film/receipt.js'
import {permitTable,lastPermitTable} from '../film/permit.js'
import {permitPose} from '../scene/permit.js'
import {deliveryCard} from './delivery.js'
import state from '../data/state.json'
const landings=landingTable(state),receiver=receiptTable(state),permits=[permitTable(state),lastPermitTable(state)].filter(Boolean)
const cards=new Map()
function distribution(d){
 if(!cards.has(d.sol))cards.set(d.sol,deliveryCard(state,d))
 return cards.get(d.sol)
}
const cargo=state.events.filter(e=>e.kind==='supply')
const mark=(frame,name)=>`<button data-scope="${frame}" title="取景于 ${tc(frame)}">${name}</button>`
const number=x=>Number(x).toLocaleString('en-US')
const row=(key,value)=>`<div class="row"><span>${key}</span><b>${value}</b></div>`
const links=items=>`<div class="gridlink">${items.map(([t,l])=>mark(t,l)).join('')}</div>`
export function padReadout(d,id,frame){
 const {sol,phase,seconds}=atFrame(frame),east=id==='D02'
 const h=cargo.filter(e=>e.targets[0]===id&&e.start<=sol)
 const current=h.find(e=>e.start===sol)
 const arrival=h.reduce((sum,e)=>sum+e.people,0)
 const food=h.reduce((sum,e)=>sum+e.food,0)
 const body=[`<div class="instruments" id="padReadout" data-frame="${frame}"><div class="group"><b>${id}　·　帧内动作</b><small>${tc(frame)}</small></div>`]
 if(current){
  const event=landings[current.id],ship=landingPose(phase),p=cargoKinematics(phase)
  const status=frame<event.touch?'进场':frame<event.rebound?'缓冲':frame<event.ramp?'放下坡板':frame<event.roll?'坡板就位':frame<event.stop?'卸货':'首车停稳'
  body.push(row('接驳',current.id+'　'+status),row('足垫离地',ship.altitude.toFixed(3)+' m'),
   row('坡板转角',(ship.gate*180/Math.PI).toFixed(1)+'°'),row('首车行程比例',(100*p.progress).toFixed(1)+'%'),
   links([[event.touch,'触地'],[event.compress,'减震'],[event.ramp,'接地轨'],[event.stop,current.id==='E12'?'看运单':'首车停稳']]),
   `<p>${current.people} 人，${number(current.food)} kg 干粮。整批按当日日账一次记入。镜头展示首车。</p>`)
   const permit=permits.find(p=>p.event===current.id)
   if(permit){
    const a=permitPose(phase)
    body.push(`<div id="permit" data-open="${+a.permitted}">
     ${row('出舱许可',a.permitted?'EXIT · 允许出舱':'HOLD · 等待放行')}
     ${row('锁舌余隙',(a.gap*1000).toFixed(3)+' mm')}
     ${row('乘员位',permit.crew[0]+'–'+permit.crew.at(-1)+'　'+permit.crew.length+'/16')}
     ${links([[permit.stop,'首车停稳'],[permit.exit-1,'触极前'],[permit.exit,'放行']])}
     <div class="gridlink"><button data-launchwatch="${id}">同步四屏</button><button data-visor="${permit.crew.at(-1)}">${permit.crew.at(-1)} 当前视线</button></div>
     <p>前面板与两侧重复显示同一组 16 人。转青表示允许出舱，人员仍在船上。下一日按住舱显示。</p></div>`)
   }
   if(current.id===receiver?.event){
    const k=receiptPose(phase)
    body.push(row('托架行程',(k.lift*1000).toFixed(1)+' / 176 mm'),row('夹持',
      k.locked?'已锁定':k.engaged?'托架承重':'待承重'),
      links([[receiver.seat-1,'承重前'],[receiver.seat,'四托接触'],[receiver.lock-1,'合位前'],[receiver.lock,'夹爪锁定']]))
  }
 }else if(east){
  const t=terminalPose(sol,phase,seconds)
  body.push(row('接头行程',Math.round(t.travel*1000)+' / 660 mm'),row('接电',t.armed?'已通电':t.locked?'已闭锁':t.engaged?'已接触':'推进中'),
   row('导航灯',t.pairs+' / '+terminalSpec.beacons.length+' 对'))
 }else body.push(row('着陆区','净空'))
 if(east)body.push(links([[terminalSpec.contactFrame,'插接'],[terminalSpec.detentFrame,'闭锁'],[terminalSpec.beacons.at(-1).frame,'灯列']]))
 body.push('</div>')
 if(current)body.push(distribution(d))
 body.push(`<h3>到货记录 · 截至第 ${d.sol} 日</h3>`)
 if(h.length){
  body.push(row('入站合计',arrival+' 人　'+number(food)+' kg'))
  for(const e of [...h].reverse())body.push(`<button class="flightRow" data-scope="${landings[e.id].stop}"><b>${e.id}</b><span>Sol ${e.start}</span><span>${e.people} 人</span><span>${number(e.food)} kg</span></button>`)
 }else body.push('<p>本坪尚未接船。</p>')
 body.push('<p>点击动作或运单可定格该帧。按 R 接回正片。</p>')
 return body.join('')
}
