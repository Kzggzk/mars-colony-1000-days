// Read-only accounting for a sealed prefix. Production ages start at zero.
// A "no G" dispatch resets to that day's real opening tank on every sol.
// Its sum over sols is a sum of local effects, not an alternate tank history.
const RATION=.62*88775.244/86400;
const names=['foodKg','clearFoodKg','lossKg','waterKg','lightingKWh','standbyKWh',
  'directKWh','extraMiningKg','extraMiningKWh','stockDrawKg','residentNetDisplacedKg','totalKWh'];
const empty=()=>Object.fromEntries(names.map(k=>[k,0]));
function add(to,x){for(const k of names)to[k]+=x[k];}
function check(t,ok,label){if(!ok)throw Error('Sol '+t+' inconsistent '+label);}

function compute(state,through,saveEach){
  if(!Array.isArray(state?.days)||!Number.isSafeInteger(through)||through<1||through>state.days.length)
    throw RangeError('Requested sol outside this ledger');
  const r=state.recovery;
  check(1,Number.isFinite(r)&&r>=0&&r<=1,'recovery');
  const starts=new Map();
  for(const m of state.modules){
    if(m.sol>through||m.type!=='G')continue;
    check(m.sol,Number.isSafeInteger(m.sol)&&m.sol>=1&&/^G\d{2}$/.test(m.id),'G manifest');
    if(!starts.has(m.sol))starts.set(m.sol,[]);
    starts.get(m.sol).push(m.id);
  }
  const events=state.events.filter(e=>e.start<=through);
  const rows=[], history=[], total=empty();
  let prior=450, priorFood=650, maxAbsError=0, produced=0, water=0, heat=0, standby=0;
  for(let t=1;t<=through;t++){
    const d=state.days[t-1], {water:w,energy:e,food:f}=d.ledger;
    const match=(actual,expected,name)=>{
      const err=Math.abs(actual-expected);
      check(t,Number.isFinite(actual)&&err<=1e-7,name);
      maxAbsError=Math.max(maxAbsError,err);
    };
    check(t,d.sol===t&&Number.isFinite(d.dust)&&d.dust>=0&&d.dust<=1,'date or dust');
    let dust=0, receipt=0;
    for(const ev of events){
      if(ev.start>t||ev.end<t)continue;
      if(ev.kind==='supply'&&ev.start===t)receipt+=ev.food;
      if(ev.kind==='storm'){
        check(t,dust===0,'overlapping storms');
        dust=ev.peakDust*Math.min((t-ev.start+1)/(ev.peak-ev.start+1),(ev.end-t+1)/(ev.end-ev.peak+1));
      }
    }
    match(d.dust,dust,'storm');
    const newIds=starts.get(t)??[];
    check(t,d.commissioned.filter(id=>id[0]==='G').join()===newIds.join(),'G commissioning');
    for(const id of newIds){
      check(t,!rows.some(x=>x.id===id),'duplicate G');
      rows.push({id,commissionedSol:t,firstHarvestSol:null,cumulative:empty()});
    }
    const installed=rows.length;
    check(t,d.active.filter(id=>id[0]==='G').join()===rows.map(x=>x.id).join(),'G inventory');
    check(t,d.moduleCount===d.active.length,'module count');
    let online=0, mature=0;
    for(const row of rows){
      row.ageSols=t-row.commissionedSol;
      row.online=!d.offline.includes(row.id);
      row.mature=row.online&&row.ageSols>=35;
      if(row.online)online++;
      if(row.mature){
        mature++;
        if(row.firstHarvestSol===null)row.firstHarvestSol=t;
      }
    }
    check(t,mature===d.mature,'maturity');
    check(t,e.shortfall===0,'electricity unavailable for attribution');
    const gross=20*d.population, need=gross*(1-r), topup=online*1.5;
    const mines=d.active.filter(id=>id[0]==='I');
    match(w.open,prior,'water opening');
    match(w.cap,800+400*mines.length,'water cap');
    match(d.waterCapacity,32*mines.filter(id=>!d.offline.includes(id)).length,'mining capacity');
    const target=w.cap-w.open+need;
    const mine=g=>Math.min(d.waterCapacity,target+1.5*g);
    const full=mine(online), noG=mine(0);
    check(t,w.open+full>=topup,'unassigned greenhouse water shortage');
    match(w.produced,full,'water production');
    match(w.demand,gross+topup,'water demand');
    match(d.waterGreenhouseUsed,topup,'greenhouse water');
    match(w.recycled,r*d.waterResidentUsed,'water recycled');
    match(w.used,d.waterResidentUsed+topup,'water used');
    match(w.shortfall,gross-d.waterResidentUsed,'water shortage');
    const primary=(supply,crop)=>Math.min(need,w.open+supply-crop);
    const noGResidential=primary(noG,0),actual=primary(full,topup);
    match((1-r)*d.waterResidentUsed,actual,'net residential use');
    match(w.close,w.open+full-topup-actual,'water balance');
    prior=w.close;
    // Split the top-up between extra production, storage and displaced net use.
    // Evaluate the dispatch response directly to avoid subtracting two large
    // near-equal stocks. Removing ONE unit has a distinct, non-additive effect.
    const extra=Math.min(topup,Math.max(0,d.waterCapacity-target));
    const stock=Math.min(topup-extra,w.open+noG-noGResidential);
    const displaced=topup-extra-stock;
    const one=online?Math.min(1.5,Math.max(0,d.waterCapacity-target-1.5*(online-1))):0;
    match(extra,full-noG,'mining response');
    match(displaced,noGResidential-actual,'net residential displacement');
    match(stock,w.open+noG-noGResidential-w.close,'storage response');
    check(t,stock>=0&&displaced>=0,'negative attribution');
    const today=empty();
    for(const row of rows){
      const share=row.online?1/online:0;
      const clearFoodKg=row.mature?2*RATION:0, lossKg=clearFoodKg*.45*dust;
      const lightingKWh=row.online?120:0, directKWh=lightingKWh+6;
      const extraMiningKg=extra*share, extraMiningKWh=extraMiningKg*2.2;
      const singleMiningDeltaKg=row.online?one:0;
      row.today={foodKg:clearFoodKg-lossKg,clearFoodKg,lossKg,waterKg:row.online?1.5:0,
        lightingKWh,standbyKWh:6,directKWh,extraMiningKg,extraMiningKWh,
        stockDrawKg:stock*share,residentNetDisplacedKg:displaced*share,
        totalKWh:directKWh+extraMiningKWh,singleMiningDeltaKg,
        singleMiningDeltaKWh:singleMiningDeltaKg*2.2,singlePowerDeltaKWh:directKWh+singleMiningDeltaKg*2.2};
      add(row.cumulative,row.today);
      add(today,row.today);
    }
    add(total,today);
    match(today.foodKg,f.produced,'food produced');
    match(f.open,priorFood,'food opening');
    match(f.delivered,receipt,'food delivery');
    match(f.used,RATION*d.population,'food used');
    priorFood+=today.foodKg+receipt-RATION*d.population;
    match(f.close,priorFood,'food balance');
    match(today.lightingKWh,d.powerLoads.greenhouse,'greenhouse load');
    match(today.standbyKWh,d.powerLoads.standby-6*(d.moduleCount-installed),'standby');
    match(d.powerLoads.water,2.2*full,'mining power');
    match(d.powerLoads.residents,(33+13*dust)*d.population,'resident power');
    match(today.waterKg,today.extraMiningKg+today.stockDrawKg+today.residentNetDisplacedKg,'water split');
    match(e.demand,d.powerLoads.residents+d.powerLoads.oxygen+6*(d.moduleCount-installed)+
        2.2*noG+today.totalKWh,'electricity split');
    produced+=f.produced;
    water+=d.waterGreenhouseUsed;
    heat+=d.powerLoads.greenhouse;
    standby+=d.powerLoads.standby-6*(d.moduleCount-installed);
    match(total.foodKg,produced,'cumulative food');
    match(total.waterKg,water,'cumulative greenhouse water');
    match(total.directKWh,heat+standby,'cumulative direct power');
    if(saveEach||t===through){
      const checks={ok:true,daysChecked:t,maxAbsError,ledgerFoodKg:f.produced,ledgerWaterKg:d.waterGreenhouseUsed,
        ledgerLightingKWh:d.powerLoads.greenhouse,cumulativeFoodKg:produced,cumulativeWaterKg:water,
        cumulativeDirectKWh:heat+standby,miningKg:w.produced,miningWithoutGreenhousesKg:noG};
      const result={sol:t,recovery:r,installed,online,mature,
        rows:rows.map(x=>({...x,cumulative:{...x.cumulative}})),today,cumulative:{...total},checks};
      if(!saveEach)return result;
      history.push(result);
    }
  }
  return history;
}

/** One snapshot with no observation later than sol, including first harvest. */
export function cropReport(state,sol=state?.days?.length){return compute(state,sol,false);}
/** For a chart or many lookups, compute all snapshots in a single pass. */
export function cropSeries(state,sol=state?.days?.length){return compute(state,sol,true);}
