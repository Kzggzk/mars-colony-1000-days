import {cropCard,foodPanel,lockCard} from './facility.js'
import {outageView} from './electrical.js'
import {cargoCaseCard} from './cargo-case.js'
import {stormCard} from './weather.js'
import {storesCard} from './stores.js'
import {padReadout} from './pad.js'
import {waterFrontier,missingPrimary} from './margin.js'
import {layout} from '../scene/layout.js'
import {frameOf,tc} from '../film/timeline.js'
import state from '../data/state.json'

export const icons=(n)=>`<svg class="ico" aria-hidden="true"><use href="#i-${n}"/></svg>`
export const num=(v,n=1)=>Number(v).toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n})
const signed=(v,n=1)=>Math.abs(v)<.5*10**-n?'±0':(v>0?'+':'−')+num(Math.abs(v),n)
export const resources={
 oxygen:['氧气','kg','oxygen','#a9d8ef','O','制氧站从大气中的二氧化碳取氧，受设备上限与剩余仓容约束。'],
 water:['水','kg','dot','#7ddcc4','I','冰矿补充净损耗。居民用水计入回收，温室只计入冷凝之后的补水。'],
 food:['干粮','kg','food','#e8cc8d','GD','每座温室从投运后第 35 个火星日开始供粮。预置干粮从近火轨道分批运来。'],
 energy:['储电','kWh','energy','#ff966e','P','光伏和遥置电源共同供电。余额先充电，储满后的剩余电量单列。']
}
const roles={
 T:['首批 4 人居住。原点设在帐篷中心。','OIPGD','H'],H:['每舱提供 12 个常住床位。','OIPGD','B'],
 O:['在大气端分离氧气，每台以 1 kg/h 为上限。','P','TH'],
 I:['从预设浅冰层取水，单站上限 32 kg/sol。','P','THG'],
 G:['种床按有效面积 100 m² 计，满 35 sol 进入滚动收获。','PI','TH'],
 P:['配电、散热、阵列与蓄电。远端基荷电源在模型边界外。','','IOGTHBLD'],
 D:['接驳船运入干粮和成员。入账取决于落地日，货箱按批次示意。','P','TH'],
 B:['假设熔岩管已完成勘察和加固。这里仅作应急庇护，不增加常住床位。','P','TH'],
 L:['保留实验设备与气闸。只核算模块待机功率，研究成果不计作四环产量。','P','']
}
export const kinds={expansion:['扩建','#a7decf'],supply:['接驳','#f2d49e'],fault:['故障','#ff825c'],storm:['尘暴','#d8b8f2']}
export const moduleById=Object.fromEntries(state.modules.map(x=>[x.id,x]))
export const crewById=Object.fromEntries(state.crew.map(x=>[x.id,x]))
export const eventById=Object.fromEntries(state.events.map(x=>[x.id,x]))
const axes=Object.keys(resources),n=state.days.length
const front=waterFrontier(state.days)
const rateLabel=x=>num(x,Math.abs(x*10-Math.round(x*10))<1e-8?1:3)
function threshold(d,trial){
 const b=front[d.sol-1],all=front.at(-1)
 const gross=trial.days.at(-1).cumulativeShortfall.water
 const net=trial.days.reduce((s,x)=>s+missingPrimary(x,trial.recovery),0)
 const lower=all.low,upper=all.high
 return `<section class="marginRead" id="marginRead">
 <div class="group"><b>第 1–${n} 日 · 水量下限</b><strong>${num(all.percent,5)}%</strong></div>
 <p>约束最紧的是第 ${all.from}–${all.to} 日。点击相邻两档重算全期。</p>
 ${lower>=80&&upper<=99?`<div class="bracket"><button data-edge="low" data-rate="${num(lower,3)}">下沿　${num(lower,3)}%</button><button data-edge="high" data-rate="${num(upper,3)}">上沿　${num(upper,3)}%</button></div>`:''}
 <div class="gap${gross>1e-8?' lost':''}">${gross>1e-8?'全期未供 '+num(gross,gross>=1?2:4)+' kg，需净补 '+num(net,net>=1?2:4)+' kg':'全期用水需求已满足'}</div>
 <details><summary>到当前日的下限约 ${num(b.percent,5)}%</summary>
 <p>逐一核对截至第 ${d.sol} 日的 ${num(b.intervals,0)} 个连续区间。最紧的区间为第 ${b.from}–${b.to} 日。</p><p>可用水最多 ${num(b.start/2,1)} kg，加上最多可采 ${num(b.mine/2,1)} kg，扣除温室补水 ${num(b.garden/2,1)} kg。居民总用水 ${num(b.gross/2,1)} kg，差额需回收。</p>
 <p>临界分数 ${b.ratio}。前项为需回收量，后项为居民总用量，已约分。水量下限不含电力约束。各档仍按全系统逐日重算。</p></details></section>`
}
const chips=(list,key='id')=>list.length?`<div class="gridlink">${list.map(x=>`<button class="key" data-${key}="${x}">${x}</button>`).join('')}</div>`:'<p>当前尚无投运对象</p>'
const row=(k,v,cls='')=>`<div class="row ${cls}"><span>${k}</span><b>${v}</b></div>`
const go=(sol,title)=>sol<=n?`<button class="ghost" data-day="${sol}">${title}</button>`:''
const showDay=(k,d)=>k==='energy'?num(d,1):num(d,2)
const available=(d,types)=>d.active.filter(id=>types.includes(id[0]))
const ledgerButtons=ks=>`<div class="gridlink">${ks.map(k=>`<button data-loop="${k}">${resources[k][0]}日账 ${icons('right')}</button>`).join('')}</div>`
const loopKeys={T:axes,H:axes,G:['food','water','energy'],I:['water','energy'],P:['energy'],O:['oxygen','energy'],B:['energy'],D:['food','energy'],L:['energy']}
const residentsByHome=Object.groupBy?Object.groupBy(state.crew,p=>p.home):state.crew.reduce((a,p)=>((a[p.home]??=[]).push(p),a),{})
const stockSeries=Object.fromEntries(axes.map(k=>[k,state.days.map(d=>d.ledger[k].close)]))
function plot(arr,i,color,big=false,ref=null){
 const a=big?0:Math.max(0,i-59),last=big?arr.length-1:i,len=Math.max(last-a,1)
 const slice=arr.slice(a,last+1),values=ref?slice.concat(ref.slice(a,last+1)):slice
 let lo=Math.min(...values),hi=Math.max(...values)
 if(hi-lo<.00001){lo=hi-Math.max(.1,hi*.05);hi=hi+(hi-lo)}
 const w=big?280:110,h=big?64:31,step=big?1:1
 const x=k=>+(3+(w-6)*(k-a)/len).toFixed(2),y=v=>+(h-4-(h-8)*(v-lo)/(hi-lo)).toFixed(2)
 function line(series,tint,op){
   const pts=[]
   for(let k=a;k<=last;k+=step)pts.push(x(k)+','+y(series[k]))
   if(a===last)pts.push((w-3)+','+y(series[a]))
   return `<path d="M${pts.join('L')}" stroke="${tint}" stroke-width="1.55" fill="none" stroke-linecap="round" opacity="${op}" vector-effect="non-scaling-stroke"/>`
 }
 const mx=a===last?w-3:x(i)
 return `<svg role="img" aria-label="第 ${a+1} 至 ${last+1} 日库存趋势" class="plot ${big?'big':''}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">
 <path d="M3 ${h-3}H${w-3}" stroke="#839396" opacity=".19" stroke-dasharray="2 3"/>
 ${big?`<path d="M${mx} 0V${h}" stroke="#ffffff75" stroke-width="1"/>`:''}${ref?line(ref,'#ccd1dc',.75):''}${line(arr,color,1)}
 <circle cx="${mx}" cy="${y(arr[i])}" r="2.65" fill="${color}"/></svg>`
}
function daily(d,key){
 const [label,unit,,color,inputs,why]=resources[key],r=d.ledger[key]
 const fields=[['期初','open'],['＋ 运入','delivered'],['＋ 本地产出','produced'],['＋ 回收','recycled'],['− 实际供应','used'],['− 损耗','loss'],['− 超容弃置','spill'],['期末','close'],['需求','demand'],['未满足','shortfall']]
 const more={
  oxygen:[['在线产能上限',num(d.oxygenCapacity,3)+' kg'],['制氧耗电',num(d.powerLoads.oxygen,3)+' kWh']],
  water:[['在线产能上限',num(d.waterCapacity)+' kg'],['居民实用',num(d.waterResidentUsed)+' kg'],['温室补水',num(d.waterGreenhouseUsed)+' kg'],['取冰耗电',num(d.powerLoads.water,2)+' kWh']],
  food:[['成熟温室',d.mature+' 座'],['本地产出 / 需求',num(100*r.produced/r.demand)+'%']],
  energy:[['光伏',num(d.solar,2)],['基荷',num(d.basePower,2)],['人员与热控',num(d.powerLoads.residents,2)],['模块待机',num(d.powerLoads.standby,2)],['种植',num(d.powerLoads.greenhouse,2)],['制氧',num(d.powerLoads.oxygen,2)],['取冰',num(d.powerLoads.water,2)]]
 }[key]
 return `<button class="btnBack" data-tab="life">${icons('left')} 返回四环</button><div class="group"><h2>${label}日账</h2><small>Sol ${d.sol} · ${unit}</small></div>
 <div class="fig spaced">${num(r.close,3)}<small>${unit}</small></div>${plot(stockSeries[key],d.sol-1,color,true)}
 ${key==='energy'&&state.days.length>=638?'<div class="gridlink"><button data-grid="636">看电池最低点 · E13</button></div>':''}
 <p>全期库存，竖线指向当前日。${why}</p><h3>日末结算</h3>${fields.map(([t,k])=>row(t,num(r[k],4),k==='close'?'total':'')).join('')}
 ${row('库容',r.cap===null?'随船配给':num(r.cap,1))}<h3>生产条件</h3>${more.map(([k,v])=>row(k,v)).join('')}
 ${key==='food'?foodPanel(d)+storesCard(state,d)+cargoCaseCard(state,d):''}
 <h3>上游设施</h3>${chips(available(d,inputs))}${key==='water'?'<button class="link" data-tab="test">试改废水回收率</button>':''}
 <div class="hint">收支按未舍入值求和。逐日明细可从这里导出。</div>
 <button class="ghost" data-act="csv">${icons('download')} 导出所有日账</button>`
}
function life(d){
 const next=state.events.find(e=>e.start>d.sol),live=eventById[d.eventIds[0]]
 const hint=live?live.description:next?`下一件事　Sol ${next.start} · ${next.title}`:`期末仍有 ${d.beds-d.population} 张常住空床。库存可支撑多久取决于以后的供给与需求。`
 return `<div class="group"><h2>生命保障</h2><small class="green">●　${d.feasible?'全量供应':'存在缺口'}</small></div>
 <p class="lead">日末库存 · 较期初变动 · 近 60 日趋势</p><div class="metrics">${axes.map(k=>{
  const r=d.ledger[k],[title,unit,icon,color]=resources[k],delta=r.close-r.open
  return `<button class="metric" data-loop="${k}" aria-label="查看${title}日账" style="--tint:${color}">
  <div class="metricHead">${icons(icon)}${title}<span class="delta ${delta>0?'green':''}">${signed(delta,2)}</span>${icons('right')}</div>
  <div class="amounts"><span><strong>${showDay(k,r.close)}</strong><small>${unit}</small></span>${plot(stockSeries[k],d.sol-1,color)}</div></button>`
 }).join('')}</div>
 <div class="hint">${hint}</div>
 <div class="gridlink quick">${live?`<button data-event="${live.id}">回放 ${live.id}</button>`:next?`<button data-event="${next.id}">前往 ${next.id} ${icons('right')}</button>`:''}
 ${n===1000?'<button data-final="3264">看 8 站联调</button>':''}
 <button data-day="${d.sol===n?1:n}">${d.sol===n?'回到首日':'查看第 '+n+' 日'}</button></div>`
}
function events(d,current){
 return `<div class="group"><h2>重大事件</h2><small>${state.events.length} 次</small></div>
 <p class="lead">点选以定位起始帧。下方时间轴的菱形与这里同步。</p>
 ${state.events.map(e=>{
   const on=d.sol>=e.start&&d.sol<=e.end,focus=current===e.id,kind=kinds[e.kind]
   return `<button class="event ${on?'active':''}" data-event="${e.id}" style="--tint:${kind[1]}">
   <time>${e.id}</time><span><b>${e.title}</b><small>Sol ${e.start}${e.end!==e.start?'–'+e.end:''}　·　${kind[0]}　·　${e.targets.join(' ')}</small></span></button>${focus?`<div class="eventInfo"><p>${e.description}</p><div class="gridlink"><button data-replay="${e.id}">${icons('play')} 回放</button>${e.id==='E13'?'<button data-grid="631">看四屏</button>':''}${e.id==='E17'?'<button data-storm="936">峰值四屏</button>':''}${e.id==='E18'?'<button data-arrive="3125">末批放行</button>':''}${e.peak>e.start?`<button data-day="${e.peak}">峰值日</button>`:''}${e.id==='E01'&&n>=75?'<button data-firstcrop>看首收</button>':''}${e.targets.map(x=>`<button data-id="${x}">查 ${x}</button>`).join('')}</div></div>`:''}`
 }).join('')}`
}
function object(d,id,member,frame){
 const m=moduleById[id],p=layout[id],r=roles[m.type],people=residentsByHome[id]?.filter(v=>v.sol<=d.sol)??[]
 const off=d.offline.includes(id),from=eventById[member?.event]
 const hours=state.events.filter(e=>e.start<=d.sol&&e.targets.includes(id)).map(e=>e.id)
 const nd=d.sol-m.sol
 const detail={G:nd<35?'试种中 · 还需 '+(35-nd)+' sol':'已进入滚动收获',I:off?'停机 · 0 kg/sol':'产能 32 kg/sol',O:off?'停机 · 0 kg/sol':'产能 24.660 kg/sol',P:off?'汇流隔离 · 储电可用':'基荷与光伏在线',H:people.length+' / 12 床',T:people.length+' / 4 床',D:'接驳 '+hours.filter(i=>eventById[i].kind==='supply').length+' 批'}[m.type]
 return `<div class="eyebrow">${id}　/　SOL ${m.sol} → ${d.sol}</div><div class="group"><h2>${m.name}</h2><small class="${off?'bad':'green'}">●　${off?'离线':'已投运'}</small></div>
 <p class="lead">${r[0]}</p>
 ${member?`<div class="em"><strong>${member.id}</strong><p>Sol ${member.sol} · ${from?from.id+' 经 '+from.targets[0]+' 到达':'首批成员'}<br>分配至 ${member.home} ${from&&member.sol===d.sol?'· 当前随船':''}</p><div class="gridlink">${go(member.sol,'看抵达日')}<button data-mode="pov">本人视角</button>${from?`<button data-cabin="${member.id}">随船着陆</button>`:''}</div></div>`:''}
 ${detail?row('状态',detail):''}${row('东 / 北',num(p.x,1)+' / '+num(-p.z||0,1)+' m')}
 <div class="gridlink"><button data-mode="inspection">定位</button><button data-mode="section">剖视</button><button data-day="${m.sol}">投运日</button></div>
 ${m.type==='D'&&!member?padReadout(d,id,frame):''}
 ${id==='P10'?stormCard(d,frame):''}
 ${m.type==='P'?outageView(d,frame):''}
 ${id==='I06'?waterBoard(d):''}
 ${id==='L06'?`<div id="labWater" class="instruments"><div class="group"><b>水样室</b><small>H₂O</small></div>
 ${row('样品位','2 柜 × 12 位')}${row('全站当日实采',num(d.ledger.water.produced,1)+' kg')}
 <p>样品柜演示水样留存。模型没有检测水质，也没有给出饮用安全结论。</p>
 <div class="gridlink"><button data-scope="${frameOf(889)}">看样品柜</button><button data-id="I06">查全站水表</button></div></div>`:''}
 ${id==='T01'?lockCard(d,frame):m.type==='G'?cropCard(d,id):''}
 ${ledgerButtons(loopKeys[m.type])}
 ${hours.length?'<h3>相关事件</h3>'+chips(hours,'event'):''}
 ${people.length?'<h3>常住名册</h3>'+chips(people.map(p=>p.id)):''}
 ${m.type==='D'&&d.arrivals.length&&d.eventIds.some(e=>eventById[e].targets.includes(id))?'<h3>本批到达</h3><p class="lead">选择成员后可随船看着陆。舱内标牌为整批干粮质量，坡板上展示其中一车。</p>'+chips(d.arrivals):''}
 ${[['上游',r[1]],['下游',r[2]]].map(([k,t])=>t?' <h3>'+k+' · 系统关联</h3>'+chips(available(d,t)):'').join('')}
 <p class="lead">按共享母线和集中仓储关联，单站间没有虚构的独占管路。</p>
 <details><summary>全站编号 · ${d.moduleCount}</summary>${chips(d.active)}</details>`
}
function waterBoard(d){
 const w=d.ledger.water,ice=d.active.filter(id=>id.startsWith('I')&&!d.offline.includes(id))
 return `<div class="instruments" id="waterBoard">
 <div class="group"><b>供水总表 · GRID</b><small>kg / sol</small></div>
 ${row('净需 · NET',num(w.demand-w.recycled,1))}
 ${row('实采 · MINE',num(w.produced,1))}
 ${row('产能 · MAX',num(d.waterCapacity,1))}
 ${row('欠供 · GAP',num(w.shortfall,1))}
 <p>这里显示 ${ice.length} 座在役冰矿的合计。单井上限 32 kg/sol。净需取毛需求减去实际回收，欠供按尚未满足的用水量计。</p>
 <div class="gridlink"><button data-mode="macro">对照表盘</button><button data-reclaim="90">并排试 90%</button></div></div>`
}
const runningTotals=new WeakMap()
function cumulative(data,sol){
 if(!runningTotals.has(data)){
  let ice=0,load=0
  runningTotals.set(data,data.days.map(x=>({ice:ice+=x.ledger.water.produced,load:load+=x.powerLoads.water})))
 }
 return runningTotals.get(data)[sol-1]
}
function test(d,b,rate){
 const other=b.days[d.sol-1],first=b.days.find(i=>!i.feasible),A=cumulative(state,d.sol),B=cumulative(b,d.sol)
 const f=(k,g,v)=>`<div class="tableline"><span>${k}</span><b>${num(g,1)}</b><b>${num(v,1)}</b></div>`
 return `<div class="group"><h2>水回收率试验</h2><small>种子 ${state.seed}</small></div>
 <p class="lead">只改居民废水回收率，沿用同一套设施、天气、到货与人数，从首日重算。</p>
 <div class="group spaced"><span>基准 93%</span><b class="green" id="rateValue">试验 ${rateLabel(rate)}%</b></div>
 <input id="rate" type="range" min="80" max="99" step=".001" value="${rate}" aria-label="试验回收率百分比">
 <div class="group"><small>80%</small><small>99%</small></div>
 <div id="rateResults">${threshold(d,b)}<div class="tableline"><span>Sol ${d.sol}</span><span>基准 A</span><span class="green">试验 B</span></div>
 ${[['取冰 kg',x=>x.ledger.water.produced],['回收 kg',x=>x.ledger.water.recycled],['存水 kg',x=>x.ledger.water.close],['取冰电 kWh',x=>x.powerLoads.water],['储电 kWh',x=>x.ledger.energy.close],['水欠供 kg',x=>x.ledger.water.shortfall],['累欠水 kg',x=>x.cumulativeShortfall.water],['累欠电 kWh',x=>x.cumulativeShortfall.energy]].map(([k,fn])=>f(k,fn(d),fn(other))).join('')}
 <div class="instruments" id="waterNet"><div class="group"><b>净补水</b><small>kg / sol</small></div>
 ${f('计划净需',d.ledger.water.demand-20*d.population*.93,other.ledger.water.demand-20*other.population*b.recovery)}
 ${f('表上 NET',d.ledger.water.demand-d.ledger.water.recycled,other.ledger.water.demand-other.ledger.water.recycled)}
 ${f('净缺口',missingPrimary(d,.93),missingPrimary(other,b.recovery))}
 <p>计划净需按用水全部满足计算。欠供时回收量也会下降，表上 NET 按实际回收扣减。GAP 是未供应的毛用水量，净缺口只计应补的新水。</p></div>
 <div class="effect"><p>截至第 ${d.sol} 日，试验相比基准</p>
 ${row('累计采冰',signed(B.ice-A.ice,2)+' kg')}
 ${row('累计取冰耗电',signed(B.load-A.load,2)+' kWh')}
 <p>“累欠水”为未满足的总用水需求，与净补水缺口不同。</p></div>
 <h3>全期水库存 · kg</h3>${plot(b.days.map(q=>q.ledger.water.close),d.sol-1,'#7addc3',true,stockSeries.water)}
 <p>灰线为基准，绿线为试验，重合时只见绿线。</p><div class="hint">${first?'试验组在 Sol '+first.sol+' 首次欠供。此后只追踪缺口，不代表可生存。':'在本时段的日级假设下没有欠供。瞬时功率和夜间负载未求解。'}</div>
 <div class="gridlink">${first?`<button data-day="${first.sol}">首个缺口</button>`:''}<button data-day="${n}">看期末</button><button data-rate="90">90%</button><button data-rate="93">同基准</button>${d.active.includes('I06')?'<button data-reclaim="'+rate+'">对照实体总表</button>':''}</div>
 <button class="ghost" data-act="variant">${icons('download')} 导出试验日账</button></div>`
}
export function panelContent({day,tab,loop,id,member,runningEvent,variant,rate,frame}){
 if(tab==='life')return loop?daily(day,loop):life(day)
 if(tab==='events')return events(day,runningEvent)
 if(tab==='object')return object(day,id,member,frame)
 return test(day,variant,rate)
}
export function splits(day,variant,rate){
 return [day,variant.days[day.sol-1]].map((d,i)=>`<div class="split" style="left:${i*50}%"><span>${i?'B · 回收 '+rateLabel(rate)+'%':'A · 回收 93%'}</span><b class="${d.feasible?'':'bad'}">取冰 ${num(d.ledger.water.produced)} kg<br>存水 ${num(d.ledger.water.close)} kg<br>${d.feasible?'取冰用电 '+num(d.powerLoads.water)+' kWh':'累欠水 '+num(d.cumulativeShortfall.water)+' kg'}</b></div>`).join('')
}
export function lookup(query,current){
 const q=query.trim().toUpperCase(),numeric=/^(?:SOL\s*)?(\d+)$/.exec(q),d=Number(numeric?.[1])
 const matches=[]
 function hit(k,v,t,detail){matches.push(`<button data-${k}="${v}"><b>${t}</b> <small>${detail}</small></button>`)}
 if(d>=1&&d<=n)hit('day',d,'Sol '+d,tc(frameOf(d)))
 if(!q){
  hit('day',n,'Sol '+n,'期末总览')
  if(n>=151)hit('id','B01','B01','熔岩管庇护所')
  if(n>=355)hit('event','E07','E07','第一次尘暴')
  hit('id','C001','C001','首批成员')
 }else{
  const rows=[...state.modules,...state.crew,...state.events]
  rows.filter(x=>(x.id+' '+(x.title||x.name||x.home||'')).toUpperCase().includes(q)).sort((a,b)=>(a.id===q?-1:0)-(b.id===q?-1:0)).slice(0,24).forEach(x=>{
    const sol=x.sol??x.start
    hit(x.title?'event':'id',x.id,x.id,(x.title||x.name||'常住 '+x.home)+' · '+(sol>current?'跳至 ':'')+'Sol '+sol)
  })
 }
 return matches.join('')||'<p>无匹配。试试 T01、C001、E01 或日数。</p>'
}
