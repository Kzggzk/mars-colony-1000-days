// Isolated diagnostic. No PNG is written or reused. Run against an existing
// scratch job: node why.mjs ../sol-work > cause.json
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const job=path.resolve(process.argv[2]||'.')
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'))
const lock=read(path.join(job,'project.json'))
assert.equal(lock.project,'SOL 1000')
assert.equal(lock.lockSHA256,'d6fe944a7dcfe088a57670616420c2f9b92d6d9d104d219eedece243c66e6b54')
process.chdir(path.join(job,'.studio'))
const local=file=>import(pathToFileURL(path.resolve(file)))
const {studio}=await local('tools/studio.mjs')
const {atFrame}=await local('film/timeline.js')
const {viewMatrix,directed}=await local('film/camera.js')
const {portrait}=await local('film/portrait.js')
const T=await local('node_modules/three/build/three.module.js')
const sha=x=>createHash('sha256').update(x).digest('hex')
const ref=read('evidence/release/plates/final-phone.json')
for(const [file,h] of Object.entries(ref.inputSha256))assert.equal(sha(fs.readFileSync(file)),h)
const settings={w:1080,h:1920,samples:4,cinema:true,portrait:true}
const target=3264
const rows=[]
for(const prep of [[],['R0'],['R1'],['R53','R2252'],['R2252','R53'],['R2252','R0'],['R3263'],['U0'],['B0'],['B2252'],['R2252','B0'],['R0','B2252']]){
  const worker=await studio(settings)
  try{
    const steps=prep.map(t=>{
      const c=atFrame(Number(t.slice(1))),v=portrait(c)
      return {f:c.frame,type:t[0],opts:{quality:'film',selected:c.shot.target,phase:c.phase,eye:v.eye,section:!!v.section}}
    })
    const before=await worker.page.evaluate(steps=>{
      const {app,data,atFrame}=sol1000
      const circles=['feet','plinth'].map(n=>app.world.scene.getObjectByName('Ambient contact • '+n))
      const history=[]
      for(const {f,type,opts} of steps){
        if(type==='R')app.draw(f,{mode:'film',film:true})
        else {
          const c=atFrame(f)
          app.world.update(data.days[c.sol-1],c.seconds,opts)
          // Counterfactual in this disposable browser only. Ask Three.js to
          // populate precisely the two normal lazy caches. Touch no vertices,
          // materials, clocks, sort function, projection or output files.
          if(type==='B')for(const m of circles)m.computeBoundingSphere()
        }
        history.push(circles.map(m=>m.boundingSphere?.center.toArray()??null))
      }
      return history
    },steps)
    const {img,report,rec}=await worker.grab(target,'film',null,'image/png',.985)
    assert.deepEqual(rec.views[0].preset,portrait(atFrame(target)))
    const result=await worker.page.evaluate(async()=>{
      const {world,r}=sol1000.app
      const hash=async a=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',a))).map(n=>n.toString(16).padStart(2,'0')).join('')
      const list=r.renderLists.get(world.scene,0)
      const entries=list.transparent.filter(d=>d.object.name.startsWith('Ambient contact • '))
      const order=entries.map(d=>d.object.name.split(' • ')[1])
      const z=entries.map(d=>d.z)
      const centers=entries.map(d=>d.object.boundingSphere.center.toArray())
      const signature=async objects=>hash(new TextEncoder().encode(JSON.stringify(objects)))
      const geometry=await signature(await Promise.all(entries.slice().sort((a,b)=>a.id-b.id).map(async d=>{
        const o=d.object,m=d.material
        return [o.name,o.count,d.groupOrder,d.renderOrder,m.color.toArray(),o.matrixWorld.toArray(),
                await hash(o.instanceMatrix.array.subarray(0,o.count*16)),await hash(m.map.image.data)]
      })))
      const rest=await signature([list.opaque,list.transmissive,list.transparent].map(a=>a.filter(x=>!entries.includes(x)).map(d=>[d.object.name,d.id,d.material.id])))
      return {order,z,centers,geometry,rest}
    })
    const digest=sha(img)
    rows.push({prep,before,...result,sha256:digest,match:digest===ref.rows[target][3],calls:report.drawCalls,triangles:report.triangles})
  } finally {await worker.close()}
}
// Pure matrix calculation for each integer clock; no additional frames rendered.
// This compares the first two full-render contexts, not the visibility or pixels.
function compare(which,dir,aspect){
  const cam=new T.PerspectiveCamera(),hits=[]
  const center=rows.map(row=>['feet','plinth'].map(id=>new T.Vector4(...row.centers[row.order.indexOf(id)],1)))
  const axes=[2,4,6].map(i=>({prep:rows[i].prep,orderChangesComparedToR0:0}))
  const depth=(vec,m)=>vec.clone().applyMatrix4(m).z
  for(let f=0;f<=3455;f++){
    const matrix=viewMatrix(T,cam,dir(atFrame(f)),aspect)
    const feetFirst=idx=>depth(center[idx][0],matrix)>=depth(center[idx][1],matrix)
    const baseline=feetFirst(1)
    for(const [j,i] of [2,4,6].entries())if(feetFirst(i)!==baseline)axes[j].orderChangesComparedToR0++
    if(f===target)for(const i of [0,1,2,3,4,5,6]){
      const calc=center[i].map(v=>depth(v,matrix))
      if(which==='phone')assert.ok(calc.every((v,k)=>Math.abs(v-rows[i].z[rows[i].order.indexOf(['feet','plinth'][k])])<1e-7))
      hits.push({prep:rows[i].prep,feetMinusPlinth:calc[0]-calc[1]})
    }
  }
  return {view:which,integerMatricesOnly:3456,axes,targetDepthChecks:hits}
}
const camera=[compare('wide',directed,16/9),compare('phone',portrait,9/16)]
const pair=[rows[3],rows[4]]
assert.equal(pair[0].geometry,pair[1].geometry)
assert.equal(pair[0].rest,pair[1].rest)
assert.notDeepEqual(pair[0].order,pair[1].order)
const classes=Object.fromEntries(['feet','plinth'].map(k=>[k,[...new Set(rows.filter(r=>r.order[0]===k).map(r=>r.sha256))]]))
for(const [file,h] of Object.entries(ref.inputSha256))assert.equal(sha(fs.readFileSync(file)),h)
console.log(JSON.stringify({target,expectedSHA256:ref.rows[target][3],settings,
 symbols:{R:'real draw',U:'only CPU day and phase',B:'CPU day and phase plus only the two instance bounding-sphere calculations; diagnostic only'},
 classes,camera,rows},null,2))
