// Portable camera tracks with zero-based film-frame addressing and a native
// WebCodecs renderer. A clip contains only fresh scene frames, never viewer UI.
import {measureLag,trimMovie} from './edits.js'
import {Muxer,ArrayBufferTarget} from 'mp4-muxer'
import {FPS,atFrame,frameOf,tc} from '../film/timeline.js'
import {directed} from '../film/camera.js'
import state from '../data/state.json'
const max=frameOf(state.days.length,1)
const schema='sol1000.camera.1'
export function save(blob,filename){
 const a=document.createElement('a'),url=URL.createObjectURL(blob)
 a.href=url;a.download=filename;document.body.append(a);a.click();a.remove()
 setTimeout(()=>URL.revokeObjectURL(url),70000)
}
export function takeDialog(rec){
 const v=rec.views[0],p=v.preset
 return `<h3>${v.target}　·　Sol ${rec.sol}　·　${tc(rec.frame)}</h3>
 <p>先拖动三维画面选好机位，再导出从这一帧起的镜头。接近片尾将自动缩短。分屏取左上视图，视频使用基准账与正片原声。</p>
 <div class="code">XYZ　${p.eye.map(x=>x.toFixed(3)).join('　')} m<br>焦距　${p.mm} mm　 / 　对焦　${p.focus.toFixed(2)} m</div>
 <div class="takeForm"><label>轨迹<select id="trackType"><option value="orbit">缓慢环绕 12°</option><option value="lock">锁定当前机位</option><option value="original">按原片轨迹</option></select></label>
 <label>时长<select id="trackTime"><option value="2">2 秒</option><option value="4" selected>4 秒</option><option value="6">6 秒</option></select></label></div>
 <div class="gridlink"><button data-act="preview">预演并接回正片</button><button data-act="track">导出轨迹 JSON</button><button data-act="png">当前画面 PNG</button></div>
 <div class="linkrow"><button class="hot" data-act="mp4">导出有声 MP4</button><button class="ghost" data-act="load">读入轨迹</button></div>
 <p>MP4 逐帧渲染 1280 × 720、24 fps，需浏览器支持 WebCodecs。预演在最后一帧后自动接回原机位。轨迹文件可在此重新读入，不包含场景素材。</p>
 <input type="file" accept=".json,application/json" id="takeFile" hidden>`
}
export function beginShot(rec,style='orbit',duration=4){
 const {frame}=rec,{target,preset}=rec.views[0]
 return {schema,seed:state.seed,start:frame,last:Math.min(max,frame+duration*FPS-1),tc:tc(frame),fps:FPS,sol:rec.sol,id:target,style,origin:structuredClone(preset)}
}
export function loadTake(track){
 const {start,last,id,origin,style,seed,fps}=track??{}
 const validVec=v=>Array.isArray(v)&&v.length===3&&v.every(x=>Number.isFinite(x)&&Math.abs(x)<=2000)
 const inRange=(v,lo,hi)=>Number.isFinite(v)&&v>=lo&&v<=hi
 if(track?.schema!==schema||seed!==state.seed||fps!==FPS||!Number.isInteger(start)||!Number.isInteger(last)||start<0||last<start||last>max||last-start>=FPS*6||
 !['orbit','lock','original'].includes(style)||!state.days[atFrame(start).sol-1].active.includes(id)||track.sol!==atFrame(start).sol||
 !validVec(origin?.eye)||!validVec(origin?.at)||!inRange(origin.mm,10,200)||!inRange(origin.aperture,.7,40)||!inRange(origin.focus,.005,3000)||typeof origin.section!=='boolean'||
 Math.hypot(...origin.eye.map((x,i)=>x-origin.at[i]))<.01)throw Error('轨迹格式、时码、坐标或已投运目标不符合当前工程。')
 return {schema,start,last,id,origin:{eye:origin.eye,at:origin.at,focus:origin.focus,mm:origin.mm,aperture:origin.aperture,section:origin.section},style,seed,fps,sol:track.sol,tc:tc(start)}
}
export function clipAt(track,frame){
 if(track.style==='original')return directed(atFrame(frame))
 const p=track.origin
 if(track.style==='lock')return p
 const t=(frame-track.start)/Math.max(1,track.last-track.start)
 const a=t*t*(3-2*t)*Math.PI/15,x=p.eye[0]-p.at[0],z=p.eye[2]-p.at[2]
 return {...p,eye:[p.at[0]+x*Math.cos(a)+z*Math.sin(a),p.eye[1],p.at[2]+z*Math.cos(a)-x*Math.sin(a)]}
}
async function firstSupported(Encoder,candidates){
 for(const cfg of candidates)try{if((await Encoder.isConfigSupported(cfg)).supported)return cfg}catch{}
 throw Error('浏览器缺少视频或音频编码器。可下载轨迹 JSON 并用本地命令渲染。')
}
export async function exportVideo(app,canvas,audio,track,progress,canceled){
 if(!window.VideoEncoder||!window.AudioEncoder)throw Error('请使用带 WebCodecs 的桌面版 Chrome 或 Edge，或下载轨迹文件。')
 const w=1280,h=720,rate=48000,samples=rate/FPS,length=track.last-track.start+1
 const base={width:w,height:h,bitrate:9_000_000,framerate:FPS,latencyMode:'realtime'}
 const vc=await firstSupported(VideoEncoder,[{...base,codec:'avc1.42001f',avc:{format:'avc'}},{...base,codec:'vp09.00.31.08'}])
 const ac=await firstSupported(AudioEncoder,['mp4a.40.2','opus'].map(codec=>({codec,numberOfChannels:2,sampleRate:rate,bitrate:160000})))
 const muxer=new Muxer({target:new ArrayBufferTarget(),video:{codec:vc.codec.startsWith('avc')?'avc':'vp9',width:w,height:h,frameRate:FPS},
 audio:{codec:ac.codec==='opus'?'opus':'aac',sampleRate:rate,numberOfChannels:2},fastStart:false,firstTimestampBehavior:'offset'})
 let failure=null,nVideo=0,nAudio=0
 const error=e=>{failure=e}
 const video=new VideoEncoder({output(chunk,metadata){try{muxer.addVideoChunk(chunk,metadata);nVideo++}catch(e){error(e)}},error})
 const sound=new AudioEncoder({output(chunk,metadata){try{muxer.addAudioChunk(chunk,metadata);nAudio++}catch(e){error(e)}},error})
 try{
   const mix=new OfflineAudioContext(2,1,rate)
   const decoded=await mix.decodeAudioData(await (await fetch(audio.src)).arrayBuffer())
   const L=decoded.getChannelData(0),R=decoded.getChannelData(1)
   app.resize(w,h);video.configure(vc);sound.configure(ac)
   for(let i=0;i<length;i++){
    if(failure)throw failure
    if(canceled())throw Error('已取消导出')
    const f=i+track.start,timestamp=Math.round(i*1e6/FPS),duration=Math.round((i+1)*1e6/FPS)-timestamp
    app.draw(f,{mode:track.style==='original'?'film':'free',selected:track.id,free:clipAt(track,f),film:true})
    const v=new VideoFrame(canvas,{timestamp,duration})
    video.encode(v,{keyFrame:i%48===0});v.close()
    const buf=new Float32Array(samples*2)
    buf.set(L.subarray(f*samples,(f+1)*samples));buf.set(R.subarray(f*samples,(f+1)*samples),samples)
    const a=new AudioData({format:'f32-planar',sampleRate:rate,numberOfFrames:samples,numberOfChannels:2,timestamp,data:buf})
    sound.encode(a);a.close();progress(i+1,length)
    if(i%2===0||video.encodeQueueSize>5)await new Promise(fn=>requestAnimationFrame(fn))
    if(video.encodeQueueSize>9)await video.flush()
   }
   await Promise.all([video.flush(),sound.flush()])
   if(failure)throw failure
   if(nVideo!==length||nAudio<1)throw Error('编码器输出不完整。')
   muxer.finalize()
   const buffer=muxer.target.buffer
   const decodedVideo=await mix.decodeAudioData(buffer.slice(0))
   const src=L.subarray(track.start*samples,(track.last+1)*samples)
   const sync=measureLag(src,decodedVideo.getChannelData(0))
   if(sync.correlation<.48&&src.some(x=>Math.abs(x)>.0001))throw Error('导出音画相关性不足，未保存错位片段。')
   const pieces=trimMovie(buffer,rate,sync.lag,length*samples)
   const result=new Blob(pieces,{type:'video/mp4'})
   window.sol1000.lastExport={frames:length,...sync,audio:ac.codec,video:vc.codec,bytes:result.size}
   return result
 }finally{
   if(video.state!=='closed')video.close()
   if(sound.state!=='closed')sound.close()
 }
}
