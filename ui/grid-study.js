/**
 * Read-only energy study of a closed state. No engine, DOM, files or clock.
 * All feasibility decisions use integer energy units. Only displayed kWh are
 * projected to Number. The two input schedules have identical solar/weather
 * rules but their recorded production loads can differ.
 */
const check = (ok, message) => {
  if (!ok) throw new Error('Grid study: ' + message);
};
const gcd = (a,b) => {
  while (b) [a,b] = [b,a%b];
  return a || 1n;
};
const lcm = (a,b) => a/gcd(a,b)*b;
const min = (a,b) => a<b ? a : b;
const max = (a,b) => a>b ? a : b;
const ratio = (a,b) => {
  if (Number.isSafeInteger(Number(a)) && Number.isSafeInteger(Number(b)))
    return Number(a)/Number(b);
  return Number(String(a * 10n**48n / b)+'e-48');
};
const near = (actual, projected, t, field) => check(Number.isFinite(actual) &&
  Math.abs(actual-projected)<=1e-5, 'Sol '+t+' inconsistent '+field);

function inputs(state) {
  const length=state.days.length;
  check(length>=1 && length<=1000,'invalid prefix');
  const events=state.events.filter(e=>e.start<=length);
  const storms=events.filter(e=>e.kind==='storm');
  const faults=events.filter(e=>e.kind==='fault' && e.targets.some(id=>id[0]==='P'));
  // Oxygen energy is an exact multiple of 1e-8 kWh: each user's daily
  // 0.8528177375 kg requires 10.23381285 kWh. The 90% and 93% workloads'
  // water production is an exact multiple of 0.1 kg. Include the triangular
  // dust denominators as well, so no storm-day fraction is rounded away.
  let U=100000000n;
  for(const e of storms) {
    check(e.start<=e.peak && e.peak<=e.end,'invalid storm');
    U=lcm(U,1000n*BigInt(e.peak-e.start+1));
    U=lcm(U,1000n*BigInt(e.end-e.peak+1));
  }
  const kWh=x=>ratio(x,U);
  const workload=(kg,cost)=>BigInt(Math.round(kg*cost*1e8))*(U/100000000n);
  let opening=1200n*U;
  const days=state.days.map((d,i)=>{
    const t=i+1, energy=d.ledger.energy;
    check(d.sol===t && !energy.shortfall,'invalid day or unmet electricity at '+t);
    const installed=d.active.filter(k=>k[0]==='P');
    const offline=d.offline.filter(k=>k[0]==='P');
    const expected=faults.filter(e=>e.start<=t && t<=e.end).flatMap(e=>e.targets.filter(k=>k[0]==='P'));
    check(expected.length===offline.length && expected.every(k=>offline.includes(k) && installed.includes(k)),
      'Sol '+t+' inconsistent power outage');
    const on=installed.length-offline.length;
    const greenhouses=d.active.filter(k=>k[0]==='G' && !d.offline.includes(k)).length;
    let dust=0n;
    for(const e of storms) if(e.start<=t && t<=e.end) {
      check(dust===0n,'overlapping storms');
      const magnitude=BigInt(Math.round(100*e.peakDust));
      const a=BigInt(t-e.start+1), b=BigInt(e.peak-e.start+1);
      const c=BigInt(e.end-t+1), z=BigInt(e.end-e.peak+1);
      dust=magnitude*min(U*a/b,U*c/z)/100n;
    }
    near(d.dust,kWh(dust),t,'dust');
    const solar=1144n*(U-dust)/10n;
    const base=848296776n*U/1000000n;
    const unit=base+solar;
    const generated=unit*BigInt(on);
    const load=(33n*U+13n*dust)*BigInt(d.population)
      +BigInt(6*d.active.length+120*greenhouses)*U
      +workload(d.ledger.oxygen.produced,12)+workload(d.ledger.water.produced,2.2);
    const cap=1200n*BigInt(installed.length+1)*U;
    const draw=load-generated;
    const remaining=opening-draw;
    check(remaining>=0n,'Sol '+t+' recorded production unsupported');
    const close=min(cap,remaining), spill=remaining-close;
    const fields={open:opening,produced:generated,demand:load,used:load,cap,close,spill,
                  loss:0n,delivered:0n,recycled:0n,shortfall:0n};
    for(const [key,amount] of Object.entries(fields)) near(energy[key],kWh(amount),t,key);
    near(d.solar,kWh(solar*BigInt(on)),t,'solar');
    near(d.basePower,kWh(base*BigInt(on)),t,'basePower');
    const result={sol:t,installed,offline,on,unit,generated,load,opening,cap,close,spill,draw};
    opening=close;
    return result;
  });
  return {days,kWh,faults};
}

