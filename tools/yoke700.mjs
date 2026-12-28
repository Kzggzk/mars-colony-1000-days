// Sol 700 snapshot. From repository root run node tools/yoke700.mjs .
// Test the solid suit, both moving forearms and the helmet against each
// restraint. Intersection of open triangle edges excludes face contact.
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2] || '.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,700);
const w=createWorld(T,S),V=(...p)=>new T.Vector3(...p),body=w.vehicles.get('D02').getObjectByName('D • sprung cabin');
const report={people:0,meshes:0,tests:0,cross:0,sample:[]},ray=new T.Ray(),scratch=V(),D=V();
function edges(a,b){
 for(let i=0;i<3;i++){
   const source=a.v[i],end=a.v[(i+1)%3];D.copy(end).sub(source);const len=D.length();
   if(len<1e-6)continue;
   ray.set(source,D.normalize());
   if(!ray.intersectTriangle(...b.v,false,scratch))continue;
   if(scratch.distanceTo(source)>1e-6&&scratch.distanceTo(end)>1e-6&&len>scratch.distanceTo(source))return true;
 }
 return false;
}
function faces(mesh,inv){
  const p=mesh.geometry.attributes.position,index=mesh.geometry.index,M=inv.clone().multiply(mesh.matrixWorld);
  const v=Array.from({length:p.count},(_,i)=>V().fromBufferAttribute(p,i).applyMatrix4(M));
  const q=[];for(let j=0;j<index.count;j+=3){
    const verts=[0,1,2].map(k=>v[index.getX(j+k)]);q.push({v:verts,box:new T.Box3().setFromPoints(verts)});
  }
  return q;
}
const test=(one,two,label)=>{
 const first=one.filter(u=>two.some(d=>d.box.intersectsBox(u.box)));
 for(const t of first)for(const other of two){
   if(!other.box.intersectsBox(t.box))continue;report.tests++;
   if(edges(t,other)||edges(other,t)){
      report.cross++;if(report.sample.length<8)report.sample.push([label,scratch.clone().toArray()]);
   }
 }
};
for(let f=2328;f<=2383;f++){
 const q=atFrame(f),d=S.days[q.sol-1];w.update(d,q.seconds,{phase:q.phase,quality:'film',section:true,selected:'D02'});
 for(const id of d.arrivals){
   const g=w.crewObjects.get(id),rig=body.getObjectByName('D • shoulder rig '+id),inv=g.matrixWorld.clone().invert();
   const protection=rig.children.flatMap(m=>faces(m,inv));
   const all=[];g.traverse(n=>{if(n.isMesh)all.push(n)});
   for(const m of all){
     if(f!==2328&&m.parent===g)continue;
     const b=faces(m,inv);report.meshes++;test(protection,b,f+' '+id+' '+(m.parent.name||'arm'));
   }
   report.people++;
 }
 if(report.cross)break;
}
w.dispose();process.stdout.write(JSON.stringify(report,null,2)+'\n');console.error(report);a.equal(report.cross,0);
