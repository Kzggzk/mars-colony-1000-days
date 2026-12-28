// Run from repository root with node tools/clearance.mjs .cache/clearance.json
// This test instantiates only ledger days 1–200. The 16-position bound uses
// the envelope of already manifest passengers in existing landing frames.
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
const root=resolve('.'),req=createRequire(root+'/package.json'),T=req('three');
const {createWorld,anchors,layout}=await import(root+'/scene/index.js');
const {atFrame,frameOf}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json')),w=createWorld(T,S);
const {scene,objects,crewObjects,vehicles}=w,scope=S.days.slice(0,200),B=objects.get('B01');
const stats={sols:0,lift:[],flight:{},gauge:[],evidence:{},contact:false};
const epsilon=1e-5;
function near(a,b){assert.ok(Math.abs(a-b)<epsilon,'geometry '+a+' != '+b)}
function bbox(obj){return new T.Box3().setFromObject(obj,true)}
const name=(node,text)=>{let g=node.getObjectByName(text);assert.ok(g,text);return g};
const meshes=g=>g.children.filter(o=>o.isMesh);
const identity=(m,pred)=>[...m.values()].filter(pred).map(g=>g.name).sort();
const v=(...a)=>new T.Vector3(...a);
const ray=(start,dir,nodes)=>new T.Raycaster(start,dir).intersectObjects(nodes,false)[0].point;
const sub=name(B,'B • underground pressure corridor'),car=name(B,'B • guide platform'),stop=name(B,'B • lower bearing');
const guide=name(B,'B • guide faces'),collar=name(B,'B • transfer collar'),outer=name(B,'B • removable upper enclosure');
for(const d of [...scope,...scope.slice().reverse()]){
  const cut=d.sol%2===1;
  w.update(d,d.sol/27,{phase:.955,section:true,selected:cut?'B01':'G01'});
  assert.deepEqual(identity(objects,g=>g.visible),d.active.slice().sort());
  assert.deepEqual(identity(crewObjects,g=>g.visible),S.crew.filter(c=>c.sol<=d.sol).map(c=>c.id).sort());
  assert.equal(d.population,identity(crewObjects,g=>g.visible).length);assert.ok(d.population<=d.beds);
  const e=S.events.find(e=>e.kind==='supply'&&e.start===d.sol);
  assert.deepEqual(identity(crewObjects,g=>g.userData.onBoard),e?d.arrivals.slice().sort():[]);
  const D=vehicles.get('D01');
  assert.equal(D.visible,!!e);assert.equal(D.userData.eventId,e?.id||null);
  assert.equal(sub.visible,d.sol>=151&&cut);
  assert.equal(outer.visible,!sub.visible);
  assert.equal(!!B.userData.shelter,d.sol>=151);
  for(const id of ['I01','I02']){
    const g=objects.get(id),val=g.userData.waterGauge;
    if(!g.visible){assert.equal(val,undefined);continue}
    const {close,cap}=d.ledger.water;
    near(val.kg,close);near(val.capacity,cap);
    near(name(g,'I • colony water reserve').scale.y,close/cap);
    if(id==='I02'&&stats.sols<200&&[163,164,170,177,200].includes(d.sol))stats.gauge.push([d.sol,close,cap,val.fraction]);
  }
  stats.sols++;
}
let lastY=1e3,lastX=-1e3;
const swept=new T.Box3();
for(let f=frameOf(151);f<frameOf(177);f++){
  const {sol,seconds,phase}=atFrame(f);
  w.update(S.days[sol-1],seconds,{phase,section:true,selected:'B01'});
  const cb=bbox(car),gb=bbox(guide),sb=bbox(stop),ab=bbox(collar);
  swept.union(cb);
  const face=ray(v(B.position.x-.229,-5.91,B.position.z+.63),v(1,0,0),meshes(sub));
  const floorGap=cb.min.y-sb.max.y,shoeGap=cb.min.z-gb.max.z,matingGap=face.x-ab.max.x;
  assert.ok(floorGap>=-epsilon&&shoeGap>=-epsilon&&matingGap>=-epsilon);
  near(shoeGap,0);
  assert.ok(cb.min.y<=lastY+epsilon&&ab.max.x>=lastX-epsilon);
  lastY=cb.min.y;lastX=ab.max.x;
  if(sol>151||phase>.561)near(floorGap,0);
  if(sol>151||phase>=.809)near(matingGap,0);
  const pose=B.userData.shelter;
  if(pose.contact&&stats.contact===false)stats.contact=f;
  if(pose.ready&&!stats.ready)stats.ready=f;
  stats.lift.push({f,sol,phase,carBottom:cb.min.y,platen:sb.max.y,floorGap,shoeGap,guideFront:gb.max.z-B.position.z-.63,collar:ab.max.x-B.position.x,seat:face.x-B.position.x,matingGap,contact:pose.contact,ready:pose.ready});
}
// A complete continuous swept bounding volume is stronger than isolated
// frame tests. Shrink by 0.01 mm to allow the intended platen and shoe contact.
const carBound=swept.clone().expandByScalar(-.00001),triangle=new T.Triangle();
let sweptTests=0;
for(const mesh of [...meshes(sub),...meshes(guide),...meshes(stop),...meshes(collar)]){
  const geo=mesh.geometry,p=geo.attributes.position,idx=geo.index;
  for(let j=0;j<idx.count;j+=3){
    triangle.a.fromBufferAttribute(p,idx.getX(j)).applyMatrix4(mesh.matrixWorld);
    triangle.b.fromBufferAttribute(p,idx.getX(j+1)).applyMatrix4(mesh.matrixWorld);
    triangle.c.fromBufferAttribute(p,idx.getX(j+2)).applyMatrix4(mesh.matrixWorld);
    assert.ok(!carBound.intersectsTriangle(triangle),'lift envelope overlaps '+JSON.stringify(triangle));
    sweptTests++;
  }
}
stats.swept={sweptTests,swept};
for(const f of [815,731,752,765,743,727,772,761,720,815]){
  const {sol,seconds,phase}=atFrame(f);
  w.update(S.days[sol-1],seconds,{phase,section:true,selected:'B01'});
  const pose=stats.lift.find(p=>p.f===f);near(bbox(car).min.y,pose.carBottom);
  near(bbox(collar).max.x-B.position.x,pose.collar);
  assert.equal(B.userData.shelter.ready,pose.ready);
}
w.update(S.days[149],1,{phase:1,section:true,selected:'B01'});assert.ok(!B.visible&&!sub.visible&&!B.userData.shelter);
const ship=vehicles.get('D01'),body=name(ship,'D • sprung cabin'),cover=name(ship,'D • pressure shell');
const shell=meshes(cover),deck=meshes(body),glass=shell.find(g=>g.material.roughness===.19),win=glass.geometry.attributes.position;
let minWindowRadius=Infinity,maxWindowRadius=0;
for(let i=0;i<win.count;i++){const r=Math.hypot(win.getX(i),win.getZ(i));minWindowRadius=Math.min(r,minWindowRadius);maxWindowRadius=Math.max(r,maxWindowRadius)}
assert.ok(minWindowRadius>2.44);
const localBox=new T.Box3(),bodyBox=new T.Box3(),headBox=new T.Box3();
for(const sol of [88,177]){
  const day=S.days[sol-1],result={passengers:day.arrivals,beds:day.beds,population:day.population,pairs:0,headMax:-1e4,headMin:1e4,ceilingMin:1e4,roofGap:1e4,soleGap:0};
  for(let f=frameOf(sol);f<=frameOf(sol,1);f++){
    const {seconds,phase}=atFrame(f);
    w.update(day,seconds,{phase,section:false,selected:'D01'});
    const centre=body.getWorldPosition(v()),seen=new Set();
    for(const id of day.arrivals){
      const g=crewObjects.get(id),box=bbox(g);
      const sole=ray(v(g.position.x,g.position.y+.17,g.position.z),v(0,-1,0),deck);
      const roof=ray(v(g.position.x,g.position.y+.95,g.position.z),v(0,1,0),shell);
      const gap=roof.y-box.max.y,shoe=box.min.y-sole.y;
      const head=box.max.y-centre.y;
      assert.ok(gap>.39,sol+' '+f+' '+id+' roof '+gap);
      near(shoe,0);seen.add(g.position.x+' '+g.position.z);
      result.headMax=Math.max(head,result.headMax);result.headMin=Math.min(head,result.headMin);
      result.soleGap=Math.max(Math.abs(shoe),result.soleGap);
      result.ceilingMin=Math.min(roof.y-centre.y,result.ceilingMin);
      result.roofGap=Math.min(gap,result.roofGap);result.pairs++;
      const local=v(-g.position.x,-sole.y,-g.position.z);
      localBox.union(box.clone().translate(local));
      for(const part of g.children)(part===g.children[1]?headBox:bodyBox).union(bbox(part).translate(local));
    }
    assert.equal(seen.size,day.arrivals.length);
    assert.equal(ship.userData.people,day.arrivals.length);assert.equal(ship.userData.food,day.ledger.food.delivered);
  }
  stats.flight[sol]=result;
}
// Read the 16 actual deck mounts via downward rays, independent of station
// definitions. Test a conservative union of measured passenger bounds on each.
// Each head probe must hit the nose underside, not a fake window floor.
const centre=body.getWorldPosition(v()),sample=new T.Box3(),stations=[];
for(let i=0;i<16;i++){
  const x=(i%4-1.5)*.978,z=(Math.floor(i/4)-1.5)*.978;
  const p=centre.clone().add(v(x,5,z));
  const support=ray(p,v(0,-1,0),deck),roof=ray(p,v(0,1,0),shell);
  near(support.y-centre.y,4.731);near(roof.y-centre.y,7.0095);
  const ob=localBox.clone().translate(support);
  for(const prev of stations)assert.equal(prev.box.intersectsBox(ob),false,'passenger envelopes intersect '+prev.i+' '+i);
  const headGap=roof.y-ob.max.y;assert.ok(headGap>.39);
  const bound=bodyBox.clone().translate(support);
  bound.min.y+=.0001;
  stations.push({i,x,z,headGap,box:ob,bound,head:headBox.clone().translate(support)});sample.union(ob);
}
let triangleTests=0;
const tri=new T.Triangle();
for(const mesh of [...shell,...deck]){
  const geo=mesh.geometry,p=geo.attributes.position,idx=geo.index;
  for(let j=0;j<idx.count;j+=3){
    tri.a.fromBufferAttribute(p,idx.getX(j)).applyMatrix4(mesh.matrixWorld);
    tri.b.fromBufferAttribute(p,idx.getX(j+1)).applyMatrix4(mesh.matrixWorld);
    tri.c.fromBufferAttribute(p,idx.getX(j+2)).applyMatrix4(mesh.matrixWorld);
    for(const station of stations){
      for(const key of ['bound','head']){
        triangleTests++;
        assert.ok(!station[key].intersectsTriangle(tri),'triangle overlap at '+station.i+' '+key+' '+JSON.stringify(tri));
      }
    }
  }
}
stats.evidence={minWindowRadius,maxWindowRadius,stationCount:stations.length,stationPitch:.978,passengerBound:localBox,bodyBox,headBox,triangleTests,headGap:Math.min(...stations.map(o=>o.headGap))};
w.dispose();
writeFileSync(process.argv[2] || '.cache/clearance.json',JSON.stringify(stats,null,2));
console.log(JSON.stringify({...stats,lift:stats.lift.filter(v=>[720,749,751,756,765,815].includes(v.f))},null,2));
