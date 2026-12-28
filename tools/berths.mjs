import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const {atFrame}=await import(root+'/film/timeline.js'),{directed}=await import(root+'/film/camera.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.ok(S.days.length>=500);
const w=createWorld(T,S),V=(...v)=>new T.Vector3(...v),g=w.objects.get('H02'),room=g.getObjectByName('H • berth section');
const ids=Array.from({length:12},(_,j)=>'H • berth '+String(j+1).padStart(2,'0'));
const beds=ids.map(name=>room.getObjectByName(name));a.equal(beds.filter(Boolean).length,12);
const meshes=()=>{const list=[];g.traverseVisible(m=>{if(m.isMesh)list.push(m)});return list};
const report={frames:0,numberVisible:0,pillows:0,contacts:0,maxGap:0,days:[],minGlyphPx:1e6};
for(let f=651;f<=695;f++){
 const q=atFrame(f),d=S.days[q.sol-1],u=(f-651)/44,c=directed(q),live=q.shot.target==='H02'&&c.section;
 a.ok(live);const eye=live?V(...c.eye):V(-24.55+.55*u,7.9-.55*u,40.5-.9*u);
 const cam=new T.PerspectiveCamera(360/Math.PI*Math.atan(10.125/(live?c.mm:36)),16/9,.02,300);
 cam.position.copy(eye);cam.lookAt(live?V(...c.at):V(-24,2.76,23.55));cam.updateMatrixWorld();
 w.update(d,q.seconds,{phase:q.phase,selected:'H02',section:true,quality:'film',eye:eye.toArray()});
 a.ok(room.visible&&g.visible);a.ok(!w.objects.get('H01').getObjectByName('H • berth section').visible);
 if(!report.days.includes(d.sol))report.days.push(d.sol);report.frames++;report.live=!!live;
 const items=meshes();
 for(const b of beds){
   const s=Math.sign(b.position.x);
   for(const [kind,target] of [['numberVisible',V(s*.712,.045,.608)],['pillows',V(s*.727,.309,.18)]]){
     b.localToWorld(target);
     const p=target.clone().project(cam);a.ok(Math.abs(p.x)<1&&Math.abs(p.y)<1);
     const ray=new T.Raycaster(eye,target.clone().sub(eye).normalize());
     const first=ray.intersectObjects(items,false)[0];
     a.equal(first.object.parent.name,b.name,kind+' '+f+' '+b.name);
     if(kind==='numberVisible'){
       const p2=target.clone().add(V(0,.201,0)).project(cam);
       report.minGlyphPx=Math.min(report.minGlyphPx,Math.abs(p2.y-p.y)*540);
     }
     report[kind]++;
   }
   if(f===651)for(const side of [-1,1]){
     const top=b.localToWorld(V(side*.99,-.152,0));
     const base=b.localToWorld(V(side*.99,.01,0));
     const pool=b.position.y<2?room.children.filter(n=>n.isMesh):b.children;
     const under=new T.Raycaster(top,V(0,1,0),0,.25).intersectObject(b,true);
     const on=new T.Raycaster(base,V(0,-1,0),0,.25).intersectObjects(pool,false);
     const tray=under.find(h=>Math.abs(h.point.y-b.position.y+.052)<1e-6);
     const support=on.find(h=>Math.abs(h.point.y-b.position.y+.052)<1e-6);
     a.ok(tray&&support,b.name);report.maxGap=Math.max(report.maxGap,Math.abs(tray.point.y-support.point.y));report.contacts++;
   }
 }
}
w.update(S.days[105],0,{selected:'H02',section:false});a.ok(!room.visible);
w.update(S.days[104],0,{selected:'H02',section:true});a.ok(!g.visible);
w.dispose();console.log(JSON.stringify(report,null,2));
