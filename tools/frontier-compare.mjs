// Cross-check the browser's integer reservoir bound and both neighbouring
// thousandth-point trials against the independent rational replay table.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {waterFrontier,missingPrimary} from '../ui/margin.js'
import {simulate} from '../engine/index.js'
const state=JSON.parse(readFileSync('data/state.json')),end=state.days.length
const source=process.argv[2]||'evidence/milestones/'+String(end).padStart(4,'0')+'/frontier.json'
const study=JSON.parse(readFileSync(source))
const sha=p=>createHash('sha256').update(readFileSync(p)).digest('hex')
assert.equal(study.throughSol,end)
assert.equal(study.rows.length,end)
assert.equal(study.inputSha256['data/state.json'],sha('data/state.json'))
const computed=waterFrontier(state.days)
let cases=0,fields=0,maxError=0,tests=0
function equal(a,b){assert.equal(a,b);fields++}
function near(a,b){
 const err=Math.abs(a-b)
 assert(err<1e-5,JSON.stringify([a,b,err]))
 maxError=Math.max(maxError,err);fields++
}
for(const [i,b] of computed.entries()){
 const row=study.rows[i]
 equal(row.sol,i+1)
 equal(row.bindingStart,b.from);equal(row.bindingEnd,b.to)
 equal(row.bindingResidentGrossKg,b.gross/2);equal(row.bindingGreenhouseKg,b.garden/2)
 equal(row.bindingOpeningLimitKg,b.start/2);equal(row.bindingAvailableMiningKg,b.mine/2)
 near(row.criticalPercent,b.percent)
 equal(row.criticalFraction,b.ratio==='0/1'?'0':b.ratio)
 // Below the range of the UI, only compare the bound and accounting inputs.
 if(b.low>=80&&b.high<=99){
  cases++
  for(const [percent,ref] of [[b.low,row.gridBelow],[b.high,row.gridAtOrAbove]]){
   const replay=simulate(i+1,percent/100),last=replay.days[i]
   const gap=replay.days.reduce((a,d)=>a+missingPrimary(d,replay.recovery),0)
   near(ref.percent,percent)
   equal(replay.days.find(d=>d.ledger.water.shortfall>0)?.sol??null,ref.firstWaterShortSol)
   equal(replay.days.find(d=>d.ledger.energy.shortfall>0)?.sol??null,ref.firstPowerShortSol)
   near(last.ledger.water.close,ref.waterKg)
   near(last.ledger.energy.close,ref.batteryKWh)
   near(last.cumulativeShortfall.water,ref.grossGapKg)
   near(gap,ref.netGapKg)
   tests++
  }
 }
}
console.log(JSON.stringify({result:'PASS',through:end,intervals:computed.at(-1).intervals,
  exactBounds:computed.length,inRange:cases,engineTrials:tests,fields,maxError,
  final:computed.at(-1),inputs:Object.fromEntries([source,'ui/margin.js','engine/index.js','tools/frontier-compare.mjs','data/state.json'].map(f=>[f,sha(f)]))},null,2))
