// Geometry readback from the shared world. Scope is limited to the first 250 ledger days.
import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
const root=resolve('.'),req=createRequire(root+'/package.json'),T=req('three');
const {createWorld}=await import(root+'/scene/index.js');
const {atFrame,frameOf}=await import(root+'/film/timeline.js');
const s=JSON.parse(readFileSync(root+'/data/state.json'));
a.ok(s.days.length>=250);
const w=createWorld(T,s),D=w.objects.get('D01'),V=w.vehicles.get('D01'),I=w.objects.get('I02'),A=w.objects.get('I01');
const n=(o,name)=>{const t=o.getObjectByName(name);a.ok(t,name);return t};
const feet=n(V,'D • unsprung pads'),rods=n(V,'D • damper rods'),body=n(V,'D • sprung cabin'),housing=n(V,'D • pressure shell');
const m=o=>o.children.filter(x=>x.isMesh),v=(...a)=>new T.Vector3(...a),box=o=>new T.Box3().setFromObject(o,true);
const near=(x,y,t='')=>a.ok(Math.abs(x-y)<1e-5,t+' '+x+' != '+y);
function hit(g,x,z,y,sign){let h=new T.Raycaster(v(x,y,z),v(0,sign,0)).intersectObjects(m(g),false)[0];a.ok(h,'miss '+g.name);return h.point.y}
const checkFrame=(f,id)=>{const t=atFrame(f),d=s.days[t.sol-1];a.ok(d.sol<=250);w.update(d,t.seconds,{quality:'film',phase:t.phase,selected:id});return d};
const result={solChecks:0,drives:{},landings:{},prefix:250,water:[]};
for(const days of [s.days.slice(0,250),s.days.slice(0,250).reverse()])for(const d of days){
  w.update(d,d.sol*.301,{phase:1,selected:d.sol%2?'I01':'I02',section:d.sol%4===0});
  a.equal([...w.objects.values()].filter(g=>g.visible).length,d.active.length);
  a.equal([...w.crewObjects.values()].filter(g=>g.visible).length,d.population);
  for(const M of [A,I]){
    if(!M.visible){a.ok(!M.userData.drive&&!M.userData.waterGauge);continue}
    const motor=M.userData.drive,qty=M.userData.waterGauge;
    const {cap,close}=d.ledger.water;
    const pointer=n(M,'I • 95–100% pointer'),low=n(M,'I • below 95%'),main=n(M,'I • colony water reserve');
    const fraction=close/cap;
    near(qty.fraction,fraction);near(box(main).max.y,2.253+1.719*fraction);
    a.equal(low.visible,fraction<.95);a.equal(pointer.visible,!low.visible);
    if(!low.visible)near(.95+.05*(pointer.position.y-2.426)/1.361,fraction);
    a.equal(motor.online,!d.offline.includes(M.name));
    a.equal(motor.closed,motor.online);near(motor.speed,motor.online?1:0);
    if(M===I&&result.solChecks<250&&d.sol>=227&&d.sol<=237)result.water.push([d.sol,close,cap,fraction,pointer.position.y,motor.online]);
  }
  result.solChecks++;
}
const tri=new T.Triangle();
function clearSwept(nodes,bounds){
  let calls=0;
  const test=bounds.clone().expandByScalar(-.00001);
  for(const g of nodes){
    const geo=g.geometry,pos=geo.attributes.position,ix=geo.index;
    for(let j=0;j<ix.count;j+=3){
      tri.a.fromBufferAttribute(pos,ix.getX(j)).applyMatrix4(g.matrixWorld);
      tri.b.fromBufferAttribute(pos,ix.getX(j+1)).applyMatrix4(g.matrixWorld);
      tri.c.fromBufferAttribute(pos,ix.getX(j+2)).applyMatrix4(g.matrixWorld);
      if(test.intersectsTriangle(tri))throw Error('swept contact '+JSON.stringify(bounds)+' '+JSON.stringify(tri));
      calls++;
    }
  }
  return calls;
}
const unwrap=d=>Math.atan2(Math.sin(d),Math.cos(d));
for(const [M,lo,hi] of [[A,168,215],[A,912,frameOf(250,1)],[I,912,frameOf(250,1)]]){
  const {x,z}=M.position,fixed=n(M,'I • fixed contacts'),bar=n(M,'I • contact bridge'),ram=n(M,'I • contact ram'),shaft=n(M,'I • auger');
  const range={first:lo,last:hi,minGap:99,maxGap:0,ramMaxError:0,maxSpeedError:0,lowerGap:99,upperGap:99,moments:[]};
  let prev=null;
  const swept=new T.Box3();
  for(let f=lo;f<=hi;f++){
    const d=checkFrame(f,M.name),day=d.sol,p=M.userData.drive,cb=box(bar),rb=box(ram),sb=box(shaft);
    swept.union(cb);
    let gap;
    for(const dx of [-.438,-.135,.168]){
      const X=x+.21+dx,Z=z+3.87,top=hit(fixed,X,Z,1.88,1),under=hit(bar,X,Z,3.15,-1);
      gap=top-under;
      near(gap,p.gap,'contacts '+f);a.ok(gap>=-.00001);
    }
    range.minGap=Math.min(gap,range.minGap);range.maxGap=Math.max(gap,range.maxGap);
    range.ramMaxError=Math.max(Math.abs(rb.max.y-cb.min.y),range.ramMaxError);near(rb.max.y,cb.min.y,'ram');
    const lowerGap=sb.min.y-hit(M,x-2.3,z,.579,-1);
    const canopy=M.children.find(c=>c.isGroup&&m(c).some(h=>h.geometry.attributes.position.count>10)&&c.name===''&&box(c).max.y>10.46);
    const upperGap=hit(canopy,x-2.3,z,8.66,1)-sb.max.y;
    a.ok(lowerGap>.02&&upperGap>.09,'shaft stops '+lowerGap+' '+upperGap);
    range.lowerGap=Math.min(range.lowerGap,lowerGap);range.upperGap=Math.min(range.upperGap,upperGap);
    if(prev&&f>177){
      const measured=-unwrap(shaft.rotation.y-prev.rotation)*24/(2*Math.PI);
      const expected=(prev.speed+p.speed)/2;
      near(measured,expected,'rotation '+M.name+' '+f);
      range.maxSpeedError=Math.max(Math.abs(measured-expected),range.maxSpeedError);
    }
    prev={rotation:shaft.rotation.y,speed:p.speed};
    if([168,171,173,177,215,959,960,961,962,963,964,967,968,984,1055,1056,1058,1060,1061,1065,1066,1080].includes(f))range.moments.push({f,day,gap,speed:p.speed,closed:p.closed});
  }
  range.bridgeTriangles=clearSwept([...m(M),...m(fixed)],swept);
  const augerBox=new T.Box3(v(x-2.955,.807,z-.655),v(x-1.645,8.663,z+.655));
  range.augerTriangles=clearSwept(m(M),augerBox);
  result.drives[M.name+'-'+lo]=range;
}
for(const sol of [88,177]){
  const lower=frameOf(sol),upper=frameOf(sol,1),probes=[0,...Array.from({length:12},(_,i)=>i+1)];
  const stats={lower,upper,pairs:0,contacts:0,soleMaxError:0,firstTouch:null,compression:null,rodMin:20,rodMax:0,settled:null,frames:[]};
  for(let f=lower;f<=upper;f++){
    const d=checkFrame(f,'D01'),t=atFrame(f),alt=V.position.y,offset=body.position.y,bb=box(rods);
    a.equal(d.sol,sol);near(bb.min.y,alt+1.257);near(bb.max.y,alt+offset+1.562);
    stats.rodMin=Math.min(stats.rodMin,bb.max.y-bb.min.y);stats.rodMax=Math.max(stats.rodMax,bb.max.y-bb.min.y);
    if(!stats.firstTouch&&alt===0)stats.firstTouch=f;
    if(!stats.compression||offset<stats.compression[1])stats.compression=[f,offset];
    if(offset!==0)stats.settled=f+1;
    for(const sx of [-1,1])for(const sz of [-1,1]){
      const xx=D.position.x+sx*5.27/Math.SQRT2,zz=D.position.z+sz*5.27/Math.SQRT2;
      const kneeX=D.position.x+sx*4.491/Math.SQRT2,kneeZ=D.position.z+sz*4.491/Math.SQRT2;
      const base=hit(feet,kneeX,kneeZ,alt+1.32,-1),socket=hit(housing,kneeX,kneeZ,alt+1.259,1);
      near(base,bb.min.y);
      a.ok(socket<bb.max.y&&socket>bb.min.y,'damper separation '+f);
      for(const probe of probes){
        const r=probe===0?0:.555,q=probe*Math.PI/6,x=xx+r*Math.sin(q),z=zz+r*Math.cos(q);
        const slab=hit(D,x,z,.58,-1),sole=hit(feet,x,z,.106+alt,1),gap=sole-slab;
        near(slab,.2145,'paint at '+f);near(gap,alt,'sole '+f);
        stats.pairs++;stats.contacts+=Number(alt===0);
        stats.soleMaxError=Math.max(stats.soleMaxError,Math.abs(gap-alt));
      }
    }
    if(t.phase>.49&&t.phase<.82)stats.frames.push({f,phase:t.phase,alt,offset,rod:bb.max.y-bb.min.y});
  }
  result.landings[sol]=stats;
}
w.dispose();
writeFileSync(process.argv[2] || '.cache/ice-contact.json',JSON.stringify(result,null,2));
console.log(JSON.stringify(result,(k,v)=>['moments','frames'].includes(k)?undefined:v,2));
