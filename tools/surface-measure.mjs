/** Record a native, direct, centre-sample, non-MSAA raster of visible face slots.
 * node tools/surface-measure.mjs . OUTPUT [--sample] [1:whole 1000:whole 3264:film 3417:film]
 * Full size requires the original identity evidence. The sample is a pipeline check only.
 */
import {strict as assert} from 'node:assert';
import {createRequire} from 'node:module';
import {resolve,dirname,basename} from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {readFileSync,writeFileSync,mkdirSync,existsSync,readdirSync,renameSync} from 'node:fs';
import {createHash} from 'node:crypto';

const [where,out,...argv]=process.argv.slice(2);
assert.ok(where&&out,'Project root and a new, separate output directory are required');
const root=resolve(where),dest=resolve(out),here=dirname(fileURLToPath(import.meta.url));
const ref=k=>resolve(root,k),read=k=>readFileSync(ref(k)),sha=x=>createHash('sha256').update(x).digest('hex');
const sample=argv.includes('--sample'),w=sample?640:3840,h=sample?360:2160;
const items=argv.filter(k=>k!=='--sample');if(!items.length)items.push('1:whole','1000:whole','3264:film','3417:film');
assert.equal(new Set(items).size,items.length);
assert.ok(dest!==root&&!existsSync(resolve(dest,'surface-index.json')),'Choose a fresh folder');
mkdirSync(dest,{recursive:true});
process.chdir(dest);process.env.TMPDIR=dest;process.env.TMP=dest;process.env.TEMP=dest;
const {build}=createRequire(ref('package.json'))('esbuild');
const {launch,openLocal}=await import(pathToFileURL(ref('tools/launch.mjs')));
const {atFrame,frameOf}=await import(pathToFileURL(ref('film/timeline.js')));
const state=JSON.parse(read('data/state.json'));
const reference=JSON.parse(read('evidence/10/label-manifest.json'));
assert.equal(state.days.length,1000);assert.equal(reference.w,3840);assert.equal(reference.h,2160);
const codes={};const ids=[...state.modules,...state.crew].map(k=>k.id);
for(const e of state.events.filter(e=>e.kind==='supply'))ids.push(e.id+'-SHIP',e.id+'-CART');
for(const [j,id] of ids.entries())codes[id]=[j+1,(37*j+71)%253+1,(151*j+17)%251+1];
assert.deepEqual(codes,reference.codes);
// Reuse the exact checked identity-pass callback, without starting identity.mjs (which manages its own files).
const source=read('tools/identity.mjs').toString();
const open='const data=await s.page.evaluate(',close=',{codes,w,h})';
const a=source.indexOf(open),b=source.indexOf(close,a);
assert.ok(a>0&&b>a&&source.indexOf(open,a+1)===-1&&source.indexOf(close,b+1)===-1);
const callback=source.slice(a+open.length,b);
assert.ok(callback.startsWith('({codes,w,h})=>{')&&callback.endsWith('}'));
const compiled=await build({absWorkingDir:root,entryPoints:['ui/studio.js'],bundle:true,minify:true,platform:'browser',write:false,format:'iife',legalComments:'inline',charset:'utf8',metafile:true});
const paths=new Set(['data/state.json','tools/identity.mjs','tools/launch.mjs','tools/mesh-inventory.mjs','evidence/10/label-manifest.json','package-lock.json',
   ...Object.keys(compiled.metafile.inputs).filter(k=>!k.startsWith('node_modules/'))]);
