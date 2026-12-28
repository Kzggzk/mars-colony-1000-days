// Test real hit targets in the built offline app. The timeline must not move
// between opening an event, its route to a source, and checking a listener.
import {launch,openLocal} from './launch.mjs'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const [file='index.html',out='.cache/hud']=process.argv.slice(2)
const hash=p=>createHash('sha256').update(readFileSync(p)).digest('hex')
mkdirSync(out,{recursive:true})
const cases=[[320,641],[350,700],[351,710],[360,800],[370,800],[390,844],[414,896],[415,730],[480,854],[481,832],[487,832],[568,320],[620,872],[667,375],[680,840],[681,840],[720,970],[721,975],[812,375],[844,390],[851,393],[906,1024],[1024,768],[1110,780],[1111,780],[1180,760],[1280,720],[1440,900],[1920,1080]]
const browser=await launch()
const report={result:'RUNNING',browser:browser.version(),source:hash(file),measure:hash('tools/hud.mjs'),cases,scenes:0,checks:0,actions:0,issues:[],coverage:[]}
const save=()=>writeFileSync(out+'/hud.json',JSON.stringify(report,null,2)+'\n')
try{
 const {page:p,ctx,errors,network}=await openLocal(browser,{file,hash:'event=E13&sound=site'})
 p.setDefaultTimeout(5000)
 const check=async(w,h)=>{
  const data=await p.evaluate(()=>{
   const a=sol1000
   const read=s=>document.querySelector(s)
   const set=['#siteRead','#sceneMessage','#filmWater','#who button','#maplabels .person','#listen','#take','#cc','#screening']
   const active=set.flatMap(s=>[...document.querySelectorAll(s)].flatMap(e=>e.offsetWidth&&e.offsetHeight?[e]:[]))
   const rect=e=>e.getBoundingClientRect()
   const id=e=>e.id||e.dataset.visor||e.dataset.id||e.tagName
   let issues=[],checks=0,smallest=Infinity
   for(let [i,e]of active.entries()){
    const r=rect(e)
    for(let b of active.slice(i+1)){
     const h=rect(b),dx=Math.min(r.right,h.right)-Math.max(r.left,h.left),dy=Math.min(r.bottom,h.bottom)-Math.max(r.top,h.top)
     checks++
     if(dx>.25&&dy>.25)issues.push([id(e),id(b),dx,dy])
     if(dx>.25||dy>.25)smallest=Math.min(smallest,Math.max(-dx,-dy))
    }
    if(r.x<-.9||r.right>innerWidth+1||r.y<-.9||r.bottom>innerHeight+1)issues.push([id(e),'clipped',r.toJSON()])
    else for(const t of [.2,.5,.8]){
     const top=document.elementFromPoint(r.left+t*r.width,r.y+.5*r.height)
     checks++
     if(!e.contains(top))issues.push([id(e),'blocked',t,top&&id(top)])
    }
   }
   const u=a.ui,row=read('#transport')
   if(!active.includes(read('#siteRead'))||read('#siteRead').offsetWidth<51||!active.includes(read('#listen')))issues.push(['missing listener'])
   if(row.scrollWidth>row.offsetWidth+1||document.documentElement.scrollWidth>innerWidth+1)issues.push(['overflow',row.scrollWidth,row.offsetWidth,document.documentElement.scrollWidth])
   if(u.day.eventIds[0]&&u.mode!=='multi'&&u.tab!=='test'&&!active.includes(read('#sceneMessage')))issues.push(['missing event'])
   return {mode:u.mode,tab:u.tab,f:u.frame,sol:u.day.sol,events:u.day.eventIds,read:read('#siteRead').innerText,checks,smallest,issues}
  })
  const {issues,...rec}=data
  report.checks+=rec.checks;report.scenes++
  if(issues.length){
   report.issues.push({w,h,...rec,issues})
   if(report.issues.length<=12)await p.screenshot({path:out+'/'+w+'-'+rec.mode+'-'+rec.f+'.png'})
  }
  return rec
 }
 for(const [width,height]of cases){
  await p.setViewportSize({width,height})
  await p.evaluate(()=>{const a=sol1000;a.showTab('life');a.revealEvent('E13');a.mode('inspection')})
  const rec=await check(width,height)
  report.coverage.push([width,height,rec.read])
  if([320,390,844,1440].includes(width)){
   await p.locator('#sceneMessage').click()
   const hit=await p.evaluate(()=>({event:sol1000.ui.runningEvent,tab:sol1000.ui.tab,frame:sol1000.ui.frame,mode:sol1000.ui.mode,dialog:!!document.querySelector('dialog[open]')}))
   assert.deepEqual(hit,{event:'E13',tab:'events',frame:rec.f,mode:'inspection',dialog:false})
   await p.locator('#siteRead').click()
   assert.match(await p.locator('#dialogBody').innerText(),new RegExp('画面 f'+rec.f+'\\b'))
   await p.locator('dialog [data-act="close"]').click()
   report.actions+=2
  }
  for(let v of ['E07','E18',3079,3166,2674,'passenger','multi','test']){
   await p.evaluate(v=>{
    const a=sol1000
    if(v==='passenger'){a.revealEvent('E18');a.pick('C128')}
    else if(v==='multi')a.mode('multi')
    else if(v==='test')a.showTab('test')
    else if(typeof v==='string')a.revealEvent(v)
    else a.seek(v)
   },v)
   const view=await check(width,height)
   if(v==='passenger'){
    assert.equal(view.mode,'section')
    assert.equal(await p.locator('.person.flight[data-visor="C128"]').count(),1)
    assert.equal(await p.evaluate(()=>sol1000.app.pick(.5,.5)),'C128')
    if([320,390,844,1440].includes(width)){
      await p.locator('.person.flight').click()
      assert.deepEqual(await p.evaluate(()=>[sol1000.ui.frame,sol1000.ui.mode,sol1000.app.record.views[0].member]),[view.f,'pov','C128'])
      report.actions++
    }
   }
   if([390,844,1440].includes(width)&&['multi','test'].includes(v)){
    await p.locator('#siteRead').click()
    assert.match(await p.locator('#dialogBody').innerText(),v==='multi'?/监控 01/:/左侧基准组/)
    await p.locator('dialog [data-act="close"]').click()
    report.actions++
   }
  }
  save()
 }
 assert.deepEqual([...errors,...network],[])
 assert.equal(hash(file),report.source)
 await ctx.close()
 assert(!report.issues.length,'control occlusions / layout failures '+report.issues.length)
 report.result='PASS'
} catch(e){
 report.result='FAIL';report.error=e.message.slice(0,300);process.exitCode=1
} finally{
 save();await browser.close()
 console.log(report.result,report.scenes,report.checks,report.actions,report.issues.length,report.error)
}
