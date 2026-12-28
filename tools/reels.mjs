// Bake review reels only. The actual viewer always draws the live scene.
import fs from 'node:fs'
import path from 'node:path'
import {createHash} from 'node:crypto'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import {studio} from './studio.mjs'
import {atFrame,frameOf,tc,FPS} from '../film/timeline.js'
const data=JSON.parse(fs.readFileSync('data/state.json'))
const out=process.argv[2]||'.cache/events',list=process.argv.slice(3)
const events=data.events.filter(e=>list.length===0||list.includes(e.id))
const audio=process.env.MIX||'.cache/sound/mix.wav'
const sha=x=>createHash('sha256').update(x).digest('hex')
const s=await studio({w:960,h:540,cinema:true,samples:2})
try{
 for(const e of events){
  const dir=path.join(out,e.id)
  fs.mkdirSync(dir,{recursive:true})
  const first=Math.max(0,frameOf(e.start)-(e.id==='E11'?38:e.id==='E13'?44:e.id==='E15'?47:e.id==='E16'?71:e.id==='E17'?28:e.id==='E18'?35:24))
  const end=frameOf(e.id==='E11'?572:e.id==='E13'?669:e.id==='E01'?75:e.end,1)
  const last=Math.min(frameOf(data.days.length,1),end+(e.id==='E11'?12:e.id==='E16'?48:e.id==='E17'?42:e.id==='E18'?312:24))
  const n=last-first+1
  const cut=path.join(dir,'review.mp4')
  const args=['-v','error','-y','-f','image2pipe','-framerate','24','-c:v','mjpeg','-i','pipe:0','-ss',String(first/FPS),'-i',audio,'-t',String(n/FPS),'-c:v','libx264','-preset','fast','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movie_timescale','48000','-video_track_timescale','48000','-movflags','+faststart',cut]
  const proc=spawn('ffmpeg',args,{stdio:['pipe','ignore','inherit']})
  const done=once(proc,'close')
  const frameLog=[]
  const key=new Set([first,frameOf(e.start-1,1),frameOf(e.start),frameOf(e.start,.36),frameOf(e.start,.58),frameOf(e.start,.8),frameOf(e.end,1),frameOf(e.peak,.6),frameOf(e.end+1),last])
  if(e.id==='E17'||e.id==='E18')for(const f of [2800,2803,2807,2816,2824,2827,2828,2847,2848,2867,2868,2878,2883,2884,2899,2903,2904,2920,2946,2947,2967,2968,2999,3000,3012,3013,3033,3034,3047,3048,3058,3070,3071,3080,3081,3086,3087,3088,3094,3101,3106,3107,3117,3124,3125,3143,3144,3166,3188,3189,3218,3219,3246,3263,3264,3270,3287,3312,3335,3346,3347,3365,3366,3372,3373,3389,3405,3406,3407,3416,3417,3421,3439,3455])if(f>=first&&f<=last)key.add(f)
  if(e.id==='E16')for(const frame of [2611,2615,2622,2634,2635,2654,2678,2681,2682,2701,2702,2709,2710,2711,2715,2716,2718,2728,2734,2735,2744,2745,2749,2752,2753,2759,2769,2770,2786,2787])key.add(frame)
  if(e.id==='E15')for(const f of [2478,2479,2484,2488,2492,2496,2497,2513,2541,2542,2549,2550,2561,2562,2574,2575,2584,2585,2589,2590,2597,2598,2610])key.add(f)
  if(e.id==='E01')for(const d of [42,65,74,75,76])key.add(frameOf(d,.7))
  if(e.kind==='fault'||e.kind==='storm')for(let k=e.start;k<=e.end+1;k+=2)key.add(frameOf(k,.65))
  if(e.kind==='supply')for(let t of [.11,.26,.45,.56,.60,.65,.76,.89,.96])key.add(frameOf(e.start,t))
  try{
   for(let frame=first;frame<=last;frame++){
    const {img,report:r,rec}=await s.grab(frame,'film',null,'image/jpeg',.971)
    const day=data.days[r.sol-1],id=rec.views[0].target
    assert.equal(day.sol,atFrame(frame).sol);assert.deepEqual([...r.visible].sort(),[...day.active].sort())
    assert.deepEqual(r.crew,data.crew.slice(0,day.population).map(c=>c.id))
    assert.deepEqual(r.ships,data.events.filter(q=>q.start===day.sol&&q.kind==='supply').flatMap(q=>q.targets))
    assert.ok(r.visible.includes(id));assert.ok(rec.views[0].preset.eye.every(x=>Number.isFinite(x)))
    if(!proc.stdin.write(img))await once(proc.stdin,'drain')
    if(key.has(frame))fs.writeFileSync(path.join(dir,'f'+String(frame).padStart(4,'0')+'-s'+String(day.sol).padStart(4,'0')+'.jpg'),img)
    frameLog.push([frame,tc(frame),day.sol,+rec.phase.toFixed(5),id,day.population,day.moduleCount,day.offline.join('|'),day.eventIds.join('|'),+day.dust.toFixed(4),r.ships.join('|'),sha(img)])
   }
  } finally {proc.stdin.end()}
  assert.equal((await done)[0],0)
  const meta={event:e,first,last,frames:n,srcIn:tc(first),srcOut:tc(last),renderer:s.page?await s.page.evaluate(()=>sol1000.app.renderer):'',sha256:sha(fs.readFileSync(cut)),shots:[...key].sort((a,b)=>a-b),columns:['frame','tc','sol','dayPhase','cameraTarget','crew','installed','offline','events','dust','ships','jpegSha256'],records:frameLog}
  fs.writeFileSync(path.join(dir,'review.json'),JSON.stringify(meta,null,1)+'\n')
  console.log(e.id,n,tc(first),tc(last),meta.sha256.slice(0,12))
 }
}finally{await s.close()}

