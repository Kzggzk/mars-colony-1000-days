import {test} from 'node:test'
import assert from 'node:assert/strict'
import {measureLag,trimMovie} from '../ui/edits.js'
test('WebCodecs offset is measured from samples, including 0 and 2112',()=>{
 const n=4096
 const x=Float32Array.from({length:n},(_,i)=>Math.sin(i**1.31*3.74)+Math.cos(i**2.1*.004))
 for(const lag of [0,312,1024,2112,3841]){
   const y=new Float32Array(x.length+lag+128)
   y.set(x,lag)
   const out=measureLag(x,y)
   assert.equal(out.lag,lag);assert(out.correlation>.99999)
 }
 assert.throws(()=>trimMovie(new ArrayBuffer(224),48000,5,1000),/atom size/)
})
