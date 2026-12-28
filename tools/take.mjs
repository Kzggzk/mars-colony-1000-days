// Offline fallback and high resolution camera render. A handoff begins on
// exactly the next original frame; the scene and sound never restart.
import {readFileSync,writeFileSync,existsSync,mkdirSync,renameSync,statSync} from 'node:fs'
import {dirname,basename} from 'node:path'
import {parseArgs} from 'node:util'
import {createHash} from 'node:crypto'
import {once} from 'node:events'
import {spawn,execFileSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {studio} from './studio.mjs'
import {clipAt,validateTrack} from '../film/track.js'
import {atFrame,frameOf,tc,FPS} from '../film/timeline.js'
const {values:v,positionals:[source,out]}=parseArgs({allowPositionals:true,options:{
  size:{type:'string',default:'1080'},rejoin:{type:'string',default:'0'},mix:{type:'string'},replace:{type:'boolean'}
}})
if(!source||!out||!out.endsWith('.mp4'))throw Error('node tools/take.mjs shot.camera.json out.mp4 [--size 720|1080|2160] [--rejoin seconds]')
assert(statSync(source).size<=20000)
const data=JSON.parse(readFileSync('data/state.json')),track=validateTrack(data,JSON.parse(readFileSync(source)))
const sha=b=>createHash('sha256').update(b).digest('hex')
const file=p=>sha(readFileSync(p))
const h=Number(v.size),w=h*16/9,more=Number(v.rejoin)
assert.ok([720,1080,2160].includes(h)&&Number.isFinite(more)&&more>=0&&more<=30)
const audio=v.mix??(existsSync('.cache/sound/mix.wav')?'.cache/sound/mix.wav':'film/sources/viewer.mp3')
if(!existsSync(audio))throw Error('Build the original mix first.')
if(!v.mix&&audio.endsWith('.wav')){
 const info=JSON.parse(readFileSync('.cache/sound/mix.json'))
 assert.equal(info.frame_count,frameOf(data.days.length,1)+1)
 assert.equal(info.tracks.mix.sha256,file(audio))
}
const first=track.start,last=Math.min(track.last+Math.round(more*FPS),frameOf(data.days.length,1))
const tmp=out+'.part.mp4',receipt=out+'.json',through=last-first+1
if(!v.replace&&[out,receipt,tmp].some(existsSync))throw Error('Output exists; choose a new file or pass --replace')
mkdirSync(dirname(out),{recursive:true})
const processArgs=['-v','error','-nostdin','-y','-framerate','24','-f','image2pipe','-c:v','png','-i','pipe:0','-i',audio,
 '-map','0:v','-map','1:a','-af','aresample=48000,atrim=start_sample='+first*2000+':end_sample='+(last+1)*2000+',asetpts=PTS-STARTPTS',
 '-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf','15','-c:a','aac','-ar','48000','-b:a','256k','-movflags','+faststart','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-metadata','title=SOL 1000 / '+track.id+' / '+tc(first),'-timecode',tc(first),tmp]
const s=await studio({w,h,cinema:true,samples:2})
const start=Date.now(),records=[]
const proc=spawn('ffmpeg',processArgs,{stdio:['pipe','ignore','inherit']})
let streamError=null
proc.stdin.on('error',e=>{streamError=e})
const ended=once(proc,'close')
try{
 for(let f=first;f<=last;f++){
   if(streamError)throw streamError
   const t=atFrame(f),film=f>track.last||track.style==='original'
   const {img,rec,report}=await s.grab(f,film?'film':'free',film?null:track.id,'image/png',1,film?null:clipAt(track,f))
   const d=data.days[t.sol-1]
   assert.equal(report.frame,f)
   assert.equal(report.width,w);assert.equal(report.height,h)
   assert.equal(report.crew.length,d.population)
   assert.deepEqual(report.visible,d.active)
   if(!proc.stdin.write(img))await once(proc.stdin,'drain')
   records.push({frame:f,tc:tc(f),sol:d.sol,original:film,camera:rec.views[0],sha256:sha(img)})
 }
}finally{proc.stdin.end();await s.close()}
assert.equal((await ended)[0],0)
const decoded=execFileSync('ffmpeg',['-v','error','-xerror','-i',tmp,'-map','0:v:0','-vf','scale=32:18,format=gray','-f','rawvideo','pipe:1'],{maxBuffer:8e6})
assert.equal(decoded.length,through*32*18)
const pcm=execFileSync('ffmpeg',['-v','error','-xerror','-i',tmp,'-map','0:a:0','-ac','2','-ar','48000','-f','s16le','pipe:1'],{maxBuffer:12e6})
assert(Math.abs(pcm.length/4-through*2000)<1024)
renameSync(tmp,out)
const proof={result:'PASS',output:basename(out),width:w,height:h,fps:FPS,first,last,frames:through,
 rejoin:last>track.last?track.last+1:null,audioFrameSamples:through*2000,audioDecodedPadded:pcm.length/4,
 state:file('data/state.json'),source:file(source),mix:file(audio),outputSha256:file(out),elapsedMs:Date.now()-start}
writeFileSync(receipt,JSON.stringify({...proof,records},null,2)+'\n')
console.log(JSON.stringify(proof,null,2))
