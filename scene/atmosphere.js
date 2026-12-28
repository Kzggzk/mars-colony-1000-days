// A deterministic world-space aerosol volume. The visual optical lengths
// are staging choices. They are not measured meteorology or a second power
// simulator. The ledger supplies the daily obscuration and event target.
import {seeded,clamp} from './kit.js';
import {layout} from './layout.js';

const airGLSL=`
uniform highp sampler3D arcField;
uniform float arcDust,arcFlow;
uniform vec2 arcBaffle;
uniform vec3 arcHaze,arcSun;
const vec2 arcWind=vec2(.932953,-.36);
const vec2 arcCross=vec2(.36,.932953);
vec3 arcCoords(vec3 p){
  // Shear leaves a slow bank of dust at the ground. A second, displaced
  // component rolls over the upwind edge of the local switch cabinet.
  float low=exp(-max(0.,p.y)*.51);
  vec2 b=p.xz-arcBaffle;
  float edge=(1.-smoothstep(7.3,10.,abs(b.x)))*exp(-abs(b.y-6.84)*1.3)*low;
  return vec3(dot(p.xz,arcWind)-arcFlow+1.27*low+edge*.77,
    p.y-.92*edge,dot(p.xz,arcCross)+edge*.41);
}
vec2 arcAir(vec3 p){
  vec3 q=arcCoords(p);
  float h=max(0.,p.y);
  float g=texture(arcField,q*vec3(.00182,.00584,.00367)).r;
  float roll=texture(arcField,(q+vec3(arcFlow*.17,1.72*g,-1.35*g))*vec3(.00314,.0146,.0063)).r;
  float filaments=texture(arcField,(q+vec3(arcFlow*.21,1.24*roll,.62*g))*vec3(.0071,.05,.024)).r;
  float aerosol=smoothstep(.17,.87,.64*g+.36*roll);
  float bank=smoothstep(.345,.756,.48*g+.41*roll+.11*filaments);
  float drift=smoothstep(.42,.82,.25*roll+.75*filaments)*(.21+.79*bank);
  // The windward face sheds a low, luminous curl. Its source is the
  // cabinet footprint, so changing cameras never rotates it into view.
  vec2 b=p.xz-arcBaffle;
  float wake=(1.-smoothstep(8.3,12.,abs(b.x)))*exp(-abs(b.y-7.49)*.66);
  float lift=1.-smoothstep(.12,1.06,abs(h-1.24*bank*bank));
  float eddy=(.24+.76*drift)*smoothstep(.23,.68,roll*.46+filaments*.54)*lift;
  float cover=exp(-h*.39);
  float dry=.010+.017*aerosol+cover*(.047*bank+.007*roll);
  float spray=.19*exp(-h*1.36)*drift+wake*.32*eddy;
  return vec2(dry+spray,spray+.032*cover*bank*bank);
}
vec3 arcIntegrate(vec3 rad,vec3 path){
  float r=length(path);
  vec3 dir=path/max(.001,r);
  // Only the foreground requires resolved low-altitude turbulence.
  // Beyond it, suspended dust still removes contrast with distance.
  float metres=min(r,69.);
  float tau=max(0.,r-metres)*.022;
  float stepSize=metres/14.;
  vec3 stepRay=dir*stepSize;
  vec3 p=cameraPosition+stepRay*.5;
  float rim=0.;
  for(int i=0;i<14;i++){
    vec2 volume=arcAir(p)*stepSize;
    rim+=volume.y*exp(-tau);
    tau+=volume.x;
    p+=stepRay;
  }
  float k=arcDust*(.27+.73*arcDust);
  float tr=exp(-tau*k);
  float halo=pow(max(dot(dir,arcSun),0.),5.);
  vec3 light=arcHaze*(.93+.19*halo);
  return rad*tr+light*(1.-tr)+vec3(.284,.175,.103)*rim*k*k;
}
`;
const groundGLSL=`
  vec3 q=arcCoords(cameraPosition+arcPath);
  float broad=texture(arcField,(q+vec3(arcFlow*.19,0.,.15))*vec3(.0027,.019,.0061)).r;
  q.z+=2.28*(broad-.5)+.18*sin(q.x*.73+q.z*.57);
  float ribbons=texture(arcField,q*vec3(.0056,.032,.026)).r;
  float streaks=texture(arcField,(q+vec3(arcFlow*.26,1.,.18*ribbons))*vec3(.0086,.056,.116)).r;
  float tracks=smoothstep(.43,.812,.32*ribbons+.48*broad+.2*streaks);
  float high=arcDust*arcDust;
  gl_FragColor.rgb*=1.-high*(.14+.24*broad);
  gl_FragColor.rgb+=vec3(.135,.067,.036)*high*tracks;
`;
const cellGLSL=`
  vec3 q=arcCoords(cameraPosition+arcPath);
  float ridge=texture(arcField,(q+vec3(arcFlow*.43,.24,.78))*vec3(.0024,.022,.022)).r;
  float coat=arcDust*arcDust*(.09+.185*ridge);
  gl_FragColor.rgb=mix(gl_FragColor.rgb,vec3(.227,.116,.065),coat);
`;
function bind(t,uniforms,style){
  const before=t.onBeforeCompile,key=t.customProgramCacheKey();
  t.customProgramCacheKey=()=>key+'|Arcadia-volume-'+style;
  t.onBeforeCompile=(s,renderer)=>{
    before.call(t,s,renderer);
    Object.assign(s.uniforms,uniforms);
    // mvPosition already includes any instance, skin and parent transforms.
    s.vertexShader='varying vec3 arcPath;\n'+s.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\n arcPath=(vec4(mvPosition.xyz,0.)*viewMatrix).xyz;');
    s.fragmentShader='varying vec3 arcPath;\n'+airGLSL+s.fragmentShader.replace('#include <tonemapping_fragment>',`
      if(arcDust>.00001){
        ${style==='ground'?groundGLSL:style==='cell'?cellGLSL:''}
        gl_FragColor.rgb=arcIntegrate(gl_FragColor.rgb,arcPath);
      }
      #include <tonemapping_fragment>
    `);
  };
}

