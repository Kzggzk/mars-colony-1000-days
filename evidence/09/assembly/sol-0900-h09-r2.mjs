// Camera inventory after E16. The permission signal does not itself move
// a passenger to the surface. Next-sol stations are read from the same ledger.
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const {directed,viewMatrix}=await import(root+'/film/camera.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,900);
const w=createWorld(T,S),v=(...p)=>new T.Vector3(...p),cam=new T.PerspectiveCamera();
const first=frameOf(873),last=frameOf(888,1),manifest=S.days[871].arrivals,ids=S.crew.filter(x=>x.home==='H09').map(x=>x.id);
const frame=f=>{const t=atFrame(f),c=directed(t),d=S.days[t.sol-1];w.update(d,t.seconds,{phase:t.phase,quality:'film',selected:t.shot.target,eye:c.eye,section:c.section});viewMatrix(T,cam,c,16/9);return t};
const list=()=>manifest.map(id=>w.crewObjects.get(id));
const shots=[],station=new Map();
a.equal(ids.length,12);a.deepEqual(ids,manifest.slice(4));a.equal(last+1-first,17);
frame(first-1);a.ok(list().every(g=>g.userData.onBoard));
for(let f=first;f<=last;f++){
 const t=frame(f);a.equal(t.shot.id,'35A');a.equal(t.shot.target,'H09');
 a.ok(!w.vehicles.get('D02').visible);
 const headCount=[],visible=[],solids=[];
 for(const o of [...w.objects.values(),...w.crewObjects.values()])o.traverseVisible(g=>{if(g.isMesh&&!g.material.transparent)solids.push(g)});
 for(const g of list()){
   a.ok(g.visible&&!g.userData.onBoard);
   if(station.has(g.name))a.deepEqual(g.position.toArray(),station.get(g.name));else station.set(g.name,g.position.toArray());
   if(!ids.includes(g.name))continue;
   a.equal(g.userData.home,'H09');
   const head=g.getObjectByName('Helmet'),p=head.localToWorld(v(0,.213,0)).project(cam);
   if(Math.max(Math.abs(p.x),Math.abs(p.y),Math.abs(p.z))>=1)continue;
   headCount.push(g.name);
   const r=new T.Raycaster();r.setFromCamera(p,cam);
   const h=r.intersectObjects(solids,false)[0];if(h&&h.object.parent===head)visible.push(g.name);
 }
 shots.push({f,sol:t.sol,inFrame:headCount.length,firstHit:visible});
}
frame(first-1);a.ok(list().every(g=>g.userData.onBoard));
frame(first);a.ok(list().every(g=>!g.userData.onBoard));
console.log(JSON.stringify({result:'PASS',first,last,frames:shots.length,home:ids,firstHitCount:[Math.min(...shots.map(q=>q.firstHit.length)),Math.max(...shots.map(q=>q.firstHit.length))],stations:Object.fromEntries(station),shots},null,2));
w.dispose();
