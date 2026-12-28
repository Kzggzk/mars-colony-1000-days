import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {frameOf,atFrame,shots} from '../film/timeline.js'
import {directed} from '../film/camera.js'
import {cabinView} from '../scene/cabin.js'
import {clipAt,trackFromView,validateTrack} from '../film/track.js'
const data=JSON.parse(readFileSync('data/state.json','utf8'))
test('reversible subshots leave landing pose and arrival day continuous',()=>{
 let seen=0
 for(const s of shots){
  if(s.lo>data.days.length)continue
  assert.equal(s.first,seen)
  seen=Math.min(frameOf(data.days.length,1)+1,s.last+1)
  if(s.rig!=='cabin')continue
  const day=data.days[s.lo-1]
  assert.equal(day.arrivals[s.slot],s.crewId)
  assert.equal(day.sol,s.hi)
  for(let k=s.first;k<=s.last;k++){
    const t=atFrame(k)
    assert.equal(frameOf(t.sol,t.phase),k)
    const expected=cabinView(s.target,t.phase,s.slot,s.crewId,t.sol>=872?t.seconds:undefined)
    assert.deepEqual(directed(t),expected)
    if(t.sol<872)assert.deepEqual(expected,cabinView(s.target,t.phase,s.slot,s.crewId))
    else assert.notDeepEqual(expected.eye,cabinView(s.target,t.phase,s.slot,s.crewId).eye)
  }
  const after=atFrame(s.last+1),prev=atFrame(s.last)
  assert.equal(after.sol,day.sol)
  assert.ok(after.phase>prev.phase)
 }
 assert.equal(seen,frameOf(data.days.length,1)+1)
})
test('ride-along tracks prove membership, local optics and end-exclusive handoff',()=>{
 for(const e of data.events.filter(e=>e.kind==='supply')){
   const day=data.days[e.start-1],frame=frameOf(e.start),target=e.targets[0]
   for(const [slot,member] of day.arrivals.entries()){
    const preset=cabinView(target,0,slot,member,e.start>=872?atFrame(frame).seconds:undefined)
    const rec={sol:day.sol,frame,views:[{target,preset,member,aboard:true}]}
    const tr=trackFromView(data,rec,'cabin',6)
    assert.equal(tr.last,frameOf(e.start,1))
    assert.deepEqual(validateTrack(data,JSON.parse(JSON.stringify(tr))),tr)
    for(const f of [frame,frameOf(e.start,.58),tr.last]){
      const c=atFrame(f)
      assert.deepEqual(clipAt(tr,f),cabinView(target,c.phase,slot,member,c.sol>=872?c.seconds:undefined))
      if(c.sol<872)assert.deepEqual(clipAt(tr,f),cabinView(target,c.phase,slot,member))
    }
    assert.throws(()=>clipAt(tr,tr.last+1))
    for(const invalid of [{crewId:'C001'},{last:tr.last+1},{tc:'99:00:00:99'},{origin:{...preset,eye:[0,0,0]}},{id:'T01'}]){
      assert.throws(()=>validateTrack(data,{...tr,...invalid}))
    }
   }
 }
})
test('a free rig can orbit, lock or return to the current shot with true clock',()=>{
 const frame=frameOf(151),preset=directed(atFrame(frame)),rec={sol:151,frame,views:[{target:'B01',preset}]}
 for(const style of ['lock','orbit','original']){
   const t=trackFromView(data,rec,style,2)
   assert.deepEqual(clipAt(t,frame).eye,preset.eye)
   if(style==='original')assert.deepEqual(clipAt(t,frame+20),directed(atFrame(frame+20)))
   if(style==='orbit')assert.notDeepEqual(clipAt(t,frame+20).eye,preset.eye)
   if(style==='lock')assert.deepEqual(clipAt(t,frame+20).eye,preset.eye)
 }
})

test('principal point offsets survive camera export and reject nonfinite optics',()=>{
 const frame=0,preset=directed(atFrame(frame))
 const taken=trackFromView(data,{frame,sol:1,views:[{target:'T01',preset}]},'lock',2)
 assert.equal(taken.origin.shiftX,1.51)
 assert.deepEqual(clipAt(JSON.parse(JSON.stringify(taken)),30),preset)
 for(const shiftX of [18.01,-21,Infinity,null,'1.5',NaN]){
   assert.throws(()=>validateTrack(data,{...taken,origin:{...preset,shiftX}}))
 }
})
