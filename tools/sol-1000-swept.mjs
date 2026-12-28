// Continuous conservative bound, no later-day state or time sampling.
// Orthographic XZ sweep over every forearm vertex, every supported physique,
// and all allowed elbow pitch angles; compare with actual liner triangles.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {strict as a} from 'node:assert';
import {createHash} from 'node:crypto';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,1000);
const w=createWorld(T,S),v=(...p)=>new T.Vector3(...p),Y=v(0,1,0),t=atFrame(frameOf(967,1));
w.update(S.days[t.sol-1],t.seconds,{phase:t.phase,quality:'film',selected:'D02',section:false});
const body=w.vehicles.get('D02').getObjectByName('D • sprung cabin');
const liner=body.getObjectByName('D • cabin liner'),inv=body.matrixWorld.clone().invert();
const points=q=>{const p=q.geometry.attributes.position;return Array.from({length:p.count},(_,i)=>v().fromBufferAttribute(p,i))};
const actual=[];
for(const m of liner.children.filter(m=>m.isMesh)){
  const p=points(m).map(a=>a.applyMatrix4(m.matrixWorld).applyMatrix4(inv)),idx=m.geometry.index.array;
  for(let i=0;i<idx.length;i+=3)actual.push([p[idx[i]],p[idx[i+1]],p[idx[i+2]]]);
}
const angles=(p,lo,hi)=>{
 const an=Math.atan2(p.y,p.z),z=[lo,hi];
 // Extrema of y and z alternate by pi/2. X is invariant under pitch.
 for(let i=-4;i<=4;i++){
  const a=an+i*Math.PI/2;if(a>lo&&a<hi)z.push(a);
 }
 return z
};
const cross=([a,b],[c,d],[e,f])=>(c-a)*(f-b)-(d-b)*(e-a);
function hull(rows){
 const data=rows.sort((p,q)=>p[0]-q[0]||p[1]-q[1]);
 const scan=rows=>{const h=[];for(const p of rows){while(h.length>1&&cross(h.at(-2),h.at(-1),p)<=0)h.pop();h.push(p)}return h.slice(0,-1)};
 return [...scan(data),...scan(data.toReversed())];
}
function distanceBound(p,q){
 // Any positive separating-axis distance is a lower bound on actual
 // separation. Both polygons may use conservative hulls and Y slabs.
 let d=0;
 for(const h of [p,q])for(let i=0;i<h.length;i++){
   let nx=h[(i+1)%h.length][1]-h[i][1],nz=h[i][0]-h[(i+1)%h.length][0];
   const len=Math.hypot(nx,nz);if(len<1e-9)continue;
   nx/=len;nz/=len;
   const dot=([x,z])=>nx*x+nz*z,pr=p.map(dot),qr=q.map(dot);
   d=Math.max(d,Math.min(...qr)-Math.max(...pr),Math.min(...pr)-Math.max(...qr));
 }return d
}
const results=[];
for(const side of [-1,1]){
 const id=side>0?'C128':'C125',occupant=w.crewObjects.get(id),arm=occupant.children[side<0?2:3];
 const [lo,hi]=side<0?[-.688,-.494]:[-.802,-.590],cloud=[],height=[];
 a.ok(arm.rotation.x>=lo&&arm.rotation.x<=hi);
 const base=occupant.getWorldPosition(v()).applyMatrix4(inv);
 for(const m of arm.children.filter(q=>q.isMesh))for(const raw of points(m)){
   const p=raw.applyMatrix4(m.matrix).applyAxisAngle(Y,arm.rotation.y);
   for(const scale of [.930,1.009])for(const angle of angles(p,lo,hi)){
    const z=p.y*Math.sin(angle)+p.z*Math.cos(angle);
    const y=p.y*Math.cos(angle)-p.z*Math.sin(angle);
    cloud.push([base.x+scale*(arm.position.x+p.x),base.z+scale*(arm.position.z+z)]);
    height.push(4.731+scale*(arm.position.y-.008+y));
   }
 }
 const yMin=Math.min(...height),yMax=Math.max(...height),polygon=hull(cloud);
 let minimum=Infinity,tests=0,witness;
 for(const tri of actual){
  const dY=Math.max(0,Math.min(...tri.map(p=>p.y))-yMax,yMin-Math.max(...tri.map(p=>p.y)));
  const distance=Math.max(dY,distanceBound(polygon,tri.map(p=>[p.x,p.z])));tests++;
  if(distance<minimum){minimum=distance;witness=tri.map(p=>p.toArray())}
 }
 const radius=Math.max(...polygon.map(([x,z])=>(side*x+z)/Math.SQRT2));
 results.push({id,side,lo,hi,radius,yMin,yMax,hullSize:polygon.length,poseExtremes:cloud.length,tests,minimum,witness});
}
const pass=results.every(r=>r.minimum>1e-6);
const hash=s=>createHash('sha256').update(readFileSync(root+'/scene/'+s+'.js')).digest('hex');
console.log(JSON.stringify({result:pass?'PASS':'REVIEW',basisFrame:frameOf(967,1),liner:hash('cabin'),arms:hash('crew'),scale:[.93,1.009],linerTriangles:actual.length,results},null,2));
w.dispose();
