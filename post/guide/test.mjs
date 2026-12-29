/* Exercise the packaged entry in an offline, independent local browser context. */
import {launch} from '../../tools/launch.mjs'
import {resolve,dirname} from 'node:path'
import {pathToFileURL,fileURLToPath} from 'node:url'
import fs from 'node:fs'
import {strict as assert} from 'node:assert'
import {createHash} from 'node:crypto'
const entry=resolve(process.argv[2]),out=resolve(process.argv[3]||'.cache/guide-tests')
fs.mkdirSync(out,{recursive:true})
const digest=b=>createHash('sha256').update(b).digest('hex')
const html=fs.readFileSync(entry,'utf8')
const M=JSON.parse(html.split('const M=')[1].split(';\nconst $')[0])
const state=JSON.parse(fs.readFileSync(new URL('../../data/state.json',import.meta.url),'utf8'))
for (const [i,d] of state.days.entries()) assert.deepEqual(M.days[i],[d.population,d.beds,d.moduleCount,d.mature,...['oxygen','water','food','energy'].map(k=>d.ledger[k].close)])
assert.equal(M.days.length,1000)
const observations={entry:digest(html),links:M.links.files.length,cues:[],sizes:[],checks:[]}
const browser=await launch()
const err=[],traffic=[]
try{
 const ctx=await browser.newContext({viewport:{width:1360,height:870},deviceScaleFactor:1,offline:true})
 const page=await ctx.newPage()
 page.on('pageerror',e=>err.push(e.message))
 page.on('request',r=>{if(/^https?:/i.test(r.url()))traffic.push(r.url())})
 const url=pathToFileURL(entry)
 await page.addInitScript(()=>{Object.defineProperty(navigator,'clipboard',{configurable:true,value:{async writeText(s){window.copied=s}}})})
 const waitVideo=async()=>page.waitForFunction(()=>document.querySelector('#player').readyState>=2&&!document.querySelector('#player').seeking,null,{timeout:18000})
 const get=sel=>page.locator(sel).textContent()
 const press=sel=>page.locator(sel).click({timeout:3500})
 const attr=(sel,k='href')=>page.locator(sel).getAttribute(k)
 const exact=async(n,short=false)=>{
  await waitVideo()
  const src=short?M.short[n]:n,s=M.clock[src],d=M.days[s-1]
  const r=await page.evaluate(()=>{const q=id=>document.getElementById(id);return {t:q('player').currentTime,frame:+q('position').value,view:q('readout').textContent,sol:q('day').textContent,people:q('people').textContent,b:['oxygen','water','food','energy'].map(k=>q(k).textContent),play:!q('player').paused}})
  assert.equal(r.play,false);assert.equal(Math.floor(r.t*24+.0001),n);assert.equal(r.frame,n)
  assert.equal(r.sol,'SOL '+String(s).padStart(4,'0'))
  assert.equal(r.people,d[0]+' 人 · '+d[2]+' 模块')
  assert.ok(r.view.endsWith('f'+src));assert.equal(await attr('#same'),M.links.pages[0]+'#frame='+src)
  assert.deepEqual(r.b,d.slice(4).map(n=>new Intl.NumberFormat('zh-CN',{maximumFractionDigits:1}).format(n)))
 }
 await page.goto(url.href);await waitVideo()
 assert.equal(await page.locator('#player').evaluate(v=>v.duration),144)
 await exact(0)
 for(const [width,height]of [[1360,870],[1024,768],[844,390],[390,844],[320,640]]){
   await page.setViewportSize({width,height})
   const layout=await page.evaluate(()=>{const box=id=>document.getElementById(id).getBoundingClientRect();return {width:innerWidth,overflow:document.documentElement.scrollWidth-innerWidth,cut:[...document.querySelectorAll('.step,.file,.live>div,.ctrl,.column,.notes,.header')].filter(a=>a.scrollWidth>a.clientWidth+1).map(a=>a.className||a.tagName),video:Math.round(box('player').width),full:box('full').right}})
   observations.sizes.push(layout)
   await page.screenshot({path:resolve(out,'start-'+width+'.jpg'),quality:89})
   if(width===1360)await page.screenshot({path:resolve(out,'index.jpg'),fullPage:true,quality:87})
   assert.ok(layout.full<=width&&layout.overflow<=1,JSON.stringify(layout))
   await press('#nextCue');await exact(M.claims[1].f)
   await press('#prevCue');await exact(M.claims[0].f)
   await page.goto('about:blank');await page.goto(url.href);await waitVideo()
 }
 await page.setViewportSize({width:1360,height:870})
 for(const [i,c]of M.claims.entries()){
   await press('#cues button:nth-child('+(i+1)+')')
   await exact(c.f)
   assert.equal(await get('#claim'),c.title)
   assert.equal(await attr('#proof'),M.links.root+c.proof)
   assert.equal(await attr('#ledger'),M.links.pages[0]+'#sol='+c.sol+'&tab=life&loop='+c.loop)
   assert.equal(await attr('#trial'),c.trial?M.links.pages[1]+'#'+c.trial:M.links.pages[0]+'#frame='+c.f)
   if(c.ref)assert.equal(await attr('#ref'),c.ref[1])
   await press('#proof')
   assert.ok(await page.locator('#inspect').isVisible())
   assert.equal(await page.locator('#balances td').count(),44)
   const expectedCells=c.values.flat().map(x=>x===null?'未设上限':new Intl.NumberFormat('zh-CN',{maximumFractionDigits:4,useGrouping:false}).format(x))
   assert.deepEqual(await page.locator('#balances td').allTextContents(),expectedCells)
   const doc=fs.readFileSync(resolve(dirname(entry),M.links.root,c.proof))
   assert.equal(digest(doc),c.head)
   assert.deepEqual(c.evidence.map(([n])=>doc.toString().split(/\r?\n/)[n-1]),c.evidence.map(([n,t])=>t))
   const d=state.days[c.sol-1]
   assert.deepEqual(c.values,['open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall','cap'].map(key=>['oxygen','water','food','energy'].map(loop=>d.ledger[loop][key])))
   if(c.k==='food')await page.screenshot({path:resolve(out,'proof.jpg'),quality:91})
   await press('#return')
   await press('#copy')
   const text=await page.evaluate(()=>window.copied)
   assert.ok(text.includes(c.title)&&text.includes(c.scope)&&text.includes(c.proof))
   await press('#back');await exact(c.f-1)
   await page.keyboard.press('ArrowRight');await exact(c.f)
   observations.cues.push([c.k,c.f,c.sol,c.proof])
   if(c.k==='power')await page.screenshot({path:resolve(out,'power.jpg'),quality:91})
 }
 const follow={grow:[494],mine:[960,1056],gas:[1656,1680],pad:[1968],power:[2137,2266,2288],water:[2635],food:[2682],pov:[3088,3124,3125],last:[3366]}
 let linked=0
 for(const [n,c]of M.claims.entries()){
  await press('#cues button:nth-child('+(n+1)+')')
  const q=follow[c.k]||[];assert.equal(await page.locator('#compare button').count(),q.length)
  for(const [i,f]of q.entries()){
    await press('#compare button:nth-child('+(i+1)+')');await exact(f)
    assert.equal(await get('#claim'),c.title);assert.equal(await get('#ledger'),'查第 '+c.sol+' 日收支 ↗');linked++
  }
 }
 observations.relatedFrames=linked
 const set=async n=>page.locator('#position').evaluate((r,n)=>{r.value=n;r.dispatchEvent(new Event('input'))},n)
 for(const [n,label,day]of [[551,'关联查证',40],[552,'前段回看',40],[2328,'前段回看',636],[3143,'关联查证',967],[3144,'关联查证',1000],[3189,'关联查证',1000],[3264,'本镜查证',1000]]){
   await set(n);await exact(n);assert.ok((await get('#cueNo')).endsWith(label+' SOL '+('0000'+day).slice(-4)))
 }
 await set(3455);await exact(3455);await press('#next');await exact(3455)
 await press('#short');await waitVideo()
 assert.equal(await page.locator('#player').evaluate(v=>v.duration),30)
 await press('#mute');await press('#start');await page.waitForFunction(()=>+document.getElementById('position').value>=8)
 await press('#play');assert.ok(await page.locator('#player').evaluate(v=>v.paused&&v.muted))
 for(const n of [0,1,29,120,370,495,705,719]){await set(n);await exact(n,true)}
 await page.setViewportSize({width:390,height:844});await set(368);await exact(368,true)
 assert.match(await get('#claim'),/放行/);assert.match(await get('#cueNo'),/0967/);assert.match(await get('#day'),/0967/)
 await page.evaluate(()=>document.querySelector('#stage').scrollIntoView())
 await page.screenshot({path:resolve(out,'brief-368.jpg'),quality:88})
 for(const n of [452,453,462,475,486,501,520,527,528]){
   await set(n);await exact(n,true)
   assert.match(await get('#claim'),n===452?/放行/:/空床/)
   assert.match(await get('#cueNo'),n===452?/关联查证 SOL 0967/:n<528?/关联查证 SOL 1000/:/本镜查证 SOL 1000/)
   if(n===486)await page.screenshot({path:resolve(out,'brief-486.jpg'),quality:88})
 }
 await page.setViewportSize({width:1360,height:870})
 await set(719);await exact(719,true)
 await press('#jump');await waitVideo();assert.equal(await attr('#long','aria-pressed'),'true')
 await press('#short');await press('#long');await waitVideo();await press('#start')
 await page.waitForFunction(()=>+document.getElementById('position').value>=6)
 await press('#play')
 const local=await page.locator('a[href]').evaluateAll(a=>a.map(x=>x.href).filter(t=>t.startsWith('file:')))
 for(const u of local)assert.ok(fs.existsSync(fileURLToPath(u)),decodeURI(u))
 for(const f of M.links.files)assert.equal(fs.statSync(resolve(dirname(entry),f.h)).size,f.b)
 for(const g of ['全部',...new Set(M.links.files.map(f=>f.c))]){
   await page.locator('#filters button').filter({hasText:g}).click()
   assert.equal(await page.locator('.file:visible').count(),M.links.files.filter(f=>g==='全部'||f.c===g).length)
 }
 await page.evaluate(()=>{Object.defineProperty(navigator,'clipboard',{value:null});document.execCommand=()=>false})
 await press('#copy');assert.ok(await page.locator('#dialog').isVisible());await press('#close')
 for(const [hash,f] of [['#frame=2137',2137],['#cue=food',2750],['#brief=1&frame=703',703]]){
   await page.goto('about:blank');await page.goto(url.href+hash);await exact(f,hash.includes('brief'))
 }
 observations.checks=['1000 exact source rows','offline','native video playback x2','frame seek','portrait and landscape windows','source cut mapping','13 copy payloads via mock and manual fallback','local link targets','filter counts','direct links']
 assert.deepEqual(traffic,[]);assert.deepEqual(err,[])
 observations.errors=err;observations.network=traffic;observations.result='PASS'
 fs.writeFileSync(resolve(out,'receipt.json'),JSON.stringify(observations,null,2)+'\n')
 console.log('PASS',observations.links,observations.cues.length,observations.sizes.map(s=>s.cut))
}finally{await browser.close()}
