import * as T from 'three'

// One bounce at the crown of the T01 lock. Hide only the reflecting surface.
// This is local specular image-based lighting, not a stored picture. Projection
// and range decide the level of detail independently for each sub-camera.
export function livePolish(r,world,cinema=false){
 const face=world.objects.get('T01')?.getObjectByName('T01 • polished face')
 if(!face)return {update:()=>null,dispose(){}}
 const scene=world.scene,mat=face.material,oldCompile=mat.onBeforeCompile
 const center=new T.Vector3(),proj=new T.Matrix4(),frustum=new T.Frustum()
 const reflection={value:null},factor={value:0}
 const size=cinema?768:320
 let tex=null,probe=null
 mat.onBeforeCompile=function(shader,backend){
   oldCompile.call(this,shader,backend)
   Object.assign(shader.uniforms,{siteRadiance:reflection,probeWeight:factor})
   shader.fragmentShader='uniform samplerCube siteRadiance;\nuniform float probeWeight;\n'+shader.fragmentShader.replace('#include <opaque_fragment>',`
    if(probeWeight>0.){
      vec3 incoming=reflect(-normalize(vViewPosition),normal);
      vec3 beam=inverseTransformDirection(incoming,viewMatrix);
      // Hardware derivatives make the filtered angle per pixel larger at the
      // rim. Retain the material's direct highlights and microfacet response.
      vec3 localLight=textureCube(siteRadiance,beam,-.42).rgb;
      float edge=1.-saturate(dot(normalize(vViewPosition),normal));
      vec3 f0=mix(vec3(.76,.80,.85),vec3(.97),pow(edge,5.));
      outgoingLight+=probeWeight*(f0*localLight-reflectedLight.indirectSpecular);
    }
    #include <opaque_fragment>`)
 }
 mat.customProgramCacheKey=()=> 'sol1000-local-probe-v1'
 mat.needsUpdate=true
 function update(camera,pixelHeight,frame){
  factor.value=0
  if(!face.visible)return null
  face.getWorldPosition(center)
  const dist=camera.position.distanceTo(center)
  const diam=.18*camera.projectionMatrix.elements[5]*pixelHeight*.5/Math.max(.001,dist)
  if(diam<12||camera.position.z<center.z-.06)return null
  proj.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)
  if(!frustum.setFromProjectionMatrix(proj).intersectsObject(face))return null
  if(!tex){
   tex=new T.WebGLCubeRenderTarget(size,{type:r.extensions.has('EXT_color_buffer_float')?T.HalfFloatType:T.UnsignedByteType,
     generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter,magFilter:T.LinearFilter,depthBuffer:true})
   tex.texture.name='T01 • incident radiance'
   reflection.value=tex.texture
   probe=new T.CubeCamera(.003,3600,tex)
  }
  const clear=r.autoClear,scissor=r.getScissorTest(),shadowAuto=r.shadowMap.autoUpdate,dirty=r.shadowMap.needsUpdate
  try{
    // Render the same world state, including moving suits, dust, ground and
    // status lamps. Refresh shadows once, not six times. No second tick.
    r.setScissorTest(false);r.autoClear=true
    r.shadowMap.autoUpdate=false;r.shadowMap.needsUpdate=true
    face.visible=false
    probe.position.copy(center);probe.update(r,scene)
    factor.value=T.MathUtils.smoothstep(diam,12,30)
  }finally{
    face.visible=true;r.autoClear=clear;r.setScissorTest(scissor)
    r.shadowMap.autoUpdate=shadowAuto;r.shadowMap.needsUpdate=dirty
  }
  return {frame,site:'T01',at:center.toArray(),width:size,faces:6,diameterPx:diam,weight:factor.value}
 }
 return {update,dispose(){tex?.dispose();reflection.value=null}}
}
