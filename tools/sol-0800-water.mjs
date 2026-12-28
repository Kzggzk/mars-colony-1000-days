// Read the actual segment meshes at the exported prefix, both directions.
// Use an explicit additional cutoff when the signed prefix has been extended.
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld,layout,anchors}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const {viewMatrix}=await import(root+'/film/camera.js');
const S=JSON.parse(readFileSync(root+'/data/state.json')),through=Number(process.argv[3]||800);
a.ok(through>=800&&through<=S.days.length);
const w=createWorld(T,S),v=(...q)=>new T.Vector3(...q),I=w.objects.get('I06'),floor=w.scene.getObjectByName('Arcadia • procedural basalt / regolith');
const face=I.getObjectByName('I06 • distribution'),values=I.getObjectByName('I06 • water digits'),counts=I.getObjectByName('I06 • station counts');
const code=[63,6,91,79,102,109,125,7,127,111],station=anchors.I06;
const report={through,sols:0,checks:0,segments:0,vertices:0,eye:station.waterEye,at:station.waterGrid,sites:{},rows:[],rays:0,maxSupportError:0,minSegmentScreenHeight:100,clearSegments:0,projected:0,interiorProbes:0,sharedDiagonalMisses:0};
const cam=new T.PerspectiveCamera(),eye=v(...station.waterEye),target=v(...station.waterGrid);
viewMatrix(T,cam,{eye:station.waterEye,at:station.waterGrid,mm:34,focus:eye.distanceTo(target)},16/9);
const snap=sol=>{
  const day=S.days[sol-1],clock=atFrame(frameOf(sol,1));a.equal(clock.sol,sol);a.ok(sol<=through);
  w.update(day,clock.seconds,{quality:'film',phase:clock.phase,selected:'I06'});
  a.equal(I.visible,sol>=765);a.equal(w.objects.get('G10').visible,sol>=788);
  if(sol<765)a.equal(I.userData.waterDistribution,undefined);
  return day;
};
function read(node,n){
  const c=node.children[0].geometry.attributes.color;a.equal(c.count,24*n*7);
  const lit=i=>Math.max(c.getX(i),c.getY(i),c.getZ(i))>.25;
  let text='';
  for(let i=0;i<n;i++){
    let mask=0;
    for(let bit=0;bit<7;bit++){
      const j=(i*7+bit)*24;
      for(let k=0;k<24;k++)a.equal(lit(j+k),lit(j));
      if(lit(j))mask|=1<<bit;
      report.vertices+=24;report.segments++;
    }
    if(!mask)text+=' ';
    else{const digit=code.indexOf(mask);a.ok(digit>=0);text+=digit}
  }
  return text;
}
const days=Array.from({length:through-764},(_,i)=>765+i),prior=new Map();
for(const reverse of [false,true]){
  snap(764);snap(750);
  for(const sol of reverse?days.toReversed():days){
    const d=snap(sol),water=d.ledger.water;
    const text=read(values,20),count=read(counts,3),actual=[0,5,10,15].map(offset=>Number(text.slice(offset,offset+5))/10);
    const expected=[water.demand-water.recycled,water.produced,d.waterCapacity,water.shortfall].map(q=>Math.round(10*q)/10);
    a.deepEqual(actual,expected);
    const G=S.modules.filter(m=>m.type==='G'&&m.sol<=sol).length,J=S.modules.filter(m=>m.type==='I'&&m.sol<=sol).length;
    a.equal(count,String(G).padStart(2,' ')+J);
    const row={sol,G,I:J,net:actual[0],mine:actual[1],max:actual[2],shortfall:actual[3],waterOpen:water.open,waterClose:water.close};
    if(reverse)a.deepEqual(row,prior.get(sol));else{prior.set(sol,row);report.rows.push(row);report.sols++}
    report.checks++;
  }
}
snap(through);
const all=[];w.scene.traverseVisible(o=>{if(o.isMesh&&!o.isInstancedMesh&&!o.name.includes('sky'))all.push(o)});
for(const group of [values,counts]){
  const m=group.children[0],p=m.geometry.attributes.position;
  for(let i=0;i<p.count;i+=24){
    const box=new T.Box3();
    for(let j=0;j<24;j++)box.expandByPoint(v().fromBufferAttribute(p,i+j).applyMatrix4(m.matrixWorld));
    const q=box.getCenter(v());q.z=box.max.z;
    const point=q.clone().project(cam);
    a.ok(Math.abs(point.x)<1&&Math.abs(point.y)<1&&point.z<1);
    // A front quad is two triangles with their common edge across its
    // midpoint. Check the exact middle and four points strictly inside.
    const cast=p=>new T.Raycaster(eye,p.clone().sub(eye).normalize()).intersectObjects(all,false)[0];
    const centre=cast(q);report.projected++;
    if(centre?.object!==m){
      a.ok(centre&&centre.distance>q.distanceTo(eye),'unrelated object ahead of LED centre');
      report.sharedDiagonalMisses++;
    }
    for(const dx of [-.00046,.00046])for(const dy of [-.00031,.00031]){
      const h=cast(q.clone().add(v(dx,dy,0)));
      a.ok(h?.object===m,'blocked segment '+i+' '+group.name);report.interiorProbes++;
    }
    report.clearSegments++;
    if(i%(24*7)===0){
      const height=group===counts?.181:.297;
      const low=v(q.x,q.y-height,q.z).project(cam);
      report.minSegmentScreenHeight=Math.min(report.minSegmentScreenHeight,(point.y-low.y)*360);
    }
  }
}
const mesh=o=>o.children.filter(q=>q.isMesh),up=v(0,1,0),dn=v(0,-1,0);
function hit(nodes,origin,dir){
  const h=new T.Raycaster(origin,dir).intersectObjects(nodes,false)[0];a.ok(h,origin.toArray().join(','));
  report.rays++;return h.point;
}
function close(err){a.ok(Math.abs(err)<1e-6,String(err));report.maxSupportError=Math.max(Math.abs(err),report.maxSupportError)}
const fixed=mesh(face),well=mesh(I);
for(const sign of [-1,1]){
  const cx=target.x+sign*1.1395;
  for(const i of [-1,0,1])for(const j of [-1,0,1]){
    const x=cx+i*.19,z=target.z-.175+j*.144;
    const sole=hit(fixed,v(x,.20,z),up).y,deck=hit(well,v(x,.300,z),dn).y;
    close(sole-deck);close(deck-.249);
    const xx=cx+i*.052,zz=target.z-.148+j*.030;
    const supportTop=hit(fixed,v(xx,.552,zz),dn).y;
    const postBottom=hit(fixed,v(xx,.321,zz),up).y;
    close(postBottom-.349);close(supportTop-postBottom);
    const postTop=hit(fixed,v(xx,.58,zz),dn).y,boxBottom=hit(fixed,v(xx,.511,zz),up).y;
    close(postTop-boxBottom);close(postTop-.561);
  }
  const start=v(cx,.378,target.z-.55);
  const pipeEnd=hit(fixed,start,v(0,0,1)).z,pumpFace=hit(well,v(cx,.378,target.z-.317),v(0,0,-1)).z;
  close(pipeEnd-pumpFace);
}
for(const [id,width,depth]of [['I06',13.82,8.9],['G10',15.84,10.54]]){
  const {x,z,radius}=layout[id],p=floor.geometry.attributes.position;
  const site={x,z,width,depth,lowest:1,highest:-1,belowSlab:0,supportSamples:0,nearestGap:Infinity,highestRock:-Infinity,rockCount:0};
  const bases=mesh(w.objects.get(id));
  for(let i=0;i<p.count;i++){
    const X=p.getX(i),Z=p.getZ(i);
    if(Math.abs(X-x)>width/2||Math.abs(Z-z)>depth/2)continue;
    const y=p.getY(i),base=hit(bases,v(X,-.1,Z),up).y;
    close(base+.005);site.lowest=Math.min(site.lowest,y);site.highest=Math.max(site.highest,y);
    if(y>base)site.supportSamples++;else site.belowSlab++;
  }
  for(const m of S.modules.filter(q=>q.sol<=through&&q.id!==id)){
    const q=layout[m.id];site.nearestGap=Math.min(site.nearestGap,Math.hypot(q.x-x,q.z-z)-q.radius-radius);
  }
  const matrix=new T.Matrix4();
  w.scene.traverseVisible(o=>{
    if(!o.isInstancedMesh||!(/Basalt fragments|Fragment fans/).test(o.name))return;
    for(let i=0;i<o.count;i++){
      o.getMatrixAt(i,matrix);
      if(Math.abs(matrix.elements[12]-x)>width/2+.5||Math.abs(matrix.elements[14]-z)>depth/2+.5)continue;
      const a=o.geometry.attributes.position;let inside=false;
      for(let j=0;j<a.count;j++){
        const q=v().fromBufferAttribute(a,j).applyMatrix4(matrix);
        if(Math.abs(q.x-x)>width/2||Math.abs(q.z-z)>depth/2)continue;
        site.highestRock=Math.max(site.highestRock,q.y);inside=true;
      }
      if(inside)site.rockCount++;
    }
  });
  a.ok(site.highestRock<.249&&site.nearestGap>0&&site.supportSamples>0);
  report.sites[id]=site;
}
w.dispose();console.log(JSON.stringify({result:'PASS',...report},null,2));
