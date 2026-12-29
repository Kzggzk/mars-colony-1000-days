import {launch} from '../../tools/launch.mjs'
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const [local,paper,output,dir]=process.argv.slice(2)
assert(dir,'usage: node post/guide/paper.mjs local.html paper.html output.pdf qa-directory')
mkdirSync(dir,{recursive:true})
const browser=await launch()
try{
 const ctx=await browser.newContext({offline:true,viewport:{width:794,height:1123}})
 const page=await ctx.newPage(),errors=[],checks=[]
 page.on('pageerror',err=>errors.push(String(err)))
 page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('network')})
 await page.emulateMedia({media:'print'})
 await page.setContent(readFileSync(paper,'utf8'))
 await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()))})
 const print=await page.evaluate(()=>({
    links:[...document.links].map(a=>a.href),
    stills:[...document.images].filter(i=>i.naturalWidth===960&&i.naturalHeight===540).length,
    end:document.querySelector('.foot').getBoundingClientRect().bottom,
    breaks:[...document.querySelectorAll('article')].map(el=>el.offsetHeight),
    width:document.documentElement.scrollWidth
 }))
 assert.equal(print.stills,13)
 assert.equal(print.links.length,29)
 assert(print.links.every(x=>x.startsWith('https://github.com/Kzggzk/mars-colony-1000-days/')))
 await page.screenshot({path:join(dir,'sheet.png'),fullPage:true})
 await page.pdf({path:output,printBackground:true,preferCSSPageSize:true,displayHeaderFooter:false,tagged:true})
 await page.emulateMedia({media:'screen'})
 await page.goto(pathToFileURL(resolve(local)).href)
 for(const [width,height]of [[1280,930],[800,820],[390,844],[320,640]]){
   await page.setViewportSize({width,height})
   const scroll=await page.evaluate(()=>document.documentElement.scrollWidth)
   assert(scroll<=width)
   for(const c of await page.locator('article').all()){
     const field=await c.evaluate(el=>{
       const proof=el.querySelector('.proof').getBoundingClientRect(), title=el.querySelector('.note strong').getBoundingClientRect(),day=el.querySelector('.day').getBoundingClientRect()
       return {title:el.querySelector('.note strong').textContent,k:el.id,
          overlap:proof.left<Math.max(day.right,title.right)&&proof.bottom>title.top&&proof.top<title.bottom}
     })
     assert(!field.overlap)
     await c.locator('.proof').click()
     assert.equal(await page.locator('dialog h2').textContent(),field.title)
     assert((await page.locator('dialog #copy b').count())>0)
     assert.equal(await page.locator('dialog .pop a').first().getAttribute('href'),await c.locator('.scene').getAttribute('href'))
     assert(await page.evaluate(()=>{const d=document.querySelector('dialog');return d.scrollWidth<=d.clientWidth+1}))
     await page.locator('#close').click()
   }
   await page.evaluate(()=>window.scrollTo(0,0))
   await page.screenshot({path:join(dir,'local-'+width+'.jpg'),quality:88})
   checks.push({width,height,scroll,dialogChecks:13})
 }
 const report={print,checks,errors}
 writeFileSync(join(dir,'sheet.json'),JSON.stringify(report,null,2)+'\n')
 console.log(JSON.stringify([print.width,print.end,print.breaks,checks.length,errors]))
 assert.equal(errors.length,0)
 assert(print.width<=794 && print.end<=1109)
}finally{await browser.close()}
