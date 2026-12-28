// A seek-independent, first-person *effects* submix. The editorial mix and its
// recorded score remain in mix.py. Positive depth here is a propagation distance.
import {atFrame,frameOf,FPS,FRAMES} from './timeline.js'
import {anchors,layout} from '../scene/layout.js'
import {landingPose} from '../scene/motion.js'
import {compressorPose} from '../scene/oxygen.js'
export const rate=48000, blockSize=rate/FPS
const clamp=(v,lo=0,hi=1)=>Math.min(hi,Math.max(lo,v))
const TAU=Math.PI*2
const mod=(x,n)=>((x%n)+n)%n
function random(seed){
 let x=seed>>>0 || 13
 return ()=>{x^=x<<13;x^=x>>>17;x^=x<<5;return (x>>>0)/2147483648-1}
}
function idseed(s){return [...s].reduce((x,c)=>Math.imul(x^c.charCodeAt(0),16777619)>>>0,2166136261)}
function ring(seed,decay,n=131072){
 const src=random(seed),b=new Float32Array(n)
 let y=0
 for(let k=-2048;k<n;k++){
   const v=(y+=decay*(src()-y))
   if(k>=0)b[k]=v
 }
 const mean=b.reduce((v,x)=>v+x,0)/n
 for(let k=0;k<n;k++)b[k]-=mean
 const rms=Math.sqrt(b.reduce((v,x)=>v+x*x,0)/n)
 // Soft, continuous loop boundary. No absolute-phase state is kept.
 for(let k=0;k<n;k++)b[k]*=clamp(Math.min(k,n-1-k)/320)/rms
 return b
}
function interpolate(b,t){
 const k=Math.floor(t)
 return k<0||k+1>=b.length?0:b[k]+(t-k)*(b[k+1]-b[k])
}
// The same intervening-cylinder proxy as the film mix. No ray claims to
// distinguish individual glass plies or openings in a pressure boundary.
export function pathTo(ear,target,id,day){
 const [x,y,z]=ear.eye
 const dx=target[0]-x,dy=target[1]-y,dz=target[2]-z
 const dist=Math.hypot(dx,dy,dz),fx=ear.at[0]-x,fz=ear.at[2]-z
 const azi=(fx*dz-fz*dx)/Math.max(1e-9,dist*Math.hypot(fx,fz))
 let occluded=0
 for(const k of day.active){
  if(k===id||k[0]==='P'||k[0]==='D')continue
  const q=layout[k],t=((q.x-x)*dx+(q.z-z)*dz)/Math.max(.001,dx*dx+dz*dz)
  if(.03<t&&t<.97&&y+t*dy<anchors[k].center[1]*1.3&&Math.hypot(x+dx*t-q.x,z+dz*t-q.z)<q.radius*.43){
    if(++occluded>=3)break
  }
 }
 return {id,xyz:target,dist,pan:clamp(azi*1.4,-.94,.94),ms:dist*1000/240,highMs:dist*1000/250,
   walls:occluded,gain:(.73**occluded)/(1+dist/9)**.9,high:(.51**occluded)*Math.exp(-dist/16)}
}
// Four kinds of contact. Resonance, broadband attack, body and ring decay are
// causal, non-musical foley. No audio bank or browser network fetch is used.
const materials={
 relay:[970,3410,.060,.021,.14],clamp:[214,1690,.125,.045,.22],
 steel:[420,2530,.20,.029,.19],foot:[62,465,.194,.094,.41]
}
function transient(c){
 const [low,high,tail,bite,grit]=materials[c.shape]
 const seed=idseed(c.label+c.sample),src=random(seed),m=Math.sqrt(Math.max(.2,c.mass))
 const n=Math.ceil(rate*tail*5.1),a=new Float32Array(n),b=new Float32Array(n)
 const f=low*(1+.037*src())/m,g=high*(1+.07*src())/Math.sqrt(m)
 let x=0
 for(let i=0;i<n;i++){
  const t=i/rate,r=src(),s=clamp((n-1-i)/400)*clamp(i/14)
  x+=.045*(r-x)
  a[i]=s*(Math.sin(TAU*f*t)*.62+Math.sin(TAU*f*1.754*t)*.27+x*2.3)*Math.exp(-t/tail)
  b[i]=s*((r+grit*x)*.72+Math.sin(TAU*g*t)*.36+Math.sin(TAU*g*1.414*t)*.21)*Math.exp(-t/bite)
 }
 return [a,b]
}
const left=pan=>Math.sqrt((1-pan)*.5),right=pan=>Math.sqrt((1+pan)*.5)
const monitors={I:'drive',P:'base',G:'center',O:'axis'}
function sourceAnchor(id){return anchors[id][monitors[id[0]]]||anchors[id].center}
function entity(id){
 const k=idseed(id),c=id[0]
 return {seed:k,phase:k%131072,hz:({I:62,O:88,G:43,P:51})[c]*(1+(k%39-19)*.0034),
   loud:({I:.019,O:.017,G:.008,P:.012})[c],xyz:sourceAnchor(id)}
}
export function makeField(state,table){
 if(!Array.isArray(table)||!table.length)throw Error('Missing site contact table')
 const last=frameOf(state.days.length,1)
 let prev=-1
 const impacts=table.map(([sample,id,shape,xyz,mass,amp,label])=>{
   if(!Number.isInteger(sample)||sample<0||sample>=(last+1)*blockSize||sample<prev||!state.days[atFrame(Math.floor(sample/blockSize)).sol-1].active.includes(id)||!layout[id]||!Object.hasOwn(materials,shape)||!Array.isArray(xyz)||!xyz.every(Number.isFinite)||xyz.length!==3||!Number.isFinite(mass)||mass<=0||!Number.isFinite(amp)||amp<=0)throw Error('Bad contact '+id)
   prev=sample
   return {sample,id,shape,xyz,mass,amp,label}
 })
 const sounds=new Map(),voices=new Map(),breeze=ring(8121,.006),air=ring(8621,.105),bass=ring(9039,.016)
 const equipment=Object.fromEntries(state.modules.map(m=>[m.id,m]))
 const flights=Object.fromEntries(state.events.filter(e=>e.kind==='supply').map(e=>[e.start,e]))
 const faults=Object.fromEntries(state.events.filter(e=>e.kind==='fault').flatMap(e=>e.targets.map(id=>[id,e])))
 const A=new Float32Array(blockSize),B=new Float32Array(blockSize)
 const history=new Map()
 function dayAt(f){return state.days[atFrame(clamp(f,0,last)).sol-1]}
 function context(f){
   if(history.has(f))return history.get(f)
   const c=atFrame(f),day=dayAt(f)
   const prior=dayAt(f-1),next=dayAt(f+1),ev=flights[day.sol],run=id=>day.active.includes(id)&&!day.offline.includes(id)
   const machines=[]
   for(const id of day.active){
    if(!monitors[id[0]])continue
    const on=run(id)
    if(!voices.has(id))voices.set(id,entity(id))
    let v=on?1:0,w=v
    if(id[0]==='O'){
      const motion=compressorPose(equipment[id],faults[id],day,c.seconds,{phase:c.phase,offline:!on})
      v=motion.speed
      const cc=atFrame(Math.min(last,f+1)),nd=next
      w=compressorPose(equipment[id],faults[id],nd,cc.seconds,{phase:cc.phase,offline:nd.offline.includes(id)}).speed
    }else{
      if(!prior.active.includes(id)||prior.offline.includes(id))v=0
      if(!next.active.includes(id)||next.offline.includes(id))w=0
    }
    if(v||w)machines.push({id,voice:voices.get(id),v,w})
   }
   const pack={c,day,ev,machines,next,prior}
   if(history.size>48)history.delete(history.keys().next().value)
   history.set(f,pack)
   return pack
 }
 function probe(f,pose,selected){
   const {c,day,ev,machines}=context(f)
   let id=day.active.includes(selected)?selected:c.shot.target
   let contact=null,dt=Infinity
   for(const hit of impacts){
    const d=Math.abs(hit.sample/rate-f/FPS)
    if(hit.id===id&&d<dt&&d<.55){dt=d;contact=hit}
   }
   const p=ev?.targets.includes(id)&&landingPose(c.phase)
   const xyz=contact?.xyz||(p?[layout[id].x,p.altitude+p.suspension+.741,layout[id].z]:sourceAnchor(id))
   const path=pathTo(pose,xyz,id,day)
   return {...path,eye:pose.eye.slice(),frame:f,sol:day.sol,name:contact?.label??(p?'接驳舱':monitors[id[0]]?'设备位置':'站点中心'),
    sample:contact?.sample??null,directArrival:contact?Math.round(contact.sample+rate*path.ms/1000):null,online:machines.some(q=>q.id===id)}
 }
 function block(f,pose,follow=pose,opts={}){
   if(!Number.isInteger(f)||f<0||f>last)throw RangeError('Outside the acoustic timeline')
   const {c,day,ev,machines,next}=context(f),start=f*blockSize
   if(!follow||opts.cut)follow=pose
   const l=opts.reuse?A:new Float32Array(blockSize),r=opts.reuse?B:new Float32Array(blockSize)
   l.fill(0);r.fill(0)
   const wind=.0065+.013*day.dust,windEnd=.0065+.013*next.dust
   if(!opts.isolate)for(let i=0;i<blockSize;i++){
     const n=start+i,t=i/blockSize,w=wind*(1-t)+windEnd*t
     const drift=breeze[n&131071],h=air[(n+1141)&131071]
     l[i]=w*(drift+.27*bass[(n+43811)&131071]+.21*h)
     r[i]=w*(.84*drift+.36*breeze[(n+197)&131071]+.29*bass[n&131071]+.16*air[(n+1123)&131071])
   }
   const pairs=(xyz,id,x2=xyz)=>[pathTo(pose,xyz,id,day),pathTo(follow,x2,id,day)]
   const sources=[]
   for(const q of machines){
    if(opts.isolate&&opts.isolate!==q.id)continue
    const {id,voice}=q,[a,b]=pairs(voice.xyz,id)
    sources.push({...q,a,b,power:a.gain*voice.loud})
   }
   // Complementary stereo gain and retarded time. A modest structural bus
   // keeps distant installations audible in the interactive engineering view.
   for(const {a,b,v,w,voice} of sources){
    const dl=a.ms*48,dd=(b.ms-a.ms)*48/blockSize
    const lo=voice.loud,az=a.pan,g0=lo*v*a.gain,g1=lo*w*b.gain
    const l0=left(az)*g0,r0=right(az)*g0
    const ls=(left(b.pan)*g1-l0)/blockSize,rs=(right(b.pan)*g1-r0)/blockSize
    const nu=TAU*voice.hz/rate,phase=voice.phase
    const step=clamp(1-dd,.66,1.5),omega=step*nu
    const sn=Math.sin(omega),cs=Math.cos(omega)
    let pos=start-dl+phase,x=Math.sin(pos*nu),y=Math.cos(pos*nu)
    for(let i=0;i<blockSize;i++){
     const j=Math.floor(pos),m=j&131071,part=pos-j
     const high=a.high+(b.high-a.high)*(i/blockSize)
     const low=bass[m]+part*(bass[(m+1)&131071]-bass[m])
     const e=.66*x+.36*low+(.27*air[m]+.37*x*y)*high
     l[i]+=e*(l0+ls*i);r[i]+=e*(r0+rs*i)
     const tx=x*cs+y*sn;y=y*cs-x*sn;x=tx;pos+=step
    }
   }
   // Arrival plume uses the exact drawing pose and throttle window of the film.
   if(ev&&(!opts.isolate||opts.isolate===ev.targets[0])){
     const id=ev.targets[0],p=layout[id],c1=atFrame(Math.min(last,f+1))
     const at=phase=>{const v=landingPose(phase);return [p.x,v.altitude+v.suspension+.741,p.z]}
     const u2=c1.sol===day.sol?c1.phase:1
     const [a,b]=pairs(at(c.phase),id,at(u2))
     for(let i=0;i<blockSize;i++){
       const t=i/blockSize,u=c.phase+(u2-c.phase)*t
       const pan=a.pan+(b.pan-a.pan)*t
       const dt=a.ms+(b.ms-a.ms)*t
       const k=Math.floor(start+i-dt*48)
       const thrust=clamp(u/.037)*clamp((.64-u)/.12)
       const roar=thrust*(.105*bass[k&131071]+.043*breeze[(k+18121)&131071]+.03*air[(k+1123)&131071]*a.high)
       const pulse=roar*Math.sqrt(a.gain+(b.gain-a.gain)*t)
       l[i]+=pulse*left(pan);r[i]+=pulse*right(pan)
     }
   }
   for(const hit of impacts){
     const startAt=start-hit.sample
     if(startAt<-blockSize)break
     if(opts.isolate&&opts.isolate!==hit.id)continue
     // No near-time truncation for free cameras. The far plane is 3600 m.
     if(startAt>rate*18)continue
     const [a,b]=pairs(hit.xyz,hit.id)
     if(startAt>rate*(1.4+Math.max(a.ms,b.ms)/1000))continue
     if(!sounds.has(hit)){
       if(sounds.size>=32)sounds.delete(sounds.keys().next().value)
       sounds.set(hit,transient(hit))
     }
     const [body,edge]=sounds.get(hit)
     const taps=[
       // delay (s), gain, treble, side, structure, echo
       [0,.26,.81,1,true,false],[0,.86,1,1,false,false],
       [.019,.21,.63,-.66,false,true],[.057,.115,.24,.63,false,true],
       [.127,.079,.18,-.30,false,true],[.204,.04,.11,.24,false,true]
     ]
     for(const [delay,gain,treble,side,contact,echo] of taps){
       if(opts.airOnly&&(contact||echo))continue
       const delay0=contact?0:a.ms*48,delay1=contact?0:b.ms*48
       const high0=contact?0:a.highMs*48,high1=contact?0:b.highMs*48
       if(startAt+blockSize<delay*rate+Math.min(high0,high1)||startAt>delay*rate+Math.max(delay0,delay1)+body.length)continue
       const lo=hit.amp*gain*1.36
       const vol=p=>lo*(contact?Math.sqrt(p.gain):p.gain)
       const l0=vol(a)*left(a.pan*side),r0=vol(a)*right(a.pan*side)
       const ls=(vol(b)*left(b.pan*side)-l0)/blockSize,rs=(vol(b)*right(b.pan*side)-r0)/blockSize
       const d0=startAt-rate*delay-delay0,h0=startAt-rate*delay-high0
       const ds=clamp(1-(delay1-delay0)/blockSize,.5,1.8),hs=clamp(1-(high1-high0)/blockSize,.5,1.8)
       for(let i=0;i<blockSize;i++){
        const high=contact?1:a.high+(b.high-a.high)*(i/blockSize)
        const sound=interpolate(body,d0+i*ds)+high*treble*interpolate(edge,h0+i*hs)
        l[i]+=sound*(l0+i*ls);r[i]+=sound*(r0+i*rs)
       }
     }
   }
   for(let i=0;i<blockSize;i++){
     // A very short envelope protects independent listener cuts from clicks.
     const guard=opts.cut?clamp((blockSize-1-i)/136):opts.fromCut?clamp(i/136):1
     const fade=guard*clamp((start+i)/600)*clamp(((last+1)*blockSize-start-i-1)/4500)
     l[i]=.826*Math.tanh(1.43*l[i])*fade
     r[i]=.826*Math.tanh(1.43*r[i])*fade
   }
   return [l,r]
 }
 return {probe,block,rate,blockSize,impacts,last}
}
