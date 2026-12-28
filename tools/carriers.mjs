import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const {frameOf,atFrame}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.ok(S.days.length>=400);
const w=createWorld(T,S),v=(...a)=>new T.Vector3(...a),mesh=g=>g.children.filter(o=>o.isMesh);
const ray=(meshes,o,d)=>new T.Raycaster(o,d).intersectObjects(meshes,false)[0].point;
const report={contacts:{},frames:0,pairs:0,maxGap:0,maxRail:0,trace:[]};
for(const id of S.modules.filter(q=>q.id[0]==='G'&&q.sol+35<S.days.length).map(q=>q.id)){
 const g=w.objects.get(id),tray=g.getObjectByName('Harvest • extraction deck');
 const {x,z}=g.position,day=g.userData.commissioned+35;
 const first=frameOf(day),last=frameOf(day,1);
 const stages=[...new Set([first-1,...Array.from({length:last-first+1},(_,i)=>i+first),last+1])];
 for(const f of stages){
  const t=atFrame(f);w.update(S.days[t.sol-1],t.seconds,{phase:t.phase,quality:'film',selected:id});
  const hits=[],y=.159;
  for(const axis of [3.853,4.767,5.273,6.187]){
   const px=x+axis;
   const stop=ray(mesh(g),v(px,y,z+6.8),v(0,0,1));
   const face=ray(mesh(tray),v(px,y,z+8),v(0,0,-1));
   const gap=stop.z-face.z;
   const end=t.sol>day||t.sol===day&&t.phase>=.954;
   if(end)a.ok(Math.abs(gap)<1e-6,id+' impact '+gap);else a.ok(gap>0,id+' early '+f+' '+gap);
   const center=face.z-.5645;
   for(const offset of [-.448,0,.448]){
    const top=ray(mesh(g),v(px,.146,center+offset),v(0,-1,0));
    const base=ray(mesh(tray),v(px,.039,center+offset),v(0,1,0));
    const err=Math.abs(base.y-top.y);a.ok(err<1e-6,'rail '+id+' f'+f+' '+err);
    report.maxRail=Math.max(report.maxRail,err);report.pairs++;
   }
   if(end)report.maxGap=Math.max(report.maxGap,Math.abs(gap));
   hits.push(stop.toArray());
   if(id==='G04'&&axis===3.853)report.trace.push({f,phase:t.phase,gap,center,stroke:tray.position.z});
  }
  if(f===last)report.contacts[id]={day,first,last,hits};
  report.frames++;
 }
}
w.dispose();
console.log(JSON.stringify(report,null,2));
