import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {atFrame,frameOf} from '../film/timeline.js';
import {staticCoverage,storesDay,storesHistory,storesCard} from '../ui/stores.js';

const source=new URL('../data/state.json',import.meta.url);
const s=JSON.parse(readFileSync(source)),end=s.days.length;
const modes=['observed','zeroHarvest','clearSky'];
const cases=x=>modes.map(k=>x[k].wholeSols);
const close=(a,b)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<1e-7,a+' versus '+b);
const sliced=n=>({...s,days:s.days.slice(0,n),events:s.events.filter(e=>e.start<=n),
  modules:s.modules.filter(m=>m.sol<=n),crew:s.crew.filter(c=>c.sol<=n)});

test('stores | exact decimal division, adjacent fractions, empty stock and nondepleting branches',()=>{
  const empty=staticCoverage(0,5,2);
  assert.equal(empty.wholeSols,0);
  assert.equal(empty.additionalKgForOneMoreWholeSol,3);
  assert.equal(staticCoverage(.3,.2,.1).wholeSols,3);
  for(const [kg,want] of [[6-1e-12,1],[6,2],[6+1e-12,2]])assert.equal(staticCoverage(kg,5,2).wholeSols,want);
  assert.equal(staticCoverage(6,5,2).additionalKgForOneMoreWholeSol,3);
  for(const triple of [[0,0,0],[0,5,5],[1,5,5],[4,3,5]]){
    const x=staticCoverage(...triple);
    assert.equal(x.status,triple[1]===triple[2]?'balanced':'surplus');
    assert.deepEqual([x.wholeSols,x.remainderKg,x.additionalKgForOneMoreWholeSol],[null,null,null]);
  }
  for(const bad of [-1,NaN,Infinity,null,'0'])assert.throws(()=>staticCoverage(bad,5,2),RangeError);
});

test('stores | all observed ledger balances and integer bounds, no later shipment or dust',()=>{
  const initial=JSON.stringify(s);
  const observed=[];
  let strongest=null;
  for(let t=1;t<=end;t++){
    const day=s.days[t-1],f=day.ledger.food;
    const h=storesHistory(s,day),x=h.today;
    assert.equal(x.sol,t);
    assert.deepEqual(x,storesDay(s,t));
    close(x.closingKg,f.close);
    close(x.demandKgPerSol,f.demand);
    const arrival=s.events.find(e=>e.kind==='supply'&&e.start===t);
    if(arrival)observed.push(arrival.id);
    if(day.dust>0&&day.mature>0&&(!strongest||day.dust>strongest.dust))strongest=day;
    assert.deepEqual(h.shipments.map(a=>a.eventId),observed);
    assert.equal(h.highestObservedDust?.sol,strongest?.sol);
    for(const [key,harvest] of [['observed',f.produced],['zeroHarvest',0],
                            ['clearSky',day.mature*2*.62*88775.244/86400]]){
      const q=x[key],net=f.demand-harvest;
      close(q.harvestKgPerSol,harvest);
      close(q.netKgPerSol,net);
      assert.equal(q.wholeSols,Math.floor(f.close/net));
      close(q.remainderKg,f.close-q.wholeSols*net);
      close(q.additionalKgForOneMoreWholeSol,(q.wholeSols+1)*net-f.close);
      assert.ok(q.additionalKgForOneMoreWholeSol>0);
    }
    assert.ok(x.zeroHarvest.wholeSols<=x.observed.wholeSols&&x.observed.wholeSols<=x.clearSky.wholeSols);
    if(!day.dust)assert.deepEqual(x.observed,x.clearSky);
  }
  assert.equal(JSON.stringify(s),initial);
});

test('stores | each historical control resolves to the recorded date via film time',()=>{
  for(const d of s.days){
    const html=storesCard(s,d);
    assert.ok(html.includes('静态折算')&&html.includes('不预测耗尽日期'));
    assert.doesNotMatch(html,/NaN|undefined|Infinity/);
    const buttons=[...html.matchAll(/data-store-(event|storm)="([^"]+)" data-scope="(\d+)"/g)];
    const known=s.events.filter(e=>e.kind==='supply'&&e.start<=d.sol);
    assert.equal(buttons.filter(m=>m[1]==='event').length,known.length);
    for(const [,kind,id,frame] of buttons){
      const when=kind==='storm'?Number(id):known.find(e=>e.id===id).start;
      assert.ok(when<=d.sol);
      assert.equal(+frame,frameOf(when));
      assert.equal(atFrame(+frame).sol,when);
    }
    const expected=storesDay(s,d);
    for(const k of modes)assert.ok(html.includes('data-case="'+k+'" data-status="finite" data-whole="'+expected[k].wholeSols+'"'));
  }
  for(const t of [1,39,40,74,75,87,88,348,355,365,780,900,end]){
    if(t>end)continue;
    assert.deepEqual(storesHistory(s,t),storesHistory(sliced(t)));
    assert.equal(storesCard(s,t),storesCard(sliced(t),t));
  }
  if(end>=355){
    assert.deepEqual(cases(storesDay(s,355)),[87,78,94]);
    assert.ok(storesCard(s,355).includes('data-store-storm="355"'));
  }
  if(end>=900){
    const h=storesHistory(s,900);
    assert.deepEqual(cases(h.today),[164,132,164]);
    assert.deepEqual(h.shipments.map(x=>x.observed.wholeSols),[202,170,174,160,179,182,199,190,192]);
    assert.ok(storesCard(s,900).includes('data-store-event="E16"'));
  }
});

test('stores | reject invalid dates and a corrupt posting, isolate returned objects',()=>{
  for(const t of [-1,0,.8,NaN,Infinity,null,'1'])assert.throws(()=>storesDay(s,t),RangeError);
  assert.throws(()=>storesHistory(sliced(1),2),RangeError);
  const bad=structuredClone(sliced(1));
  bad.days[0].ledger.food.close+=1;
  assert.throws(()=>storesDay(bad),/daily balance/);
  const h=storesHistory(s);
  h.today.observed.wholeSols=-1;
  if(h.shipments.length)h.shipments[0].population=-1;
  assert.ok(storesHistory(s).today.observed.wholeSols>=0);
  assert.equal(JSON.stringify(s),JSON.stringify(JSON.parse(readFileSync(source))));
});

if(process.env.COVERAGE_REFERENCE)test('stores | independent rational CSV evidence, each shipment and the highest dust day',()=>{
  const ref=JSON.parse(readFileSync(process.env.COVERAGE_REFERENCE));
  assert.equal(ref.throughSol,end);
  for(const [path,hash] of Object.entries(ref.inputSha256)){
    const raw=readFileSync(new URL('../'+path,import.meta.url));
    assert.equal(createHash('sha256').update(raw).digest('hex'),hash);
  }
  function compare(data,expected){
    for(const [k,v] of Object.entries(data)){
      if(v===null||typeof v==='string'||Number.isInteger(v))assert.equal(v,expected[k]);
      else if(typeof v==='number')close(v,expected[k]);
      else compare(v,expected[k]);
    }
  }
  const h=storesHistory(s);
  compare(h.today,ref.terminal);
  assert.equal(h.shipments.length,ref.shipments.length);
  h.shipments.forEach((r,i)=>compare(r,ref.shipments[i]));
  if(h.highestObservedDust)compare(h.highestObservedDust,ref.highestObservedDust);
});
