// Inspect the actual D02 endpoint and the two faces meeting at the elbow.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,msg)=>{if(!ok)throw Error(msg)}
check(state.days.length===+end&&+end>=600,'exact exported prefix')
const deps=['data/state.json','scene/index.js','scene/layout.js','scene/terminal.js','scene/service.js','scene/pad.js','film/timeline.js']
const hashes=Object.fromEntries(deps.map(k=>[k,createHash('sha256').update(read(k)).digest('hex')]))
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js')
const w=createWorld(T,state),site=w.objects.get('D02'),feed=site.getObjectByName('D02 • umbilical')
const values=[]
for(const sol of [535,573,600,534,535]){
 const t=atFrame(frameOf(sol,1))
 w.update(state.days[sol-1],t.seconds,{phase:t.phase,quality:'film'})
 if(sol<535){check(!site.visible,'visible before commissioning');continue}
 const lead=feed.children.filter(m=>m.isMesh),pad=site.children.filter(m=>m.isMesh)
 const ray=new T.Raycaster(),pairs=[]
 const facing=(nodes,point,d)=>{ray.set(point,d);return ray.intersectObjects(nodes,false)[0]?.point}
 for(const y of [.379,.394,.409])for(const z of [94.979,95,95.021]){
   const a=facing(lead,v(110.07,y,z),v(-1,0,0)),b=facing(pad,v(109.49,y,z),v(1,0,0))
   check(a&&b,'missing feed '+y+' '+z)
   pairs.push([a.x,b.x])
 }
 const err=Math.max(...pairs.map(([a,b])=>Math.abs(a-b)))
 const overhang=[]
 for(const z of [95.45,95.75,95.98]){
   const a=facing(lead,v(108,.54,z),v(0,-1,0))
   overhang.push(a?.y??null)
 }
 const feedTop=[]
 for(const z of [94.2,94.44,94.6])feedTop.push(facing(lead,v(108,.54,z),v(0,-1,0))?.y??null)
 for(const x of [108.47,108.66,109.11,109.54])feedTop.push(facing(lead,v(x,.54,95),v(0,-1,0))?.y??null)
 check(err<1e-6&&pairs.every(([a,b])=>Math.abs(a-109.78)<1e-6)&&overhang.every(y=>y===null||y<.09)&&feedTop.every(y=>y>.45),'endpoint or grid overhang')
 values.push({sol,pairs,maxAbsGapM:err,overhang,feedTop})
}
w.dispose()
console.log(JSON.stringify({result:'PASS',hashes,values},null,2))
