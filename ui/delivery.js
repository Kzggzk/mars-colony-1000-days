// Adjacent posted days. Nothing after the requested sol is read or simulated.
import {simulate} from '../engine/index.js';

function requireValue(ok,message){
  if(!ok)throw Error('Delivery study: '+message);
}
function near(a,b,label){
  requireValue(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=1e-7,label);
}
function validThrough(state,sol){
  if(!Array.isArray(state?.days)||!Number.isSafeInteger(sol)||sol<1||sol>state.days.length||sol>1000)
    throw RangeError('Sol outside supplied daily ledger');
  requireValue([.93,.90].includes(state.recovery),'expected the 93% baseline or the 90% trial');
}
const sameList=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
function readDay(s,sol){
  const d=s.days[sol-1], {water:w,energy:e,oxygen:o,food:f}=d.ledger;
  const q=d.powerLoads, r=s.recovery;
  requireValue(d.sol===sol,'discontinuous day index');
  const live=kind=>d.active.filter(id=>id[0]===kind&&!d.offline.includes(id)).length;
  const residents=20*d.population, greenhouseKg=1.5*live('G');
  const netDemandKg=residents*(1-r)+greenhouseKg;
  const cropGap=greenhouseKg-d.waterGreenhouseUsed;
  const netShortfallKg=cropGap+(w.shortfall-cropGap)*(1-r);
  const storageChangeKg=w.close-w.open;
  const check=(a,b,k)=>near(a,b,'Sol '+sol+' '+k);
  requireValue(w.open>=0&&w.close>=0&&w.close<=w.cap&&w.shortfall>=0&&
               w.produced>=0&&w.produced<=d.waterCapacity&&cropGap>=0,'invalid water quantity');
  check(w.demand,residents+greenhouseKg,'gross need');
  check(w.used,d.waterResidentUsed+d.waterGreenhouseUsed,'water use');
  check(w.shortfall,w.demand-w.used,'unserved gross');
  check(w.recycled,d.waterResidentUsed*r,'actual recovery');
  check(w.cap,800+400*d.active.filter(k=>k[0]==='I').length,'tank size');
  check(d.waterCapacity,32*live('I'),'mining capacity');
  check(w.produced,Math.min(d.waterCapacity,netDemandKg+w.cap-w.open),'mining dispatch');
  check(w.produced,netDemandKg-netShortfallKg+storageChangeKg,'water balance');
  check(d.margins.water,d.waterCapacity-netDemandKg,'water margin');
  check(o.produced,o.demand-o.shortfall+o.close-o.open+o.spill,'oxygen balance');
  check(q.residents,(33+13*d.dust)*d.population,'residents load');
  check(q.standby,d.moduleCount*6,'standby');
  check(q.greenhouse,120*live('G'),'greenhouse load');
  check(q.oxygen,12*o.produced,'oxygen load');
  check(q.water,2.2*w.produced,'mining load');
  check(e.demand,q.residents+q.standby+q.greenhouse+q.oxygen+q.water,'power balance');
  check(e.close,e.open+e.produced-e.used-e.spill,'battery');
  check(f.close,f.open+f.delivered+f.produced-f.used,'food');
  check(w.open,sol>1?s.days[sol-2].ledger.water.close:450,'opening water');
  return {
    sol,population:d.population,beds:d.beds,freeBeds:d.beds-d.population,modules:d.moduleCount,
    commissioned:[...d.commissioned],offline:[...d.offline],mature:d.mature,dust:d.dust,
    grossKg:w.demand,usedKg:w.used,recycledKg:w.recycled,greenhouseKg,netDemandKg,
    minedKg:w.produced,capacityKg:d.waterCapacity,marginKg:d.margins.water,
    unusedCapacityKg:d.waterCapacity-w.produced,openingKg:w.open,closingKg:w.close,tankKg:w.cap,
    storageChangeKg,shortfallKg:w.shortfall,netShortfallKg,
    cumulativeShortfallKg:d.cumulativeShortfall.water,fullySupplied:d.feasible,
    oxygenKg:o.produced,oxygenNeedKg:o.demand,oxygenOpenKg:o.open,oxygenCloseKg:o.close,oxygenCapKg:o.cap,
    foodKg:f.delivered,harvestKg:f.produced,foodDemandKg:f.demand,foodClosingKg:f.close,
    residentsKWh:q.residents,oxygenKWh:q.oxygen,waterKWh:q.water,greenhouseKWh:q.greenhouse,
    standbyKWh:q.standby,demandKWh:e.demand,generatedKWh:e.produced,batteryKWh:e.close,
    unusedKWh:e.spill,powerShortfallKWh:e.shortfall
  };
}
function difference(a,b){
  return Object.fromEntries(Object.keys(b)
    .filter(k=>k!=='sol'&&typeof b[k]==='number').map(k=>[k,b[k]-a[k]]));
}

