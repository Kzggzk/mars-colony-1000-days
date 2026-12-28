// Orbit around the actual sight line. Right drag or Shift translates the rig.
export function installNavigation(canvas,ui,getPose,change,pick){
 const fingers=new Map()
 let distance=0,tx=0,ty=0,moved=false,pan=false,two=false
 const clamp=(x,a,b)=>Math.min(b,Math.max(x,a))
 function apply(dx,dy,scale=1,type='orbit'){
  const p=getPose();if(!p)return
  const [x,y,z]=p.eye.map((v,i)=>v-p.at[i]),r=Math.hypot(x,y,z)
  let yaw=Math.atan2(x,z),elevation=Math.asin(clamp(y/r,-1,1))
  const at=p.at.slice(),h=canvas.clientHeight
  if(type==='pan'){
    const unit=r*.95/h
    at[0]+=unit*(-Math.cos(yaw)*dx-Math.sin(yaw)*Math.sin(elevation)*dy)
    at[2]+=unit*(Math.sin(yaw)*dx-Math.cos(yaw)*Math.sin(elevation)*dy)
    at[1]+=unit*Math.cos(elevation)*dy
  }else{
    yaw-=dx*3.9/h
    elevation=clamp(elevation+dy*3.5/h,-1.49,1.562)
  }
  const next=clamp(r*scale,.19,730),rr=next*Math.cos(elevation)
  const eye=[at[0]+Math.sin(yaw)*rr,at[1]+Math.sin(elevation)*next,at[2]+Math.cos(yaw)*rr]
  eye[1]=Math.max(p.section?-8.15:.16,eye[1])
  const focus=Math.hypot(...eye.map((v,i)=>v-at[i]))
  if(focus<.14||eye.some(x=>!isFinite(x)||Math.abs(x)>1900))return
  change({...p,eye,at,focus})
 }
 const gap=()=>{const [a,b]=[...fingers.values()];return Math.hypot(a[0]-b[0],a[1]-b[1])}
 canvas.addEventListener('pointerdown',e=>{
  if(ui.recording||e.button>2)return
  canvas.setPointerCapture(e.pointerId)
  fingers.set(e.pointerId,[e.clientX,e.clientY])
  if(fingers.size===1){
   tx=e.clientX;ty=e.clientY;pan=e.button===2||e.button===1||e.shiftKey;moved=false;two=false
  }else if(fingers.size===2){distance=gap();two=true}
 })
 canvas.addEventListener('pointermove',e=>{
  if(!fingers.has(e.pointerId)||ui.recording)return
  fingers.set(e.pointerId,[e.clientX,e.clientY])
  if(fingers.size>1){
    const d=gap()
    if(distance>3&&d>3)apply(0,0,distance/d)
    moved=true;distance=d;return
  }
  if(two)return
  const dx=e.clientX-tx,dy=e.clientY-ty
  if(!moved&&Math.hypot(dx,dy)<4)return
  moved=true;apply(dx,dy,1,pan?'pan':'orbit')
  tx=e.clientX;ty=e.clientY
 })
 canvas.addEventListener('pointerup',e=>{
   if(!fingers.has(e.pointerId))return
   fingers.delete(e.pointerId)
   if(!moved&&!pan&&!two&&!ui.recording){
    const box=canvas.getBoundingClientRect()
    pick((e.clientX-box.left)/box.width,(e.clientY-box.top)/box.height)
   }
 })
 canvas.addEventListener('pointercancel',e=>fingers.delete(e.pointerId))
 canvas.addEventListener('lostpointercapture',e=>fingers.delete(e.pointerId))
 canvas.addEventListener('contextmenu',e=>e.preventDefault())
 canvas.addEventListener('wheel',e=>{
    if(ui.recording)return
    e.preventDefault();apply(0,0,Math.exp(clamp(e.deltaY*(e.deltaMode?22:1),-200,200)*.0023))
 },{passive:false})
 return {zoom:k=>apply(0,0,k),orbit:(dx,dy)=>apply(dx,dy),pan:(dx,dy)=>apply(dx,dy,1,'pan')}
}
