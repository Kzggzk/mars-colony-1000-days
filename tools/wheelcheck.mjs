// Run from the repository root. No simulation or cargo timing formula imported.
// Derive axle radii, wheel contacts and framing from successive Three meshes.
import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const {atFrame,frameOf}=await import(root+'/film/timeline.js');
const {directed,viewMatrix}=await import(root+'/film/camera.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.ok(S.days.length>=400);
const w=createWorld(T,S),V=(...q)=>new T.Vector3(...q),cam=new T.PerspectiveCamera();
const pad=w.objects.get('D01'),ship=w.vehicles.get('D01'),body=ship.getObjectByName('D • sprung cabin'),cargo=ship.getObjectByName('Cargo pallet');
const slope=ship.getObjectByName('Cargo guides'),shell=ship.getObjectByName('D • pressure shell');
const solids=g=>g.children.filter(m=>m.isMesh),slab=solids(pad);
const wheels=[];
for(const which of ['front','rear']){
 const spin=cargo.getObjectByName('Cargo '+which+' axle'),rubber=solids(spin).find(m=>m.material.roughness>.9),pos=rubber.geometry.attributes.position;
 for(const sign of [-1,1]){
  const points=[];for(let j=0;j<pos.count;j++){const p=V().fromBufferAttribute(pos,j);if(Math.sign(p.x)===sign)points.push(p)}
  const ctr=new T.Box3().setFromPoints(points).getCenter(V());
  const radius=Math.max(...points.map(p=>Math.hypot(p.y-ctr.y,p.z-ctr.z)));
  wheels.push({axis:which,sign,spin,rubber,points,ctr,radius});
 }
}
const report={first:frameOf(377),last:frameOf(377,1),footage:[],touch:{},maxIdeal:0,maxFaceted:0,minFaceted:1,maxAxleMovement:0,gearRest:null,unload:null,park:null};
a.deepEqual([report.first,report.last],[1464,1525]);
const byPart=[['bay',solids(shell)],['ramp',solids(slope)],['pavement',slab]];
const down=V(0,-1,0);
const tri=new T.Triangle(),loc=V(),tmp=V();
function contact(center,wheel){
 let best=1e5,tag,hit=V();
 for(const [surface,group] of byPart)for(const m of group){
   const geo=m.geometry,p=geo.attributes.position,i=geo.index;
   const local=m.worldToLocal(center.clone());
   for(let k=0;k<i.count;k+=3){
     tri.a.fromBufferAttribute(p,i.getX(k));tri.b.fromBufferAttribute(p,i.getX(k+1));tri.c.fromBufferAttribute(p,i.getX(k+2));
     const {a:x,b:y,c:z}=tri;
     if(Math.min(x.y,y.y,z.y)>local.y+.144||Math.max(x.y,y.y,z.y)<local.y-.144||Math.min(x.z,y.z,z.z)>local.z+.144||Math.max(x.z,y.z,z.z)<local.z-.144||Math.min(x.x,y.x,z.x)>local.x+.144||Math.max(x.x,y.x,z.x)<local.x-.144)continue;
     tri.closestPointToPoint(local,loc);
     const q=loc.distanceTo(local);
     if(q<best){best=q;hit.copy(loc).applyMatrix4(m.matrixWorld);tag=surface}
   }
 }
 const normal=hit.clone().sub(center).normalize();
 let skin=0,bottom=Infinity;
 for(const p of wheel.points){
   const v=tmp.copy(p).applyMatrix4(wheel.rubber.matrixWorld);
   bottom=Math.min(bottom,v.y);
   skin=Math.max(skin,v.sub(center).dot(normal));
 }
 const deck=new T.Raycaster(center,down).intersectObjects(slab,false)[0].point;
 const ideal=best-wheel.radius,facet=best-skin;
 report.maxIdeal=Math.max(report.maxIdeal,Math.abs(ideal));report.maxFaceted=Math.max(report.maxFaceted,Math.abs(facet));report.minFaceted=Math.min(report.minFaceted,facet);
 a.ok(Math.abs(ideal)<1e-6,'wheel '+tag+' error '+ideal);a.ok(facet>=-1e-6&&facet<.000044);
 return {surface:tag,center:center.toArray(),support:hit.toArray(),normal:normal.toArray(),ideal,facet,groundGap:bottom-deck.y,groundIdeal:center.y-wheel.radius-deck.y};
}
function bounds(obj,pv){
 let minX=100,minY=100,maxX=-100,maxY=-100;
 obj.traverseVisible(m=>{
  if(!m.isMesh)return;
  const mm=pv.clone().multiply(m.matrixWorld),p=m.geometry.attributes.position;
  for(let j=0;j<p.count;j++){
   const u=tmp.fromBufferAttribute(p,j).applyMatrix4(mm),x=(u.x+1)/2,y=(1-u.y)/2;
   minX=Math.min(minX,x);minY=Math.min(minY,y);maxX=Math.max(maxX,x);maxY=Math.max(maxY,y);
  }
 });
 return [minX,minY,maxX,maxY];
}
const prior=new Map();let lastPose=null;
for(let f=report.first;f<=report.last;f++){
 const time=atFrame(f),d=S.days[time.sol-1],c=directed(time);
 a.equal(d.sol,377);w.update(d,time.seconds,{phase:time.phase,quality:'film',eye:c.eye,selected:'D01'});
 const pv=viewMatrix(T,cam,c,16/9);
 const dimensions=bounds(cargo,pv),guide=bounds(slope,pv),capsule=bounds(ship,pv);
 const loc=cargo.getWorldPosition(V()),motion=lastPose===null?null:loc.distanceTo(lastPose);
 const sample={f,phase:time.phase,id:time.shot.id,dimensions,guide,capsule,eye:c.eye,at:c.at,loc:loc.toArray(),spin:wheels[0].spin.rotation.x,motion,axles:[]};
 if(slope.rotation.x>2.2&&report.gearRest===null){
   let low=Infinity;for(const m of solids(slope)){
     const p=m.geometry.attributes.position;
     for(let j=0;j<p.count;j++)low=Math.min(low,tmp.fromBufferAttribute(p,j).applyMatrix4(m.matrixWorld).y)
   }
   if(Math.abs(low-.2145)<1e-6)report.gearRest=f;
 }
 if(f>report.gearRest&&report.gearRest&&motion>1e-7&&!report.unload)report.unload=f;
 for(const wheel of wheels){
   const ctr=wheel.ctr.clone().applyMatrix4(wheel.rubber.matrixWorld),s=contact(ctr,wheel);
   const screen=V(...s.support).applyMatrix4(pv);
   Object.assign(s,{axis:wheel.axis,side:wheel.sign,radius:wheel.radius,screen:[(1+screen.x)/2,(1-screen.y)/2]});
   const prev=prior.get(wheel);s.movement=prev?ctr.distanceTo(V(...prev.center)):0;
   prior.set(wheel,s);
   if(report.unload)report.maxAxleMovement=Math.max(report.maxAxleMovement,s.movement);
   if(s.surface==='pavement'&&!report.touch[wheel.axis])report.touch[wheel.axis]={f,prev,s};
   sample.axles.push(s);
 }
 lastPose=loc;report.footage.push(sample);
}
const final=report.footage.at(-1);
report.park=report.footage.find(r=>r.loc.every((v,i)=>v===final.loc[i])&&r.spin===final.spin).f;
function span(tag,key,predicate){
 const rows=report.footage.filter(predicate),corners=rows.map(r=>r[key]);
 report[tag]=[Math.min(...corners.map(v=>v[0])),Math.min(...corners.map(v=>v[1])),Math.max(...corners.map(v=>v[2])),Math.max(...corners.map(v=>v[3]))];
}
span('arrival','capsule',r=>r.id==='19A');
span('cargoInMotion','dimensions',r=>r.f>=report.unload);
span('rampInMotion','guide',r=>r.f>=report.gearRest);
span('parked','dimensions',r=>r.f>=report.park);
// Infer the circular dual-contact point from a measured rail support normal
// and the nearest measured support on the horizontal apron.
const early=report.touch.front.prev,late=report.touch.front.s;
const m=early.normal[2]/early.normal[1],toe=early.support[2]+(early.support[1]-late.support[1])/m;
const z=toe+late.radius*Math.tan(.5*Math.atan(m));
report.dual={toe,at:[pad.position.x,late.support[1],z],slope:m};
w.dispose();
console.log(JSON.stringify(report,null,2));
