import {seeded,clamp} from './kit.js';
import {layout} from './layout.js';

// One local multi-scale triplanar atlas: powder, microscopic pitting and long
// directional abrasion. Generated from a fixed seed, never a sky or photo decal.
export function installSurface(T,mats){
  const n=512,pix=new Uint8Array(n*n*4),rnd=seeded(582491);
  for(let i=0;i<n*n;i++){
    const q=rnd(),nick=rnd();
    pix[4*i]=q*255;pix[4*i+1]=nick>.984?Math.floor(rnd()*196+44):rnd()*13;
    pix[4*i+2]=rnd()*139+53;pix[4*i+3]=255;
  }
  for(let i=0;i<1700;i++){
    const x=rnd()*n,y=rnd()*n,angle=rnd()*6.283,length=1+58*rnd()**4;
    for(let j=0;j<length;j++){
      const u=Math.round(x+Math.cos(angle)*j+n)%n,v=Math.round(y+Math.sin(angle)*j+n)%n;
      pix[4*(v*n+u)+1]=Math.max(pix[4*(v*n+u)+1],(23+rnd()*201)*Math.sin(j/length*Math.PI));
    }
  }
  const t=new T.DataTexture(pix,n,n);
  t.wrapS=t.wrapT=T.RepeatWrapping;t.magFilter=T.LinearFilter;t.minFilter=T.LinearMipmapLinearFilter;
  t.generateMipmaps=true;t.anisotropy=4;t.needsUpdate=true;
  for(const key of ['paint','metal','chrome','rubber']){
    const mat=mats[key];
    mat.onBeforeCompile=s=>{
      s.uniforms.wearTex={value:t};
      s.vertexShader='varying vec3 localP; varying vec3 objN;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nlocalP = position; objN = normal;');
      s.fragmentShader='uniform sampler2D wearTex; varying vec3 localP; varying vec3 objN;\n'+s.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
        vec3 axisN = normalize(objN);
        vec3 wt = pow(abs(axisN),vec3(6.0));
        wt /= max(.001,wt.x+wt.y+wt.z);
        vec3 st = localP * 1.45;
        vec3 grain = texture2D(wearTex,st.xy).rgb*wt.z+texture2D(wearTex,st.yz).rgb*wt.x+texture2D(wearTex,st.zx).rgb*wt.y;
        vec3 patches = texture2D(wearTex,st.xz*.036+vec2(.01,.046)*st.y).rgb;
        float wetted = clamp(1.0-localP.y*.89,0.,1.)*.23+max(axisN.y,0.)*.044+.022;
        float bevel = 1.-max(wt.x,max(wt.y,wt.z));
        float chip = (grain.g * (.35+bevel*1.4));
        vec3 oxide = vec3(.37,.176,.087);
        float soil = wetted * patches.b * (grain.r*.8+.64);
        diffuseColor.rgb *= 1.+(grain.r-.5)*.176+(patches.b-.48)*.12;
        diffuseColor.rgb = mix(diffuseColor.rgb,oxide,soil);
        diffuseColor.rgb = mix(diffuseColor.rgb,vec3(.23,.205,.174),chip);
      `).replace('#include <roughnessmap_fragment>',`#include <roughnessmap_fragment>
        roughnessFactor=clamp(roughnessFactor + (grain.r-.5)*.131 + soil*1.2 - chip*.37,.08,1.);
      `);
    };
  }
  return ()=>t.dispose();
}
function falloff(T,square){
  const n=96,a=new Uint8Array(n*n*4);
  for(let j=0;j<n;j++)for(let i=0;i<n;i++){
    const x=2*i/(n-1)-1,z=2*j/(n-1)-1;
    const r=square?Math.pow(x**8+z**8,.125):Math.hypot(x,z);
    const t=clamp((1-r)/(square?.25:.67));
    const idx=(j*n+i)*4;
    a[idx]=a[idx+1]=a[idx+2]=255;a[idx+3]=Math.round((square?123:157)*t*t*(3-2*t));
  }
  const tex=new T.DataTexture(a,n,n);tex.minFilter=tex.magFilter=T.LinearFilter;tex.needsUpdate=true;return tex;
}
export function makeContacts(T,scene,people,vehicles){
  const geometry=new T.PlaneGeometry(2,2);geometry.rotateX(-Math.PI/2);
  const temp=new T.Object3D(),patches=[false,true].map(square=>{
    const mat=new T.MeshBasicMaterial({color:0x28150f,map:falloff(T,square),transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1});
    const mesh=new T.InstancedMesh(geometry,mat,768);mesh.frustumCulled=false;mesh.renderOrder=-5;mesh.count=0;mesh.name='Ambient contact • '+(square?'plinth':'feet');
    mesh.raycast=()=>{};scene.add(mesh);return mesh;
  });
  function set(x,z,sx,sz,rect=0,y=.035,rotation=null){
    const mesh=patches[rect];
    if(rotation)temp.quaternion.copy(rotation);else temp.quaternion.identity();
    temp.position.set(x,y,z);temp.scale.set(sx,1,sz);temp.updateMatrix();mesh.setMatrixAt(mesh.count++,temp.matrix);
  }
  const sole=new T.Vector3();
  const footprint={T:[7.62,7.61,0],G:[9.96,6.91,1],O:[9.114,5.631,1],H:[9.164,4.577,1],L:[9.164,4.577,1],I:[8.634,5.692,1],D:[20.2,20.2,0],B:[10.7,10.7,0]};
  function update(day,options){
    for(const m of patches)m.count=0;
    for(const id of day.active){
      const {x,z}=layout[id],key=id[0];
      if(key==='B'&&options.section&&options.selected===id)continue;
      if(key==='P'){
        set(x,z+5.08,10.486,2.244,1);
        for(const dx of [-9.27,-5.27,-1.27,1.27,5.27,9.27])for(const dz of [-4.922,.285])set(x+dx,z+dz,.895,.863);
      }else set(x,z,...footprint[key]);
      if(key==='D'&&vehicles.get(id)?.visible){
        const r=.938*clamp(1-vehicles.get(id).position.y/.3);
        if(r>0)for(const dx of [-1,1])for(const dz of [-1,1]){
          const p=5.27/Math.SQRT2;
          set(x+dx*p,z+dz*p,r,r,0,.216);
        }
      }
      if(key==='I'){
        const top=.251;
        set(x-2.3,z,2.27,2.27,0,top);
        for(const side of [-1,1]){
          for(const end of [-1,1])set(x-2.3+side*2.18,z+end*2.31,.589,.566,1,top);
          set(x+side*7.158,z,.934,4.289,0,.031);
        }
        for(const dx of [2.471,4.75]){
          set(x+dx,z-.562,1.598,1.598,0,top);
          set(x+dx,z+2.88,1.403,1.224,1,top);
        }
        set(x+.21,z+3.379,1.137,.73,1,top);
        set(x-4.96,z+3.782,1.309,.563,1,top);
      }
      if('THL'.includes(key)){
        set(x,z+(key==='T'?6:4.78),1.964,2.265,1);
        if(key==='T')for(const s of [-1,1])set(x+s*3.46,z+4.93,1.21,1.134,1);
      }
    }
    for(const g of people.values())if(g.visible&&!g.userData.onBoard){
      const rotation=g.quaternion;
      for(const sign of [-1,0,1]){
        sole.set(sign*.154,.0096,sign*.093+.046).multiply(g.scale).applyQuaternion(rotation).add(g.position);
        set(sole.x,sole.z,sign?.196:.469,sign?.255:.423,0,sole.y,rotation);
      }
    }
    for(const m of patches)m.instanceMatrix.needsUpdate=true;
  }
  return {update,dispose(){for(const m of patches){m.material.map.dispose();m.material.dispose();m.dispose()}geometry.dispose()}};
}
