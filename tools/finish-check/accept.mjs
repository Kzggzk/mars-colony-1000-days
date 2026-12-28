// Run with Node 22+ and Chrome: node accept.mjs PROJECT > accept.json
import {strict as a} from 'node:assert';
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
import {readFileSync,existsSync,mkdirSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
const wd=fileURLToPath(new URL('.',import.meta.url)),root=resolve(process.argv[2]||wd+'../../'),req=createRequire(root+'/package.json'),T=req('three'),{build}=req('esbuild'),{chromium}=req('playwright-core');
const read=p=>readFileSync(root+'/'+p),sha=b=>createHash('sha256').update(b).digest('hex'),hash=p=>sha(read(p));
const refs=JSON.parse(readFileSync(wd+'references.json'));
const state=JSON.parse(read('data/state.json')),load=n=>import(pathToFileURL(root+'/'+n)),{createWorld}=await load('scene/index.js'),{atFrame}=await load('film/timeline.js'),{directed}=await load('film/camera.js');
const out={sha256:Object.fromEntries(['scene/index.js','scene/finish.js','data/state.json','tools/identity.mjs','film/camera.js','film/timeline.js','ui/render.js','ui/polish.js'].map(p=>[p,hash(p)])),scope:'Production B and one-line fallback A in the same locked world. No media or remote resource needed. Optional study 4K stills and pre-coat scene folder are read when present.',geometry:{},film:[],ids:[],live:[],errors:[]};
const sceneRef=wd+'locked/scene/index.js';
const w=createWorld(T,state),base=createWorld(T,state,{finish:'A'}),prior=existsSync(sceneRef)?(await import(pathToFileURL(sceneRef))).createWorld(T,state):base;
const g=out.geometry={default:w.finish,fallback:base.finish,stats:w.finishReport(),staticPairs:0,poses:0,visible:0,emissive:0,protectedCrew:0,protectedShips:0,preStudy:prior!==base};
a.equal(w.finish,'B');a.equal(base.finish,'A');a.throws(()=>w.setFinish('Z'));
const vertices=m=>{const h=createHash('sha256');for(const k of ['position','normal','uv','color','index']){const q=k==='index'?m.index:m.attributes[k];if(q)h.update(Buffer.from(q.array.buffer))}return h.digest('hex')};
const batch=scene=>{const x=[];scene.traverse(o=>{if(o.isMesh)x.push(o)});return x};
const aa=batch(prior.scene),bb=batch(w.scene);a.equal(aa.length,bb.length);
for(let i=0;i<aa.length;i++){const l=aa[i],r=bb[i];a.equal(l.name,r.name);a.equal(vertices(l.geometry),vertices(r.geometry));a.equal(l.material.side,r.material.side);a.equal(l.material.depthWrite,r.material.depthWrite);a.equal(l.material.depthTest,r.material.depthTest);g.staticPairs++}
const registered=[...w.crewObjects.values(),...w.vehicles.values()];
for(const q of registered){q.traverse(o=>{if(o.isMesh)a.ok(!o.geometry.attributes.fmEligible)});if(q.userData.crewId)g.protectedCrew++;else g.protectedShips++}
const original=bb.map(x=>x.material);
w.setFinish('A');g.changed=bb.filter((x,i)=>x.material!==original[i]).length;
w.setFinish('B');bb.forEach((x,i)=>a.ok(x.material===original[i]));
const frames=[21,71,72,329,566,2006,2252,2897,3034,3168,3358,3384];
const step=(x,y)=>{
 if(!x.visible)return;
 a.ok(y.visible&&x.name===y.name&&x.children.length===y.children.length);
 for(let i=0;i<16;i++)if(x.matrixWorld.elements[i]!==y.matrixWorld.elements[i])throw Error('Pose mismatch '+x.name);
 if(x.material?.isMeshBasicMaterial){a.deepEqual(x.material.color.toArray(),y.material.color.toArray());g.emissive++}
 g.visible++;for(let i=0;i<x.children.length;i++)step(x.children[i],y.children[i]);
};
for(const f of [...frames,3417,3449,2799,2265,2006,72,0]){
 const t=atFrame(f),p=directed(t),opt={quality:'film',eye:p.eye,selected:t.shot.target,section:p.section,phase:t.phase};
 for(const q of [w,prior])q.update(state.days[t.sol-1],t.seconds,opt);
 step(w.scene,prior.scene);g.poses++;
}
const empty=createWorld(T);empty.update(state.days[0],0,{phase:.4,eye:[1,2,8]});a.equal(empty.finishReport().sites,1);empty.dispose();
for(const q of new Set([w,prior,base]))q.dispose();
process.env.TMPDIR=wd+'tmp';mkdirSync(process.env.TMPDIR,{recursive:true});
const idSrc=read('tools/identity.mjs').toString();
const slice=idSrc.slice(idSrc.indexOf('const {app}=sol1000'),idSrc.indexOf('return png\n   },{codes,w,h})'));
a.ok(slice.includes('owner')&&slice.includes('lib.values()'));
const browserText=`
import * as T from 'three';
import {createStage} from '../../ui/render.js';
window.boot=(state,cinema,w,h)=>{
 const el=document.createElement('canvas');document.body.appendChild(el);
 const app=createStage(el,state,{cinema,msaa:2});app.resize(w,h);window.sol1000={app};
 const {r,world,cam}=app;
 const keys=[...state.modules,...state.crew].map(x=>x.id);
 for(const ev of state.events.filter(x=>x.kind==='supply'))keys.push(ev.id+'-SHIP',ev.id+'-CART');
 const codes=Object.fromEntries(keys.map((id,j)=>[id,[j+1,(37*j+71)%253+1,(151*j+17)%251+1]]));
 function labels(){
 ${slice}
 return png;
 }
 function pack(){
  const target=new T.WebGLRenderTarget(w,h,{depthTexture:new T.DepthTexture(w,h,T.UnsignedIntType)});
  const ps=new T.Scene(),oc=new T.OrthographicCamera(-1,1,1,-1,0,1);
  const fs=new T.ShaderMaterial({depthTest:false,depthWrite:false,toneMapped:false,uniforms:{z:{value:target.depthTexture}},
    vertexShader:'varying vec2 xy;void main(){xy=uv;gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:'uniform highp sampler2D z;varying vec2 xy;void main(){float f=floor(texture2D(z,xy).r*16777215.+.5);gl_FragColor=vec4(floor(f/65536.),mod(floor(f/256.),256.),mod(f,256.),255.)/255.;}'});
  const plane=new T.PlaneGeometry(2,2);ps.add(new T.Mesh(plane,fs));
  r.setScissorTest(false);r.setRenderTarget(target);r.setViewport(0,0,w,h);r.clear();r.render(world.scene,cam);
  r.setRenderTarget(null);r.clear();r.render(ps,oc);
  const png=el.toDataURL('image/png').split(',')[1];plane.dispose();fs.dispose();target.dispose();return png;
 }
 window.trace=({f,mode,which,probe})=>{
   if(which)world.setFinish(which);
   const meta=app.draw(f,{mode:mode||'film'});
   const raw=el.toDataURL('image/png').split(',')[1];
   if(!probe)return {raw,which:world.finish,meta};
   const picks=[];
   for(const k of [...app.census().visible,...app.census().crew]){
     const p=app.project(k);if(!p||p[0]<=0||p[0]>=1||p[1]<=0||p[1]>=1||Math.abs(p[2])>=1)continue;
     picks.push([k,app.pick(p[0],p[1])]);if(picks.length===12)break;
   }
   for(const x of [.2,.4,.5,.6,.8])picks.push([x,app.pick(x,.5)]);
   const id=labels(),dep=pack();
   app.draw(f,{mode:mode||'film'});
   return {raw,which:world.finish,meta,picks,id,dep,back:el.toDataURL('image/png').split(',')[1]};
 };
 return [app.renderer,world.finish];
};`;
const {outputFiles}=await build({write:false,bundle:true,platform:'browser',format:'iife',stdin:{resolveDir:resolve(root,'tools/finish-check'),contents:browserText}});
const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--enable-gpu','--enable-webgl','--use-angle=metal','--disable-component-update','--disable-sync','--disable-background-timer-throttling','--no-first-run','--ignore-gpu-blocklist'],env:{...process.env}});
async function canvas(cinema,W,H){
 const page=await browser.newPage({offline:true,viewport:{width:800,height:450}});
 page.on('pageerror',e=>out.errors.push(String(e)));page.on('console',msg=>{if(msg.type()==='error')out.errors.push(msg.text().slice(0,700))});
 await page.addScriptTag({content:outputFiles[0].text});const [renderer,mode]=await page.evaluate(args=>window.boot(...args),[state,cinema,W,H]);
 a.equal(mode,'B');out.gpu=renderer;return page;
}
const sample=async(page,request)=>{
 const d=await page.evaluate(job=>window.trace(job),request);
 a.equal(out.errors.length,0,out.errors[0]);
 if(process.env.CAPTURE&&!request.probe&&request.f===3358)writeFileSync(wd+'check-'+(request.name||request.which)+'-3358.png',Buffer.from(d.raw,'base64'));
 for(const k of ['raw','back','dep','id'])if(d[k])d[k]=sha(Buffer.from(d[k],'base64'));
 return d;
};
try{
 out.studyOrder={source:refs.study,prior:refs.old,lateDelta:refs.lateDifference};
 const main=await canvas(true,3840,2160);
 for(const f of frames){
  const shot={frame:f};
  for(const which of ['B','A']){
   const q=await sample(main,{f,which});
   shot[which]={png:q.raw,identicalToStudy:q.raw===refs[which][f],sameAsLateStudy:which==='B'?q.raw===refs.lateB[f]:q.raw===refs.A[f]};
   if(shot[which].identicalToStudy===false)console.error('Study changed',f,which);
  }
  out.film.push(shot);
 }
 const again=await sample(main,{f:3358,which:'B'});out.rewind3358=again.raw===refs.B[3358];
 const late=await main.evaluate(()=>{
   const {app}=window.sol1000,group=app.world.scene.getObjectByName('Arcadia • northern apron'),old=group.renderOrder;
   try{
     group.renderOrder=-1;app.draw(3358);
     return app.r.domElement.toDataURL('image/png').split(',')[1];
   }finally{group.renderOrder=old}
 });
 out.studyOrder.experiment={action:'Diagnostic only. Render the outer apron before the ground, emulating material creation after the first aerial shot.',hash:sha(Buffer.from(late,'base64')),matchesLate:sha(Buffer.from(late,'base64'))===refs.lateB[3358]};
 if(process.env.CAPTURE)writeFileSync(wd+'check-late-3358.png',Buffer.from(late,'base64'));
 const coldStart=await canvas(true,3840,2160);
 const firstB=await sample(coldStart,{f:3358,name:'direct'});const repeatB=await sample(coldStart,{f:3358,name:'direct2'});out.instantRepeat=firstB.raw===repeatB.raw;out.instantHash=firstB.raw;out.instantSecond=repeatB.raw;
 out.freshProduction3358=firstB.which==='B'&&firstB.raw===refs.instantB;
 out.directVsSequence={identical:firstB.raw===refs.B[3358],reference:refs.orderOnly};
 await coldStart.close();
 await main.close();
 for(const cinema of [true,false]){
   const page=await canvas(cinema,960,540);
   for(const f of (cinema?[21,71,329,566,2006,2252,2897,3034,3168,3358,3384]:[71,329,2252,2897,3168,3358])){
      const mode=cinema?'film':f===3358?'whole':f===2252?'inspection':'film';
      const B=await sample(page,{f,probe:true,mode,which:'B'}),A=await sample(page,{f,probe:true,mode,which:'A'});
      const row={f,mode,flags:{pixelsRestored:B.raw===B.back&&A.raw===A.back,depth:A.dep===B.dep,masks:A.id===B.id,metadata:JSON.stringify(A.meta)===JSON.stringify(B.meta),picks:JSON.stringify(A.picks)===JSON.stringify(B.picks)},sampleCount:B.picks.length,hits:B.picks.filter(x=>x[1]).length,mask:B.id,depth:B.dep};
      (cinema?out.ids:out.live).push(row);
      console.error(cinema?'film':'live',f,row.flags);
   }await page.close();
 }
}finally{await browser.close()}
out.passed=out.freshProduction3358&&out.instantRepeat&&out.rewind3358&&!out.errors.length&&[...out.ids,...out.live].every(row=>Object.values(row.flags).every(Boolean))&&out.film.every(q=>q.A.identicalToStudy!==false&&q.B.identicalToStudy!==false);
if(existsSync(wd+'comparison.json')){const cmp=JSON.parse(readFileSync(wd+'comparison.json'));out.study={finish:cmp.finish,aggregate:cmp.aggregate,stability:cmp.stability,method:cmp.method};}
console.log(JSON.stringify(out,null,2));a.ok(out.passed);
