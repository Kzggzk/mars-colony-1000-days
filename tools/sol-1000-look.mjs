// node sol-1000-look.mjs <project-root> > sol-1000-look.json
// Only a read-only project checkout with its locked Three.js is required.
import {strict as check} from 'node:assert';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const root=resolve(process.argv[2]||'.'),read=n=>readFileSync(resolve(root,n)),load=n=>import(pathToFileURL(resolve(root,n)));
const T=createRequire(resolve(root,'package.json'))('three'),{createWorld,layout}=await load('scene/index.js');
const {atFrame,frameOf,FRAMES}=await load('film/timeline.js'),{directed}=await load('film/camera.js'),{finaleSpec}=await load('scene/finale.js');
const S=JSON.parse(read('data/state.json')),w=createWorld(T,S),V=(...p)=>new T.Vector3(...p),sha=b=>createHash('sha256').update(b).digest('hex');
check.equal(S.days.length,1000);check.equal(FRAMES,3456);
const byName=name=>w.scene.getObjectByName(name),land=byName('Arcadia • procedural basalt / regolith');
const layer=()=>byName('Arcadia • northern apron'),sun=w.scene.children.find(x=>x.isDirectionalLight),hemi=w.scene.children.find(x=>x.isHemisphereLight);
const R={scope:'Geometry and optics. Meters, world Y up. No GUI overrides, media or reference checkout required. H.264 and before/after checks are separate.',sha256:Object.fromEntries(['scene/index.js','scene/apron.js','scene/terrain.js','scene/welcome.js','scene/crew.js','scene/finale.js','film/camera.js','film/timeline.js','data/state.json'].map(n=>[n,sha(read(n))])),lod:[],weather:[],surveys:[],prefix:{count:0,maxEyeY:0},shot:{},contacts:{frames:0,corners:0,rays:0,maxGap:0,rootMaxDelta:0,bodyMaxDelta:0,minHeadHand:1e6,minAABB:1e6,pairs:0},seeks:0};
const seen=new Map(),station=new Map(),near=(x,y,t=1e-9)=>check.ok(Math.abs(x-y)<t,x+' != '+y);
const atmosphere=()=>[land.material.color.toArray(),sun.position.toArray(),sun.color.toArray(),sun.intensity,hemi.color.toArray(),hemi.groundColor.toArray(),hemi.intensity,w.scene.fog.color.toArray(),w.scene.fog.density,w.scene.environmentIntensity,sun.shadow.camera.right];
const surveyHash=()=>sha(Buffer.concat(layer().children.flatMap(m=>[Buffer.from(m.geometry.attributes.position.array.buffer),...(m.isInstancedMesh?[Buffer.from(m.instanceMatrix.array.buffer)]:[])])));
const apply=(day,eye,phase=1,options={})=>w.update(S.days[day-1],0,{quality:'film',eye,phase,selected:'T01',...options});
const from=(attr,i)=>V().fromBufferAttribute(attr,i),tri=(att,idx,t)=>[0,1,2].map(a=>from(att,idx?idx.getX(t+a):t+a));
const wp=[-149,187,-93,118],gap=(a,b)=>Math.max(0,wp[0]-b.x,a.x-wp[1],wp[2]-b.z,a.z-wp[3]);
const axis=v=>Math.floor(v/5),key=(ix,iz)=>ix*4096+iz;
function indexSurface(mesh){
 const {index,attributes:{position:p}}=mesh.geometry,bin=new Map();
 let least=Infinity;
 for(let t=0;t<index.count;t+=3){
   const [a,b,c]=tri(p,index,t);
   const min=a.clone().min(b).min(c),max=a.clone().max(b).max(c);
   least=Math.min(least,gap(min,max));
   if(max.x< -253||min.x>290||max.z< -260||min.z>181)continue;
   for(let i=axis(min.x);i<=axis(max.x);i++)for(let j=axis(min.z);j<=axis(max.z);j++){
     const k=key(i,j);if(!bin.has(k))bin.set(k,[]);bin.get(k).push(t);
   }
 }
 function sample(x,z){
   const ray=new T.Ray(V(x,600,z),V(0,-1,0));let y=-Infinity;
   for(const t of bin.get(key(axis(x),axis(z)))||[]){
     const hit=ray.intersectTriangle(...tri(p,index,t),false,V());if(hit)y=Math.max(y,hit.y);
   }
   return y;
 }
 return {sample,least};
}
function survey(day){
 apply(day,[52,200,334]);const g=layer();check.ok(g.visible);
 const [ledge,rock]=g.children,A=indexSurface(land),B=indexSurface(ledge),p=rock.geometry.attributes.position,idx=rock.geometry.index;
 const item={day,graded:g.userData.graded,hash:surveyHash(),count:rock.count,triangles:ledge.geometry.index.count/3,minTerrainMargin:B.least,minimumBlockBoxMargin:1e6,minimumBottomEmbed:1e6,minimumTopExposed:1e6,fullyEmbeddedAxis:0,maxElevation:g.userData.ledges.maximumHeightAboveGrade};
 for(let i=0;i<rock.count;i++){
   const m=new T.Matrix4();rock.getMatrixAt(i,m);
   const [x,y,z]=m.elements.slice(12,15),bed=Math.max(A.sample(x,z),B.sample(x,z));
   const ray=new T.Ray(V(x,y+30,z),V(0,-1,0));let base=Infinity,cap=-Infinity;
   const box=new T.Box3();
   for(let t=0;t<(idx?.count??p.count);t+=3){
      const points=tri(p,idx,t).map(q=>q.applyMatrix4(m));points.forEach(q=>box.expandByPoint(q));
      const hit=ray.intersectTriangle(...points,false,V());if(hit){base=Math.min(base,hit.y);cap=Math.max(cap,hit.y)}
   }
   item.minimumBlockBoxMargin=Math.min(item.minimumBlockBoxMargin,gap(box.min,box.max));
   item.minimumBottomEmbed=Math.min(item.minimumBottomEmbed,bed-base);
   item.minimumTopExposed=Math.min(item.minimumTopExposed,cap-bed);
   if(cap<bed)item.fullyEmbeddedAxis++;
   check.ok(Number.isFinite(bed)&&Number.isFinite(base)&&bed>=base,'detached rock '+i);
 }
 check.ok(item.minTerrainMargin>0&&item.minimumBlockBoxMargin>0);
 R.surveys.push(item);
}
R.moduleCount=Object.keys(layout).length;R.layoutMargin=Infinity;
for(const {x,z,radius:r} of Object.values(layout))R.layoutMargin=Math.min(R.layoutMargin,x-r-wp[0],wp[1]-x-r,z-r-wp[2],wp[3]-z-r);
check.ok(R.layoutMargin>0);
survey(1);survey(1000);
for(const day of [1,500,900,999,1000,1]){
 let prev=0;for(const h of [119,120,121,150,179,180,181,179,121,120,119]){
  const eye=[52,h,334],entry={day,h};
  apply(day,eye,1,{section:h===121,selected:'H01'});
  const arg=Math.max(0,Math.min(1,(h-120)/60)),target=arg*arg*(3-2*arg);
  entry.coverage=w.scene.userData.apronCoverage;near(entry.coverage,target);check.equal(layer().visible,h>120);
  if(h===180)check.equal(surveyHash(),R.surveys[day<518?0:1].hash);
  if(day===1000||day===1&&R.lod.length<11)R.lod.push(entry);
 }
}
const sameEye=[52,200,334];
for(let day=994;day<=1000;day++)for(const phase of [0,.5,1]){
 apply(day,sameEye,phase);const L=w.scene.userData.atmosphere;
 R.weather.push({day,phase,direct:L.direct,ambient:L.ambient,extinction:L.extinction});
 if(day===999&&phase===1)R.close=atmosphere();
 if(day===1000)check.deepEqual(R.close,atmosphere());
}
const actors=[...w.crewObjects.values()].slice(-16),boots=[],body=new Map(),C=R.contacts;
for(const side of [-1,1])for(const i of [-1,1])for(const j of [-1,1])boots.push(V(i*.104,0,j*.1675).applyAxisAngle(V(0,1,0),side*.105).add(V(side*.154,.008,side*.093+.046)));
const boxes=actors.map(()=>new T.Box3()),angles=new Map(),elts=m=>m.elements,md=(a,b)=>Math.max(...a.map((x,i)=>Math.abs(x-b[i])));
function people(){
 C.frames++;
 actors.forEach((g,i)=>{
   const [base,h,left,right]=g.children,rec=g.userData.station;
   check.ok(g.visible&&!g.userData.onBoard);check.equal(g.name,'C'+(113+i));
   const expected=new T.Matrix4().compose(V(rec.x,rec.y,rec.z),rec.rotation,g.scale);
   C.rootMaxDelta=Math.max(C.rootMaxDelta,md(elts(expected),elts(g.matrixWorld)));
   if(!body.has(g.name))body.set(g.name,base.matrixWorld.clone());
   C.bodyMaxDelta=Math.max(C.bodyMaxDelta,md(elts(base.matrixWorld),elts(body.get(g.name))));
   C.corners+=8;
   if(C.frames===1)for(const v of boots){
      const sole=v.clone().applyMatrix4(g.matrixWorld),ray=new T.Raycaster(sole.clone().add(V(0,.012,0)),V(0,-1,0),0,.025);
      const hit=ray.intersectObject(land,false)[0];check.ok(hit);C.maxGap=Math.max(C.maxGap,Math.abs(hit.point.y-sole.y));C.rays++;
   }
   const center=V(0,.213,0).applyMatrix4(h.matrixWorld);
   for(const arm of [left,right]){
      const hand=V(0,-.303,.005).applyMatrix4(arm.matrixWorld);
      C.minHeadHand=Math.min(C.minHeadHand,center.distanceTo(hand)-(.305+.109)*g.scale.x);
   }
   boxes[i].setFromObject(g,true);
   if(!angles.has(g.name))angles.set(g.name,{home:g.userData.home,yaw:[9,-9],left:[9,-9],right:[9,-9]});
   for(const [k,v] of [['yaw',h.rotation.y],['left',left.rotation.x],['right',right.rotation.x]]){
     const p=angles.get(g.name)[k];p[0]=Math.min(p[0],v);p[1]=Math.max(p[1],v);
   }
 });
 for(let i=0;i<boxes.length;i++)for(let j=0;j<i;j++){
   const a=boxes[i],b=boxes[j],d=n=>Math.max(0,a.min[n]-b.max[n],b.min[n]-a.max[n]);
   C.minAABB=Math.min(C.minAABB,Math.hypot(d('x'),d('y'),d('z')));C.pairs++;
 }
}
const tick=(f,verify=false)=>{
 const t=atFrame(f),p=directed(t),day=S.days[t.sol-1],opts={selected:t.shot.target,phase:t.phase,eye:p.eye,section:p.section,quality:'film'};
 w.update(day,t.seconds,opts);
 const film=t.shot.id;
 if(!verify){
   if(f<2800){R.prefix.count++;R.prefix.maxEyeY=Math.max(R.prefix.maxEyeY,p.eye[1]);check.equal(w.scene.userData.apronCoverage,0)}
   if(t.sol>=968)people();
   if(film==='37B'||film==='40A'||film==='41A'||film==='41B'){
     R.shot[film]??={first:f,last:f,frames:0,maxCameraStep:0};const o=R.shot[film];
     if(f>o.first)o.maxCameraStep=Math.max(o.maxCameraStep,V(...p.eye).distanceTo(V(...directed(atFrame(f-1)).eye)));
     o.last=f;o.frames++;
   }
 }
 if(t.sol===967)for(const g of actors){check.ok(g.userData.onBoard);check.equal(g.children[2].rotation.z,0);check.equal(g.children[3].rotation.z,0)}
 if(f>=2947||f===2799||f===0){
   const lamps=[];
   if(day.sol===1000){
     [...finaleSpec.relays,finaleSpec.reply].forEach((r,i)=>{
       const q=byName(r.id+(i===8?' • return lamp':' • inspection relay')),u=q.children.find(x=>x.name.endsWith(' • scatter'));
       check.equal(u.visible,t.seconds>=r.at);
       if(u.visible&&i===8)check.ok(u.scale.x<7.1);
       lamps.push([q.userData.status,u.visible,u.scale.toArray(),q.children[0].children[0].material.color.toArray()]);
     });
   }
   const digest=sha(JSON.stringify([p,atmosphere(),lamps,w.scene.userData.closeout,w.scene.userData.apronCoverage,actors.filter(a=>a.visible).map(g=>[g.matrixWorld,...g.children.map(o=>o.matrixWorld)])]));
   if(!verify)seen.set(f,digest);else{check.equal(digest,seen.get(f),'reverse f'+f);R.seeks++}
 }
};
for(let i=0;i<FRAMES;i++)tick(i);
for(const i of [...seen.keys()].reverse())tick(i,true);
for(const i of [3263,3264,3263,3264,2947,3143,3144,3414,3417,3350,3346,3347,2799,0])tick(i,true);
check.ok(C.minAABB>0&&C.minHeadHand>0&&C.maxGap<1e-6&&C.rootMaxDelta<1e-9&&C.bodyMaxDelta<1e-9);
R.angles=Object.fromEntries(angles);R.result='PASS';
console.log(JSON.stringify(R,null,2));
