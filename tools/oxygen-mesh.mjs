// Sol 1..500. Read physical poles and the actual seven-segment mesh, not the meter state cache.
import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const {frameOf,atFrame}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.ok(S.days.length>=500);
const w=createWorld(T,S),V=(...q)=>new T.Vector3(...q),units=[...w.objects].filter(([id])=>id[0]==='O');
const get=(g,n)=>g.getObjectByName('O • '+n),box=g=>new T.Box3().setFromObject(g,true);
const report={ledgerChecks:0,digits:0,segments:0,maxScaleError:0,samples:[],times:[],rays:0,maxPairError:0,maxRamError:0};
const lut=[63,6,91,79,102,109,125,7,127,111];
const clock=sol=>atFrame(frameOf(sol,1));
const state=(d,opt)=>w.update(d,opt.seconds,{phase:opt.phase,quality:'film',selected:'O02'});
function checkMeter(g,d,n,online){
  const color=get(g,'network segments').children[0].geometry.attributes.color;
  a.equal(color.count,17*7*24);
  const actual=[];
  for(let i=0;i<17;i++){
    let code=0;
    for(let j=0;j<7;j++){
      const base=(i*7+j)*24,lit=color.getY(base)>.25;
      for(let k=1;k<24;k++)a.equal(lit,color.getY(base+k)>.25);
      if(lit)code|=1<<j;
    }
    a.ok(!code||lut.includes(code));
    actual.push(code?String(lut.indexOf(code)):' ');
  }
  const expected=[d.oxygenCapacity,d.ledger.oxygen.demand,d.ledger.oxygen.produced];
  const s=String(online)+String(n)+expected.map(v=>String(Math.round(100*v)).padStart(4,'0').padStart(5,' ')).join('');
  a.equal(actual.join(''),s);
  for(const [i,name] of ['CAP','REQ','OUT'].entries()){
    const bar=get(g,name+' scale');
    a.equal(bar.visible,expected[i]>0);
    const measured=box(bar).getSize(V()).x;
    const delta=Math.abs(measured-expected[i]*1.968/(24.65979*n));
    report.maxScaleError=Math.max(delta,report.maxScaleError);a.ok(delta<1e-6);
  }
  report.ledgerChecks++;report.digits+=17;report.segments+=17*7;
  return {sol:d.sol,online,installed:n,capacity:expected[0],demand:expected[1],produced:expected[2],display:s};
}
for(const [pass,days] of [S.days,[...S.days].reverse()].entries()){
  for(const d of days){
    state(d,clock(d.sol));
    const ids=d.active.filter(id=>id[0]==='O'),n=ids.length,online=ids.filter(id=>!d.offline.includes(id)).length;
    for(const [id,g] of units){
      a.equal(g.visible,ids.includes(id));if(!g.visible)continue;
      const result=checkMeter(g,d,n,online);
      if(!pass&&id==='O01'&&[13,88,177,264,377,440,445,446,454,455,466,500].includes(d.sol))report.samples.push(result);
    }
  }
}
const O=w.objects.get('O02');
function surface(obj,x,y,z,s){
  const hit=new T.Raycaster(V(x,y,z),V(0,s,0),0,1.5).intersectObject(obj,true)[0];a.ok(hit);
  report.rays++;return hit.point.y;
}
const smooth=v=>{v=Math.min(1,Math.max(v,0));return v*v*(3-2*v)};
function test(f){
 const q=atFrame(f),d=S.days[q.sol-1];state(d,q);
 const fixed=get(O,'fixed poles'),slide=get(O,'moving bridge'),rod=get(O,'actuator rod');
 const opening=f<1608?0:f<1680?smooth((f-1608)/6):1-smooth((f-1680)/5);
 const gap=.39*opening,measured=[];
 for(const x of [-46.48,-46.12]){
   const high=surface(fixed,x,1.47,3.86,1),low=surface(slide,x,2.29,3.86,-1);
   const delta=Math.abs(high-low-gap);
   report.maxPairError=Math.max(report.maxPairError,delta);a.ok(delta<1e-7);a.ok(Math.abs(high-2.10)<1e-7);
   measured.push(high-low);
 }
 const ramError=Math.abs(box(slide).min.y-box(rod).max.y);
 report.maxRamError=Math.max(report.maxRamError,ramError);a.ok(ramError<1e-7);
 a.equal(get(O,'closed lamp').visible,gap===0);a.equal(get(O,'isolated lamp').visible,gap!==0);
 const rotors=units.map(([id,g])=>{
   if(!g.visible)return null;const angle=get(g,'main rotor').rotation.z;
   a.equal(get(g,'auxiliary rotor').rotation.z,angle);
   return angle;
 });
 return {f,sol:q.sol,measured,ramError,rotors,isolated:get(O,'isolated lamp').visible};
}
for(let f=1580;f<1728;f++){
 const row=test(f),prev=report.times.at(-1);
 if(prev)for(let i=0;i<4;i++){
   if(prev.rotors[i]===null||row.rotors[i]===null)continue;const delta=prev.rotors[i]-row.rotors[i];
   if(i===1&&f>=1625&&f<=1685)a.equal(delta,0);
   else a.ok(delta>0&&delta<.24,'rotation step '+f+' '+i+' '+delta);
 }
 report.times.push(row);
}
for(const row of [...report.times].reverse())a.deepEqual(test(row.f),row);
const rotor=get(O,'main rotor'),casing=get(O,'front casing'),p=V(),inv=casing.matrixWorld.clone().invert();
const hull={radius:0,tip:-10,rear:10,minBaffle:10,minPost:10,back:-10};
function walk(mesh,handler){
 const attr=mesh.geometry.attributes.position,m=inv.clone().multiply(mesh.matrixWorld);
 for(let i=0;i<attr.count;i++){
   p.fromBufferAttribute(attr,i).applyMatrix4(m);handler(Math.hypot(p.x,p.y),p.z);
 }
}
rotor.traverse(m=>{if(m.isMesh)walk(m,(r,z)=>{
 hull.radius=Math.max(hull.radius,r);hull.tip=Math.max(hull.tip,z);hull.rear=Math.min(hull.rear,z);
})});
for(const m of casing.children)if(m.isMesh)walk(m,(r,z)=>{
 if(z>.26)hull.minBaffle=Math.min(hull.minBaffle,z);
 if(z>=-.105&&z<.23)hull.minPost=Math.min(hull.minPost,r);
 if(r<.12&&z<-.11)hull.back=Math.max(hull.back,z);
});
// Find the shortest separation to every transverse casing edge in the rotating plane.
// All thin bars spanning the front have both endpoints outside the blade radius.
for(const mesh of casing.children)if(mesh.isMesh){
 const {attributes:{position},index}=mesh.geometry,m=inv.clone().multiply(mesh.matrixWorld);
 for(let i=0;i<index.count;i+=3){
   const vertices=[0,1,2].map(j=>V().fromBufferAttribute(position,index.getX(i+j)).applyMatrix4(m));
   const zs=vertices.map(v=>v.z),near=Math.min(...zs),far=Math.max(...zs);
   if(far < -.105)continue;
   if(near > .26){hull.minBaffle=Math.min(hull.minBaffle,near);continue;}
   if(near > hull.tip||far < -.105)continue;
   const f=new T.Triangle(...vertices.map(v=>v.setZ(0)));
   if(f.getArea()>1e-12){
      f.closestPointToPoint(V(),p);hull.minPost=Math.min(hull.minPost,p.length());
   }else for(let i=0;i<3;i++){
      const edge=new T.Line3(vertices[i],vertices[(i+1)%3]);
      if(edge.distanceSq()<1e-16)continue;
      edge.closestPointToPoint(V(),true,p);hull.minPost=Math.min(hull.minPost,p.length());
   }
 }
}
hull.radialClearance=hull.minPost-hull.radius;hull.guardClearance=hull.minBaffle-hull.tip;
a.ok(hull.radialClearance>0);a.ok(hull.guardClearance>0);report.hull=hull;
report.reverseFrames=report.times.length;
w.dispose();console.log(JSON.stringify(report,null,2));
