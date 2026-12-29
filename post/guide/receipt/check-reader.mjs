// Test only the published UI using a headless offline browser. No private or device-specific values in the receipt.
import {launch} from '../../../tools/launch.mjs'
import {join,resolve,basename,dirname} from 'node:path'
import {pathToFileURL,fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import {execFileSync} from 'node:child_process'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const [entry,arch,restore,out]=process.argv.slice(2).map(x=>resolve(x))
const root=resolve(dirname(fileURLToPath(import.meta.url)),'../../..')
const evidence=join(root,'evidence/release/receipt')
const read=x=>JSON.parse(fs.readFileSync(x))
const hash=x=>createHash('sha256').update(x).digest('hex')
const expected=read(join(evidence,'packing/archive-600.json'))
const groups=read(join(evidence,'packing/group-check.json')).groups
const list=read(join(restore,'red-day-catalog.json'))
const bytes=fs.readFileSync(entry)
const parsed=JSON.parse(bytes.toString().split('const model=')[1].split(';\nconst workerBody=')[0])
assert.deepEqual(parsed.archive,expected.map(x=>({p:x.path,h:x.sha256,b:x.bytes,g:x.group})))
const m=parsed.local
const known=parsed.assets
assert.equal(known.length,216)
assert.equal(known.reduce((a,y)=>a+y.b,0),30037110914)
const start=new Date()
const b=await launch()
const errors=[],network=[],external=new Set(),internal=new Set()
const stats={kind:m?'local':'public',started:start.toISOString(),entry:hash(bytes),browser:b.version(),groups:{},states:[],screens:[],cases:[],modes:{},checks:[],metas:0}
const reportDir=dirname(out)
const tmp=fs.mkdtempSync(join(reportDir,'sample-'))
const testFile=join(arch,'research/evidence/04/prefix.json')
const notThat=join(arch,'research/evidence/milestones/0250/prefix.json')
const bad=Buffer.from(fs.readFileSync(testFile));bad[bad.length-1]^=1
assert.equal(bad.length,fs.statSync(notThat).size)
const member=name=>join(arch,name)
const links=async p=>{
  const urls=await p.locator('a[href]').evaluateAll(a=>a.map(x=>[x.getAttribute('href'),x.href]))
  for(const [raw,u]of urls) {
    if(raw.startsWith('#')){assert.equal(await p.locator(raw).count(),1);continue}
    if(u.startsWith('file:')){
      assert(m)
      const name=fileURLToPath(u)
      assert(fs.statSync(name).isFile(),basename(name))
      internal.add(name)
    }else{
      const k=new URL(u)
      assert.equal(k.origin,'https://github.com')
      assert(k.pathname.startsWith('/Kzggzk/mars-colony-1000-days'))
      if(k.pathname.includes('/releases/download/')){
        const item=known.find(x=>x.p===decodeURIComponent(basename(k.pathname)))
        assert(item)
        assert.equal(k.pathname.split('/').at(-2),['clean','master','shared'].includes(item.g)?'masters-v1.0.0':'v1.0.0')
      }
      external.add(u)
    }
  }
}
const groupButton=(p,g)=>p.locator('[data-group="'+g+'"]')
const tabs=(p,g)=>p.locator('[data-tab="'+g+'"]')
async function result(p){
  await p.locator('#report').waitFor({state:'visible',timeout:60000})
  const [d]=await Promise.all([p.waitForEvent('download'),p.locator('#report').click()])
  const obj=read(await d.path())
  assert.equal(obj.archiveSHA256,list.checksum)
  assert(!JSON.stringify(obj).includes(tmp))
  assert([...(await p.locator('#results .result').all())].length===obj.records.length)
  await d.delete()
  return obj
}
async function input(p,button,values){
  const [op]=await Promise.all([p.waitForEvent('filechooser'),p.locator(button).first().click()])
  await op.setFiles(values)
}
async function files(p,name,sel,v,expectedStatus,expectedCounts) {
  await input(p,sel,v)
  const r=await result(p)
  assert.equal(r.status,expectedStatus,name)
  assert.deepEqual(r.counts,expectedCounts,name)
  stats.cases.push({name,status:r.status,counts:r.counts})
  await p.locator('#clear').click()
  assert(!(await p.locator('#run').isVisible()))
  return r
}
const desk={width:1440,height:960}
async function layout(p){
  await p.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))})
  const d=await p.evaluate(()=>{
    const candidates=[...document.querySelectorAll('button,a,h1,h2,h3,.buttons,.file-head,.path,.hash,.sizes,textarea,summary,code,p,div,small,header,nav')]
    return {body:document.documentElement.scrollWidth,inner:innerWidth,clip:candidates.filter(n=>n.clientWidth&&n.scrollWidth>n.clientWidth+2).map(n=>n.id||n.className||n.tagName).slice(0,9),cmd:document.querySelector('#command').scrollHeight-document.querySelector('#command').clientHeight}
  })
  assert(d.body<=d.inner,JSON.stringify(d));assert.equal(d.clip.length,0,JSON.stringify(d));assert(d.cmd<=2,JSON.stringify(d))
}
async function visit(c){
  const p=await c.newPage()
  p.on('pageerror',e=>{errors.push(e.message)})
  p.on('console',e=>{if(e.type()==='error')errors.push(e.text().slice(0,130))})
  p.on('request',r=>{if(/^https?:/i.test(r.url()))network.push(r.url())})
  await p.goto(pathToFileURL(entry).href)
  assert.equal(await p.locator('header').count(),1)
  assert.equal(await p.locator('#groups button').count(),8)
  return p
}
function runList(line,group,only){
  const args=['-IBS','restore-release.py','list',group,...(only?['--only',only]:[])]
  assert.equal(line,'python3 '+args.join(' '))
  const [stamp,s]=execFileSync('python3',args,{cwd:restore,encoding:'utf8'}).trim().split('\n')
  assert.equal(stamp,'清单 SHA-256 026013fba52f685c57971e15cec182a9eb91c8738a66883f4e982aef47eadc3e')
  const [,n,m,size]=s.match(/^成品 (\d+) 件，下载文件 (\d+) 个，合计 (\d+) 字节。$/)
  stats.metas++
  return [Number(n),Number(m),Number(size)]
}
const add=(name,bytes)=>({name,mimeType:'application/octet-stream',buffer:bytes})
try{
  const ctx=await b.newContext({viewport:desk,offline:true,acceptDownloads:true})
  // Inject only a clipboard stand-in. This must not create any system pasteboard entries.
  await ctx.addInitScript(()=>{Object.defineProperty(navigator,'clipboard',{value:{writeText:async value=>{window.testCopied=value}}})})
  const p=await visit(ctx)
  for(const [g,x] of Object.entries(groups)){
    await groupButton(p,g).click()
    assert.equal(await groupButton(p,g).getAttribute('aria-pressed'),'true')
    const subset=list.items.filter(r=>r.group===g)
    const only=['movies','source','editing','research'].includes(g)?subset.map(q=>q.path):[]
    const tests=['',...only]
    for(const name of tests){
      if(name)await p.locator('#pick').selectOption(name)
      const lines=(await p.locator('#command').inputValue()).split('\n')
      const [count,parts,size]=runList(lines[0],g,name)
      if(!name)assert.deepEqual([count,parts,size],[x.mergedItems,x.transportObjects,x.transportBytes])
      else assert.equal(count,1)
      const info=await p.locator('#byteInfo').innerText()
      assert(info.startsWith(size.toLocaleString('en-US')+' B · '+parts+' 个下载文件'))
      const commands=['fetch','verify'].map(k=>'python3 -IBS restore-release.py '+k+' '+g+(name?' --only '+name:'')+' --dir ../red-day')
      if(g==='master'||g==='clean')commands.push(...['verify '+g,'join '+g+' --out ../movies'].map(s=>'python3 -IBS ../red-day/母版分卷/join-masters.py '+s))
      assert.deepEqual(lines.slice(1),commands)
      await p.locator('#copy').click()
      assert.equal(await p.evaluate(()=>window.testCopied),lines.join('\n'))
      assert.equal(await p.locator('#copied').innerText(),'已复制')
      await links(p)
      await p.locator('#os').selectOption('py -3')
      assert.deepEqual((await p.locator('#command').inputValue()).split('\n'),lines.map(l=>l.replace(/^python3 /,'py -3 ')))
      await p.locator('#os').selectOption('python3')
    }
    stats.groups[g]={selections:tests.length,verified:x.mergedItems,download:x.transportObjects,bytes:x.transportBytes}
  }
  stats.checks.push('run standard-library list for every displayed choice','two command formats, clipboard payloads and link destinations')
  for(const k of Object.keys(m?{archive:1,assets:1,whole:1,outer:1}:{archive:1,assets:1,whole:1})){
    await tabs(p,k).click()
    const values=[]
    while(true){
      values.push(...await p.locator('.listrow').evaluateAll(a=>a.map(r=>[r.querySelector('.path').textContent.replace(/ ↗$/,''),r.querySelector('.hash').textContent,r.querySelector('.sizes').textContent])))
      await links(p)
      if(await p.locator('#next').isDisabled())break
      await p.locator('#next').click()
    }
    assert.deepEqual(values,parsed[k].map(x=>[x.p,x.h,x.b.toLocaleString('en-US')+' B']))
    stats.modes[k]=values.length
    if(values.length>12){await p.locator('#prev').click();assert.equal(await p.locator('#next').isDisabled(),false)}
  }
  await tabs(p,'archive').click()
  const search=p.locator('#search')
  const find=async term=>{await search.fill(term);return p.locator('.listrow').count()}
  assert.equal(await find('接片与复算.zip'),1)
  await p.locator('.listrow button').first().click()
  assert.equal(await p.evaluate(()=>window.testCopied),expected[599].sha256)
  assert.equal(await find(expected[99].sha256.slice(0,20).toUpperCase()),1)
  assert.equal(await find('只有错例才有这个名字'),0)
  await p.locator('#reset').click()
  assert.equal(await find('SOL1000-master.mov.061'),1)
  assert.equal(await find(''),12)
  stats.checks.push('all pages, both directions, exact order and lengths','search by filename, last volume and digest prefix')
  await files(p,'recognised names','#choose',[testFile,notThat,join(arch,'SHA256SUMS'),join(restore,'restore-release.py')],'pass',{ok:4})
  const archiveSeal=await files(p,'archive seal','#choose',member('SHA256SUMS'),'pass',{ok:1})
  assert.equal(archiveSeal.records[0].hint,'600 行归档总表')
  const auxiliary=await files(p,'other file with exactly the same filename','#choose',add('SHA256SUMS',fs.readFileSync(join(root,'evidence/release/delivery/inventory/transfer.sha256'))),'pass',{ok:1})
  assert.equal(auxiliary.records[0].hint,'67 行运输辅助表')
  await files(p,'last byte changed','#choose',add('prefix.json',bad),'check',{sha:1})
  await files(p,'renamed but equal','#choose',add('different.dat',fs.readFileSync(testFile)),'check',{alias:1})
  await files(p,'unlisted or wrong length','#choose',[add('never-in-list.bin',Buffer.from([1,2,3])),add('red-day-brief.mp4',Buffer.from([3,2]))],'check',{unknown:1,size:1})
  await files(p,'zero bytes','#choose',add('empty.out',Buffer.alloc(0)),'check',{unknown:1})
  await find('research/evidence/04/prefix.json')
  await files(p,'same name and length at wrong path','.listrow button:nth-child(2)',notThat,'check',{sha:1})
  await files(p,'bound row and correct input','.listrow button:nth-child(2)',testFile,'pass',{ok:1})
  await files(p,'bound row and wrong length','.listrow button:nth-child(2)',add('prefix.json',bad.subarray(1)),'check',{size:1})
  await files(p,'named report injection renders as text','#choose',add('<b>file.txt',Buffer.from('123')),'check',{unknown:1})
  const fixture=fs.mkdtempSync(join(tmp,'directory-'))
  fs.copyFileSync(join(arch,'SHA256SUMS'),join(fixture,'SHA256SUMS'))
  fs.mkdirSync(join(fixture,'research/evidence/04'),{recursive:true})
  fs.copyFileSync(notThat,join(fixture,'research/evidence/04/prefix.json'))
  fs.writeFileSync(join(fixture,'other.txt'),'extra')
  const partial=await files(p,'missing, additional and same-size swapped','#directory',fixture,'check',{ok:1,sha:1,missing:599})
  assert.equal(partial.ignored,1)
  fs.writeFileSync(join(fixture,'SHA256SUMS'),'bad')
  await files(p,'substituted manifest','#directory',fixture,'check',{size:1,sha:1,missing:599})
  await input(p,'#choose',member('red-day-source.zip'))
  await p.waitForFunction(()=>document.getElementById('progress').value>0)
  await p.locator('#cancel').click()
  const stopped=await result(p)
  assert.equal(stopped.status,'cancelled')
  stats.cases.push({name:'interrupted after positive progress',status:stopped.status})
  await files(p,'new selection after cancel','#choose',member('red-day-brief.mp4'),'pass',{ok:1})
  assert(!await p.locator('#run').isVisible())
  stats.checks.push('non-overwriting JSON reports','interrupt, read next input and clear')
  await search.fill('')
  for(const [width,height]of [[320,720],[390,844],[640,375],[768,1024],[820,620],[1024,768],[1440,960]]){
    await p.setViewportSize({width,height})
    await groupButton(p,'clean').click()
    await layout(p)
    await groupButton(p,'research').click()
    await p.locator('#pick').selectOption('red-day-critique.zip')
    await layout(p)
    await tabs(p,'assets').click()
    await find('part040')
    assert.equal(await p.locator('.listrow').count(),1)
    await layout(p)
    await search.fill('');await tabs(p,'archive').click()
    await groupButton(p,'start').click()
    await layout(p)
    stats.screens.push([width,height])
  }
  await ctx.close()
  const denial=await b.newContext({viewport:{width:390,height:844},offline:true,hasTouch:true})
  await denial.addInitScript(()=>{Object.defineProperty(navigator,'clipboard',{value:{writeText:async()=>{throw Error('denied')}}});document.execCommand=()=>false})
  const d=await visit(denial)
  await groupButton(d,'movies').tap()
  await d.locator('#pick').selectOption('red-day-1080p.mp4')
  await d.locator('#copy').tap()
  assert.equal(await d.locator('#command').evaluate(t=>t.selectionEnd-t.selectionStart===t.value.length),true)
  await d.locator('#quick button').tap()
  await d.locator('.listrow button').first().tap()
  assert.equal(await d.locator('#copyFallback').inputValue(),expected.find(x=>x.path==='red-day-1080p.mp4').sha256)
  assert(await d.locator('#copyFallback').isVisible())
  assert(await d.locator('#copyFallback').evaluate(t=>t.selectionEnd-t.selectionStart===64))
  await layout(d)
  await denial.close()
  stats.checks.push('touch simulation and manual selection on both clipboard failures')
  stats.localTargets=internal.size;stats.externalDestinations=external.size
  assert.deepEqual(errors,[]);assert.deepEqual(network,[])
  stats.errors=0;stats.network=0
  stats.finished=new Date().toISOString()
  stats.status='PASS'
  stats.script=hash(fs.readFileSync(new URL(import.meta.url)))
  fs.writeFileSync(out,JSON.stringify(stats,null,2)+'\n',{flag:'wx'})
  console.log('PASS',stats.kind,stats.metas,stats.localTargets,stats.cases.length,stats.screens.length)
}finally{
  await b.close()
  if(tmp.startsWith(join(reportDir,'sample-')))fs.rmSync(tmp,{recursive:true,force:true})
}
