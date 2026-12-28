import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {deliveryStudy,deliveryCard,deliveryFlags} from '../ui/delivery.js';
import {simulate} from '../engine/index.js';

const source=new URL('../data/state.json',import.meta.url);
const state=JSON.parse(readFileSync(source));
const end=state.days.length, trial=simulate(end,.9);
const report=deliveryStudy(state,end);
const shipments=state.events.filter(e=>e.kind==='supply');
const cropTopUp=d=>1.5*d.active.filter(v=>v[0]==='G'&&!d.offline.includes(v)).length;
const approx=(x,y)=>assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<1e-7,x+' versus '+y);
const cut=(s,n)=>({...s,days:s.days.slice(0,n),events:s.events.filter(e=>e.start<=n),
  crew:s.crew.filter(c=>c.sol<=n),modules:s.modules.filter(m=>m.sol<=n)});

test('deliveries | every shipment, both input orientations and observed adjacent days reconcile',()=>{
  assert.deepEqual(report.rows.map(r=>r.id),shipments.map(e=>e.id));
  assert.deepEqual(report,JSON.parse(JSON.stringify(report)));
  assert.deepEqual(deliveryStudy(trial,end),report);
  for(const [i,row] of report.rows.entries()){
    const e=shipments[i];
    assert.deepEqual([row.sol,row.pad,row.people,row.foodKg],[e.start,e.targets[0],e.people,e.food]);
    assert.deepEqual(row.arrivals,state.crew.filter(c=>c.event===e.id).map(c=>c.id));
    for(const [k,s] of [['base93',state],['comparison90',trial]]){
      const a=row[k];
      for(const piece of [a.before,a.today,a.next].filter(Boolean)){
        const d=s.days[piece.sol-1],w=d.ledger.water;
        assert.equal(piece.grossKg,w.demand);
        assert.equal(piece.usedKg,w.used);
        assert.equal(piece.shortfallKg,w.shortfall);
        assert.equal(piece.fullySupplied,d.feasible);
        assert.equal(piece.freeBeds,d.beds-d.population);
        approx(piece.netDemandKg,20*d.population*(1-s.recovery)+cropTopUp(d));
        approx(piece.netShortfallKg,piece.netDemandKg-(w.used-w.recycled));
        approx(piece.minedKg,piece.netDemandKg+piece.storageChangeKg-piece.netShortfallKg);
        approx(piece.recycledKg,(w.used-cropTopUp(d))*s.recovery);
        approx(piece.marginKg,d.waterCapacity-piece.netDemandKg);
        approx(piece.unusedCapacityKg,d.waterCapacity-w.produced);
        approx(piece.waterKWh,2.2*w.produced);
        approx(piece.oxygenKWh,d.ledger.oxygen.produced*12);
        approx(piece.demandKWh,d.ledger.energy.demand);
        approx(piece.demandKWh,piece.residentsKWh+piece.waterKWh+piece.oxygenKWh+
                                piece.standbyKWh+piece.greenhouseKWh);
      }
      assert.equal(a.today.foodKg,e.food);
      assert.equal(a.delta.population,e.people);
      approx(a.delta.demandKWh,Object.values(a.sources).reduce((x,y)=>x+y,0));
      approx(a.delta.waterKWh,a.sources.waterStorageKWh+a.sources.waterShortfallKWh+a.sources.waterNetNeedKWh);
      for(const field in a.delta){
        approx(a.delta[field],a.today[field]-a.before[field]);
        if(a.next)approx(a.nextDelta[field],a.next[field]-a.today[field]);
      }
    }
  }
});

test('deliveries | no next-day data before posting, isolated outputs and no phantom card',()=>{
  assert.deepEqual(deliveryStudy(state,1),{throughSol:1,rows:[],selected:null});
  assert.equal(deliveryCard(state,1),'');
  const before=JSON.stringify(state);
  for(const [i,e] of shipments.entries()){
    const t=e.start;
    assert.equal(deliveryStudy(state,t-1).rows.length,i);
    const r=deliveryStudy(state,t);
    assert.equal(r.rows.length,i+1);
    assert.deepEqual(r,deliveryStudy(cut(state,t),t));
    assert.equal(r.selected.sol,t);
    for(const key of ['base93','comparison90']){
      assert.equal(r.selected[key].next,null);
      assert.equal(r.selected[key].nextDelta,null);
      if(t<end)assert.equal(deliveryStudy(state,t+1).rows[i][key].next.sol,t+1);
    }
    assert.equal(deliveryCard(state,state.days[t-1]),deliveryCard(cut(state,t),t));
    assert.equal(deliveryCard(state,t-1),'');
    r.selected.arrivals[0]='wrong';
    r.selected.base93.today.commissioned.push('wrong');
    assert.deepEqual(deliveryStudy(state,t).selected.arrivals,report.rows[i].arrivals);
  }
  assert.equal(JSON.stringify(state),before);
  for(const n of [0,-1,null,NaN,'1',1.2])assert.throws(()=>deliveryStudy(state,n),RangeError);
  assert.throws(()=>deliveryStudy({...state,days:[]},1),RangeError);
  assert.throws(()=>deliveryStudy({...state,recovery:.84},1),/93% baseline/);
});

