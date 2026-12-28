// Read-only contacts in D02 coordinates, no pose imports. Node permit0900-bench.mjs REPO
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
const root=resolve(process.argv[2]),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const test=(ok,why)=>{if(!ok)throw Error(why)},sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(['data/state.json','film/timeline.js','film/camera.js','scene/index.js','scene/kit.js','scene/pad.js','scene/permit.js','scene/motion.js'].map(k=>[k,sha(k)]))
const st=JSON.parse(read('data/state.json'));test(st.days.length===900,'exact prefix')
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const w=createWorld(T,st),ship=w.vehicles.get('D02'),body=ship.getObjectByName('D • sprung cabin'),outer=body.getObjectByName('D • pressure shell')
const bolt=ship.getObjectByName('E16 • bolt'),panel=ship.getObjectByName('E16 • door panel'),post=ship.getObjectByName('E16 • fixed pole')
const list=o=>o.children.filter(m=>m.isMesh),ray=new T.Raycaster(),rows=[],errors=[]
function cast(o,p,d){
 const P=panel.localToWorld(v(...p)),D=v(...d)
 ray.set(P,D)
 const h=ray.intersectObjects(list(o),false)[0]
 return h?panel.worldToLocal(h.point.clone()):null
}
const measure=(p,d,a,b,index)=>{
 const x=cast(a,p,d),y=cast(b,p,d.map(v=>-v))
 return x&&y?Math.abs(x[index]-y[index]):null
}
const first=frameOf(872),last=frameOf(872,1)
for(const f of [first,Math.round((first+last)/2),last]){
 const t=atFrame(f),c=directed(t)
 w.update(st.days[t.sol-1],t.seconds,{eye:c.eye,selected:'D02',phase:t.phase,quality:'film'})
 const low=-.296
 const x=f===last?-.2116:-.3027
 const u=cast(panel,[x,low,.044],[0,1,0]),d=cast(panel,[x,low,.044],[0,-1,0])
 const top=cast(bolt,[x,low+.064,.044],[0,-1,0]),bottom=cast(bolt,[x,low-.064,.044],[0,1,0])
 const nose=cast(bolt,[.073,low,.044],[-1,0,0]),fixed=cast(post,[-.011,low,.044],[1,0,0])
 const rear=cast(panel,[x,low,.044],[0,0,-1]),lip=cast(panel,[x,low,.044],[0,0,1])
 const back=cast(bolt,[x,low,.001],[0,0,1]),front=cast(bolt,[x,low,.099],[0,0,-1])
 const tail=cast(bolt,[-.809,low,.044],[1,0,0])
 const bar=cast(panel,[-.10,low,.074],[-1,0,0])
 const gaps={lower:bottom?.y-d?.y,upper:u?.y-top?.y,back:back?.z-rear?.z,keeper:lip?.z-front?.z,tailVsKeeper:tail?.x-bar?.x,stroke:fixed?.x-nose?.x}
 rows.push({f,phase:t.phase,x,gaps,probe:{u,d,top,bottom,nose,fixed,tail,back,front,bar,lip,rear}})
 if(gaps.lower>.0001&&gaps.upper>.0001&&gaps.back>.0001&&gaps.stroke>.0001&&gaps.keeper>.0001)errors.push({f,why:'no bearing contact in guide cross-section'})
}
for(const k of Object.keys(hashes))test(hashes[k]===sha(k),'source changed '+k)
w.dispose()
console.log(JSON.stringify({result:errors.length?'REVIEW':'PASS',hashes,first,last,errors,rows},null,2))
