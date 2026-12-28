// Review only. G09 complete gate check on the R3 sensor and local sight lines to front strokes.
// node gate0800.mjs /path/to/sol-800-checkout
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
const root=resolve(process.argv[2]),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const test=(ok,why)=>{if(!ok)throw Error(why)},sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(['data/state.json','film/timeline.js','film/camera.js','scene/index.js','scene/kit.js','scene/habitat.js','scene/industry.js'].map(k=>[k,sha(k)]))
const st=JSON.parse(read('data/state.json'));test(st.days.length===800,'exact prefix')
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const w=createWorld(T,st),g=w.objects.get('G09'),deck=g.getObjectByName('Harvest • extraction deck')
// Preserve the failed axis and test the separate relief, visible field and surface normal.
const rows=[],issues=[],fmt=q=>q?.toArray(),ray=new T.Raycaster()
const cast=(parts,eye,end)=>{
 ray.set(eye,end.clone().sub(eye).normalize())
 const hits=ray.intersectObjects(parts,false)
 return hits.slice(0,6).map(h=>{
  const xyz=deck.worldToLocal(h.point.clone()),{color}=h.object.geometry.attributes
  const rgb=new T.Color().fromBufferAttribute(color,h.face.a).getHexString()
  return {rgb,face:h.faceIndex,deck:h.object.parent===deck,xyz:fmt(xyz),depth:h.distance,delta:h.distance-eye.distanceTo(end)}
 })
}
for(let f=2497;f<=2513;f++){
 const t=atFrame(f),c=directed(t),d=st.days[t.sol-1]
 w.update(d,t.seconds,{quality:'film',eye:c.eye,section:!!c.section,selected:t.shot.target,phase:t.phase})
 const eye=v(...c.eye),parts=[]
 g.traverseVisible(m=>{if(m.isMesh)parts.push(m)})
 for(const x of [4.31,5.73]){
  const q=(dx,dz)=>deck.localToWorld(v(x+dx,.53,6.231+dz))
  const old=cast(parts,eye,q(0,0)),off=cast(parts,eye,q(.25,0)),crest=cast(parts,eye,q(0,.0265)),normal=cast(parts,q(.000003,.15),q(.000003,0))
  const row={f,x,old:old.slice(0,2),off:off[0],crest:crest[0],normal:normal.slice(0,2)};rows.push(row)
  if(![old[0],off[0],crest[0],normal[0],normal[1]].every(a=>a?.deck)||old[0]?.rgb!=='fff7e8'||off[0]?.rgb!=='146265'||normal[0]?.rgb!=='fff7e8'||normal[1]?.rgb!=='146265'||crest[0]?.rgb!=='fff7e8'||Math.abs(normal[0]?.delta+.0265)>.000001||Math.abs(normal[1]?.delta)>.000001||Math.abs(off[0]?.delta)>.000001||Math.abs(crest[0]?.delta)>.000001)issues.push([f,x])
 }
}
w.dispose()
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',hashes,issues,notes:'deck-local XYZ m. delta = hit range minus target range. old=occluded centre, off=bare plaque +.25 m, crest=stem raised 26.5 mm, normal=front-to-back measure',rows},null,2))
if(issues.length)process.exitCode=1
