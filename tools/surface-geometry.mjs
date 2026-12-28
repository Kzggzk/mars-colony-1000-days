/** Rebuild the recorded world in a separate process; check raw buffer hashes and matrices.
 * Produce quantized local face, component, and view-volume lookup tables for the PNG reader.
 * node --max-old-space-size=4096 tools/surface-geometry.mjs . OUT [--rays]
 */
import {strict as assert} from 'node:assert';
import {readFileSync,writeFileSync,existsSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {gzipSync} from 'node:zlib';
import {endianness} from 'node:os';
const [rootArg,outArg,task]=process.argv.slice(2);
assert.ok(rootArg&&outArg&&(!task||task==='--rays'),'Specify project root, measurement folder and optionally --rays');
const root=resolve(rootArg),out=resolve(outArg),rays=task==='--rays';
const src=k=>resolve(root,k),read=k=>readFileSync(resolve(out,k)),get=k=>JSON.parse(read(k));
const mod=k=>import(pathToFileURL(src(k))),sha=x=>createHash('sha256').update(x).digest('hex');
const file=(k,b)=>{writeFileSync(resolve(out,k),b);assert.equal(sha(read(k)),sha(b));return sha(b)};
const store=(k,v)=>file(k,JSON.stringify(v)+'\n');
const query=rays?get('surface-probes.json'):null,run=get('surface-index.json');
assert.equal(run.schema,'surface-depth-v2');assert.equal(endianness(),'LE');
for(const [name,digest] of Object.entries(run.hashes))assert.equal(sha(readFileSync(src(name))),digest,name);
const T=createRequire(src('package.json'))('three'),v=(...p)=>new T.Vector3(...p);
const {createWorld}=await mod('scene/index.js'),{viewMatrix}=await mod('film/camera.js');
const state=JSON.parse(readFileSync(src('data/state.json'))),world=createWorld(T,state);
const cameras=[],all=new Map(),vertexKeys=new Map(),faces=new Map(),buffers=[];
const id=(dict,key)=>{if(!dict.has(key))dict.set(key,dict.size+1);return dict.get(key)};
const path=o=>{const q=[];for(;o&&o.parent;o=o.parent)q.unshift(o.parent.children.indexOf(o));return q.join('.')};
const same=(a,b,tol=1e-10)=>a.length===b.length&&a.every((x,i)=>Math.abs(x-b[i])<=tol);
const Q=1e-6,quant=x=>Math.round(x/Q);
let base=0;
function content(g,start,size){
 const p=g.attributes.position,idx=g.index;
 assert.ok(!p.isInterleavedBufferAttribute&&p.itemSize===3&&!p.normalized&&!idx?.isInterleavedBufferAttribute);
 const digest=createHash('sha256').update(JSON.stringify([p.array.constructor.name,p.count,idx?.array.constructor.name??null,idx?.count??null,start,size*3])).update(p.array);
 if(idx)digest.update(idx.array);
 const key=digest.digest('hex');
 if(all.has(key))return all.get(key);
 // Slot lookup is 1-based. A zero face and component code marks a degenerate at this tolerance.
 const welded=new Uint32Array(p.count),co=new Float64Array(p.count*3);
 for(let i=0;i<p.count;i++){
   const x=quant(p.getX(i)),y=quant(p.getY(i)),z=quant(p.getZ(i));
   co[3*i]=x;co[3*i+1]=y;co[3*i+2]=z;
   welded[i]=id(vertexKeys,x+','+y+','+z);
 }
 const edgeMap=new Map(),parent=new Int32Array(size).fill(-1),lookup=new Uint32Array(2*size);
 const find=i=>{while(parent[i]!==i){parent[i]=parent[parent[i]];i=parent[i]}return i};
 function join(a,b,i){
   assert.ok(b<16777216);
   const k=a*16777216+b,prior=edgeMap.get(k);
   if(prior===undefined){edgeMap.set(k,i);return}
   const x=find(prior),y=find(i);if(x!==y)parent[y]=x;
 }
 let degen=0;
 for(let i=0,j=start;i<size;i++,j+=3){
   const a=idx?idx.getX(j):j,b=idx?idx.getX(j+1):j+1,c=idx?idx.getX(j+2):j+2;
   let u=welded[a],w=welded[b],z=welded[c];
   const abx=co[3*b]-co[3*a],aby=co[3*b+1]-co[3*a+1],abz=co[3*b+2]-co[3*a+2];
   const acx=co[3*c]-co[3*a],acy=co[3*c+1]-co[3*a+1],acz=co[3*c+2]-co[3*a+2];
   if(u===w||w===z||u===z||(aby*acz===abz*acy&&abz*acx===abx*acz&&abx*acy===aby*acx)){degen++;continue}
   if(u>w)[u,w]=[w,u];if(w>z)[w,z]=[z,w];if(u>w)[u,w]=[w,u];
   lookup[i]=id(faces,u+','+w+','+z);parent[i]=i;
   join(u,w,i);join(u,z,i);join(w,z,i);
 }
 const components=new Map();
 for(let i=0;i<size;i++)if(parent[i]>=0)lookup[i+size]=id(components,find(i));
 const entry={digest:key,id:all.size+1,size,base,components:components.size,degenerate:degen,vertices:p.count};
 buffers.push(Buffer.from(lookup.buffer));all.set(key,entry);base+=size*2;return entry;
}
// Homogeneous clipping, all six WebGL planes. Test individual triangles, not node spheres.
// 0 outside, 1 contained, 2 intersects. Tangencies and slivers are retained as candidates.
function cut(xs,a,b,c){
 let polygon=[xs.slice(a,a+4),xs.slice(b,b+4),xs.slice(c,c+4)];
 for(let k=0;k<6;k++){
   if(!polygon.length)return 0;
   const j=k>>1,sign=k%2===0?1:-1;
   const out=[];let p=polygon.at(-1),d=p[3]+sign*p[j];
   for(const q of polygon){
     const e=q[3]+sign*q[j];
     if((e<0)!==(d<0)){
       const t=d/(d-e);out.push([p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]),p[2]+t*(q[2]-p[2]),p[3]+t*(q[3]-p[3])]);
     }
     if(e>=0)out.push(q);
     p=q;d=e;
   }
   polygon=out;
 }
 return polygon.length?2:0;
}
function frustum(cam,row,o,target){
 const view=cam.matrixWorldInverse.clone(),sky=o.name==='Dust-scattering sky';
 if(sky)view.setPosition(0,0,0);
 const group=new T.Matrix4().multiplyMatrices(cam.projectionMatrix,view);
 if(!sky)group.multiply(o.matrixWorld);
 const placement=new T.Matrix4(),proj=new T.Matrix4(),attr=o.geometry.attributes.position,index=o.geometry.index;
 const coord=new Float64Array(attr.count*4),bits=new Uint8Array(attr.count);
 for(let k=0;k<row.instances;k++){
   if(o.isInstancedMesh){o.getMatrixAt(k,placement);proj.multiplyMatrices(group,placement)}
   else proj.copy(group);
   const p=proj.elements;
   for(let j=0,t=0;j<attr.count;j++,t+=4){
     const u=attr.getX(j),v=attr.getY(j),s=attr.getZ(j);
     const x=p[0]*u+p[4]*v+p[8]*s+p[12],y=p[1]*u+p[5]*v+p[9]*s+p[13];
     const w=p[3]*u+p[7]*v+p[11]*s+p[15],z=sky?w:p[2]*u+p[6]*v+p[10]*s+p[14];
     coord[t]=x;coord[t+1]=y;coord[t+2]=z;coord[t+3]=w;
     bits[j]=(x< -w?1:0)|(x>w?2:0)|(y< -w?4:0)|(y>w?8:0)|(z< -w?16:0)|(z>w?32:0);
   }
   const start=row.base+k*row.size;
   for(let i=0,j=row.firstFace*3;i<row.size;i++,j+=3){
     const a=index?index.getX(j):j,b=index?index.getX(j+1):j+1,c=index?index.getX(j+2):j+2;
     if(bits[a]&bits[b]&bits[c])continue;
     target[start+i]=!(bits[a]|bits[b]|bits[c])?1:cut(coord,4*a,4*b,4*c);
   }
 }
}
function classify(o,row){
 let root=o;
 while(root.parent&&root.parent!==world.scene)root=root.parent;
 const m=root.userData.moduleId,crew=root.userData.crewId;
 if(crew){assert.equal(row.owner,crew);return {kind:'crew',subject:crew,assembly:''}}
 if(m){
   let branch=o;while(branch.parent&&branch.parent!==root)branch=branch.parent;
   const name=branch.name;
   const kind=name===m+' • umbilical'?'service':branch===world.vehicles.get(m)?'vehicle':
     name&&!/^B • removable upper enclosure|^B • underground pressure corridor|^H • berth section/.test(name)?'equipment':'module';
   if(kind==='service')assert.equal(row.owner,'');
   else if(kind!=='vehicle')assert.equal(row.owner,m);
   else assert.match(row.owner,/^E\d+-(SHIP|CART)$/);
   return {kind,subject:m,assembly:kind==='equipment'?m+'/'+name:'',assemblyPath:kind==='equipment'?path(branch):''};
 }
 assert.equal(row.owner,'');
 const kind=/^Ambient contact/.test(o.name)?'contact':/^Arcadia/.test(o.name)?'terrain':
   /^(Basalt fragments|Fragment fans)/.test(o.name)?'rocks':/sky|windblown|grains/i.test(o.name)?'atmosphere':'';
 assert.ok(kind,'Unclassified node '+o.name);
 return {kind,subject:kind,assembly:''};
}
// At a disagreement retain the competing original triangles. Report distances
// to the nearest projected edge and ideal depth codes, without relabelling a pixel.
function faceWitness(cam,rows,sample,slot,bits){
 const {x,y}=sample,member=rows.find(q=>q.row.base<=slot&&q.row.base+q.row.size*q.row.instances>slot);
 const {object:o,row}=member,geom=o.geometry;
 const map=o.matrixWorld.clone();
 const face=row.firstFace+(slot-row.base)%row.size,inst=Math.floor((slot-row.base)/row.size);
 if(o.isInstancedMesh){const placement=new T.Matrix4();o.getMatrixAt(inst,placement);map.multiply(placement)}
 const points=[0,1,2].map(i=>v().fromBufferAttribute(geom.attributes.position,geom.index?geom.index.getX(3*face+i):3*face+i).applyMatrix4(map));
 const tri=points.map(p=>{const q=p.clone().project(cam);return [(q.x+1)*.5*run.width,(1-q.y)*.5*run.height,(q.z+1)*.5]});
 const edge=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
 const area=edge(...tri),bary=[],signedPx=[];
 for(let k=0;k<3;k++){
   const A=tri[(k+1)%3],B=tri[(k+2)%3],det=edge(A,B,[x+.5,y+.5]);
   bary.push(det/area);signedPx.push(Math.sign(area)*det/Math.hypot(A[0]-B[0],A[1]-B[1]));
 }
 const depth=bary.reduce((s,p,i)=>s+p*tri[i][2],0);
 return {slot,face,owner:row.owner,path:row.path,inside:bary.every(t=>t>=0),triangle:tri,
   barycentric:bary,minSignedEdgePixels:Math.min(...signedPx),idealWindowDepth:depth,
   idealDepthCode:Math.round(depth*(2**bits-1))};
}
function rayBatch(cam,rows,queries,bits){
 const ray=new T.Raycaster(),aim=cam.getWorldDirection(v()),scratch=v();
 const objects=rows.filter(k=>!k.row.exclude&&k.kind!=='atmosphere').map(k=>{
    const o=k.object,g=o.geometry;
    if(o.isInstancedMesh){
      o.computeBoundingBox();return {...k,box:o.boundingBox.clone().applyMatrix4(o.matrixWorld)};
    }
    if(!g.boundingBox)g.computeBoundingBox();
    return {...k,box:g.boundingBox.clone().applyMatrix4(o.matrixWorld)};
 });
 const answers=[];
 for(const sample of queries){
   const {x,y,slot,owner}=sample;
   ray.setFromCamera({x:2*(x+.5)/run.width-1,y:1-2*(y+.5)/run.height},cam);
   const scale=ray.ray.direction.dot(aim);
   ray.near=cam.near/scale;ray.far=cam.far/scale;
   const candidates=[];
   for(const s of objects){
     if(!ray.ray.intersectsBox(s.box))continue;
     const range=s.box.containsPoint(ray.ray.origin)?0:ray.ray.intersectBox(s.box,scratch).distanceTo(ray.ray.origin);
     candidates.push([range,s]);
   }
   candidates.sort((a,b)=>a[0]-b[0]);
   let win=null,nearest=ray.far;
   for(const [lo,s] of candidates){
     if(lo>nearest)break;
     const hit=ray.intersectObject(s.object,false)[0];
     if(!hit||hit.distance>=nearest)continue;
     const index=hit.faceIndex-s.row.firstFace;
     assert.ok(index>=0&&index<s.row.size);
     const actual=s.row.base+(hit.instanceId||0)*s.row.size+index;
     nearest=hit.distance;ray.far=hit.distance;
     win={slot:actual,path:s.row.path,owner:s.row.owner,kind:s.kind,instance:hit.instanceId??0,face:hit.faceIndex,
          metres:hit.distance,world:hit.point.toArray(),object:s.row.name};
   }
   const answer={...sample,hit:win,matchSlot:win?.slot===slot,matchOwner:win?.owner===owner};
   if(win&&win.slot!==slot){
     const gpu=faceWitness(cam,rows,sample,slot,bits),cpu=faceWitness(cam,rows,sample,win.slot,bits);
     answer.comparison={depthBits:bits,gpu,cpu,idealDepthCodeDelta:gpu.idealDepthCode-cpu.idealDepthCode,
       idealDepthResolutionUnits:(gpu.idealWindowDepth-cpu.idealWindowDepth)*(2**bits-1)};
   }
   answers.push(answer);
 }
 return answers;
}
const groups=[],records=[];
for(const entry of run.frames){
 const {name,rec,sol,stats}=entry,view=rec.views[0],rows=get(name+'-draws.json');
 assert.equal(sha(read(name+'-draws.json')),entry.drawsSha256);
 world.update(state.days[sol-1],rec.seconds,{quality:'film',phase:rec.phase,selected:view.target,section:!!view.preset.section,eye:view.preset.eye});
 world.scene.updateMatrixWorld(true);
 const cam=new T.PerspectiveCamera();
 viewMatrix(T,cam,view.preset,run.width/run.height);
 assert.ok(same(cam.matrixWorld.toArray(),stats.camera)&&same(cam.projectionMatrix.toArray(),stats.projection),'Camera mismatch');
 const objects=new Map();
 world.scene.traverseVisible(o=>{
   if(o.isMesh&&o.material?.visible&&(!o.isInstancedMesh||o.count))objects.set(path(o),o);
 });
 assert.equal(objects.size,rows.length,'Visible mesh count '+name);
 const rawHashes=new Map(),members=[],results=[],clip=new Uint8Array(stats.totalSlots+1);
 let next=1,instances=0;
 for(const row of rows){
   assert.equal(row.base,next);next+=row.size*row.instances;
   const o=objects.get(row.path);
   assert.ok(o,'Missing path '+row.path);
   assert.equal(o.name,row.name,row.path);assert.equal(!!o.isInstancedMesh,row.instanced);
   assert.equal(o.isInstancedMesh?o.count:1,row.instances);
   const g=o.geometry,draw=g.drawRange;
   assert.equal(draw.start,3*row.firstFace);
   assert.equal(Math.min(draw.count,(g.index?.count??g.attributes.position.count)-draw.start),3*row.size);
   assert.ok(same(o.matrixWorld.toArray(),row.world),'World transform '+name+' '+row.path+' '+row.name);
   if(!rawHashes.has(g))rawHashes.set(g,[sha(g.attributes.position.array),g.index?sha(g.index.array):null]);
   assert.deepEqual(rawHashes.get(g),stats.rawGeometryHashes[row.ref],'Raw geometry mismatch '+name+' '+row.path);
   if(row.instanced){assert.equal(sha(o.instanceMatrix.array.subarray(0,row.instances*16)),row.instanceDigest);instances+=row.instances}
   const grouped=classify(o,row);
   members.push({object:o,row,...grouped});
   if(!rays){
     const shape=content(g,draw.start,row.size);
     frustum(cam,row,o,clip);
     results.push({path:row.path,shape:shape.id,...grouped});
   }
 }
 assert.equal(next,clip.length);assert.equal(rawHashes.size,Object.keys(stats.rawGeometryHashes).length);
 if(rays){
   const queries=query.frames.find(e=>e.name===name);
   assert.equal(queries.mask,entry.faces);
   const samples=rayBatch(cam,members,queries.samples,entry.stats.depthBits),bad=samples.filter(k=>!k.matchSlot);
   groups.push({name,samples,correctFaces:samples.length-bad.length,correctOwners:samples.filter(k=>k.matchOwner).length});
   console.log(name,'ray matches',samples.length-bad.length,'of',samples.length,'owner mismatches',samples.filter(k=>!k.matchOwner).length);
 }else{
   const bytes=file(name+'-frustum.gz',gzipSync(clip,{level:7}));
   records.push({name,verifiedRawGeometries:rawHashes.size,verifiedObjectMatrices:objects.size,verifiedInstanceMatrices:instances,
     members:results,frustumSha256:bytes});
   console.log(name,'face slots',stats.totalSlots,'raw geos',rawHashes.size,'verified instances',instances,'content union',all.size);
 }
}
world.dispose();
const basis={script:sha(readFileSync(fileURLToPath(import.meta.url))),measurement:sha(read('surface-index.json')),three:T.REVISION};
if(rays)store('surface-rays.json',{...basis,request:sha(read('surface-probes.json')),frames:groups});
else{
 const compressed=gzipSync(Buffer.concat(buffers),{level:7});
 store('surface-geometry.json',{...basis,quantumMetres:Q,layout:'LE uint32. For each content, size local face IDs at base, size component IDs immediately afterwards. Zero marks degenerate.',catalog:[...all.values()],
  mapSha256:file('surface-map.gz',compressed),frames:records});
}
