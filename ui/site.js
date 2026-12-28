import {makeField,blockSize,rate} from '../film/field.js'
import {atFrame,FPS,frameOf} from '../film/timeline.js'
import {directed,inspection} from '../film/camera.js'
import {clipAt} from '../film/track.js'
import {cabinView} from '../scene/cabin.js'
import {quartet} from './watch.js'
import table from '../film/site.json'

// Each buffer starts on the actual frame's sample boundary. No source survives
// a seek. The clock is read from the same AudioContext that drives the speakers.
export function listening(state,ui,getRecord,notify){
 let model,ctx,bus,first=0,head=0,origin=0,playing=false,speed=1,stalls=0,emitted=0,serial=0
 const last=frameOf(state.days.length,1)
 const prepare=()=>model??=makeField(state,table)
 const nodes=new Set()
 function pose(f){
  const rec=getRecord(),v=rec.views[0]
  const c=atFrame(f),d=state.days[c.sol-1],aspect=rec.width/rec.height
  if(f===rec.frame)return v.preset
  if(ui.shot){
   if(f>=ui.shot.start&&f<=ui.shot.last)return clipAt(ui.shot,f)
   return directed(c)
  }
  if(ui.mode==='film')return directed(c)
  const id=d.active.includes(ui.id)?ui.id:c.shot.target
  if(ui.mode==='multi'&&!ui.member)return quartet(state,d,id,c,aspect)?.[0]?.preset??inspection('whole',id,d,aspect)
  if(ui.mode==='free'&&ui.free)return ui.free
  if(ui.member&&ui.mode==='pov'){
    const ix=d.arrivals.indexOf(ui.member.id)
    if(ix>=0&&id.startsWith('D'))return cabinView(id,c.phase,ix,ui.member.id,c.sol>=872?c.seconds:undefined)
    if(d.sol===rec.sol||!v.aboard)return v.preset
  }
  if(ui.mode==='multi')return v.preset
  return inspection(ui.mode,id,d,ui.tab==='test'?aspect/2:aspect)
 }
 function mute(){
  if(!ctx||!bus)return
  bus.gain.cancelScheduledValues(ctx.currentTime)
  bus.gain.setTargetAtTime(ui.muted?0:1,ctx.currentTime,.004)
 }
 function stop(){
  ++serial;playing=false
  for(const node of nodes){node.onended=null;try{node.stop();node.disconnect()}catch{}}
  nodes.clear()
 }
 const playhead=()=>Math.max(first,Math.floor(first+(ctx.currentTime-origin)*FPS*speed+.00001))
 function fill(){
  if(!playing)return
  const now=ctx.currentTime
  if(playhead()>head){stalls+=playhead()-head;head=Math.min(playhead(),last+1)}
  while(head<=last){
   const f=head,when=origin+(f-first)/(FPS*speed)
   if(when>now+Math.max(.116,.060/speed))break
   const follow=Math.min(last,f+1)
   const cut=ui.shot?(f===ui.shot.last||(ui.shot.style==='original'&&atFrame(f).shot.last===f)):
      ui.mode==='film'&&atFrame(f).shot.last===f
   const fromCut=(ui.mode==='film'||ui.shot?.style==='original')&&atFrame(f).shot.first===f
   const [left,right]=model.block(f,pose(f),pose(follow),{cut,fromCut,reuse:true})
   const b=ctx.createBuffer(2,blockSize,rate)
   b.copyToChannel(left,0);b.copyToChannel(right,1)
   const node=ctx.createBufferSource()
   node.buffer=b;node.playbackRate.value=speed
   node.connect(bus)
   const offset=Math.max(0,ctx.currentTime-when)*speed
   if(offset<b.duration){
    node.onended=()=>{nodes.delete(node);node.disconnect()}
    nodes.add(node);node.start(Math.max(when,ctx.currentTime),offset)
    emitted++
   }else{node.disconnect();stalls++}
   head++
  }
 }
 function start(f){
  stop()
  try{
   if(!ctx){ctx=new AudioContext({sampleRate:rate,latencyHint:'interactive'});bus=ctx.createGain();bus.connect(ctx.destination)}
   const g=serial
   ctx.resume().catch(()=>{if(g===serial){stop();notify('无法启动现场声，请重新点按播放。')}})
   prepare()
   first=head=f;speed=ui.speed;stalls=emitted=0
   origin=ctx.currentTime+.048
   bus.gain.value=ui.muted?0:1
   playing=true;fill()
   return true
  }catch{stop();notify('此浏览器无法启用现场声，保留画面。');return false}
 }
 function tick(){
   if(!playing)return null
   fill()
   return playhead()
 }
 function detail(){
   const rec=getRecord(),v=rec.views[0]
   return prepare().probe(rec.frame,v.preset,v.target)
 }
 function stats(){return {playing,head,stalls,emitted,active:nodes.size,rate:ctx?.sampleRate??null,time:ctx?.currentTime??null,origin}}
 return {prepare,detail,start,tick,stop,mute,stats}
}
