import {windPose} from '../scene/wind-grid.js'
import {atFrame,tc} from '../film/timeline.js'
const line=(k,v)=>`<div class="row"><span>${k}</span><b>${v}</b></div>`
export function stormCard(d,f){
 const z=windPose(d),[pv,heat,net]=z.display
 const c=atFrame(f)
 if(c.sol!==d.sol)throw Error('Weather panel clock')
 return `<div class="instruments" id="stormBoard" data-frame="${f}">
 <div class="group"><b>全站电表 · P10</b><small>kWh / sol</small></div>
 ${line('光伏 · PV',pv)}${line('风尘额外热控 · HEAT',heat)}${line('发电减需求 · NET',net)}
 ${line('独立基荷',z.base.toFixed(2))}${line('发电合计',z.total.toFixed(2))}${line('需求合计',z.load.toFixed(2))}
 ${line('日末储电',d.ledger.energy.close.toFixed(2))}
 <p>额外遮光 ${(d.dust*100).toFixed(2)}%。热控只列尘暴带来的人均增量。表上显示全站 1 日合计。余额为正时先补储能，储满后的余电不再入库。</p>
 <div class="gridlink"><button data-storm="${d.sol}" data-stay="${f}">同步四屏</button><button data-mode="macro">读表</button></div>
 <div class="gridlink">${[[927,'尘前'],[936,'峰值'],[941,'新矿'],[946,'转晴']].map(([s,t])=>`<button data-storm="${s}">${s} ${t}</button>`).join('')}</div>
 <small>${tc(f)}　·　日内尘流随时间连续变化</small></div>`
}