// The last few centimetres of lofted fines have finite world-space streaks.
// Alpha fades at path ends, by range and by altitude. The ordinary opaque
// depth buffer masks them behind solar racks, cabinets and terrain.
function saltation(T,scene,uniforms){
  const n=30240,rand=seeded(498111),seed=new Float32Array(4*n);
  for(let i=0;i<seed.length;i++)seed[i]=rand();
  const mesh=new T.InstancedBufferGeometry();
  mesh.instanceCount=n;
  mesh.setAttribute('arcSeed',new T.InstancedBufferAttribute(seed,4));
  mesh.setAttribute('position',new T.Float32BufferAttribute([-.5,-.5,0,.5,-.5,0,.5,.5,0,-.5,.5,0],3));
  mesh.setIndex([0,1,2,0,2,3]);
  const mat=new T.ShaderMaterial({uniforms,transparent:true,depthWrite:false,side:T.DoubleSide,forceSinglePass:true,
    vertexShader:`
      uniform float arcDust,arcFlow;
      uniform vec2 arcBaffle;
      attribute vec4 arcSeed;
      varying vec2 st;
      varying float alpha;
      void main(){
        vec2 wind=vec2(.932953,-.36);
        float speed=.53+.68*arcSeed.w;
        vec2 w=mod(arcSeed.xy*vec2(424.,300.)+arcFlow*speed*wind,vec2(424.,300.))-vec2(202.,130.);
        vec2 b=w-arcBaffle;
        float edge=(1.-smoothstep(7.3,10.,abs(b.x)))*exp(-abs(b.y-6.84)*1.35);
        float crest=sin(arcFlow*.53+134.*arcSeed.x+63.*arcSeed.y);
        float lift=.055+pow(arcSeed.z,3.7)*(5.41+.86*crest)+.135*crest*crest+edge*(.69+.35*crest);
        vec3 p=vec3(w.x,lift,w.y);
        vec3 d=p-cameraPosition;
        float r=length(d);
        float variation=.62+.38*sin(w.y*.41+w.x*.23-.71*arcFlow);
        alpha=(1.-smoothstep(31.,69.,r))*smoothstep(.91,3.7,r)*(.16+.29*variation)*arcDust*arcDust;
        vec3 along=vec3(wind.x,.059*crest+edge*.47,wind.y);
        vec3 normal=normalize(cross(d,along)+vec3(.00001));
        p+=along*position.x*(.088+.326*arcSeed.w)+normal*position.y*(.014+.027*arcSeed.y);
        gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
        st=position.xy*2.;
      }`,
    fragmentShader:`
      varying vec2 st;
      varying float alpha;
      void main(){
        float a=max(0.,1.-dot(st,st));
        gl_FragColor=vec4(vec3(.585,.315,.155),alpha*a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  });
  const veil=new T.Mesh(mesh,mat);veil.name='Arcadia • windblown surface grains';
  veil.frustumCulled=false;veil.visible=false;veil.raycast=()=>{};scene.add(veil);
  return {veil,dispose(){mesh.dispose();mat.dispose()}};
}

export function installAtmosphere(T,scene,mats,sky,state){
  const rng=seeded(113701),n=64,field=new Uint8Array(n*n*n);
  for(let i=0;i<field.length;i++)field[i]=Math.floor(rng()*256);
  const tex=new T.Data3DTexture(field,n,n,n);tex.format=T.RedFormat;
  tex.minFilter=tex.magFilter=T.LinearFilter;tex.wrapS=tex.wrapT=tex.wrapR=T.RepeatWrapping;
  tex.unpackAlignment=1;tex.needsUpdate=true;
  const u={arcField:{value:tex},arcDust:sky.dust,arcFlow:{value:0},arcSun:sky.sunDir,
    arcHaze:sky.haze,arcBaffle:{value:new T.Vector2()}};
  const hooked=new Set();
  const add=(material,type='solid')=>{
    if(!material||hooked.has(material)||!material.fog||!(material.isMeshStandardMaterial||material.isMeshBasicMaterial))return;
    bind(material,u,type);hooked.add(material);
  };
  for(const m of Object.values(mats))add(m,m===mats.cell?'cell':'solid');
  scene.traverse(o=>{if(o.isMesh)add(o.material,o.name==='Arcadia • procedural basalt / regolith'?'ground':'solid')});
  const grains=saltation(T,scene,u);
  const events=(state?.events||[]).filter(e=>e.kind==='storm');
  return {
    update(day,t,dust){
      u.arcFlow.value=5.84*t+.91*Math.sin(1.17*t)+.24*Math.sin(3.23*t);
      const event=events.find(e=>day.sol>=e.start&&day.sol<=e.end+1);
      const origin=event&&layout[event.targets[0]];
      u.arcBaffle.value.set(origin?.x??999,origin?.z??999);
      grains.veil.visible=dust>.00001;
    },
    dispose(){grains.dispose();tex.dispose();hooked.clear()}
  };
}
