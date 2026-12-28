// A closing balance divided by fixed net use. No simulation or invented dates.
// 0.62 kg × 88775.244 / 86400 = 637044575 billionths of a kg per resident-sol.
import {frameOf} from '../film/timeline.js';

const UNIT=1000000000n, RATION=637044575n;
const keys=['observed','zeroHarvest','clearSky'];
const label={observed:'当日收成',zeroHarvest:'零收成',clearSky:'无尘收成'};
function check(ok,where){if(!ok)throw Error('Food coverage: '+where);}
function gcd(a,b){while(b){const t=a%b;a=b;b=t;}return a;}
function lcm(a,b){return a/gcd(a,b)*b;}
function decimal(value){
  if(!Number.isFinite(value)||value<0)throw RangeError('Expected a finite, nonnegative mass or ratio');
  const [mantissa,exp='0']=String(value).split('e');
  const [whole,tail='']=mantissa.split('.');
  const power=Number(exp)-tail.length, sig=BigInt(whole+tail);
  return [sig*10n**BigInt(Math.max(power,0)),10n**BigInt(Math.max(-power,0))];
}
const ratio=(a,b)=>Number(a)/Number(b);
function divide(stock,demand,harvest,scale){
  const net=demand-harvest;
  const out={harvestKgPerSol:ratio(harvest,scale),netKgPerSol:ratio(net,scale),
    status:net>0n?'finite':net===0n?'balanced':'surplus',equivalentSols:null,
    wholeSols:null,remainderKg:null,additionalKgForOneMoreWholeSol:null};
  if(net>0n){
    const full=stock/net, remain=stock%net;
    check(full<=BigInt(Number.MAX_SAFE_INTEGER),'whole-day count outside display range');
    out.equivalentSols=ratio(stock,net);
    out.wholeSols=Number(full);
    out.remainderKg=ratio(remain,scale);
    out.additionalKgForOneMoreWholeSol=ratio(net-remain,scale);
  }
  return out;
}

/** Exact decimal arithmetic for an isolated stock / (demand − harvest) check. */
export function staticCoverage(stockKg,demandKg,harvestKg){
  const inputs=[stockKg,demandKg,harvestKg].map(decimal);
  const scale=inputs.reduce((a,[,b])=>lcm(a,b),1n);
  return divide(...inputs.map(([a,b])=>a*(scale/b)),scale);
}
function date(state,d){
  const t=typeof d==='object'?d?.sol:d;
  if(!Number.isSafeInteger(t)||t<1||!Array.isArray(state?.days)||t>state.days.length||t>1000)
    throw RangeError('Sol outside the sealed ledger');
  return t;
}
function review(state,through,includeHistory){
  const supplies=new Map(), storms=[];
  let factor=1n;
  // Exact common denominator for dust attenuation on the observed prefix.
  for(const e of state.events){
    if(e.start>through)continue;
    if(e.kind==='supply'){
      check(!supplies.has(e.start)&&/^E\d+$/.test(e.id)&&Number.isSafeInteger(e.food)&&e.food>=0,'delivery manifest');
      supplies.set(e.start,e);
    }else if(e.kind==='storm'){
      const [num,den]=decimal(e.peakDust);
      const left=e.peak-e.start+1, right=e.end-e.peak+1;
      check(num<=den&&left>=1&&right>=1,'storm profile');
      for(const side of [left,right])factor=lcm(factor,100n*den*BigInt(side));
      storms.push({start:e.start,peak:e.peak,end:e.end,num,den,left,right});
    }
  }
  const scale=UNIT*factor, ration=RATION*factor;
  const shipments=[];
  let stock=650n*scale, highestObservedDust=null, today;
  for(let t=1;t<=through;t++){
    const d=state.days[t-1],f=d.ledger.food, event=supplies.get(t);
    check(d.sol===t&&Number.isSafeInteger(d.population)&&d.population>=0&&
          Number.isSafeInteger(d.mature)&&d.mature>=0,'day or count at '+t);
    const cargo=event?.food??0;
    check(f.delivered===cargo&&f.shortfall===0&&f.loss===0&&f.spill===0&&f.recycled===0,
          'unaccounted food flow at '+t);
    const demand=BigInt(d.population)*ration, clear=2n*BigInt(d.mature)*ration;
    let harvest=clear, dust=0;
    for(const e of storms){
      if(t<e.start||t>e.end)continue;
      check(dust===0,'overlapping storms');
      const rising=t<=e.peak;
      const num=e.num*BigInt(rising?t-e.start+1:e.end-t+1);
      const den=e.den*BigInt(rising?e.left:e.right);
      dust=ratio(num,den);
      harvest-=clear*45n*num/(100n*den);
    }
    const opening=stock;
    stock+=BigInt(cargo)*scale+harvest-demand;
    check(stock>=0n&&Math.abs(d.dust-dust)<=1e-10&&Math.abs(f.open-ratio(opening,scale))<=1e-7&&
          Math.abs(f.close-ratio(stock,scale))<=1e-7&&Math.abs(f.produced-ratio(harvest,scale))<=1e-7&&
          Math.abs(f.demand-ratio(demand,scale))<=1e-7&&Math.abs(f.used-f.demand)<=1e-7,
          'daily balance at '+t);
    const peak=includeHistory&&dust>0&&clear>harvest&&dust>(highestObservedDust?.dust??0);
    if(t!==through&&!(includeHistory&&event)&&!peak)continue;
    const point={sol:t,eventId:event?.id??null,pad:event?.targets[0]??null,deliveryKg:cargo,
      population:d.population,matureGreenhouses:d.mature,dust,closingKg:ratio(stock,scale),
      demandKgPerSol:ratio(demand,scale),observed:divide(stock,demand,harvest,scale),
      zeroHarvest:divide(stock,demand,0n,scale),clearSky:divide(stock,demand,clear,scale)};
    if(t===through)today=point;
    if(event&&includeHistory)shipments.push(point);
    if(peak)highestObservedDust=point;
  }
  return {throughSol:through,today,shipments,highestObservedDust};
}

