import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {atFrame,frameOf} from '../film/timeline.js';
import {cargoBalance,cargoCaseDay,cargoCaseCard} from '../ui/cargo-case.js';

const source=readFileSync(new URL('../data/state.json',import.meta.url));
const state=JSON.parse(source),end=state.days.length;
const close=(x,y)=>assert.ok(Number.isFinite(x)&&Math.abs(x-y)<1e-7,x+' vs '+y);
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const prefix=t=>({...state,days:state.days.slice(0,t),events:state.events.filter(e=>e.start<=t),
  crew:state.crew.filter(c=>c.sol<=t),modules:state.modules.filter(m=>m.sol<=t)});

test('cargo case | running shortage and real stock agree at every date, never mutating the original',()=>{
  const initial=JSON.stringify(state);
  let stock=650,missed=0,first=null,unservedDays=0,restored=null;
  for(const d of state.days){
    const f=d.ledger.food,x=cargoCaseDay(state,d.sol);
    const available=stock+(d.sol===872?0:f.delivered)+f.produced;
    const served=Math.min(available,f.demand),gap=f.demand-served;
    stock=available-served;
    if(gap>0){first??=d.sol;unservedDays++;missed+=gap;}
    else if(first!==null)restored??=d.sol;
    assert.equal(x.sol,d.sol);
    assert.equal(x.active,d.sol>=872);
    assert.equal(x.actualClosingKg,f.close);
    assert.equal(x.removedKg,d.sol>=872?6100:0);
    assert.equal(x.daysWithUnservedDemand,unservedDays);
    assert.equal(x.firstMissSol,first);
    assert.equal(x.restoredSol,restored);
    close(x.todayUnservedKg,gap);
    close(x.cumulativeUnservedKg,missed);
    close(x.physicalClosingKg,stock);
    close(x.signedBalanceKg,stock-missed);
    assert.ok(x.physicalClosingKg>=0&&x.todayUnservedKg>=0);
  }
  assert.equal(JSON.stringify(state),initial);
});

test('cargo case | no future data in forward, reverse, or truncated playback and no scenario controls',()=>{
  for(const t of [1000,967,966,958,957,872,871,1,872,958,967,1000].filter(t=>t<=end)){
    const d=state.days[t-1],x=cargoCaseDay(state,d);
    const html=cargoCaseCard(state,d);
    assert.equal(html,cargoCaseCard(prefix(t),t));
    assert.deepEqual(x,cargoCaseDay(prefix(t),t));
    assert.ok(html.includes('data-cargo-case="'+t+'"'));
    assert.doesNotMatch(html,/undefined|NaN|Infinity|data-reclaim|<input|<select/);
    const links=[...html.matchAll(/data-cargo-jump="(\d+)" data-scope="(\d+)"/g)];
    assert.deepEqual(links.map(m=>+m[1]),x.jumps);
    for(const [,sol,frame] of links){
      assert.ok(+sol<=t);
      assert.equal(frameOf(+sol),+frame);
      assert.equal(atFrame(+frame).sol,+sol);
    }
    if(t<872)assert.doesNotMatch(html,/872|E16|6,100|首次不足|复供前日/);
    if(t<958)assert.doesNotMatch(html,/Sol 958|未补旧缺/);
    if(t<967)assert.doesNotMatch(html,/第 967 日/);
  }
  if(end>=967){
    const copy=prefix(966);
    copy.days.push(Object.defineProperty({},'ledger',{get(){throw Error('Read unobserved ledger');}}));
    assert.deepEqual(cargoCaseDay(copy,966),cargoCaseDay(state,966));
  }
});

