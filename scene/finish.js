// Fixed exterior coatings, regolith and contact irradiance. The same
// installer serves film, realtime exploration, comparison and free cameras.
// A restores the original material references. B is the production finish.
function texture(T){
 const n=768,pix=new Uint8Array(n*n*4);
 let seed=39017;const rnd=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
 const levels=[3,6,12,24,48,96,192,384].map(d=>({d,a:Float32Array.from({length:d*d},()=>rnd()-.5)}));
 const s=x=>x*x*(3-2*x);
 const v=(o,u,w)=>{const {d,a}=o,x=u*d,y=w*d,i=x|0,j=y|0,p=(i+1)%d,q=(j+1)%d,r=s(x-i),t=s(y-j);
   return (a[j*d+i]*(1-r)+a[j*d+p]*r)*(1-t)+(a[q*d+i]*(1-r)+a[q*d+p]*r)*t;};
 const byte=x=>Math.max(0,Math.min(255,Math.round((x+.5)*255)));
 for(let j=0;j<n;j++)for(let i=0;i<n;i++){
   const x=i/n,y=j/n,k=(j*n+i)*4;
   let cloud=0,rubble=0;
   for(let l=0;l<levels.length;l++){
    const z=v(levels[l],x,y);cloud+=z*[.48,.32,.22,.18,.13,.09,.063,.048][l];if(l>1)rubble+=z*(.42-.029*l);
   }
   pix[k]=byte(cloud*1.22);pix[k+1]=byte(rubble*.87);pix[k+2]=byte((rnd()-.5)*.78+.22*rubble);
   pix[k+3]=rnd()<.017?Math.round(rnd()*255):0;
 }
 const t=new T.DataTexture(pix,n,n);t.name='Milled ceramic • multi-scale field';t.wrapS=t.wrapT=T.RepeatWrapping;t.magFilter=T.LinearFilter;t.minFilter=T.LinearMipmapLinearFilter;t.generateMipmaps=true;t.anisotropy=4;t.needsUpdate=true;return t;
}
const common=`
 varying vec3 fmM;varying vec3 fmW;varying vec3 fmN;varying float fmMask;
 uniform sampler2D fmAtlas;
 uniform sampler2D fmContact;
 uniform float fmStrength;
 float fmLine(float value,float width){
   float aa=max(fwidth(value)*.70,.00003);
   return (1.-smoothstep(max(0.,width-aa),width+aa,abs(value)))*min(1.,width/max(aa,.00001)*1.5);
 }
 float fmSpacing(float q,float pitch){return abs(fract(q/pitch+.5)-.5)*pitch;}
 vec2 fmProject(vec3 p){return vec2(p.x-.383*p.z+.087*p.y,p.y-.631*p.z+.127*p.x);}
 // World axes locate the immobile dust streaks. Fine abrasions remain fixed
 // to the local coating even on convex forms. All fields are mip filtered.
 vec3 fmBump(vec3 curr,float height,vec3 viewPt){
   vec3 sx=dFdx(-viewPt),sy=dFdy(-viewPt);
   vec3 r1=cross(sy,curr),r2=cross(curr,sx);
   float det=dot(sx,r1);vec3 slope=(r1*dFdx(height)+r2*dFdy(height))*sign(det)/max(abs(det),1e-12);
   return normalize(curr-slope/max(1.,length(slope)*3.65));
 }`;
