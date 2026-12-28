import state from '../data/state.json'
import {outageFrame} from './electrical.js'
import {simulate} from '../engine/index.js'
import {artifacts} from '../engine/format.js'
import {createStage} from './render.js'
import {frameOf,atFrame,tc,FPS} from '../film/timeline.js'
import {inspection,directed} from '../film/camera.js'
import {panelContent,splits,lookup,icons,num,crewById,eventById,moduleById,kinds} from './panels.js'
import {takeDialog,loadTake,beginShot,clipAt,save,exportVideo} from './take.js'
import {cameraLabel} from '../film/identity.js'
import {waterPair} from '../film/water.js'
import words from '../film/reading.json'
import speech from '../film/voice.json'
for(const [i,recording] of speech.entries()){
 const text=words.filter(s=>s[2]===i+1)
 if(!text.length||text.map(s=>s[3]).join(' ')!==recording[3])throw Error('Caption source mismatch '+(i+1))
 for(const [start,end] of text)if(start/FPS<recording[2]-.21||end/FPS>recording[2]+recording[1]-recording[0]+.51||end-start<24)throw Error('Subtitle timing '+(i+1))
}
import {installNavigation} from './navigate.js'
import {listening} from './site.js'

const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)]
const by=id=>document.getElementById(id)
const audio=by('soundtrack'),canvas=by('space'),stage=by('stage'),dialog=by('modal'),scrub=by('scrub')
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
const bounds=state.days.length,max=frameOf(bounds,1)
const names={whole:'基地总览',inspection:'近景',pov:'第一视角',macro:'机构微距',section:'剖视',multi:'同步四屏',film:'正片',free:'自由机位'}
const ui={frame:0,day:state.days[0],mode:'inspection',tab:'life',id:'T01',member:null,loop:null,free:null,variant:null,rate:90,locked:false,playing:false,labels:false,speed:1,muted:false,site:false,cc:4,runningEvent:null,shot:null,recording:false}
const visible=(el,x)=>{el.hidden=!x}
let toast
function notice(s,ms=2850){
 clearTimeout(toast);by('notice').textContent=s;visible(by('notice'),true)
 toast=setTimeout(()=>visible(by('notice'),false),ms)
}
function modal(title,html){
 pause()
 by('dialogTitle').textContent=title;by('dialogBody').innerHTML=html
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
}
let app
try{app=createStage(canvas,state)}catch(e){
 by('loading').innerHTML='<p>三维引擎启动失败。请在支持 WebGL 2 的近期浏览器中打开本地文件，或用发行包中的正片观看。</p>'
 throw e
}
const localSound=listening(state,ui,()=>app.record,notice)
const isTest=()=>ui.tab==='test'
const isFilm=()=>ui.mode==='film'&&!isTest()
function spaceAxis(){
 const ticks=Array.from(by('ticks').querySelectorAll('b'))
 for(const b of ticks)b.style.visibility=''
 const shown=ticks.map(b=>[b,b.getBoundingClientRect()]).filter(([,r])=>r.width)
 if(shown.length<3)return
 let edge=shown[0][1].right
 const last=shown.at(-1)[1].left
 for(const [b,box] of shown.slice(1,-1)){
   if(box.left-edge<10||last-box.right<10)b.style.visibility='hidden'
   else edge=box.right
 }
}
function resize(){
 if(ui.recording)return
 spaceAxis()
 draw()
}
// Size the drawing buffer from the camera gate itself. When looking at
// instruments the controls have their own rows outside the optical field.
function fitCanvas(){
 const r=canvas.getBoundingClientRect(),scale=Math.min(2,devicePixelRatio||1,2260/Math.max(r.width,1),1490/Math.max(r.height,1))
 app.resize(Math.max(4,Math.round(r.width*scale/2)*2),Math.max(4,Math.round(r.height*scale/2)*2))
}
by('terminus').textContent='/ '+bounds
by('jump').max=bounds;scrub.max=max
by('run').textContent=' / '+tc(max+1)
const axis=[1,...Array.from({length:Math.floor(bounds/100)},(_,i)=>(i+1)*100)]
if(axis.at(-1)!==bounds)axis.push(bounds)
by('ticks').innerHTML=axis.map((d,i)=>`<b style="left:${i===axis.length-1?100:frameOf(d)*100/max}%">${d}</b>`).join('')
by('marks').innerHTML=state.events.map(e=>`<button style="left:${100*frameOf(e.start)/max}%;--tint:${kinds[e.kind][1]}" title="${e.id} · Sol ${e.start} · ${e.title}" aria-label="${e.id} ${e.title}" data-event="${e.id}"><i></i></button>`).join('')
let panelHash=''
function panel(reset=false,force=false){
 const key=[ui.tab,ui.loop,ui.id,ui.member?.id,ui.rate,ui.day.sol,ui.runningEvent,ui.tab==='object'&&['D','P','T'].includes(ui.id[0])&&!ui.member?ui.frame:''].join('/')
 if(!force&&key===panelHash)return
 const p=by('panel'),scroll=reset?0:p.scrollTop,old=by('rate'),focus=document.activeElement
 const hadFocus=p.contains(focus),idx=hadFocus?[...p.querySelectorAll('button,input')].indexOf(focus):-1
 panelHash=key
 // A native range thumb must survive its own input events.
 if(old&&isTest()){
  const content=document.createElement('div')
  content.innerHTML=panelContent(ui)
  // Reparenting a range input releases its native pointer capture on Blink.
  by('rateValue').textContent=content.querySelector('#rateValue').textContent
  const expanded=!!document.querySelector('#marginRead details[open]')
  by('rateResults').replaceChildren(...content.querySelector('#rateResults').childNodes)
  if(expanded)document.querySelector('#marginRead details').open=true
  if(+old.value!==ui.rate)old.value=ui.rate
 }else{
   const open=!reset&&!!p.querySelector('#daysLimit[open]')
   p.innerHTML=panelContent(ui)
   if(open&&p.querySelector('#daysLimit'))p.querySelector('#daysLimit').open=true
 }
 if(idx!==-1&&!reset)p.querySelectorAll('button,input')[idx]?.focus({preventScroll:true})
 p.scrollTop=scroll
}
function seek(frame){
 if(!Number.isFinite(frame))return
 pause()
 ui.frame=clamp(Math.round(frame),0,max)
 if(ui.shot&&(ui.frame<ui.shot.start||ui.frame>ui.shot.last)){ui.shot=null;ui.mode='film';ui.locked=false}
 draw()
}
function day(sol,phase=.65){
 const s=clamp(Math.round(sol)||1,1,bounds)
 if(ui.mode==='film'&&!ui.playing)ui.locked=false
 seek(frameOf(s,phase))
}
// Temperature is an exogenous display proxy. Different JS sine libraries can
// differ in the final bit. A paired experiment reuses the recorded weather
// after checking the unmodified replay, never post-edits any resource value.
function experiment(rate){
 const test=simulate(bounds,rate)
 const reference=state.days
 let spread=0
 for(const [i,d] of test.days.entries()){
  const source=reference[i],drift=Math.abs(source.temp-d.temp)
  if(!(drift<=1e-12)||source.dust!==d.dust||source.ls!==d.ls||source.sol!==d.sol)throw Error('Weather mismatch at Sol '+d.sol)
  spread=Math.max(spread,drift)
  d.temp=source.temp
 }
 ui.weatherDrift=spread
 return test
}
function showTab(t,{keep=false}={}){
 if(!['life','test','object','events'].includes(t))return
 if(t==='test'){
  ui.member=null;ui.shot=null
  if(!ui.variant)ui.variant=experiment(ui.rate/100)
  if(!isTest()){
    ui.returnView=[ui.mode,ui.free,ui.id,ui.locked]
    ui.mode='inspection';ui.free=null
    ui.id=ui.day.active.filter(x=>x.startsWith('I')).at(-1)??'T01';ui.locked=true
  }
 }else if(isTest()&&ui.returnView){
  if(!keep)[ui.mode,ui.free,ui.id,ui.locked]=ui.returnView
  ui.returnView=null
 }
 ui.tab=t;ui.loop=null
 document.body.classList.remove('wide')
 all('#tabs button').forEach(b=>{b.classList.toggle('on',b.dataset.tab===t);b.setAttribute('aria-pressed',b.dataset.tab===t)})
 if(t!=='events')ui.runningEvent=null
 draw();panel(true,true)
}
function mode(kind){
 if(!names[kind])return
 ui.shot=null
 if(isTest()&&['multi','film'].includes(kind))showTab('life',{keep:true})
 if(kind!=='free')ui.free=null
 if(kind==='film'){ui.locked=false;ui.member=null}
 else if(!ui.locked&&kind!=='whole')ui.locked=true
 if(isTest()&&kind==='macro'&&ui.day.active.includes('I06'))ui.id='I06'
 ui.mode=kind
 draw()
}
function pinMap(){
 const target=by('maplabels'),w=canvas.clientWidth,h=canvas.clientHeight
 if((!ui.member&&!ui.labels&&ui.mode!=='whole')||ui.mode==='multi'||isTest()||stage.dataset.desk&&ui.mode!=='free'){target.innerHTML='';return}
 const seen=[],pins=[]
 const liveSeat=ui.mode==='section'&&ui.member&&ui.id[0]==='D'&&ui.day.arrivals.includes(ui.member.id)
 const order=liveSeat?[]:[...new Set([ui.id,...ui.day.offline,...ui.day.active])]
 for(const k of order){
   const p=app.project(k)
   if(!p||p[2]>1||p[2]<-1)continue
   const x=p[0]*w,y=p[1]*h-15
   if(x<24||y<39||x>w-28||y>h-30||x<180&&y<145||x>w-60&&y>h-180||x<188&&y>h-116)continue
   if((!ui.labels&&k!==ui.id&&!ui.day.offline.includes(k))||seen.some(q=>Math.abs(q[0]-x)<45&&Math.abs(q[1]-y)<25))continue
   seen.push([x,y]);pins.push(`<button class="pin ${k===ui.id?'sel':''} ${ui.day.offline.includes(k)?'warn':''}" style="left:${x}px;top:${y}px" data-id="${k}">${k}</button>`)
 }
 if(ui.member&&ui.mode!=='pov'){
   const p=app.project(ui.member.id)
   if(p&&Math.abs(p[2])<=1&&p[0]>.03&&p[0]<.97&&p[1]>.05&&p[1]<.99){
     const place='left:'+p[0]*100+'%;top:'+p[1]*100+'%'
     pins.push(liveSeat?`<button class="person flight" data-visor="${ui.member.id}" title="进入 ${ui.member.id} 的头盔视角" style="${place}">${ui.member.id} ↗</button>`:
       `<span class="person" style="${place}">${ui.member.id}</span>`)
   }
 }
 target.innerHTML=pins.join('')
}
function draw(){
 const c=atFrame(ui.frame),d=ui.day=state.days[c.sol-1]
 if(ui.shot&&ui.frame>=ui.shot.start&&ui.frame<=ui.shot.last){ui.mode=ui.shot.style==='original'?'film':'free';ui.id=ui.shot.id;ui.free=clipAt(ui.shot,ui.frame)}
 if(!d.active.includes(ui.id)||isFilm())ui.id=c.shot.target
 if(ui.member&&ui.member.sol>d.sol)ui.member=null
 if(ui.member&&ui.tab==='object'&&!ui.shot){
    const onboard=ui.member.sol===d.sol&&eventById[ui.member.event]
    const expected=onboard?onboard.targets[0]:ui.member.home
    if(ui.id!==expected){ui.id=expected;ui.mode=onboard?'section':'inspection';ui.free=null}
 }
 if(isTest()&&!ui.id.startsWith('I')){ui.id=d.active.find(x=>x.startsWith('I'))??ui.id}
 const desk=(ui.mode==='macro'&&['I06','P07','P10','L06'].includes(ui.id))||
   ui.mode==='pov'&&ui.id==='P07'||ui.mode==='free'&&!ui.shot&&stage.dataset.desk===ui.id
 document.body.classList.toggle('instrument',desk)
 document.body.classList.toggle('comparing',isTest())
 document.body.classList.toggle('multiple',ui.mode==='multi'||isTest())
 if(desk)stage.dataset.desk=ui.id
 else if(stage.dataset.desk)delete stage.dataset.desk
 if(!ui.recording)fitCanvas()
 const rec=app.draw(ui.frame,{mode:ui.mode,selected:ui.id,member:ui.member?.id,free:ui.free,compare:isTest()?ui.variant:null,film:ui.mode==='film'||(ui.mode==='free'&&ui.id==='T01')})
 const v=rec.views[0],film=isFilm(),multi=ui.mode==='multi'
 document.body.classList.toggle('filming',film)
 document.body.classList.toggle('manifest',!!ui.member&&ui.mode==='section'&&d.arrivals.includes(ui.member.id))
 all('#viewbar button').forEach(b=>{b.classList.toggle('on',b.dataset.mode===ui.mode);b.setAttribute('aria-pressed',b.dataset.mode===ui.mode)})
 $('#viewbar [data-mode="macro"]').textContent=isTest()&&d.active.includes('I06')?'全站表':'微距'
 by('day').textContent=d.sol
 by('meta').innerHTML=icons('people')+`<span><b>${d.population}</b> 人</span><span><b>${d.moduleCount}</b> 模块</span>`
 by('sky').innerHTML=`${num(d.temp)} °C <i></i> ${d.dust?'光伏衰减 '+num(d.dust*100)+'%':'无额外尘暴'}`
 const live=eventById[d.eventIds[0]]
 by('sceneMessage').textContent=live?live.id+'　'+live.title:film?'':d.commissioned.length&&d.sol>1?'新投运　'+d.commissioned.join(' · '):''
 visible(by('sceneMessage'),!!by('sceneMessage').textContent)
 by('sceneMessage').title=live?'暂停在此帧，检查事件记录':'查看新投运模块'
 by('inspect').innerHTML=`<b>${ui.id}</b> ${moduleById[ui.id].name} ${icons('right')}`
 by('cameraStat').innerHTML=`<b>${film?c.shot.id+' · '+c.shot.title:v.member?v.member+(v.aboard?' · 随船':' · 舱外'):names[ui.mode]}</b>　${v.preset.mm.toFixed(0)} mm　/　f ${String(c.frame).padStart(4,'0')}`
 by('views').innerHTML=multi?rec.views.map((v,i)=>`<div class="quad" style="left:${50*(i%2)}%;top:${i>1?50:0}%"><span>0${i+1}　${v.caption?.[0]??names[v.kind]} · ${v.target}　/　Sol ${d.sol}</span>${v.caption?'<b>'+v.caption[1]+'</b>':''}</div>`).join(''):isTest()?splits(d,ui.variant,ui.rate):''
 by('timecode').textContent=tc(ui.frame)
 visible(by('returnCam'),!film)
 if(document.activeElement!==by('jump'))by('jump').value=d.sol
 scrub.value=ui.frame;by('fill').style.width=100*ui.frame/max+'%'
 scrub.setAttribute('aria-valuetext','Sol '+d.sol+'，'+tc(c.frame))
 const line=words.find(t=>c.frame>=t[0]&&c.frame<t[1])
 visible(by('caption'),!!(!ui.site&&line&&ui.cc&&(film||ui.playing)&&!multi&&!isTest()))
 const tag=film&&cameraLabel(state,c),who=by('who')
 visible(who,!!tag)
 if(tag){
   who.dataset.frame=c.frame
   who.innerHTML=tag.kind==='visor'?`<button data-visor="${tag.id}" title="暂停在这个画面，检查头盔视线">${tag.id}　·　头盔视角</button>`:
    [...tag.groups].reverse().map(q=>`<button data-id="${q.home}" title="查看 ${q.home} 常住名册">${q.home}　${q.n} 人</button>`).join('')
 }else{who.replaceChildren();delete who.dataset.frame}
 const pair=film&&waterPair(state,c)
 visible(by('filmWater'),!!pair)
 if(pair)by('filmWater').innerHTML=`<small>回收率　/　${pair.label}　·　${pair.unit}</small>`+pair.items.map(v=>`<span>${Math.round(100*v.rate)}% <b>${num(v.stored,0)}</b></span>`).join('')
 by('caption').textContent=line&&ui.cc&&!ui.site?line[ui.cc]:''
 visible(by('siteRead'),ui.site)
 visible(by('cc'),!ui.site)
 document.body.classList.toggle('listening',ui.site)
 if(ui.site){
  const s=localSound.detail()
  const route=`${s.dist.toFixed(1)} m · ${s.ms.toFixed(1)} ms`
  by('siteSource').textContent=s.id
  by('siteRoute').textContent='　'+route
  by('siteRead').title=`听点与声源　${s.id}　${route}${multi||isTest()?'　/　第一路':''}`
 }
 by('screening').innerHTML=film?icons('grid')+'退出正片':icons('play')+'观看正片'
 by('screening').title=film?'保留时码，切到总览':'从第 1 帧播放正片'
 pinMap();panel()
}
let startMs=0,startFrame=0,audioClock=false,generation=0,animation
function pause(){
 ++generation;ui.playing=false;audio.pause();localSound.stop();cancelAnimationFrame(animation)
 by('play').innerHTML=icons('play')
 by('play').title='播放（空格）'
}
function shuttle(speed){
 pause();ui.speed=speed;by('speed').value=String(speed)
 play()
}
function forward(){
 if(ui.speed<0){ui.speed=1;by('speed').value='1'}
 play()
}
function play(){
 pause()
 const back=ui.speed<0
 if(!back&&ui.frame===max)seek(0)
 else if(back&&ui.frame===0)seek(max)
 ui.playing=true;audioClock=false
 const rev=generation
 startFrame=ui.frame;startMs=performance.now()
 if(back)notice('倒放中 · 声轨暂停',1200)
 else if(ui.site){localSound.start(ui.frame)}
 else{
 audio.playbackRate=ui.speed;audio.muted=ui.muted
 if(audio.readyState>=1)audio.currentTime=ui.frame/FPS
 audio.play().then(()=>{if(rev===generation){audioClock=true;if(Math.abs(audio.currentTime-ui.frame/FPS)>.2)audio.currentTime=ui.frame/FPS}}).catch(()=>{if(rev===generation)notice('浏览器未播放音轨，画面按本地时钟运行。')})
 }
 by('play').innerHTML=icons('pause');by('play').title='暂停（空格）'
 const tick=()=>{
  if(!ui.playing||rev!==generation)return
  const siteFrame=!back&&ui.site?localSound.tick():null
  const f=siteFrame??(audioClock?Math.floor(audio.currentTime*FPS+.0001):startFrame+Math.trunc((performance.now()-startMs)*FPS*ui.speed/1000))
  if(f<0||f>=max+1||audioClock&&audio.ended){
    seek(f<0?0:max);return
  }
  if(f!==ui.frame){
   ui.frame=f
   if(ui.shot&&(f<ui.shot.start||f>ui.shot.last)){ui.shot=null;ui.mode='film';ui.locked=false}
   draw()
  }
  animation=requestAnimationFrame(tick)
 }
 tick()
}
function pick(id,zoom=true){
 const member=crewById[id],target=moduleById[member?.home??id]
 if(!target)return
 pause()
 if(isTest())showTab('object',{keep:true})
 ui.shot=null
 const need=member?.sol??target.sol
 if(ui.day.sol<need)ui.frame=frameOf(need,.85)
 ui.member=member||null;ui.id=target.id;ui.locked=true
 if(member&&eventById[member.event]&&atFrame(ui.frame).sol===member.sol){
  ui.id=eventById[member.event].targets[0];ui.mode='section'
 }else if(zoom)ui.mode='inspection'
 else if(isFilm())ui.mode='inspection'
 ui.free=null;showTab('object');panel(true,true)
}
function revealEvent(id,replay=false){
 const e=eventById[id]
 if(!e)return
 pause();ui.shot=null
 showTab('events')
 ui.runningEvent=id;ui.member=null;ui.mode='film';ui.locked=false
 seek(Math.max(0,frameOf(e.start)-(replay?18:0)))
 panel(false,true)
 const el=$('#panel [data-event="'+id+'"]')
 if(el)by('panel').scrollTop=Math.max(0,el.offsetTop-by('panel').offsetTop-40)
 if(replay)forward()
}
function rejoin(autoplay=false){
 const stopped=!ui.playing
 mode('film')
 if(autoplay&&stopped)play()
}
function adjustRate(value){
 const old=by('rate'),s=Number(value)
 ui.rate=clamp(Math.round(s*1000)/1000,80,99)
 ui.variant=experiment(ui.rate/100)
 if(old&&+old.value!==ui.rate)old.value=ui.rate
 draw()
}
function toggleWide(){document.body.classList.toggle('wide');resize()}
function step(act){
 switch(act){
 case 'prev':return seek(ui.frame-1)
 case 'next':return seek(ui.frame+1)
 case 'prevDay':return day(ui.day.sol-1)
 case 'nextDay':return day(ui.day.sol+1)
 case 'focus':pause();return mode('inspection')
 case 'labels':ui.labels=!ui.labels;$('[data-act="labels"]').classList.toggle('on',ui.labels);return draw()
 case 'zoom-in':case 'zoom-out':return nav.zoom(act==='zoom-in'?.79:1.27)
 case 'close':return dialog.close()
 case 'csv':case 'variant':{
  const src=act==='variant'?ui.variant:state
  const body=artifacts(src)['ledger.csv']
  return save(new Blob(['\uFEFF',body],{type:'text/csv;charset=utf-8'}),'SOL-'+bounds+'-r'+num(src.recovery*100,3)+'.csv')
 }
 default:return takeAction(act)
 }
}
const nav=installNavigation(canvas,ui,()=>app.record?.views[0]?.preset,p=>{
 if(ui.playing)pause()
 ui.shot=null;ui.mode='free';ui.locked=true;ui.free=p;draw()
},(x,y)=>{
 const id=app.pick(x,y)
 if(id)pick(id,false)
 else if(ui.playing)pause()
 else notice('拖动旋转，滚轮缩放。点选舱体或成员查看编号。')
})
let canceled=false
function preview(t){
 pause()
 if(dialog.open)dialog.close()
 if(isTest())showTab('life',{keep:true})
 ui.member=null;ui.shot=t;ui.frame=t.start;ui.id=t.id;ui.locked=true;ui.mode='free'
 draw();if(t.last>t.start)forward()
}
async function takeAction(act){
 try{
  if(act==='cancel'){canceled=true;return}
  if(ui.recording)return
  if(act==='load'){by('takeFile').click();return}
  if(!['preview','png','track','mp4'].includes(act))return
  const track=beginShot(app.record,by('trackType').value,Number(by('trackTime').value))
  const onSite=by('trackSound').value==='site'
  const name='SOL-'+track.sol+'-'+track.id+'-f'+track.start+(act==='mp4'&&onSite?'-field':'')
  if(act==='preview'){if(onSite!==ui.site)setListening(onSite,false);return preview(track)}
  if(act==='track'){
    save(new Blob([JSON.stringify(track,null,2)+'\n'],{type:'application/json'}),name+'.camera.json')
    notice('已生成轨迹，可在“导出镜头”中重新读入。')
  }
  if(act==='png'){
    const img=await new Promise(fn=>canvas.toBlob(fn,'image/png'))
    if(!img)throw Error('无法读取画布')
    save(img,name+'.png')
  }
  if(act==='mp4'){
    canceled=false;ui.recording=true
    by('dialogBody').innerHTML='<h3>正在逐帧渲染</h3><p id="doneFrames">准备音画…</p><progress max="1" value="0"></progress><p>请保留当前页面，编码完成后自动保存。</p><button class="ghost" data-act="cancel">取消导出</button>'
    try{
      const blob=await exportVideo(app,canvas,audio,track,(a,b)=>{
       by('doneFrames').textContent=a+' / '+b+' 帧';$('progress').value=a/b
      },()=>canceled,onSite?localSound.prepare():null)
      if(canceled)throw Error('已取消导出')
      save(blob,name+'.mp4')
      dialog.close();notice('已生成 '+name+'.mp4 · '+num(blob.size/1e6)+' MB')
    }finally{ui.recording=false;resize()}
  }
 }catch(e){if(dialog.open)dialog.close();notice(e.message,6000)}
}
function help(){
 modal('使用与查证',`<h3>一座可倒放的火星场站</h3>
 <p>这是模拟重建。第 1 个火星日只有 4 人和 1 顶帐篷。已装入 ${bounds} 个连续日账、${state.events.length} 起重大事件。模型假设浅冰、加固洞段和预置近火船队可用。</p>
 <h3>看电影，或自己找答案</h3><p>“观看正片”从头开始。空格播放或暂停，J / K / L 分别倒放、暂停、正放，倒放时声轨暂停。速度菜单可选慢放。← → 精确移 1 帧，↑ ↓ 移 1 天。按 / 找模块、成员或事件。按 R 从当前时码接回原镜头。字幕可切换中文、英文和关闭。</p>
 <p>拖动环绕，右键或 Shift 拖动平移，滚轮或双指缩放。按 1–6 切换视角。四屏模式可联查井泵、水仓、制氧、接驳和供电。输入 P07 进入汇流柜，选择第 630–638 日的柱子，检查接点、日发电和储能。停在任意位置导出相机轨迹、PNG 或有声短片。自由相机允许穿过结构，标准机位用于核验。</p>
 <h3>随镜头听现场</h3><p>按 S 切换。原声含配乐、旁白与拟音。现场声只合成设备、触点和环境，随镜头计算声像与到达时间。按左上声源读数可查坐标。四屏听左上，日账对照听基准侧。按 M 静音，倒放不出声。</p>
 <h3>怎样读账</h3><p>点选 4 环查看计算明细，日账均为当日结清后的读数。影片为 24 帧/秒的压缩重演，帧内运动按日内相位编排。抵达日成员留在船内，常住名册已记入。温度来自季节与尘量代理。</p>
 <p>水回收率试验只改 1 个参数。选中滑块后，左右键步进 0.1 个百分点，Shift 加方向键步进 0.001 个百分点。库存、回收、取冰和电耗重新逐日计算。出现欠供后保留原人口计划以便量出缺口，不作生存承诺。</p>
 <div class="gridlink"><button data-act="csv">导出基准日账 CSV</button></div>
 <h3>核验文件</h3><p>工程内的 SPEC.md、SOURCES.md 和 evidence 目录分别保留公式、出处与逐次检查。下列入口需要网络，离线运行无需访问。</p>
 <p><a href="https://github.com/Kzggzk/mars-colony-1000-days/blob/main/SPEC.md" target="_blank" rel="noreferrer">查看规格</a>　<a href="https://github.com/Kzggzk/mars-colony-1000-days/blob/main/SOURCES.md" target="_blank" rel="noreferrer">来源目录</a>　<a href="https://github.com/Kzggzk/mars-colony-1000-days" target="_blank" rel="noreferrer">源码</a></p>
 <p>原创三维重建与合成声音 · SOL 1000 Studio<br>Three.js 0.180.0 与 mp4-muxer 5.2.2 · MIT，许可全文嵌入页面源文件。</p>`)
}
dialog.addEventListener('cancel',e=>{if(ui.recording){e.preventDefault();canceled=true}})
dialog.addEventListener('click',e=>{if(e.target===dialog&&!ui.recording)dialog.close()})
function setListening(enabled,announce=true){
 const resume=ui.playing
 pause();ui.site=enabled
 const b=by('listen')
 b.setAttribute('aria-pressed',String(enabled));b.textContent=enabled?'现场':'原声'
 b.title=enabled?'现场声 · 按 S 恢复正片原声':'正片原声 · 按 S 让听点跟随相机'
 by('cc').disabled=enabled
 draw()
 if(announce)notice(enabled?'现场声 · 听点跟随相机，分屏听第一路':'正片原声 · 旁白、配乐与现场混音')
 if(resume)play()
}
function currentNotice(){
 const live=ui.day.eventIds[0]
 pause()
 if(!live){
  const id=ui.day.commissioned[0]
  if(id)pick(id)
  return
 }
 ui.runningEvent=live
 showTab('events',{keep:true})
 const row=$('#panel [data-event="'+live+'"]')
 if(row)by('panel').scrollTop=Math.max(0,row.offsetTop-by('panel').offsetTop-40)
}
function explainSound(){
 pause()
 const q=localSound.detail()
 const vec=a=>a.map(v=>v.toFixed(3)).join('　')
 modal('听点与声源',`<h3>${q.id}　/　${q.name}</h3>
 <p>Sol ${q.sol}　·　${tc(q.frame)}　·　画面 f${q.frame}${isTest()?'　·　左侧基准组':ui.mode==='multi'?'　·　监控 01':''}</p>
 <div class="code">听点 m　${vec(q.eye)}<br>声源 m　${vec(q.xyz)}<br>距离　${q.dist.toFixed(2)} m　/　方位　${Math.abs(q.pan)<.04?'居中':(q.pan<0?'左':'右')+' '+Math.abs(q.pan).toFixed(2)}</div>
 <p>低频直达约 ${q.ms.toFixed(2)} ms，高频约 ${q.highMs.toFixed(2)} ms。沿线估计有 ${q.walls} 层遮挡，最多计 3 层。${q.sample==null?'这是设备或站点的参考位置，未必正发声。':'附近的接触动作在第 '+q.sample.toLocaleString('en-US')+' 个采样点。按当前静止听点外推，低频直达在第 '+q.directArrival.toLocaleString('en-US')+' 点。'}</p>
 <p>坐标沿用三维相机，Y 轴向上。按 240 和 250 m/s 近似薄大气传播，额外保留结构拾振、反射与舱体低频。声场是演示用重建，不能推断人耳在舱外能直接听见。编号与仪表遵循基准日账。</p>`)
}
function toggleAudio(){
 ui.muted=!ui.muted;audio.muted=ui.muted;localSound.mute();by('audio').innerHTML=icons(ui.muted?'mute':'sound')
 by('audio').setAttribute('aria-pressed',ui.muted);notice(ui.muted?'已静音':'正放时开启声音',1250)
}
function cycleCC(){
 if(ui.site)return notice('现场声没有旁白。按 S 可恢复原声和字幕。')
 ui.cc=ui.cc===4?3:ui.cc===3?0:4
 by('cc').textContent=ui.cc===4?'中':ui.cc===3?'EN':'–'
 by('cc').title=ui.cc===4?'中文字幕':ui.cc===3?'英文字幕':'字幕已关闭'
 notice(by('cc').title,1200);draw()
}
function screening(){
 if(isFilm()){pause();ui.mode='whole';ui.shot=null;draw()}
 else{pause();if(isTest()||ui.tab==='events')showTab('life');mode('film');seek(0);forward()}
}
function triggerPlay(){
 if(ui.playing)pause()
 else{if(ui.frame===0&&ui.mode==='inspection'&&ui.tab==='life'&&!ui.locked)mode('film');play()}
}
const commands={
 play:triggerPlay,screening,inspect:()=>pick(ui.id),returnCam:()=>rejoin(),help,
 collapse:toggleWide,cc:cycleCC,audio:toggleAudio,listen:()=>setListening(!ui.site),siteRead:explainSound,sceneMessage:currentNotice,
 fullscreen:async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{notice('此环境不支持全屏。可用右侧收起按钮扩大视图。')}},
 take:()=>modal('导出镜头',takeDialog(app.record,ui.site))
}
const results=by('results'),find=by('find')
function search(){
 clearTimeout(toast);visible(by('notice'),false)
 results.innerHTML=lookup(find.value,ui.day.sol);visible(results,true);results.scrollTop=0
}
find.addEventListener('focus',search);find.addEventListener('input',search)
find.addEventListener('keydown',e=>{
 if(e.key==='Enter'){e.preventDefault();$('#results button')?.click()}
 else if(e.key==='ArrowDown'){e.preventDefault();$('#results button')?.focus()}
 else if(e.key==='Escape'){visible(results,false);find.blur()}
})
results.addEventListener('keydown',e=>{
 if(e.key==='Escape'){find.focus();visible(results,false)}
 if(['ArrowDown','ArrowUp'].includes(e.key)){
   e.preventDefault()
   const next=e.key==='ArrowDown'?e.target.nextElementSibling:e.target.previousElementSibling
   if(next)next.focus();else find.focus()
 }
})
document.addEventListener('pointerdown',e=>{if(!e.target.closest('.search'))visible(results,false)})
document.addEventListener('click',e=>{
 const b=e.target.closest('button')
 if(!b)return
 if(b.closest('#results')){visible(results,false);find.value='';find.blur()}
 const a=b.dataset
 if(ui.recording){if(a.act==='close'||a.act==='cancel')canceled=true;return}
 if(commands[b.id])commands[b.id]()
 else if(a.act)step(a.act)
 else if(a.mode)mode(a.mode)
 else if(a.tab)showTab(a.tab)
 else if(a.id)pick(a.id)
 else if(a.day){day(+a.day);if(b.closest('#results')||b.closest('.quick'))mode('whole')}
 else if(a.loop){if(ui.tab!=='life')showTab('life');ui.loop=a.loop;panel(true,true)}
 else if(a.event)revealEvent(a.event)
 else if(a.replay)revealEvent(a.replay,true)
 else if(a.grid){
   const sol=Number(a.grid)
   if(!state.days[sol-1]?.active.includes('P07'))return
   pause();ui.shot=null;ui.member=null;ui.frame=outageFrame(sol);ui.id='P07'
   ui.locked=true;ui.mode='multi';ui.free=null
   if(ui.tab!=='object')showTab('object',{keep:true})
   else draw()
 }
 else if(a.mirror){
   const sol=+a.mirror
   if(!state.days[sol-1])return
   pause();ui.shot=null;ui.member=null;ui.id='T01';ui.locked=true
   ui.frame=frameOf(sol,1);ui.mode='free';ui.free=directed(atFrame(71));draw()
 }
 else if(a.scope){
   const c=atFrame(+a.scope)
   if(c.frame>max||!state.days[c.sol-1]?.active.includes(c.shot.target))return
   pause();ui.shot=null;ui.member=null;ui.frame=c.frame;ui.id=c.shot.target;ui.locked=true
   ui.mode='free';ui.free=directed(c);draw()
 }
 else if(a.storm||a.final||a.arrive){
   const f=a.final?+a.final:a.arrive?+a.arrive:a.stay!==undefined?+a.stay:frameOf(+a.storm,.8)
   const id=a.final?'T01':a.arrive?'D02':'P10'
   if(!Number.isSafeInteger(f)||f<0||f>max||!state.days[atFrame(f).sol-1]?.active.includes(id))return
   pause();ui.shot=null;ui.member=null;ui.frame=f;ui.id=id
   ui.locked=true;ui.mode='multi';ui.free=null
   if(ui.tab!=='object')showTab('object',{keep:true})
   else draw()
 }
 else if(a.launchwatch){
   if(!ui.day.active.includes(a.launchwatch))return
   pause();ui.shot=null;ui.member=null;ui.id=a.launchwatch
   ui.locked=true;ui.mode='multi';ui.free=null
   if(ui.tab!=='object')showTab('object',{keep:true})
   else draw()
 }
 else if(a.visor){
   const person=crewById[a.visor]
   if(!person||!ui.day.arrivals.includes(person.id))return
   pause();ui.shot=null;pick(person.id);mode('pov')
 }
 else if(a.cabin){
   const person=crewById[a.cabin]
   if(!person||!eventById[person.event])return
   pause();ui.shot=null;ui.frame=frameOf(person.sol);pick(person.id);mode('pov')
 }
 else if(a.reclaim){
   pause();adjustRate(a.reclaim)
   if(!isTest())showTab('test')
   if(ui.day.active.includes('I06')){ui.id='I06';ui.locked=true;mode('macro')}
 }
 else if(a.rate)adjustRate(a.rate)
 else if(b.hasAttribute('data-firstcrop')){mode('film');day(74,0);play()}
})
document.addEventListener('change',async e=>{
 const el=e.target
 if(el.id==='takeFile'&&el.files.length){
  try{
   const f=el.files[0]
   if(f.size>20000)throw Error('文件超过轨迹大小限制')
   preview(loadTake(JSON.parse(await f.text())))
  }catch(err){notice('读入失败。'+err.message,4500)}
 }
 if(el.id==='speed'){
   const resume=ui.playing
   if(resume)pause()
   ui.speed=Number(el.value)
   if(resume)play()
 }
 if(el.id==='jump'){
   day(+el.value);el.value=ui.day.sol;el.blur()
 }
})
by('jump').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();e.target.blur()}})
document.addEventListener('input',e=>{
 if(e.target.id==='scrub')seek(+scrub.value)
 if(e.target.id==='rate')adjustRate(+e.target.value)
})
const tip=by('tip'),ruler=by('ruler')
ruler.addEventListener('pointermove',e=>{
 if(e.pointerType==='touch')return
 const r=ruler.getBoundingClientRect(),frac=clamp((e.clientX-r.left)/r.width,0,1)
 const c=atFrame(Math.round(max*frac));tip.textContent='SOL '+c.sol+'　'+tc(c.frame)
 tip.style.left=clamp(frac*r.width-81,0,r.width-183)+'px';visible(tip,true)
})
ruler.addEventListener('pointerleave',()=>visible(tip,false))
ruler.addEventListener('click',e=>{
 if(!e.target.closest('input,button')){
  const r=ruler.getBoundingClientRect()
  seek((e.clientX-r.left)/r.width*max)
 }
})
const keys=['whole','inspection','pov','macro','section','multi']
document.addEventListener('keydown',e=>{
 if(dialog.open||ui.recording||e.metaKey||e.altKey||e.ctrlKey)return
 if(e.key==='Escape'){visible(results,false);return}
 if(e.target.id==='rate'&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){
   e.preventDefault()
   const dir=['ArrowLeft','ArrowDown'].includes(e.key)?-1:1
   return adjustRate(ui.rate+dir*(e.shiftKey?.001:.1))
 }
 if(e.target.matches('input,select,textarea,[contenteditable]')&&e.target!==scrub)return
 if(e.target===scrub&&e.key===' ')e.target.blur()
 if(e.key===' '){e.preventDefault();triggerPlay();return}
 if(e.key==='/'){e.preventDefault();find.focus();find.select();return}
 const lower=e.key.toLowerCase()
 if(lower==='j')return shuttle(-1)
 if(lower==='k')return pause()
 if(lower==='l')return shuttle(1)
 if(lower==='r')return rejoin()
 if(lower==='c')return cycleCC()
 if(lower==='m')return toggleAudio()
 if(lower==='s')return setListening(!ui.site)
 if(lower==='i')return step('labels')
 if(lower==='f')return commands.fullscreen()
 if(/^[1-6]$/.test(lower))return mode(keys[+lower-1])
 if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'].includes(e.key)){
   e.preventDefault()
   if(e.key==='Home')return seek(0)
   if(e.key==='End')return seek(max)
   const dir=['ArrowLeft','ArrowDown'].includes(e.key)?-1:1
   if(['ArrowDown','ArrowUp'].includes(e.key)||e.shiftKey)day(ui.day.sol+dir)
   else seek(ui.frame+dir)
 }
})
function route(){
 const a=new URLSearchParams(location.hash.slice(1))
 const f=a.get('frame'),s=a.get('sol'),id=a.get('id')?.toUpperCase(),ev=a.get('event')?.toUpperCase()
 if(f!==null&&/^\d+$/.test(f)){mode('film');seek(+f)}
 else if(s!==null&&/^\d+$/.test(s)){day(+s);mode('whole')}
 if(ev&&eventById[ev])revealEvent(ev)
 if(id)pick(id)
 if(a.has('tab'))showTab(a.get('tab'))
 if(a.has('view'))mode(a.get('view'))
 if(a.has('sound'))setListening(a.get('sound')==='site',false)
 if(ui.tab==='life'&&['energy','water','oxygen','food'].includes(a.get('loop'))){ui.loop=a.get('loop');draw();panel(true,true)}
 if(a.has('rate')&&isTest()&&Number.isFinite(+a.get('rate')))adjustRate(+a.get('rate'))
}
window.addEventListener('hashchange',route)
canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();pause();notice('图形上下文已丢失，重新载入后可用时间码回到当前帧。',18000)})
resize()
new ResizeObserver(resize).observe(stage)
new ResizeObserver(spaceAxis).observe(by('transport'))
showTab('life')
route()
visible(by('loading'),false)
window.sol1000={app,ui,state,seek,day,play,pause,mode,pick,showTab,revealEvent,adjustRate,ready:true,frameOf,atFrame,max,tc,draw,preview,loadTake,localSound,setListening}
