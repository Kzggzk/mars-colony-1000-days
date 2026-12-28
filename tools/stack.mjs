// Local mechanical interfaces read back from the actual scene by independent
// world-space rays. No simulated day is created. Run at the workspace root.
import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const {atFrame}=await import(root+'/film/timeline.js');
const {cargoKinematics,cargoRailHeight}=await import(root+'/scene/motion.js');
const s=JSON.parse(readFileSync(root+'/data/state.json')),w=createWorld(T,s);
const cargo=w.vehicles.get('D01').getObjectByName('Cargo pallet'),parts={};
for(const obj of cargo.children)parts[obj.name.slice(6)]=obj;
const {deck,spindles}=parts,blocks=parts['axle blocks'],lower=parts['lower case'],upper=parts['upper case'],foot=parts['foot pads'],mid=parts['stack pads'],clamps=parts['clamp rails'],bands=parts['tie downs'];
const vec=(...q)=>new T.Vector3(...q),r=new T.Raycaster(),inverse=new T.Matrix4();
const out={sols:[88,177],frames:0,rays:0,contacts:0,maxError:0,wheelOverhead:10,clearance:100,interfaces:{},milestones:[]};
function hit(obj,origin,direction){
  const p=vec(...origin).applyMatrix4(cargo.matrixWorld),d=vec(...direction).transformDirection(cargo.matrixWorld);
  r.set(p,d);const record=r.intersectObject(obj,true)[0];out.rays++;
  a.ok(record,obj.name+' missed at '+origin);return record.point.applyMatrix4(inverse);
}
const top=(obj,x,z)=>hit(obj,[x,2.19,z],[0,-1,0]).y;
const bottom=(obj,x,z)=>hit(obj,[x,-.215,z],[0,1,0]).y;
function connection(key,p,q){
  const err=Math.abs(q-p);
  a.ok(err<1e-6,key+' gap '+(q-p)+' m');
  out.maxError=Math.max(out.maxError,err);out.contacts++;
  const prior=out.interfaces[key]??{first:p,second:q,maxError:0,n:0};
  prior.maxError=Math.max(prior.maxError,err);prior.n++;
  out.interfaces[key]=prior;
}
for(const [start,count,sol] of [[552,72,88],[816,48,177],[0,96,88]]){
  for(let i=0;i<count;i++){
    const f=start+i,clock=count===96?{phase:i/95,sol:88,seconds:23+i/24}:atFrame(f);
    a.equal(sol,clock.sol);w.update(s.days[sol-1],clock.seconds,{phase:clock.phase,selected:'D01',quality:'film'});
    inverse.copy(cargo.matrixWorld).invert();
    const first=out.contacts;
    for(const sx of [-1,1])for(const sz of [-1,1]){
      const tire=parts[sz===1?'front axle':'rear axle'],z=sz*.37,bx=sx*.443;
      const shaft=hit(spindles,[sx*.795,.01,z],[-sx,0,0]).x,hub=hit(tire,[sx*.212,.01,z],[sx,0,0]).x;
      connection('tyre / spindle',sx*hub,sx*shaft);
      const underside=bottom(deck,sx*.576,z),tread=top(tire,sx*.576,z),gap=underside-tread;
      a.ok(gap>.01749&&gap<.01755,'wing clearance '+gap);
      out.wheelOverhead=Math.min(out.wheelOverhead,gap);
      connection('spindle / journal',top(spindles,bx,z),hit(blocks,[bx,0,z],[0,1,0]).y);
      connection('block / deck',top(blocks,bx,z),bottom(deck,bx,z));
      const x=sx*.593304,padZ=sz*.277;
      for(const [dx,dz] of [[0,0],[-.016,-.041],[-.016,.041],[.016,-.041],[.016,.041]]){
        const X=x+dx,Z=padZ+dz;
        connection('deck / foot',top(deck,X,Z),bottom(foot,X,Z));
        connection('foot / lower case',top(foot,X,Z),bottom(lower,X,Z));
        connection('lower case / spacer',top(lower,X,Z),bottom(mid,X,Z));
        connection('spacer / upper case',top(mid,X,Z),bottom(upper,X,Z));
        connection('upper case / clamp',top(upper,X,Z),bottom(clamps,X,Z));
      }
      connection('clamp / strap',top(clamps,sx*.383,padZ),bottom(bands,sx*.383,padZ));
      connection('strap anchor / deck',bottom(bands,sx*.383,sz*.504),top(deck,sx*.383,sz*.504));
    }
    if([606,610,612,614,616,619,623,852,855,858,861,863].includes(f))out.milestones.push({f,sol,pitch:cargo.rotation.x,contacts:out.contacts-first});
    out.frames++;
  }
}
// Sample the actual non-rotating underframe vertices against the support plane
// along the ramp, including the relieved wing and the two axle blocks.
const pts=new Map();
for(const obj of [blocks,deck,spindles]){
  const p=obj.geometry.attributes.position;
  for(let i=0;i<p.count;i++){const y=p.getY(i),z=p.getZ(i);pts.set(y+'/'+z,[y,z])}
}
for(let i=0;i<=10000;i++){
  const p=cargoKinematics(.777+.222*i/10000),sin=Math.sin(p.pitch),cos=Math.cos(p.pitch);
  for(const [y,z] of pts.values()){
    const clearance=p.y+y*cos-z*sin-cargoRailHeight(p.z+y*sin+z*cos);
    out.clearance=Math.min(out.clearance,clearance);
  }
}
a.ok(out.clearance>0);
w.dispose();
writeFileSync(process.argv[2]||'.cache/stack.json',JSON.stringify(out,null,2));console.log(JSON.stringify({...out,milestones:undefined},null,2));
