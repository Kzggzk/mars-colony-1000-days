import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {simulate} from '../engine/index.js'
import {waterFrontier,missingPrimary} from '../ui/margin.js'
const data=JSON.parse(fs.readFileSync('data/state.json'))
const bounds=waterFrontier(data.days)
test('water-only lower bound covers every possible stock horizon',()=>{
 for(const [i,b] of bounds.entries()){
  assert.equal(b.intervals,(i+1)*(i+2)/2)
  assert(b.from<=b.to&&b.to<=i+1&&b.percent<93)
  if(i)assert(b.percent>=bounds[i-1].percent-1e-12)
  assert.equal(missingPrimary(data.days[i],.93),0)
 }
})
test('each stored milestone is bracketed to a thousandth of a percentage point',()=>{
 for(const n of [250,500,750,1000].filter(n=>n<=bounds.length)){
  const b=bounds[n-1]
  const sub=n===250?'recheck':'milestones'
  const evidence=JSON.parse(fs.readFileSync('evidence/'+sub+'/'+String(n).padStart(4,'0')+'/interval.json'))
  assert.equal(evidence.through,n)
  if(n===250)assert.equal(evidence.inputSha256['data/state.json'],JSON.parse(fs.readFileSync('evidence/milestones/0250/prefix.json')).newSha256)
  const q=evidence.primaryWaterBound
  assert.equal(b.ratio,q.exactRate)
  assert.equal(b.from,q.binding.start)
  assert.equal(b.to,q.binding.end)
  assert.equal(b.intervals,q.numberOfIntervals)
  assert.ok(Math.abs(b.percent-q.requiredPercent)<1e-10)
  const lo=simulate(n,b.low/100).days.at(-1)
  const hi=simulate(n,b.high/100).days.at(-1)
  assert(lo.cumulativeShortfall.water>0)
  assert.equal(hi.cumulativeShortfall.water,0)
  assert.equal(hi.cumulativeShortfall.energy,0)
 }
})
test('net replenishment and unserved gross demand have different units of account',()=>{
 if(bounds.length<500)return
 const days=simulate(500,.9).days
 assert.equal(days.find(d=>!d.feasible).sol,498)
 assert.equal(days[496].ledger.water.close,0)
 assert(Math.abs(days.at(-1).cumulativeShortfall.water-30)<1e-7)
 assert(Math.abs(days.reduce((n,d)=>n+missingPrimary(d,.9),0)-3)<1e-7)
})
