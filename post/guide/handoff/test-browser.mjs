/* Offline playback and canvas validation. node post/guide/handoff/test-browser.mjs FILE NEW_FOLDER [check-links] */
import {launch} from '../../../tools/launch.mjs'
import fs from 'node:fs'
import {strict as assert} from 'node:assert'
import {resolve} from 'node:path'
import {pathToFileURL,fileURLToPath} from 'node:url'
const [file,out,links]=process.argv.slice(2).map(x=>x)
fs.mkdirSync(out,{recursive:true})
const b=await launch()
const result=[]
try{
for(const [w,h] of [[1440,970],[390,844],[768,580],[320,740]]){
 const ctx=await b.newContext({offline:true,hasTouch:w<800,viewport:{width:w,height:h}})
 const page=await ctx.newPage(),errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('network')})
 await page.goto(pathToFileURL(resolve(file)).href)
 const read=async f=>{
  await page.waitForFunction(n=>{
    const v=document.querySelector('video')
    return !v.seeking&&v.readyState>=2&&Math.floor(2228+v.currentTime*24)===n&&document.querySelector('#frame').textContent==='f'+n&&document.querySelector('#cutframe').textContent!==''
  },f,{timeout:6000})
  return await page.evaluate(()=>{
    const canv=Array.from(document.querySelectorAll('canvas'))
    const v=document.querySelector('video'),can=document.createElement('canvas')
    can.width=1920;can.height=540
    const cv=can.getContext('2d',{willReadFrequently:true});cv.drawImage(v,0,0)
    const parts=canv.map((x,j)=>{
     const a=x.getContext('2d').getImageData(0,0,960,540).data,b=cv.getImageData(j*960,0,960,540).data
     let d=0,s=0,c=0;for(let i=0;i<a.length;i+=596){d+=Math.abs(a[i]-b[i]);s+=a[i];c++}
     return [d/c,s/c]})
    const text=id=>document.querySelector(id).textContent
    return [text('#tc'),text('#cut'),text('#readout'),parts,document.documentElement.scrollWidth-innerWidth,v.duration,text('#warn')]
  })
 }
 const start=await read(2270)
 assert.match(start[2],/7,474\.6/)
 assert.equal(start[0],'00:01:34:14')
 if(w>=1400||w===390)await page.screenshot({path:resolve(out,'play-'+w+'.png')})
 const info=[]
 for (const n of [2251,2252,2256,2270,2299,2300]){
  const e=page.locator('[data-f="'+n+'"]')
  if(w<800)await e.tap();else await e.click()
  const detail=await read(n)
  assert(detail[3].every(([d,s])=>d<1&&s>15),JSON.stringify(detail))
  assert.equal(detail[1],n<2252?'接入前':n>=2300?'已接回':'替换中')
  assert.equal(detail[4],0)
  assert.equal(detail[6],'')
  info.push([n,detail[0],detail[1]])
 }
 if(w===1440||w===390){
   const ns=await page.evaluate(async()=>{
    const slider=document.getElementById('scrub'),v=document.querySelector('video'),out=[]
    for(let n=2228;n<2324;n++){
     const done=new Promise(resolve=>v.addEventListener('seeked',()=>resolve(),{once:true}))
     slider.value=n;slider.dispatchEvent(new Event('input'));await done
     const code=[Math.floor(n/86400),Math.floor(n/1440)%60,Math.floor(n/24)%60,n%24].map(x=>String(x).padStart(2,'0')).join(':')
     if(document.getElementById('tc').textContent!==code||document.getElementById('frame').textContent!=='f'+n||Math.floor(v.currentTime*24)+2228!==n)out.push(n)
    }
    return out
   })
   assert.deepEqual(ns,[])
 }
 await page.locator('#back').click();await read((w===1440||w===390)?2322:2299)
 await page.locator('#forward').click();await read((w===1440||w===390)?2323:2300)
 await page.locator('#mode').click()
 assert.equal(await page.locator('#orig').isVisible(),false)
 assert.equal(await page.locator('#mode').textContent(),'双画面对照')
 const visible=async()=>assert(await page.evaluate(()=>{const r=document.querySelector('figure+figure .screen').getBoundingClientRect();return r.top>=0&&r.bottom<=window.innerHeight+.5}), 'view left the screen at '+w)
 await visible()
 await page.locator('#mode').click()
 if(w===320||w===390) {
  await page.evaluate(y=>scrollTo(0,y),w===320?420:460)
  const tapAt=async selector=>{
   const box=await page.locator(selector).boundingBox()
   const x=box.x+box.width/2,y=box.y+box.height/2
   assert(y>=0 && y<h,'tap out of view '+selector+' '+w+' '+y)
   await page.touchscreen.tap(x,y)
  }
  await tapAt('[data-f="2270"]')
  await read(2270)
  await visible()
  await page.locator('#mode').tap()
  await visible()
  await page.locator('#mode').tap()
 }
 await page.locator('#meter').click()
 await read(2270)
 await visible()
 const zoom=await page.evaluate(()=>document.querySelector('#new').getBoundingClientRect().width/document.querySelector('figure+figure .screen').getBoundingClientRect().width)
 assert.equal(zoom,4)
 if(w===390||w===1440)await page.screenshot({path:resolve(out,'meter-'+w+'.png')})
 await page.locator('#meter').click()
 assert.equal(await page.locator('#meter').getAttribute('aria-pressed'),'false')
 await page.locator('#mode').click()
 await page.locator('#audio').click()
 assert(await page.locator('video').evaluate(v=>v.muted))
 await page.selectOption('#speed','.5')
 await page.locator('#replay').click()
 await page.waitForFunction(()=>!document.querySelector('video').paused&&document.querySelector('video').currentTime>.1)
 await page.locator('#play').click()
 assert(await page.locator('video').evaluate(v=>v.paused&&v.playbackRate===.5))
 if(w===1440||w===390){
   await page.selectOption('#speed','1')
   await page.locator('#replay').click()
   await page.waitForFunction(()=>document.querySelector('video').ended,{},{timeout:7000})
   assert.equal(await page.locator('#frame').textContent(),'f2323')
 }
 await page.locator('summary').click()
 assert(await page.locator('details p').first().isVisible())
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0)
 const refs=await page.locator('a').evaluateAll(all=>all.map(a=>a.href))
 if(links)for(const href of refs)assert(fs.statSync(fileURLToPath(href)).isFile(),href)
 assert.deepEqual(errors,[])
 result.push({width:w,height:h,start,addresses:refs.length,meterZoom:zoom,linksChecked:Boolean(links),seeks:w===1440||w===390?96:6,cuts:info,playback:true,errors})
 await ctx.close()
}
}finally{await b.close()}
console.log(JSON.stringify({status:'PASS',offline:true,tests:result},null,2))
