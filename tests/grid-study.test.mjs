import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gridStudy} from '../ui/grid-study.js';

const load=path=>JSON.parse(readFileSync(path,'utf8'));
const state=load(new URL('../data/state.json',import.meta.url));
const end=state.days.length;
const through=t=>({...state,days:state.days.slice(0,t),events:state.events.filter(e=>e.start<=t)});
const close=(a,b)=>assert.ok(Number.isFinite(a) && Math.abs(a-b)<1e-7,a+' versus '+b);
const report=gridStudy(state);

test('grid study | all daily values reconcile with the observed baseline without editing it',()=>{
  assert.equal(report.throughSol,end);
  assert.equal(report.daily.length,end);
  assert.equal(report.recovery,.93);
  assert.equal(report.allResourcesSupplied,true);
  assert.equal(report.storage.allMet,true);
  assert.equal(report.storage.intervalsChecked,end*(end+1)/2);
  const keys={open:'openingKWh',produced:'generatedKWh',demand:'demandKWh',close:'closingKWh',
              spill:'spillKWh',cap:'capKWh'};
  let largest=-Infinity, minimum=Infinity;
  for(let i=0;i<end;i++){
    const actual=state.days[i], row=report.daily[i], e=actual.ledger.energy;
    assert.equal(row.sol,i+1);
    for(const [src,dst] of Object.entries(keys)) close(row[dst],e[src]);
    close(row.netDrawKWh,e.demand-e.produced);
    assert.equal(row.online,actual.active.filter(id=>id[0]==='P' && !actual.offline.includes(id)).length);
    assert.ok(row.extraUnitsOffWithoutLaterShortfall<=row.extraUnitsOffForTodayOnly);
    assert.ok(row.extraUnitsOffForTodayOnly<=row.online);
    assert.ok(row.requiredAfterTodayKWh<=row.closingKWh+1e-7);
    // Different proof from the module's per-capacity prefix compression.
    let gap=0;
    for(let j=i;j>=0;j--){
      const d=state.days[j].ledger.energy;
      gap+=d.demand-d.produced;
      largest=Math.max(largest,gap);
      minimum=Math.min(minimum,(j===0?1200:state.days[j-1].ledger.energy.cap)-gap);
    }
  }
  close(report.storage.maximumCumulativeDeficitKWh,largest);
  close(report.storage.minimumIntervalReserveKWh,minimum);
  assert.deepEqual(state,load(new URL('../data/state.json',import.meta.url)));
});

test('grid study | no forecasts, no shared mutable outputs, no silent balance repair',()=>{
  for(const t of [1,3,4,100,250,348,355,365,366,500,600,630,631,635,636,637,638,639,642,643,644,700,end]){
    if(t>end)continue;
    const input=through(t), result=gridStudy(input);
    assert.equal(result.daily.length,t);
    assert.equal(result.throughSol,t);
    assert.ok(result.daily.at(-1).fullBlackoutVerifiedSols<=1);
    for(const event of result.faults){
      assert.ok(event.start<=t && event.through<=t);
      for(const key of ['restoredSol','minimumSol','firstFullSol','firstReturnToPriorStockSol'])
        assert.ok(event[key]===null || event[key]<=t);
      for(const trial of event.durationLimits){
        assert.ok(trial.lastSafeSol===null || trial.lastSafeSol<=t);
        if(trial.delayCensored){
          assert.equal(trial.maxDurationSols,null);
          assert.equal(trial.firstFailureOneSolLonger,null);
          assert.equal(trial.lastSafeSol,t);
        }else{
          assert.equal(trial.verifiedSols,trial.maxDurationSols);
          assert.ok(trial.firstFailureOneSolLonger.firstShortfallSol<=t);
          assert.ok(trial.firstFailureOneSolLonger.firstUnservedKWh>0);
        }
      }
    }
    const before=JSON.stringify(input);
    result.daily.at(-1).closingKWh=-1;
    if(result.faults.length) result.faults[0].targets.splice(0);
    assert.equal(JSON.stringify(input),before);
    assert.ok(gridStudy(input).daily.at(-1).closingKWh>=0);
  }
  const corrupted=structuredClone(through(Math.min(4,end)));
  corrupted.days.at(-1).ledger.energy.close+=1;
  assert.throws(()=>gridStudy(corrupted),/inconsistent close/);
});

if(end>=644)test('grid study | E13: distinct outage, recharge, and longer-duration failure dates',()=>{
  const event=g=>g.faults.find(e=>e.id==='E13');
  const three=g=>event(g).durationLimits.find(d=>d.offCount===3);
  const four=g=>event(g).durationLimits.find(d=>d.offCount===4);
  assert.equal(event(gridStudy(through(630))),undefined);
  assert.equal(event(gridStudy(through(636))).restoredSol,null);
  assert.equal(event(gridStudy(through(637))).firstFullSol,null);
  assert.equal(event(gridStudy(through(638))).firstFullSol,638);
  assert.equal(three(gridStudy(through(643))).delayCensored,true);
  const sample=gridStudy(through(644)), e=event(sample);
  assert.deepEqual(e.targets,['P04','P05','P06']);
  assert.deepEqual([e.minimumSol,e.restoredSol,e.firstFullSol],[636,637,638]);
  assert.equal(e.minimumKWh,5302.7554728);
  assert.equal(e.peakDrawdownKWh,4297.2445272);
  assert.equal(e.generationUnavailableKWh,17328.541968);
  assert.equal(e.maximumConcurrentOutagesForObservedDuration,3);
  assert.deepEqual([three(sample).maxDurationSols,three(sample).lastSafeSol],[13,643]);
  assert.deepEqual([four(sample).maxDurationSols,four(sample).lastSafeSol],[5,635]);
  assert.deepEqual(three(sample).firstFailureOneSolLonger,
    {full:false,firstShortfallSol:644,firstUnservedKWh:756.4238968});
  assert.deepEqual(four(sample).firstFailureOneSolLonger,
    {full:false,firstShortfallSol:636,firstUnservedKWh:473.4251832});
  // The full-shutdown overlay resumes E13. Replacing the entire event
  // instead returns all seven generators at the end of the trial.
  assert.equal(sample.daily[630].maxFullBlackoutSols,1);
  assert.equal(e.durationLimits.find(d=>d.offCount===7).maxDurationSols,2);
  const observed=structuredClone(through(644));
  observed.days[630].offline.pop();
  assert.throws(()=>gridStudy(observed),/inconsistent power outage/);
});

// The public tests require only data/state.json. Audit runs may also supply
// two file paths to compare both recorded scenarios with analysis/power.py.
const {GRID_STUDY_REFERENCE,GRID_STUDY_VARIANT}=process.env;
if(GRID_STUDY_REFERENCE || GRID_STUDY_VARIANT)test('grid study | all shared Python fields match exactly in both schedules',()=>{
  assert.ok(GRID_STUDY_REFERENCE && GRID_STUDY_VARIANT);
  const reference=load(GRID_STUDY_REFERENCE);
  assert.equal(reference.throughSol,end);
  function compare(actual,expected){
    if(Array.isArray(expected))assert.equal(actual.length,expected.length);
    if(expected!==null && typeof expected==='object'){
      for(const [key,value] of Object.entries(expected))compare(actual[key],value);
    }else assert.equal(actual,expected);
  }
  for(const [key,input] of [['base93',state],['comparison90',load(GRID_STUDY_VARIANT)]]){
    const result=gridStudy(input);
    for(const field of ['daily','storage','faults','allResourcesSupplied','recovery'])
      compare(result[field],reference.scenarios[key][field]);
  }
});