/** One observed closing snapshot. d may be the day number or its ledger row. */
export function storesDay(state,d=state?.days?.length){return review(state,date(state,d),false).today;}
/** All deliveries to date, plus the strongest observed dust that reduced a harvest. */
export function storesHistory(state,d=state?.days?.length){return review(state,date(state,d),true);}

const formatter=new Intl.NumberFormat('en-US',{maximumFractionDigits:3});
const number=v=>formatter.format(v);
const count=x=>x.status==='finite'?x.wholeSols+' 日':x.status==='balanced'?'供需持平':'当日产量有余';
const row=(name,value)=>'<div class="row"><span>'+name+'</span><b>'+value+'</b></div>';
const group=(name,sub)=>'<div class="group"><b>'+name+'</b><small>'+sub+'</small></div>';
const triple=x=>keys.map(k=>x[k].wholeSols??'—').join(' / ');

/** Embeddable offline card. Navigation is delegated to the panel's data-scope handler. */
export function storesCard(state,d){
  const h=storesHistory(state,d),x=h.today,z=x.observed,storm=h.highestObservedDust;
  const lines=['<div class="instruments" id="storesCard" data-sol="'+x.sol+'" data-stock="'+x.closingKg+'">',
    group('干粮能折合几日？','Sol '+x.sol+' · 日末'),
    row('现存干粮',number(x.closingKg)+' kg'),
    row(x.population+' 人总需',number(x.demandKgPerSol)+' kg/sol'),
    row(x.matureGreenhouses+' 座成熟温室',number(z.harvestKgPerSol)+' kg/sol'),
    '<p>日末库存 ÷（当日需求 − 指定收成），只取完整日数。固定人数，不再计入到货。仅作静态折算，不预测耗尽日期。</p>',
    group('三种收成假设','净耗 kg/sol · 整日')];
  for(const k of keys){
    const a=x[k];
    lines.push('<div class="row" data-case="'+k+'" data-status="'+a.status+'" data-whole="'+
      (a.wholeSols??'')+'" data-net="'+a.netKgPerSol+'"><span>'+label[k]+'</span><b>'+
      number(a.netKgPerSol)+'　'+count(a)+'</b></div>');
  }
  lines.push('<p>无尘一栏只去掉当日遮光，沿用当日正在收获的温室。</p>');
  if(keys.some(k=>x[k].status!=='finite'))lines.push('<p>净耗为零或负时，不折算有限日数。</p>');
  if(z.status==='finite'){
    const missing=z.additionalKgForOneMoreWholeSol;
    lines.push('<p data-extra-kg="'+missing+'">按当日收成，再折合 1 个整日还需 '+
      (missing<.001?'不到 0.001':'约 '+number(missing))+' kg。</p>');
  }
  if(storm){
    lines.push('<div class="gridlink"><button data-store-storm="'+storm.sol+'" data-scope="'+frameOf(storm.sol)+
      '">看尘扰 · Sol '+storm.sol+'</button></div>',
      '<p>第 '+storm.sol+' 日按当日收成折合 '+count(storm.observed)+'，同日若无尘则为 '+count(storm.clearSky)+'。</p>');
  }
  lines.push(group('回看补给日',h.shipments.length+' 批'));
  if(h.shipments.length){
    lines.push('<p>点选到货日。右侧整日数依次为当日收成 / 零收成 / 无尘收成。</p>');
    for(const batch of h.shipments.slice().reverse()){
      lines.push('<button class="flightRow" data-store-event="'+batch.eventId+'" data-scope="'+frameOf(batch.sol)+
        '" aria-label="查看 '+batch.eventId+' 第 '+batch.sol+' 日，整日数 '+triple(batch)+'"><b>'+batch.eventId+
        '</b><span>Sol '+batch.sol+'</span><span>'+number(batch.deliveryKg)+' kg</span><span>'+triple(batch)+'</span></button>');
    }
  }else lines.push('<p>截至本日尚无干粮到货。</p>');
  lines.push('</div>');
  return lines.join('');
}
