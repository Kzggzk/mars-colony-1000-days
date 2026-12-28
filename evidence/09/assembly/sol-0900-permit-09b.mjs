// Probe the rendered geometry, camera samples and the daily manifest separately.
// Usage from a repository checkout: node /path/to/sol-0900-permit-09b.mjs .
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const {directed,viewMatrix}=await import(root+'/film/camera.js'),{permitSpec}=await import(root+'/scene/permit.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,900);
const w=createWorld(T,S),v=(...p)=>new T.Vector3(...p),cam=new T.PerspectiveCamera();
const D=w.objects.get('D02'),name=s=>{const o=D.getObjectByName(s);a.ok(o,s);return o};
const ship=w.vehicles.get('D02'),cart=name('Cargo pallet'),panel=name('E16 • door panel'),bank=name('D02 • E16 permit');
const [ways,bolt,drive,rod,pole,hold,exit,amber]=['crosshead guides','bolt','linear drive','pushrod','fixed pole','HOLD','EXIT','side hold'].map(s=>name('E16 • '+s));
const cover=name('D • pressure shell'),liner=name('D • cabin liner');
const leds=cover.children.filter(c=>Math.abs(Math.hypot(c.position.x,c.position.z)-3.028)<1e-6);
a.equal(leds.length,16);
const first=frameOf(872),last=frameOf(872,1),start=frameOf(872,permitSpec.start);
const seq=Array.from({length:last-first+1},(_,i)=>first+i);
const r={shotCount:{},first,last,frames:seq.length,start,firstMotion:null,firstMetalContact:null,smallestPreContactGap:1,finalContactError:0,contact:permitSpec.contact,glides:0,maxGlideGap:0,pushrodTests:0,maxDriveGap:0,sideLedTests:0,sideLedRegistration:0,frontLedView:0,heads:0,viewSamples:[],maxEyeError:0,maxRadiusNDC:0,markerClearance:1,motion:[]};
const world=(q,...p)=>q.localToWorld(v(...p)),box=q=>new T.Box3().setFromObject(q,true);
const verify=(n,k,e=1e-6)=>{r[k]=Math.max(r[k],Math.abs(n));a.ok(Math.abs(n)<e,k+' '+n)};
const child=(q,p)=>{while(q){if(q===p)return true;q=q.parent}return false};
const chain=q=>{const n=[];while(q){if(q.name)n.push(q.name);q=q.parent}return n};
const apply=f=>{const t=atFrame(f),c=directed(t),d=S.days[t.sol-1];w.update(d,t.seconds,{phase:t.phase,quality:'film',selected:t.shot.target,eye:c.eye,section:c.section});viewMatrix(T,cam,c,16/9);return {t,c,d}};
const ray=(p,d,node)=>{const h=new T.Raycaster(p,d).intersectObject(node,true)[0];a.ok(h,chain(node)+' '+p.toArray()+' '+d.toArray());return h.point};
const cameraRays=(p,list)=>{const cc=new T.Raycaster();cc.setFromCamera(p,cam);cc.near=cam.near;return cc.intersectObjects(list,false)};
const state=()=>[box(bolt).max.x,box(rod).min.x,box(rod).max.x,amber.visible,hold.visible,exit.visible,leds.map(l=>l.visible),cart.position.toArray(),cart.rotation.x];
const saved=new Map(),actual=[];
for(const f of seq){
  const {t,c,d}=apply(f);r.shotCount[t.shot.id]=(r.shotCount[t.shot.id]??0)+1;a.equal(t.sol,872);a.ok(ship.visible&&bank.visible);
  a.equal(ship.userData.food,6100);a.equal(ship.userData.people,16);a.equal(d.ledger.food.delivered,6100);a.equal(d.arrivals.length,16);
  const plate=name('E16 • manifest');a.deepEqual(plate.userData,{flight:'E16',seats:16,capacity:16,ids:'C097-112'});
  const face=box(bolt),boss=box(pole),ram=box(rod),motor=box(drive),gap=boss.min.x-face.max.x,contact=Math.abs(gap)<1e-6;
  verify(ram.max.x-face.min.x,'maxDriveGap');verify(ram.min.x-motor.max.x,'maxDriveGap');r.pushrodTests+=2;
  for(const x of [-.236,-.228,-.220])for(const dir of [v(0,1,0),v(0,-1,0),v(0,0,1),v(0,0,-1)]){
    const center=world(panel,x,-.296,.044),slide=ray(center.clone().addScaledVector(dir,.112),dir.clone().negate(),bolt),guide=ray(center,dir,ways);
    verify(slide.distanceTo(guide),'maxGlideGap');r.glides++;
  }
  a.ok(gap>=-1e-6);
  if(gap<.18-1e-6)r.firstMotion??=f;
  if(contact){
    r.firstMetalContact??=f;verify(gap,'finalContactError');
    verify(v(boss.min.x,boss.getCenter(v()).y,panel.getWorldPosition(v()).z+.044).distanceTo(v(...r.contact)),'finalContactError');
    a.ok(f>start&&t.phase>=permitSpec.end&&bank.userData.permit.parked);
  }else r.smallestPreContactGap=Math.min(gap,r.smallestPreContactGap);
  a.ok(exit.visible===contact&&hold.visible===!contact&&amber.visible===!contact);
  const delta=panel.getWorldPosition(v()).y-5.54;
  for(const [i,lamp]of leds.entries()){
    const p=v(...permitSpec.sides[i]);p.y+=delta;
    verify(p.distanceTo(lamp.getWorldPosition(v())),'sideLedRegistration');a.equal(lamp.visible,contact);r.sideLedTests++;
  }
  if(f>=start)r.motion.push({f,phase:t.phase,metalGap:gap,cart:cart.position.toArray(),exit:contact});
  actual.push([f,cart.position.toArray(),cart.rotation.x]);
  const active=[];for(const o of [ship,...d.arrivals.map(id=>w.crewObjects.get(id))])o.traverseVisible(o=>{if(o.isMesh)active.push(o)});
  if(t.shot.id==='34A'){
    const heads=[];
    for(const id of d.arrivals){
      const head=w.crewObjects.get(id).getObjectByName('Helmet'),p=world(head,0,.213,0).project(cam);
      const hit=cameraRays(p,active)[0];
      a.ok(hit&&child(hit.object,head),f+' '+id+' '+chain(hit?.object));
      for(const q of heads)r.markerClearance=Math.min(r.markerClearance,Math.hypot(p.x-q.x,(p.y-q.y)*9/16));
      heads.push(p);r.maxRadiusNDC=Math.max(r.maxRadiusNDC,Math.abs(p.x),Math.abs(p.y));r.heads++;
    }
  }
  if(t.shot.id==='34B'){
    const head=w.crewObjects.get('C112').getObjectByName('Helmet');
    verify(world(head,0,.213,0).distanceTo(cam.position),'maxEyeError');
    a.ok(!head.visible&&liner.visible);
    for(const id of d.arrivals.slice(0,-1))a.ok(w.crewObjects.get(id).getObjectByName('Helmet').visible);
    const sight=(x,y)=>cameraRays({x:x/384-1,y:1-y/216},active);
    const left=sight(30,410)[0],right=sight(625,255).find(h=>!h.object.material.transparent);
    const center=sight(384,216);
    const land=cameraRays({x:0,y:0},[w.scene.getObjectByName('Arcadia • procedural basalt / regolith')])[0];
    a.ok(land&&center.length&&center.every(h=>h.object.material.transparent));
    a.ok(chain(left.object).includes('D • shoulder rig C112')&&child(right.object,liner));
    r.viewSamples.push({f,near:cam.near,shoulderArm:left.distance,pillar:right.distance,window:center[0].distance,terrain:land.distance});
  }
  if(t.shot.id==='34D'){
    for(const xyz of permitSpec.lights){
      const p=v(...xyz).project(cam),hit=cameraRays(p,active)[0];
      a.ok(Math.abs(p.x)<1&&Math.abs(p.y)<1&&hit&&child(hit.object,contact?exit:hold),f+' '+chain(hit?.object));r.frontLedView++;
    }
  }
  saved.set(f,state())
}
r.firstParked=actual.find(([f,p,pitch])=>p.every((c,i)=>Math.abs(c-actual.at(-1)[1][i])<1e-7)&&Math.abs(pitch-actual.at(-1)[2])<1e-7)[0];
a.equal(r.firstParked,start);a.equal(r.firstMotion,start+1);a.equal(r.firstMetalContact,frameOf(872,permitSpec.end));
a.deepEqual(r.shotCount,{'34A':20,'34B':14,'34C':19,'34D':35});a.equal(r.heads,320);a.ok(r.maxRadiusNDC<1);a.equal(r.frontLedView,560);a.equal(r.viewSamples.length,14);a.equal(r.firstMetalContact,2753);a.equal(r.firstParked,2735);a.equal(last,2769);a.equal(r.motion.filter(q=>q.exit).length,17);
for(const f of [frameOf(873),frameOf(780,1),frameOf(871),...seq.toReversed()]){
  const {t}=apply(f);if(t.sol===872)a.deepEqual(state(),saved.get(f));else a.ok(!bank.visible&&!bank.userData.permit);
}
w.dispose();console.log(JSON.stringify({result:'PASS',reverse:true,...r},null,2));
