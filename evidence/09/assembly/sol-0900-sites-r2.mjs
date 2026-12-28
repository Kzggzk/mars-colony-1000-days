import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const {directed,viewMatrix}=await import(root+'/film/camera.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,900);
const w=createWorld(T,S),v=(...p)=>new T.Vector3(...p),up=v(0,1,0),down=v(0,-1,0),cam=new T.PerspectiveCamera();
const B=w.objects.get('B05'),L=w.objects.get('L06'),room=L.getObjectByName('L06 • water optics');
const box=g=>new T.Box3().setFromObject(g,true),mesh=o=>o.children.filter(q=>q.isMesh);
const ray=(objects,origin,dir)=>{const h=new T.Raycaster(origin,dir).intersectObjects(objects,false)[0];a.ok(h,origin.toArray()+' : '+dir.toArray());return h.point};
const by=n=>B.getObjectByName('B • '+n);
const report={B05:[],L06:{cabinetMounts:[],cells:0,rays:0,maxGap:0,headers:[]}};
const apply=(f,id)=>{const t=atFrame(f),c=directed(t),d=S.days[t.sol-1];w.update(d,t.seconds,{phase:t.phase,quality:'film',selected:id,eye:c.eye,section:true});return {t,c,d}};
for(const sol of [867,868,869,868,867,869]){
  const f=frameOf(sol),{t,d}=apply(f,'B05');
  a.equal(B.visible,sol>=868);a.equal(d.active.includes('B05'),sol>=868);if(!B.visible)continue;
  const sub=by('underground pressure corridor'),pose=B.userData.shelter;
  const car=box(by('guide platform')),guide=box(by('guide faces')),stop=box(by('lower bearing')),collar=box(by('transfer collar'));
  const seat=ray(mesh(sub),v(B.position.x-.229,-5.91,B.position.z+.63),v(1,0,0));
  const lamps=B.children.filter(q=>q.position.x===-3.07&&q.position.y===2.098);
  const green=lamps[1].visible,amber=lamps[0].visible;
  const data={sol,f,phase:t.phase,contact:pose.contact,ready:pose.ready,seat:seat.x,collar:collar.max.x,gap:seat.x-collar.max.x,footGap:car.min.y-stop.max.y,guideGap:car.min.z-guide.max.z,green,amber};
  a.ok(amber!==green&&green===(sol===869)&&green===pose.ready&&green===pose.contact);
  a.ok(Math.abs(data.guideGap)<1e-6&&Math.abs(data.footGap)<1e-6);
  a.ok(sol===868?data.gap>1e-5:Math.abs(data.gap)<1e-6);
  if(report.B05.length===2)a.deepEqual(data,report.B05.find(q=>q.sol===sol));else report.B05.push(data)
}
apply(frameOf(888),'L06');a.ok(!L.visible);
const r=report.L06;
for(let f=frameOf(889);f<=frameOf(900,1);f++){
  const {t,c}=apply(f,'L06');a.ok(L.visible&&room.visible);
  const m=viewMatrix(T,cam,c,16/9),project=(...p)=>v(...p).applyMatrix4(m);
  const minmax=(p,axis)=>[Math.min(...p.map(q=>q[axis])),Math.max(...p.map(q=>q[axis]))];
  const labels=[-21.77,-17.83].flatMap(x=>[4.02,4.28].map(y=>project(x,y,-71.572)));
  const points=[],cells=room.children.filter(q=>q.userData.sampleIndex);
  for(const cell of cells){
    const p=cell.getWorldPosition(v());
    if(cell.userData.sampleIndex>12)points.push(project(p.x,p.y+.36,p.z));
    if(t.sol!==889)continue;
    r.cells++;
    for(const x of [-.13,0,.13])for(const z of [-.1,0,.1]){
      const foot=ray(mesh(cell),p.clone().add(v(x,-.034,z)),up),deck=ray(mesh(room),p.clone().add(v(x,.034,z)),down);
      r.rays+=2;r.maxGap=Math.max(r.maxGap,Math.abs(foot.y-deck.y));
    }
  }
  a.equal(points.filter(p=>Math.abs(p.x)<1&&Math.abs(p.y)<1).length,12);
  a.ok(labels.every(p=>Math.abs(p.x)<1&&Math.abs(p.y)<1));
  r.headers.push({sol:t.sol,f,x:minmax(labels,'x'),y:minmax(labels,'y'),visibleEastCenters:12})
}
for(const x of [-28.2,-19.8]){
  const bottom=ray(mesh(room),v(x,1,-72.16),up),floor=ray(mesh(L),v(x,1.059,-72.16),down);
  r.cabinetMounts.push({x,bottom:bottom.y,floor:floor.y,gap:bottom.y-floor.y});
  a.ok(Math.abs(bottom.y-floor.y)<1e-6)
}
a.equal(r.cells,24);a.ok(r.maxGap<1e-6);
apply(frameOf(900),'B05');a.ok(!room.visible);
w.dispose();console.log(JSON.stringify({result:'PASS',...report},null,2));
