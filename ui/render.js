import * as T from 'three'
import {createWorld,layout,cabinView} from '../scene/index.js'
import {livePolish} from './polish.js'
import {quartet} from './watch.js'
import {anchors} from '../scene/layout.js'
import {compressorPose} from '../scene/oxygen.js'
import {atFrame,frameOf,FPS} from '../film/timeline.js'
import {landingPose,cargoKinematics,cabinStation,cabinSpec} from '../scene/motion.js'
import {directed,viewMatrix,inspection} from '../film/camera.js'

// A full-exposure shutter for the compressor shots. Keep the film clock,
// contactors, displays, camera and other rigs at the original end pose.
const oxygenShots={'04':['O01'],'20A':['O02','O03'],'20B':['O02'],'21A':['O02'],
                   '21B':['O03'],'21C':['O03'],'22A':['O02'],'22B':['O03']}
function impellerExposure(world,state,clock,day,pv,w,h){
 const ids=oxygenShots[clock.shot.id]
 if(!ids||!day.ledger.oxygen.produced)return null
 const prior=atFrame(clock.frame-1),before=state.days[prior.sol-1]
 const frustum=new T.Frustum().setFromProjectionMatrix(pv),rigs=[]
 for(const id of ids){
  const root=world.objects.get(id),drive=root?.userData.compressor
  if(!root?.visible||!drive)continue
  const rotors=['O • main rotor','O • auxiliary rotor'].map(name=>root.getObjectByName(name))
  if(!rotors.some(rotor=>{
    rotor.updateWorldMatrix(true,false)
    return frustum.intersectsSphere(new T.Sphere(new T.Vector3(),.97).applyMatrix4(rotor.matrixWorld))
  }))continue
  const rec=state.modules.find(m=>m.id===id)
  const event=state.events.find(e=>e.kind==='fault'&&e.targets.includes(id))
  // A trip on the first frame still exposes the previous running sol.
  // Commissioning starts with an already spinning compressor in shot 04.
  const previous=before?.active.includes(id)?before:day
  if(!previous.ledger.oxygen.produced)continue
  const angleAt=offset=>{
    if(!offset)return drive.angle
    const phase=prior.sol===clock.sol?clock.phase+offset*(clock.phase-prior.phase):prior.phase
    return compressorPose(rec,event,previous,(clock.frame+offset)/FPS,
      {phase,offline:previous.offline.includes(id)}).angle
  }
  if(Math.abs(angleAt(-1)-drive.angle)>1e-12)rigs.push({rotors,angleAt})
 }
 if(!rigs.length)return null
 const motion=offset=>{
  for(const {rotors,angleAt} of rigs){
   const a=angleAt(offset)
   for(const rotor of rotors)rotor.rotation.z=a
  }
 }
 const gate=Math.max(w,h)
 motion.intervals=gate>=3000?80:gate>=1440?48:24
 return motion
}

