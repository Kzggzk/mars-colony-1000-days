import {cropSeries} from './crops.js'
import {relayRead} from './return.js'
import {finalePose,finaleSpec} from '../scene/finale.js'
import {latchPose,latchSpec} from '../scene/latch.js'
import {tc,atFrame} from '../film/timeline.js'
import state from '../data/state.json'
const limit=state.days.length
const n=(v,d=1)=>Number(v).toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:d})
const line=(k,v)=>`<div class="row"><span>${k}</span><b>${v}</b></div>`
let crops
function farm(sol){
 crops??=cropSeries(state)
 return crops[sol-1]
}
export function cropCard(d,id){
 const all=farm(d.sol),g=all.rows.find(q=>q.id===id)
 if(!g)return ''
 const a=g.today,b=g.cumulative,first=g.commissionedSol+35
 const tag=g.mature?'滚动收获':'还需 '+(35-g.ageSols)+' 日'
 const action=(day,title)=>day<=limit?`<button data-day="${day}">${title}</button>`:''
 return `<div class="instruments growCard" data-growing="${id}">
 <div class="group"><b>第 ${g.ageSols} 日龄</b><small>${tag}</small></div>
 <div class="cropRamp" role="img" aria-label="满 35 个火星日首收，当前日龄 ${g.ageSols}"><i style="width:${Math.min(100,g.ageSols*100/35)}%"></i></div>
 <div class="group"><small>投运　${g.commissionedSol}</small><small>${first>limit?'预计首收':'首收'}　${first}</small></div>
 <div class="gridlink">${action(first-1,'收获前一日')}${action(first,'看首收')}</div>
 ${line('今天产粮',n(a.foodKg,3)+' kg')}
 ${line('补水 / 日',n(a.waterKg)+' kg')}
 ${line('直接用电 / 日',n(a.directKWh,0)+' kWh')}
 ${line('累计产粮',n(b.foodKg,3)+' kg')}
 ${line('累计尘暴减产',n(b.lossKg,3)+' kg')}
 ${line('累计补水',n(b.waterKg)+' kg')}
 ${line('累计直接用电',n(b.directKWh,0)+' kWh')}
 <details id="cropCost"><summary>这座温室还带来多少采水用电？</summary>
 <p>每座每天直接用电涵盖补光、热控、循环 120 kWh 和待机 6 kWh。固定今晨库存与其他需求，单独去掉 ${id}，当天少采 ${n(a.singleMiningDeltaKg,3)} kg 水，省下 ${n(a.singleMiningDeltaKWh,3)} kWh 采水电力。</p>
 <p>若冰矿已在满负荷生产，新增补水会减少库存。逐座撤去的结果不能相加。</p></details></div>`
}
export function foodPanel(d){
 const h=farm(d.sol)
 if(!h.installed)return '<p>温室尚未投运。当前干粮全部来自携带的物资。</p>'
 const a=h.today
 return `<h3>每座温室 · 选编号看收成</h3><div class="cropList">${h.rows.map(r=>`<button data-id="${r.id}" title="查 ${r.id} 的耗水耗电"><b>${r.id}</b><i style="--length:${Math.min(100,r.ageSols*100/35)}%"></i><span>${r.mature?n(r.today.foodKg,3)+' kg':'差 '+(35-r.ageSols)+' 日'}</span></button>`).join('')}</div>
 ${line('全场直接耗电',n(a.directKWh,0)+' kWh')}
 ${line('温室补水',n(a.waterKg)+' kg')}
 ${line('其中额外取冰',n(a.extraMiningKg,2)+' kg')}
 ${line('其中少留库存',n(a.stockDrawKg,2)+' kg')}
 <p>用今天同一笔期初库存，对照今天完全没有温室补水的调度。进度条只记录 35 日试种期。</p>`
}
export function lockCard(d,frame){
 const {seconds}=atFrame(frame),pose=finalePose(d,seconds)
 const s=latchPose(d.sol===1000?pose.latchSeconds:seconds)
 const line1=s.locked?'触面已合':n(s.gap*1000,s.gap<.001?5:2)+' mm'
 const lamp=d.sol===1000?(pose.cycle&&seconds<finaleSpec.guide?'外锁退回':!s.locked?'外锁归位':pose.cycle&&seconds<finaleSpec.settle?'手柄回弹':'保持锁止'):seconds<latchSpec.guide?'待命':!s.locked?'滑动':seconds<latchSpec.settle?'手柄回弹':'保持锁止'
 return `<div class="instruments" id="lockRead"><div class="group"><b>首舱锁扣 · ${lamp}</b><small>${tc(frame)}</small></div>
 ${line('锁舌至挡块',line1)}
 <div class="gridlink"><button data-scope="21">接触前 · 21</button><button data-scope="22">锁止 · 22</button><button data-scope="26">回稳 · 26</button></div>
 <p>发力在第 1 日的 0.880 秒。声音从第 42,240 号采样点开始，首张闭合画面为第 22 帧。帧号和采样号从 0 算起。</p>
 <h3>留在同一机位，看镜面倒影</h3>
 <div class="gridlink"><button data-mirror="1">首日</button>${d.sol!==1&&d.sol!==limit?`<button data-mirror="${d.sol}">今天</button>`:''}<button data-mirror="${limit}">第 ${limit} 日</button></div>
 <p>正面金属球冠会反射当时的场地。站在同一高度，辨认身后由西向东的 H02、H01、H03。</p></div>${relayRead(d,frame)}`
}
