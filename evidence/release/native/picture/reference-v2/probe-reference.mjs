/** Emit exact lens-shift witnesses for the two original 4K calibration frames.
 * Read-only. Run with the source tree and optionally its lens-shift.json.
 */
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const [project,manifest] = process.argv.slice(2);
if (!project) throw Error('Usage: node probe-reference.mjs PROJECT [LENS_SHIFT_JSON]');
const load = name => import(pathToFileURL(resolve(project,name)).href);
const three = await load('node_modules/three/build/three.module.js');
const {atFrame} = await load('film/timeline.js');
const {directed,viewMatrix} = await load('film/camera.js');
const {busSpec} = await load('scene/bus.js');
const width=3840,height=2160,frames=[];
const digest=f=>createHash('sha256').update(readFileSync(f)).digest('hex');
const sources=Object.fromEntries(['film/camera.js','film/timeline.js','scene/bus.js','scene/layout.js','node_modules/three/src/cameras/PerspectiveCamera.js'].map(f=>[f,digest(resolve(project,f))]));
const lens=manifest ? JSON.parse(readFileSync(manifest,'utf8')) : null;
const pixel =(matrix,point)=>{
 const q=point.clone().applyMatrix4(matrix);
 return [(1+q.x)*width/2,(1-q.y)*height/2].map(n=>+n.toFixed(8));
};
for(const frame of [2265,2266]){
 const scene=atFrame(frame),camera=directed(scene);
 assert.equal(scene.shot.id,'29A');
 assert.equal(camera.mm,24.1);
 assert.equal(camera.shiftX,-6.55);
 const cam=new three.PerspectiveCamera();
 const exact=viewMatrix(three,cam,camera,width/height);
 const offset=cam.filmOffset,filmWidth=cam.getFilmWidth();
 const zero=viewMatrix(three,cam,{...camera,shiftX:0},width/height);
 if(lens)assert.deepEqual(lens.filter(r=>r.frame===frame),[{frame,shiftX_mm:offset}]);
 const pixels=busSpec.allContacts.map(([x,,z],j)=>{
  // Centre of the outward face. The box's local z is .032 and its depth .04.
  const point=new three.Vector3(x,2.776,z+.052);
  const old=pixel(zero,point),corrected=pixel(exact,point);
  assert(Math.abs((corrected[0]-old[0])+width*offset*camera.mm/filmWidth**2)<1e-6);
  assert(Math.abs(corrected[1]-old[1])<1e-6);
  return {id:'P0'+(j+1),world:point.toArray(),old,corrected};
 });
 frames.push({frame,shot:scene.shot.id,focalMm:camera.mm,shiftXmm:offset,filmWidth,dxPx:-width*offset*camera.mm/filmWidth**2,pixels});
}
console.log(JSON.stringify({width,height,three:three.REVISION,sources,frames},null,2));
