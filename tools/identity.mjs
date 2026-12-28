// An offline visibility pass on the same final scene. Export RGB object labels
// through the real depth buffer. No cables count as a view of their parent.
// Usage: node tools/identity.mjs DIR WIDTH HEIGHT 750:whole 71:film ...
import {mkdirSync,writeFileSync,readFileSync} from 'node:fs'
import {strict as assert} from 'node:assert'
import {createHash} from 'node:crypto'
import {frameOf,atFrame} from '../film/timeline.js'
import {studio} from './studio.mjs'
const [dest,width,height,...items]=process.argv.slice(2)
const w=+width,h=+height,sha=x=>createHash('sha256').update(x).digest('hex')
const state=JSON.parse(readFileSync('data/state.json'))
const keys=state.modules.concat(state.crew).map(z=>z.id)
for(const ev of state.events.filter(e=>e.kind==='supply'))keys.push(ev.id+'-SHIP',ev.id+'-CART')
assert.equal(keys.length,new Set(keys).size);assert.ok(keys.length<=253)
assert.ok(items.length&&w>=320&&h>=180)
const codes=Object.fromEntries(keys.map((id,j)=>[id,[j+1,(37*j+71)%253+1,(151*j+17)%251+1]]))
mkdirSync(dest,{recursive:true})
const s=await studio({w,h,cinema:true,samples:2})
const manifest={schema:2,end:state.days.length,w,h,codes,hashes:{},frames:[]}
for(const k of ['data/state.json','tools/identity.mjs','ui/render.js','ui/studio.js','film/camera.js','film/timeline.js','scene/index.js','scene/pad.js','scene/cabin.js','scene/crew.js','scene/layout.js','tools/label-check.py'])
 manifest.hashes[k]=sha(readFileSync(k))
try{
 for(const term of items){
   const [raw,mode,id='T01']=term.split(':')
   const f=mode==='film'?+raw:frameOf(+raw,1),sol=atFrame(f).sol,d=state.days[sol-1]
   assert.ok(d)
   assert.match(term,/^\d+:(whole|film)$/)
   const name=term.replaceAll(':','-')
   const {img,rec,report}=await s.grab(f,mode,id,'image/png')
   assert.equal(report.width,w);assert.equal(report.height,h)
   const data=await s.page.evaluate(({codes,w,h})=>{
     const {app}=sol1000,{r,cam,world}=app,{scene}=world
     const lib=new Map(),undo=[]
     // Preserve actual vertex transformations, culling, fragment discards
     // and depth. Omit purely translucent overlays; glass is treated as a
     // surface, avoiding a claim that something behind a panel was seen.
     function label(old,key){
       const uid=old.uuid+'-'+key
       if(lib.has(uid))return lib.get(uid)
       const mat=old.clone()
       if(old.isShaderMaterial)mat.uniforms=old.uniforms
       mat.transparent=false;mat.depthWrite=true;mat.depthTest=true
       mat.blending=0;mat.dithering=false;mat.fog=old.fog
       const rgb=Float32Array.from(codes[key]||[0,0,0],v=>v/255)
       const id=old.customProgramCacheKey()
       mat.customProgramCacheKey=()=>id+'-id-pass'
       mat.onBeforeCompile=function(sh,b){
          old.onBeforeCompile.call(this,sh,b)
          sh.uniforms.objectLabel={value:rgb}
          const j=sh.fragmentShader.lastIndexOf('}')
          sh.fragmentShader='uniform vec3 objectLabel;\n'+sh.fragmentShader.slice(0,j)+'\n gl_FragColor=vec4(objectLabel,1.0);\n'+sh.fragmentShader.slice(j)
       }
       lib.set(uid,mat)
       return mat
     }
     const transit=new Map()
     for(const ship of world.vehicles.values())if(ship.visible){
       const event=ship.userData.eventId,cart=ship.getObjectByName('Cargo pallet')
       if(!codes[event+'-SHIP']||!cart)throw Error('Missing transportation owner')
       transit.set(ship,event+'-SHIP');transit.set(cart,event+'-CART')
     }
     const masks=[]
     scene.traverseVisible(o=>{
       if(!o.isMesh&&!o.isLine&&!o.isPoints&&!o.isSprite)return
       const old=o.material
       if(!o.isMesh||!old||old.opacity===0||o.name.includes('Ambient contact')||!old.depthTest&&old.transparent||old.transparent&&!old.depthWrite&&old.opacity>=.99){
         masks.push(o);return
       }
       let owner=''
       for(let q=o;q;q=q.parent){
         if(q.name.endsWith(' • umbilical'))break
         const id=transit.get(q)||q.userData.moduleId||q.userData.crewId
         if(id){owner=id;break}
       }
       undo.push([o,old])
       o.material=Array.isArray(old)?old.map(m=>label(m,owner)):label(old,owner)
     })
     const shadows=r.shadowMap.enabled
     let png
     try{
       for(const m of masks)m.visible=false
       r.shadowMap.enabled=false;r.setRenderTarget(null);r.setViewport(0,0,w,h);r.setScissorTest(false)
       r.clear();r.render(scene,cam)
       png=r.domElement.toDataURL('image/png').split(',')[1]
     }finally{
       r.shadowMap.enabled=shadows
       for(const m of masks)m.visible=true
       for(const [m,old] of undo)m.material=old
       for(const m of lib.values())m.dispose()
     }
     return png
   },{codes,w,h})
   assert.deepEqual(s.errors,[]);assert.deepEqual(s.network,[])
   const idImg=Buffer.from(data,'base64')
   writeFileSync(dest+'/'+name+'.png',img)
   writeFileSync(dest+'/'+name+'-ids.png',idImg)
   const repeat=await s.grab(f,mode,id,'image/png')
   assert.equal(sha(img),sha(repeat.img),'normal pass changed after identity probe')
   const entry={name,f,sol,mode,active:d.active,crew:report.crew,rec,picture:sha(img),labels:sha(idImg)}
   manifest.frames.push(entry)
   console.error(name,sol,report.triangles,sha(img).slice(0,12))
 }
 writeFileSync(dest+'/label-manifest.json',JSON.stringify(manifest,null,2)+'\n')
}finally{await s.close()}
