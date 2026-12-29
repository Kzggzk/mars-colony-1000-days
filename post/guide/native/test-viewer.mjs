// Test an extracted 4K inspection page, using its independent frame ledger.
import fs from 'node:fs'
import {resolve,dirname} from 'node:path'
import {pathToFileURL,fileURLToPath} from 'node:url'
import {strict as assert} from 'node:assert'
import {createHash} from 'node:crypto'
import {launch} from '../../../tools/launch.mjs'
const [input,out,edition='master',linkTest='']=process.argv.slice(2)
const hash=b=>createHash('sha256').update(b).digest('hex')
const txt=fs.readFileSync(input,'utf8')
const data=JSON.parse(txt.split('<script id="record" type="application/json">')[1].split('</script>')[0])
assert.equal(data.edition,edition)
const fixed=[2251,2252,2255,2256,2265,2266,2287,2288,2289,2290,2299,2300]
const manifest=JSON.parse(fs.readFileSync('evidence/release/native/retake/frames.json'))
assert.equal(manifest.count,48)
const reference=JSON.parse(fs.readFileSync('data/state.json')).days
const rows=fs.readFileSync('post/guide/handoff/take/frames.csv','utf8').trim().split(/\r?\n/).slice(1)
const checks={edition,source:hash(fs.readFileSync(input)),local:data.local,frames:fixed,sizes:[],links:[]}
for(let j=0;j<12;j++){
 const r=data.scenes[j]
 assert.equal(r.f,fixed[j])
 for(let k=0;k<2;k++){
   const stamp=r.image[k],url=data.images[stamp.sha256]
   const isInline=url.startsWith('data:image/jpeg;base64,')
   if(!isInline)assert.equal(url,'frames/'+stamp.sha256+'.jpg')
   const bytes=isInline?Buffer.from(url.split(',')[1],'base64'):fs.readFileSync(resolve(dirname(input),url))
   assert.equal(hash(bytes),stamp.sha256)
   assert.equal(stamp.bytes,bytes.length)
 }
 assert.equal(r.inside,r.f>=2252&&r.f<2300)
 assert.equal(r.image[0].decoded!==r.image[1].decoded,r.inside)
}
fs.mkdirSync(out,{recursive:true})
const b=await launch()
checks.browser=b.version()
try{
for(const [w,h] of [[1440,960],[390,844],[768,718],[320,640]]){
 const touch=w<800
 const ctx=await b.newContext({offline:true,hasTouch:touch,viewport:{width:w,height:h}})
 const page=await ctx.newPage(),errors=[]
 page.setDefaultTimeout(8000)
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('network')})
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,120))})
 await page.goto(pathToFileURL(resolve(input)).href)
 const click=async s=>touch?await page.locator(s).tap():await page.locator(s).click()
 const confirm=async f=>{
  await page.waitForFunction(n=>document.body.dataset.loaded===String(n),f)
  const row=await page.evaluate(()=>{
   const t=id=>document.getElementById(id).textContent
   const boxes=[...document.querySelectorAll('.pic')].map(el=>{
    const img=el.querySelector('img')
    const a=el.getBoundingClientRect(),c=img.getBoundingClientRect()
    if(img.naturalWidth!==3840||img.naturalHeight!==2160||getComputedStyle(img).visibility!=='visible')throw Error('Missing picture')
    if(c.left>a.left+1||c.right<a.right-1||c.top>a.top+1||c.bottom<a.bottom-1)throw Error('Unfilled picture window')
    return [a.x,a.y,a.width,a.height,c.width/a.width]
   })
   return {tc:t('clock'),sol:t('sol'),bat:t('bat'),gen:t('gen'),load:t('load'),boxes,overflow:document.documentElement.scrollWidth-innerWidth}
  })
  const [,tc,s]=rows[f].split(',')
  const k=reference[Number(s)-1].ledger.energy
  assert.equal(row.tc,tc);assert.equal(row.sol,'SOL '+s)
  for(const [key,prop]of [['bat','close'],['gen','produced'],['load','demand']])assert.equal(Number(row[key].replaceAll(',','')),Number(k[prop].toFixed(1)))
  assert.ok(row.overflow<=1)
  return row.boxes
 }
 const base=await confirm(2266)
 const visible=await page.locator('a').evaluateAll(els=>els.map(e=>e.href))
 if(linkTest)for(const f of visible)assert.ok(fs.statSync(fileURLToPath(f)).isFile())
 if(!checks.links.length)checks.links=visible.map(f=>decodeURIComponent(f.split('/').at(-1)))
 await page.screenshot({path:resolve(out,w+'-full.png'),fullPage:true})
 await click('#closeup')
 const zoom=await confirm(2266)
 assert.ok(zoom[0][4]>=1.5&&zoom[1][4]>5)
 await page.screenshot({path:resolve(out,w+'-lamps.png'),fullPage:true})
 const counts=[]
 for(let g=0;g<6;g++){
  await click('#steps button:nth-child('+(g+1)+')')
  for(const d of [1,0]){
   if(!d)await click('#before')
   const f=fixed[g*2+d]
   const boxes=await confirm(f)
   assert.ok(boxes[0][4]>1&&boxes[1][4]>1)
   assert.ok(Math.abs(boxes[0][4]-boxes[1][4])>.05||[2251,2300].includes(f))
   if(f===2288||f===2265)await page.screenshot({path:resolve(out,w+'-'+f+'.png'),fullPage:true})
   counts.push(f)
  }
 }
 await click('#fit');await confirm(2299)
 await page.keyboard.press('ArrowRight');await confirm(2300)
 await page.keyboard.press('ArrowLeft');await confirm(2299)
 await click('.frames figure:nth-child(2) button')
 const solo=await confirm(2299)
 assert.ok(Math.abs(solo[0][4]-1)<.01&&Math.abs(solo[1][4]-4)<.01)
 await page.keyboard.press('Escape')
 await click('#proof summary')
 assert.equal(await page.locator('#digests tr').count(),8)
 await confirm(2299)
 const hashes=await page.locator('#digests tr code').allTextContents()
 assert.deepEqual(hashes.slice(-3),[data.original,data.insert,data.result])
 assert.equal(hashes[2],data.scenes[10].pcm)
 await page.evaluate(()=>{for(const e of document.querySelectorAll('#steps button'))e.click()})
 await confirm(2300)
 assert.deepEqual(errors,[])
 checks.sizes.push({w,h,touch,checked:counts.length,full:base,zoom,allHashes:hashes.length,noNetwork:true,noErrors:true})
 await ctx.close()
}
checks.status='PASS'
fs.writeFileSync(resolve(out,'result.json'),JSON.stringify(checks,null,2)+'\n')
console.log('PASS',edition,checks.local,checks.sizes.map(n=>n.checked),checks.source)
}finally{await b.close()}
