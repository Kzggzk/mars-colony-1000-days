// Independent geometry check. Visible meshes only, count helmet and berth locations,
// test sign occlusion and the support of the 16 load-bearing posts under the beds.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,msg)=>{if(!ok)throw Error(msg)}
check(state.days.length===+end&&+end>=151,'exact prefix')
const files=['data/state.json','scene/habitat.js','scene/oxygen.js','scene/crew.js','scene/index.js','scene/layout.js','film/camera.js','film/timeline.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),box=new T.Box3()
const h=w.objects.get('H02'),section=h.getObjectByName('H • berth section')
const beds=section.children.filter(m=>/^H • berth \d\d$/.test(m.name)),issue=[]
check(beds.length===12&&new Set(beds.map(m=>m.name)).size===12,'berth count')
const frames=[],eps=1e-6,stats={casts:0,maxFootGapM:0,footProbes:0,maxDigitXpx:-Infinity,heads:{},beds:{},minInsideLabel:Infinity,minOutsideHomes:Infinity}
function frame(f){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 w.update(d,t.seconds,{phase:t.phase,quality:'film',selected:t.shot.target,section:!!c.section,eye:c.eye})
 viewMatrix(T,cam,c,16/9)
 const r={f,sol:t.sol,shot:t.shot.id}
 const xy=p=>{const q=p.clone().project(cam);return [640*(1+q.x),360*(1-q.y)]}
 if(f<288){
   const g=w.objects.get('O01').getObjectByName('O • network segments')
   let right=-Infinity
   g.traverseVisible(m=>{if(m.isMesh){
     const p=m.geometry.attributes.position
     for(let i=0;i<p.count;i++)right=Math.max(right,xy(v().fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld))[0])
   }})
   stats.maxDigitXpx=Math.max(stats.maxDigitXpx,right)
   if(right>=0)issue.push('O01 cropped digit '+f)
   r.digitXpx=right
   frames.push(r);return
 }
 const meshes=[],key=new Map()
 for(const [id,g] of [...w.objects,...w.crewObjects]){
   if(!g.visible)continue
   g.traverseVisible(m=>{if(m.isMesh){meshes.push(m);key.set(m,id)}})
   if(id[0]==='C')g.getObjectByName('Helmet').traverseVisible(m=>{if(m.isMesh)key.set(m,id+'/head')})
 }
 const first=(x,y)=>{
   if(x<0||x>=1280||y<0||y>=720)return {}
   ray.setFromCamera({x:x/640-1,y:1-y/360},cam);stats.casts++
   const hit=ray.intersectObjects(meshes,false)[0]
   return hit?{name:key.get(hit.object),p:hit.point}:{}
 }
 const hit3=(group,p,k,radius=.08)=>{
   const pt=p.applyMatrix4(group.matrixWorld),q=first(...xy(pt));return q.name===k&&pt.distanceTo(q.p)<radius
 }
 check(h.visible===(t.sol>=106)&&d.beds===(t.sol>=106?28:16)&&d.population===12,'activation f'+f)
 if(f<=650){
   check(!h.visible&&t.shot.target==='H01','wrong preactivation '+f)
   r.heads={}
   for(const id of state.crew.filter(u=>u.sol<=t.sol).map(u=>u.id)){
     const actor=w.crewObjects.get(id),g=actor.getObjectByName('Helmet')
     check(actor.visible,'hidden resident '+id)
     const center=box.setFromObject(g,true).getCenter(v()),[x,y]=xy(center)
     const rad=360*.222/(Math.tan(T.MathUtils.degToRad(cam.fov/2))*cam.position.distanceTo(center))
     let seen=0
     for(let i=-2;i<=2;i++)for(let j=-2;j<=2;j++)if(first(x+i*rad*.42,y+j*rad*.42).name===id+'/head')seen++
     r.heads[id]=seen;const q=stats.heads[id]??={min:25,max:0,frames:0};q.min=Math.min(q.min,seen);q.max=Math.max(q.max,seen);q.frames+=+(seen>0)
   }
 }else if(f<=695){
   check(section.visible&&c.section&&t.shot.target==='H02','section '+f)
   for(const g of beds)g.traverseVisible(m=>{if(m.isMesh)key.set(m,g.name)})
   r.berths={}
   for(const g of beds){
     const id=g.name.slice(-2),s=Math.sign(g.position.x)
     let hits=0
     for(let k=-2;k<=2;k++)for(let j=-1;j<=1;j++)hits+=+hit3(g,v(s*.712+k*.088,.045+j*.064,.608),g.name)
     r.berths[id]=hits
     const q=stats.beds[id]??={min:15,max:0,frames:0};q.min=Math.min(q.min,hits);q.max=Math.max(q.max,hits);q.frames+=+(hits>0)
     if(hits<15)issue.push('berth '+id+' '+f+' '+hits)
     if(Number(id)>8){
       for(const dx of [-1.112,1.112])for(const dz of [-.477,.477]){
         const point=v(g.position.x+dx+.01,1.0,g.position.z+dz+.009).applyMatrix4(h.matrixWorld)
         ray.set(point,v(0,1,0))
         const foot=ray.intersectObjects(section.children.filter(m=>m.isMesh),false)[0]
         ray.set(v(point.x,point.y+.23,point.z),v(0,-1,0))
         const base=ray.intersectObjects(h.children.filter(m=>m.isMesh),false)[0]
         check(foot&&base,'missing foot '+id)
         const gap=Math.abs(foot.point.y-base.point.y)
         check(gap<eps,'post not on slab '+gap)
         stats.maxFootGapM=Math.max(stats.maxFootGapM,gap);stats.footProbes++
       }
     }
   }
   let n=0
   for(const y of [4.007,3.286])for(let j=-1;j<=1;j++)for(let i=-5;i<=5;i++)n+=+hit3(h,v(.201*i,y+j*.133,-1.978),'H02')
   r.sign=n;stats.minInsideLabel=Math.min(stats.minInsideLabel,n)
   if(n!==66)issue.push('inside sign '+f+' '+n)
 }else{
   check(!section.visible&&t.shot.target==='H02','open after cut')
   let n=0
   for(const id of ['H01','H02'])for(let i=-3;i<=3;i++)for(let j=-1;j<=1;j++)n+=+hit3(w.objects.get(id),v(i*.124,3.49+j*.102,5.707),id)
   r.sign=n;stats.minOutsideHomes=Math.min(stats.minOutsideHomes,n)
   if(n!==42)issue.push('outside sign '+f+' '+n)
 }
 frames.push(r)
}
for(let f=216;f<=287;f++)frame(f)
for(let f=624;f<=719;f++)frame(f)
for(const k of files)check(hashes[k]===sha(k),'source changed '+k)
w.dispose()
console.log(JSON.stringify({through:+end,hashes,stats,issue,frames},null,2))
