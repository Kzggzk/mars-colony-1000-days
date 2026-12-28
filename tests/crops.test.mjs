import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {cropReport,cropSeries} from '../ui/crops.js';

const read=path=>JSON.parse(readFileSync(path,'utf8'));
const file=new URL('../data/state.json',import.meta.url);
const state=read(file), end=state.days.length, reports=cropSeries(state);
const at=t=>reports[t-1], ration=.62*88775.244/86400;
const close=(actual,expected)=>assert.ok(Number.isFinite(actual)&&Math.abs(actual-expected)<=1e-7,
                                       actual+' vs '+expected);
const sum=(arr,fn)=>arr.reduce((total,x)=>total+fn(x),0);

test('crops | individual dates, direct power, food and net water reconcile with every recorded day',()=>{
  assert.equal(reports.length,end);
  let food=650,wet=0,mass=0;
  for(const r of reports){
    const t=r.sol,d=state.days[t-1], active=state.modules.filter(m=>m.type==='G'&&m.sol<=t);
    assert.deepEqual(r.rows.map(x=>x.id),active.map(x=>x.id));
    assert.equal(r.installed,active.length);
    assert.equal(r.mature,d.mature);
    assert.equal(r.checks.daysChecked,t);
    assert.ok(r.checks.ok&&r.checks.maxAbsError<=1e-7);
    assert.equal(r.online,r.rows.filter(x=>x.online).length);
    for(const [i,x] of r.rows.entries()){
      assert.equal(x.commissionedSol,active[i].sol);
      assert.equal(x.ageSols,t-active[i].sol);
      assert.equal(x.online,!d.offline.includes(x.id));
      assert.equal(x.mature,x.online&&x.ageSols>=35);
      assert.ok(x.firstHarvestSol===null||x.firstHarvestSol<=t);
      close(x.today.clearFoodKg,x.mature?2*ration:0);
      close(x.today.lossKg,x.mature?2*ration*.45*d.dust:0);
      close(x.today.foodKg,x.mature?2*ration*(1-.45*d.dust):0);
      close(x.today.directKWh,x.online?126:6);
      close(x.today.waterKg,x.online?1.5:0);
      close(x.today.singlePowerDeltaKWh,x.today.directKWh+2.2*x.today.singleMiningDeltaKg);
      for(const v of Object.values(x.today))assert.ok(v>=0);
    }
    for(const group of ['today','cumulative']){
      const totals=r[group];
      for(const k of Object.keys(totals))close(totals[k],sum(r.rows,x=>x[group][k]));
      close(totals.clearFoodKg,totals.foodKg+totals.lossKg);
      close(totals.extraMiningKWh,2.2*totals.extraMiningKg);
      close(totals.totalKWh,totals.directKWh+totals.extraMiningKWh);
      close(totals.waterKg,totals.extraMiningKg+totals.stockDrawKg+totals.residentNetDisplacedKg);
    }
    const l=d.ledger, w=l.water;
    const mine=g=>Math.min(d.waterCapacity,w.cap-w.open+20*d.population*(1-state.recovery)+1.5*g);
    close(r.today.extraMiningKg,w.produced-mine(0));
    for(const x of r.rows)if(x.online)close(x.today.singleMiningDeltaKg,w.produced-mine(r.online-1));
    close(r.today.lightingKWh,d.powerLoads.greenhouse);
    close(r.today.waterKg,d.waterGreenhouseUsed);
    close(r.today.foodKg,l.food.produced);
    food+=l.food.delivered+r.today.foodKg-d.population*ration;
    close(food,l.food.close);
    wet+=d.waterGreenhouseUsed;
    mass+=l.food.produced;
    close(r.cumulative.foodKg,mass);
    close(r.cumulative.waterKg,wet);
  }
});

test('crops | day zero, the 35 nonproductive sols, and observed first harvest only',()=>{
  assert.equal(at(1).installed,0);
  for(const g of state.modules.filter(m=>m.type==='G')){
    const row=t=>at(t).rows.find(x=>x.id===g.id);
    assert.equal(row(g.sol-1),undefined);
    const start=row(g.sol);
    assert.deepEqual([start.ageSols,start.mature,start.firstHarvestSol],[0,false,null]);
    close(start.today.waterKg,1.5);
    close(start.today.directKWh,126);
    const last= Math.min(g.sol+34,end);
    close(row(last).cumulative.foodKg,0);
    close(row(last).cumulative.lossKg,0);
    assert.equal(row(last).firstHarvestSol,null);
    if(last===end)continue;
    assert.equal(row(last+1).firstHarvestSol,last+1);
    assert.equal(row(last+1).ageSols,35);
    assert.ok(row(last+1).today.foodKg>0);
  }
  if(end>=750){
    const g=at(750).rows.find(x=>x.id==='G09');
    assert.deepEqual([g.ageSols,g.firstHarvestSol,g.cumulative.directKWh,g.cumulative.waterKg],
                     [22,null,2898,34.5]);
    close(at(750).cumulative.foodKg,3824.124434936125);
    close(at(750).cumulative.lossKg,14.706174013875);
    close(at(750).cumulative.waterKg,4974);
    close(at(750).cumulative.extraMiningKg,4666.3);
    close(at(750).cumulative.stockDrawKg,307.7);
  }
});

