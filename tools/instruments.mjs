// Full visible face and readout hit tests in the actual offline WebGL viewer.
import {launch,openLocal} from './launch.mjs'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const [file='index.html',out='.cache/instruments']=process.argv.slice(2)
const digest=p=>createHash('sha256').update(readFileSync(p)).digest('hex')
const browser=await launch()
const tests=[[320,568],[360,640],[375,812],[390,844],[412,898],[540,780],[568,320],[600,984],[667,375],[720,960],[721,956],[800,575],[844,390],[912,640],[932,430],[950,710],[1024,768],[1280,720],[1440,900],[1920,1080],[2560,1080]]
const report={result:'RUNNING',browser:browser.version(),app:digest(file),checker:digest('tools/instruments.mjs'),tests,
 scope:'No overlap of panel ink with controls. Project all corners of the physical water meter fascia through the current lens. Ray-pick each half. Measure screen-space pitch, not visual acuity.',
 rows:[],issues:[],hits:0,minWaterMarginPx:Infinity,smallestDigitPx:Infinity}
mkdirSync(out,{recursive:true})
try{
 const {page:p,ctx,errors,network}=await openLocal(browser,{file,hash:'sol=1000&id=I06&view=macro'})
 for(const [w,h] of tests){
  await p.setViewportSize({width:w,height:h})
  for(const [id,sol,mode,rate] of [['I06',1000,'macro'],['I06',1000,'macro',91.012],['I06',1000,'macro',91.013],['P07',631,'macro'],['P07',635,'pov'],['P10',936,'macro'],['L06',1000,'macro']]){
   const r=await p.evaluate(async({id,sol,mode,rate})=>{
    const a=sol1000,s=a.ui
    if(s.tab==='test'&&!rate)a.showTab('life')
    if(!rate){a.day(sol);a.pick(id);a.mode(mode)}
    else{if(s.tab!=='test')a.showTab('test');a.adjustRate(rate);if(rate===91.012)document.querySelector('#panel button[data-reclaim]').click();else a.mode('macro')}
    await new Promise(r=>requestAnimationFrame(r));a.draw()
    const app=a.app,m=app.record,canvas=document.querySelector('#space'),box=canvas.getBoundingClientRect()
    const measures={w:box.width,h:box.height,aspect:m.width/m.height,read:[],fault:[],hits:0}
    const issues=measures.fault
    if(s.id!==id||s.mode!==mode||s.day.sol!==sol||!document.body.classList.contains('instrument')||m.views.length!==(rate?2:1))issues.push(['state',s.id,s.mode,s.tab,m.views.length])
    if(box.height<68||Math.abs(m.width/box.width-m.height/box.height)>.023)issues.push(['gate',box.height,m.width,m.height])
    const labels='#readout .solar,#meta,#cameraTools,#sceneMessage,#inspect,#views .split span,#views .split b,#returnCam,#viewbar'
    const named=[...document.querySelectorAll(labels)].filter(q=>q.offsetHeight&&q.offsetWidth)
    const name=q=>q.id||q.className||q.tagName
    const overlap=(a,b)=>[Math.min(a.right,b.right)-Math.max(a.left,b.left),Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)]
    for(const [i,y] of named.entries()){
      const rect=y.getBoundingClientRect()
      if(overlap(rect,box).every(q=>q>.51))issues.push([name(y),'over lens',overlap(rect,box)])
      if(rect.left<-.5||rect.right>innerWidth+.5)issues.push([name(y),'off screen',rect.left,rect.right])
      for(const z of named.slice(i+1)){
       const delta=overlap(rect,z.getBoundingClientRect())
       if(delta.every(q=>q>.51))issues.push([name(y),name(z),delta])
      }
    }
    if(id==='I06'){
     const face=app.world.objects.get(id).getObjectByName('I06 • distribution'),cam=app.cam
     const project=(x,y)=>face.localToWorld(cam.position.clone().set(x,y,.013)).project(cam)
     const cw=box.width/m.views.length
     for(const x of [-1.958,1.958])for(const y of [-1.3905,1.3905]){
      const q=project(x,y)
      const edge=Math.min(cw*(1-Math.abs(q.x))/2,box.height*(1-Math.abs(q.y))/2)
      if(edge<1||q.z<0||q.z>1)issues.push(['panel',x,y,q.toArray(),edge])
      measures.edge=Math.min(edge,measures.edge??Infinity)
     }
     const lower=project(.6,-1.067-.297/2),upper=project(.6,-1.067+.297/2)
     measures.digit=(upper.y-lower.y)*box.height/2
     for(let j=0;j<m.views.length;j++){
      for(const x of [-1.455,.3,1.4])for(const y of [1.126,.574,.027,-.520,-1.067]){
       const q=project(x,y),u=(j+.5+.5*q.x)/m.views.length,v=.5-.5*q.y
       const selected=app.pick(u,v),top=document.elementFromPoint(box.x+u*box.width,box.y+v*box.height)
       if(selected!=='I06'||top!==canvas)issues.push(['ray',x,y,j,selected,top?.id])
       measures.hits++
      }
      const values=app.world.objects.get(id).userData.waterDistribution
      const d=j?s.variant.days[sol-1]:s.day
      if(!values||!values.values||Math.abs(values.values[3]-d.ledger.water.shortfall)>1e-7)issues.push(['charge',j,values])
      measures.read.push(values?.values?.[3])
     }
    }
    return measures
   },{id,sol,mode,rate})
   if((w===320||w===844||w===1440)&&(!rate||rate===91.012)||r.fault.length&&report.issues.length<6)
    await p.screenshot({path:out+'/'+[w,h,id,mode,rate||0].join('-')+'.jpg',quality:94})
   if(r.edge!==undefined){
    report.minWaterMarginPx=Math.min(report.minWaterMarginPx,r.edge)
    report.smallestDigitPx=Math.min(report.smallestDigitPx,r.digit)
   }
   report.hits+=r.hits
   if(r.fault.length)report.issues.push({w,h,id,mode,rate,fault:r.fault.slice(0,4)})
   else delete r.fault
   report.rows.push([w,h,id,mode,rate,r])
  }
 }
 assert.deepEqual([...errors,...network],[])
 await ctx.close()
 assert.equal(digest(file),report.app)
 assert.equal(report.issues.length,0)
 report.result='PASS'
}catch(e){
 report.result='FAIL';report.error=e.message.slice(0,400);process.exitCode=1
}finally{
 await browser.close();writeFileSync(out+'/instruments.json',JSON.stringify(report,null,2)+'\n')
 console.log(report.result,report.rows.length,report.hits,report.issues.length,report.minWaterMarginPx,report.smallestDigitPx,report.error||'')
}
