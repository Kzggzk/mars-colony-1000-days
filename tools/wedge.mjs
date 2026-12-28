// Measured testing with current ledger Sol 88 and Sol 177 only.
// Replay Sol 88 at 96 samples to exercise a 4 s gate, without a new mission.
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const {atFrame}=await import(root+'/film/timeline.js');
const {landingPose,cargoKinematics,rampSpec}=await import(root+'/scene/motion.js');
const s=JSON.parse(readFileSync(root+'/data/state.json')),w=createWorld(T,s);
const pad=w.objects.get('D01'),ship=w.vehicles.get('D01'),leaf=ship.getObjectByName('Cargo guides');
const cover=ship.getObjectByName('D • pressure shell'),body=ship.getObjectByName('D • sprung cabin'),cargo=ship.getObjectByName('Cargo pallet');
const solids=o=>o.children.filter(m=>m.isMesh),slab=solids(pad),shell=solids(cover);
const {x:X,z:Z}=pad.position,v=(...p)=>new T.Vector3(...p),ray=new T.Raycaster();
const hit=(start,direction,nodes)=>{ray.set(start,direction);const result=ray.intersectObjects(nodes,false);assert.ok(result.length);return result[0]};
const down=v(0,-1,0),up=v(0,1,0),back=v(0,0,-1);
const unique=new Map();
for(const g of solids(leaf)){
 const points=g.geometry.attributes.position;
 for(let i=0;i<points.count;i++){const u=v().fromBufferAttribute(points,i);unique.set(u.toArray().join(','),u)}
}
const points=[...unique.values()],eps=1e-6;
const report={versions:[],vertices:points.length,wheelRays:0,slabRays:0,sillRays:0,minimumGround:99,minimumSill:99,wheelError:0,wheelChordError:0,frames:[]};
for(const [start,count,sol] of [[552,72,88],[816,48,177],[0,96,88]]){
 const st={start,count,sol,seated:null,moving:null,stopped:null};
 for(let i=0;i<count;i++){
   const f=start+i,t=count===96?{sol:88,phase:i/95,seconds:23+i/24}:atFrame(f);
   assert.equal(t.sol,sol);
   w.update(s.days[sol-1],t.seconds,{phase:t.phase,selected:'D01',quality:'film'});
   const gate=leaf.rotation.x,roll=cargoKinematics(t.phase);
   if(st.seated===null&&Math.abs(gate-Math.PI/2-rampSpec.angle)<1e-10)st.seated=f;
   if(st.moving===null&&roll.progress>0)st.moving=f;
   if(st.stopped===null&&roll.progress===1)st.stopped=f;
   const off=body.getWorldPosition(v()).y;
   const sill=hit(v(X+.955,off+2.145,Z+3.91),back,shell).point.z;report.sillRays++;
   const upper=hit(v(X+1.003,off+2.41,Z+3.032488),down,shell).point.y-off;
   const lower=hit(v(X+1.003,off+1.928,Z+3.032488),up,shell).point.y-off;
   report.sillRays+=2;
   assert.ok(Math.abs(upper-2.32)<eps&&Math.abs(lower-1.978)<eps);
   let bottom=1e6,minSill=1e6,minFloor=1e6,toe=0,heel=0,heelCount=0,toeCount=0;
   for(const p of points){
     const h=p.clone().applyMatrix4(leaf.matrixWorld);
     const pavement=hit(v(h.x,.71,h.z),down,slab).point.y;report.slabRays++;
     assert.ok(Math.abs(pavement-.2145)<eps);
     bottom=Math.min(bottom,h.y);
     minFloor=Math.min(minFloor,h.y-pavement);minSill=Math.min(minSill,h.z-sill);
     // The narrow central traction pads finish above the apron. Contact
     // faces comprise four vertices on each of five longitudinal members.
     if(p.y>3.02&&Math.abs(p.x)>.45){toe=Math.max(toe,h.y-pavement);toeCount++}
     if(p.y<.2&&Math.abs(p.x)>.45){heel=Math.max(heel,h.z-sill);heelCount++}
   }
   assert.ok(minFloor>=-1e-10&&minSill>=-1e-10,'interference '+f+' '+minFloor+' '+minSill);
   report.minimumGround=Math.min(report.minimumGround,minFloor);
   report.minimumSill=Math.min(report.minimumSill,minSill);
   if(st.seated!==null){
     assert.equal(heelCount,20);assert.equal(toeCount,20);
     assert.ok(minFloor<eps&&toe<eps&&heel<eps);
     const meshes=[];
     pad.traverseVisible(m=>{
       if(!m.isMesh)return;
       let g=m;while(g){if(g===cargo)return;g=g.parent}
       meshes.push(m);
     });
     for(const where of ['front','rear']){
       const axle=cargo.getObjectByName('Cargo '+where+' axle'),p=roll[where],normal=v(0,-Math.cos(p.normal),-Math.sin(p.normal));
       const tyre=axle.children.find(o=>o.material.roughness>.9).geometry.attributes.position;
       for(const side of [-1,1]){
         const center=v(side*rampSpec.track*.5,0,0).applyMatrix4(axle.matrixWorld),support=hit(center,normal,meshes);report.wheelRays++;
         const error=Math.abs(support.distance-rampSpec.radius);
         report.wheelError=Math.max(report.wheelError,error);
         let radius=0;
         for(let j=0;j<tyre.count;j++){
           const q=v().fromBufferAttribute(tyre,j);if(Math.sign(q.x)!==side)continue;
           radius=Math.max(radius,q.applyMatrix4(axle.matrixWorld).sub(center).dot(normal));
         }
         const chord=support.distance-radius;
         assert.ok(error<eps&&chord>-eps&&chord<.000044);
         report.wheelChordError=Math.max(report.wheelChordError,chord);
       }
     }
   }
   report.frames.push({f,count,sol,gate,bottom,minFloor,minSill,upper,lower,front:sill-Z,progress:roll.progress});
 }
 assert.ok(st.seated<st.moving&&st.stopped===start+count-1);
 report.versions.push(st);
}
// For each vertex (y,z), the outward coordinate from the sill along a positive
// rotation phi is y sin(phi) + z cos(phi). It is nonnegative on [0,pi/2] and
// also after that interval if y*cos(a) >= z*sin(a) at full travel. This is
// also the negative derivative of that vertex's height. Hence the vertical
// rotary component is nonincreasing to full travel for the entire triangle.
// Split at two phase points to bound the simultaneous suspension displacement.
const theta=Math.PI/2+rampSpec.angle;
for(const u of points)assert.ok(u.y>=0&&u.z>=0&&u.y*Math.sin(theta)+u.z*Math.cos(theta)>=-1e-12);
const boundAt=(phase,compression)=>{
 const a=landingPose(phase).gate;
 return Math.min(...points.map(p=>rampSpec.floorY+p.y*Math.cos(a)-p.z*Math.sin(a)-.2145-compression));
};
report.analyticLowerBounds=[boundAt(.714,.139),boundAt(.744,.139*Math.exp(-23*(.714-.58))),boundAt(1,0)];
for(const x of report.analyticLowerBounds)assert.ok(x>=0);
w.dispose();
writeFileSync(process.argv[2]||'.cache/wedge.json',JSON.stringify(report,null,2));
console.log(JSON.stringify({...report,frames:report.frames.filter(r=>[602,605,606,849,851,852].includes(r.f))},null,2));
