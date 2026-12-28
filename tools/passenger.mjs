// Acceptance through rendered pixel coordinates. Use the person's projected
// label AND the first intersected mesh. A visible name alone is insufficient.
import {launch,openLocal} from './launch.mjs'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {atFrame,frameOf} from '../film/timeline.js'
const [file='index.html',out='.cache/manifest']=process.argv.slice(2)
const hash=v=>createHash('sha256').update(v).digest('hex'),sha=p=>hash(readFileSync(p))
mkdirSync(out,{recursive:true})
const state=JSON.parse(readFileSync('data/state.json'))
const flights=state.events.filter(e=>e.kind==='supply')
const browser=await launch()
const sizes=[[1360,768],[390,844],[844,390],[320,641],[1920,1080]]
const report={result:'RUNNING',app:sha(file),checker:sha('tools/passenger.mjs'),state:sha('data/state.json'),browser:browser.version(),
 scope:'Real offline camera and nearest-mesh pick at centre. Search by ID on desktop. Search across ten flights, phase endpoints and suspension rebound. Physical click of label into visor on each layout. Forward/back to base quarters.',
 sizes,flights:[],errors:[],inFocus:0,reads:0,searches:0,headcams:0,handoffs:0,furthestXZ:0,maxRiseError:0,rangeToLens:[],minEdge:Infinity,minLabelMargin:Infinity}
const save=()=>writeFileSync(out+'/passenger.json',JSON.stringify(report,null,2)+'\n')
try{
 const {page:p,ctx,errors,network}=await openLocal(browser,{file,hash:'event=E18&sound=site'})
 p.setDefaultTimeout(9000)
 const sequence=[]
 for(const [k,[width,height]] of sizes.entries()){
  await p.setViewportSize({width,height})
  for(const e of flights){
   const ids=state.days[e.start-1].arrivals
   assert.equal(ids.length,e.people)
   const lo=frameOf(e.start),hi=frameOf(e.start,1)
   const full=k<2||k===2
   const roster=full?ids:[ids[0],ids.at(-1)]
   const cuts=[...new Set([lo,frameOf(e.start,.62),hi,...(e.id==='E18'?[3086]:[])])]
   const job={width,height,event:e.id,pad:e.targets[0],sol:e.start,people:roster.length,lo,hi,cuts,read:0}
   await p.evaluate(id=>sol1000.revealEvent(id),e.id)
   for(const [j,id]of roster.entries()){
    if(!k){
     await p.evaluate(i=>sol1000.seek(i),lo)
     const input=p.locator('#find')
     await input.fill(id);await input.press('Enter')
     report.searches++
    }
    const rows=await p.evaluate(({id,cuts,pick})=>{
     const s=sol1000,{ui,app}=s,rows=[]
     if(pick){s.seek(cuts[0]);s.pick(id)}
     for(const [index,f] of cuts.entries()){
      if(index)s.seek(f)
      const g=app.world.crewObjects.get(id),cam=app.cam,m=app.record.views[0],actor=app.project(id)
      const tag=document.querySelector('.person.flight'),r=tag?.getBoundingClientRect(),box=document.getElementById('space').getBoundingClientRect()
      const hit=r&&document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)
      let margin=r?Math.min(r.left-box.left,box.right-r.right,r.top-box.top,box.bottom-r.bottom):-1
      const helmet=g.getObjectByName('Helmet')
      const centre=helmet.localToWorld(cam.position.clone().set(0,.213,0)).project(cam)
      const projected=app.pick(.5-centre.x*-.5,.5-centre.y*.5)
      rows.push({id,frame:ui.frame,sol:ui.day.sol,on:g.visible&&g.userData.onBoard&&helmet.visible,tag:tag?.dataset.visor,
       front:app.pick(.5,.5),projected,mode:ui.mode,target:m.target,section:m.preset.section,member:ui.member?.id,
       centre:g.position.toArray(),height:g.scale.y,label:actor,contact:!!r&&tag.contains(hit),margin,
       eye:m.preset.eye,at:m.preset.at,helmet:centre.toArray(),phase:app.record.phase,
       edge:Math.min(box.width*(1-Math.abs(centre.x))/2,box.height*(1-Math.abs(centre.y))/2)})
     }
     return rows
    },{id,cuts,pick:!!k})
    for(const [i,v] of rows.entries()){
     const f=cuts[i],t=atFrame(f)
     const [x,y,z]=v.centre,dx=Math.hypot(v.at[0]-x,v.at[2]-z),dy=Math.abs(v.at[1]-y-1.54-.008*v.height)
     const lens=Math.hypot(...v.eye.map((u,n)=>u-v.at[n]))
     if(v.frame!==f||v.phase!==t.phase||v.sol!==e.start||v.mode!=='section'||v.target!==e.targets[0]||!v.section||
        [v.tag,v.front,v.projected,v.member].some(x=>x!==id)||!v.on||!v.contact||v.margin<1||v.edge<20||dx>1e-6||dy>1e-6||Math.abs(v.helmet[2])>1||Math.abs(v.label[2])>1){
       if(report.errors.length<5)await p.screenshot({path:out+'/'+width+'-'+id+'-'+f+'.png'})
       report.errors.push({width,height,v})
     }else report.inFocus++
     report.reads++;job.read++
     report.furthestXZ=Math.max(report.furthestXZ,dx)
     report.maxRiseError=Math.max(report.maxRiseError,dy)
     report.minEdge=Math.min(v.edge,report.minEdge)
     report.minLabelMargin=Math.min(v.margin,report.minLabelMargin)
     report.rangeToLens=[Math.min(report.rangeToLens[0]??Infinity,lens),Math.max(report.rangeToLens[1]??0,lens)]
     sequence.push(JSON.stringify(v))
    }
    if(j===roster.length-1){
      await p.evaluate(f=>sol1000.seek(f),lo)
      if(e.id==='E18'||k===0&&['E02','E06','E14','E16'].includes(e.id))await p.screenshot({path:out+'/deck-'+width+'-'+id+'.jpg',quality:93})
      await p.locator('.person.flight').click()
      const chk=await p.evaluate(()=>{const r=sol1000.app.record,t=r.views[0];return [r.frame,t.kind,t.member,t.aboard]})
      assert.deepEqual(chk,[lo,'pov',id,true]);report.headcams++
      const hand=await p.evaluate(({lo,hi})=>{
       const a=sol1000
       a.seek(hi+1)
       const home=[a.ui.id,a.ui.mode,a.ui.member?.id,a.ui.day.sol]
       a.seek(lo)
       return {home,back:[a.ui.id,a.ui.mode,a.ui.member?.id,a.ui.day.sol]}
      },{lo,hi})
      const home=state.crew.find(c=>c.id===id).home
      assert.deepEqual(hand,{home:[home,'inspection',id,e.start+1],back:[e.targets[0],'section',id,e.start]})
      report.handoffs++
    }
   }
   report.flights.push(job);save()
  }
 }
 assert.deepEqual([...errors,...network],[])
 assert.equal(report.searches,state.crew.length-4)
 assert.equal(sha(file),report.app)
 await ctx.close()
 report.sequence=hash(sequence.join('\n'))
 assert.equal(report.inFocus,report.reads)
 report.result='PASS'
} catch(e){
 report.result='FAIL'
 report.problem=e.message.slice(0,400)
 process.exitCode=1
}finally{await browser.close();save();console.log(report.result,report.reads,report.inFocus,report.problem||'')}