if(end>=171)test('crops | removing one greenhouse and removing the whole group need not add up',()=>{
  const d=at(171);
  assert.equal(d.online,2);
  close(d.today.waterKg,3);
  close(d.today.extraMiningKg,.8);
  close(d.today.stockDrawKg,2.2);
  for(const row of d.rows){
    close(row.today.singleMiningDeltaKg,0);
    close(row.today.extraMiningKg,.4);
    close(row.today.singlePowerDeltaKWh,126);
    close(row.today.totalKWh,126.88);
  }
});

if(end>=355)test('crops | the storm penalizes only mature, online canopy',()=>{
  const day=at(355);
  assert.equal(day.mature,3);
  assert.equal(day.online,4);
  close(day.today.lossKg,6*ration*.45*.9);
  close(day.today.foodKg,6*ration*(1-.45*.9));
  close(day.today.directKWh,504);
  close(day.rows.at(-1).today.lossKg,0);
  close(day.rows.at(-1).today.waterKg,1.5);
});

test('crops | snapshots are isolated and have no future harvest metadata',()=>{
  const original=JSON.stringify(state);
  for(const t of [1,39,40,74,75,171,355,497,498,728,end]){
    if(t>end)continue;
    const row=cropReport(state,t);
    assert.deepEqual(row,at(t));
    const earlier={...state,days:state.days.slice(0,t),crew:state.crew.filter(x=>x.sol<=t),
      events:state.events.filter(e=>e.start<=t),modules:state.modules.filter(m=>m.sol<=t)};
    assert.deepEqual(cropReport(earlier),row);
    row.cumulative.foodKg=-1;
    if(row.rows.length)row.rows[0].today.foodKg=-1;
    assert.deepEqual(cropReport(state,t),at(t));
  }
  if(end>=75){
    const a=cropSeries(state,75);
    a[73].rows[0].cumulative.waterKg=-1;
    assert.equal(a[74].rows[0].cumulative.waterKg,54);
  }
  assert.equal(JSON.stringify(state),original);
  for(const t of [0,-1,1.25,NaN,null,'1'])assert.throws(()=>cropReport(state,t),RangeError);
  assert.throws(()=>cropReport({...state,days:[]},1),RangeError);
});

if(end>=75)test('crops | reject misdated harvest, wrong dispatch, receipts, power and incomplete water evidence',()=>{
  const bad=(t,path,change,why)=>{
    const days=structuredClone(state.days.slice(0,t)),last=days.at(-1);
    const parts=path.split('.'),k=parts.pop();
    const child=parts.reduce((obj,key)=>obj[key],last);
    child[k]=change;
    assert.throws(()=>cropReport({...state,days},t),why);
  };
  bad(40,'mature',1,/maturity/);
  bad(40,'ledger.energy.shortfall',1,/electricity unavailable/);
  bad(40,'waterGreenhouseUsed',0,/greenhouse water/);
  bad(40,'ledger.water.produced',0,/water production/);
  bad(40,'powerLoads.greenhouse',0,/greenhouse load/);
  bad(74,'ledger.food.produced',2*ration,/food produced/);
  bad(75,'ledger.food.delivered',10,/food delivery/);
  bad(75,'ledger.food.close',0,/food balance/);
  if(end>=355)bad(355,'dust',.45,/storm/);
});

// Both fixtures are external to the browser bundle. Fresh receipts can be
// checked without rerunning or importing the simulation engine.
const reference=process.env.CROP_REFERENCE;
const variant=process.env.CROP_VARIANT;
if(reference||variant)test('crops | both paths, every module and every sol match the independent fraction proof',()=>{
  assert.ok(reference&&variant,'Set CROP_REFERENCE and CROP_VARIANT together');
  const proof=read(reference), alt=read(variant);
  assert.equal(proof.throughSol,end);
  const sha=path=>createHash('sha256').update(readFileSync(path)).digest('hex');
  assert.equal(proof.inputSha256['data/state.json'],sha(file));
  assert.equal(proof.inputSha256['variant.json'],sha(variant));
  assert.equal(proof.inputSha256['ui/crops.js'],sha(new URL('../ui/crops.js',import.meta.url)));
  assert.equal(proof.inputSha256['analysis/crops.py'],sha(new URL('../analysis/crops.py',import.meta.url)));
  for(const [key,records] of [['base93',reports],['comparison90',cropSeries(alt)]]){
    const resp=proof.scenarios[key];
    assert.equal(resp.daily.length,end);
    assert.equal(resp.verification.javascript.daysChecked,end);
    for(const [i,r] of records.entries()){
      const p=resp.daily[i];
      assert.deepEqual([p.sol,p.online,p.mature,p.rows.length],[i+1,r.online,r.mature,r.installed]);
      close(r.checks.miningKg,p.miningKg);
      close(r.checks.miningWithoutGreenhousesKg,p.miningWithoutGreenhousesKg);
      for(const group of ['today','cumulative']){
        proof.columns[group].forEach((field,j)=>close(r[group][field],p[group][j]));
      }
      for(const [k,row] of r.rows.entries()){
        proof.columns.rows.forEach((path,j)=>{
          const v=path.split('.').reduce((a,key)=>a[key],row);
          if(path.includes('.'))close(v,p.rows[k][j]);
          else assert.equal(v,p.rows[k][j]);
        });
      }
      if(key==='comparison90'){
        close(at(i+1).today.foodKg,r.today.foodKg);
        close(at(i+1).today.directKWh,r.today.directKWh);
        if(i+1===728){
          close(r.today.extraMiningKg,0);
          close(r.today.residentNetDisplacedKg,13.5);
          close(r.rows.at(-1).today.singleMiningDeltaKg,0);
        }
      }
    }
  }
});
