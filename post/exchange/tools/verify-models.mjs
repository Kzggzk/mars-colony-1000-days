// Native glTF 2.0 buffer checks plus actual Three.js and browser image decoding.
// No web server or network. Use MARS_PROJECT and CHROME if outside the checkout.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {strict as a} from 'node:assert';
const root=resolve(process.env.MARS_PROJECT||'.'),dest=resolve(process.argv[2]||'.'),req=createRequire(root+'/package.json'),{build}=req('esbuild'),{chromium}=req('playwright-core');
const get=n=>readFileSync(dest+'/'+n),sha=b=>createHash('sha256').update(b).digest('hex'),json=n=>JSON.parse(get(n));
const ids=['T01','G12','D02','E18','Sol-0001','Sol-1000'];
const report={status:'PASS',scope:'Independent binary layout and semantic checks followed by real GLTFLoader parsing in an isolated Chromium context. Not a Khronos conformance certificate.',rows:[],errors:[]};
function decode(id,file){
 a.equal(file.toString('ascii',0,4),'glTF');a.equal(file.readUInt32LE(4),2);a.equal(file.readUInt32LE(8),file.length);
 a.equal(file.toString('ascii',16,20),'JSON');const size=file.readUInt32LE(12),g=JSON.parse(file.toString('utf8',20,20+size));
 const bytes=file.subarray(28+size);a.equal(bytes.length,g.buffers[0].byteLength);a.equal(file.toString('ascii',24+size,28+size),'BIN\0');
 a.equal(g.asset.version,'2.0');a.equal(g.asset.extras.assetId,id);a.ok(!g.buffers.some(q=>q.uri));a.ok(!g.images?.some(q=>q.uri));a.ok(!g.animations);
 let last=0,views=0,zeroNormals=0,normalError=0;
 for(const view of g.bufferViews){a.equal(view.byteOffset%4,0);a.ok(view.byteOffset>=last);last=view.byteOffset+view.byteLength;a.ok(last<=bytes.length);views++}
 const attrs=g.accessors.map(x=>{
   const view=g.bufferViews[x.bufferView],ctor=({5123:Uint16Array,5125:Uint32Array,5126:Float32Array,5121:Uint8Array})[x.componentType];
   const width=({SCALAR:1,VEC2:2,VEC3:3,VEC4:4})[x.type],count=width*x.count;
   a.ok(ctor&&count>0&&view.byteLength>=count*ctor.BYTES_PER_ELEMENT);
   const array=new ctor(bytes.buffer,bytes.byteOffset+view.byteOffset+(x.byteOffset||0),count);
   const min=Array(width).fill(Infinity),max=Array(width).fill(-Infinity);
   for(let i=0;i<count;i++){const z=array[i];a.ok(Number.isFinite(z));min[i%width]=Math.min(min[i%width],z);max[i%width]=Math.max(max[i%width],z)}
   if(x.min)a.deepEqual(x.min,min);if(x.max)a.deepEqual(x.max,max);
   return {array,count:x.count,min,max};
 });
 const triangles=g.meshes.map(mesh=>{
   a.equal(mesh.primitives.length,1);
   const p=mesh.primitives[0],pos=attrs[p.attributes.POSITION];a.ok(g.materials[p.material]);a.equal(p.mode,4);
   for(const x of Object.values(p.attributes))a.equal(attrs[x].count,pos.count);
   if(p.attributes.NORMAL!==undefined){
     const m=attrs[p.attributes.NORMAL].array;
     for(let j=0;j<m.length;j+=3){const l=Math.hypot(m[j],m[j+1],m[j+2]);if(l===0)zeroNormals++;normalError=Math.max(normalError,Math.abs(1-l))}
   }
   if(p.indices===undefined)return pos.count/3;
   const idx=attrs[p.indices];a.ok(idx.min[0]>=0&&idx.max[0]<pos.count);a.equal(idx.count%3,0);
   return idx.count/3;
 });
 a.ok(normalError<1e-4);const seen=new Set(),allMeshes=new Set();let total=0,instances=0;
 function walk(i){
   a.ok(!seen.has(i));seen.add(i);const n=g.nodes[i];a.ok(n.name);
   if(n.rotation)a.ok(Math.abs(1-Math.hypot(...n.rotation))<1e-6);
   let count=1;const e=n.extensions?.EXT_mesh_gpu_instancing?.attributes;
   if(e){count=attrs[e.TRANSLATION].count;for(const j of Object.values(e))a.equal(attrs[j].count,count);instances+=count}
   if(n.mesh!==undefined){total+=triangles[n.mesh]*count;allMeshes.add(n.mesh)}
   for(const c of n.children||[])walk(c);
 }
 for(const i of g.scenes[0].nodes)walk(i);a.equal(seen.size,g.nodes.length);a.equal(allMeshes.size,g.meshes.length);
 return {nodes:seen.size,views,triangles:total,instances,normalError,zeroNormals,geometries:g.meshes.length};
}
const {outputFiles}=await build({bundle:true,write:false,platform:'browser',format:'iife',stdin:{resolveDir:root,contents:`
import * as T from 'three';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
window.start=(size)=>{window.bytes=new Uint8Array(size)};
window.accept=([offset,s])=>{const b=atob(s);for(let i=0;i<b.length;i++)bytes[i+offset]=b.charCodeAt(i)};
window.readModel=async()=>{
 const data=await new GLTFLoader().parseAsync(bytes.buffer,'');window.bytes=null;
 const {scene}=data;scene.updateMatrixWorld(true);
 let triangles=0,instances=0,meshCount=0,textures=0,colors=0;
 const modules=[],crew=[],g=new Set(),m=new Set();
 scene.traverse(q=>{
  if(q.userData.moduleId)modules.push(q.userData.moduleId);
  if(q.userData.crewId)crew.push(q.userData.crewId);
  if(!q.isMesh)return;
  g.add(q.geometry);m.add(q.material);meshCount++;
  triangles+=(q.geometry.index?.count||q.geometry.attributes.position.count)/3*(q.isInstancedMesh?q.count:1);
  if(q.material.map?.image?.width>0)textures++;
  if(q.isInstancedMesh){instances+=q.count;if(q.instanceColor)colors+=q.instanceColor.count}
 });
 const b=new T.Box3().setFromObject(scene,true),out={triangles,instances,meshCount,modules:modules.sort(),crew:crew.sort(),textures,colors,geometry:g.size,materials:m.size,min:b.min.toArray(),max:b.max.toArray(),cameras:data.cameras.length};
 for(const geom of g)geom.dispose();for(const mat of m){mat.map?.dispose();mat.dispose()}return out;
};`}});
const tmp=dest+'/tmp';mkdirSync(tmp,{recursive:true});process.env.TMPDIR=tmp;
const chrome=await chromium.launch({executablePath:process.env.CHROME,headless:true,args:['--disable-component-update','--disable-sync','--no-first-run'],env:{...process.env}});
try{
 for(const id of ids){
   const page=await chrome.newPage({offline:true});
   page.on('console',q=>{if(q.type()==='error')report.errors.push('Browser error '+id)});
   page.on('request',q=>{if(/^https?:/.test(q.url()))report.errors.push('External request '+id)});
   await page.addScriptTag({content:outputFiles[0].text});
   const data=get('assets/'+id+'.glb'),exp=json('audit/'+id+'-export.json');a.equal(sha(data),exp.sha256);
   const hand=decode(id,data);a.equal(hand.triangles,exp.drawnTriangles);
   await page.evaluate(n=>start(n),data.length);
   const chunk=2*1024*1024;
   for(let i=0;i<data.length;i+=chunk)await page.evaluate(q=>accept(q),[i,data.subarray(i,i+chunk).toString('base64')]);
   const back=await page.evaluate(()=>readModel());await page.close();
   a.equal(back.triangles,exp.drawnTriangles);a.equal(back.instances,hand.instances);a.equal(back.colors,hand.instances);a.equal(back.cameras,1);
   a.deepEqual(back.modules,[...exp.modules].sort());a.deepEqual(back.crew,[...exp.crew].sort());
   if(id.startsWith('Sol'))a.ok(back.textures>0);
   const maxError=Math.max(...['min','max'].flatMap(k=>back[k].map((v,i)=>Math.abs(v-exp.bounds[k][i]))));
   a.ok(maxError<.00015,'bounds: '+id+' '+maxError);
   const row={id,sha256:sha(data),binary:hand,browser:back,maxErrorM:maxError};report.rows.push(row);
   console.log(id,back.triangles,back.instances,back.modules.length,back.crew.length,maxError);
 }
}finally{await chrome.close()}
a.equal(report.errors.length,0);
writeFileSync(dest+'/audit/three.json',JSON.stringify(report,null,2)+'\n');
