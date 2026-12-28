// Independent distance field at the twelve occupied E14 stations.
// It measures the suit geometry, not the ledger or the declared restraint point.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end='700']=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,why)=>{if(!ok)throw Error(why)}
check(+end>=700&&+end===state.days.length,'requires exact prefix through E14')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/motion.js','scene/crew.js','scene/pad.js','scene/cabin.js','scene/kit.js']
const hash=b=>createHash('sha256').update(b).digest('hex'),sha=k=>hash(read(k))
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...x)=>new T.Vector3(...x)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed,viewMatrix}=await mod('film/camera.js')
const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),mesh=g=>g.children.filter(m=>m.isMesh)
const ship=w.vehicles.get('D02'),body=ship.getObjectByName('D • sprung cabin'),deck=mesh(body)
const measure=(list,src,dir)=>{ray.set(src,dir);return ray.intersectObjects(list,false)[0]?.point}
const report=[],f=frameOf(670),clock=atFrame(f),c=directed(clock),day=state.days[669]
w.update(day,clock.seconds,{eye:c.eye,phase:clock.phase,quality:'film',section:!!c.section,selected:clock.shot.target})
for(const id of day.arrivals){
 const g=w.crewObjects.get(id),solid=mesh(g),rear=v(0,0,-1),front=v(0,0,1),origin=g.getWorldPosition(v()),src=(x,y,z)=>origin.clone().add(v(x,y,z))
 let m=1
 for(let i=-4;i<=4;i++)for(let j=0;j<50;j++){
   const x=.045*i,y=.54+.0093*j
   const suit=measure(solid,src(x,y,-.42),front),chair=measure(deck,src(x,y,-.38),rear)
   if(suit&&chair&&chair.z>origin.z-.65&&suit.z<origin.z)m=Math.min(m,suit.z-chair.z)
 }
 check(m<1,'missing geometry '+id)
 const zmin=Math.min(...solid.map(o=>new T.Box3().setFromObject(o,true).min.z))
 report.push({id,minBackClearanceM:m,suitRearM:origin.z-zmin,footY:origin.y})
}
for(const k of files)check(hashes[k]===sha(k),'changed input '+k)
w.dispose()
console.log(JSON.stringify({hashes,sol:670,f,report,min:Math.min(...report.map(m=>m.minBackClearanceM)),max:Math.max(...report.map(m=>m.minBackClearanceM)),scope:'9 x 50 parallel sight lines below the shoulder on each suit, to the front of the back plate only'},null,2))
