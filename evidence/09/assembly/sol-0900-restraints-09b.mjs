import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('outputs/mars-colony-1000-days'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,900);
const w=createWorld(T,S),V=(...p)=>new T.Vector3(...p);
const ship=w.vehicles.get('D02'),body=ship.getObjectByName('D • sprung cabin'),deck=body.children.filter(m=>m.isMesh);
const first=frameOf(872),last=frameOf(872,1),touch=frameOf(872,.58);
const report={rays:0,samples:0,first,last,frames:last+1-first,padThickness:[10,0],maxBackGap:0,maxSideGap:0,maxShoulderGap:0,maxSoleGap:0,deckMargin:99,headDeflection:[],rows:[]};
const front=V(0,0,1),rear=V(0,0,-1),up=V(0,1,0),down=V(0,-1,0),mesh=g=>g.children.filter(m=>m.isMesh);
function ray(org,dir,nodes){
  const h=new T.Raycaster(org,dir,0,1).intersectObjects(nodes,false)[0];report.rays++;
  a.ok(h,'no hit: '+org.toArray()+' '+dir.toArray()+' '+nodes[0].parent.name);
  return h.point;
}
const check=(key,v)=>{report[key]=Math.max(report[key],Math.abs(v));a.ok(Math.abs(v)<1e-6,key+' '+v)};
function sample(f){
 const t=atFrame(f),day=S.days[t.sol-1];
 w.update(day,t.seconds,{phase:t.phase,quality:'film',section:true,selected:'D02'});
 const occupants=body.getObjectByName('D • passenger restraints E16');
 if(day.sol!==872){a.ok(!occupants.visible);return}
 a.ok(occupants.visible);a.equal(occupants.children.length,16);
 const offset=body.getWorldPosition(V()).y;
 const pose=[];
 for(const [i,id] of day.arrivals.entries()){
   const passenger=w.crewObjects.get(id),backpack=mesh(passenger),scale=passenger.scale.x;
   const rig=body.getObjectByName('D • shoulder rig '+id),bow=mesh(rig);
   const base=mesh(body.getObjectByName('D • support '+id));
   const pads=mesh(body.getObjectByName('D • lumbar '+id));
   const {x,y,z}=passenger.getWorldPosition(V());
   for(const du of [-.14,0,.14])for(const dv of [-.010,0,.010]){
     const a=V(x+du,offset+5.656+dv,z-.414),b=V(x+du,a.y,z-.306);
     const board=ray(b,rear,deck),pack=ray(a,front,backpack),face=ray(a,front,pads),out=ray(b,rear,pads);
     check('maxBackGap',face.z-board.z);check('maxBackGap',pack.z-out.z);
     const thick=out.z-face.z;
     report.padThickness=[Math.min(report.padThickness[0],thick),Math.max(report.padThickness[1],thick)];
   }
   for(const s of [-1,1]){
     for(const dv of [-.042,0,.042]){
       const a=V(x+s*.33*scale,offset+5.492+dv,z-.44),b=V(a.x,a.y,z-.293);
       const board=ray(b,rear,deck),fitting=ray(a,front,base),join=ray(b,rear,base),outer=ray(a,front,bow);
       check('maxSideGap',board.z-fitting.z);check('maxSideGap',outer.z-join.z);
     }
     const high=ray(V(x+s*.29*scale,y+1.499*scale,z),down,backpack),low=ray(V(x+s*.29*scale,y+1.29*scale,z),up,bow);
     check('maxShoulderGap',low.y-high.y);
     const foot=ray(V(x+s*.154*scale,y-.04,z+s*.093*scale),up,backpack),plate=ray(V(foot.x,y+.133,foot.z),down,deck);
     check('maxSoleGap',foot.y-plate.y);
   }
   const head=passenger.getObjectByName('Helmet').localToWorld(V(0,.213,0)).sub(V(x,y,z));
   const bounds=new T.Box3().setFromObject(rig,true);
   report.deckMargin=Math.min(report.deckMargin,.489-(x-bounds.min.x),.489-(bounds.max.x-x),.489-(z-bounds.min.z),.489-(bounds.max.z-z));
   pose.push(head.toArray());report.samples++;
 }
 return {f,pose};
}
for(let f=first;f<=last;f++)report.rows.push(sample(f));
for(const r of report.rows.toReversed())a.deepEqual(sample(r.f),r);
for(const f of [first+1,touch,touch+1,touch+2,touch+3,touch+7,touch+9,last])if(f>first){
 const high=report.rows[f-first],prev=report.rows[f-first-1];
 const delta=high.pose.map((p,i)=>V(...p).distanceTo(V(...prev.pose[i])));
 report.headDeflection.push([f,Math.min(...delta),Math.max(...delta)]);
}
for(const f of [2561,2589,1968,2053,2383,2328,1968,1790])sample(f);
a.ok(report.deckMargin>0);w.dispose();writeFileSync('work/technical/sol-0900-restraints-09b.json',JSON.stringify(report,null,2));console.log({...report,rows:undefined});