function storageBounds(days,kWh) {
  // For a fixed end date and a given opening cap, the smallest preceding
  // cumulative draw dominates every later candidate with a higher draw.
  // This covers all intervals in O(days * distinct storage capacities).
  const groups=new Map();
  let sum=0n, initial=0n, high=null, low=null, largest=null, smallest=null;
  let relative={num:0n,den:1n,range:null};
  let intervalsChecked=0;
  for(const d of days) {
    const limit=d.sol===1?d.opening:days[d.sol-2].cap;
    if(!groups.has(limit) || sum<groups.get(limit).prior)
      groups.set(limit,{prior:sum,start:d.sol});
    sum+=d.draw;
    initial=max(initial,sum);
    intervalsChecked+=d.sol;
    let dayBound=d.cap;
    for(const [cap,{prior,start}] of groups) {
      const delta=sum-prior, slack=cap-delta;
      if(!high || delta>high.value || (delta===high.value && d.sol===high.end && start<high.start))
        high={value:delta,start,end:d.sol};
      if(!low || slack<low.value || (slack===low.value && d.sol===low.end && start<low.start))
        low={value:slack,start,end:d.sol};
      const cmp=delta*relative.den-relative.num*cap;
      if(cmp>0n || (cmp===0n && relative.range && relative.range[1]===d.sol && start<relative.range[0]))
        relative={num:delta,den:cap,range:[start,d.sol]};
      dayBound=min(dayBound,slack);
    }
    check(dayBound===d.close,'Sol '+d.sol+' failed interval proof');
    if(!largest || d.draw>largest.draw) largest=d;
    if(!smallest || d.close<smallest.close) smallest=d;
  }
  const divisor=gcd(relative.num,relative.den);
  return {intervalsChecked,allMet:low.value>=0n,maximumCumulativeDeficitKWh:kWh(high.value),
    minimumFullConstantBatteryKWh:kWh(high.value),maximumDeficitStartSol:high.start,
    maximumDeficitEndSol:high.end,minimumInitialEnergyKWh:kWh(initial),
    minimumIntervalReserveKWh:kWh(low.value),minimumReserveInterval:[low.start,low.end],
    lowestClosingEnergyKWh:kWh(smallest.close),lowestClosingSol:smallest.sol,
    peakOneDayDeficitKWh:kWh(largest.draw),peakOneDayDeficitSol:largest.sol,
    minimumProportionalStorageFraction:String(relative.num/divisor)+'/'+String(relative.den/divisor),
    minimumProportionalStoragePercent:ratio(100n*relative.num,relative.den),
    proportionalStorageBindingInterval:relative.range};
}

function dailyLimits(days,kWh) {
  // An extra outage is overlaid on the observed path. After it ends the
  // original outage, if still active, resumes. Preserve all suffix demand.
  const n=days.length, after=Array(n+1).fill(0n);
  for(let i=n-1;i>=0;i--) after[i]=max(0n,days[i].draw+after[i+1]);
  return days.map((d,i)=>{
    const spare=d.opening-d.draw;
    const protectedSpare=spare-after[i+1];
    check(protectedSpare>=0n,'insufficient future energy');
    let stock=d.opening, span=0;
    for(let j=i;j<n;j++){
      stock-=days[j].load;
      if(stock<after[j+1])break;
      span++;
    }
    const censored=i+span===n;
    return {sol:d.sol,online:d.on,openingKWh:kWh(d.opening),generatedKWh:kWh(d.generated),
      demandKWh:kWh(d.load),closingKWh:kWh(d.close),capKWh:kWh(d.cap),spillKWh:kWh(d.spill),
      netDrawKWh:kWh(d.draw),requiredAfterTodayKWh:kWh(after[i+1]),
      maxAdditionalOneSolLossKWh:kWh(min(protectedSpare,d.generated)),
      extraUnitsOffForTodayOnly:Math.min(d.on,Number(spare/d.unit)),
      extraUnitsOffWithoutLaterShortfall:Math.min(d.on,Number(protectedSpare/d.unit)),
      fullBlackoutVerifiedSols:span,fullBlackoutCensored:censored,maxFullBlackoutSols:censored?null:span};
  });
}

