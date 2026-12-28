// Far terrain for aerial views on every sol. Metres, Y up.
// It is a procedural reconstruction, not an elevation observation.
// The inhabited rectangle and every support triangle are left intact.
function dice(i,j=0){
 let n=Math.imul(i|0,0x1f1f1f1f)^Math.imul(j|0,0x24705a3d)^240919;
 n=Math.imul(n^(n>>>16),0x21f0aaad);n=Math.imul(n^(n>>>15),0x735a2d97);
 return ((n^(n>>>15))>>>0)/4294967296;
}
const mix=(a,b,t)=>a+(b-a)*t,clamp=x=>Math.max(0,Math.min(1,x)),ramp=x=>(x=clamp(x),x*x*(3-2*x));
function n(x,z){
 const i=Math.floor(x),j=Math.floor(z),fx=ramp(x-i),fz=ramp(z-j);
 return mix(mix(dice(i,j),dice(i+1,j),fx),mix(dice(i,j+1),dice(i+1,j+1),fx),fz);
}
function noise(x,z){
 return .531*n(x,z)+.243*n(x*2.11-3,z*2.11)+.132*n(x*4.38,z*4.38+7)+.064*n(x*8.71,z*8.71)+.03*n(x*17.5,z*17.5);
}
function surface(ground){
 // Piecewise linear interpolation of the actual graded, rendered terrain.
 const attr=ground.geometry.attributes.position,d=Math.round(Math.sqrt(attr.count));
 const coord=Array.from({length:d},(_,i)=>attr.getX(i));
 const cell=x=>{let a=0,b=d-1;while(b-a>1){const m=a+b>>1;if(coord[m]<x)a=m;else b=m}return a};
 return (x,z)=>{
  const i=cell(x),j=cell(z),k=j*d+i;
  const a=(x-coord[i])/(coord[i+1]-coord[i]),b=(z-coord[j])/(coord[j+1]-coord[j]);
  return a+b<1?attr.getY(k)*(1-a-b)+a*attr.getY(k+1)+b*attr.getY(k+d)
   :attr.getY(k+d+1)*(a+b-1)+(1-b)*attr.getY(k+1)+(1-a)*attr.getY(k+d);
 };
}
// The inner surveyed polygon is kept intact, including road and pipe margins.
function outside(x,z){
 return Math.max(0,Math.hypot(Math.max(0,-149-x,x-187),Math.max(0,-93-z,z-118)));
}
function mesa(x,z,cx,cz,w,d,h,angle,warp){
 const X=x-cx,Z=z-cz,s=Math.sin(angle),c=Math.cos(angle);
 const a=(X*c-Z*s)/w,b=(X*s+Z*c)/d;
 const u=Math.hypot(a,b)+warp;
 const r=1.1-u,t=clamp(r*1.68);
 return h*(.31*ramp(r*1.65)+.46*ramp((r-.12)*4.1)+.18*ramp((r-.49)*6)+.05*t);
}
function apron(x,z){
 const f=noise(x*.034+13,z*.031-4)-.5,g=noise(x*.009+6,z*.011)-.5;
 const hi=noise(x*.159-2,z*.172+2)-.5;
 const warp=f*.31+g*.24+hi*.068;
 const r=x+Math.sin(z*.027)*12+g*33;
 const m=Math.max(
  mesa(x,z,-171,-274,145,59,38,.38,warp),
  mesa(x,z,-62,-285,82,53,24,.37,warp),
  mesa(x,z,-218,-130,127,51,19,.98,warp),
  mesa(x,z,122,-301,126,62,51,.09,warp),
  mesa(x,z,245,-203,124,85,46,.28,warp),
  mesa(x,z,257,-114,84,54,28,-.22,warp),
  mesa(x,z,11,-396,245,70,46,.013,warp),
  mesa(x,z,-178,106,62,33,12,.23,warp),
  mesa(x,z,213,121,42,21,12,-.91,warp),
  mesa(x,z,-72,153,124,16,5,.03,warp));
 const channel=ramp((Math.abs(r+2+.41*z)-5)/14);
 const h=(m*(.66+.098*channel)+Math.max(0,f*7+g*11+hi)*ramp((outside(x,z)-12)/42))*ramp(outside(x,z)/37);
 const tilt=z*.017+.63*n(x*.018,z*.026);
 const u=h/2.65+tilt;const tier=(Math.floor(u)+ramp((u-Math.floor(u)-.41)*6.3)-tilt)*2.65;
 return Math.max(0,mix(h,tier,.44*ramp(h/2))+Math.min(h*.2,2.42)*(hi+f*.32));
}
function landscape(T,ground,group){
 const height=surface(ground),pos=[],rgb=[],indices=[],dirt=new T.Color(0x99634c),iron=new T.Color(0x682f23),cap=new T.Color(0xc28363),dark=new T.Color(0x513632),color=new T.Color(),toe=new T.Color(0x945440);
 const uv=[];let lowest=1e6,highest=0;
 // The inner edges taper below the true Float32 terrain.
 const N=429,M=352,grid=[];
 for(let j=0;j<=M;j++)for(let i=0;i<=N;i++){
  const u=i/N,v=j/M;
  const x=-330+u*682,z=-401+v*585;
  const k=j*(N+1)+i;
  if(outside(x,z)<2){grid[k]=null;continue}
  const m=apron(x,z)-.555;
  const y=height(x,z)+m;
  const horizon=noise(x*.027,z*.042),rind=n(x*.043+103,z*.031+1);
  const layer=Math.sin((y+2.4*rind+z*.015)*2.14)+.34*Math.sin(y*4.22);
  const t=clamp(.10+.47*horizon+.11*layer+.27*rind);
  color.copy(iron).lerp(dirt,t).lerp(cap,clamp(.14+.31*rind+.14*layer));
  color.lerp(dark,clamp((m-2.6)/8)*(.29+.16*Math.sin(y*1.09+1.81*rind)+.14*horizon));
  color.multiplyScalar(.83+dice(i+203,j)*.31);
  const edge=clamp((m+1)/3.6);
  color.lerp(toe,.83*(1-edge));
  if(m>0){lowest=Math.min(lowest,outside(x,z));highest=Math.max(highest,m)}
  grid[k]={x,y,z,m,r:color.r,g:color.g,b:color.b};
 }
 function id(p){if(p.id===undefined){p.id=pos.length/3;pos.push(p.x,p.y,p.z);rgb.push(p.r,p.g,p.b);uv.push((p.x*.96+p.z*.27)/21,(p.z*.96-p.x*.27)/21)}return p.id}
 for(let j=0;j<M;j++)for(let i=0;i<N;i++){
  const k=j*(N+1)+i,a=grid[k],b=grid[k+1],c=grid[k+N+1],d=grid[k+N+2];
  if(!a||!b||!c||!d||Math.max(a.m,b.m,c.m,d.m)<-.25)continue;
  indices.push(id(a),id(c),id(b),id(b),id(c),id(d));
 }
 const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));geo.setAttribute('color',new T.Float32BufferAttribute(rgb,3));geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setIndex(indices);geo.computeVertexNormals();geo.computeBoundingSphere();
 const material=new T.MeshStandardMaterial({vertexColors:true,roughness:1,metalness:0,map:ground.material.map,bumpMap:ground.material.bumpMap,bumpScale:.179});
 material.onBeforeCompile=s=>{
   s.vertexShader='varying vec3 ledgePoint;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n ledgePoint=position;');
   s.fragmentShader='varying vec3 ledgePoint;\n'+s.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
     float h=ledgePoint.y+.098*ledgePoint.x-.041*ledgePoint.z+1.2*sin(ledgePoint.x*.083+ledgePoint.z*.04);
     float lamella=sin(h*2.53)*.041+sin(h*.74)*.145+sin(h*.25)*.119;
     float fracture=smoothstep(.44,.5,abs(fract(h*.395)-.5));
     float amount=smoothstep(.01,.25,fwidth(ledgePoint.y));
     diffuseColor.rgb*=vec3(.98,.912,.896)*(1.+amount*(lamella-.161*fracture));
    `);
 };
 const ledges=new T.Mesh(geo,material);ledges.castShadow=true;ledges.receiveShadow=true;ledges.name='Arcadia • layered northern mesas';group.add(ledges);
 group.userData.sample=(x,z)=>{
   const ix=(x+330)*N/682,iz=(z+401)*M/585,i=Math.floor(ix),j=Math.floor(iz),u=ix-i,v=iz-j,k=j*(N+1)+i;
   const a=grid[k],b=grid[k+1],c=grid[k+N+1],d=grid[k+N+2];
   if(!a||!b||!c||!d||Math.max(a.m,b.m,c.m,d.m)<-.25)return -Infinity;
   return u+v<1?(1-u-v)*a.y+u*b.y+v*c.y:(u+v-1)*d.y+(1-u)*c.y+(1-v)*b.y;
 };
 return {nearestPositiveVertex:lowest,maximumHeightAboveGrade:highest,triangles:indices.length/3,vertices:pos.length/3};
}
function drifts(T,group,ground){
 const h=surface(ground),seed=133,tint=new T.Color(),first=new T.Color(0x704737),last=new T.Color(0x3b2a25);
 // Wind-scoured block trains and individual detached blocks are true
 // irregular solids with contact to the graded surface, not orientation cards.
 const size=7200,g=new T.DodecahedronGeometry(1,0),p=g.attributes.position;
 for(let i=0;i<p.count;i++){
  const x=p.getX(i),y=p.getY(i),z=p.getZ(i);
  const q=.774+.428*dice(x*100|0,z*100|0);
  p.setXYZ(i,x*q+.21*y,y*.79+(q-.9)*.34,z*q+.11*x);
 }
 g.computeVertexNormals();
 const m=new T.MeshStandardMaterial({roughness:.936,metalness:.068});
 const blocks=new T.InstancedMesh(g,m,size),pose=new T.Object3D();let count=0,nearest=999;
 for(let j=0;j<1500&&count<size;j++){
  const x=-216+476*dice(j,seed),z=-216+373*dice(j,seed+1);
  const scale=.28+2.83*dice(j,seed+2)**2;
  const crags=apron(x,z);
  if(outside(x,z)<4||crags>15)continue;
  for(let k=0;k<23&&count<size;k++){
   const dx=(dice(j*29+k,58)-.5)*26,dz=(dice(j*29+k,59)-.5)*6.2;
   const X=x+dx,Z=z+dz+.22*dx;
   const s=scale*(k===0?1:.095+.8*dice(j*27+k,3)**2.7);
   if(outside(X,Z)<4+s)continue;
   const y=Math.max(h(X,Z),group.userData.sample(X,Z));
   pose.position.set(X,y-.095*s,Z);
   pose.scale.set(s*(.43+dice(k*27+j,3)),s*(.20+.43*dice(j*73+k,82)),s*(.84+.30*dice(k*19+j,103)));
   pose.rotation.set(.72*(dice(j+k,55)-.5),1.5*dice(j+k*89,100),.34*(dice(j+k,16)-.5));
   pose.updateMatrix();blocks.setMatrixAt(count,pose.matrix);
   blocks.setColorAt(count++,tint.copy(first).lerp(last,dice(j*25+k,103)));
   nearest=Math.min(nearest,outside(X,Z));
  }
 }
 blocks.count=count;blocks.castShadow=true;blocks.receiveShadow=true;blocks.name='Arcadia • apron basalt';group.add(blocks);
 return {count,nearest};
}

// Projected coverage is continuous between 120 and 180 m above the datum.
// Use the same deterministic ordered coverage in the colour and shadow passes.
// The fragments drop out in place. No ridge, rock or foundation moves.
function coverage(material,weight){
 const old=material.onBeforeCompile,key=material.customProgramCacheKey();
 material.onBeforeCompile=function(shader,renderer){
   old.call(this,shader,renderer);
   shader.uniforms.apronCoverage=weight;
   shader.fragmentShader='uniform float apronCoverage;\n'+shader.fragmentShader.replace(
     '#include <alphatest_fragment>',`#include <alphatest_fragment>
       if(apronCoverage<1.){
         float threshold=fract(52.982*fract(dot(floor(gl_FragCoord.xy),vec2(.06711056,.00583715))));
         if(threshold>=apronCoverage) discard;
       }`);
 };
 material.customProgramCacheKey=()=>key+'-apron-coverage-v1';
}
// The eastern grading operation changes a few of the apron support triangles.
// Keep both surveys distinct, independent of which the viewer requested first.
export function makeApron(T,scene,ground){
 const surveys=new Map(),weight={value:0};
 let active=null;
 function show(level,graded){
   weight.value=level;
   if(level<=0){if(active){active.visible=false;active.userData.coverage=0}return}
   let group=surveys.get(graded);
   if(!group){
     group=new T.Group();group.name='Arcadia • northern apron';
     group.userData.graded=graded;
     group.userData.ledges=landscape(T,ground,group);
     group.userData.scree=drifts(T,group,ground);
     delete group.userData.sample;
     for(const mesh of group.children){
       mesh.customDepthMaterial=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking});
       coverage(mesh.material,weight);coverage(mesh.customDepthMaterial,weight);
     }
     surveys.set(graded,group);
   }
   if(active!==group){
     if(active)scene.remove(active);
     scene.add(group);active=group;
   }
   group.userData.coverage=level;group.visible=true;
 }
 return {show,dispose(){
   for(const group of surveys.values()){
     for(const mesh of group.children){
       mesh.geometry.dispose();mesh.material.dispose();mesh.customDepthMaterial.dispose();
       if(mesh.isInstancedMesh)mesh.dispose();
     }
     scene.remove(group);
   }
   surveys.clear();active=null;
 }};
}
