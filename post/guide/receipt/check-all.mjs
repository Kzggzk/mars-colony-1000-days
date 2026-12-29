// Read a real user-selected directory, including the manifest, and verify its downloaded receipt against disk.
import {launch} from '../../../tools/launch.mjs'
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import {resolve,join,basename} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const [pagePath,folder,out]=process.argv.slice(2).map(p=>resolve(p))
const sha=b=>createHash('sha256').update(b).digest('hex')
const input=fs.readFileSync(join(folder,'SHA256SUMS'))
assert.equal(sha(input),'b767c4dd7f9191fdd981ccb333e4e59c2cc50eaf9eb09e923b2dfbecc9d7f32f')
const original=input.toString().trimEnd().split('\n').map(s=>[s.slice(66),s.slice(0,64)])
original.unshift(['SHA256SUMS',sha(input)])
assert.equal(original.length,601)
const b=await launch()
const data={kind:basename(folder)==='赤昼-完整归档'?'original':'restored',entry:sha(fs.readFileSync(pagePath)),browser:b.version(),network:0,errors:0}
try{
  const c=await b.newContext({viewport:{width:1440,height:960},offline:true,acceptDownloads:true})
  const p=await c.newPage()
  p.on('request',r=>{if(/^https?:/i.test(r.url()))data.network++})
  p.on('pageerror',e=>{data.errors++;console.log(e.message.slice(0,140))})
  p.on('console',m=>{if(m.type()==='error'){data.errors++;console.log(m.text().slice(0,140))}})
  await p.goto(pathToFileURL(pagePath).href)
  const [picker]=await Promise.all([p.waitForEvent('filechooser'),p.locator('#directory').click()])
  data.started=new Date().toISOString()
  await picker.setFiles(folder,{timeout:120000})
  await p.locator('#report').waitFor({state:'visible',timeout:1200000})
  data.finished=new Date().toISOString()
  data.wall=(Date.parse(data.finished)-Date.parse(data.started))/1000
  console.log(await p.locator('#verdict').innerText(),await p.locator('#progressText').innerText())
  const [report]=await Promise.all([p.waitForEvent('download'),p.locator('#report').click()])
  const buf=fs.readFileSync(await report.path())
  const r=JSON.parse(buf)
  assert.equal(r.status,'pass');assert.equal(r.mode,'archive')
  assert.equal(r.archiveSHA256,sha(input))
  assert.deepEqual(r.counts,{ok:601})
  assert.deepEqual([r.targets,r.records.length],[601,601])
  const h=createHash('sha256')
  data.bytes=0
  for(const [j,[name,digest]]of original.entries()){
    const x=r.records[j],n=fs.statSync(join(folder,name)).size
    assert.deepEqual(x,{name,status:'ok',hint:'',bytes:n,digest,path:name,expected:digest,expectedBytes:n})
    h.update(digest+'  '+name+'\n')
    data.bytes+=n
  }
  assert.equal(data.bytes,29432023359+input.length)
  assert.equal(await p.locator('#results .ok').count(),601)
  assert.equal(await p.locator('#progress').evaluate(x=>x.value),1)
  assert.equal(data.errors+data.network,0)
  Object.assign(data,{status:'PASS',files:600,sealBytes:input.length,extraNotRead:r.ignored,manifest:sha(input),orderedIncludingSeal:h.digest('hex'),check:sha(fs.readFileSync(new URL(import.meta.url)))})
  fs.writeFileSync(out,JSON.stringify(data,null,2)+'\n',{flag:'wx'})
  console.log('PASS',data.wall,data.bytes,data.extraNotRead)
} finally{await b.close()}
