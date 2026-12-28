// D01 legacy seat test. E16 dummy restraints, clock and IDs
// remain unchanged. Inject ONLY the 16 suit dimensions in an in-memory bundle.
// No engine calls, future dates, material events or state edits.
// Triangle bench adapted from the independent reviewer clearance0900.mjs.
import {strict as assert} from 'node:assert'
// Read-only visibility, support & triangle intersection test of 16 short test figures in the physical D01 rack.
// No production animation, rig or suit dimension functions imported.
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
const [root,end='1000']=process.argv.slice(2),src=s=>resolve(root,s),read=s=>readFileSync(src(s)),mod=s=>import(pathToFileURL(src(s)))
const state=JSON.parse(read('data/state.json')),test=(ok,why)=>{if(!ok)throw Error(why)}
test(+end===1000&&+end===state.days.length,'requires exact prefix through E16')
const files=['data/state.json','film/timeline.js','film/camera.js','scene/layout.js','scene/index.js','scene/motion.js','scene/crew.js','scene/pad.js','scene/cabin.js','scene/receipt.js','scene/restraints.js','scene/helmet.js','scene/permit.js','scene/kit.js']
const hash=b=>createHash('sha256').update(b).digest('hex'),sha=k=>hash(read(k))
const hashes=Object.fromEntries(files.map(k=>[k,sha(k)]))
const T=createRequire(src('package.json'))('three'),v=(...x)=>new T.Vector3(...x)
const {atFrame,frameOf}=await mod('film/timeline.js'),{directed}=await mod('film/camera.js');
const {crewScale}=await mod('scene/motion.js');
const esbuild=createRequire(src('package.json'))('esbuild');
const source=await esbuild.build({write:false,platform:'node',bundle:true,format:'esm',entryPoints:[src('scene/index.js')],
  plugins:[{name:'test-only-sizing-jig',setup(build){build.onLoad({filter:/scene\/motion\.js$/},()=>{
    const text=read('scene/motion.js').toString(),target='export const crewScale=index=>';
    assert.ok(text.includes(target));
    return {contents:text.replace(target,target+'index>=96&&index<112?globalThis.fitFixture09B[index-96]:'),resolveDir:src('scene')};
  })}}]});
