// Paired exposures of one physical rig within one compiled shader and one
// Chrome instance. The temporary in-memory control disables compensation.
// The production viewer, inputs and shader code on disk remain untouched.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {build} from 'esbuild'
import {resolve} from 'node:path'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {launch,openLocal} from './launch.mjs'
import {studio} from './studio.mjs'
const src=readFileSync('ui/render.js','utf8'),K='uniforms.cargoMoving.value=!!cargo'
assert.equal(src.split(K).length,2)
const fragment=src.replace(K,K+'&&!globalThis.staticControl')
const out=process.argv[2]||'.cache/bill-ab',file='.cache/bill-ab-'+process.pid+'.html'
const js=(await build({entryPoints:['ui/studio.js'],plugins:[{name:'control',setup(build){
 build.onLoad({filter:/ui\/render\.js$/},()=>({contents:fragment,loader:'js',resolveDir:resolve('ui')}))
}}],bundle:true,minify:true,platform:'browser',write:false,format:'iife',charset:'utf8'})).outputFiles[0].text
const w=1920,h=1080,sha=b=>createHash('sha256').update(b).digest('hex')
mkdirSync('.cache',{recursive:true})
for(const folder of ['static','moving'])mkdirSync(out+'/'+folder,{recursive:true})
writeFileSync(file,'<!doctype html><meta charset="utf-8"><canvas></canvas><script>'+js.replace(/<\/script/ig,'<\\/script')+'</script>')
const browser=await launch()
try{
 const s=await openLocal(browser,{w,h,file,query:'w=1920&h=1080&cinema&samples=2'})
 const production=await studio({w,h,browser})
 const frames=[]
 for(let f=2020;f<=2053;f++){
  const pair={}
  for(const label of ['static','moving']){
    const b=Buffer.from(await s.page.evaluate(([f,control])=>{
     globalThis.staticControl=control
     return sol1000.grab(f).img
    },[f,label==='static']),'base64')
    writeFileSync(`${out}/${label}/${f}.png`,b)
    pair[label]=sha(b)
  }
  const {img}=await production.grab(f)
  assert.equal(pair.moving,sha(img),'instrumented positive diverged from unmodified renderer')
  frames.push({f,...pair,production:sha(img)})
 }
 assert.deepEqual([...s.errors,...s.network],[])
 console.log(JSON.stringify({result:'PASS',renderer:sha(src),intervention:sha(fragment),browser:browser.version(),frames},null,2))
 await production.close();await s.ctx.close()
}finally{await browser.close()}
