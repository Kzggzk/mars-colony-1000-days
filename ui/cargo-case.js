// One historical cargo omission, with the crew and the observed harvest retained.
// If baseline stocks are lossless and uncapped, subtract the omitted mass once.
// The cumulative unmet amount is the positive part of the worst running deficit.
import {frameOf} from '../film/timeline.js';
import {storesDay} from './stores.js';

const ARRIVAL=872, KG=6100;
const check=(condition,message)=>{if(!condition)throw Error('Cargo case: '+message);};

/** Single accounting identity. Inputs and returns are kg. No recovery control. */
export function cargoBalance(actualClosingKg,previousUnservedKg){
  if(!Number.isFinite(actualClosingKg)||actualClosingKg<0||
     !Number.isFinite(previousUnservedKg)||previousUnservedKg<0||previousUnservedKg>KG)
    throw RangeError('Invalid closing stock or previous shortage');
  const signedBalanceKg=actualClosingKg-KG;
  // Subtract the larger operand from KG first to preserve an adjacent value
  // on either side of a zero closing stock, including a tiny prior shortage.
  const available=actualClosingKg>=previousUnservedKg
    ? signedBalanceKg+previousUnservedKg
    : actualClosingKg-(KG-previousUnservedKg);
  if(available<0){
    return {signedBalanceKg,todayUnservedKg:-available,
      cumulativeUnservedKg:-signedBalanceKg,physicalClosingKg:0};
  }
  return {signedBalanceKg,todayUnservedKg:0,cumulativeUnservedKg:previousUnservedKg,
    physicalClosingKg:available};
}

/** The selected day is inclusive. No allocation decisions after that day are read. */
export function cargoCaseDay(state,d){
  const sol=typeof d==='object'?d?.sol:d;
  if(!Number.isSafeInteger(sol)||sol<1||sol>1000||!Array.isArray(state?.days)||sol>state.days.length)
    throw RangeError('Sol outside the sealed ledger');
  // Verify every earlier balance, delivery, harvest and consumption from the calendar.
  const verified=storesDay(state,sol);
  const active=sol>=ARRIVAL;
  const actualClosingKg=state.days[sol-1].ledger.food.close;
  const base={sol,active,actualClosingKg,removedKg:active?KG:0,firstMissSol:null,
    firstMissKg:0,daysWithUnservedDemand:0,restoredSol:null,todayUnservedKg:0,
    cumulativeUnservedKg:0,signedBalanceKg:actualClosingKg,physicalClosingKg:actualClosingKg,jumps:[]};
  check(Math.abs(verified.closingKg-actualClosingKg)<=1e-7,'stock verification failed');
  if(!active)return base;
  const receipt=state.events.find(e=>e.start===ARRIVAL&&e.kind==='supply');
  check(receipt?.id==='E16'&&receipt.food===KG&&receipt.people===16,'unexpected E16 manifest');
  const jumps=[ARRIVAL];
  let unserved=0,physical=state.days[ARRIVAL-2].ledger.food.close;
  for(let t=ARRIVAL;t<=sol;t++){
    const f=state.days[t-1].ledger.food;
    check(f.cap===null&&f.open>=0&&f.close>=0&&f.produced>=0&&f.demand>=0,
          'uncapped nonnegative dry-food account required at '+t);
    const point=cargoBalance(f.close,unserved);
    const goods=physical+(t===ARRIVAL?0:f.delivered)+f.produced;
    check(Math.abs(goods-f.demand+point.todayUnservedKg-point.physicalClosingKg)<=1e-7&&
      point.todayUnservedKg<=f.demand+1e-7&&
      Math.abs(point.cumulativeUnservedKg-unserved-point.todayUnservedKg)<=1e-7,
      'daily omission balance at '+t);
    if(point.todayUnservedKg>0){
      if(base.firstMissSol===null){
        base.firstMissSol=t;
        base.firstMissKg=point.todayUnservedKg;
        if(t>ARRIVAL+1)jumps.push(t-1);
        if(t!==ARRIVAL)jumps.push(t);
      }
      base.daysWithUnservedDemand++;
    }else if(base.firstMissSol!==null&&base.restoredSol===null){
      base.restoredSol=t;
      if(jumps.at(-1)!==t-1)jumps.push(t-1);
      jumps.push(t);
    }
    unserved=point.cumulativeUnservedKg;
    physical=point.physicalClosingKg;
    if(t===sol)Object.assign(base,point);
  }
  base.jumps=jumps;
  return base;
}

const format=new Intl.NumberFormat('en-US',{maximumFractionDigits:3});
const kg=n=>(n!==0&&Math.abs(n)<.0005?(n<0?'−':'')+'&lt;0.001':format.format(n))+' kg';
const row=(name,value)=>'<div class="row"><span>'+name+'</span><b>'+value+'</b></div>';
const group=(name,sub)=>'<div class="group"><b>'+name+'</b><small>'+sub+'</small></div>';

/** Insert inside the dry-food details. Only historical frame navigation is emitted. */
export function cargoCaseCard(state,d){
  const x=cargoCaseDay(state,d);
  const html=['<div class="instruments" id="cargoCaseCard" data-cargo-case="'+x.sol+'">',
    group('期末有余，途中够吃吗？','固定复算 · Sol '+x.sol),
    row('原账日末',kg(x.actualClosingKg))];
  if(!x.active)return html.join('')+'<p>对照批次尚未抵达。只看截至当日已有的记录。</p></div>';
  html.push('<p>只撤第 872 日 E16 的 6,100 kg 干粮。16 人照常入住，逐日沿用实收、需求和其余到货。此处不改水回收率。</p>',
    row('首次不足',x.firstMissSol===null?'截至本日无':('Sol '+x.firstMissSol+' · '+kg(x.firstMissKg))),
    row('今天未供',kg(x.todayUnservedKg)),
    row('累计未供 · '+x.daysWithUnservedDemand+' 日',kg(x.cumulativeUnservedKg)),
    row('按实供扣库后的余粮',kg(x.physicalClosingKg)),
    row('若每餐照供的账面差额',kg(x.signedBalanceKg)));
  if(x.restoredSol!==null){
    html.push('<p>第 '+x.restoredSol+' 日恢复当日供给，未补旧缺。'+
      (x.signedBalanceKg>=0?'总量够，但晚到货物无法补回先前的餐次。':'截至本日总量仍有缺口。')+
      '实仓 = 账面差额 + 累计未供。</p>');
  }else if(x.firstMissSol!==null){
    html.push('<p>供不够就记入欠供。账面负差反映少掉的餐食，实仓最低为零。</p>');
  }else{
    html.push('<p>目前仍能按日供满。一次货量要与到货后每一天的库存比较。</p>');
  }
  html.push('<p>假定到货先于用餐，仓容无限且无损耗。保持原有收成和人口，不检验营养、保质期、应急储备或后续任务。</p>',
    group('回看对照日期','点击定位'));
  for(const t of x.jumps){
    const title=t===ARRIVAL?'撤货日':t===x.firstMissSol?'首次不足':t===x.restoredSol?'恢复供给':
      t===x.firstMissSol-1?'不足前日':'复供前日';
    html.push('<div class="row"><span>'+title+'</span><button class="gridlink" data-cargo-jump="'+t+
      '" data-scope="'+frameOf(t)+'">Sol '+t+'</button></div>');
  }
  return html.join('')+'</div>';
}
