// Run from checkout with node /path/to/latch750.mjs . > /path/to/latch750.json
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const mod=src=>import(pathToFileURL(resolve(root,src)).href);
const {createWorld,layout}=await mod('scene/index.js'),{atFrame}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js');
const {latchSpec}=await mod('scene/latch.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.ok(S.days.length>=750);
const prefix={...S,days:S.days.slice(0,750),modules:S.modules.filter(m=>m.sol<=750),crew:S.crew.filter(m=>m.sol<=750),events:S.events.filter(m=>m.start<=750)};
const w=createWorld(T,prefix),v=(...xyz)=>new T.Vector3(...xyz),eps=1e-7;
const tn=w.objects.get('T01'),find=s=>{const ob=tn.getObjectByName('T01 • '+s);a.ok(ob,s);return ob};
const face=find('polished face'),tongue=find('tongue'),keeper=find('keeper'),roller=find('cam follower'),lever=find('hand lever'),
      disk=find('eccentric'),guide=find('slide guide'),green=find('latched'),amber=find('released'),datum=v(.83,1.69,6.965);
const {position,normal}=face.geometry.attributes;
const minN=v(1,1,1),maxN=v(-1,-1,-1);
let apexErr=Infinity;
for(let i=0;i<normal.count;i++){
  const n=v().fromBufferAttribute(normal,i);minN.min(n);maxN.max(n);
  apexErr=Math.min(apexErr,v().fromBufferAttribute(position,i).length());
}
a.ok(apexErr<eps&&minN.z>.76&&minN.x<-.63&&maxN.x>.63&&minN.y<-.63&&maxN.y>.63);
a.ok(face.material.isMeshStandardMaterial&&face.material.metalness>=.96&&face.material.roughness<.1);
w.scene.traverse(o=>{if(o!==face)a.notEqual(o.material,face.material)});
const report={through:750,spec:latchSpec,mirror:{minN:minN.toArray(),maxN:maxN.toArray(),poleError:apexErr,halfAngleDeg:Math.acos(minN.z)*180/Math.PI},
  increasing:0,reverse:0,pinTangentError:0,faceDrift:0,camRiseMin:1,bridgeGap:1,guideGap:1,capToHandle:1,wallOffset:0,firstLock:null,firstRest:null,samples:{}};
function hit(node,start,dir){
  const h=new T.Raycaster(start,dir).intersectObject(node,true)[0];a.ok(h,node.name+' at '+start.toArray()+' dir '+dir.toArray());return h.point;
}
function local(node,start,dir){return hit(node,datum.clone().add(v(...start)),v(...dir)).sub(datum)}
const snapshots=new Map();
const all=[...Array(72)].map((_,i)=>i/24).concat([.42,.88,.8801,1.047,.8799]).sort((a,b)=>a-b);
let last=1;
for(const reverse of [false,true])for(const t of (reverse?all.toReversed():all)){
  const f=Math.round(t*24),clock=atFrame(f);a.equal(clock.sol,1);
  w.update(prefix.days[0],t,{quality:'film',phase:clock.phase,selected:'T01'});
  const fixed=local(keeper,[-.5,0,.179],[1,0,0]).x,tip=local(tongue,[.5,0,.179],[-1,0,0]).x,gap=fixed-tip;
  const locked=gap<1e-9;a.ok(gap>=-eps);a.equal(locked,t>=.88);
  a.equal(green.visible,locked);a.equal(amber.visible,!locked);a.equal(lever.userData.locked,locked);
  a.ok(Math.abs(fixed-.355)<eps);report.wallOffset=Math.max(report.wallOffset,Math.abs(fixed-.355));
  const measured=[tip,gap,lever.rotation.z,disk.rotation.z,roller.position.x,roller.position.y,green.visible];
  if(reverse){
    report.reverse++;a.deepEqual(measured,snapshots.get(t));
  }else{
    report.increasing++;snapshots.set(t,measured);a.ok(gap<=last+eps);last=gap;
    if(f/24===t&&locked){
      report.firstLock??=f;
      if(t>=1.047&&Math.abs(lever.rotation.z)<eps)report.firstRest??=f;
    }
    if(t<=.42)a.ok(Math.abs(lever.rotation.z-1.23)<eps);
    if(t>=1.047)a.ok(Math.abs(lever.rotation.z)<eps);
    if(t>=.88)a.ok(disk.rotation.z===0);
    if([0,.42,.875,.8799,.88,.8801,22/24,1,1.047,26/24,71/24].includes(t))report.samples[t]={tipX:.83+tip,gap,lever:lever.rotation.z,cam:disk.rotation.z,locked};
  }
  const p=roller.position;
  // Opposing rays against the actual two yoke walls and the rounded follower.
  for(const s of [-1,1]){
    const r=local(roller,[p.x+s*.06,p.y,.179],[-s,0,0]).x;
    const wall=local(tongue,[p.x,p.y,.179],[s,0,0]).x;
    report.pinTangentError=Math.max(report.pinTangentError,Math.abs(r-wall));
    const cy=local(roller,[p.x,p.y+s*.1,.179],[0,-s,0]).y;
    const edge=local(tongue,[p.x,p.y,.179],[0,s,0]).y;
    report.camRiseMin=Math.min(report.camRiseMin,s*(edge-cy));
    const rail=local(guide,[.145,0,.179],[0,s,0]).y,blade=local(tongue,[.145,s*.15,.179],[0,-s,0]).y;
    report.guideGap=Math.min(report.guideGap,s*(rail-blade));
  }
  for(const u of [.145,.304])if(tip>u+.005){
    const front=local(tongue,[u,0,.6],[0,0,-1]).z,back=local(guide,[u,0,.179],[0,0,1]).z;
    report.bridgeGap=Math.min(report.bridgeGap,back-front);
  }
  report.faceDrift=Math.max(report.faceDrift,face.getWorldPosition(v()).distanceTo(v(...latchSpec.apex)));
  for(const part of lever.children){
    const pos=part.geometry.attributes.position;
    for(let i=0;i<pos.count;i++){
      const q=v().fromBufferAttribute(pos,i);
      report.capToHandle=Math.min(report.capToHandle,q.x-.09);
    }
  }
}
a.equal(report.firstLock,22);a.equal(report.firstRest,26);a.ok(report.pinTangentError<eps&&report.faceDrift<eps);
a.ok(report.camRiseMin>.019&&report.bridgeGap>.0015&&report.guideGap>.00149&&report.capToHandle>.009);
for(const t of [.88,.73,.42,.53,.88,1.047]){
  w.update(prefix.days[0],1.8,{quality:'film',phase:1,selected:'T01',latchSeconds:t});
  a.equal(green.visible,t>=.88);
  if(t===.42)a.ok(Math.abs(lever.rotation.z-1.23)<eps);
}
w.update(prefix.days[0],1.8,{quality:'film',phase:1,selected:'T01'});a.ok(green.visible);
report.localClockResets=6;
// The minimum inscribed radius of the fixed race must exceed the maximum
// circumscribed radius of its rotor, including intermediate angles.
let rotorRadius=0;const profile=new Map();
for(const [obj,shell] of [[disk,false],[find('escutcheon'),true]])for(const part of obj.children){
  const pos=part.geometry.attributes.position;
  for(let i=0;i<pos.count;i++){
    const q=v().fromBufferAttribute(pos,i),r=Math.hypot(q.x,q.y);
    if(!shell&&Math.abs(q.z-.235)<.010001&&r<.12)rotorRadius=Math.max(rotorRadius,r);
    if(shell&&Math.abs(q.z-.2345)<eps&&Math.abs(r-.1195)<eps)profile.set(Math.atan2(q.x,q.y).toFixed(6),q);
  }
}
const race=[...profile.values()].sort((a,b)=>Math.atan2(a.x,a.y)-Math.atan2(b.x,b.y));
let bore=1;
for(let i=0;i<race.length;i++){
  const A=race[i],B=race[(i+1)%race.length],len=A.distanceTo(B);
  if(len<eps)continue;
  bore=Math.min(bore,Math.abs(A.x*B.y-A.y*B.x)/len);
}
a.ok(rotorRadius>.1189&&race.length>=80&&bore-rotorRadius>.0004);
const seatFront=local(find('escutcheon'),[.118,0,.229],[0,0,-1]).z;
const rotorBack=local(disk,[.118,0,.222],[0,0,1]).z;
report.bearing={rotorRadius,bore,minRunningFit:bore-rotorRadius,seatFront,rotorBack,seatError:Math.abs(seatFront-rotorBack)};
a.ok(report.bearing.seatError<eps);
w.update(prefix.days[749],atFrame(71).seconds,{quality:'film',phase:1,selected:'T01'});
// Actual cap normals, the camera's last opening sightline, and only the
// commissioned housing row as of Sol 750. This is an optical coverage test.
const eye=v(...directed(atFrame(71)).eye),centre=face.getWorldPosition(v()).add(v(0,0,-.141));
const vis=[];w.scene.traverseVisible(o=>{if(o.isMesh&&!o.isInstancedMesh&&!o.name.includes('sky')&&o!==face)vis.push(o)});
report.mirror.reflections={};
for(const id of ['H01','H02','H03']){
  const {x,z}=layout[id],p=v(x,3.1,z),aim=centre.clone();
  for(let i=0;i<10;i++){
    const n=p.clone().sub(aim).normalize().add(eye.clone().sub(aim).normalize()).normalize();
    aim.copy(centre).addScaledVector(n,.141);
  }
  const dir=aim.clone().sub(eye).normalize(),h=new T.Raycaster(eye,dir).intersectObject(face)[0];a.ok(h,id);
  const reflected=dir.reflect(h.normal.clone().normalize());
  const target=new T.Raycaster(h.point,reflected,.001,50).intersectObjects(vis,false)[0];
  let module=target?.object;
  while(module&&!module.userData.moduleId)module=module.parent;
  report.mirror.reflections[id]={spot:h.point.toArray(),normal:h.normal.toArray(),hit:module?.name||target?.object?.name};
  a.equal(module?.name,id);
}
w.dispose();console.log(JSON.stringify({result:'PASS',...report},null,2));
