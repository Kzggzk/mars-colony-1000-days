/* Click through the sheet. Check the decoded media timing in a new document, offline. */
import {launch} from '../../tools/launch.mjs'
import {strict as assert} from 'node:assert'
import fs from 'node:fs'
import {resolve,dirname} from 'node:path'
import {pathToFileURL,fileURLToPath} from 'node:url'
const [map,guide]=process.argv.slice(2).map(f=>resolve(f))
const model=JSON.parse(fs.readFileSync(guide,'utf8').split('const M=')[1].split(';\nconst $')[0])
const sheet=pathToFileURL(map).href
const err=[],cases=[]
const b=await launch()
try{
 const ctx=await b.newContext({offline:true,viewport:{width:390,height:844}})
 const p=await ctx.newPage()
 p.on('pageerror',e=>err.push(e.message))
 p.on('request',r=>{if(/^https?:/.test(r.url()))err.push('network')})
 const paths=['.test a:first-child','.test a:last-child',...model.claims.map(c=>'#'+c.k+' .scene')]
 const targets=[model.claims[9],model.claims[12],...model.claims]
 for(const [i,q]of targets.entries()){
    await p.goto(sheet)
    assert.equal(await p.locator('article').count(),13)
    if(i>1){
       const row=p.locator('article#'+q.k)
       assert.equal(+await row.locator('.day').textContent(),q.sol)
       await row.locator('.proof').click()
       const lines=await p.locator('dialog .pop b').allTextContents()
       assert.deepEqual(lines,q.evidence.map(([n])=>'L'+n))
       assert((await p.locator('dialog small').textContent()).endsWith(q.head))
       const original=new URL(await p.locator('dialog nav a:nth-child(2)').getAttribute('href'),sheet)
       assert.equal(fileURLToPath(original),resolve(dirname(guide),model.links.root,q.proof))
       await p.keyboard.press('Escape')
    }
    await p.locator(paths[i]).click()
    await p.waitForURL(url=>url.hash==='#cue='+q.k)
    assert.equal(fileURLToPath(p.url()),guide)
    await p.waitForFunction(()=>{let v=document.querySelector('#player');return v&&v.paused&&v.readyState>=2&&!v.seeking})
    const result=await p.evaluate(()=>{const el=n=>document.getElementById(n);return {day:el('day').textContent,frame:Math.floor(el('player').currentTime*24),clock:+el('position').value,live:el('same').getAttribute('href'),claim:el('claim').textContent}})
    assert.deepEqual(result,{day:'SOL '+('0000'+q.sol).slice(-4),frame:q.f,clock:q.f,live:model.links.pages[0]+'#frame='+q.f,claim:q.title})
    cases.push([q.k,q.sol,result.frame])
 }
 assert.equal(err.length,0)
 console.log(JSON.stringify({status:'PASS',offline:true,clicks:cases.length,actual:cases,errors:err},null,2))
}finally{await b.close()}