function outage(event,days,kWh) {
  // Replace this event in its entirety, varying the number and duration
  // of disconnected channels. Never change any demand or battery rating.
  const n=days.length, begin=event.start-1, end=Math.min(event.end,n);
  const observed=end-begin, covered=n-begin;
  const targets=event.targets.filter(k=>k[0]==='P');
  const pool=[...targets,...days[begin].installed.filter(k=>!targets.includes(k))];
  const opening=days[begin].opening;
  const period=days.slice(begin,end);
  const low=period.reduce((a,b)=>a.close<=b.close?a:b);
  const post=days.slice(end);
  const restored=post.find(d=>targets.every(k=>!d.offline.includes(k)));
  function trial(count,length) {
    let battery=opening, least=battery;
    for(let i=begin;i<n;i++) {
      const d=days[i];
      // There is a single power fault in the approved equipment schedule.
      // The original disconnection is removed before inserting the trial.
      let on=d.on+(i<end ? targets.length : 0);
      if(i<begin+length) {
        for(let j=0;j<count;j++) if(i<end || !d.offline.includes(pool[j])) on--;
      }
      const remaining=battery+BigInt(on)*d.unit-d.load;
      if(remaining<0n)return {full:false,firstShortfallSol:d.sol,firstUnservedKWh:kWh(-remaining)};
      battery=min(remaining,d.cap);
      least=min(least,battery);
      if(count===targets.length && length===observed) check(battery===d.close,'fault replay mismatch');
    }
    return {full:true,firstShortfallSol:null,firstUnservedKWh:0,minimumSinceOpeningKWh:kWh(least)};
  }
  const durationLimits=pool.map((_,i)=>{
    const count=i+1;
    let a=0,b=covered;
    while(a<b) {
      const middle=Math.ceil((a+b)/2);
      if(trial(count,middle).full)a=middle;
      else b=middle-1;
    }
    const censored=a===covered;
    const longer=censored?null:trial(count,a+1);
    check(trial(count,a).full && (!longer || !longer.full),'fault limit failed');
    return {offCount:count,targets:pool.slice(0,count),verifiedSols:a,maxDurationSols:censored?null:a,
      lastSafeSol:a?begin+a:null,delayCensored:censored,firstFailureOneSolLonger:longer,
      atObservedDuration:trial(count,observed)};
  });
  return {id:event.id,start:event.start,through:end,targets,observedDurationSols:observed,
    restoredSol:restored?.sol??null,minimumSol:low.sol,minimumKWh:kWh(low.close),openingKWh:kWh(opening),
    peakDrawdownKWh:kWh(opening-low.close),generationUnavailableKWh:kWh(
      period.reduce((s,d)=>s+BigInt(targets.length)*d.unit,0n)),
    firstReturnToPriorStockSol:post.find(d=>d.close>=opening)?.sol??null,
    firstFullSol:post.find(d=>d.close===d.cap)?.sol??null,
    maximumConcurrentOutagesForObservedDuration:Math.max(0,...durationLimits
      .filter(x=>x.atObservedDuration.full).map(x=>x.offCount)),durationLimits};
}

export function gridStudy(state) {
  const {days,kWh,faults}=inputs(state);
  return {throughSol:days.length,recovery:state.recovery,
          allResourcesSupplied:state.days.at(-1).feasible,
          daily:dailyLimits(days,kWh),storage:storageBounds(days,kWh),
          faults:faults.map(e=>outage(e,days,kWh))};
}