const start=`
 vec3 fmU=normalize(fmN);
 vec2 fmA=fmProject(fmW);
 vec2 fmB=fmProject(fmM);
 vec4 fmLarge=texture2D(fmAtlas,fmA*.122+vec2(.231,.082));
 vec4 fmMid=texture2D(fmAtlas,fmB*.446+fmW.xz*.052+vec2(.46,.11));
 vec4 fmFine=texture2D(fmAtlas,fmB*2.156+vec2(.71,.05));
 float fmCoarse=fmLarge.r-.5;
 float fmPowder=fmMid.r-.5;
 float fmGrain=fmFine.g-.5;
 float fmRelief=0.;
 float fmRough=0.;
 float fmAO=1.;
 float fmWeight=fmStrength*smoothstep(.60,.999,fmMask);
 vec3 fmTone=diffuseColor.rgb;
`;
const hardware=`
 float rise=1.-smoothstep(.15,2.11,fmW.y);
 float top=max(0.,fmU.y);
 float speck=fmMid.a*.40+fmFine.a*.49;
 float fade=.074+.055*top+.23*rise;
 float field=clamp(.54+fmCoarse*.76+fmPowder*.40,.08,.99);
 float mottling=fmCoarse*.154+fmPowder*.114+fmGrain*.115+(fmFine.b-.5)*.055;
 fmTone=mix(fmTone,vec3(.37,.164,.086),fade*field);
 fmTone*=clamp(1.+mottling-speck*.34,.62,1.25);
 fmAO*=1.-rise*.24;
 fmRelief=.00066*fmPowder+.000119*fmGrain-.000119*speck+.000041*(fmFine.b-.5);
 fmRough=.048+fmPowder*.18+fmGrain*.16+field*rise*.055;
`;
const ceramic=`
 // Coordinates use the actual pressure shell radius and transverse band stations.
 float fmR=length(fmM.yz-vec2(3.052,0.));
 float shell=(1.-smoothstep(.04,.085,abs(fmR-2.981)))*(1.-smoothstep(6.80,6.94,abs(fmM.x)));
 float angle=atan(fmM.y-3.052,abs(fmM.z)+.000001);
 float tangent=angle*2.981;
 float bandX=abs(fmM.x);
 float shore=min(min(abs(bandX-1.91),abs(bandX-4.25)),abs(bandX-6.67));
 float lip=max(0.,shore-.095);
 float seam=fmSpacing(tangent+.085,1.338);
 float divX=min(abs(bandX-3.08),abs(bandX-5.46));
 float hair=fmLine(seam,.009)+fmLine(divX,.006);
 float reveal=fmLine(seam-.017,.003)+fmLine(divX-.016,.003);
 float rim=exp(-lip*19.)*(1.-smoothstep(.095,.12,lip));
 float dotX=fmSpacing(fmM.x,.269);
 float clasp=fmLine(length(vec2(dotX,seam-.035)),.009);
 float latch=fmLine(length(vec2(shore-.142,fmSpacing(tangent,.26))),.012);
 float panelShift=sin(floor((tangent+.085)/1.338)*1.19+floor((fmM.x+1.17)/2.34)*1.77+floor((fmW.z-fmM.z)/8.+.5)*.55);
 float fx=min(abs(bandX-3.25),abs(bandX-5.30));
 float edgeX=max(0.,fx-.695);
 float edgeY=max(0.,abs(fmM.y-2.78)-.52);
 float windowShadow=exp(-10.7*length(vec2(edgeX,edgeY)))*fmWindows;
 float rain=(1.-smoothstep(.04,.16,abs(fx-.66)))*(1.-smoothstep(.7,1.55,2.34-fmM.y))*step(fmM.y,2.36)*fmWindows;
 float dustRun=clamp(.58+fmCoarse+.48*fmPowder,.1,1.);
 fmTone*=1.-shell*(.34*windowShadow+.115*rain*dustRun+.121*rim*field);
 fmAO*=1.-shell*(.41*windowShadow+.115*rain*dustRun);
 float sink=exp(-seam*12.6)*(.67+.33*fmLarge.r);
 float ash=(.163*rim+.071*sink+.048*panelShift+(.055+.08*fmLarge.g)*max(fmU.y,0.))*shell;
 fmTone=mix(fmTone,vec3(.31,.144,.062),ash);
 fmTone*=1.-clamp((hair*.54-reveal*.096+rim*.275+clasp*.27+latch*.48)*shell,-.13,.76);
 fmAO*=1.-shell*(rim*.28+sink*.08);
 fmRelief+=shell*(.00097*fmCoarse-.00168*hair+.00071*reveal-.00088*rim+.0004*(clasp+latch));
 fmRough+=shell*(.064*panelShift+.134*sink);
`;
const tent=`
 float arc=atan(fmM.x,fmM.z+.000001);
 float gore=abs(sin(8.*arc))*length(fmM.xz)/8.;
 float radial=length(vec2(length(fmM.xz)/5.57,(fmM.y-1.56)/4.35));
 float skin=(1.-smoothstep(.035,.085,abs(radial-1.)))*smoothstep(1.62,1.72,fmM.y);
 float load=exp(-gore*8.);
 float warp=sin(fmM.y*17.9+fmCoarse*2.)*load;
 float joint=fmLine(gore-.087,.008);
 fmTone*=1.-skin*(.21*load+.35*joint+.041*warp+.055*sin(arc*16.));
 fmAO*=1.-.31*load*skin;
 fmRelief+=skin*(.0047*warp-.0023*joint-.012*load);
`;
const pad=`
 float radius=length(fmM.xz);
 float az=atan(fmM.z,fmM.x+.000001);
 float plume=exp(-radius*.23);
 float rays=.48+.25*sin(az*23.+fmMid.r*1.2)+.24*sin(az*47.+fmLarge.r*3.12);
 float at=abs(sin(az*12.))*radius/12.;
 float radial=fmSpacing(radius-.072,2.051);
 float seam=max(fmLine(at,.018),fmLine(radial,.014))*smoothstep(.58,1.81,radius);
 float seamLip=fmLine(radial-.035,.010);
 float scoured=exp(-abs(radius-5.27)*1.11);
 float grit=clamp(.36+.35*fmCoarse+.52*fmPowder+.154*rays+.19*scoured,.01,.98);
 fmTone*=1.+fmCoarse*.31+fmPowder*.26+fmGrain*.21-plume*(.40+.28*rays)-.44*seam+.11*seamLip+scoured*.12;
 fmTone=mix(fmTone,vec3(.31,.153,.082),grit*(.20+.21*smoothstep(9.85,15.8,radius)));
 fmRelief+=.00183*fmMid.g+.00052*fmGrain+.00102*fmPowder-.0029*seam+.00062*seamLip;
 fmRough+=.065*seam-.1*scoured+.07*grit;
 fmAO*=1.-.27*seam;
`;
const regolith=`
 vec2 p=fmW.xz;
 vec4 dr=texture2D(fmAtlas,vec2(p.x*.0075+p.y*.002,p.y*.019-p.x*.004));
 vec4 run=texture2D(fmAtlas,vec2(p.x*.044,p.y*.53-p.x*.123));
 float windShadow=abs(dr.g-.46);
 float t=p.y*.992-p.x*.273+(dr.r-.5)*2.31+fmCoarse*.31;
 float freq=fwidth(t);
 float cover=texture2D(fmContact,(p+vec2(170.,112.))/vec2(384.,256.)).r;
 fmAO*=1.-.58*cover;
 fmTone*=1.-cover*(.22+.15*fmLarge.r);
 fmTone=mix(fmTone,vec3(.253,.103,.047),.057*cover);
 float ripple=(sin(t*17.2+run.g*.44)+.35*sin(t*34.4+run.g*.88))*(1.-smoothstep(.038,.165,freq));
 float ribbon=(1.-smoothstep(.017,.12,windShadow));
 float spray=clamp((dr.r-.54)*1.4+run.r*.53,.0,.94);
 float slip=.17*spray+.098*ribbon+.054*fmLarge.g;
 float dust=dr.r-.5;
 fmTone*=max(.55,1.+dust*.45+(dr.g-.5)*.31+.22*fmCoarse+.16*fmPowder+.11*fmGrain+(run.r-.5)*.117+.064*ripple*spray);
 fmTone=mix(fmTone,vec3(.31,.139,.074),.51*slip);
 fmTone=mix(fmTone,vec3(.065,.042,.03),.18*max(0.,.45-dr.g)+.067*fmMid.a);
 fmRelief=.0041*fmPowder+.00071*fmGrain+.0034*ripple*spray+.0031*run.g+.012*dr.g;
 fmRough=-.12*spray;
`;
const end=`
 diffuseColor.rgb=mix(diffuseColor.rgb,max(vec3(.00001),fmTone),fmWeight);
 fmRelief*=fmWeight;
 fmAO=clamp(1.+(fmAO-1.)*fmWeight,.39,1.);
`;
function patch(T,original,kind,u){
 const material=original.clone(),code=kind==='land'?regolith:hardware+(kind==='wall'||kind==='lab'?('float fmWindows='+(kind==='wall'?'1.':'0.')+';'+ceramic):kind==='canopy'?tent:kind==='pad'?pad:'');
 material.name=original.name;material.customProgramCacheKey=()=>original.customProgramCacheKey()+'|fixed-grain-3|'+kind;
 material.onBeforeCompile=(shader,renderer)=>{
  original.onBeforeCompile.call(original,shader,renderer);
  Object.assign(shader.uniforms,u);
  shader.vertexShader='varying vec3 fmM;varying vec3 fmW;varying vec3 fmN;varying float fmMask;\n'+(kind==='land'?'':'attribute float fmEligible;\n')+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nfmM=position;fmW=(modelMatrix*vec4(position,1.)).xyz;fmN=normal;fmMask='+(kind==='land'?'1.':'fmEligible')+';');
  shader.fragmentShader=common+shader.fragmentShader.replace('#include <roughnessmap_fragment>',start+code+end+'\n#include <roughnessmap_fragment>\nroughnessFactor=clamp(roughnessFactor+fmRough*fmWeight,.08,1.);')
    .replace('#include <normal_fragment_maps>','#include <normal_fragment_maps>\nnormal=mix(normal,fmBump(normal,fmRelief,vViewPosition),step(.00001,fmWeight));')
    .replace('#include <aomap_fragment>','#include <aomap_fragment>\nreflectedLight.indirectDiffuse*=fmAO;reflectedLight.indirectSpecular*=fmAO;');
 };
 return material;
}
function identify(T,mesh,id,container){
 const m=mesh.material,par=mesh.parent;
 if(!m?.isMeshStandardMaterial||!m.vertexColors||m.transparent||mesh.isInstancedMesh||!mesh.geometry.index)return;
 const exact=m.metalness===.19||m.metalness===.73;
 const pad=id[0]==='D'&&par===container&&m.metalness===.03;
 if(!pad&&!exact)return;
 if(id[0]==='D'&&!pad)return;
 const latch=id==='T01'&&par.parent?.name==='T01 • latch'&&/escutcheon|keeper|slide guide|bezel/i.test(par.name);
 if(!(par===container||par.parent===container&&!par.name||latch))return;
 const pos=mesh.geometry.attributes.position,colors=mesh.geometry.attributes.color,idx=mesh.geometry.index;
 if(!colors)return;
 const a=new T.Vector3(),b=a.clone(),c=a.clone(),mask=new Uint8Array(pos.count);
 const codes=(pad?[0x766e65,0x615955]:[0xe3ded2,0xc9c3b6,0x938b7f,0x728087,0xa6babe]).map(h=>new T.Color(h));
 let count=0,maxX=0;
 for(let i=0;i<idx.count;i+=3){
   const j=idx.getX(i),k=idx.getX(i+1),l=idx.getX(i+2);
   if(!codes.some(x=>Math.abs(x.r-colors.getX(j))+Math.abs(x.g-colors.getY(j))+Math.abs(x.b-colors.getZ(j))<1e-5))continue;
   a.fromBufferAttribute(pos,j);b.fromBufferAttribute(pos,k);c.fromBufferAttribute(pos,l);
   if(pad&&(a.y<.200||Math.abs(a.y-c.y)>.0001))continue;
   if(b.sub(a).cross(c.sub(a)).length()<(latch?.0011:pad?.0016:.018))continue;
   maxX=Math.max(maxX,Math.abs(a.x));mask[j]=mask[k]=mask[l]=1;count++;
 }
 if(!count)return;
 const kind=pad?'pad':/^[HL]/.test(id)&&par!==container&&maxX>6.5?(id[0]==='H'?'wall':'lab'):id[0]==='T'&&par!==container&&maxX>3?'canopy':'fixed';
 return {kind,mask,count};
}
// Surface irradiance falloff outside real commissioned plinths. Evaluate
// signed distances in metres. The red texture contains a scalar factor only,
// computed from the current state. It has no colour or baked shadow direction.
function groundOcclusion(T,world){
 const W=1920,H=1280,a=new Uint8Array(W*H),tex=new T.DataTexture(a,W,H,T.RedFormat);
 tex.name='Local plinth visibility';tex.format=T.RedFormat;tex.minFilter=tex.magFilter=T.LinearFilter;
 tex.wrapS=tex.wrapT=T.ClampToEdgeWrapping;tex.needsUpdate=true;
 let prev='';
 const sizes={T:[5.87,5.87,true],H:[7.42,3.56],L:[7.42,3.56],D:[16.75,16.75,true],I:[7.82,4.47],P:[9.94,1.87],O:[7.93,4.40],G:[8,5.0]};
 function cover(x,z,w,d,circle=false,weight=1){
   const ix=5*(x+170),iz=5*(z+112);
   for(let j=Math.max(0,Math.floor(iz-d*5-10));j<Math.min(H,Math.ceil(iz+d*5+10));j++)for(let i=Math.max(0,Math.floor(ix-w*5-10));i<Math.min(W,Math.ceil(ix+w*5+10));i++){
     const dx=Math.abs((i+.5-ix)/5),dz=Math.abs((j+.5-iz)/5);
     const r=Math.max(0,circle?Math.hypot(dx,dz)-w:Math.hypot(Math.max(0,dx-w),Math.max(0,dz-d)));
     const val=(.68*Math.exp(-r*5.22)+.32*Math.exp(-r*1.72))*weight;
     a[j*W+i]=Math.max(a[j*W+i],Math.round(val*255));
   }
 }
 return {tex,update(day){
  const key=day.active.join('-');if(key===prev)return;
  prev=key;a.fill(0);
  for(const id of day.active){
   const q=world.objects.get(id),size=sizes[id[0]];if(!q||!size)continue;
   const x=q.position.x,z=q.position.z;
   cover(x,z+(id[0]==='P'?5.08:0),...size);
   if('THL'.includes(id[0]))cover(x,z+(id==='T01'?5.94:4.64),1.68,1.41);
   if(id[0]==='P')for(const u of [-9.27,-5.27,-1.27,1.27,5.27,9.27])for(const v of [-4.922,.285])cover(x+u,z+v,.35,.35,true,.64);
  }
  tex.needsUpdate=true;
 }};
}
export function installFinish(T,world,initial){
 const {scene}=world,contacts=groundOcclusion(T,world),tex=texture(T),u={fmContact:{value:contacts.tex},fmAtlas:{value:tex},fmStrength:{value:0}},changes=[],masks=new Set(),materials=new Map(),totals={};
 const table={},registered=new Set();
 let variant='A',last=null;
 function add(mesh,kind,mask,count){
   const m=mesh.material,key=m.uuid+kind;
   if(!materials.has(key))materials.set(key,patch(T,m,kind,u));
   if(mask){mesh.geometry.setAttribute('fmEligible',new T.Uint8BufferAttribute(mask,1));masks.add(mesh.geometry)}
   const finished=materials.get(key);
   changes.push({mesh,original:m,finished});
   if(variant==='B')mesh.material=finished;
   const item=totals[kind]??={meshes:0,eligibleFaces:0,bytes:0};
   item.meshes++;item.eligibleFaces+=count;item.bytes+=mask?.length||0;
 }
 function register(){
  for(const [id,g] of world.objects){
   if(registered.has(g))continue;
   registered.add(g);
  g.traverse(mesh=>{
    if(!mesh.isMesh)return;
    const info=identify(T,mesh,id,g);if(!info)return;
    add(mesh,info.kind,info.mask,info.count);table[id]=(table[id]||0)+info.count;
  });
 }
 }
 register();
 const land=scene.getObjectByName('Arcadia • procedural basalt / regolith');
 add(land,'land',null,land.geometry.index.count/3);
 function set(which){
   if(which!=='A'&&which!=='B')throw Error('Unknown finish. Choose A or B.');
   if(which===variant)return;
   variant=which;
   u.fmStrength.value=which==='B'?.88:0;
   for(const {mesh,original,finished} of changes){
     const target=which==='A'?original:finished;
     if(mesh===land)target.color.copy(mesh.material.color);
     mesh.material=target;
   }
   if(last&&variant==='B')contacts.update(last);
 }
 function sync(day){
   last=day;
   if(registered.size!==world.objects.size)register();
   if(variant==='B')contacts.update(day);
 }
 set(initial);
 return {set,sync,current:()=>variant,
   report(){return {strength:u.fmStrength.value,programVariants:materials.size,textureMipBytes:Math.ceil(768*768*4*4/3)+1920*1280,totals,sites:Object.keys(table).length}},
   dispose(){
     set('A');contacts.tex.dispose();
     for(const m of materials.values())m.dispose();
     for(const g of masks)g.deleteAttribute('fmEligible');
     tex.dispose();
   }
 };
}
