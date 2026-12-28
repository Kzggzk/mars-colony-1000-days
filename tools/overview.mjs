// Check the actual Three.js camera, not a screen-space estimate. Test
// portrait, split, ultrawide, mobile and native gates for all calendar days.
import * as T from 'three'
import {inspection,viewMatrix} from '../film/camera.js'
import {layout,anchors} from '../scene/layout.js'
import {readFileSync} from 'node:fs'
import {strict as assert} from 'node:assert'
import {createHash} from 'node:crypto'
const data=JSON.parse(readFileSync('data/state.json'))
const gates=[[180,760],[390,844],[540,960],[870,780],[960,1080],[1024,768],[1440,700],[1920,1080],[2240,960],[3840,870],[1920,495],[918,555]]
const v=new T.Vector3(),cam=new T.PerspectiveCamera()
const result=[],errors=[]
let checked=0
for(const [w,h] of gates){
 let edgeX=0,edgeY=0,nearest=Infinity,worstX,worstY,samples=0
 for(const d of data.days){
  const survey=inspection('whole','T01',d,w/h)
  viewMatrix(T,cam,survey,w/h)
  for(const key of d.active){
   const {x,z,radius}=layout[key],flight=key[0]==='D'
   const test=(x,y,z)=>{
    v.set(x,y,z).project(cam)
    if(Math.abs(v.x)>edgeX){edgeX=Math.abs(v.x);worstX=[d.sol,key]}
    if(Math.abs(v.y)>edgeY){edgeY=Math.abs(v.y);worstY=[d.sol,key]}
    nearest=Math.min(nearest,1-Math.abs(v.z))
    if(Math.abs(v.x)>.863||Math.abs(v.y)>.775||Math.abs(v.z)>=1){
     if(errors.length<8)errors.push({key,sol:d.sol,point:[x,y,z],ndc:v.toArray(),w,h})
    }
    samples++
   }
   test(...anchors[key].center)
   for(const a of [-1,1])for(const b of [-1,1]){
    test(x+radius*a,.05,z+radius*b)
    test(x+radius*a,flight?8:10,z+radius*b)
    if(flight)test(x+5.9*a,24.25,z+5.9*b)
   }
  }
 }
 assert(samples>0)
 result.push({w,h,samples,edgeX,edgeY,worstX,worstY,nearest})
 checked+=samples
}
const inputs={}
for(const f of ['film/camera.js','film/survey.js','scene/layout.js','data/state.json','tools/overview.mjs'])
 inputs[f]=createHash('sha256').update(readFileSync(f)).digest('hex')
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',checked,through:data.days.length,errors,gates:result,inputs},null,2))
assert(!errors.length)
