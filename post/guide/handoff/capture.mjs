// Invoke from an isolated workspace prepared by reconform.py. No network.
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const {launch,openLocal}=await import(pathToFileURL(path.resolve('tools/launch.mjs')))
const args=JSON.parse(fs.readFileSync('job.json','utf8'))
const {frame,id,view,style,seconds}=args
const hash=new URLSearchParams({frame,id,view,sound:'mix'}).toString()
const browser=await launch()
try {
 const {page,ctx,errors,network}=await openLocal(browser,{file:'viewer.html',hash,w:1500,h:960})
 const entry=await page.evaluate(()=>{
    const t=window.sol1000,r=t.app.record,v=r.views[0]
    return {frame:r.frame,sol:r.sol,target:v.target,mode:r.mode,preset:v.preset,tc:t.tc(r.frame),webcodecs:!!window.VideoEncoder&&!!window.AudioEncoder}
 })
 console.log('Entry',JSON.stringify(entry))
 assert.equal(entry.frame,frame);assert.equal(entry.target,id);assert.equal(entry.mode,view);assert(entry.webcodecs)
 await page.locator('#take').click()
 await page.locator('#trackType').selectOption(style)
 await page.locator('#trackTime').selectOption(String(seconds))
 await page.locator('#trackSound').selectOption('mix')
 async function take(action,file){
   const request=page.waitForEvent('download',{timeout:120000})
   await page.locator('dialog [data-act="'+action+'"]').click()
   const transfer=await request
   await transfer.saveAs(path.resolve(file))
   assert.equal(await transfer.failure(),null)
   return transfer.suggestedFilename()
 }
 const sidecar=await take('track','take.camera.json')
 const cam=JSON.parse(fs.readFileSync('take.camera.json','utf8'))
 assert.equal(cam.start,frame);assert.equal(cam.id,id);assert.equal(cam.style,style);assert.equal(cam.fps,24)
 assert.equal(cam.last,Math.min(frame+seconds*24-1,3455));assert.equal(cam.tc,entry.tc)
 const movie=await take('mp4','take.mp4')
 const receipt=await page.evaluate(([start,last])=>{
   const t=window.sol1000
   const clock=[]
   for(let f=Math.max(0,start-1);f<=Math.min(3455,last+1);f++){
    const s=t.atFrame(f)
    clock.push([f,t.tc(f),s.sol,s.shot.id,s.shot.target])
   }
   return {clock,encoder:t.lastExport}
 },[cam.start,cam.last])
 assert.equal(receipt.encoder.frames,cam.last+1-cam.start)
 assert.equal(receipt.encoder.bytes,fs.statSync('take.mp4').size)
 assert.equal(receipt.encoder.sound,'mix')
 assert.equal(errors.length,0);assert.equal(network.length,0)
 fs.writeFileSync('take.json',JSON.stringify({browser:browser.version(),hash,requested:args,entry,sidecar,movie,errors,network,...receipt},null,2)+'\n')
 console.log('PASS',movie,JSON.stringify(receipt.encoder))
 await ctx.close()
} finally {await browser.close()}
