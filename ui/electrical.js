import state from '../data/state.json'
import {gridStudy} from './grid-study.js'
import {atFrame,frameOf,tc} from '../film/timeline.js'
import {busPose} from '../scene/bus.js'
const g=gridStudy(state),fault=g.faults.find(e=>e.id==='E13')
const n=(value,digits=1)=>Number(value).toLocaleString('en-US',{minimumFractionDigits:digits,maximumFractionDigits:digits})
const row=(k,v)=>`<div class="row"><span>${k}</span><b>${v}</b></div>`
function jump(sol,lab){
 return sol&&sol<=g.throughSol?`<button data-grid="${sol}">${lab}</button>`:''
}
export function outageView(d,frame){
 if(!d.active.includes('P07')||!fault)return ''
 const k=g.daily[d.sol-1],net=k.closingKWh-k.openingKWh,c=atFrame(frame),bank=busPose(d,c.phase,c.seconds)
 const rows=g.daily.slice(fault.start-2,fault.firstFullSol)
 const high=rows.reduce((m,r)=>Math.max(m,r.capKWh),0)
 const count=d.active.filter(t=>t[0]==='P'&&!d.offline.includes(t)).length
 const switches=bank.closed?'闭合':n(bank.gap*1000,2)+' mm'
 return `<div class="instruments gridWatch" data-gridframe="${frame}">
 <div class="group"><b>三路联动 · P04–06</b><small>${tc(frame)}</small></div>
 ${row('实时触点',switches)}
 ${row('当日在线总数',count+' 路')}
 ${row('发 / 用 kWh',n(k.generatedKWh)+' / '+n(k.demandKWh))}
 ${row('日末储电',n(k.closingKWh)+' kWh')}
 ${row('较上日',Math.abs(net)<1e-6?'持平':(net>0?'充入 ':'放出 ')+n(Math.abs(net))+' kWh')}
 <div class="gridlink"><button data-mode="multi">同看四屏</button>${jump(631,'断开')}${jump(637,'恢复')}</div></div>
 <h3>第 630–638 日 · 期末电量</h3>
 <div class="loadPlot" aria-label="储电量与当日容量。选择柱子查看当天">${rows.map(r=>`<button class="${r.sol===d.sol?'chosen':''}" data-grid="${r.sol}" title="第 ${r.sol} 日 · ${n(r.closingKWh,3)} kWh"><i style="height:${r.closingKWh*72/high}px;color:${r.closingKWh<r.openingKWh?'#f49369':'#82d6bf'}"></i><span>${r.sol}</span></button>`).join('')}</div>
 <p class="lead">${fault.through-fault.start+1} 日用去 ${n(fault.peakDrawdownKWh,2)} kWh。第 ${fault.restoredSol} 日恢复供电，第 ${fault.firstFullSol} 日回满。仪表显示日结，开关按帧运动。</p>
 <details id="daysLimit"><summary>断得更久，能撑几天？</summary>
 <p>从第 631 日算起，保留已记录的用电需求和新增装机计划，比较隔离路数和恢复时间。</p>
 ${fault.durationLimits.filter(r=>[3,4].includes(r.offCount)).map(r=>{
 const fail=r.firstFailureOneSolLonger
 return `<p><b>${r.offCount} 路</b>　${r.targets.join(' · ')}</p>${row('可连续供足',r.delayCensored?'至少 '+r.verifiedSols+' 日':r.maxDurationSols+' 日')}${fail?row('第 '+fail.firstShortfallSol+' 日首缺',n(fail.firstUnservedKWh,2)+' kWh'):''}`
 }).join('')}
 <p>仅检验日末电量能否覆盖负载。未验证瞬时功率、夜间、储能寿命或检修能力。第 4 路为额外隔离 P01 的独立算例。</p>
 </details>`
}
export const outageFrame=sol=>frameOf(sol,sol===631?.72:sol===637?.91:.8)
