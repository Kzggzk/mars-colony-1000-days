// Read-only input. Run with Node 22+, playwright-core and local Chrome.
// The test page, user profile and browser scratch files are private to this run.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import {parseArgs} from 'node:util'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'
import {fileURLToPath,pathToFileURL} from 'node:url'
const {values:a}=parseArgs({options:{master:{type:'string'},modules:{type:'string'},out:{type:'string'},chrome:{type:'string'}}})
const out=path.resolve(a.out),master=fs.realpathSync(a.master),file=fileURLToPath(new URL('./worker.js',import.meta.url))
const source=fs.readFileSync(file,'utf8'),size=fs.statSync(master).size,chunk=8*1024**2
const digest=b=>createHash('sha256').update(b).digest('hex')
assert(!fs.existsSync(out),'Specify a new report')
assert.equal(size,12199141366,'Expected the released original 4K titled ProRes')
assert(!/<\/script/i.test(source))
const modules=path.resolve(a.modules||'node_modules')
const pw=createRequire(path.join(modules,'playwright-core','package.json'))(path.join(modules,'playwright-core'))
const browserExe=[a.chrome,process.env.CHROME,'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome','/usr/bin/chromium','C:/Program Files/Google/Chrome/Application/chrome.exe',pw.chromium.executablePath()].find(s=>s&&fs.existsSync(s))
assert(browserExe,'Use --chrome to specify a Chrome executable')
const tmp=fs.mkdtempSync(path.join(path.dirname(out),'worker-test-'))
const env={...process.env,TMPDIR:tmp,TEMP:tmp,TMP:tmp,XDG_CACHE_HOME:tmp}
const csp="default-src 'none'; worker-src blob:; script-src 'wasm-unsafe-eval'; connect-src 'none'; base-uri 'none'; form-action 'none'"
const input=path.join(tmp,'offline.html')
fs.writeFileSync(input,'<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="'+csp+'"><input type="file" id="file"><script id="source" type="text/plain">'+source+'</script>')
const old=process.cwd(),errors=[],network=[]
let browser
try{
 process.chdir(tmp)
 const h=createHash('sha256')
 const tick=performance.now()
 for await(const b of fs.createReadStream(master,{highWaterMark:chunk}))h.update(b)
 const expected=h.digest('hex'),nodeMs=Math.round(performance.now()-tick)
 assert.equal(expected,'b356b1cc3ec7cba49f93388850ce3e6a07d649b2fae4ef6f6d56f822b6c7953b')
 console.log('Node stream OK',size,nodeMs)
 browser=await pw.chromium.launch({executablePath:browserExe,headless:true,env,
  args:['--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--no-default-browser-check']})
 const ctx=await browser.newContext({offline:true,acceptDownloads:false,serviceWorkers:'block'})
 ctx.on('request',r=>{if(/^(?:https?|wss?):/.test(r.url()))network.push(new URL(r.url()).protocol)})
 await ctx.route(/^https?:/i,r=>r.abort())
 const page=await ctx.newPage()
 page.on('pageerror',e=>errors.push(e.name))
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,120))})
 page.on('websocket',()=>network.push('socket'))
 await page.goto(pathToFileURL(input).href)
 await page.locator('#file').setInputFiles(master)
 const result=await page.evaluate(async ({size,chunk})=>{
  const require=(ok,s)=>{if(!ok)throw Error(s)}
  const file=document.querySelector('#file').files[0]
  require(location.protocol==='file:'&&!navigator.onLine&&file instanceof File&&file.size===size,'wrong input origin')
  const text=document.querySelector('#source').textContent
  const spawn=()=>{
    const url=URL.createObjectURL(new Blob([text],{type:'text/javascript'}))
    const w=new Worker(url)
    URL.revokeObjectURL(url)
    return w
  }
  function tasks(w,entries){
    return new Promise((resolve,reject)=>{
     const outputs=[],times=performance.now()
     let rows=[],last=-1
     w.onerror=e=>reject(Error(e.message))
     w.onmessage=({data:d})=>{
      try{
       const job=entries[outputs.length]
       require(job&&d.id===job.id,'out-of-order or incorrect ID')
       if('error'in d){
         require(job.invalid&&Object.keys(d).sort().join(',')==='error,id'&&typeof d.error==='string','worker failed '+d.error)
         outputs.push({id:d.id,rejected:true})
       }else{
         const final='sha256'in d
         require(!job.invalid&&Object.keys(d).sort().join(',')===(final?'id,loaded,sha256,total':'id,loaded,total'),'message shape')
         require(d.total===job.file.size&&d.loaded===(last<0?0:Math.min(last+chunk,d.total)),'incorrect progress: '+d.loaded)
         require(!final||d.loaded===d.total,'early digest')
         require(last!==d.loaded||final&&d.total===0,'stalled progress')
         rows.push(d.loaded)
         last=d.loaded
         if(!final)return
         require(/^[a-f0-9]{64}$/.test(d.sha256),'digest format')
         const n=rows.length-1
         require(n===Math.max(1,Math.ceil(d.total/chunk)),'read count')
         const result={id:d.id,bytes:d.total,sha256:d.sha256,messages:rows.length,
                       maxStep:Math.max(...rows.slice(1).map((v,i)=>v-rows[i]))}
         if(job.large){
            result.checkpoints=[...new Set([0,1,2,Math.floor(n*.25),Math.floor(n*.5),Math.floor(n*.75),n-1,n])].map(i=>[i,rows[i]])
            result.elapsedMs=Math.round(performance.now()-times)
            result.finalStep=rows[n]-rows[n-1]
         }
         outputs.push(result)
       }
       rows=[];last=-1
       if(outputs.length===entries.length)resolve(outputs)
      }catch(e){reject(e)}
     }
     for(const {id,file}of entries)w.postMessage({id,file})
    })
  }
  const chips=[0,1,55,56,63,64,65,chunk-1,chunk,chunk+1,2*chunk+17]
  const items=chips.map(n=>({id:'zero-'+n,file:new File([new Uint8Array(n)],'local.bin')}))
  items.push({id:0,file:new File(['abc'],'local.bin')},{id:'invalid',file:'not a file',invalid:true})
  for(const pos of [0,2*chunk+16]){
    const x=new Uint8Array(2*chunk+17);x[pos]=255
    items.push({id:'flip-'+pos,file:new File([x],'local.bin')})
  }
  items.push({id:'repeat',file:items.at(-1).file},{id:'first',file:file.slice(0,chunk+3)},{id:'last',file:file.slice(-chunk-3)})
  const unit=spawn(),cases=await tasks(unit,items)
  unit.terminate()
  const stop=spawn(),interrupted={messages:0,loaded:0,afterTerminate:0}
  await new Promise((resolve,reject)=>{
    stop.onerror=e=>reject(Error(e.message))
    stop.onmessage=({data:d})=>{
      if(interrupted.loaded>=2*chunk){interrupted.afterTerminate++;return}
      if(d.id!=='cancel'||d.error||d.sha256||d.loaded!==chunk*interrupted.messages)return reject(Error('cancellation order'))
      interrupted.messages++;interrupted.loaded=d.loaded
      if(d.loaded===2*chunk){stop.terminate();resolve()}
    }
    stop.postMessage({id:'cancel',file})
    stop.postMessage({id:'also-cancel',file})
  })
  const fresh=spawn()
  const [large]=await tasks(fresh,[{id:'restart',file,large:true}])
  fresh.terminate()
  require(interrupted.afterTerminate===0,'old messages after abort')
  return {origin:location.protocol,online:navigator.onLine,cases,interrupted,large}
 },{size,chunk})
 assert.deepEqual(network,[]);assert.deepEqual(errors,[])
 assert.equal(result.large.sha256,expected)
 assert.equal(result.large.maxStep,chunk)
 const fd=fs.openSync(master,'r')
 try{
  for(const item of result.cases){
    if(item.id==='invalid'){assert(item.rejected);continue}
    const bytes=Buffer.alloc(item.bytes)
    if(item.id===0)bytes.write('abc')
    else if(item.id==='repeat')bytes[bytes.length-1]=255
    else if(item.id.startsWith('flip-'))bytes[+item.id.slice(5)]=255
    else if(item.id==='first'||item.id==='last'){
      assert.equal(fs.readSync(fd,bytes,0,item.bytes,item.id==='first'?0:size-item.bytes),item.bytes)
    }
    assert.equal(item.sha256,digest(bytes),'Node reference '+item.id)
  }
 }finally{fs.closeSync(fd)}
 const report={status:'PASS',workerSHA256:digest(source),workerBytes:Buffer.byteLength(source),
  node:process.versions.node,browser:browser.version(),platform:process.platform,arch:process.arch,
  playwrightCore:JSON.parse(fs.readFileSync(path.join(modules,'playwright-core/package.json'))).version,
  csp,externalRequests:network.length,browserErrors:errors.length,chunkLimit:chunk,
  baseline:{method:'Node crypto.createHash / fs.createReadStream',bytes:size,sha256:expected,elapsedMs:nodeMs},
  ...result}
 report.large.MiBPerSecond=+(size/1048576/(result.large.elapsedMs/1000)).toFixed(2)
 fs.writeFileSync(out,JSON.stringify(report,null,2)+'\n',{flag:'wx'})
 console.log('PASS',report.cases.length,report.large)
 await ctx.close()
}finally{
 try{await browser?.close()}finally{process.chdir(old);fs.rmSync(tmp,{recursive:true,force:true})}
}
