// Optional independent browser proof. Only local file URLs are opened.
import {fileURLToPath,pathToFileURL} from 'node:url'
import {join,resolve,dirname,relative,isAbsolute} from 'node:path'
import {createRequire} from 'node:module'
import {existsSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const here=dirname(fileURLToPath(import.meta.url))
const out=resolve(process.argv[2] || join(here,'final')), project=resolve(process.argv[3] || join(here,'../../../outputs/mars-colony-1000-days'))
const {chromium}=createRequire(join(project,'package.json'))('playwright-core')
const tmp=join(here,'.cache','browser');mkdirSync(tmp,{recursive:true})
process.env.TMPDIR=tmp
const read=p=>JSON.parse(readFileSync(join(out,p),'utf8'))
const hash=p=>createHash('sha256').update(readFileSync(join(out,p))).digest('hex')
const data=read('edit/index-cues.json'),events=data.references
assert.equal(hash('brief-30s.mp4'),data.sha256)
const launch=process.env.CHROME_BIN?{executablePath:process.env.CHROME_BIN}:{channel:'chrome'}
const browser=await chromium.launch({...launch,headless:true,args:['--disable-background-networking','--disable-extensions','--no-first-run','--disable-default-apps','--disable-sync','--metrics-recording-only']})
try {
  const context=await browser.newContext({offline:true,viewport:{width:1380,height:800},deviceScaleFactor:1})
  let page=await context.newPage()
  const errs=[]
  page.on('pageerror',ex=>errs.push(String(ex.name)))
  page.on('request',r=>{if(!/^(file:|data:)/.test(r.url()))errs.push('nonlocal request')})
  await page.goto(pathToFileURL(join(out,'index.html')).href)
  await page.waitForFunction(()=>document.querySelector('video').readyState>=2,null,{timeout:15000})
  await page.evaluate(()=>{
    const v=document.querySelector('video')
    if(v.requestVideoFrameCallback){window.observed=-1;function observe(t,m){window.observed=Math.round(m.mediaTime*24);v.requestVideoFrameCallback(observe)}v.requestVideoFrameCallback(observe)}
  })
  const clip=await page.evaluate(()=>{
    const v=document.querySelector('video');return [v.duration,v.videoWidth,v.videoHeight]
  })
  assert.deepEqual(clip,[30,1920,1080])
  assert.equal(await page.locator('button.cue').count(),8)
  const visible=async(f)=>{
    await page.waitForFunction(n=>{
      const v=document.querySelector('video')
      return !v.seeking && v.readyState>=2 && (window.observed===undefined||window.observed===n) && Math.floor(v.currentTime*24)===n && document.querySelector('#origin').innerText.indexOf('f'+n+'　')>=0
    },f,{timeout:9000})
    return await page.evaluate(f=>{
      const v=document.querySelector('video')
      return {target:f,presented:window.observed,t:Number(v.currentTime.toFixed(7)),visible:Math.floor(v.currentTime*24),source:document.querySelector('#origin').textContent,paused:v.paused}
    },f)
  }
  let visits=[]
  for (const [i,card] of events.entries()) {
    const item=page.locator('button.cue').nth(i)
    await item.click()
    const state=await visible(card.frame)
    assert.equal(state.source,'短片 f'+card.frame+'　正片 f'+card.src)
    assert.equal(await page.locator('#claim').innerText(),card.title)
    await page.locator('#field').click()
    await page.locator('dialog[open]').waitFor()
    assert.equal(await page.locator('#receipt').getAttribute('href'),card.file)
    assert.equal(await page.locator('#receipt-title').innerText(),card.proof.title)
    assert.deepEqual(await page.locator('#values dd').allInnerTexts(),card.proof.rows.map(v=>v[1]))
    if(i===6)await page.screenshot({path:join(tmp,'proof-evidence.jpg'),quality:91})
    if(i%2===0) await page.keyboard.press('Escape')
    else await page.locator('#close').click()
    await page.locator('dialog').waitFor({state:'hidden'})
    assert.equal(state.paused,true)
    visits.push(state)
    for(const [f] of card.links){
      if(await page.locator('#claim').innerText()!==card.title){await item.click();await visible(card.frame)}
      await page.locator('.marks button[data-f="'+f+'"]').click()
      visits.push(await visible(f))
    }
  }
  await page.keyboard.press('ArrowLeft');await visible(718)
  await page.locator('#play').click()
  await page.waitForFunction(()=>document.querySelector('#film').ended,null,{timeout:3000})
  await page.locator('#play').click()
  await page.waitForFunction(()=>{const v=document.querySelector('#film');return !v.paused&&v.currentTime>.22&&v.currentTime<2},null,{timeout:5000})
  await page.locator('#play').click()
  await page.locator('.cue').nth(6).click(); await visible(557)
  const hrefs=await page.$$eval('a[href]',ns=>ns.map(n=>n.getAttribute('href')))
  for(const p of hrefs){assert.ok(!isAbsolute(p)&&!p.includes('..')&&existsSync(join(out,p)),p)}
  const layouts=[]
  for(const [width,height] of [[1380,800],[1280,720],[1024,768],[815,920],[430,880],[390,844],[320,720]]){
    await page.setViewportSize({width,height})
    const d=await page.evaluate(()=>{
      let a=[...document.querySelectorAll('.controls,.cue,.source,#fact,.marks')].filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>n.className||n.id)
      return {width:innerWidth,fullWidth:document.documentElement.scrollWidth,fullHeight:document.documentElement.scrollHeight,
              player:Math.round(document.querySelector('video').getBoundingClientRect().width),overflow:a}
    })
    layouts.push(d)
    if([1380,390].includes(width)){
      await page.evaluate(()=>window.scrollTo(0,0))
      await page.screenshot({path:join(tmp,'proof-'+width+'.jpg'),quality:91})
      if(width===390){
        await page.evaluate(()=>window.scrollTo(0,document.documentElement.scrollHeight))
        await page.screenshot({path:join(tmp,'proof-bottom-390.jpg'),quality:91})
        await page.locator('.cue').nth(7).click();await visible(611);
        await page.locator('#field').click()
        assert.equal(await page.locator('dialog').evaluate(e=>e.scrollWidth<=e.clientWidth+1),true)
        await page.locator('#close').click()
      }
    }
  }
  assert.equal(errs.length,0)
  console.log(JSON.stringify(layouts))
  for(const d of layouts){assert.ok(d.fullWidth<=d.width,JSON.stringify(d));assert.deepEqual(d.overflow,[])}
  const report={result:'PASS',file:'index.html',sha256:hash('index.html'),browser:browser.version(),network:'offline',sourceCounts:{cards:8,moments:visits.length-8},observed:visits,errors:errs,layouts,
    methods:'The browser sought to each requested frame center and paused. The video clock and source labels were checked. Where supported, the browser also reported the actual video frame via requestVideoFrameCallback. Raw pixels are audited separately in accept.json.'}
  writeFileSync(join(out,'qa/index.json'),JSON.stringify(report,null,2)+'\n')
  console.log('PASS',visits.length,'offline visits')
}finally{
  await browser.close()
}
