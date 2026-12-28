// Compare uncompressed master framebuffer pixels in the only shots where the
// changed cabin liner is submitted. Recreate its old geometry from saved source.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
import {strict as a} from 'node:assert';
const root=resolve(process.argv[2]||'.'),wd=resolve(import.meta.dirname),req=createRequire(root+'/package.json');
const {chromium}=req('playwright-core'),{build}=req('esbuild'),read=p=>readFileSync(p,'utf8');
const legacy=read(wd+'/pre-09B/cabin.js'),now=read(root+'/scene/cabin.js');
const {frameOf,atFrame}=await import(root+'/film/timeline.js'),{directed}=await import(root+'/film/camera.js');
const {layout}=await import(root+'/scene/layout.js'),{landingPose}=await import(root+'/scene/motion.js');
const S=JSON.parse(read(root+'/data/state.json'));a.equal(S.days.length,900);
const shots={},frames=[];
for(let f=0;f<=frameOf(900,1);f++){
 const t=atFrame(f),flight=S.events.find(e=>e.kind==='supply'&&e.start===t.sol);
 if(!flight)continue;
 const c=directed(t),pad=layout[flight.targets[0]],p=landingPose(t.phase),y=c.eye[1]-p.altitude-p.suspension;
 if(c.section||y<=4.685||y>=6.862||Math.hypot(c.eye[0]-pad.x,c.eye[2]-pad.z)>=2.64)continue;
 (shots[t.shot.id]??=[]).push(f);frames.push([f,flight.targets[0]]);
}
a.deepEqual(Object.keys(shots),['15A','34B']);
const src=await build({bundle:true,platform:'browser',format:'iife',write:false,plugins:[{name:'saved-cabin',setup(b){
 b.onResolve({filter:/^pre09b$/},()=>({path:'pre09b',namespace:'ad-hoc'}));
 b.onLoad({filter:/.*/,namespace:'ad-hoc'},()=>({contents:legacy,resolveDir:root+'/scene'}));
}}],stdin:{resolveDir:root,contents:`
import * as T from 'three';
import {createStage} from './ui/render.js';
import {makeKit} from './scene/kit.js';
import {fitCabin} from 'pre09b';
window.start=(S,W,H)=>{
 const el=document.createElement('canvas');document.body.appendChild(el);
 const stage=createStage(el,S,{cinema:true,msaa:2}); stage.resize(W,H);
 const gl=el.getContext('webgl2'),before=new Uint8Array(W*H*4),after=new Uint8Array(W*H*4);
 const kit=makeKit(T),group=new T.Group();
 fitCabin(kit,group,{},[]);
 const surfaces=q=>q.getObjectByName('D • cabin liner').children.filter(m=>m.isMesh);
 const old=surfaces(group);
 window.compare=([f,pad])=>{
  const cabin=stage.world.vehicles.get(pad),nodes=surfaces(cabin),backup=nodes.map(q=>q.geometry);
  if(nodes.length!==old.length)throw Error('wrong mesh count');
  nodes.forEach((q,i)=>{if(old[i].material.type!==q.material.type)throw Error('material mismatch');q.geometry=old[i].geometry});
  stage.draw(f);
  if(!nodes[0].parent.visible)throw Error('inactive liner '+f);
  gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,before);
  nodes.forEach((q,i)=>q.geometry=backup[i]);
  const view=stage.draw(f);gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,after);
  if(gl.getError()!==gl.NO_ERROR)throw Error('WebGL error '+f);
  const b=new Uint32Array(before.buffer),q=new Uint32Array(after.buffer);
  let diff=0,nonDark=0,peak=0;
  for(let k=0;k<b.length;k++){
   if((q[k]&0xffffff)!==0)nonDark++;
   if(b[k]===q[k])continue;
   diff++;
   for(let j=4*k;j<4*k+4;j++)peak=Math.max(peak,Math.abs(before[j]-after[j]));
  }
  if(nonDark<.18*b.length)throw Error('Empty framebuffer');
  return {f,pad,diff,peak,nonDark};
 };
 return stage.renderer;
};
`}});
process.env.TMPDIR=wd+'/tmp';
const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--enable-gpu','--enable-webgl','--use-angle=metal','--disable-component-update','--disable-sync','--disable-background-timer-throttling','--no-first-run','--ignore-gpu-blocklist'],headless:true,env:{...process.env,TMPDIR:wd+'/tmp'}});
try{
 const width=3840,height=2160,page=await browser.newPage({viewport:{width:768,height:432},offline:true});
 await page.addScriptTag({content:src.outputFiles[0].text});
 const renderer=await page.evaluate(args=>start(...args),[S,width,height]),all=[];
 for(const p of frames)all.push(await page.evaluate(q=>compare(q),p));
 const changed=all.filter(p=>p.diff).map(p=>p.f),hash=s=>createHash('sha256').update(s).digest('hex');
 console.log(JSON.stringify({result:changed.length?'REVIEW':'PASS',hash:{before:hash(legacy),after:hash(now)},renderer,width,height,msaa:2,shots,frameCount:frames.length,compared:width*height*frames.length,changed,all},null,2));
}finally{await browser.close()}
