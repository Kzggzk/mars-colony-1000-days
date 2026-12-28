// Additional independent capture for new picture locks. Never writes to either reference file.
import {strict as assert} from 'node:assert'
import {chromium} from 'playwright-core'
import {build} from 'esbuild'
import {readFileSync,mkdirSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {resolve} from 'node:path'
import {createHash} from 'node:crypto'
const here=fileURLToPath(new URL('.',import.meta.url)),base=resolve(here,'../..')
const state=JSON.parse(readFileSync(resolve(base,'data/state.json')))
const hash=b=>createHash('sha256').update(b).digest('hex')
const code=await build({stdin:{resolveDir:here,contents:`
  import * as THREE from 'three'
  import {createStage} from '../../ui/render.js'
  window.expose=(data,n)=>{
    const el=document.createElement('canvas')
    document.body.appendChild(el)
    const s=createStage(el,data,{msaa:n,cinema:true})
    s.resize(3840,2160)
    if (s.world.finish!=='B') throw Error('default finish')
    window.snap=([frame,finish])=>{
      if(finish) s.world.setFinish(finish)
      s.draw(frame,{mode:'film'})
      if (s.world.finish!==(finish||'B')) throw Error('wrong variant')
      return el.toDataURL().split(',')[1]
    }
    return s.renderer
  }`},format:'iife',bundle:true,write:false})
const frames=[21,71,72,329,566,2006,2252,2897,3034,3168,3358,3384]
const temp=resolve(base,'.cache/coat-witness')
mkdirSync(temp,{recursive:true})
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    args:['--use-angle=metal','--enable-webgl','--enable-gpu','--ignore-gpu-blocklist','--disable-sync','--disable-component-update','--no-first-run'],env:{...process.env,TMPDIR:temp}})
const errors=[]
const out={study:'Final 2x control + 4x production, no ID helper or lookup tables injected',old:'ad49997, separate references.json',A:{},B:{},lateB:{},ordered4:{},browser:browser.version(),errors}
async function expose(samples,order){
  const p=await browser.newPage({offline:true,viewport:{width:800,height:450}})
  p.on('pageerror',e=>errors.push(String(e)))
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,140))})
  await p.addScriptTag({content:code.outputFiles[0].text})
  out.renderer=await p.evaluate(([d,n])=>window.expose(d,n),[state,samples])
  for(const [f,finish,k]of order){
    const value=await p.evaluate(x=>window.snap(x),[f,finish])
    const fingerprint=hash(Buffer.from(value,'base64'))
    if(k==='instantB')out.instantB=fingerprint
    else if(k==='rewind')assert.equal(out.B[f],fingerprint)
    else out[k][f]=fingerprint
    assert.deepEqual(errors,[])
  }
  await p.close()
}
try{
  await expose(2,[[3358,null,'instantB']])
  await expose(2,[...frames.flatMap(f=>[[f,'B','B'],[f,'A','A']]),[3358,'B','rewind']])
  await expose(4,frames.map(f=>[f,null,'ordered4']))
  const source=JSON.parse(readFileSync(resolve(base,'evidence/release/plates/final-4k.json')))
  out.productionFrames=frames.map(f=>({frame:f,identical:out.ordered4[f]===source.rows[f][3]}))
  console.log(JSON.stringify(out,null,2))
  assert.ok(out.productionFrames.every(x=>x.identical))
}finally{await browser.close()}