test('deliveries | HTML fields, exact raw values, labels and routing agree with selected load',()=>{
  for(const entry of report.rows){
    const html=deliveryCard(state,entry.sol);
    assert.ok(html.includes('id="deliveryCard" data-delivery="'+entry.id+'" data-sol="'+entry.sol+'"'));
    for(const attr of ['data-loop="water"','data-loop="energy"','data-reclaim="90"','data-id="'+entry.pad+'"'])
      assert.ok(html.includes(attr));
    assert.ok(html.includes('较前日')&&html.includes('补库'));
    const fields=[...html.matchAll(/data-source="(base93|comparison90)" data-field="(\w+)" data-value="([^"]+)" data-change="([^"]+)"/g)];
    const seen=new Set();
    for(const [,key,name,value,change] of fields){
      assert.equal(Number(value),entry[key].today[name]);
      assert.equal(Number(change),entry[key].delta[name]);
      assert.ok(!seen.has(key+name));
      seen.add(key+name);
    }
    for(const key of ['base93','comparison90']){
      for(const k of ['grossKg','usedKg','recycledKg','netDemandKg','minedKg','marginKg','openingKg','closingKg',
                      'shortfallKg','netShortfallKg','demandKWh'])assert.ok(seen.has(key+k));
    }
    for(const k of ['foodKg','population','beds','freeBeds','residentsKWh','oxygenKWh','waterKWh',
                    'standbyKWh','greenhouseKWh'])assert.ok(seen.has('base93'+k));
    assert.equal(html.includes('此前已有欠水'),entry.comparison90.flags.earlierWaterShortfall);
    assert.equal(html.includes('水仓未始终满仓'),entry.comparison90.flags.tankUnfilled||entry.base93.flags.tankUnfilled);
    assert.ok(!/NaN|undefined|Infinity/.test(html));
  }
});

if(end>=88)test('deliveries | overlap warnings survive synthetic changes, malformed source data fails closed',()=>{
  const s=report.rows[0].base93;
  const changed={...s.today,commissioned:['I02'],dust:.25,mature:s.today.mature+1,
                 openingKg:s.today.openingKg-1,oxygenCloseKg:s.today.oxygenCloseKg-1};
  const f=deliveryFlags(s.before,changed);
  assert.deepEqual(f.commissioned,['I02']);
  for(const key of ['tankUnfilled','equipmentChanged','dustChanged','matureChanged','oxygenTankUnfilled'])
    assert.equal(f[key],true);
  const bad=(edit,regex)=>{
    const copy=structuredClone(cut(state,88));
    edit(copy,copy.days.at(-1));
    assert.throws(()=>deliveryStudy(copy,88),regex);
  };
  bad((_,d)=>d.ledger.water.produced+=1,/mining dispatch/);
  bad((_,d)=>d.ledger.water.recycled+=1,/actual recovery/);
  bad((_,d)=>d.powerLoads.oxygen+=1,/oxygen load/);
  bad((_,d)=>d.ledger.food.delivered+=1,/food/);
  bad((_,d)=>d.arrivals.pop(),/crew or pad/);
  bad((s)=>s.events.at(-1).targets=['D01"><img>'],/manifest differs/);
  bad((s)=>s.events.pop(),/missing delivery/);
});

if(end>=264)test('deliveries | E06 trial uses storage for part of additional demand',()=>{
  const x=deliveryStudy(state,264).selected.comparison90;
  approx(x.delta.netDemandKg,24);
  approx(x.delta.minedKg,11.5);
  approx(x.today.storageChangeKg,-12.5);
  approx(x.sources.waterStorageKWh,-27.5);
  approx(x.delta.waterKWh,25.3);
  assert.ok(x.flags.mineAtLimit&&x.flags.tankUnfilled&&!x.flags.waterShortfall);
});

if(end>=573)test('deliveries | E12 recovery follows actual water use and E10 next harvest is isolated',()=>{
  const e=deliveryStudy(state,573).selected.comparison90;
  approx(e.before.shortfallKg,25);
  approx(e.today.shortfallKg,265);
  approx(e.today.netShortfallKg,26.5);
  approx(e.delta.grossKg,240);
  approx(e.delta.usedKg,0);
  approx(e.delta.recycledKg,0);
  approx(e.delta.minedKg,0);
  approx(e.sources.waterShortfallKWh,-52.8);
  assert.ok(e.flags.earlierWaterShortfall&&e.flags.waterShortfall);
  const row=deliveryStudy(state,467).rows.find(x=>x.id==='E10');
  assert.equal(row.base93.delta.mature,0);
  assert.equal(row.base93.nextDelta.mature,1);
  assert.ok(row.base93.nextDelta.harvestKg>0);
});

if(end>=780)test('deliveries | E15 same people and food, different mining and prior feasibility',()=>{
  const {base93:b,comparison90:v}=deliveryStudy(state,780).selected;
  assert.deepEqual([b.today.foodKg,b.today.population,b.today.beds],[5600,96,112]);
  approx(b.delta.demandKWh,555.7657542);
  approx(v.delta.demandKWh,518.8057542);
  approx(b.delta.recycledKg,223.2);
  approx(b.delta.minedKg,16.8);
  approx(v.delta.minedKg,0);
  approx(v.today.openingKg,157.5);
  approx(v.today.closingKg,144);
  approx(v.today.marginKg,-13.5);
  approx(v.today.shortfallKg,0);
  assert.ok(v.flags.earlierWaterShortfall&&!v.flags.waterShortfall&&!v.today.fullySupplied);
});

if(process.env.DELIVERY_REFERENCE)test('deliveries | exact captured output and independent arithmetic receipt',()=>{
  const receipt=JSON.parse(readFileSync(process.env.DELIVERY_REFERENCE));
  const sha=path=>createHash('sha256').update(readFileSync(path)).digest('hex');
  for(const file of ['data/state.json','ui/delivery.js','tests/delivery.test.mjs','SPEC.md']){
    assert.equal(receipt.inputSha256[file],sha(new URL('../'+file,import.meta.url)));
  }
  assert.deepEqual(report,receipt.report);
  assert.equal(receipt.checks.prefixes,end);
  assert.ok(receipt.checks.maxAbsError<1e-7&&receipt.checks.reconstructedFields>0);
});