if(end>=1000)test('cargo case | E16 omission first misses on 958 and E18 resumes supply without repaying meals',()=>{
  const at=t=>cargoCaseDay(state,t);
  assert.ok(at(957).physicalClosingKg>0);
  assert.equal(at(958).firstMissSol,958);
  close(at(958).firstMissKg,27.228228251475);
  assert.equal(at(966).daysWithUnservedDemand,9);
  assert.equal(at(966).physicalClosingKg,0);
  close(at(966).cumulativeUnservedKg,475.707609051475);
  assert.equal(at(967).restoredSol,967);
  assert.equal(at(967).todayUnservedKg,0);
  assert.equal(at(967).cumulativeUnservedKg,at(966).cumulativeUnservedKg);
  close(at(967).physicalClosingKg,3000-66.2526358);
  const last=at(1000);
  close(last.signedBalanceKg,271.702773748525);
  close(last.physicalClosingKg,747.4103828);
  close(last.cumulativeUnservedKg,475.707609051475);
  assert.deepEqual(last.jumps,[872,957,958,966,967]);
  const html=cargoCaseCard(state,1000);
  for(const phrase of ['未补旧缺','271.703 kg','747.41 kg','475.708 kg','6,371.703 kg','总量够'])assert.ok(html.includes(phrase));
  last.jumps.push(1000);
  assert.equal(at(1000).jumps.length,5);
});

test('cargo case | exact equality, one adjacent binary64 value either side, empty and invalid quantities',()=>{
  const step=2**-40;
  for(const prior of [0,400,1000,3000,4900]){
    const k=6100-prior,x=cargoBalance(k,prior);
    assert.equal(x.todayUnservedKg,0);
    assert.equal(x.physicalClosingKg,0);
    assert.equal(x.cumulativeUnservedKg,prior);
    assert.equal(cargoBalance(k-step,prior).todayUnservedKg,step);
    assert.equal(cargoBalance(k+step,prior).physicalClosingKg,step);
  }
  assert.equal(cargoBalance(0,0).todayUnservedKg,6100);
  assert.equal(cargoBalance(0,6100).todayUnservedKg,0);
  assert.equal(cargoBalance(Number.MIN_VALUE,6100).physicalClosingKg,Number.MIN_VALUE);
  assert.equal(cargoBalance(6100,Number.MIN_VALUE).physicalClosingKg,Number.MIN_VALUE);
  for(const n of [NaN,-1,Infinity,null,'1']){
    assert.throws(()=>cargoBalance(0,n),RangeError);
    assert.throws(()=>cargoBalance(n,0),RangeError);
  }
  assert.throws(()=>cargoBalance(1,6101),RangeError);
  for(const n of [0,-1,1.5,null,NaN,'1',Infinity])assert.throws(()=>cargoCaseDay(state,n),RangeError);
  if(end>=872){
    const copy=structuredClone(prefix(872));
    copy.days[871].ledger.food.cap=9000;
    assert.throws(()=>cargoCaseDay(copy,872),/uncapped/);
    copy.days[871].ledger.food.cap=null;
    copy.days[871].ledger.food.delivered=0;
    assert.throws(()=>cargoCaseDay(copy,872),/unaccounted/);
  }
});

if(process.env.CARGO_CASE_REFERENCE)test('cargo case | exact independent integer omission audit and 90% ledger',()=>{
  const report=JSON.parse(readFileSync(process.env.CARGO_CASE_REFERENCE));
  assert.equal(report.sourceSha256['state.json'],hash(source));
  assert.equal(report.throughSol,end);
  assert.equal(report.checks.subsets,1024);
  const result=report.singleOmissions.find(row=>row.removedIds[0]==='E16');
  const actual=cargoCaseDay(state,end);
  for(const k of ['firstMissSol','cumulativeUnservedKg','daysWithUnservedDemand'])close(actual[k],result[k]);
  close(actual.physicalClosingKg,result.physicalClosingAfterRationingKg);
  close(actual.signedBalanceKg,result.signedClosingIfAllDemandWereMetKg);
  const bytes=readFileSync(process.env.CARGO_CASE_VARIANT);
  assert.equal(report.sourceSha256['variant.json'],hash(bytes));
  const alt=JSON.parse(bytes);
  assert.equal(alt.recovery,.9);
  for(const d of alt.days)assert.deepEqual(cargoCaseDay(alt,d),cargoCaseDay(state,d.sol));
});
