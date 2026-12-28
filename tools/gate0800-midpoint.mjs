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
const digits=g.children.filter(m=>m.isMesh&&Math.abs(m.position.z-5.959)<1e-6).sort((a,b)=>a.position.x-b.position.x)
test(digits.length===4,'yield positions')
const cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),a=v(),p=v(),l=v(),groups=['tag','reading','left','right','stops','base']
const rows=[],min={},total={},frontrays={},issues=[]
for(const k of groups){min[k]={marginPx:Infinity};total[k]=0;frontrays[k]=0}
for(let f=2479;f<=2513;f++){
 const t=atFrame(f),c=directed(t),d=st.days[t.sol-1]
 test(c.mm===23.4&&c.shiftX===-3.24,'wrong shift at '+f)
 test(Math.round(1000*d.ledger.food.produced/d.mature)===1274,'wrong weight')
 w.update(d,t.seconds,{quality:'film',eye:c.eye,section:!!c.section,selected:t.shot.target,phase:t.phase})
 cam.position.fromArray(c.eye);cam.up.fromArray(c.up??[0,1,0]);cam.lookAt(...c.at)
 cam.aspect=16/9;cam.filmGauge=36;cam.filmOffset=c.shiftX;cam.setFocalLength(c.mm)
 cam.near=Math.max(.022,Math.min(4,c.focus*.012));cam.far=3600;cam.updateProjectionMatrix();cam.updateMatrixWorld()
 let parts=[],margin={},rays=0
 g.traverseVisible(m=>{if(m.isMesh)parts.push(m)})
 const frame=(m,i,k)=>{
  p.fromBufferAttribute(m.geometry.attributes.position,i).applyMatrix4(m.matrixWorld).project(cam)
  const q=Math.min((1-Math.abs(p.x))*480,(1-Math.abs(p.y))*270)
  test(q>0&&Math.abs(p.z)<1,k+' clipped at '+f)
  if(q<min[k].marginPx)min[k]={marginPx:q,f}
  margin[k]=Math.min(margin[k]??Infinity,q);total[k]++
 }
 const sight=(m,u,k)=>{
  // The box diagonal itself can coincide with a shared triangle edge. Sample 5 micrometres into a face.
  u.x+=.000003;u.y+=.000004;ray.set(cam.position,u.clone().sub(cam.position).normalize())
  const h=ray.intersectObjects(parts,false)[0]
  rays++;frontrays[k]++
  if(!h||m!==h.object||h.point.distanceTo(u)>.000002)issues.push({f,k,dist:h?.point.distanceTo(u),at:u.toArray(),hit:h?.point.toArray(),same:h?.object===m})
 }
 const digitCounts=[];const outlines=['152620 1030','0516364544030040','06464510','364640 360242']
 for(const m of digits){
  const o=m.geometry.attributes.position;digitCounts.push(o.count/24)
  for(let i=0;i<o.count;i++)frame(m,i,'reading')
  const expected=[]
  for(const line of outlines[digitCounts.length-1].split(' ')){
   for(let u=0;u<line.length-2;u+=2){
    const [x0,y0,x1,y1]=[...line.slice(u,u+4)].map(Number);expected.push([((x0+x1)/2-2)*.238/6,((y0+y1)/2-3)*.238/6])
   }
  }
  for(let i=0;i<o.count;i+=24){
   let ctr=v(),z=-Infinity
   for(let j=i;j<i+24;j++){ctr.add(l.fromBufferAttribute(o,j));z=Math.max(z,l.z)}
   ctr.multiplyScalar(1/24);const [sx,sy]=expected[i/24];test(Math.hypot(ctr.x-sx,ctr.y-sy)<1e-7,'wrong digit centre');ctr.z=z;sight(m,ctr.applyMatrix4(m.matrixWorld),'reading')
  }
 }
 test(digitCounts.join()==='3,7,3,4','unexpected glyphs '+digitCounts)
 for(const m of g.children.filter(m=>m.isMesh&&!digits.includes(m))){
  const {position:o,normal:n}=m.geometry.attributes
  for(let i=0;i<o.count;i++){
   const {x,y,z}=a.fromBufferAttribute(o,i)
   if(x>-1.92&&x<-.17&&z>5.78&&y>.46&&y<1.68)frame(m,i,y>1.06?'tag':'reading')
   if(x>3.48&&x<6.56&&z>7.3&&y<=.22)frame(m,i,[3.853,4.767,5.273,6.187].some(q=>Math.abs(q-x)<.069)&&z>=7.3594?'stops':'base')
   if(n.getZ(i)<.999999)continue
   if((Math.abs(z-(5.889+.223*1.344/6*.115))<.000001&&y>1.15&&y<1.56&&x<-.4&&x>-1.62)||
      (Math.abs(z-(5.959+.187/6*.115))<.000001&&y>.61&&y<.88&&x<-.29&&x>-.75)){
    let u=v()
    if(i+3>=o.count||n.getZ(i+3)<.999999)continue
    for(let j=i;j<i+4;j++)u.add(l.fromBufferAttribute(o,j))
    sight(m,u.multiplyScalar(.25).applyMatrix4(m.matrixWorld),y>1.06?'tag':'reading')
    for(let j=i+1;j<i+4;j++)frame(m,j,y>1.06?'tag':'reading')
    i+=3
   }
  }
 }
 deck.traverseVisible(m=>{
  if(!m.isMesh)return
  const o=m.geometry.attributes.position
  for(let i=0;i<o.count;i++)frame(m,i,o.getX(i)<5.02?'left':'right')
 })
 for(const [k,coords] of [['stops',[3.853,4.767,5.273,6.187]],['left',[4.31]],['right',[5.73]]]){
   if(k!=='stops'&&f<2497)continue
   for(const x of coords){
    // Original failed witness. This point on the case plaque is screened by the sprout relief.
    const m=k==='stops'?g:deck,at=v(x,k==='stops'?.158:.53,k==='stops'?7.458:6.231).applyMatrix4(m.matrixWorld)
    ray.set(cam.position,at.clone().sub(cam.position).normalize())
    const h=ray.intersectObjects(parts,false)[0];rays++;frontrays[k]++
    if(!h||h.object.parent!==m||h.point.distanceTo(at)>.000003)issues.push({f,k,dist:h?.point.distanceTo(at),at:at.toArray()})
   }
 }
 test(groups.every(k=>margin[k]>0)&&rays>45,'assembly missing '+f)
 rows.push({f,sol:d.sol,margin,rays})
}
w.dispose()
for(const k of Object.keys(hashes))test(hashes[k]===sha(k),'source changed '+k)
console.log(JSON.stringify({result:issues.length?'FAIL':'PASS',hashes,gate:[960,540],mm:23.4,shiftX:-3.24,scope:'Actual exposed/stowed vertices at every sampled pose. G09 local rays to stroke centres and steel stop fronts. Case sight lines only after f2497, including f2497.',min,total,frontrays,issues:issues.slice(0,5),failCount:issues.length,rows},null,2))
if(issues.length)process.exitCode=1
