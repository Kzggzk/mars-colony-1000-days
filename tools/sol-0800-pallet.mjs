// Independent E15 tray support, hall indication, physical arm & manifest rays.
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const {directed,viewMatrix}=await import(root+'/film/camera.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,800);
const w=createWorld(T,S),v=(...a)=>new T.Vector3(...a),up=v(0,1,0),down=v(0,-1,0);
const D=w.objects.get('D02'),name=s=>{const o=D.getObjectByName(s);a.ok(o,s);return o};
const ship=w.vehicles.get('D02'),cart=name('Cargo pallet'),tag=name('D02 • batch E15'),receiver=name('D02 • E15 receiver');
const deck=cart.children.filter(m=>m.name==='Cargo deck'),cases=cart.children.filter(m=>/Cargo (upper|lower) case/.test(m.name));
const arm=name('E15 • retaining arm'),jaw=name('E15 • jaw'),king=name('E15 • kingpin'),yes=name('E15 • locked'),no=name('E15 • pending');
const first=frameOf(780),last=frameOf(780,1),stop=frameOf(780,.99910),clasp=frameOf(780,.9998714285714286),seat=frameOf(780,.99955);
const seq=Array.from({length:last-first+1},(_,i)=>first+i),cam=new T.PerspectiveCamera();
const box=g=>new T.Box3().setFromObject(g,true),mesh=o=>o.children.filter(q=>q.isMesh);
const r={first,last,stop,seat,clasp,frames:0,rays:0,zeroError:0,preLiftMin:10,preClampMin:10,shoeMin:10,armMin:10,wheelMargin:10,skinMargin:10,pawlMargin:10,hingeClearance:1,tagMountError:0,tagProjectedPixels:10000,visibleTagSamples:0,tagSamples:0,visibleLampFrames:0,visibleShoeFrames:0,visibleJawFrames:0,stages:[],emissions:[]};
function ray(list,p,d){r.rays++;const h=new T.Raycaster(p,d).intersectObjects(list,false)[0];a.ok(h,p.toArray()+' / '+d.toArray());return h.point}
function close(x,what){r.zeroError=Math.max(r.zeroError,Math.abs(x));a.ok(Math.abs(x)<1e-6,what+' '+x)}
const apply=f=>{const t=atFrame(f),c=directed(t),d=S.days[t.sol-1];w.update(d,t.seconds,{phase:t.phase,quality:'film',selected:t.shot.target,eye:c.eye,section:c.section});return {t,c,d}};
const snapshot=()=>[cart.position.toArray(),arm.rotation.z,jaw.getWorldPosition(v()).toArray(),[1,2,3,4].map(i=>name('E15 • shoe '+i).position.y),yes.visible,tag.visible];
const saved=new Map(),ss=[[-1,-1],[-1,1],[1,-1],[1,1]];
for(const f of seq){
  const {t,c,d}=apply(f);a.equal(t.sol,780);r.frames++;
  a.equal(ship.userData.eventId,'E15');a.ok(receiver.visible&&tag.visible&&ship.visible);
  a.equal(tag.userData.crewRange,'C085-096');a.equal(tag.userData.flightTotalKg,5600);a.equal(d.ledger.food.delivered,5600);a.equal(d.arrivals.length,12);
  saved.set(f,snapshot());
  const base=mesh(D);
  const axles=['Cargo front axle','Cargo rear axle'].map(n=>box(name(n)));
  const caseBox=new T.Box3();for(const shell of cases)caseBox.expandByObject(shell,true);
  const armBox=box(arm),jawBox=box(jaw);let shoeGap=1;
  for(const [j,[sx,sz]] of ss.entries()){
    const shoe=name('E15 • shoe '+(j+1)),jack=name('E15 • jack '+(j+1)),sbox=box(shoe),jbox=box(jack);
    const x=126+sx*.733,z=102.173+sz*.445;
    for(const axle of axles)r.wheelMargin=Math.min(r.wheelMargin,sx<0?axle.min.x-jbox.max.x:jbox.min.x-axle.max.x);
    for(const dx of [-.05,0,.05])for(const dz of [-.072,0,.072]){
      const baseY=ray(base,v(x+dx,.247,z+dz),down).y,jackY=ray(mesh(jack),v(x+dx,.17,z+dz),up).y;
      close(baseY-jackY,'pad/jack');close(baseY-.2145,'pad');
    }
    const center=sbox.getCenter(v());close(center.x-x,'shoe x');close(center.z-z,'shoe z');
    if(f>=stop)for(const dx of [-.024,0,.024])for(const dz of [-.060,0,.060]){
      const wing=ray(deck,v(x+dx,.450,z+dz),up).y,top=ray(mesh(shoe),v(x+dx,.553,z+dz),down).y;
      close(wing-.517,'wing y');const gap=wing-top;shoeGap=Math.min(shoeGap,gap);r.shoeMin=Math.min(r.shoeMin,gap);
      if(f>=seat)close(gap,'wing/seat');else {a.ok(gap>0);r.preLiftMin=Math.min(r.preLiftMin,gap)}
    }
    if(f===seat)r.emissions.push({f,source:shoe.name,xyz:[center.x,sbox.max.y,center.z]});
    if(f<stop){
      for(const m of deck){
        const db=box(m);if(db.max.z>jbox.min.z&&db.min.z<jbox.max.z)a.ok(db.min.y>sbox.max.y);
      }
    }
  }
  if(f<stop)a.ok(armBox.min.x>126.767);
  else{
    r.skinMargin=Math.min(r.skinMargin,armBox.min.x-caseBox.max.x);
    r.pawlMargin=Math.min(r.pawlMargin,armBox.min.z-box(tag).max.z);
    const gap=jawBox.min.y-.547;r.armMin=Math.min(r.armMin,gap);
    if(f<clasp){a.ok(gap>0);r.preClampMin=Math.min(r.preClampMin,gap)}
    else{
      for(const dx of [-.014,0,.014])for(const dz of [-.038,0,.038]){
        const x=126.741+dx,z=102.618+dz;
        const wing=ray(deck,v(x,.67,z),down).y,contact=ray(mesh(jaw),v(x,.50,z),up).y;
        close(wing-.547,'deck top');close(contact-wing,'jaw/shoe');
      }
    }
  }
  if(f===clasp)r.emissions.push({f,source:jaw.name,xyz:jaw.getWorldPosition(v()).toArray()});
  a.equal(yes.visible,f>=clasp);a.equal(no.visible,f<clasp);
  const bearing=king.getWorldPosition(v());const rotor=mesh(arm),joint=mesh(king);
  for(let i=0;i<64;i++){
    const a=i*2*Math.PI/64,dir=v(Math.cos(a),Math.sin(a),0);
    const bore=ray(rotor,bearing,dir).distanceTo(bearing);
    const radius=ray(joint,bearing.clone().addScaledVector(dir,.043),dir.clone().negate()).distanceTo(bearing);
    r.hingeClearance=Math.min(r.hingeClearance,bore-radius);
  }
  for(const z of [-.27,0,.27])for(const y of [.714,.811,1.166,1.249]){
    const p=cart.localToWorld(v(.81,y,z)),q=cart.localToWorld(v(.68,y,z)),u=v(1,0,0).transformDirection(cart.matrixWorld);
    const back=ray(mesh(tag),q,u),skin=ray(cases,p,u.negate()),gap=back.distanceTo(skin);
    r.tagMountError=Math.max(r.tagMountError,gap);close(gap,'manifest mount');
  }
  if([stop,seat-1,seat,seat+1,clasp-1,clasp,last].includes(f))r.stages.push({f,phase:t.phase,shoeGap,armGap:jawBox.min.y-.547,angle:arm.rotation.z,locked:yes.visible});
  if(t.shot.rig==='coupler'){
    viewMatrix(T,cam,c,16/9);
    const nodes=[];D.traverseVisible(o=>{if(o.isMesh)nodes.push(o)});
    const probe=(point,target)=>{
      const ndc=point.clone().project(cam);
      if(Math.abs(ndc.x)>=1||Math.abs(ndc.y)>=1)return false;
      const p=cam.position.clone(),hit=new T.Raycaster(p,point.clone().sub(p).normalize()).intersectObjects(nodes,false)[0];
      return hit?.object.parent===target;
    };
    const center=tag.localToWorld(v(0,0,0));
    const left=tag.localToWorld(v(-.35,0,0)).project(cam),right=tag.localToWorld(v(.35,0,0)).project(cam);
    r.tagProjectedPixels=Math.min(r.tagProjectedPixels,(right.x-left.x)*480);
    for(const yy of [.274,.11,-.062,-.274])for(const xx of [-.20,-.145,0,.145,.20]){
      r.tagSamples++;if(probe(tag.localToWorld(v(xx,yy,.003)),tag))r.visibleTagSamples++;
    }
    const lamp=yes.visible?yes:no;
    if(probe(lamp.localToWorld(v(.048,-.255,.050)),lamp))r.visibleLampFrames++;
    if(probe(jaw.localToWorld(v(0,.009,.039)),jaw))r.visibleJawFrames++;
    const shoe=name('E15 • shoe 4');
    if(probe(shoe.localToWorld(v(0,.006,.062)),shoe))r.visibleShoeFrames++;
  }
}
for(const f of seq.toReversed()){apply(f);a.deepEqual(snapshot(),saved.get(f))}
for(const sol of [779,781,670,573,800,1]){apply(frameOf(sol));a.ok(!receiver.visible&&!tag.visible)}
a.ok(r.skinMargin>0&&r.pawlMargin>0&&r.hingeClearance>.00045&&r.wheelMargin>.007);
a.ok(r.tagSamples&&r.tagProjectedPixels>150&&r.visibleTagSamples/r.tagSamples>.94&&r.visibleLampFrames>0);
w.dispose();console.log(JSON.stringify({result:'PASS',...r},null,2));
