// Read full physical scene at existing frames. Do not import any finale pose, controller status or timing data.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync as read} from 'node:fs'
import {createHash} from 'node:crypto'
const root=process.argv[2],src=s=>resolve(root,s),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read(src('data/state.json'))),test=(ok,why)=>{if(!ok)throw Error(why)}
test(state.days.length===1000,'exact prefix')
const files=['data/state.json','scene/habitat.js','scene/index.js','scene/kit.js','scene/latch.js','scene/finale.js','scene/layout.js','scene/industry.js','scene/wind-grid.js','scene/shelter.js','film/timeline.js','film/camera.js']
const sha=k=>createHash('sha256').update(read(src(k))).digest('hex'),hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),cast=(p,d,g)=>{ray.set(p,d);const hit=ray.intersectObjects(g,false)[0];return hit&&{x:hit.point.x,y:hit.point.y,z:hit.point.z,part:hit.object.parent.name,face:hit.faceIndex}}
const up=v(0,1,0),down=v(0,-1,0),hits={},records=[],warnings=[],eps=1e-6,mesh=o=>o.children.filter(m=>m.isMesh&&!m.material.transparent)
function set(f){
 const t=atFrame(f),c=directed(t)
 w.update(state.days[t.sol-1],t.seconds,{eye:c.eye,selected:t.shot.target,quality:'film',phase:t.phase,section:!!c.section})
 viewMatrix(T,cam,c,16/9);return {t,c}
}
const first=frameOf(1000),last=frameOf(1000,1)
set(first)
const route=['I07','B04','H08','T01','G08','P03','P06','P10']
const get=(id,x)=>w.objects.get(id).getObjectByName(id+' • '+x)
const lamps=route.map(k=>get(k,'inspection relay')),repeat=route.map(k=>get('H01',k+' repeater')),reply=get('P10','return lamp')
const faces=[...lamps,reply,...repeat]
const cores=faces.map(g=>g.getObjectByName(g.name+' • lens').children[0])
function tracePart(id,frame,link){
 const host=w.objects.get(id),base=[],lamp=frame.getWorldPosition(v())
 host.traverseVisible(m=>{
  if(!m.isMesh||m.material.transparent)return
  for(let item=m;item!==host;item=item.parent)if(/link pedestal|inspection relay|repeater|signal bridge|return bridge|return lamp|umbilical/.test(item.name))return
  base.push(m)
 })
 const box=new T.Box3().setFromObject(link,true),y=box.min.y
 const xz=id==='P10'&&link.name.endsWith('return bridge')?[[-8.91,4.224]]:id==='H01'?[[-4.5,0],[0,0],[4.5,0]]:[[lamp.x-host.position.x,lamp.z-host.position.z]]
 const feet=[]
 for(const [xx,zz] of xz)for(const s of [-.014,0,.014])for(const t of [-.014,0,.014]){
   const x=host.position.x+xx+s,z=host.position.z+zz+t
   const a=cast(v(x,y-.25,z),up,mesh(link)),b=cast(v(x,y+.1,z),down,base)
   feet.push([x,z,a?.y,b?.y,b&&a?a.y-b.y:null])
 }
 const minFoot=Math.min(...feet.map(a=>a[4])),maxFoot=Math.max(...feet.map(a=>a[4]))
 if(minFoot<-eps||maxFoot>eps||feet.some(x=>x[4]===null))warnings.push({id,why:'foot',minFoot,maxFoot})
 const offsets=id==='P10'&&link.name.endsWith('return bridge')?[-7.89,-7.75,-7.66,0,7.66,7.75,7.89]:id==='H01'?[0]:[-1.23,0,1.23]
 const upfaces=[]
 for(const dx of offsets){
  const x=lamp.x+dx,z=lamp.z
  const b=cast(v(x,lamp.y+.1,z),down,mesh(link)),a=cast(v(x,lamp.y-1,z),up,mesh(frame)),c=cast(v(x,lamp.y-1,z),up,[cores[faces.indexOf(frame)]])
  const gap=b&&a?a.y-b.y:null,core=b&&c?c.y-b.y:null
  upfaces.push({dx,gap,core,baseY:b?.y,lensY:c?.y})
  if(gap===null||Math.abs(gap)>eps||core<-eps)warnings.push({id,name:frame.name,dx,gap,core,why:'lens'})
 }
 hits[frame.name]={feet,minFoot,maxFoot,upfaces}
}
for(const [i,id] of route.entries()){
 tracePart(id,lamps[i],get(id,'link pedestal'))
 tracePart('H01',repeat[i],get('H01','signal bridge'))
}
tracePart('P10',reply,get('P10','return bridge'))
const transitions=[],angles=[],missing=[],prev=Array(17).fill(0)
const lightState=m=>m.material.color.r>.75?1:m.material.color.g>.75?2:0
const rec=new Map()
for(const reverse of [false,true])for(let t=first;t<=last;t++){
 const f=reverse?last-(t-first):t,{t:time,c}=set(f)
 const values=cores.map(m=>lightState(m))
 const sign=JSON.stringify(values)
 if(reverse){test(rec.get(f)===sign,'reverse '+f);continue}rec.set(f,sign)
 for(let i=0;i<17;i++)if(prev[i]!==values[i]){transitions.push({f,part:faces[i].name,from:prev[i],to:values[i]});prev[i]=values[i]}
 if(time.shot.rig==='reveal'){
  const objs=[]
  w.scene.traverseVisible(m=>{if(m.isMesh&&!m.isInstancedMesh&&!m.material.transparent)objs.push(m)})
  for(const m of cores.slice(0,9)){
   const a=m.getWorldPosition(v()),p=a.clone().project(cam)
   ray.set(cam.position,a.clone().sub(cam.position).normalize())
   const k=ray.intersectObjects(objs,false)[0]
   if(k?.object!==m||Math.abs(p.x)>=1||Math.abs(p.y)>=1)missing.push({f,part:m.parent.name,first:k?.object.parent.name,xy:p.toArray()})
  }
 }
}
for(const n of [987,872,1,988,999,1000,1]){
 set(frameOf(n,1));test(faces.every(o=>o.visible===(n>=988)),'future leak '+n)
}
for(const k of files)test(hashes[k]===sha(k),'changed input '+k)
w.dispose()
console.log(JSON.stringify({result:warnings.length||missing.length?'REVIEW':'PASS',hashes,first,last,hits,warnings,missingCount:missing.length,missing:missing.slice(0,8),transitions},null,2))
