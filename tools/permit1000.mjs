// Read-only contacts in D02 coordinates, no pose imports. Node permit1000.mjs REPO
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
const root=resolve(process.argv[2]),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const test=(ok,why)=>{if(!ok)throw Error(why)},sha=k=>createHash('sha256').update(read(k)).digest('hex')
const hashes=Object.fromEntries(['data/state.json','film/timeline.js','film/camera.js','scene/index.js','scene/kit.js','scene/pad.js','scene/permit.js','scene/motion.js'].map(k=>[k,sha(k)]))
const st=JSON.parse(read('data/state.json'));test(st.days.length===1000,'exact prefix')
const T=createRequire(src('package.json'))('three'),v=(...a)=>new T.Vector3(...a)
const {createWorld}=await mod('scene/index.js'),{atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js')
const w=createWorld(T,st),ship=w.vehicles.get('D02'),body=ship.getObjectByName('D • sprung cabin'),outer=body.getObjectByName('D • pressure shell')
const bolt=ship.getObjectByName('E18 • bolt'),panel=ship.getObjectByName('E18 • door panel'),post=ship.getObjectByName('E18 • fixed pole')
const list=o=>o.children.filter(m=>m.isMesh),ray=new T.Raycaster(),rows=[],errors=[]
// All contact checks inspect finite delivered faces. No call to permitPose.
const $=s=>ship.getObjectByName('E18 • '+s),V=(...a)=>v(...a).applyMatrix4(panel.matrixWorld)
const guide=$('crosshead guides'),ram=$('pushrod'),drive=$('linear drive'),yes=$('EXIT'),no=$('HOLD'),amber=$('side hold')
const bank=ship.getObjectByName('D02 • E18 permit'),cart=ship.getObjectByName('Cargo pallet'),ramp=ship.getObjectByName('Cargo guides'),cam=new T.PerspectiveCamera()
const {viewMatrix}=await mod('film/camera.js')
const stats={maxSideM:0,maxRamM:0,maxBackM:0,maxFrontM:0,maxMountM:0,maxTravelDiffM:0,crossProbes:0,mountProbes:0,ramProbes:0,poleProbes:0,reverse:0,tipPixels:[],plateStrokes:0,lamps:0,nearestBorderPx:1e6}
const check=(ok,why,info)=>{if(!ok&&errors.length<24)errors.push({why,info})}
const max=(k,diff)=>{stats[k]=Math.max(stats[k],Math.abs(diff))}
const cut=(o,p,d,k)=>{
 ray.set(V(...p),v(...d));const hit=ray.intersectObjects(list(o),false)[0]
 test(hit,'ray missed '+o.name+' '+[...p,...d].join(','))
 stats[k]++;return panel.worldToLocal(hit.point.clone())
}
const bound=o=>new T.Box3().setFromObject(o,true),rec=new Map()
const first=frameOf(967),last=frameOf(967,1),y=-.296,z=.044
const hits=(g,p,d)=>cut(g,p,d,'crossProbes'),pole=(g,p,d)=>cut(g,p,d,'poleProbes'),act=(g,p,d)=>cut(g,p,d,'ramProbes'),mount=(g,p,d)=>cut(g,p,d,'mountProbes')
const right=[1,0,0],left=[-1,0,0],front=[0,0,1],back=[0,0,-1]
function verify(f,inv=false){
 const t=atFrame(f),c=directed(t)
 w.update(st.days[t.sol-1],t.seconds,{eye:c.eye,selected:'D02',phase:t.phase,quality:'film',section:!!c.section})
 viewMatrix(T,cam,c,16/9)
 test(bank.visible&&st.days[t.sol-1].arrivals.length===16,'manifest')
 const tip=pole(bolt,[.12,y,z],left).x,end=pole(post,[-.02,y,z],right).x
 const gap=end-tip,lit=gap<=1e-6
 const pip=outer.children.filter(m=>m.isGroup&&m!==bank&&m.position.y>5.42&&m.position.y<5.87&&Math.abs(Math.hypot(m.position.z,m.position.x)-3.028)<1e-6&&m.visible)
 const flags=[yes.visible,no.visible,amber.visible,pip.length]
 const row={f,phase:t.phase,sol:t.sol,gap,tip,end,lit,flags,cart:cart.getWorldPosition(v()).toArray(),rotation:cart.rotation.x,ramp:ramp.rotation.x,bodyY:body.getWorldPosition(v()).y}
 const sign=JSON.stringify(row)
 // Sample the true front and outer radial lamp meshes, independent of controller flags.
 const frontBank=lit?yes:no,paint=lit?'62ffe0':'ff681f'
 const colorAt=h=>new T.Color().fromBufferAttribute(h.object.geometry.attributes.color,h.face.a).getHexString()
 for(let i=0;i<16;i++){
   const pos=V(-.885+(i%4)*.137,.331-Math.floor(i/4)*.129,.166)
   ray.set(pos,v(0,0,-1))
   const light=ray.intersectObjects(list(frontBank),false)[0];test(light&&colorAt(light)===paint,'lamp mismatch '+i+' f'+f)
   const j=(i%8)>>1,a=(i%2?1:-1)*(.53+j*.127),out=v(Math.sin(a),0,Math.cos(a))
   const outerPos=v(0,5.798-Math.floor(i/8)*.327,0).addScaledVector(out,3.123).applyMatrix4(body.matrixWorld)
   ray.set(outerPos,out.clone().negate())
   const h=ray.intersectObjects(lit?pip.flatMap(list):list(amber),false)[0]
   test(h&&colorAt(h)===paint,'sidelight mismatch '+i+' f'+f)
   stats.radialAndFace=(stats.radialAndFace||0)+2
 }
 if(inv){stats.reverse++;check(rec.get(f)===sign,'reverse '+f);return}
 rec.set(f,sign);rows.push(row)
 check(gap>=-1e-6&&gap<.180001,'tip intrusion or overrun',row)
 check(yes.visible===lit&&no.visible===!lit&&amber.visible===!lit&&pip.length===(lit?16:0),'lights vs physical touch',row)
 for(const dy of [-.016,0,.016])for(const dz of [-.011,0,.011]){
   const a=pole(bolt,[.108,y+dy,z+dz],left).x,b=pole(post,[-.02,y+dy,z+dz],right).x
   max('maxTravelDiffM',(b-a)-gap)
 }
 for(const x of [-.242,-.22775,-.214]){
   for(const dy of [-.0201,0,.0201]){
     const fg=hits(guide,[x,y+dy,z],front),fs=hits(bolt,[x,y+dy,.082],back)
     const bg=hits(guide,[x,y+dy,z],back),bs=hits(bolt,[x,y+dy,.001],front)
     max('maxFrontM',fg.z-fs.z);max('maxBackM',bg.z-bs.z)
   }
   for(const dz of [-.0117,.0002,.0117])for(const s of [-1,1]){
    const u=hits(guide,[x,y,z+dz],[0,s,0]),lo=hits(bolt,[x,y+s*.051,z+dz],[0,-s,0])
    max('maxSideM',u.y-lo.y)
   }
 }
 for(const [a,b]of [[0,.0001],[.0062,.0062],[-.0062,.0062],[-.0062,-.0062],[.0062,-.0062]]){
   const p=[-.941,y+a,z+b],q=[.200,y+a,z+b]
   max('maxRamM',act(drive,q,left).x-act(ram,p,right).x)
   max('maxRamM',act(ram,q,left).x-act(bolt,p,right).x)
 }
 for(const s of [-1,1])for(const off of [-.062,.0001,.062])for(const dz of [-.039,0,.039]){
   const x=s*.814+off
   max('maxMountM',mount(panel,[x,-.65,-.081+dz],[0,1,0]).y-mount(outer,[x,-.562,-.081+dz],[0,-1,0]).y)
   max('maxMountM',mount(panel,[x,-.301+dz,-.216],front).z-mount(outer,[x,-.301+dz,-.15],back).z)
 }
 if(t.shot.rig==='permit'){
   const all=[];ship.traverseVisible(q=>{if(q.isMesh)all.push(q)})
   const sight=(point,target,name)=>{
    const uv=point.clone().project(cam),margin=Math.min(480*(1-Math.abs(uv.x)),270*(1-Math.abs(uv.y)))
    stats.nearestBorderPx=Math.min(stats.nearestBorderPx,margin)
    ray.set(cam.position,point.clone().sub(cam.position).normalize())
    const h=ray.intersectObjects(all,false)[0]
    check(margin>0&&h&&h.object.parent===target,'blocked '+name+' '+f,{seen:h?.object.parent.name,position:point.toArray(),margin})
   }
   for(const g of [$('manifest'),lit?yes:no]){
    const m=list(g)[0],p=m.geometry.attributes.position
    let n=0
    for(let i=0;i+24<=p.count;i+=24){
      const o=v();for(let j=0;j<24;j++)o.add(v().fromBufferAttribute(p,i+j));o.multiplyScalar(1/24)
      if(g!==$('manifest')&&o.z>.04)break
      sight(o.applyMatrix4(m.matrixWorld),g,'stroke');n++;stats.plateStrokes++
    }
    check(n>=7,'missing label strokes '+f,n)
   }
   const lamps=lit?yes:no
   for(let j=0;j<16;j++){
    const x=-.885+j%4*.137,yy=.331-Math.floor(j/4)*.129
    sight(V(x,yy,.126),lamps,'lamp '+j);stats.lamps++
   }
   sight(V(tip-.004,y,.064),bolt,'moving tip')
   sight(V(end+.006,y,.088),post,'seat')
   stats.tipPixels.push([f,Math.abs((V(tip,y,.064).project(cam).x-V(end,y,.064).project(cam).x)*480)])
 }
}
for(let f=first;f<=last;f++)verify(f)
for(let f=last;f>=first;f--)verify(f,true)
for(const key of ['maxSideM','maxRamM','maxFrontM','maxBackM','maxMountM','maxTravelDiffM'])check(stats[key]<1e-6,key,stats[key])
const tail=(fn)=>rows.find((r,i)=>rows.slice(i).every(fn))?.f,lastRow=rows.at(-1)
const when={stable:tail(r=>Math.abs(r.bodyY-lastRow.bodyY)<1e-9),ramp:tail(r=>Math.abs(r.ramp-lastRow.ramp)<1e-9),parked:tail(r=>r.cart.every((a,i)=>Math.abs(a-lastRow.cart[i])<1e-9)&&Math.abs(r.rotation-lastRow.rotation)<1e-9),moving:rows.find(r=>r.gap<.18-1e-6)?.f,contact:tail(r=>r.lit)}
check(when.ramp<when.parked&&when.stable<when.parked&&when.parked<when.moving&&when.moving<when.contact&&last-when.contact>=1,'sequence',when)
for(let i=1;i<rows.length;i++)check(rows[i].gap<=rows[i-1].gap+1e-7,'retraction '+rows[i].f)
for(const sol of [968,966,872,780,670,573,800,1,1000]){
 const t=atFrame(frameOf(sol)),c=directed(t);w.update(st.days[t.sol-1],t.seconds,{eye:c.eye,selected:t.shot.target,phase:t.phase,quality:'film',section:!!c.section});check(!bank.visible,'leakage '+sol)
}
for(const k of Object.keys(hashes))test(hashes[k]===sha(k),'source changed '+k)
w.dispose()
console.log(JSON.stringify({result:errors.length?'FAIL':'PASS',hashes,first,last,stats,when,errors,rows},null,2));if(errors.length)process.exitCode=1
