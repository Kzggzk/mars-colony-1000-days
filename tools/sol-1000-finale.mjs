// Rigid mount contacts, actual lamp colour and reflected rays of commissioned relays.
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const {directed,viewMatrix}=await import(root+'/film/camera.js'),{finaleSpec:spec}=await import(root+'/scene/finale.js');
const {latchSpec}=await import(root+'/scene/latch.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,1000);
const w=createWorld(T,S),v=(...p)=>new T.Vector3(...p),cam=new T.PerspectiveCamera();
const name=q=>{const g=w.scene.getObjectByName(q);a.ok(g,q);return g};
const upward=v(0,1,0),down=v(0,-1,0);
const shot=(f,s)=>{const t=atFrame(f),c=directed(t),day=S.days[t.sol-1];w.update(day,s??t.seconds,{quality:'film',section:c.section,selected:t.shot.target,eye:c.eye,phase:t.phase});viewMatrix(T,cam,c,16/9);return t};
const first=frameOf(1000),last=frameOf(1000,1),tapped=shot(first);
const source=spec.relays.map(x=>name(x.id+' • inspection relay')),echo=spec.relays.map(x=>name('H01 • '+x.id+' repeater')),reply=name('P10 • return lamp');
const lens=g=>g.children.find(q=>q.name.endsWith(' • lens')).children[0];
const seen=(g,k)=>{while(g){if(g===k)return true;g=g.parent}return false};
const active=items=>{const out=[];for(const g of items)g.traverseVisible(q=>{if(q.isMesh&&!q.material.transparent)out.push(q)});return out};
const hits=(items,origin,dir,far=Infinity)=>new T.Raycaster(origin,dir,0,far).intersectObjects(items,false)[0];
const ray=(a,b)=>b.clone().sub(a).normalize();
const label=g=>{while(g&&!g.name)g=g.parent;return g?.name};
const report={first,last,phases:[],sockets:[],stations:[],frames:0,checks:0,visible:[],repeat:[],contact:[],maxSocketError:0,bad:[]};
function support(id,mask,at,dx,dz){
 const stand=name(mask),foot=active([stand]),host=active([w.objects.get(id)]).filter(q=>!seen(q,stand));
 const [x,y,z]=at,errors=[];
 for(const a of [-dx,0,dx])for(const b of [-dz,0,dz]){
   const base=hits(foot,v(x+a,y-.075,z+b),upward,.2),seat=hits(host,v(x+a,y+.031,z+b),down,.25);
   const gap=(base&&seat)?base.point.y-seat.point.y:null;
   if(gap==null||Math.abs(gap)>1e-6)report.bad.push({id,at,probe:[a,b],base:base?.point.y,top:seat?.point.y,gap});
   errors.push(gap);report.maxSocketError=Math.max(report.maxSocketError,Math.abs(gap??0));
 }
 report.sockets.push({id,at,errors});
}
for(const r of spec.relays){
 const ww=r.id==='G08'?.061:r.id==='B04'?.169:.184;
 support(r.id,r.id+' • link pedestal',r.foot,ww*.585,ww*.485);
}
for(const x of [-4.5,0,4.5])support('H01','H01 • signal bridge',[x,6.46,24],.181,.143);
support('P10','P10 • return bridge',[164-8.91,3.77,56.224],.106,.086);
const tongue=name('T01 • tongue'),keeper=name('T01 • keeper'),face=name('T01 • polished face');
const gate=()=>{const g=hits(active([keeper]),v(1.15,1.69,7.144),v(1,0,0)),h=hits(active([tongue]),v(1.208,1.69,7.144),v(-1,0,0));
  a.ok(g&&h);return {gap:g.point.x-h.point.x,keeper:g.point.toArray(),tip:h.point.toArray(),locked:name('T01 • latched').visible}};
const metadata=g=>[g.userData.status,lens(g).material.color.toArray()];
const camera=()=>v(...latchSpec.apex).sub(v(0,0,latchSpec.radius));
const frames=[];
const all=[...w.objects.values(),...w.crewObjects.values()];
const toCam=(p)=>p.clone().project(cam);
const objectSet=active(all),nearby=active([w.objects.get('T01'),w.objects.get('H01'),...w.crewObjects.values()]);
for(let f=first;f<=last;f++){
 const t=shot(f),pos=cam.position,sec=t.seconds,l=gate();
 report.frames++;a.ok(l.gap>=-1e-6);a.equal(l.locked,Math.abs(l.gap)<1e-6);
 const state=[...source,...echo,reply].map(metadata);frames.push(state);
 const answered=sec>=139.42;
 a.equal(answered,state.at(-1)[0]===2);
 for(const [i,r]of spec.relays.entries()){
  const signal=sec<r.at?0:sec<r.echoAt?1:2;
  for(const g of [source[i],echo[i]]){
    a.equal(g.userData.status,signal);const cc=lens(g).material.color;
    if(signal===1)a.ok(cc.r>cc.g&&cc.g>cc.b);if(signal===2)a.ok(cc.g>cc.r&&cc.b>cc.r);report.checks++;
  }
 }
 if(f>=3389&&f<=3424)report.contact.push({f,...l});
 if(t.shot.id==='41A'){
   const ids=[];
   for(const [i,r]of [...spec.relays,spec.reply].entries()){
    const point=v(...r.point),onset=Math.ceil(r.at*24-1e-8);
    if(f<onset)continue;
    const hit=hits(objectSet,pos,ray(pos,point)),object=i===8?reply:source[i],p=toCam(point);
    const ok=!!hit&&hit.object===lens(object)&&Math.abs(p.x)<1&&Math.abs(p.y)<1;
    if(f===onset)report.stations.push({id:r.id,f,point:r.point,p:p.toArray(),hit:label(hit?.object),ok});
    if(ok)ids.push(i);
   }
   report.visible.push({f,ids});
 }else{
   const targets=[],misses=[];
   for(const [i,r]of spec.relays.entries()){
     const p=v(...r.echo),centre=camera(),x=v(...latchSpec.apex);
     for(let j=0;j<14;j++){
       const unit=ray(x,pos).add(ray(x,p)).normalize();
       x.copy(centre).addScaledVector(unit,latchSpec.radius);
     }
     const d=ray(pos,x),h=hits(nearby,pos,d),projection=toCam(x);
     if(!h||h.object!==face||Math.abs(projection.x)>1||Math.abs(projection.y)>1){misses.push([i,label(h?.object)]);continue}
     const n=h.normal.clone().transformDirection(h.object.matrixWorld),bounced=d.clone().reflect(n);
     const h2=hits(nearby,h.point.clone().addScaledVector(bounced,.00001),bounced);
     if(!h2||h2.object!==lens(echo[i])){misses.push([i,label(h2?.object)]);continue}
     targets.push(i);
   }
   report.repeat.push({f,targets,misses});
 }
}
for(let f=last;f>=first;f--){shot(f);a.deepEqual([...source,...echo,reply].map(metadata),frames[f-first])}
for(const s of [141.25,141.90,142.359,142.36,142.527]){shot(first,s);report.phases.push({s,...gate()})}
for(const sol of [987,988,999,1,967,1000,900]){
 shot(frameOf(sol,1));a.ok([...source,...echo,reply].every(g=>g.visible===(sol>=988)));
 if(sol<1000)a.ok([...source,...echo,reply].every(g=>!g.userData.status));
}
report.firstReflected=spec.relays.map(q=>report.repeat.find(row=>row.f===Math.ceil(q.echoAt*24)));
report.mirrorMisses=report.repeat.reduce((sum,r)=>sum+r.misses.length,0);
report.mirrorHits=report.repeat.reduce((sum,r)=>sum+r.targets.length,0);
report.firstClearance=report.contact.find(q=>!q.locked)?.f;
report.renewed=report.contact.find(q=>q.locked&&q.f>report.firstClearance)?.f;
report.hash=Object.fromEntries(['scene/finale.js','scene/latch.js','film/timeline.js','film/camera.js'].map(q=>[q,createHash('sha256').update(readFileSync(root+'/'+q)).digest('hex')]));
const ok=report.bad.length===0&&report.stations.every(q=>q.ok)&&report.mirrorMisses===0&&report.renewed===Math.ceil(142.36*24);
console.log(JSON.stringify({result:ok?'PASS':'REVIEW',...report},null,2)); w.dispose();
