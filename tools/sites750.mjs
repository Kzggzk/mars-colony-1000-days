// Independent day, geometry, bearing and occlusion tests at the four new sites.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(state.days.length===750,'exact export')
const files=['data/state.json','scene/habitat.js','scene/index.js','scene/kit.js','scene/footing.js','scene/power.js','scene/industry.js','scene/layout.js','scene/service.js','film/timeline.js','film/camera.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),table={H09:[706,24,72],P08:[718,136,52],G09:[728,72,-48],L05:[742,0,-72]}
const exp={},positions=[],signatures=new Map(),status={checks:0,roundTrip:0,umbilicals:0,bedSight:0,bedCount:0,fullBerth:[],occluded:[],maxFootGap:0,digits:0,frames:0},by={}
const h=w.objects.get('H09'),g=w.objects.get('G09'),p=w.objects.get('P08'),l=w.objects.get('L05')
const beds=h.getObjectByName('H • berth section').children.filter(o=>/^H • berth [0-9][0-9]$/.test(o.name))
const sample=(f,forward)=>{
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 test(t.sol<=750&&frameOf(t.sol,t.phase)===f,'round trip')
 w.update(d,t.seconds,{quality:'film',selected:t.shot.target,section:!!c.section,phase:t.phase,eye:c.eye})
 viewMatrix(T,cam,c,16/9)
 const rows=[]
 for(const [id,a]of w.objects){
  test(a.visible===d.active.includes(id),'visibility '+id)
  if(table[id]){
   const [s,x,z]=table[id];test(a.visible===(t.sol>=s)&&a.position.x===x&&a.position.z===z,'site '+id)
   if(!a.visible)continue
   const pipe=a.getObjectByName(id+' • umbilical')
   test(pipe&&pipe.visible&&pipe.children.length,'missing connection '+id);status.umbilicals++
   let meshes=0;a.traverseVisible(o=>{if(o.isMesh){meshes++;rows.push([id,...o.matrixWorld.elements])}})
   test(meshes>3,'empty '+id)
   if(t.sol===s&&forward)by[id]={first:f,s,mm:t.shot.mm,site:[x,0,z],meshes}
  }
  status.checks++
 }
 if(p.visible){
  for(const kind of ['PV','BASE']){
   const m=p.getObjectByName('P • '+kind+' daily energy'),cable=p.getObjectByName('P • '+kind+' circuit')
   test(m.visible&&cable.visible&&Math.abs(m.scale.x-1)<1e-6,'P08 inactive')
   const light=p.children.filter(a=>a.isGroup&&Math.abs(a.position.y-1.798)<1e-5&&a.visible)
   test(light.length===1,'P08 lamp')
   const val=light[0].children[0].geometry.attributes.color;test(val.getY(0)>val.getX(0),'P08 green')
  }
 }
 if(g.visible){
  test(g.getObjectByName('Harvest • extraction deck').position.z===0&&d.mature===8,'early harvest')
  const glyphs=g.children.filter(o=>o.isMesh&&Math.abs(o.position.z-5.959)<1e-5)
  test(glyphs.length===4&&glyphs.every(a=>a.geometry===glyphs[0].geometry),'nonzero glyph pattern')
  const gp=glyphs[0].geometry.attributes.position
  test(gp.count===9*24,'zero strokes '+gp.count)
 }
 const hash=createHash('sha256').update(JSON.stringify(rows)).digest('hex')
 if(!forward){test(hash===signatures.get(f),'reverse '+f);status.roundTrip++;return}
 signatures.set(f,hash);status.frames++
 if(t.shot.target==='H09'||t.shot.target==='G09'){
  test(c.section,'section')
  const o=w.objects.get(t.shot.target),meshes=[]
  o.traverseVisible(m=>{if(m.isMesh)meshes.push(m)})
  const sees=(p,m)=>{
   const q=p.clone().project(cam),eye=cam.getWorldPosition(v())
   if(Math.max(Math.abs(q.x),Math.abs(q.y),Math.abs(q.z))>=1)return false
   ray.set(eye,p.clone().sub(eye).normalize())
   const hit=ray.intersectObjects(meshes,false)[0]?.object
   return !!hit&&(hit===m||hit.parent===m)
  }
  if(o===h){
   let full=true
   for(const b of beds){
    let hits=0
    for(let y=-1;y<=1;y++)for(let i=-2;i<=2;i++){
     const pt=v(Math.sign(b.position.x)*.712+.088*i,.045+.064*y,.608).applyMatrix4(b.matrixWorld)
     if(sees(pt,b))hits++;status.bedSight++
    }
    if(hits!==15){status.occluded.push({f,b:b.name,hits});full=false}
    status.bedCount++
   }
   if(full)status.fullBerth.push(f)
  }else{
   for(const m of g.children.filter(o=>o.isMesh&&Math.abs(o.position.z-5.959)<1e-5)){
    const p=m.geometry.attributes.position
    for(let i=0;i<p.count;i+=24){
     const middle=v()
     for(let k=0;k<24;k++)middle.add(v().fromBufferAttribute(p,i+k))
     middle.multiplyScalar(1/24).applyMatrix4(m.matrixWorld)
     test(sees(middle,m),'G09 digit occluded '+f)
     status.digits++
    }
   }
  }
 }
}
test(beds.length===12&&new Set(beds.map(o=>o.name)).size===12,'berth inventory')
const first=frameOf(700),last=frameOf(750,1)
for(let f=first;f<=last;f++)sample(f,true)
for(let f=last;f>=first;f--)sample(f,false)
test(status.fullBerth.length>0&&status.digits>0,'no sighting')
for(const k of files)test(sha(k)===hashes[k],'changed '+k)
w.dispose()
console.log(JSON.stringify({result:'PASS',hashes,first,last,status,by},null,2))
