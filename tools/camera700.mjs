// Sol 700 snapshot. From repository root run node tools/camera700.mjs .
// Dynamic subject-to-camera clearances, measured against the visible meshes.
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2] || '.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const {frameOf,atFrame}=await import(root+'/film/timeline.js');
const {viewMatrix,directed}=await import(root+'/film/camera.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,700);
const w=createWorld(T,S),V=(...q)=>new T.Vector3(...q),cam=new T.PerspectiveCamera();
const pad=w.objects.get('D02'),ship=w.vehicles.get('D02'),cargo=ship.getObjectByName('Cargo pallet'),slope=ship.getObjectByName('Cargo guides');
const ticket=cargo.getObjectByName('D02 • batch E14'),body=ship.getObjectByName('D • sprung cabin'),hub=w.objects.get('P07');
const tri=new T.Triangle(),pt=V(),tmp=V(),local=V();
function range(subject,eye,pv,record){
 let dist=Infinity,hit='',hitpos;
 let lo=[Infinity,Infinity],hi=[-Infinity,-Infinity],projected=0;
 subject.traverseVisible(m=>{
   if(!m.isMesh)return;
   const mat=pv.clone().multiply(m.matrixWorld),geo=m.geometry,p=geo.attributes.position,idx=geo.index;
   for(let i=0;i<p.count;i++){
     const point=tmp.fromBufferAttribute(p,i).applyMatrix4(mat),x=.5+.5*point.x,y=.5-.5*point.y;
     if(point.z< -1||point.z>1)continue;
     // For the near cargo pass report on-frame samples only. Parts of the pallet can move behind the eye.
     if(!subject.name.startsWith('D • roster')&&(x<0||x>1||y<0||y>1))continue;
     projected++;
     lo[0]=Math.min(lo[0],x);lo[1]=Math.min(lo[1],y);hi[0]=Math.max(hi[0],x);hi[1]=Math.max(hi[1],y);
   }
   const local=m.worldToLocal(eye.clone());
   for(let j=0;j<idx.count;j+=3){
     tri.a.fromBufferAttribute(p,idx.getX(j));tri.b.fromBufferAttribute(p,idx.getX(j+1));tri.c.fromBufferAttribute(p,idx.getX(j+2));
     tri.closestPointToPoint(local,pt).applyMatrix4(m.matrixWorld);
     const d=pt.distanceTo(eye);
     if(d<dist){dist=d;hit=m.name||m.parent.name;hitpos=pt.toArray()}
   }
 });
 return {dist,hit,hitpos,lo:projected?lo:null,hi:projected?hi:null,projected};
}
const report={scopes:{},frames:[]};
const intervals=[[2116,frameOf(670,1)]];
report.readability={minHeight:1e4,maxSole:0,rays:0,ground:0,rows:0};
const R=report.readability;
function add(name,g,r,vp){
 let result=range(g,cam.position,vp,r);r[name]=result;
 if(!result.hitpos)return;
 const h=(report.scopes[r.shot+' '+name]??={dist:10000,nearRoom:10000,lo:[Infinity,Infinity],hi:[-Infinity,-Infinity]});
 if(result.dist<h.dist){h.dist=result.dist;h.frame=r.frame;h.hit=result.hit;h.pos=result.hitpos}
 h.nearRoom=Math.min(h.nearRoom,result.dist-r.nearVolume);
 if(result.projected)for(let i=0;i<2;i++){h.lo[i]=Math.min(h.lo[i],result.lo[i]);h.hi[i]=Math.max(h.hi[i],result.hi[i])}
}
for(const [first,last] of intervals)for(let f=first;f<=last;f++){
 const time=atFrame(f),d=S.days[time.sol-1],c=directed(time);a.ok(d);
 w.update(d,time.seconds,{quality:'film',phase:time.phase,eye:c.eye,selected:time.shot.target,section:!!c.section});
 const vp=viewMatrix(T,cam,c,16/9),r={frame:f,shot:time.shot.id,sol:d.sol,phase:time.phase,eye:c.eye,near:cam.near,nearVolume:cam.near*Math.hypot(1,18/c.mm,10.125/c.mm)};


 if(f<2328){
   add('all',hub,r,vp);
   add('panel',hub.getObjectByName('P • grid display'),r,vp);
   add('link',hub.getObjectByName('P • bus link'),r,vp);
 }else{
   add('all',pad,r,vp);
   const tag=body.getObjectByName('D • roster E14');
   const older=cargo.getObjectByName('D02 • batch E12');
   a.ok(!older.visible&&ticket.visible);a.equal(ticket.userData.flightTotalKg,5450);
   a.equal(tag.visible,f<=2350);
   if(tag.visible){
     a.deepEqual(tag.userData,{first:'C073',last:'C084',seats:12,capacity:16});
     const targets=[];pad.traverseVisible(m=>{if(m.isMesh)targets.push(m)});
     for(const id of d.arrivals)w.crewObjects.get(id).traverseVisible(m=>{if(m.isMesh)targets.push(m)});
     add('roster',tag,r,vp);R.rows++;
     for(const u of [-1.209,-.799,-.41,0,.347,.787,1.188])for(const v of [-.164,0,.164]){
       const point=tag.localToWorld(V(u,v,.067));
       const hit=new T.Raycaster(cam.position,point.clone().sub(cam.position).normalize()).intersectObjects(targets,false)[0];
       a.equal(hit.object.parent,tag);R.rays++;
       const p=tag.localToWorld(V(u,0,.087)).project(cam),p2=tag.localToWorld(V(u,.157,.087)).project(cam);
       R.minHeight=Math.min(R.minHeight,540*Math.abs(p.y-p2.y));
     }
     for(const u of [-1.291,0,1.291])for(const v of [-.225,0,.225]){
       const pos=tag.localToWorld(V(u,v,0));
       const down=new T.Raycaster(pos.clone().add(V(0,.16,0)),V(0,-1,0)).intersectObjects(body.children.filter(g=>g.isMesh),false)[0];
       const up=new T.Raycaster(pos.clone().sub(V(0,.16,0)),V(0,1,0)).intersectObject(tag,true)[0];
       R.maxSole=Math.max(R.maxSole,Math.abs(down.point.y-up.point.y));R.ground++;
     }
   }
 }
 report.frames.push(r);
}
a.equal(R.rows,23);a.ok(R.maxSole<1e-6);a.ok(R.minHeight>18);
const bounds=report.scopes['30A roster'];a.ok(bounds.lo.every(v=>v>.03)&&bounds.hi.every(v=>v<.97));
for(const [name,summary] of Object.entries(report.scopes))a.ok(summary.nearRoom>0,name+' near clip');
for(const sol of [573,670,669,671,534,670,573]){
 const frame=frameOf(sol,1),t=atFrame(frame),d=S.days[sol-1];w.update(d,t.seconds,{quality:'film',phase:t.phase,section:true,selected:'D02'});
 a.equal(body.getObjectByName('D • roster E14').visible,sol===670);
 a.equal(cargo.getObjectByName('D02 • batch E12').visible,sol===573);
 a.equal(ticket.visible,sol===670);
}
w.dispose();process.stdout.write(JSON.stringify(report,null,2)+'\n');
console.error(R,bounds);
for(const [name,v] of Object.entries(report.scopes))if(name.endsWith('all'))console.error(name,v.dist,v.nearRoom,v.frame);