// Separate warning logic is also useful for inspecting a pair of ledger rows
// with overlapping changes. These flags never assign a causal share to E##.
export function deliveryFlags(before,today){
  const pair=[before,today];
  return {
    commissioned:[...today.commissioned],
    equipmentChanged:today.commissioned.length>0||!sameList(before.offline,today.offline),
    matureChanged:before.mature!==today.mature,dustChanged:before.dust!==today.dust,
    tankUnfilled:pair.some(x=>x.openingKg<x.tankKg||x.closingKg<x.tankKg),
    oxygenTankUnfilled:pair.some(x=>x.oxygenOpenKg<x.oxygenCapKg||x.oxygenCloseKg<x.oxygenCapKg),
    mineAtLimit:today.minedKg===today.capacityKg,
    earlierWaterShortfall:before.cumulativeShortfallKg>0,
    waterShortfall:today.shortfallKg>0,powerShortfall:today.powerShortfallKWh>0
  };
}
function windowAt(s,t,through){
  const before=readDay(s,t-1),today=readDay(s,t);
  const next=t<through?readDay(s,t+1):null;
  const delta=difference(before,today);
  // Δ mining = Δ net requirement + Δ daily stock change − Δ net shortage.
  const sources={
    peopleKWh:33*delta.population,
    heatingKWh:13*(today.population*today.dust-before.population*before.dust),
    oxygenUseKWh:12*delta.oxygenNeedKg,
    oxygenDispatchKWh:12*(delta.oxygenKg-delta.oxygenNeedKg),
    waterNetNeedKWh:2.2*delta.netDemandKg,
    waterStorageKWh:2.2*delta.storageChangeKg,
    waterShortfallKWh:2.2*(before.netShortfallKg-today.netShortfallKg),
    standbyKWh:delta.standbyKWh,greenhouseKWh:delta.greenhouseKWh
  };
  near(Object.values(sources).reduce((sum,value)=>sum+value,0),delta.demandKWh,'adjacent power changes');
  return {before,today,delta,sources,flags:deliveryFlags(before,today),next,
          nextDelta:next?difference(today,next):null};
}

/** Shipments already posted by sol. Only a shipment on sol is selected. */
export function deliveryStudy(state,sol=state?.days?.length){
  validThrough(state,sol);
  const events=state.events.filter(e=>e.kind==='supply'&&e.start<=sol);
  const rows=[], result={throughSol:sol,rows,selected:null};
  if(!events.length){
    requireValue(!state.days.slice(0,sol).some(d=>d.ledger.food.delivered>0),'missing delivery');
    return result;
  }
  const other=simulate(sol,state.recovery===.93 ? .90 : .93);
  const base=state.recovery===.93?state:other,trial=base===state?other:state;
  requireValue(base.seed===trial.seed,'unexpected scenario');
  const reference=other.events.filter(e=>e.kind==='supply');
  requireValue(reference.length===events.length,'shipment count');
  let total=0;
  for(let i=0;i<events.length;i++){
    const e=events[i],t=e.start,ref=reference[i];
    requireValue(t>=2&&t===ref.start&&e.end===t&&e.people===ref.people&&e.food===ref.food&&
                 e.id===ref.id&&sameList(e.targets,ref.targets),'manifest differs');
    const d=state.days[t-1], crew=state.crew.filter(c=>c.sol===t&&c.event===e.id);
    requireValue(d.eventIds.includes(e.id)&&d.active.includes(e.targets[0])&&e.people===crew.length&&
                 sameList(d.arrivals,crew.map(c=>c.id))&&sameList(d.arrivals,other.days[t-1].arrivals),
                 'crew or pad differs');
    const base93=windowAt(base,t,sol),comparison90=windowAt(trial,t,sol);
    for(const series of [base93,comparison90]){
      requireValue(series.today.foodKg===e.food&&series.delta.population===e.people,'shipment posted incorrectly');
    }
    for(const key of ['before','today','next']){
      const a=base93[key],b=comparison90[key];
      if(!a)continue;
      for(const k of ['population','beds','modules','mature','dust','grossKg','capacityKg','tankKg',
                      'foodKg','harvestKg','foodDemandKg','oxygenKg','generatedKWh'])
        near(a[k],b[k],'fixed inputs differ '+k);
      requireValue(sameList(a.commissioned,b.commissioned)&&sameList(a.offline,b.offline),'equipment differs');
    }
    const item={id:e.id,sol:t,pad:e.targets[0],people:e.people,foodKg:e.food,
                arrivals:[...d.arrivals],base93,comparison90};
    rows.push(item);
    total+=e.food;
    if(t===sol)result.selected=item;
  }
  requireValue(total===state.days.slice(0,sol).reduce((s,d)=>s+d.ledger.food.delivered,0),'delivery total');
  return result;
}