// Import a fresh, inspectable local probe. Avoid dependencies on a data URL.
import {mkdirSync,mkdtempSync,writeFileSync,rmSync} from 'node:fs'
mkdirSync(src('.cache'),{recursive:true})
const probe=mkdtempSync(src('.cache/bench-')),bundle=resolve(probe,'case.mjs')
let createWorld
try{
 const payload=source.outputFiles[0].contents
 writeFileSync(bundle,payload,{flag:'wx'})
 assert.equal(hash(readFileSync(bundle)),hash(payload))
 createWorld=(await import(pathToFileURL(bundle).href)).createWorld
}finally{rmSync(probe,{recursive:true,force:true})}
const aggregate=[];
for(const [label,dims] of Object.entries({westMinimum:Array(16).fill(.930)})){
 globalThis.fitFixture09B=dims;
 const sol=872;
 const support={rays:0,deck:0,bow:0,plate:0,pad:0,shoulder:0,slatMinGap:1};
 const gap=(k,d)=>{support[k]=Math.max(Math.abs(d),support[k]);assert.ok(Math.abs(d)<1e-6,k+' '+d)};
 const hit=(nodes,X,Y,Z,dx,dy,dz)=>{
  support.rays++;const h=new T.Raycaster(v(X,Y,Z),v(dx,dy,dz),0,1).intersectObjects(nodes,false)[0];
  assert.ok(h,'miss '+[X,Y,Z,dx,dy,dz]);return h.point;
 };

const w=createWorld(T,state),cam=new T.PerspectiveCamera(),ray=new T.Raycaster(),mesh=g=>g.children.filter(m=>m.isMesh)
// Copy the physical WEST deck, liner, frame and shell into a freestanding
// test fixture. Its world transform follows the dummy instrument carrier.
// Neither the real D01 nor the D02 manifests or source geometry are changed.
const ship=w.vehicles.get('D02'),instrument=ship.getObjectByName('D • sprung cabin');
const donor=w.vehicles.get('D01').getObjectByName('D • sprung cabin');
const body=donor.clone(true),deck=mesh(body);
const westSols=state.events.filter(e=>e.kind==='supply'&&e.targets.includes('D01')).map(e=>[e.start,e.people]);
assert.ok(westSols.every(([s,n])=>n<=12));
const linerTriangles=o=>mesh(o.getObjectByName('D • cabin liner')).reduce((n,m)=>n+m.geometry.index.count/3,0);
assert.equal(linerTriangles(body),linerTriangles(donor));assert.notEqual(linerTriangles(body),linerTriangles(instrument));
const spot=(g,x,y,z)=>v(x,y,z).applyMatrix4(g.matrixWorld)

const flight=state.events.find(e=>e.kind==="supply"&&e.start===sol);
const stats={frames:0,personFrames:0,staticPairs:0,animatedPairs:0,edgeTests:0,personPairs:0,closePairs:0,vertexPoses:0}
const errors=[],max=(k,x)=>{stats[k]=Math.max(stats[k],Math.abs(x))}
const inv=new T.Matrix4(),mat=new T.Matrix4(),slop=1e-6,axis=v(),tmp=v(),edge=new T.Ray()
const makeGeo=(objs,worldToSuit)=>{
 const rows=[]
 for(const m of objs){
  const {index,attributes:{position:p}}=m.geometry
  mat.multiplyMatrices(worldToSuit,m.matrixWorld)
  const pts=Array.from({length:p.count},(_,i)=>v().fromBufferAttribute(p,i).applyMatrix4(mat))
  const idx=index?.array||pts.map((q,n)=>n)
  for(let i=0;i<idx.length;i+=3){
   const points=[pts[idx[i]],pts[idx[i+1]],pts[idx[i+2]]]
   rows.push({tri:points,b:new T.Box3().setFromPoints(points)})
  }
 }
 return rows
}
function split(rows){
 const b=new T.Box3()
 for(const x of rows)b.union(x.b)
 if(rows.length<=8)return {b,rows}
 const dims=b.getSize(v()),k=dims.x>dims.y&&dims.x>dims.z?'x':dims.y>dims.z?'y':'z'
 rows.sort((a,c)=>a.b.max[k]+a.b.min[k]-c.b.max[k]-c.b.min[k])
 const n=rows.length>>1
 return {b,left:split(rows.slice(0,n)),right:split(rows.slice(n))}
}
function touch(a,b,i){
 const p=a[i],q=a[(i+1)%3]
 axis.subVectors(q,p)
 const len=axis.length()
 if(len<slop)return null
 axis.multiplyScalar(1/len)
 stats.edgeTests++
 edge.set(p,axis)
 if(!edge.intersectTriangle(...b,false,tmp))return null
 const along=tmp.distanceTo(p)
 return along>slop&&along<len-slop?tmp.toArray():null
}
function intersect(node,a,dynamic){
 if(!node.b.intersectsBox(a.b))return null
 if(!node.rows)return intersect(node.left,a,dynamic)||intersect(node.right,a,dynamic)
 for(const b of node.rows){
   if(!b.b.intersectsBox(a.b))continue
   stats[dynamic?'animatedPairs':'staticPairs']++
   for(let k=0;k<3;k++){
     const p=touch(a.tri,b.tri,k)||touch(b.tri,a.tri,k)
     if(p)return p
   }
 }
 return null
}
// Independent shell-to-body intersection in the moving ship coordinates.
// Wearables are checked in restraint0900-full. Here use the whole liner and shell and neighboring suits.
const first=frameOf(sol),last=frameOf(sol,1),sceneNames=['D • cabin liner','D • pressure shell','D • load-bearing section']
const structures=sceneNames.map(k=>body.getObjectByName(k)),fixed=new Map()
const reports={},witness=[],firstHits=[],clearance=v(),maxAt=[]
function checkSet(tree,rows,label,who,f,dynamic){
 const stat=reports[label]??={hits:0,extremes:[]}
 let one=false
 for(const a of rows){
  const hit=intersect(tree,a,dynamic)
  if(hit){stat.hits++;one=true;if(stat.extremes.length<4)stat.extremes.push({who,f,hit})}
 }
 if(one)errors.push({label,who,f})
}
const bound=rows=>{const b=new T.Box3();for(const r of rows)b.union(r.b);return b}
for(let f=first;f<=last;f++){
 const t=atFrame(f),d=state.days[t.sol-1],c=directed(t)
 w.update(d,t.seconds,{eye:c.eye,phase:t.phase,quality:'film',section:!!c.section,selected:t.shot.target})
 body.matrixAutoUpdate=false;body.matrix.copy(instrument.matrixWorld);body.updateMatrixWorld(true);
 const local=body.matrixWorld.clone().invert(),assembly=instrument.getObjectByName('D • passenger restraints '+flight.id)
 if(f===first)for(const a of structures)fixed.set(a.name,split(makeGeo(mesh(a),local)))
 const persons=[]
 for(const id of d.arrivals){
   const g=w.crewObjects.get(id)
   const gear=assembly.getObjectByName('D • support '+id),brace=gear.getObjectByName('D • shoulder rig '+id)
   const moving=makeGeo([g.getObjectByName('Helmet'),g.children[2],g.children[3]].flatMap(mesh),local)
   if(f===first){
    const scale=dims[d.arrivals.indexOf(id)],R=g.getWorldPosition(v()),offset=body.getWorldPosition(v()).y;
    assert.equal(scale,g.scale.x);assert.equal(scale,brace.scale.x);
    for(const side of [-1,1]){
      const bot=hit(mesh(g),R.x+side*.154*scale,R.y-.05,R.z+.093*scale*side,0,1,0);
      const step=hit(deck,bot.x,R.y+.135,bot.z,0,-1,0);
      gap('deck',bot.y-step.y);
      const belt=hit(mesh(brace),R.x+side*.29*scale,R.y+1.29*scale,R.z,0,1,0);
      const suit=hit(mesh(g),R.x+side*.29*scale,R.y+1.499*scale,R.z,0,-1,0);
      gap('shoulder',belt.y-suit.y);
      for(const dy of [-.042,0,.042]){
        const x=R.x+side*.33*scale,y=offset+5.492+dy;
        const board=hit(deck,x,y,R.z-.293,0,0,-1),face=hit(mesh(gear),x,y,R.z-.44,0,0,1);
        const seat=hit(mesh(gear),x,y,R.z-.293,0,0,-1),back=hit(mesh(brace),x,y,R.z-.44,0,0,1);
        gap('plate',board.z-face.z);gap('bow',seat.z-back.z);
      }
    }
    const pad=mesh(gear.getObjectByName('D • lumbar '+id));
    for(const dx of [-.14,0,.14])for(const dy of [-.010,0,.010]){
      const x=R.x+dx,y=offset+5.656+dy;
      const a=hit(pad,x,y,R.z-.414,0,0,1),b=hit(deck,x,y,R.z-.306,0,0,-1);
      const c=hit(pad,x,y,R.z-.306,0,0,-1),d0=hit(mesh(g),x,y,R.z-.414,0,0,1);
      gap('pad',a.z-b.z);gap('pad',c.z-d0.z);
    }
    if(id==='C097'||id==='C100'){
      const side=id==='C097'?-1:1;
      for(const y of [5.429,5.445,5.493,5.551])for(const x of [-.031,0,.031]){
        const ax=R.x+side*(.33*scale+x),ay=y+offset;
        const z=hit(mesh(gear),ax,ay,R.z-.44,0,0,1).z;
        const dz=z-hit(mesh(structures[0]),ax,ay,R.z-.264,0,0,-1).z;
        support.slatMinGap=Math.min(dz,support.slatMinGap);assert.ok(dz>0);
      }
    }
    const parts=[...mesh(g),...mesh(gear),...mesh(brace),...pad],staticGeo=makeGeo(parts,local)
    reports['fixed-'+id]={box:bound(staticGeo)}
    for(const [k,tree] of fixed)checkSet(tree,staticGeo,k+' vs suit and restraint',id,f,false)
   }
   for(const [k,tree]of fixed)checkSet(tree,moving,k+' vs head and arms',id,f,true)
   const b=bound(moving).union(reports['fixed-'+id].box)
   for(const q of persons){
    stats.personPairs++
    if(!b.intersectsBox(q.box))continue
    stats.closePairs++
    if(!q.solid)q.solid=split([...q.moving,...makeGeo(q.fixed,local)])
    checkSet(q.solid,[...moving,...makeGeo([...mesh(g),...mesh(gear),...mesh(brace)],local)],'neighbor',id+'-'+q.id,f,true)
   }
   persons.push({id,box:b,moving,fixed:[...mesh(g),...mesh(gear),...mesh(brace)]})
   stats.personFrames++;stats.vertexPoses+=moving.length*3
 }
 stats.frames++
}
for(const k of files)test(hashes[k]===sha(k),'changed input '+k)
aggregate.push({testObject:'D01 legacy deck + its liner, mounted on external test jig',westSols,westLinerTriangles:linerTriangles(body),eastLinerTriangles:linerTriangles(instrument),label,dims,result:errors.length?'REVIEW':'PASS',sol,event:flight.id,first,last,stats,support,hits:Object.fromEntries(Object.entries(reports).filter(([k,v])=>v.hits>0)),errors:errors.slice(0,14),issueFrames:errors.length});w.dispose();
}
delete globalThis.fitFixture09B
console.log(JSON.stringify({result:aggregate.every(s=>s.result==='PASS')?'PASS':'REVIEW',hashes,aggregate},null,2))
