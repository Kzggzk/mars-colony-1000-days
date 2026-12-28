import {resolve} from 'node:path';import {createRequire} from 'node:module';import {readFileSync,writeFileSync} from 'node:fs';import {strict as a} from 'node:assert';
const root=resolve('.');
const req=createRequire(root+'/package.json'),T=req('three');
const {cargoKinematics,landingPose,rampSpec,cargoRailHeight}=await import(root+'/scene/motion.js');
const {createWorld,layout}=await import(root+'/scene/index.js');const {atFrame}=await import(root+'/film/timeline.js');
const state=JSON.parse(readFileSync(root+'/data/state.json'));
const w=createWorld(T,state),guide=w.vehicles.get('D01').getObjectByName('Cargo guides');
const pallet=w.vehicles.get('D01').getObjectByName('Cargo pallet');
const rows=[];
let maxAxisGap=0,maxChordGap=0,minChordGap=1,meshChecks=0,nominalGap=0,maxBaseError=0,minBoxClearance=99;
for(let i=0;i<=10000;i++){
  const p=.754+.245*i/10000,t=cargoKinematics(p);
  for(const a of [t.front,t.rear])nominalGap=Math.max(nominalGap,Math.abs(a.gap));
  maxBaseError=Math.max(maxBaseError,Math.abs(Math.hypot(t.front.y-t.rear.y,t.front.z-t.rear.z)-rampSpec.base));
  for(let j=0;j<=100;j++){
    const dz=(j/100-.5)*1.117,v=.122;
    const y=t.y+v*Math.cos(t.pitch)-dz*Math.sin(t.pitch),z=t.z+v*Math.sin(t.pitch)+dz*Math.cos(t.pitch);
    minBoxClearance=Math.min(minBoxClearance,y-cargoRailHeight(z));
  }
}
for(let f=606;f<=623;f++){
 const clock=atFrame(f),p=clock.phase,rec=cargoKinematics(p);a.equal(clock.sol,88);
 w.update(state.days[87],clock.seconds,{phase:p,selected:'D01',quality:'film'});
 const meshes=[];
 w.objects.get('D01').traverseVisible(m=>{
   if(!m.isMesh)return;
   let g=m;while(g){if(g===pallet)return;g=g.parent}
   meshes.push(m);
 });
 for(const key of ['rear','front']){
   const axle=pallet.getObjectByName('Cargo '+key+' axle'),d=rec[key];
   const n=new T.Vector3(0,-Math.cos(d.normal),-Math.sin(d.normal)),ray=new T.Raycaster();
   const geo=axle.children.find(o=>o.material.roughness>.9).geometry;
   const v=new T.Vector3();
   for(const sign of [-1,1]){
     const center=new T.Vector3(sign*rampSpec.track/2,0,0).applyMatrix4(axle.matrixWorld);
     ray.set(center,n);const hits=ray.intersectObjects(meshes,false);
     a.ok(hits.length>0);
     const hit=hits[0],gap=hit.distance-rampSpec.radius;
     let extent=0;
     for(let i=0;i<geo.attributes.position.count;i++){
       v.fromBufferAttribute(geo.attributes.position,i);
       if(Math.sign(v.x)!==sign)continue;
       extent=Math.max(extent,v.applyMatrix4(axle.matrixWorld).sub(center).dot(n));
     }
     const meshGap=hit.distance-extent;
     maxAxisGap=Math.max(maxAxisGap,Math.abs(gap));maxChordGap=Math.max(maxChordGap,meshGap);minChordGap=Math.min(minChordGap,meshGap);
     rows.push({f,key,sign,zone:d.surface,contactZ:hit.point.z,actualGuideY:hit.point.y,centerY:center.y,bottomY:center.y-rampSpec.radius,contactY:d.contactY,axisGap:gap,polygonGap:meshGap});meshChecks++;
   }
 }
}
w.dispose();
const result={maxAxisGap,maxChordGap,minChordGap,meshChecks,nominalGap,maxBaseError,minBoxClearance};
console.log(result);console.log(rows.filter(v=>v.sign>0&&v.f>=610&&v.f<=616).map(r=>[r.f,r.key,r.zone,...[r.bottomY,r.contactY,r.actualGuideY,r.polygonGap*1000].map(n=>n.toFixed(6))]));
writeFileSync(process.argv[2] || '.cache/mesh-contact.json',JSON.stringify({metres:true,dates:[606,623],result,rows},null,2));
a.ok(maxAxisGap<1e-6);a.ok(minChordGap>-.000001);a.ok(maxChordGap<.000044);a.ok(nominalGap<1e-9);a.ok(maxBaseError<1e-9);a.ok(minBoxClearance>0);