const archiveInputDifferences={};
for(const [k,archived] of Object.entries(reference.hashes)){
  const actual=sha(read(k));paths.add(k);
  if(actual!==archived){
    assert.equal(k,'scene/index.js','Unexpected drift '+k);
    assert.equal(actual,'4e84da4b403e0409c676ec0bf1fcc11c421f2ab24869ab2824aa2b27efd36ac5');
    assert.equal(archived,'30279eb4b5ceac027454486c8d6da85e45a7a6f4beb5b3c0c3b5f6a266123f58');
    archiveInputDifferences[k]={actual,archived};
  }
}
const hashes=Object.fromEntries([...paths].sort().map(k=>[k,sha(read(k))]));
const pageSource=compiled.outputFiles[0].text;
const runtime='./.cache/probe.html';mkdirSync('.cache',{recursive:true});
writeFileSync(runtime,'<!doctype html><meta charset="utf-8"><style>*{margin:0}body{background:#111}canvas{display:block}</style><canvas></canvas><script>'+pageSource.replace(/<\/script/ig,'<\\/script')+'</script><script>window.restoreIdentity='+callback+'</script>');
async function capture({w,h,codes}){
  const {app}=window.sol1000,{r,cam,world}=app,{scene}=world,gl=r.getContext();
  function must(ok,m){if(!ok)throw new Error(m)}
  must(gl instanceof WebGL2RenderingContext,'WebGL2 required');
  r.setRenderTarget(null);r.setViewport(0,0,w,h);r.setScissorTest(false);
  must(gl.getParameter(gl.SAMPLES)===0&&!gl.getContextAttributes().antialias,'MSAA must be off for IDs');
  must(gl.drawingBufferWidth===w&&gl.drawingBufferHeight===h,'native buffer size');
  const stats={webgl:gl.getParameter(gl.VERSION),depthBits:gl.getParameter(gl.DEPTH_BITS),samples:gl.getParameter(gl.SAMPLES),antialias:gl.getContextAttributes().antialias,
    drawingBuffer:[gl.drawingBufferWidth,gl.drawingBufferHeight],camera:cam.matrixWorld.toArray(),projection:cam.projectionMatrix.toArray()};
  const undo=[],skip=[],unindex=new Map(),draws=[],transit=new Map(),keys=new Map(),geos=new Map(),pending=new Map();
  for(const ship of world.vehicles.values())if(ship.visible){
    const ev=ship.userData.eventId,cart=ship.getObjectByName('Cargo pallet');
    must(codes[ev+'-SHIP']&&cart,'Transport missing real owner');
    transit.set(ship,ev+'-SHIP');transit.set(cart,ev+'-CART');
  }
  const number=(map,k)=>{if(!map.has(k))map.set(k,map.size+1);return map.get(k)};
  const path=o=>{const a=[];for(;o&&o.parent;o=o.parent)a.unshift(o.parent.children.indexOf(o));return a.join('.')};
  const lookup=o=>{
    for(let q=o;q;q=q.parent){
      if(q.name.endsWith(' • umbilical'))break;
      const id=transit.get(q)||q.userData.moduleId||q.userData.crewId;
      if(id)return id;
    }
    return '';
  };
  const ledger=[];
  const hash=async array=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',array)),v=>v.toString(16).padStart(2,'0')).join('');
  const transformDigests=[];
  stats.channelBits=[gl.RED_BITS,gl.GREEN_BITS,gl.BLUE_BITS].map(p=>gl.getParameter(p));
  must(stats.channelBits.every(n=>n===8)&&stats.depthBits>=16,'Expected 24-bit RGB and a depth buffer');
  const sort=(a,b)=>a.groupOrder-b.groupOrder||a.renderOrder-b.renderOrder||a.material.userData.__sort-b.material.userData.__sort||a.z-b.z||a.id-b.id;
  let next=1;
  const dither=gl.isEnabled(gl.DITHER),shadows=r.shadowMap.enabled;
  try{
    scene.traverseVisible(o=>{
      if(!o.isMesh&&!o.isLine&&!o.isPoints&&!o.isSprite)return;
      const old=o.material,g=o.geometry;
      must(!Array.isArray(old)&&!o.isSkinnedMesh&&!o.isBatchedMesh,'Unsupported material or deformation');
      if(!o.isMesh){skip.push(o);return}
      if(!old||!old.visible||o.isInstancedMesh&&!o.count){skip.push(o);return}
      const multi=o.isInstancedMesh?o.count:1,pos=g.attributes.position;
      must(pos&&pos.itemSize===3&&!g.isInstancedBufferGeometry&&!g.morphAttributes.position?.length,'Unsupported geometry '+path(o));
      const start=g.drawRange.start,count=Math.min(g.drawRange.count,(g.index?.count??pos.count)-start);
      must(start%3===0&&count%3===0&&count>=0&&multi>=1,'Triangle range');
      if(!count){skip.push(o);return}
      const exclude=old.opacity===0?'zeroOpacity':o.name.includes('Ambient contact')?'contact':!old.depthTest&&old.transparent?'nonDepthOverlay':old.transparent&&!old.depthWrite&&old.opacity>=.99?'overlay':'';
      const owner=lookup(o),size=count/3,ref=number(geos,g);
      const row={path:path(o),name:o.name,owner,ref,instances:multi,instanced:!!o.isInstancedMesh,firstFace:start/3,
        size,base:next,exclude,submitted:false,side:old.side,transparent:old.transparent,alpha:old.opacity,
        world:o.matrixWorld.toArray(),sourceIndexed:!!g.index};
      draws.push(row);
      if(!pending.has(ref))pending.set(ref,Promise.all([hash(pos.array),g.index?hash(g.index.array):null]));
      if(o.isInstancedMesh)transformDigests.push(hash(o.instanceMatrix.array.subarray(0,16*multi)).then(h=>{row.instanceDigest=h}));
      next+=size*multi;
      if(exclude){skip.push(o);return}
      must(!old.wireframe&&!old.transmission&&!old.alphaToCoverage&&!old.displacementMap,'Unsupported depth variant');
      const mat=old.clone(),cache=old.customProgramCacheKey();
      if(old.isShaderMaterial)mat.uniforms=old.uniforms;
      mat.transparent=false;mat.depthTest=true;mat.depthWrite=true;mat.blending=0;mat.dithering=false;
      mat.userData.__sort=number(keys,old.uuid+'-'+owner);
      mat.customProgramCacheKey=()=>cache+'-surface-identification-v2';
      mat.onBeforeCompile=function(shader,backend){
        old.onBeforeCompile.call(this,shader,backend);
        shader.uniforms.faceOrigin={value:row.base-row.firstFace};
        shader.uniforms.faceStride={value:size};
        const v=shader.vertexShader.lastIndexOf('}'),f=shader.fragmentShader.lastIndexOf('}');
        must(v>0&&f>0,'Missing shader main');
        shader.vertexShader='uniform highp uint faceOrigin;uniform highp uint faceStride;flat out highp uint vDirectFace;\n'+
          shader.vertexShader.slice(0,v)+'\n vDirectFace=faceOrigin+uint(gl_InstanceID)*faceStride+uint(gl_VertexID)/3u;\n'+shader.vertexShader.slice(v);
        shader.fragmentShader='flat in highp uint vDirectFace;\n'+shader.fragmentShader.slice(0,f)+
          '\n gl_FragColor=vec4(float(vDirectFace&255u),float((vDirectFace>>8u)&255u),float((vDirectFace>>16u)&255u),255.0)/255.0;\n'+shader.fragmentShader.slice(f);
      };
      if(g.index&&!unindex.has(g)){
         const u=g.toNonIndexed();u.setDrawRange(start,count);
         if(!g.boundingSphere)g.computeBoundingSphere();
         u.boundingSphere=g.boundingSphere.clone();
         unindex.set(g,u);
      }
      const previous=o.onBeforeRender;
      undo.push([o,old,g,previous,mat]);
      o.geometry=unindex.get(g)||g;o.material=mat;
      o.onBeforeRender=function(...args){
        previous.apply(this,args);
        must(!row.submitted,'Unexpected repeat draw');
        row.submitted=true;ledger.push(row.base);
      };
    });
    must(next<=16777216,'24-bit slot overflow');
    for(const m of skip)m.visible=false;
    r.shadowMap.enabled=false;r.setOpaqueSort(sort);gl.disable(gl.DITHER);
    r.clear();r.render(scene,cam);
    stats.dithering=gl.isEnabled(gl.DITHER);
    stats.depthTest=gl.isEnabled(gl.DEPTH_TEST);
    stats.stats={calls:r.info.render.calls,triangles:r.info.render.triangles};
    stats.totalSlots=next-1;stats.draws=ledger.length;
    const expected=draws.reduce((n,d)=>n+(d.submitted?d.size*d.instances:0),0);
    must(expected===r.info.render.triangles&&ledger.length===r.info.render.calls,'Draw submission discrepancy');
    must(gl.getError()===gl.NO_ERROR,'GPU error in depth measurement');
    const png=r.domElement.toDataURL('image/png').split(',')[1];
    await Promise.all(transformDigests);
    stats.rawGeometryHashes=Object.fromEntries(await Promise.all([...pending].map(async([key,value])=>[key,await value])));
    return {stats,draws,png};
  } finally {
    r.setOpaqueSort(null);r.shadowMap.enabled=shadows;
    if(dither)gl.enable(gl.DITHER);
    for(const o of skip)o.visible=true;
    for(const [o,m,g,prev,tmp] of undo){o.material=m;o.geometry=g;o.onBeforeRender=prev;tmp.dispose()}
    for(const g of unindex.values())g.dispose();
  }
}
const index={schema:'surface-depth-v2',width:w,height:h,sample,hashes,archiveInputDifferences,codes,measureSha256:sha(readFileSync(fileURLToPath(import.meta.url))),
  studioBundleSha256:sha(pageSource),identityCallbackSha256:sha(callback),frames:[]};
