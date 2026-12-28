import {makeApron} from './apron.js';
import {seeded,clamp,smooth,PI,TWO} from './kit.js';

// No source photographs. Elevation, grains, dunes and erosional ridges are
// deterministic functions of metre coordinates, shared by rocks and footings.
const grid = (x,z)=>{
  let n=Math.imul(x|0,0x1f1f1f1f)^Math.imul(z|0,0x24705a3d)^240919;
  n=Math.imul(n^(n>>>16),0x21f0aaad);n=Math.imul(n^(n>>>15),0x735a2d97);
  return ((n^(n>>>15))>>>0)/4294967296;
};
const lerp=(x,y,s)=>x+(y-x)*s;
function noise(x,z,period=0){
  let i=Math.floor(x),j=Math.floor(z);
  const f=smooth(x-i),g=smooth(z-j);
  const ix=period?(i%period+period)%period:i,jz=period?(j%period+period)%period:j;
  const x1=period?(ix+1)%period:ix+1,z1=period?(jz+1)%period:jz+1;
  return lerp(lerp(grid(ix,jz),grid(x1,jz),f),lerp(grid(ix,z1),grid(x1,z1),f),g);
}
// The eastern utility belt borders the crater at (234,117). Once the first
// east feeder has been commissioned, a compacted bench carries the apron,
// power sites and service routes. Blend its shoulders into the original rim.
export function easternBench(x,z){
  const strip=Math.hypot(Math.max(0,136-x,x-192),Math.max(0,24-z,z-52))-23;
  const apron=Math.hypot(x-126,z-95)-25;
  const access=Math.hypot(Math.max(0,107-x,x-127),Math.max(0,51-z,z-96))-8;
  // Buffers include the terrain tessellation around the old P04 and P05
  // foundations. No pre-existing installation is moved when the bench opens.
  const clear=smooth((x-98)/7)*smooth((Math.hypot(x-108,z-24)-17.8)/3.5);
  return clear*(1-smooth(Math.min(strip,apron,access)/22));
}
function relief(x,z,graded=false){
  const r=Math.hypot(x-15,(z-10)*1.22),edge=smooth((r-189)/126);
  const f=noise(x*.049,z*.049)-.5,g=noise(x*.009,z*.009)-.5;
  const d=Math.sin(.72*x+.33*z+f*3.4);
  const plain=(.031*f+.017*g+.008*d);
  const near=(g*9+f*1.9+d*.13+noise(.001*x,.004*z)*6-2);
  const plateau=smooth((noise(x*.0039,z*.0041)-.52)/.157);
  const far=smooth((r-311)/363)*(17+Math.max(-10,noise(.0045*x,.0045*z)*62-24)+plateau*38+g*35+f*7.8);
  const stratified=far*.62+Math.round(far*.38/2.2)*2.2;
  let elevation=plain+edge*near+stratified;
  for(const [cx,cz,rad,h] of [[-208,-119,58,4],[141,-174,32,3],[234,117,96,5.3],[-94,218,47,5]]){
    const t=Math.hypot(x-cx,z-cz)/rad;
    if(t<1.55)elevation+=h*(Math.exp(-((t-1)**2)*31)-smooth((1.03-t)*4)*.69)*(1+.32*f);
  }
  return graded?lerp(elevation,plain*.075,easternBench(x,z)):elevation;
}
function grain(T){
  const n=512,data=new Uint8Array(n*n*4),bump=new Uint8Array(n*n),rnd=seeded(240919);
  for(let j=0;j<n;j++)for(let i=0;i<n;i++){
    const a=j*n+i,u=i/n,v=j/n;
    const patch=noise(4*u,4*v,4),wav=noise(11*u,11*v,11);
    const ripple=Math.sin(TWO*(7*u+3*v+patch*.83+wav*.17));
    const rib=Math.sin(TWO*(64*u+23*v+patch*5+wav));
    const fine=noise(59*u,59*v,59),grain=rnd()-.5;
    const pebble=grain>.457?-.085:0;
    const pattern=.825+.128*patch+.068*wav+.049*ripple*patch+.04*rib*wav+.09*fine+.138*grain+pebble;
    data[4*a]=clamp(233*pattern,0,255); data[4*a+1]=clamp(231*pattern,0,255);data[4*a+2]=clamp(228*pattern,0,255);data[4*a+3]=255;
    bump[a]=clamp(116+40*ripple*patch+26*rib*wav+48*grain+17*fine-pebble*330,0,255);
  }
  const tex=new T.DataTexture(data,n,n),height=new T.DataTexture(bump,n,n,T.RedFormat);
  for (const t of [tex,height]){t.wrapS=t.wrapT=T.RepeatWrapping;t.magFilter=T.LinearFilter;t.minFilter=T.LinearMipmapLinearFilter;t.generateMipmaps=true;t.anisotropy=4;t.needsUpdate=true}
  tex.colorSpace=T.SRGBColorSpace;
  return {tex,height};
}
function buildLand(T,scene){
  const geo=new T.BufferGeometry(),p=[],n=[],uv=[],indices=[],col=[];
  const N=296,idx=N+1,hot=new T.Color(0xba7855),cold=new T.Color(0x805240),rock=new T.Color(0x603e31);
  const c=new T.Color();
  const remap=t=>t*305+Math.sign(t)*Math.pow(Math.abs(t),6)*972;
  for(let j=0;j<=N;j++)for(let i=0;i<=N;i++){
    const x=remap(i*2/N-1),z=remap(j*2/N-1),y=relief(x,z);
    const region=noise(.019*x,.019*z)*.372+.251*noise(.064*x,.064*z)+.287*noise(.0027*x,.005*z)+.09*noise(.291*x,.288*z);
    c.copy(hot).lerp(cold,smooth((region-.197)*1.41));
    const crust=smooth((y-6)/28);
    c.lerp(rock,crust*(.49+.285*Math.sin(y*1.252)+.118*Math.sin(y*.513)));c.multiplyScalar(.856+.269*noise(x*.31,z*.31));
    col.push(c.r,c.g,c.b);p.push(x,y,z);uv.push((x*.96+z*.27)/21+noise(.027*x,.024*z)*.23,(z*.96-x*.27)/21+noise(.036*x,.028*z)*.21);
    if(i<N&&j<N){const a=j*idx+i;indices.push(a,a+idx,a+1,a+1,a+idx,a+idx+1)}
  }
  geo.setAttribute('position',new T.Float32BufferAttribute(p,3));geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
  geo.setAttribute('color',new T.Float32BufferAttribute(col,3));geo.setIndex(indices);geo.computeVertexNormals();
  const {tex,height}=grain(T),cavity={value:new T.Vector3(0,0,-1)};
  const surfaceMask=new T.Float32BufferAttribute(new Float32Array(p.length/3),1);
  geo.setAttribute('levelled',surfaceMask);
  const mat=new T.MeshStandardMaterial({map:tex,bumpMap:height,bumpScale:.038,roughness:1,metalness:0,vertexColors:true});
  // A local cut through the surface only when the shelter inspector requests it.
  mat.onBeforeCompile=(s)=>{
    s.uniforms.cavity=cavity;
    s.vertexShader='attribute float levelled; varying float bench; varying vec2 marsXZ;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n marsXZ=position.xz;bench=levelled;');
    s.fragmentShader='varying float bench; varying vec2 marsXZ; uniform vec3 cavity;\n'+s.fragmentShader.replace('#include <clipping_planes_fragment>','#include <clipping_planes_fragment>\n if(distance(marsXZ,cavity.xy)<cavity.z)discard;');
    // The scraper leaves broad overlapping blade passes and paired wheel
    // treads on exposed parent material. Blend narrow grooves out at distance.
    s.fragmentShader=s.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
      if(bench>0.0){
        float along=marsXZ.x, crossway=marsXZ.y;
        float bed=crossway+.092*sin(along*.139+crossway*.025)+.054*sin(along*.054);
        float pass=(bed+1.67)/3.94;
        float fade=1.0-smoothstep(.29,1.,fwidth(bed));
        float wheel=abs(abs(fract(pass)-.5)-.294)*3.94;
        float groove=1.-smoothstep(.065,.20,wheel);
        float seam=1.-smoothstep(.039,.245,abs(fract(pass+.5)-.5)*3.94);
        float rolling=.97+.053*sin(floor(pass)*89.43)+.035*sin(.23*along+4.2*floor(pass));
        float mixGrain=(.038*sin(8.21*bed+sin(along*.67))+.027*sin(along*17.9+crossway))*(1.-smoothstep(.08,.32,fwidth(along)));
        float density=rolling+mixGrain-fade*(.185*groove+.162*seam);
        vec3 excavated=(diffuseColor.rgb*vec3(1.225,1.55,1.75)+vec3(.036,.018,.009))*density;
        diffuseColor.rgb=mix(diffuseColor.rgb,excavated,smoothstep(.08,.97,bench));
      }
    `);
  };
  const mesh=new T.Mesh(geo,mat);mesh.receiveShadow=true;mesh.name='Arcadia • procedural basalt / regolith';scene.add(mesh);
  // Local support query reads the rendered Float32 triangles. Re-evaluating
  // the continuous noise field would be wrong between tessellation samples.
  const position=geo.attributes.position;
  const cell=q=>{
    let lo=0,hi=N;
    while(hi-lo>1){
      const mid=(hi+lo)>>1;
      if(position.getX(mid)<=q)lo=mid;else hi=mid;
    }
    return lo;
  };
  function support(x,z){
    const i=cell(x),j=cell(z),nearby=[],corner=a=>new T.Vector3().fromBufferAttribute(position,a);
    for(let v=Math.max(0,j-2);v<=Math.min(N-1,j+2);v++)for(let u=Math.max(0,i-2);u<=Math.min(N-1,i+2);u++){
      const a=v*idx+u;
      for(const sign of [1,-1]){
        const k=sign>0?a:a+idx+1;
        nearby.push(new T.Triangle(corner(k),corner(k+idx*sign),corner(k+sign)));
      }
    }
    return nearby;
  }
  const excavation=[];
  for(let i=0;i<position.count;i++){
    const x=position.getX(i),z=position.getZ(i);
    if(easternBench(x,z)>0)excavation.push([i,position.getY(i),relief(x,z,true),easternBench(x,z)]);
  }
  function grade(enabled){
    for(const [i,raw,bed,blend] of excavation){
      position.setY(i,enabled?bed:raw);surfaceMask.setX(i,enabled?blend:0);
    }
    surfaceMask.needsUpdate=true;
    position.needsUpdate=true;geo.computeVertexNormals();
  }
  return {mesh,cavity,support,grade,dispose(){geo.dispose();mat.dispose();tex.dispose();height.dispose()}};
}
function stones(T,scene,cavity){
  const meshes=[],rnd=seeded(576294),d=new T.Object3D(),c=new T.Color(),lo=new T.Color(0x493833),hi=new T.Color(0xa7775a);
  const mat=new T.MeshStandardMaterial({roughness:.91,metalness:.04});
  mat.onBeforeCompile=s=>{
    s.uniforms.cavity=cavity;
    s.vertexShader='varying vec2 pebbleXZ;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n pebbleXZ=(instanceMatrix*vec4(position,1.)).xz;');
    s.fragmentShader='varying vec2 pebbleXZ; uniform vec3 cavity;\n'+s.fragmentShader.replace('#include <clipping_planes_fragment>','#include <clipping_planes_fragment>\n if(distance(pebbleXZ,cavity.xy)<cavity.z)discard;');
  };
  for(let family=0;family<4;family++){
    const geo=family===3?new T.DodecahedronGeometry(1,0):new T.IcosahedronGeometry(1,0);
    const a=geo.getAttribute('position');
    for(let i=0;i<a.count;i++){
      let x=a.getX(i),y=a.getY(i),z=a.getZ(i),b=.84+.33*noise(4*x+z,3*y);
      a.setXYZ(i,x*b+y*.23,Math.min(y*b,.72),z*b);
    }
    geo.computeVertexNormals();
    const count=family===0?6400:family===3?1360:2300;
    const mesh=new T.InstancedMesh(geo,mat,count);
    for(let i=0;i<count;i++){
      const t=rnd()*TWO,r=(family===3?193+rnd()*291:Math.sqrt(rnd())*(family===0?173:277)),x=r*Math.cos(t)+15,z=r*Math.sin(t)*.91;
      const patch=noise(x*.072,z*.072),inTown=r<182;
      const scale=(.07+.93*rnd()**2)*(.27+patch**2*2.1)*(family===3?2.7:inTown?(family===0?.099:.23):.64);
      d.position.set(x,relief(x,z)-.15*scale,z);d.scale.set(scale*(.59+rnd()),scale*(.28+.52*rnd()),scale*(.69+.58*rnd()));
      d.rotation.set((rnd()-.5)*.63,t,(rnd()-.5)*.6);d.updateMatrix();mesh.setMatrixAt(i,d.matrix);
      mesh.setColorAt(i,c.copy(lo).lerp(hi,rnd()*.84+.1));
    }
    mesh.receiveShadow=true;mesh.castShadow=family===3;mesh.name='Basalt fragments • '+family;scene.add(mesh);meshes.push(mesh);
  }
  // Clusters of basalt fragments and a few fractured slabs break up the
  // close plain. The flat central survey zone only carries pebble-sized grains.
  const chips=new T.IcosahedronGeometry(1,0),count=6760,mesh=new T.InstancedMesh(chips,mat,count);
  let xx=0,zz=0,rad=1,chipGrade=1;
  for(let i=0;i<count;i++){
    if(i%13===0){
      const angle=rnd()*TWO,ring=i<676?6.3+rnd()*19:i<3978?Math.sqrt(rnd())*147:160+rnd()*178;
      xx=Math.cos(angle)*ring;zz=Math.sin(angle)*ring;rad=i<676?1+rnd()*2.7:2.2+8*rnd();
      chipGrade=(i<676?.055+rnd()*.19:i<3978?.069+rnd()*.187:.22+rnd()*1.48);
    }
    const x=xx+rad*(rnd()-.5),z=zz+rad*(rnd()-.5);
    const s=chipGrade*(i%13===0?1:.143+Math.pow(rnd(),3)*.761);
    d.position.set(x,relief(x,z)-s*.073,z);d.scale.set(s*(.7+.69*rnd()),s*(.36+.355*rnd()),s*(.64+rnd()));
    d.rotation.set((rnd()-.5)*.507,TWO*rnd(),(rnd()-.5)*.241);d.updateMatrix();
    mesh.setMatrixAt(i,d.matrix);mesh.setColorAt(i,c.copy(lo).lerp(hi,.16+.794*rnd()));
  }
  mesh.name='Fragment fans';mesh.castShadow=true;mesh.receiveShadow=true;scene.add(mesh);meshes.push(mesh);
  // Use the identical cut/fill for clasts. Loose cobbles are screened out of
  // the footing area. Keep the exact original instance matrices for rewinds.
  const patches=[],raw=new T.Matrix4();
  for(const m of meshes)for(let i=0;i<m.count;i++){
    m.getMatrixAt(i,raw);
    const x=raw.elements[12],z=raw.elements[14],mask=easternBench(x,z);
    if(!mask)continue;
    const replacement=raw.clone(),scale=lerp(1,Math.min(1,.013/raw.getMaxScaleOnAxis()),mask);
    replacement.scale(new T.Vector3(scale,scale,scale));
    replacement.elements[13]=relief(x,z,true)+(raw.elements[13]-relief(x,z))*scale;
    patches.push([m,i,raw.clone(),replacement]);
  }
  function grade(enabled){
    for(const [m,i,a,b] of patches)m.setMatrixAt(i,enabled?b:a);
    for(const m of meshes)m.instanceMatrix.needsUpdate=true;
  }
  return {grade,dispose(){for(const m of meshes){m.geometry.dispose();m.dispose()}mat.dispose()}};

}
function reflection(T){
  // A generated hemispherical reflection probe. Bright enough to read suit visors
  // and alloy edges without fetching an HDR panorama.
  const W=128,H=64,d=new Uint16Array(W*H*4);
  for(let j=0;j<H;j++)for(let i=0;i<W;i++){
    const h=j/H,x=i/W;
    const rim=Math.exp(-((h-.5)**2)*770),soft=Math.exp(-((x-.23)**2+(h-.72)**2)*90);
    const band=(h<.5?.21+.105*noise(i*.12,j*.54):.91-h*.49)+.67*rim+2.6*soft;
    const col=[band*1.22,band*(h<.5?.68:.98),band*(h<.5?.49:.9),1];
    for(let k=0;k<4;k++)d[4*(j*W+i)+k]=T.DataUtils.toHalfFloat(col[k]);
  }
  const t=new T.DataTexture(d,W,H,T.RGBAFormat,T.HalfFloatType);
  t.mapping=T.EquirectangularReflectionMapping;t.magFilter=t.minFilter=T.LinearFilter;t.needsUpdate=true;return t;
}
export function makeTerrain(T,scene){
  const land=buildLand(T,scene),rocks=stones(T,scene,land.cavity);
  let graded=false;
  const sun=new T.DirectionalLight(0xffefd7,2.92),ambient=new T.HemisphereLight(0xffe7ca,0xc38364,1.1);
  const atlas=sun.shadow;atlas.mapSize.set(2048,2048);atlas.bias=-.00018;atlas.normalBias=.024;atlas.radius=2;
  sun.castShadow=true;scene.add(sun,ambient,sun.target);
  const apron=makeApron(T,scene,land.mesh),initialFloor=ambient.groundColor.clone(),initialSoil=land.mesh.material.color.clone();
  const env=reflection(T);scene.environment=env;scene.environmentIntensity=.33;
  const mist=new T.Color(0xd9aa85);scene.fog=new T.FogExp2(mist,.00185);
  const uniforms={sunDir:{value:new T.Vector3()},dust:{value:0},haze:{value:mist},top:{value:new T.Color(0x875b49)}};
  const skyMat=new T.ShaderMaterial({
    side:T.BackSide,depthWrite:false,fog:false,uniforms,
    vertexShader:`varying vec3 dir;
    void main(){
      dir=position;
      vec4 clip=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);
      gl_Position=clip.xyww;
    }`,
    fragmentShader:`varying vec3 dir;uniform vec3 sunDir,haze,top;uniform float dust;
    void main(){
      vec3 v=normalize(dir);
      float h=pow(clamp(v.y*1.18,0.,1.),.57);
      float d=max(dot(v,sunDir),0.);
      vec3 col=mix(haze,top,h);
      col+=vec3(.72,.55,.42)*pow(d,8.)*(1.-dust*.88);
      col+=vec3(1.,.82,.73)*pow(d,144.)*(1.-dust);
      col+=vec3(4.6,4.1,3.7)*smoothstep(.999989,.999995,d)*(1.-dust);
      gl_FragColor=vec4(col,1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`
  });
  const sky=new T.Mesh(new T.SphereGeometry(1,40,24),skyMat);sky.frustumCulled=false;sky.renderOrder=998;sky.name='Dust-scattering sky';scene.add(sky);
  const rose=new T.Color(0xffc9a4),warm=new T.Color(0xd9aa85),hazy=new T.Color(0x986143),zenith=new T.Color(0x946754);
  function update(day,time,options,extent,dust){
    const east=day.active.includes('P06');
    if(east!==graded){land.grade(east);rocks.grade(east);graded=east}
    const d=clamp(dust),ls=(day.ls||0)*PI/180;
    uniforms.sunDir.value.set(-.77,.66+.19*Math.sin(ls),.45+.24*Math.cos(ls)).normalize();
    uniforms.dust.value=d;mist.copy(warm).lerp(hazy,d);uniforms.top.value.copy(zenith).lerp(hazy,d);
    scene.fog.color.copy(mist);scene.fog.density=.00139+.0086*d*d;
    ambient.intensity=1.03-.23*d;
    ambient.color.set(0xffe7ca).lerp(rose,d);
    sun.intensity=3.02*(1-.966*d);sun.color.setRGB(1,.876-.34*d,.706-.4*d);
    scene.environmentIntensity=.33*(1-.52*d);
    // Distance detail belongs to the optical view on every sol, independent
    // of the day or the active tool. MSL here is the scene's Y=0 datum.
    const coverage=smooth(((options.eye?.[1]??0)-120)/60);
    apron.show(coverage,graded);
    // Drift towards a clearer, lower sun through sols 995–999, continuous
    // at both ends and identical when returning to an earlier sub-day pose.
    const blend=smooth((day.sol-995+clamp(options.phase??1))/5);
    land.mesh.material.color.copy(initialSoil);
    ambient.groundColor.copy(initialFloor);
    if(blend>0){
      const tint=new T.Color();
      land.mesh.material.color.lerp(tint.setRGB(.92,.805,.755),blend);
      const direction=new T.Vector3(-.941,.492,.19).normalize();
      if(blend===1)uniforms.sunDir.value.copy(direction);
      else uniforms.sunDir.value.lerp(direction,blend).normalize();
      sun.color.lerp(tint.setRGB(1,.903-.34*d,.809-.4*d),blend);
      sun.intensity=lerp(3.02,3.54,blend)*(1-.966*d);
      ambient.color.lerp(tint.setRGB(.92,.916,1).lerp(rose,d),blend);
      ambient.groundColor.lerp(tint.setRGB(.396,.199,.136),blend);
      ambient.intensity=lerp(1.03,.834,blend)-.23*d;
      scene.environmentIntensity=lerp(.33,.349,blend)*(1-.52*d);
      mist.lerp(tint.setHex(0xb99886).lerp(hazy,d),blend);
      scene.fog.color.copy(mist);scene.fog.density=lerp(.00139,.00056,blend)+.0086*d*d;
    }
    scene.userData.atmosphere={dust:d,ledgerDust:day.dust,ambient:ambient.intensity,direct:sun.intensity,extinction:scene.fog.density};
    scene.userData.apronCoverage=coverage;
    const {cx,cz}=extent,r=lerp(extent.r,306,coverage);
    sun.target.position.set(cx,0,cz);sun.position.copy(sun.target.position).addScaledVector(uniforms.sunDir.value,420);
    const cam=atlas.camera;
    if(cam.right!==r){cam.left=cam.bottom=-r;cam.right=cam.top=r;cam.near=50;cam.far=835;cam.updateProjectionMatrix()}
    const resolution=options.quality==='film'?4096:2048;
    if(atlas.mapSize.x!==resolution){atlas.mapSize.set(resolution,resolution);atlas.map?.dispose();atlas.map=null}
  }
  return {update,sky:uniforms,cavity:land.cavity,support:land.support,dispose(){apron.dispose();land.dispose();rocks.dispose();env.dispose();skyMat.dispose();sky.geometry.dispose();atlas.dispose()}};
}
