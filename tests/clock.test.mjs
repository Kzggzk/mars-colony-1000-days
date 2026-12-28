import test from 'node:test'
import assert from 'node:assert/strict'
import {atFrame,frameOf,tc,shots,FPS,DURATION,FRAMES} from '../film/timeline.js'
import fs from 'node:fs'
import {layout,anchors} from '../scene/layout.js'
const data=JSON.parse(fs.readFileSync('data/state.json'))
test('mapping is onto, consecutive, bounded and reversible',()=>{
 assert.equal(FRAMES,FPS*DURATION)
 const coverage=new Set()
 let prev=1
 for (let f=0;f<FRAMES;f++) {
  const {sol,phase,shot}=atFrame(f)
  assert(sol===prev||sol===prev+1)
  assert(phase>=0&&phase<=1)
  assert.equal(frameOf(sol,phase),f)
  assert(f>=shot.first&&f<=shot.last)
  coverage.add(sol);prev=sol
 }
 assert.equal(coverage.size,1000)
 assert.equal(tc(FRAMES),'00:02:24:00')
})
test('no shot points to a future module across the verified prefix',()=>{
 for(const s of shots) {
   if(s.lo>data.days.length) break
   assert.ok(data.days[s.lo-1].active.includes(s.target),s.id+' '+s.target)
   assert.ok(layout[s.target]&&anchors[s.target]?.eye)
 }
 for(const e of data.events.filter(x=>x.kind==='supply')) {
    assert.ok(frameOf(e.start,1)-frameOf(e.start)+1>=36)
    assert.equal(atFrame(frameOf(e.start)).shot.target,e.targets[0])
 }
})