const json=(name,x)=>{const p=JSON.stringify(x)+'\n';writeFileSync(name+'.part',p);renameSync(name+'.part',name);return sha(p)};
const bwr=await launch();
try{
  const {page,ctx,errors,network}=await openLocal(bwr,{w,h,file:runtime,query:'w='+w+'&h='+h+'&cinema&samples=2'});
  index.browser=bwr.version();
  for(const term of items){
    assert.match(term,/^\d+:(whole|film)$/);
    const [n,mode]=term.split(':'),f=mode==='film'?Number(n):frameOf(Number(n),1),sol=atFrame(f).sol;
    const name=term.replace(':','-'),original=reference.frames.find(x=>x.name===name);
    assert.ok(original&&original.f===f&&original.sol===sol,'Use a frame in the checked archive');
    const args=[f,mode,'T01','image/png'];
    const main=await page.evaluate(q=>window.sol1000.grab(...q),args);
    assert.equal(main.report.width,w);assert.equal(main.report.height,h);
    assert.deepEqual(main.rec.views[0].preset,original.rec.views[0].preset);
    const beauty=Buffer.from(main.img,'base64'),picture=sha(beauty);
    writeFileSync(name+'.png',beauty);
    const idPng=Buffer.from(await page.evaluate(q=>window.restoreIdentity(q),{w,h,codes}),'base64');
    writeFileSync(name+'-ids.png',idPng);
    const arch=read('evidence/10/'+name+'-ids.png');assert.equal(sha(arch),original.labels);
    const {stats,draws,png}=await page.evaluate(capture,{w,h,codes});
    const mask=Buffer.from(png,'base64');
    writeFileSync(name+'-faces.png',mask);
    const repeat=await page.evaluate(args=>window.sol1000.grab(...args).img,args);
    assert.equal(sha(Buffer.from(repeat,'base64')),picture,'Render changed by measurement');
    assert.deepEqual(network,[]);assert.deepEqual(errors,[]);
    const entry={name,mode,f,sol,rec:main.rec,report:main.report,stats,picture,originalPicture:original.picture,
      labels:sha(idPng),originalLabels:original.labels,faces:sha(mask),archivedLabelPngMatch:sample?null:sha(idPng)===original.labels,
      archivedPicturePngMatch:sample?null:picture===original.picture,repeatedBeautyIdentical:true,
      drawsSha256:json(name+'-draws.json',draws)};
    index.frames.push(entry);json('surface-index.partial.json',index);
    console.log(name,w,h,'slots',stats.totalSlots,'submitted',stats.stats.triangles,'ids',entry.archivedLabelPngMatch,'beauty',entry.archivedPicturePngMatch);
  }
  index.httpRequests=network;index.errors=errors;
  for(const [k,h] of Object.entries(hashes))assert.equal(sha(read(k)),h,'Changed input '+k);
  json('surface-index.json',index);
  await ctx.close();
}finally{await bwr.close()}
