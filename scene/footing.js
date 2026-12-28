import {C} from './kit.js';
import {layout} from './layout.js';

// Clip each actual terrain triangle to the footprint. A shoe crossing a mesh
// edge has two distinct sole planes, so none of its corners hang in the air.
function bedding(k,id,shoes){
  const site=layout[id],T=k.T,verts=[];
  const face=(a,b,c)=>verts.push(a.x-site.x,a.y,a.z-site.z,b.x-site.x,b.y,b.z-site.z,c.x-site.x,c.y,c.z-site.z);
  function clip(poly,key,value,s){
    const cut=[];
    if(poly.length)for(let i=0;i<poly.length;i++){
      const a=poly[i],b=poly[(i+1)%poly.length],d=a[key]-value,e=b[key]-value;
      if(d*s>=0)cut.push(a);
      if(d*e<0)cut.push(a.clone().lerp(b,d/(d-e)));
    }
    return cut;
  }
  for(const [cx,cz,w,d,h] of shoes){
    const x=cx+site.x,z=cz+site.z;
    const edges=[['x',x-w/2,1],['x',x+w/2,-1],['z',z-d/2,1],['z',z+d/2,-1]];
    for(const {a,b,c} of k.support(x,z)){
      let poly=[a,b,c];
      for(const edge of edges)poly=clip(poly,...edge);
      if(poly.length<3)continue;
      const top=poly.map(p=>new T.Vector3(p.x,h,p.z));
      for(let i=2;i<poly.length;i++){
        face(top[0],top[i-1],top[i]);
        face(poly[0],poly[i],poly[i-1]);
      }
      for(let i=0;i<poly.length;i++){
        const j=(i+1)%poly.length;
        if(edges.some(([q,v])=>Math.abs(poly[i][q]-v)<1e-7&&Math.abs(poly[j][q]-v)<1e-7)){
          face(poly[i],poly[j],top[j]);face(poly[i],top[j],top[i]);
        }
      }
    }
  }
  const geometry=new T.BufferGeometry();
  geometry.setAttribute('position',new T.Float32BufferAttribute(verts,3));geometry.computeVertexNormals();
  return geometry;
}
function fittedSoles(k,parent,id,name,shoes){
  const g=k.group(parent),b=k.batch(g);
  g.name=id+' • '+name;
  b.shape(bedding(k,id,shoes),0,0,0,1,1,1,C.steel,null,'metal');
  b.flush();
}
export function steps(k,parent,b,id,z){
  const shoes=[];
  for(let i=0;i<3;i++){
    const y=.31-i*.104,t=z+.2+i*.315;
    b.cube(0,y,t,1.99,.126,.32,C.dark);
    b.cube(0,y+.072,t+.1,1.97,.018,.054,C.ochre);
    for(const x of [-.752,0,.752])shoes.push([x,t,.155,.24,y-.063]);
  }
  fittedSoles(k,parent,id,'stair shoes',shoes);
}
export function tentLight(k,parent,b){
  // Offset from the 315-degree stay. Both emitter and mast use the same line.
  const x=-4.91,z=4.51;
  fittedSoles(k,parent,'T01','beacon shoe',[[x,z,.31,.31,.075]]);
  b.cube(x,1.775,z,.091,3.4,.092,C.dark);
  b.cube(x,3.71,z,.18,.47,.17,C.ok,null,'light');
  for(const a of [-.104,.104])for(const c of [-.104,.104])
    b.drum(x+a,.084,z+c,.018,.018,C.rim,null,'metal',6);
}
