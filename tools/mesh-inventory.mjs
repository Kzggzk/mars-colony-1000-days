// Read-only world inventory. Run: node /path/to/mesh-inventory.mjs . 750 > inventory.json
// Only the existing state and the scene factory are loaded. No engine or film code.
import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';
import {readFileSync,readdirSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const root=resolve(process.argv[2]||'.'),read=p=>readFileSync(resolve(root,p));
const raw=read('data/state.json'),source=JSON.parse(raw),end=Number(process.argv[3]||source.days.length);
assert.ok(Number.isInteger(end)&&end>=1&&end<=source.days.length,'An already exported prefix is required');
const state={...source,days:source.days.slice(0,end),modules:source.modules.filter(m=>m.sol<=end),
  crew:source.crew.filter(p=>p.sol<=end),events:source.events.filter(e=>e.start<=end)};
const hash=x=>createHash('sha256').update(x).digest('hex');
const sceneFiles=readdirSync(resolve(root,'scene')).filter(f=>f.endsWith('.js')).sort();
const sources=Object.fromEntries(['data/state.json',...sceneFiles.map(f=>'scene/'+f)].map(p=>[p,hash(read(p))]));
const T=createRequire(resolve(root,'scene/index.js'))('three');
const {createWorld}=await import(pathToFileURL(resolve(root,'scene/index.js')).href);
const days=[...new Set([1,100,250,500,750,1000,end].filter(n=>n<=end))].sort((a,b)=>a-b);
const world=createWorld(T,state),options={quality:'film',phase:1,section:false},seconds=2;
const geometries=new Map(),refs=new Map(),vertices=new Map(),faceIds=new Map();
const number=(m,k)=>{let n=m.get(k);if(n===undefined){n=m.size+1;m.set(k,n)}return n};
// Float32 positions, fixed local coordinates. 1 µm welding is used only for
// connectivity and a separate face-level count. Content hashes are byte-exact.
const quantum=1e-6;
function analyse(p,index,start,n){
  const count=n/3;
  const parent=new Int32Array(count).fill(-1),edges=new Map(),localIDs=[],weld=new Uint32Array(p.count);
  const q=x=>Math.round(x/quantum),xyz=(i)=>[q(p.getX(i)),q(p.getY(i)),q(p.getZ(i))];
  function point(i){
    if(!weld[i])weld[i]=number(vertices,xyz(i).join(','));
    return weld[i];
  }
  function find(i){while(i!==parent[i]){parent[i]=parent[parent[i]];i=parent[i]}return i}
  let islands=0,degenerate=0;
  function edge(u,v,i){
    assert.ok(v<16777216,'Vertex key range');
    const key=u*16777216+v,j=edges.get(key);
    if(j===undefined){edges.set(key,i);return}
    const a=find(i),b=find(j);if(a!==b){parent[a]=b;islands--}
  }
  for(let i=0,j=start;i<count;i++,j+=3){
    const a=index?index.getX(j):j,b=index?index.getX(j+1):j+1,c=index?index.getX(j+2):j+2;
    let u=point(a),v=point(b),w=point(c);
    if(u===v||u===w||v===w){degenerate++;continue}
    const ax=q(p.getX(a)),ay=q(p.getY(a)),az=q(p.getZ(a));
    const dx=q(p.getX(b))-ax,dy=q(p.getY(b))-ay,dz=q(p.getZ(b))-az;
    const ex=q(p.getX(c))-ax,ey=q(p.getY(c))-ay,ez=q(p.getZ(c))-az;
    if(dy*ez===dz*ey&&dz*ex===dx*ez&&dx*ey===dy*ex){degenerate++;continue}
    if(u>v)[u,v]=[v,u];if(v>w)[v,w]=[w,v];if(u>v)[u,v]=[v,u];
    localIDs.push(number(faceIds,u+','+v+','+w));
    parent[i]=i;islands++;edge(u,v,i);edge(v,w,i);edge(u,w,i);
  }
  assert.equal(localIDs.length+degenerate,count);assert.ok(islands>=0);
  return {triangles:count,degenerate,islands,ids:Uint32Array.from(localIDs)};
}
function geometry(g){
  const p=g.attributes.position,idx=g.index,draw=g.drawRange;
  assert.ok(p&&p.itemSize===3&&!p.normalized&&!p.isInterleavedBufferAttribute&&!idx?.isInterleavedBufferAttribute);
  assert.ok(!g.morphAttributes.position?.length,'Morph geometry requires an explicit policy');
  const start=draw.start,count=Math.max(0,Math.min(draw.count,(idx?.count??p.count)-start));
  assert.equal(count%3,0,'Full triangles only');
  const h=createHash('sha256');
  h.update(JSON.stringify([p.array.constructor.name,p.count,idx?.array.constructor.name??null,idx?.count??null,start,count]));
  h.update(p.array);if(idx)h.update(idx.array);
  const digest=h.digest('hex');
  if(!geometries.has(digest))geometries.set(digest,{id:geometries.size+1,digest,vertices:p.count,...analyse(p,idx,start,count)});
  return geometries.get(digest);
}
function classify(o){
  let parent=o;
  while(parent.parent&&parent.parent!==world.scene)parent=parent.parent;
  const module=parent.userData.moduleId,crew=parent.userData.crewId;
  if(crew)return {kind:'crew',owner:crew,part:crew};
  if(module){
    let branch=o;
    while(branch.parent&&branch.parent!==parent)branch=branch.parent;
    let kind='module';
    if(o.isPoints)kind='effect';
    else if(branch.name===module+' • umbilical')kind='service';
    else if(branch===world.vehicles.get(module))kind='vehicle';
    else if(branch.name&&!/^B • removable upper enclosure|^B • underground pressure corridor|^H • berth section/.test(branch.name))kind='equipment';
    return {kind,owner:module,part:kind==='module'?module:(module+'/'+(branch.name||'particles'))};
  }
  const name=o.name;
  if(name==='Arcadia • procedural basalt / regolith')return {kind:'terrain',owner:'terrain',part:name};
  if(/^Basalt fragments|^Fragment fans/.test(name))return {kind:'decoration',owner:'rocks',part:name};
  if(/^Ambient contact/.test(name))return {kind:'contact',owner:'contact',part:name};
  if(/sky|windblown|grains/i.test(name))return {kind:'effect',owner:'atmosphere',part:name};
  throw Error('Classify visible geometry before counting: '+name);
}
function path(o){
  const ids=[];for(;o&&o.parent;o=o.parent)ids.unshift(o.parent.children.indexOf(o));return ids.join('.');
}
const up=new T.Matrix4();
function records(sol){
  const day=state.days[sol-1];assert.equal(day.sol,sol);
  world.update(day,seconds,options);
  const active=[...world.objects].filter(([,o])=>o.visible).map(([id])=>id);
  assert.deepEqual(active.sort(),[...day.active].sort());
  assert.equal([...world.crewObjects.values()].filter(o=>o.visible).length,day.population);
  const list=[],points=[];
  world.scene.traverseVisible(o=>{
    if(!o.geometry)return;
    assert.ok(!o.isSkinnedMesh&&!o.isBatchedMesh&&!Array.isArray(o.material),'Unsupported material group or dynamic skin');
    if(!o.material.visible)return;
    if(o.isPoints){points.push({...classify(o),path:path(o),count:o.geometry.attributes.position.count});return}
    assert.ok(o.isMesh,'Only Mesh, InstancedMesh and Points are currently used');
    const g=o.geometry,mult=o.isInstancedMesh?o.count:g.isInstancedBufferGeometry?g.instanceCount:1;
    assert.ok(Number.isSafeInteger(mult)&&mult>=0);
    if(!mult) return;
    const determinant=Math.abs(o.matrixWorld.determinant());
    assert.ok(determinant>1e-15,'Zero-scale world object '+path(o));
    if(o.isInstancedMesh)for(let i=0;i<mult;i++){
      o.getMatrixAt(i,up);assert.ok(Math.abs(up.determinant())>1e-15,'Zero-scale instance '+path(o)+' #'+i);
    }
    const shape=geometry(g);
    if(shape.triangles)list.push({...classify(o),path:path(o),ref:number(refs,g),shape,mult,instanced:!!(o.isInstancedMesh||g.isInstancedBufferGeometry)});
  });
  assert.equal(new Set(list.filter(r=>r.kind==='crew').map(r=>r.owner)).size,day.population);
  assert.deepEqual([...new Set(list.filter(r=>active.includes(r.owner)).map(r=>r.owner))].sort(),active);
  return {list,points};
}
let seen,epoch=0;
function totals(rows){
  const known=new Set(),content=new Set();
  const result={meshNodes:rows.length,instancedNodes:0,gpuInstances:0,placements:0,
    geometryObjects:0,geometryContents:0,geometryObjectTriangles:0,dedupTriangles:0,
    uniqueLocalFaces:0,contentDegenerates:0,contentIslands:0,
    sharedObjectCopies:0,sharedObjectExtraTriangles:0,rebuiltExtraTriangles:0,
    instancedExtraTriangles:0,expandedTriangles:0,expandedDegenerates:0,expandedIslands:0};
  epoch++;
  for(const r of rows){
    const {shape:s,mult,ref}=r;
    if(r.instanced){result.instancedNodes++;result.gpuInstances+=mult}
    result.placements+=mult;
    result.expandedTriangles+=s.triangles*mult;
    result.expandedIslands+=s.islands*mult;
    result.expandedDegenerates+=s.degenerate*mult;
    result.instancedExtraTriangles+=s.triangles*(mult-1);
    if(known.has(ref)){result.sharedObjectCopies++;result.sharedObjectExtraTriangles+=s.triangles;continue}
    known.add(ref);result.geometryObjectTriangles+=s.triangles;
    if(content.has(s.id)){result.rebuiltExtraTriangles+=s.triangles;continue}
    content.add(s.id);result.dedupTriangles+=s.triangles;
    result.contentDegenerates+=s.degenerate;result.contentIslands+=s.islands;
    for(const id of s.ids)if(seen[id]!==epoch){seen[id]=epoch;result.uniqueLocalFaces++}
  }
  result.geometryObjects=known.size;result.geometryContents=content.size;
  assert.equal(result.geometryObjects+result.sharedObjectCopies,result.meshNodes);
  assert.equal(result.placements,result.meshNodes-result.instancedNodes+result.gpuInstances);
  assert.equal(result.dedupTriangles+result.sharedObjectExtraTriangles+result.rebuiltExtraTriangles+result.instancedExtraTriangles,result.expandedTriangles);
  assert.ok(result.uniqueLocalFaces+result.contentDegenerates<=result.dedupTriangles);
  return result;
}
function grouped(rows,key){
  const sets=new Map();
  for(const r of rows){const id=r[key];if(!sets.has(id))sets.set(id,[]);sets.get(id).push(r)}
  const obj=Object.fromEntries([...sets].sort(([a],[b])=>a.localeCompare(b,'en')).map(([k,v])=>[k,totals(v)]));
  assert.equal(Object.values(obj).reduce((sum,r)=>sum+r.expandedTriangles,0),rows.reduce((sum,q)=>sum+q.shape.triangles*q.mult,0));
  return obj;
}
const activeKinds=['module','crew','equipment','service','vehicle'];
function compact(data){
  return data.list.map(r=>[r.path,r.kind,r.owner,r.part,r.ref,r.shape.id,r.mult,r.instanced?1:0]);
}
const samples={},summary=[];
for(const sol of days){
  const data=records(sol),rows=data.list;
  seen=new Uint32Array(faceIds.size+1);
  const all=totals(rows),built=totals(rows.filter(r=>activeKinds.includes(r.kind)));
  const byKind=grouped(rows,'kind'),byOwner=grouped(rows,'owner');
  const equipment=rows.filter(r=>['equipment','vehicle','service'].includes(r.kind));
  const modules=state.days[sol-1].active.length,people=state.days[sol-1].population;
  summary.push({sol,modules,people,all,built});
  samples[sol]={byKind,byOwner,byEquipment:grouped(equipment,'part'),points:data.points,nodes:compact(data)};
}
for(const sol of [...days].reverse()){
  const again=records(sol);
  assert.deepEqual(compact(again),samples[sol].nodes,'Reverse seek '+sol);
  assert.deepEqual(again.points,samples[sol].points);
}
const geometryTable=[...geometries.values()].map(({ids,...rest})=>rest);
world.dispose();
for(const [p,digest] of Object.entries(sources))assert.equal(hash(read(p)),digest,'Source changed during inventory '+p);
const definitions={
  sample:'同一外观场景。quality=film，phase=1，seconds=2 固定锁扣已归位。无剖切、无高亮。按场景树祖先、节点和材质的 visible 及有效实例数筛选，检查非零变换。仅调用已导出的状态，不调用仿真和摄影机。',
  scope:'场景活跃几何量。未计相机视锥、遮挡、投影面积、像素、阴影或反射多次绘制，未扣着色器丢弃的片元。点粒子单列，不折算为三角形。',
  groups:'byKind 互斥。module 为设施主体及合批未署名附件，equipment 为模块下一级有独立名称的装配组，明确的建筑壳体仍归主体。service 为脐带和维护带，vehicle 为亮相的运载器，crew 为每名乘员。terrain 为地表，decoration 为细石与岩块，contact 为局部接地阴影，effect 为天空、风尘等。built 仅合并 '+activeKinds.join('、')+'。',
  ownership:'byOwner 按场景归属归并。每座设施包含其下的设备与线路，人物独立。byEquipment 按上一级装配组单列，已计入设施。不得再次累加。各组的唯一数在组内独立去重。',
  counts:'meshNodes 为有效网格节点数。placements 为 GPU 实例展开后的放置次数。geometryObjects 按 Three.js BufferGeometry 对象引用去重。geometryContents 按局部位置、索引数组的字节和类型、有效绘制范围的 SHA-256 去重，忽略材质、颜色、法线和父变换。顶点顺序或本地坐标不同会保留为不同内容。',
  triangles:'dedupTriangles 为每份唯一局部几何内容计一次的三角形槽数。加 rebuiltExtraTriangles（不同对象重建相同内容）、sharedObjectExtraTriangles（同一对象多节点复用）、instancedExtraTriangles（实例展开增量）恰等于 expandedTriangles，即全部有效网格按实例展开的三角形槽总数。包含退化槽，另列 contentDegenerates 和 expandedDegenerates。',
  localFaces:'uniqueLocalFaces 是更严格的局部三角面计数。顶点按每轴 1 微米取整，剔除重顶点和共线三角形，再以三个无序顶点坐标跨网格去重。忽略局部坐标系的世界位置，可能合并不同装配中使用同一局部坐标的三角面。不同剖分方式的同一平面仍会分别计数。',
  islands:'在每一份网格内部用同样的 1 微米焊接规则，去掉退化三角形，以共享完整边的面为邻接，统计连通块。contentIslands 每种局部内容计一次，expandedIslands 按放置数展开。跨网格材质接缝可能拆开同一件，焊合边可能合并数件。此数不能作为制造零件数量。',
  table:'nodes 按 nodeFields 排列。path 是从场景根开始的逐层 children 下标。ref 为本次执行内几何对象编号，geometryId 对应 geometryTable 的 id。geometryTable 是所有抽样日出现内容的并集，单日在 summary 中分别统计。'
};
console.log(JSON.stringify({result:'PASS',end,days,three:T.REVISION,reverseMatched:true,definitions,summary,samples,
  nodeFields:['path','kind','owner','part','ref','geometryId','placements','instanced'],geometryTable,sources}));