const format=new Intl.NumberFormat('en-US',{maximumFractionDigits:3});
const num=x=>format.format(x);
const signed=x=>Math.abs(x)<.0005?'±0':(x>0?'+':'')+num(x);
const line=(k,v)=>'<div class="row"><span>'+k+'</span><b>'+v+'</b></div>';

/** Current-sol card for the events or pad panel. The action handlers live in app.js. */
export function deliveryCard(state,day){
  const sol=typeof day==='object'?day?.sol:day;
  validThrough(state,sol);
  if(!state.events.some(e=>e.kind==='supply'&&e.start===sol))return '';
  const item=deliveryStudy(state,sol).selected;
  const data=(path,key,withDelta=false)=>{
    const {today,delta}=item[path],v=today[key],change=delta[key];
    return '<span data-source="'+path+'" data-field="'+key+'" data-value="'+v+'" data-change="'+change+
           '" title="前日 '+num(item[path].before[key])+'，变化 '+signed(change)+'">'+num(v)+
           (withDelta?' ('+signed(change)+')':'')+'</span>';
  };
  const group=(name,label)=>'<div class="group"><b>'+name+'</b><small>'+label+'</small></div>';
  const w=(src,title)=>{
    const f=item[src].flags;
    const v=(k,d=false)=>data(src,k,d);
    const flags=[];
    if(f.commissioned.length)flags.push('同日投运 '+f.commissioned.join('、'));
    else if(f.equipmentChanged)flags.push('在线设备变化');
    if(f.matureChanged)flags.push('成熟温室数量有变');
    if(f.dustChanged)flags.push('尘扰改变热控负载');
    if(f.oxygenTankUnfilled)flags.push('氧仓未满，制氧负载受补库影响');
    if(f.tankUnfilled)flags.push('相邻两日水仓未始终满仓，实采受库存影响');
    if(f.mineAtLimit)flags.push('采水已达上限');
    if(f.waterShortfall)flags.push('当天供水不足');
    if(f.earlierWaterShortfall)flags.push('此前已有欠水，不能视为全期足供');
    if(f.powerShortfall)flags.push('电力欠供，试验不可行');
    return group(title,'水 · kg')+
      line('毛需水',v('grossKg',true))+
      line('实际用水',v('usedKg',true))+
      line('实际回收',v('recycledKg',true))+
      line('净补水需求',v('netDemandKg',true))+
      line('实际采水',v('minedKg',true))+
      line('产能减净需',v('marginKg',true))+
      line('开仓 → 收仓',v('openingKg')+' → '+v('closingKg'))+
      line('毛缺 / 净缺',v('shortfallKg')+' / '+v('netShortfallKg'))+
      (flags.length?'<p>'+flags.join('。')+'。</p>':'')+
      (src==='comparison90'?line('总用电 · kWh',v('demandKWh',true)):'');
  };
  const b=(k,d=false)=>data('base93',k,d);
  return '<div class="instruments" id="deliveryCard" data-delivery="'+item.id+'" data-sol="'+sol+'">'+
    group(item.id+' · 入住日账','Sol '+(sol-1)+' → '+sol)+
    line('抵达 / 干粮',item.people+' 人 / '+b('foodKg')+' kg')+
    line('在站 / 床位',b('population')+' / '+b('beds')+'　余 '+b('freeBeds'))+
    '<p>括号内是较前日的变化。设备、天气和补库也会改变用量。</p>'+
    w('base93','93% 基准')+group('基准用电','kWh / sol')+
    [['居民与热控','residentsKWh'],['制氧','oxygenKWh'],['采水','waterKWh'],
     ['温室','greenhouseKWh'],['模块待机','standbyKWh'],['总用电','demandKWh']]
      .map(([label,key])=>line(label,b(key,true))).join('')+
    w('comparison90','90% 对照')+
    '<div class="gridlink"><button data-id="'+item.pad+'">'+item.pad+' 接驳</button>'+
    '<button data-loop="water">水账</button><button data-loop="energy">电账</button>'+
    '<button data-reclaim="90">试 90% 回收</button></div></div>';
}
