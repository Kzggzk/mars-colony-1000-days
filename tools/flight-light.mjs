// Read-only inspection of visible light emitters, shadow direction, touchdown
// beacons and the unshown side of the current ship, from the live geometry.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(state.days.length===700,'exact 700 required')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/terrain.js','scene/atmosphere.js','scene/index.js','scene/surface.js','scene/motion.js','scene/crew.js','scene/pad.js','scene/cabin.js','scene/restraints.js','scene/kit.js','ui/render.js']
const hash=b=>createHash('sha256').update(b).digest('hex'),sha=k=>hash(read(k))
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...x)=>new T.Vector3(...x)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),mesh=g=>g.children.filter(m=>m.isMesh)
const ship=w.vehicles.get('D02'),body=ship.getObjectByName('D • sprung cabin'),hull=ship.getObjectByName('D • pressure shell')
const live=[];w.scene.traverse(o=>{if(o.isLight)live.push(o)})
const sun=live.find(o=>o.isDirectionalLight),ambient=live.find(o=>o.isHemisphereLight),sky=w.scene.getObjectByName('Dust-scattering sky'),foot=ship.getObjectByName('D • unsprung pads')
const lamps=hull.children.filter(g=>g.isGroup&&mesh(g).length===1&&mesh(g)[0].material.isMeshBasicMaterial)
test(live.length===2&&sun&&ambient&&sun.castShadow&&lamps.length===16,'light inventory '+lamps.length)
const first=frameOf(617),last=frameOf(671,1),rows=[],trace={},film=[]
let maxDirectionError=0,maxReturnError=0,maxShadowNDC=0,maxGapM=-Infinity,minGapM=Infinity
const snapshots=new Map()
for(const f of [...Array.from({length:last-first+1},(_,i)=>i+first),2383,2328,2360,2351,2349,2359,2361,2370,2383]){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 w.update(d,t.seconds,{eye:c.eye,phase:t.phase,quality:'film',section:!!c.section,selected:t.shot.target});viewMatrix(T,cam,c,16/9)
 const dir=sun.getWorldPosition(v()).sub(sun.target.getWorldPosition(v())).normalize(),real=sky.material.uniforms.sunDir.value
 maxDirectionError=Math.max(maxDirectionError,real.distanceTo(dir))
 test(sun.visible&&ambient.visible&&sun.intensity>0&&ambient.intensity>0&&dir.y>0&&sun.shadow.mapSize.x===4096,'lighting at '+f)
 sun.shadow.updateMatrices(sun)
 const inShadowMap=p=>{const q=p.clone().project(sun.shadow.camera);maxShadowNDC=Math.max(maxShadowNDC,Math.abs(q.x),Math.abs(q.y),Math.abs(q.z))}
 const out={f,sol:d.sol,rig:t.shot.rig,dir:dir.toArray(),sun:sun.intensity,hemi:ambient.intensity}
 if(d.sol===670){
   test(ship.visible&&hull.visible===!c.section,'wrong cutaway f'+f)
   const ap=body.getObjectByName('D • passenger restraints E14')
   test(ap.visible&&ap.children.length===12,'harness')
   for(const support of ap.children){
     const m=support.getObjectByName(support.name.replace('support','shoulder rig'));test(mesh(m).some(o=>o.castShadow&&o.receiveShadow),'shoulder rig shadow')
     inShadowMap(new T.Box3().setFromObject(m,true).getCenter(v()))
   }
   const floor=mesh(w.objects.get('D02')),low=new T.Box3().setFromObject(foot,true).min.y
   const clear=[]
   for(const x of [-1,1])for(const z of [-1,1]){
     const start=ship.getWorldPosition(v());start.x+=x*3.72645;start.z+=z*3.72645;start.y=.48
     ray.set(start,v(0,-1,0));const hit=ray.intersectObjects(floor,false)[0]
     test(hit,'no support surface');clear.push(low-hit.point.y);inShadowMap(hit.point)
   }
   const gap=Math.min(...clear),down=gap<1e-6
   test(gap>=-1e-6&&Math.max(...clear)-gap<1e-6,'asymmetric support')
   minGapM=Math.min(minGapM,gap);maxGapM=Math.max(maxGapM,gap)
   const lit=lamps.filter(o=>o.visible)
   test(lit.length===(down?12:0),'early arrival indicator f'+f)
   let sides=[0,0],visible=0;const all=[]
   ship.traverseVisible(o=>{if(o.isMesh)all.push(o)})
   for(const l of lit){
    sides[l.position.x>0?1:0]++
    const q=l.getWorldPosition(v()),view=q.clone().project(cam),start=cam.getWorldPosition(v())
    ray.set(start,q.clone().sub(start).normalize())
    if(Math.abs(view.x)<1&&Math.abs(view.y)<1&&ray.intersectObjects(all,false)[0]?.object===mesh(l)[0])visible++
   }
   if(down)test(sides[0]===6&&sides[1]===6,'lamp split')
   const offset=body.getWorldPosition(v()).y
   const source=body.getWorldPosition(v()).add(v(0,5.65,0))
   const projection=source.clone().addScaledVector(dir,(.2145-source.y)/dir.y)
   Object.assign(out,{gap,offset,sides,visible,projectedDeckFromCabinCentre:projection.toArray()})
   if(!snapshots.has(f))film.push(out)
 }
 const fingerprint=JSON.stringify(out)
 if(snapshots.has(f)){test(snapshots.get(f)===fingerprint,'lighting reverse mismatch '+f)}
 else snapshots.set(f,fingerprint)
 if([2116,2137,2146,2255,2266,2270,2288,2328,2349,2351,2359,2360,2361,2370,2383].includes(f))trace[f]=out
}
test(maxDirectionError<1e-12&&maxShadowNDC<1,'shadow outside camera')
for(const k of files)test(hashes[k]===sha(k),'changed input '+k)
w.dispose()
console.log(JSON.stringify({result:'PASS',hashes,first,last,lightTypes:live.map(x=>x.type),maxDirectionError,maxShadowNDC,minGapM,maxGapM,firstGround:film.find(x=>x.gap<1e-6).f,trace,film},null,2))
