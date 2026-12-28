import {test} from 'node:test'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import * as T from 'three'
import {createWorld} from '../scene/index.js'
import {cabinView} from '../scene/cabin.js'
import {atFrame,frameOf} from '../film/timeline.js'
import {directed} from '../film/camera.js'
import {clipAt,trackFromView} from '../film/track.js'
import {permitTable} from '../film/permit.js'
import {quartet} from '../ui/watch.js'
const state=JSON.parse(readFileSync('data/state.json'))
const day=state.days[871]
test('E16 · 16 physical helmet pivots, exported seats and interlock all follow one frame clock',()=>{
 assert.ok(day && day.population===112)
 assert.deepEqual(day.arrivals,Array.from({length:16},(_,i)=>'C'+String(i+97).padStart(3,'0')))
 const site=createWorld(T,state),ship=site.objects.get('D02'),xyz=(...p)=>new T.Vector3(...p)
 const part=s=>ship.getObjectByName('E16 • '+s)
 const box=o=>new T.Box3().setFromObject(o,true)
 const table=permitTable(state),first=frameOf(day.sol)
 assert.deepEqual([first,table.stop,table.exit,table.path.at(-1).f],[2682,2735,2753,2769])
 const tracks=day.arrivals.map((member,i)=>{
   const preset=cabinView('D02',0,i,member,first/24)
   return trackFromView(state,{frame:first,sol:872,views:[{preset,member,target:'D02',aboard:true}]},'cabin',6)
 })
 const before=new Map()
 const round=table.path.map(x=>x.f)
 let witness=0
 for(const f of [...round,...round.toReversed(),2770,2710,2753,2682,2752,2769,2683]){
   const c=atFrame(f),camera=directed(c)
   site.update(state.days[c.sol-1],c.seconds,{phase:c.phase,quality:'film',selected:c.shot.target,section:camera.section,eye:camera.eye})
   assert.equal(ship.getObjectByName('D02 • E16 permit').visible,f<2770)
   if(f===2770)continue
   const q=table.path[f-first]
   const gap=box(part('fixed pole')).min.x-box(part('bolt')).max.x
   assert.ok(Math.abs(gap-q.gap)<1e-7)
   assert.equal(gap<1e-7,f>=2753)
   assert.equal(part('HOLD').visible,f<2753)
   assert.equal(part('EXIT').visible,f>=2753)
   const view=quartet(state,day,'D02',c,16/9)
   assert.equal(view[3].value.startsWith('EXIT'),q.permitted)
   const eyes=[]
   for(const [i,track] of tracks.entries()){
     const preset=clipAt(track,f)
     const head=site.crewObjects.get(track.crewId).getObjectByName('Helmet')
     const eye=head.localToWorld(xyz(0,.213,0))
     assert.ok(eye.distanceTo(xyz(...preset.eye))<1e-10)
     eyes.push(eye.toArray())
     if(i===15)assert.deepEqual(preset,view[2].preset)
     if(c.shot.rig==='cabin'&&i===15)assert.deepEqual(preset,camera)
     const old=cabinView('D02',c.phase,i,track.crewId)
     witness=Math.max(witness,eye.distanceTo(xyz(...old.eye)))
   }
   if(before.has(f))assert.deepEqual(before.get(f),{gap,eyes})
   else before.set(f,{gap,eyes})
 }
 assert.equal(before.size,88)
 assert.ok(witness>.035)
})