// Physical depth-of-field and camera shutter on a linear HDR buffer.
// A 36mm gate and the actual focus distance produce the disk of confusion.
// The camera path is evaluated twice, so single-frame seeks match forward playback.
function lens(r,w,h,msaa=2){
 const cap=r.extensions.has('EXT_color_buffer_float')
 const rt=new T.WebGLRenderTarget(w,h,{type:cap?T.HalfFloatType:T.UnsignedByteType,depthTexture:new T.DepthTexture(w,h),samples:msaa})
 const stage=new T.Scene(),quadCam=new T.OrthographicCamera(-1,1,1,-1,0,1)
 const uniforms={raw:{value:rt.texture},depth:{value:rt.depthTexture},inv:{value:new T.Matrix4()},prev:{value:new T.Matrix4()},wh:{value:new T.Vector2(w,h)},params:{value:new T.Vector4()},stop:{value:1},ride:{value:new T.Vector3()},airframe:{value:new T.Vector4()},cargoNow:{value:new T.Matrix4()},cargoPrev:{value:new T.Matrix4()},cargoMoving:{value:false}}
 const shader=new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms,
 vertexShader:'varying vec2 st; void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}',
 fragmentShader:`
 varying vec2 st; uniform sampler2D raw,depth;uniform mat4 inv,prev;uniform vec2 wh;
 uniform vec4 params;uniform float stop;uniform vec3 ride;uniform vec4 airframe;
 uniform mat4 cargoNow,cargoPrev; uniform bool cargoMoving;
 float linearZ(float d){return (params.x*params.y)/(params.y-d*(params.y-params.x));}
 void main(){
  float d=texture2D(depth,st).x;
  float z=linearZ(d);
  vec4 world=inv*vec4(st*2.-1.,d*2.-1.,1.);
  // The passenger, window posts and cabin share one moving rigid frame.
  // Its diameter bounds the near mask. Exterior terrain stays in world space.
  float rider=1.-smoothstep(5.65,6.8,z);
  if(airframe.w>0.){
    vec3 delta=world.xyz/world.w-airframe.xyz;
    // Reproject the hull within its moving envelope. The ground behind
    // the hull stays in its original reference frame.
    rider=(delta.y>=.16&&delta.y<9.2&&length(delta.xz)<(delta.y<4.6?6.2:3.35))?1.:0.;
  }
  world.xyz+=ride*world.w*rider;
  if(cargoMoving){
    // Transform only pixels inside the moving assembly to their previous
    // material point. The deck, ramp and horizon retain camera parallax.
    vec4 point=cargoNow*world;
    vec3 local=point.xyz/point.w;
    if(abs(local.x)<.756 && abs(local.z)<.575 && local.y>-.147 && local.y<1.88)
      world=cargoPrev*point;
  }
  vec4 p=prev*world;
  vec2 vel=clamp((p.xy/p.w-(st*2.-1.))*.25*wh,vec2(-18.),vec2(18.));
  float focus=params.z, f=params.w/1000.;
  float gate=.036*min(1.,wh.x/wh.y);
  float coc=clamp(.5*wh.x*abs((f*f/stop)*(z-focus)/(z*max(.01,focus-f)))/gate,0.,wh.x*.006);
  vec3 rgb=texture2D(raw,st).rgb;
  if(coc>.45||dot(vel,vel)>1.){
   float weights=1.;
   for(int i=0;i<13;i++){
    float q=(float(i)+.5)/13.;
    float a=2.39996323*float(i);
    vec2 pos=st+(vec2(cos(a),sin(a))*sqrt(q)*coc+vel*(fract(7.*q)-.5))/wh;
    float dist=linearZ(texture2D(depth,pos).x);
    float weight=(dist<z*.935&&dist<focus*1.1)?.12:1.;
    rgb+=texture2D(raw,pos).rgb*weight;weights+=weight;
   }
   rgb/=weights;
  }
  float radius=dot(st-vec2(.5),st-vec2(.5));
  rgb*=1.015-.47*radius*radius-.16*radius;
  gl_FragColor=vec4(max(rgb,0.),1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
 }`})
 const quad=new T.Mesh(new T.PlaneGeometry(2,2),shader);stage.add(quad)
 // A shutter can see two sides of a withdrawing lever. Use actual poses,
 // including disoccluded surfaces and shadows, for those 16 frames. Sum
 // linear radiance with half-weights at the two endpoints (trapezoid rule).
 let acc,sum
 const weights={raw:{value:rt.texture},coef:{value:1}}
 const add=new T.ShaderMaterial({uniforms:weights,vertexShader:shader.vertexShader,
    fragmentShader:'varying vec2 st; uniform sampler2D raw;uniform float coef;void main(){gl_FragColor=vec4(coef*texture2D(raw,st).rgb,0.);}',
    depthWrite:false,depthTest:false,transparent:true,blending:T.CustomBlending,
    blendSrc:T.OneFactor,blendDst:T.OneFactor,blendEquation:T.AddEquation})
 // Integer-weighted FP32 sum resolves back into the original half-float
 // buffer. Static pixels retain their original values, including the meters.
 const integrate=new T.ShaderMaterial({uniforms:weights,vertexShader:add.vertexShader,
    fragmentShader:'uniform sampler2D raw;uniform float coef;void main(){gl_FragColor=vec4(coef*texelFetch(raw,ivec2(gl_FragCoord.xy),0).rgb,0.);}',
    depthWrite:false,depthTest:false,transparent:true,blending:T.CustomBlending,
    blendSrc:T.OneFactor,blendDst:T.OneFactor,blendEquation:T.AddEquation})
 return {draw(scene,cam,preset,pv,prior,ride,body,cargo,motion){
   const motor=!!motion?.intervals
   const n=motion&&cap&&(!motor||r.extensions.has('EXT_float_blend'))?
     (motion.intervals??(Math.max(w,h)>=3000?40:Math.max(w,h)>=1440?24:12)):0
   let performance
   if(n){
    acc??=new T.WebGLRenderTarget(w,h,{type:T.HalfFloatType,depthBuffer:false})
    if(motor)sum??=new T.WebGLRenderTarget(w,h,{type:T.FloatType,depthBuffer:false,minFilter:T.NearestFilter,magFilter:T.NearestFilter})
    r.setRenderTarget(motor?sum:acc);r.setViewport(0,0,w,h);r.clear()
   }
   for(let i=n;i>=0;i--){
    if(n)motion(-(motor?1:.5)*i/n)
    r.setRenderTarget(rt);r.setViewport(0,0,w,h);r.clear()
    r.render(scene,cam)
    if(!i)performance={...r.info.render,exposures:n+1}
    if(n){
     weights.coef.value=(i===0||i===n?.5:1)/(motor?1:n)
     quad.material=motor?integrate:add
     r.setRenderTarget(motor?sum:acc);r.render(stage,quadCam)
    }
   }
   if(n&&motor){
    weights.raw.value=sum.texture;weights.coef.value=1/n
    r.setRenderTarget(acc);r.clear();r.render(stage,quadCam)
    weights.raw.value=rt.texture
   }
   quad.material=shader
   uniforms.raw.value=n?acc.texture:rt.texture
   uniforms.inv.value.copy(pv).invert();uniforms.prev.value.copy(prior)
   uniforms.params.value.set(cam.near,cam.far,preset.focus,preset.mm)
   uniforms.cargoMoving.value=!!cargo
   if(cargo){
    uniforms.cargoNow.value.copy(cargo.now).invert()
    uniforms.cargoPrev.value.copy(cargo.prior)
   }
   uniforms.stop.value=preset.aperture||6;uniforms.ride.value.copy(ride);uniforms.airframe.value.copy(body)
   r.setRenderTarget(null);r.setViewport(0,0,w,h);r.render(stage,quadCam)
   return performance
 },dispose(){rt.dispose();acc?.dispose();sum?.dispose();integrate.dispose();add.dispose();quad.geometry.dispose();shader.dispose()}}
}
export function createStage(canvas,state,{cinema=false,msaa=2,director=directed}={}){
 const r=new T.WebGLRenderer({canvas,alpha:false,antialias:!cinema,preserveDrawingBuffer:true,powerPreference:'high-performance'})
 r.setPixelRatio(1);r.outputColorSpace=T.SRGBColorSpace;r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=1
 r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.autoClear=false
 const gl=r.getContext(), ext=gl.getExtension('WEBGL_debug_renderer_info')
 const renderer=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'WebGL2'
 const world=createWorld(T,state),polish=livePolish(r,world,cinema)
 const cam=new T.PerspectiveCamera(),priorCam=new T.PerspectiveCamera(),ray=new T.Raycaster()
 let w=1,h=1,post=null,views=[],last,exportState,mainPass
 function resize(width,height){
   if(w===width&&h===height)return
   w=width;h=height;r.setSize(width,height,false)
   post?.dispose();post=cinema?lens(r,w,h,msaa):null
 }
 function draw(frame,opt={}){
  const clock=atFrame(frame),day=state.days[clock.sol-1],id=day.active.includes(opt.selected)?opt.selected:clock.shot.target
  const options={quality:cinema||opt.film?'film':'live',phase:clock.phase,selected:id}
  const mode=opt.mode||'film',quad=mode==='multi'
  const list=quad?['whole','inspection','macro','pov']:opt.compare?[mode,mode]:[mode]
  const cw=quad||opt.compare?Math.floor(w/2):w,ch=quad?Math.floor(h/2):h
  const feeds=quad&&!opt.member?quartet(state,day,id,clock,cw/ch):null
  r.setScissorTest(false);r.setViewport(0,0,w,h);r.clear()
  views=[]
  list.forEach((kind,i)=>{
   const x=cw*(i%2),y=quad?ch*(1-Math.floor(i/2)):0,aspect=cw/ch
   const current=i===1&&opt.compare?opt.compare.days[day.sol-1]:day
   const feed=feeds?.[i]
   if(feed)kind=feed.kind
   const target=feed?feed.target:kind==='film'?clock.shot.target:id
   const member=feed?.member??(kind==='pov'&&opt.member&&world.crewObjects.has(opt.member)?opt.member:null)
   const slot=member?current.arrivals.indexOf(member):-1
   const aboard=slot>=0&&target.startsWith('D')
   let preset=feed?feed.preset:kind==='free'&&opt.free?opt.free:kind==='film'?director(clock):inspection(kind,id,day,aspect)
   // Looking into the compartment from the outside. Keep the visor rig
   // separate, and never let a user-selected ID move the directed film.
   const manifestSlot=!feed&&kind==='section'&&target[0]==='D'&&opt.member?current.arrivals.indexOf(opt.member):-1
   if(manifestSlot>=0){
    const pad=layout[target],seat=cabinStation(manifestSlot),ride=landingPose(clock.phase)
    const at=[pad.x+seat.x,cabinSpec.footY+1.54+ride.altitude+ride.suspension,pad.z+seat.z]
    const eye=[at[0]+.73,at[1]+7.73,at[2]+4.12]
    const focus=Math.hypot(...eye.map((q,j)=>q-at[j]))
    const mm=Math.max(10,36*focus/6.73*Math.min(1,aspect,1/aspect))
    preset={eye,at,mm,focus,section:true,aperture:8}
   }
   if(aboard)preset=cabinView(target,clock.phase,slot,member,clock.sol>=872?clock.seconds:undefined)
   else if(member){
    // Sample the actual neck and ground orientation before masking the visor.
    world.update(current,clock.seconds,{...options,selected:target})
    const g=world.crewObjects.get(member),head=g.getObjectByName('Helmet')
    if(g.visible&&head){
     const eye=head.localToWorld(new T.Vector3(0,.213,0)).toArray()
     const at=head.localToWorld(new T.Vector3(0,.213,8)).toArray()
     const up=new T.Vector3(0,1,0).applyQuaternion(g.quaternion).toArray()
     preset={eye,at,up,focus:Math.hypot(...at.map((v,i)=>eye[i]-v)),mm:18,aperture:6.3,section:false}
    }
   }
   world.update(current,clock.seconds,{...options,selected:target,section:!!preset.section,eye:preset.eye})
   const matrix=viewMatrix(T,cam,preset,aspect)
   const reflection=polish.update(cam,ch,frame)
   const view={reflection,x,y,w:cw,h:ch,kind,preset,target,member,aboard,caption:feed?[feed.title,feed.value]:null,camera:cam.clone(),current,options:{...options,selected:target,section:!!preset.section,eye:preset.eye}}
   views.push(view)
   if(!i)mainPass={calls:0,triangles:0,points:0,passes:0}
   let metrics
   if(post&&list.length===1){
    const prev=kind==='film'&&clock.frame>clock.shot.first?viewMatrix(T,priorCam,director(atFrame(clock.frame-1)),aspect):matrix
    const ride=new T.Vector3(),body=new T.Vector4(0,0,0,0)
    let cargo=null
    if(kind==='film'&&clock.frame>clock.shot.first){
     if(clock.shot.rig==='cabin')ride.subVectors(priorCam.position,cam.position)
     if(clock.shot.rig==='billSide'){
      const pallet=world.vehicles.get(target).getObjectByName('Cargo pallet')
      const prevCargo=cargoKinematics(atFrame(clock.frame-1).phase)
      const prior=new T.Matrix4().makeRotationX(prevCargo.pitch)
      prior.setPosition(0,prevCargo.y,prevCargo.z).premultiply(pallet.parent.matrixWorld)
      if(prevCargo.progress<1)cargo={now:pallet.matrixWorld,prior}
     }
     if(['manifest','roster'].includes(clock.shot.rig)){
      const now=landingPose(clock.phase),previous=landingPose(atFrame(clock.frame-1).phase),site=layout[target]
      const dy=now.altitude+now.suspension
      body.set(site.x,dy,site.z,1)
      ride.y=previous.altitude+previous.suspension-dy
     }
    }
    // The final dolly is short enough for disocclusion to matter. Resample
    // the joint, the camera and the still-visible mirror at shutter substeps.
    // Do not add optical flow a second time to an integrated camera move.
    const closeout=kind==='film'&&clock.shot.rig==='crown'&&clock.frame>=3391&&clock.frame<=3427
    const exposure=kind==='film'?impellerExposure(world,state,clock,current,matrix,w,h):null
    const motion=exposure??(kind==='film'&&clock.shot.rig==='latch'&&clock.frame>=11&&clock.frame<=26?
      offset=>world.update(current,clock.seconds+offset/24,view.options):closeout?offset=>{
        const f=clock.frame+offset,seconds=f/24
        const lens=director({...clock,seconds,frame:f})
        world.update(current,seconds,{...view.options,eye:lens.eye})
        viewMatrix(T,cam,lens,aspect)
        // A single probe samples the local incoming field. Refresh if an
        // exposure spans a change of the H01 lamps, or after touching the
        // latch, which has entered the field of the probe.
        if([3391,3396,3402,3408,3414,3417].includes(clock.frame))polish.update(cam,ch,f)
      }:null)
    metrics=post.draw(world.scene,cam,preset,matrix,closeout?matrix:prev,ride,body,cargo,motion)
    view.exposures=metrics.exposures
   }else{
    r.setScissorTest(true);r.setViewport(x,y,cw,ch);r.setScissor(x,y,cw,ch);r.clear();r.render(world.scene,cam);metrics=r.info.render
   }
   for(const k of ['calls','triangles','points'])mainPass[k]+=metrics[k]
   mainPass.passes++
  })
  r.setScissorTest(false)
  last={...clock,day,mode,id}
  exportState={sol:day.sol,frame:clock.frame,seconds:clock.seconds,mode,selected:id,phase:clock.phase,views:views.map(({preset,kind,target,member,aboard,caption,reflection,exposures})=>({preset,kind,target,member,aboard,caption,reflection,exposures})),width:w,height:h}
  return exportState
 }
 function pick(x,y) {
  const px=x*w,py=(1-y)*h, v=views.find(t=>px>=t.x&&px<t.x+t.w&&py>=t.y&&py<t.y+t.h)
  if(!v)return null
  if(views.length>1)world.update(v.current,last.seconds,v.options)
  ray.setFromCamera({x:2*(px-v.x)/v.w-1,y:2*(py-v.y)/v.h-1},v.camera)
  const selectable=[]
  world.scene.traverseVisible(o=>{ if(o.isMesh&&!o.isSkinnedMesh&&o.material?.opacity!==0){
    let p=o;while(p&&!(p.userData.moduleId||p.userData.crewId))p=p.parent
    if(p)selectable.push(o)
  }})
  const hits=ray.intersectObjects(selectable,false)
  for(const hit of hits){
    let o=hit.object
    while(o){
      if(o.userData.crewId)return o.userData.crewId
      if(o.userData.moduleId)return o.userData.moduleId
      o=o.parent
    }
  }
  return null
 }
 function project(id,idx=0){
  const member=world.crewObjects.get(id)
  const a=member?.visible?[member.position.x,member.position.y+2.13,member.position.z]:anchors[id]?.center,v=views[idx]
  if(!a||!v)return null
  const p=new T.Vector3(...a).project(v.camera)
  return [(v.x+(p.x*.5+.5)*v.w)/w,1-(v.y+(p.y*.5+.5)*v.h)/h,p.z]
 }
 function census(){
   const visible=map=>[...(map??[])].filter(([id,obj])=>{let p=obj;while(p){if(!p.visible)return false;p=p.parent}return true}).map(([id])=>id)
   return {frame:last.frame,sol:last.sol,selected:last.id,mode:last.mode,visible:visible(world.objects),crew:visible(world.crewObjects),ships:visible(world.vehicles),drawCalls:mainPass.calls,triangles:mainPass.triangles,pointSprites:mainPass.points,scenePasses:mainPass.passes,geometries:r.info.memory.geometries,renderer,width:gl.drawingBufferWidth,height:gl.drawingBufferHeight}
 }
 return {resize,draw,pick,project,census,renderer,world,r,cam,get record(){return exportState},dispose(){polish.dispose();world.dispose();post?.dispose();r.dispose()}}
}
