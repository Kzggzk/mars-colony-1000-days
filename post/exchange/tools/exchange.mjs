// Offline GLB writer for the fixed Arcadia world. Run in a locked checkout:
// node tools/exchange.mjs <destination> [id ...]
// MARS_PROJECT may select the checkout when calling from a standalone folder.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {deflateSync,crc32} from 'node:zlib';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {strict as assert} from 'node:assert';
const root=resolve(process.env.MARS_PROJECT||'.'),dest=resolve(process.argv[2]||'exchange');
const T=createRequire(root+'/package.json')('three'),get=f=>readFileSync(root+'/'+f),load=f=>import(pathToFileURL(root+'/'+f));
const {createWorld}=await load('scene/index.js'),{atFrame}=await load('film/timeline.js'),{directed}=await load('film/camera.js');
const S=JSON.parse(get('data/state.json')),world=createWorld(T,S);
assert.equal(world.finish,'B');assert.equal(S.days.length,1000);
for(const folder of ['assets','audit'])mkdirSync(dest+'/'+folder,{recursive:true});
const cases=[
 ['T01',71,'T01',[9.4,5.8,16.5],[0,2.75,.1],32,'Origin tent and external interlock'],
 ['G12',3358,'G12',[14.8,9.6,18.8],[0,2.4,0],34,'Last greenhouse and harvesting assembly'],
 ['D02',3358,'D02',[24,27,35],[0,.9,0],34,'Commissioned east landing pad'],
 ['E18',3099,'D02',[20.2,12.2,27.5],[0,3.65,2.5],42,'Final ferry and 16 secured crew at the east pad'],
 ['Sol-0001',71,null,[12.6,8.4,19.8],[0,2.4,.8],35,'First sol at the origin tent'],
 ['Sol-1000',3358,null,null,null,null,'Full working settlement']
];
const sha=b=>createHash('sha256').update(b).digest('hex');
const raw=a=>Buffer.from(a.buffer,a.byteOffset,a.byteLength);
const pad=(n,c=0)=>Buffer.alloc(((n+3)&~3)-n,c);
const uint=(x,big=false)=>{let b=Buffer.alloc(4);if(big)b.writeUInt32BE(x);else b.writeUInt32LE(x);return b};
function png(texture){
 const {width:w,height:h,data}=texture.image;assert.equal(data.length,w*h*4);assert.equal(texture.flipY,false);
 const chunk=(s,d)=>{const q=Buffer.concat([Buffer.from(s),d]);return Buffer.concat([uint(d.length,true),q,uint(crc32(q),true)])};
 const rows=[];for(let y=0;y<h;y++)rows.push(Buffer.from([0]),raw(data.subarray(y*w*4,(y+1)*w*4)));
 const header=Buffer.concat([uint(w,true),uint(h,true),Buffer.from([8,6,0,0,0])]);
 return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',header),chunk('IDAT',deflateSync(Buffer.concat(rows),{level:9})),chunk('IEND',Buffer.alloc(0))]);
}
const roles={T:'Origin habitat',H:'Residence',G:'Greenhouse',D:'Landing pad',P:'Power',O:'Oxygen',B:'Shelter',I:'Water',L:'Lab',C:'Crew'};
const v=(...p)=>new T.Vector3(...p);
const opaque=q=>typeof q==='string'||typeof q==='boolean'||Number.isFinite(q);
const identity=()=>new T.Matrix4();
function notation(o){
 const m=o.material;
 if(!m)return o.isGroup?'Assembly':'Joint';
 if(o.isInstancedMesh)return 'Clasts';
 if(m.isMeshBasicMaterial)return 'Illuminated markings';
 if(m.map)return 'Regolith';
 return ({0.19:'Ceramic coating',0.73:'Brushed steel',0.91:'Chromium',0.03:'Elastomer',0.52:'Photovoltaic',0.78:'Tinted window',0.09:'Glazing',0:'Crop foliage'})[m.metalness]||'Structure';
}
function encode([id,frame,focus,eye,aim,lens,description]){
 const clock=atFrame(frame),dir=directed(clock),day=S.days[clock.sol-1],flight=id==='E18';
 world.update(day,clock.seconds,{quality:'film',phase:clock.phase,selected:clock.shot.target,eye:dir.eye,section:false});
 const base=focus?world.objects.get(focus).position.clone():v(),camera={eye:eye||dir.eye,at:aim||dir.at,mm:lens||dir.mm,aspect:16/9};
 const descriptor={assetId:id,sol:day.sol,frame,seconds:clock.seconds,phase:clock.phase,units:'m',basis:'right-handed; +Y up, X east, +Z south',worldOrigin:base.toArray(),description,mode:'Static snapshot',activeModules:focus?1:day.active.length,people:focus?(flight?16:0):day.population};
 if(flight)Object.assign(descriptor,{event:'E18',foodKg:world.vehicles.get('D02').userData.food});
 const gl={asset:{version:'2.0',generator:'Arcadia / Sol 1000 • offline model exchange 1.0',extras:descriptor},scene:0,scenes:[{name:'Arcadia • '+id,nodes:[],extras:descriptor}],nodes:[],meshes:[],materials:[],accessors:[],bufferViews:[],buffers:[{byteLength:0}],cameras:[]};
 const report={...descriptor,sourceCamera:dir,studioCamera:camera,sourceState:sha(get('data/state.json')),modules:[],crew:[],instances:[],excluded:{},meshUses:0,drawnTriangles:0,uniqueGeometryTriangles:0,linkedMeshUses:0,sourcePositions:0,positionError:0,normalFixes:0,instanceMatrixMaxError:0};
 const chunks=[],materials=new Map(),accessors=new Map(),meshes=new Map(),textures=new Map(),unique=new Set(),extensions=new Set(),required=new Set(),bounds=new T.Box3();
 function buffer(b,target){
   const p=gl.buffers[0].byteLength;
   const idx=gl.bufferViews.push({buffer:0,byteOffset:p,byteLength:b.length,...(target?{target}:{})})-1;
   const suffix=pad(b.length);chunks.push(b,suffix);gl.buffers[0].byteLength+=b.length+suffix.length;
   return idx;
 }
 function attr(data,size,target=34962,bounds=false,normalized=false){
   const count=data.length/size,componentType=data instanceof Float32Array?5126:data instanceof Uint16Array?5123:data instanceof Uint32Array?5125:5121;
   assert.ok(count>0&&Number.isInteger(count));const bytes=raw(data),key=[componentType,size,target,normalized,bounds,sha(bytes)].join('.');
   if(accessors.has(key))return accessors.get(key);
   const item={bufferView:buffer(bytes,target),componentType,count,type:['','SCALAR','VEC2','VEC3','VEC4'][size]};
   if(normalized)item.normalized=true;
   if(bounds){
     const min=Array(size).fill(Infinity),max=Array(size).fill(-Infinity);
     for(let i=0;i<data.length;i++){const x=data[i],j=i%size;assert.ok(Number.isFinite(x));min[j]=Math.min(min[j],x);max[j]=Math.max(max[j],x)}
     item.min=min;item.max=max;
   }
   const n=gl.accessors.push(item)-1;accessors.set(key,n);return n;
 }
 function tex(map){
   const key=map.uuid;if(textures.has(key))return textures.get(key);
   gl.samplers??=[{wrapS:10497,wrapT:10497,magFilter:9729,minFilter:9987}];
   gl.images??=[];gl.textures??=[];
   const index=gl.images.push({name:'Terrain • fixed grain',bufferView:buffer(png(map)),mimeType:'image/png'})-1;
   const n=gl.textures.push({name:'Regolith albedo',source:index,sampler:0})-1;textures.set(key,n);return n;
 }
 function material(o,tint){
   const m=o.material;
   const linear=m.color.toArray(),bright=Math.max(...linear,1),base=(tint||linear).map(x=>Math.min(1,Math.max(0,x)));
   const pbr={baseColorFactor:base.concat(m.opacity),metallicFactor:m.metalness??0,roughnessFactor:m.roughness??1};
   if(m.map)pbr.baseColorTexture={index:tex(m.map)};
   const item={name:notation(o),pbrMetallicRoughness:pbr};
   if(m.transparent&&m.opacity<1)item.alphaMode='BLEND';
   if(m.side===T.DoubleSide)item.doubleSided=true;
   if(m.isMeshBasicMaterial){
     if(!m.vertexColors){
       item.emissiveFactor=linear.map(x=>x/bright);
       if(bright>1){extensions.add('KHR_materials_emissive_strength');item.extensions={KHR_materials_emissive_strength:{emissiveStrength:bright}}}
     }else{extensions.add('KHR_materials_unlit');item.extensions={KHR_materials_unlit:{}}}
   }
   if(tint)item.extras={source:'Multiply base colour by instance _COLOR_0'};
   const key=JSON.stringify(item);
   if(materials.has(key))return materials.get(key);
   const n=gl.materials.push(item)-1;materials.set(key,n);return n;
 }
 function primitive(o,node,worldMatrix){
   const geom=o.geometry,m=o.material,p=geom.attributes.position,normal=geom.attributes.normal;
   assert.ok(!Array.isArray(m)&&p&&!p.isInterleavedBufferAttribute);
   const attrSet={POSITION:attr(p.array,3,34962,true)};
   if(normal){
     const data=normal.array.slice();
     for(let i=0;i<data.length;i+=3){let x=data[i],y=data[i+1],z=data[i+2];const l=Math.hypot(x,y,z);
       if(Math.abs(l-1)>1e-5){report.normalFixes++;if(l>1e-9){data[i]=x/l;data[i+1]=y/l;data[i+2]=z/l}else data[i+1]=1}}
     attrSet.NORMAL=attr(data,3);
   }
   if(m.vertexColors&&geom.attributes.color){
     const c=geom.attributes.color,cc=new Uint16Array(c.array.length);
     for(let i=0;i<cc.length;i++)cc[i]=Math.round(Math.min(1,Math.max(c.array[i],0))*65535);
     attrSet.COLOR_0=attr(cc,c.itemSize,34962,false,true);
   }
   if(m.map){assert.ok(geom.attributes.uv);attrSet.TEXCOORD_0=attr(geom.attributes.uv.array,2)}
   const index=geom.index?geom.index.array:null;
   const tris=(index?.length??p.count)/3;
   assert.ok(Number.isInteger(tris));
   const idx=index?attr(index,1,34963):undefined;
   let n=1,tint=null;
   if(o.isInstancedMesh){
     n=o.count;const pos=new Float32Array(3*n),rot=new Float32Array(4*n),sca=new Float32Array(3*n);
     const colors=new Float32Array(n*3),c=new T.Color(),a=v(),scale=v(),temp=identity(),check=identity(),q=new T.Quaternion();
     for(let i=0;i<n;i++){
       o.getMatrixAt(i,temp);temp.decompose(a,q,scale);q.normalize();
       a.toArray(pos,i*3);q.toArray(rot,i*4);scale.toArray(sca,i*3);
       check.compose(a.fromArray(pos,i*3),q.fromArray(rot,i*4),scale.fromArray(sca,i*3));
       for(let k=0;k<16;k++)report.instanceMatrixMaxError=Math.max(report.instanceMatrixMaxError,Math.abs(check.elements[k]-temp.elements[k]));
       o.getColorAt(i,c);c.toArray(colors,3*i);
     }
     // A viewer without _COLOR_0 still sees the source basalt palette.
     // In a supporting viewer the material maximum times the stored ratio
     // recovers the actual colour of every rock, including the darkest.
     tint=[0,0,0];
     for(let i=0;i<colors.length;i++)tint[i%3]=Math.max(tint[i%3],colors[i]);
     let error=0;
     for(let i=0;i<colors.length;i++){
       const original=colors[i],scale=tint[i%3]||1;
       colors[i]=original/scale;error=Math.max(error,Math.abs(colors[i]*scale-original));
     }
     report.instanceTintMaxError=Math.max(error,report.instanceTintMaxError||0);
     const extension={TRANSLATION:attr(pos,3,34962,true),ROTATION:attr(rot,4),SCALE:attr(sca,3),_COLOR_0:attr(colors,3)};
     node.extensions={EXT_mesh_gpu_instancing:{attributes:extension}};extensions.add('EXT_mesh_gpu_instancing');required.add('EXT_mesh_gpu_instancing');
     node.extras.instanceSet=o.name;node.extras.count=n;report.instances.push({name:o.name,count:n,triangles:tris});
     if(!o.boundingBox)o.computeBoundingBox();bounds.union(o.boundingBox.clone().applyMatrix4(worldMatrix));
   }else{
     const q=v();for(let i=0;i<p.count;i++)bounds.expandByPoint(q.fromBufferAttribute(p,i).applyMatrix4(worldMatrix));
   }
   const pr={attributes:attrSet,material:material(o,tint),mode:4};if(idx!==undefined)pr.indices=idx;
   const key=JSON.stringify(pr);let mesh=meshes.get(key);
   if(mesh===undefined){
     mesh=gl.meshes.push({name:node.name,primitives:[pr]})-1;meshes.set(key,mesh);
   }else report.linkedMeshUses++;
   node.mesh=mesh;report.meshUses++;report.drawnTriangles+=n*tris;
   const geomKey=attrSet.POSITION+'/'+idx;
   if(!unique.has(geomKey)){report.uniqueGeometryTriangles+=tris;report.sourcePositions+=p.count;unique.add(geomKey)}
 }
 function ignore(why){report.excluded[why]=(report.excluded[why]||0)+1;return null}
 function node(o,parent,site,ordinal,top=false,owner=''){
   if(!o.visible)return null;
   if(o.name.endsWith(' • umbilical')&&focus)return ignore('external network');
   if(o.isLight||o.type==='Object3D'&&!o.children.length)return null;
   if(o.isPoints||o.isLine||o.isSprite)return ignore('optical effect');
   if(o.isMesh&&o.material?.isShaderMaterial)return ignore('procedural sky or scattering');
   if(o.name.startsWith('Ambient contact'))return ignore('contact approximation');
   if(o.isMesh&&(o.material.opacity===0||o.isInstancedMesh&&o.count===0))return ignore('invisible');
   const data=o.userData,ident=data.moduleId||data.crewId||site;
   const group=data.moduleId||data.crewId||owner;
   if(data.moduleId)report.modules.push(data.moduleId);
   if(data.crewId)report.crew.push(data.crewId);
   const x=o.position.clone();if(top)x.sub(base);
   const fullName=o.name||((parent?.name?.slice(0,22)||ident||'Site')+' / '+notation(o)+' '+String(ordinal+1).padStart(2,'0'));
   const extras={sourceName:o.name||'',sourcePath:parent?.extras.sourcePath?parent.extras.sourcePath+'.'+ordinal:String(ordinal),owner:group||'SITE'};
   if(data.moduleId){extras.moduleId=data.moduleId;extras.role=roles[data.moduleId[0]];extras.worldOrigin=o.position.toArray()}
   if(data.crewId){extras.crewId=data.crewId;extras.home=data.home;extras.role='Crew';extras.supplyEvent=data.station?.rec.event||'initial'}
   for(const key of ['eventId','people','food','type','commissioned','onBoard','offline','active','status','locked','open','enabled','sol','level','reading'])if(opaque(data[key]))extras[key]=data[key];
   const n={name:fullName,extras};
   const q=o.quaternion.clone().normalize();
   if(x.lengthSq()>0)n.translation=x.toArray();if(Math.abs(q.x)+Math.abs(q.y)+Math.abs(q.z)>1e-14)n.rotation=q.toArray();
   if(o.scale.x!==1||o.scale.y!==1||o.scale.z!==1)n.scale=o.scale.toArray();
   const nID=gl.nodes.length;gl.nodes.push(n);
   if(o.isMesh){
     const wm=identity().makeTranslation(-base.x,-base.y,-base.z).multiply(o.matrixWorld);
     primitive(o,n,wm);
   }
   const children=[];
   for(let i=0;i<o.children.length;i++){
     const k=node(o.children[i],n,ident,i,false,group);if(k!==null)children.push(k);
   }
   if(children.length)n.children=children;
   if(n.mesh===undefined&&!n.children){assert.equal(gl.nodes.length,nID+1);gl.nodes.pop();return null}
   return nID;
 }
 function root(o,ordinal){const idx=node(o,null,null,ordinal,true);if(idx!==null)gl.scenes[0].nodes.push(idx)}
 if(focus){
   root(world.objects.get(focus),0);
   if(flight)for(const [key,g] of world.crewObjects)if(g.userData.onBoard&&g.visible)root(g,Number(key.slice(1)));
 }else world.scene.children.forEach(root);
 assert.equal(report.modules.length,descriptor.activeModules);assert.equal(report.crew.length,descriptor.people);
 if(flight){assert.equal(descriptor.foodKg,3000);assert.equal(report.crew[0],'C113');assert.equal(report.crew.at(-1),'C128')}
 report.bounds={min:bounds.min.toArray(),max:bounds.max.toArray(),size:bounds.getSize(v()).toArray()};
 const cam=new T.PerspectiveCamera();cam.position.fromArray(camera.eye);cam.lookAt(...camera.at);cam.updateMatrixWorld(true);
 gl.cameras.push({name:'Editorial camera',type:'perspective',perspective:{aspectRatio:camera.aspect,yfov:2*Math.atan(18/(camera.mm*camera.aspect)),znear:.025,zfar:4100}});
 gl.scenes[0].nodes.push(gl.nodes.length);
 gl.nodes.push({name:'CAM • '+id,camera:0,translation:camera.eye,rotation:cam.quaternion.toArray(),extras:{role:'Camera',mm:camera.mm,aim:camera.at}});
 gl.extensionsUsed=[...extensions].sort();if(!gl.extensionsUsed.length)delete gl.extensionsUsed;
 if(required.size)gl.extensionsRequired=[...required];
 const bytes=Buffer.from(JSON.stringify(gl)),suffix=pad(bytes.length,32),bin=Buffer.concat(chunks);
 const total=12+8+bytes.length+suffix.length+8+bin.length;
 const file=Buffer.concat([Buffer.from('glTF'),uint(2),uint(total),uint(bytes.length+suffix.length),Buffer.from('JSON'),bytes,suffix,uint(bin.length),Buffer.from('BIN\0'),bin]);
 assert.equal(file.length,total);assert.equal(bin.length,gl.buffers[0].byteLength);
 const name=id+'.glb';writeFileSync(dest+'/assets/'+name,file);
 Object.assign(report,{name,bytes:total,sha256:sha(file),nodes:gl.nodes.length,meshDefinitions:gl.meshes.length,materials:gl.materials.length,accessors:gl.accessors.length,extensions:gl.extensionsUsed||[],definitionCount:unique.size});
 writeFileSync(dest+'/audit/'+id+'-export.json',JSON.stringify(report,null,2)+'\n');
 console.log(JSON.stringify([id,report.nodes,report.drawnTriangles,report.meshDefinitions,report.linkedMeshUses,total]));
}
for(const item of cases)if(!process.argv[3]||process.argv.slice(3).includes(item[0]))encode(item);
world.dispose();
