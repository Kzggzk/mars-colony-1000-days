// Run from checkout with node /path/to/sol-1000-shoes.mjs .
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld,layout}=await import(pathToFileURL(resolve(root,'scene/index.js')).href);
const all=JSON.parse(readFileSync(root+'/data/state.json'));a.ok(all.days.length>=1000);
const S={...all,days:all.days.slice(0,1000),modules:all.modules.filter(m=>m.sol<=1000),crew:all.crew.filter(m=>m.sol<=1000),events:all.events.filter(m=>m.start<=1000)};
const w=createWorld(T,S),v=(...q)=>new T.Vector3(...q),land=w.scene.getObjectByName('Arcadia • procedural basalt / regolith');
const pos=land.geometry.attributes.position,idx=land.geometry.index.array;
const report={through:1000,stairs:[],steps:0,shoeCount:0,probes:0,bottomError:0,topError:0,leastThickness:1,sites:{},partialChecks:0,reverse:0};
function hit(nodes,x,y,z,d){
  const h=new T.Raycaster(v(x,y,z),v(0,d,0)).intersectObjects(nodes,false)[0];
  a.ok(h,'Ray missed at '+[x,y,z,d]);return h.point.y;
}
// Compare against the original terrain triangles, filtered by X/Z only.
function window(x,z,r){
  const indices=[];
  for(let i=0;i<idx.length;i+=3){
    const k=idx[i];if(Math.abs(pos.getX(k)-x)>r+5||Math.abs(pos.getZ(k)-z)>r+5)continue;
    indices.push(k,idx[i+1],idx[i+2]);
  }
  const geo=new T.BufferGeometry();geo.setAttribute('position',pos);geo.setIndex(indices);
  return new T.Mesh(geo,land.material);
}
function shoe(shoes,terrain,above,x,z,w,d,y){
  report.shoeCount++;
  for(const i of [-.498,0,.498])for(const j of [-.498,0,.498]){
    const X=x+w*i,Z=z+d*j;
    const bed=hit([terrain],X,1,Z,-1),bottom=hit(shoes,X,-1,Z,1),top=hit(shoes,X,1,Z,-1);
    const load=hit(above,X,bed-.01,Z,1);
    report.probes++;report.bottomError=Math.max(report.bottomError,Math.abs(bed-bottom));
    report.topError=Math.max(report.topError,Math.abs(top-y),Math.abs(top-load));
    report.leastThickness=Math.min(report.leastThickness,top-bottom);
    a.ok(Math.abs(bed-bottom)<1e-6&&Math.abs(top-load)<1e-6&&top>bottom,[x,z,X,Z,bed,bottom,top,y,load].join('/'));
  }
}
w.update(S.days[999],50,{quality:'film',phase:1});
for(const {type,id} of S.modules.filter(m=>'THLB'.includes(m.type))){
  const object=w.objects.get(id),{x,z}=layout[id],depth={T:6.965,H:5.685,L:5.685,B:6.75}[type];
  const shoes=object.getObjectByName(id+' • stair shoes');a.ok(shoes);
  const above=shoes.parent.children.filter(q=>q.isMesh),terrain=window(x,z+depth,.1+2);
  for(let i=0;i<3;i++){
    for(const u of [-.752,0,.752])shoe(shoes.children,terrain,above,x+u,z+depth+.2+i*.315,.155,.24,.247-i*.104);
    report.steps++;
  }
  terrain.geometry.dispose();report.stairs.push(id);
}
const tent=w.objects.get('T01'),mast=tent.getObjectByName('T01 • beacon shoe'),mastBox=new T.Box3().setFromObject(mast,true);
const axis=mastBox.getCenter(v()),ground=window(axis.x,axis.z,.5),beacon=tent.children.filter(o=>o.isMesh);
shoe(mast.children,ground,beacon,axis.x,axis.z,.05,.05,.075);
const stayClear=(Math.abs(axis.x+axis.z)-.091/2-.092/2)/Math.SQRT2-.035;
report.beacon={x:axis.x,z:axis.z,stayClear,soleExtent:mastBox.getSize(v()).toArray()};
a.ok(stayClear>.18);
for(const dx of [-.154,.154])for(const dz of [-.154,.154]){
  const X=axis.x+dx,Z=axis.z+dz;
  a.ok(Math.abs(hit([ground],X,1,Z,-1)-hit(mast.children,X,-1,Z,1))<1e-6);
}
ground.geometry.dispose();
for(const m of S.modules.filter(m=>m.sol>900)){
  const {x,z,radius}=layout[m.id],entry={sol:m.sol,x,z,radius,low:1,high:-1,highestClast:-1,clasts:0,minSpacing:Infinity};
  for(const q of S.modules)if(q.id!==m.id){
    const s=layout[q.id],gap=Math.hypot(x-s.x,z-s.z)-radius-s.radius;
    if(gap<entry.minSpacing){entry.minSpacing=gap;entry.closest=q.id}
  }
  for(let i=0;i<pos.count;i++)if(Math.hypot(pos.getX(i)-x,pos.getZ(i)-z)<radius+3.8){
    entry.low=Math.min(entry.low,pos.getY(i));entry.high=Math.max(entry.high,pos.getY(i));
  }
  const mx=new T.Matrix4();
  w.scene.traverseVisible(o=>{
    if(!o.isInstancedMesh||!(/Basalt fragments|Fragment fans/).test(o.name))return;
    for(let j=0;j<o.count;j++){
      o.getMatrixAt(j,mx);if(Math.hypot(mx.elements[12]-x,mx.elements[14]-z)>radius)continue;
      entry.clasts++;
      const p=o.geometry.attributes.position;
      for(let i=0;i<p.count;i++)entry.highestClast=Math.max(entry.highestClast,v().fromBufferAttribute(p,i).applyMatrix4(mx).y);
    }
  });
  a.ok(entry.high<.035&&entry.low>-.035&&entry.minSpacing>0,JSON.stringify(entry));
  report.sites[m.id]=entry;
}
const days=[900,903,904,915,916,923,924,940,941,954,955,967,968,987,988,1000];
for(const reverse of [false,true])for(const sol of reverse?days.toReversed():days){
  const d=S.days[sol-1];
  w.update(d,80,{quality:'film',phase:1});
  for(const m of S.modules){
    const object=w.objects.get(m.id);
    a.equal(object.visible,d.active.includes(m.id));
    if(m.sol>900)a.equal(object.visible,sol>=m.sol);
    reverse?report.reverse++:report.partialChecks++;
  }
}
a.equal(report.steps,72);a.equal(report.shoeCount,217);
w.dispose();console.log(JSON.stringify({result:'PASS',...report},null,2));
