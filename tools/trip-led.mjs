// Compare actual separation, remote status light and local status light.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root]=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),check=(ok,why)=>{if(!ok)throw Error(why)}
check(state.days.length===700,'exact Sol 700')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/power.js','scene/bus.js','scene/industry.js']
const sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three')
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const w=createWorld(T,state),reports=[],errors=[]
for(let f=frameOf(630);f<=frameOf(638,1);f++){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t);w.update(d,t.seconds,{eye:c.eye,quality:'film',selected:t.shot.target,phase:t.phase,section:!!c.section})
 for(const id of ['P04','P05','P06']){
 const g=w.objects.get(id),b=w.objects.get('P07'),sh=b.getObjectByName('P • '+id+' shoe'),fx=b.getObjectByName('P • '+id+' fixed')
 const top=new T.Box3().setFromObject(sh,true).max.y,base=new T.Box3().setFromObject(fx,true).min.y,gap=base-top
 const lamps=g.children.filter(gr=>!gr.isMesh&&!gr.name&&Math.abs(gr.position.y-1.798)<.0001)
 const vis=lamps.filter(q=>q.visible)
 check(lamps.length===2&&vis.length===1,'local lamp exclusivity')
 const col=vis[0].children[0].geometry.attributes.color
 const x={f,id,sol:d.sol,gap,closed:gap<1e-6,bankGreen:b.getObjectByName('P • '+id+' connected').visible,localGreen:col.getY(0)>col.getX(0),circuitGreen:g.getObjectByName('P • BASE circuit').visible}
 if(x.closed!==x.bankGreen||x.closed!==x.localGreen)errors.push(x)
 if([630,631,637,638].includes(d.sol))reports.push(x)
 }
}
for(const k of files)check(hashes[k]===sha(k),'source changed '+k)
w.dispose()
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',hashes,errors,reports},null,2));process.exitCode=errors.length?1:0
