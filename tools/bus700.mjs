// Sol 700 snapshot. From repository root run node tools/bus700.mjs .
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve(process.argv[2] || '.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{busSpec}=await import(root+'/scene/bus.js');
const {atFrame,frameOf}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,700);
const w=createWorld(T,S),V=(...p)=>new T.Vector3(...p),hub=w.objects.get('P07');
const bank=hub.getObjectByName('P07 • seven feeders'),node=s=>bank.getObjectByName('P • '+s);
const report={rays:0,localLights:0,maxPoleError:0,maxTieError:0,maxStopError:0,maxRodError:0,maxScaleError:0,digitCount:0,observations:[]};
function face(g,x,y,z,dir){
 const hit=new T.Raycaster(V(x,y,z),V(0,dir,0),0,2).intersectObject(g,true)[0];
 a.ok(hit,g.name);report.rays++;return hit.point.y;
}
const check=(name,v)=>{report[name]=Math.max(report[name],Math.abs(v));a.ok(Math.abs(v)<1e-6,name+' '+v)};
const box=g=>new T.Box3().setFromObject(g,true);
const codes=[63,6,91,79,102,109,125,7,127,111];
function readScreen(d){
 const {close,demand,produced,cap,open}=d.ledger.energy;
 const m=node('battery segments').children[0].geometry.attributes.color;let digits='';
 a.equal(m.count,18*7*24);
 for(let i=0;i<18;i++){
   let val=0;
   for(let j=0;j<7;j++)if(m.getY(24*(7*i+j))>.25)val+=1<<j;
   a.ok(!val||codes.includes(val));digits+=val?String(codes.indexOf(val)):' ';report.digitCount++;
 }
 a.equal(digits,[close,produced,demand].map(v=>String(Math.round(v*10)).padStart(2,'0').padStart(6,' ')).join(''));
 check('maxScaleError',box(node('battery fill')).getSize(V()).x-3.20*close/cap);
 const state=Math.abs(open-close)<1e-8?0:Math.sign(close-open);
 for(const [i,id] of ['battery discharge','battery idle','battery charge'].entries())a.equal(node(id).visible,i-1===state);
 return digits;
}
const ids=['P01','P02','P03','P04','P05','P06','P07'];
function shot(f){
 const q=atFrame(f),d=S.days[q.sol-1];w.update(d,q.seconds,{phase:q.phase,quality:'film'});
 if(d.sol<617){a.ok(!hub.visible&&!hub.userData.bus);return}
 const screen=readScreen(d);
 let u=Math.min(1,Math.max(0,Math.min((f-2136)/10,(2266-f)/10)));
 const gap=.48*(3*u*u-2*u*u*u);
 const tie=node('bus link'),row={f,sol:q.sol,gap,screen,poles:[]};
 for(const [i,id] of ids.entries()){
   const [x,y,z]=busSpec.allContacts[i],linked=i>=3&&i<=5;
   const high=node(id+' fixed'),low=node(id+' shoe'),h=linked?gap:0;
   let measured;
   for(const dx of [-.091,0,.091]){
     const top=face(high,x+dx,y-.63,z,1),lower=face(low,x+dx,y+.52,z,-1);
     measured=top-lower;
     check('maxPoleError',top-y);check('maxPoleError',measured-h);
   }
   a.equal(node(id+' isolated').visible,h>0);a.equal(node(id+' connected').visible,h===0);
   const plant=w.objects.get(id),status=plant.children.filter(o=>Math.abs(o.position.y-1.798)<1e-8);
   a.equal(status.length,2);a.equal(status[1].visible,h===0,id+' lamp '+f);a.equal(status[0].visible,h>0);
   for(const name of ['PV','BASE']){
     a.equal(plant.getObjectByName('P • '+name+' circuit').visible,h===0,id+' tracer '+f);
     a.equal(plant.getObjectByName('P • '+name+' daily energy').visible,!d.offline.includes(id));
     report.localLights++;
   }
   if(linked){
     const bar=face(tie,x,2.112,z,-1),foot=face(low,x,.89,z,1);
     check('maxTieError',bar-foot);
   }
   const rod=node(id+' piston');
   if(rod){
     const rodTop=box(rod).max.y;
     check('maxRodError',rodTop-(linked?box(tie):box(low)).min.y);
     const anchors=bank.children.filter(m=>m.isMesh);
     const base=new T.Raycaster(V(x,linked?1.096:1.41,z),V(0,-1,0),0,.25).intersectObjects(anchors,false)[0];
     a.ok(base);check('maxRodError',base.point.y-box(rod).min.y);
   }
   row.poles.push(measured);
 }
 for(const [i,[x,y,z]] of busSpec.stops.entries()){
   const stop=node('open stop '+(i+1));
   for(const dx of [-.09,0,.09]){
     const pad=face(stop,x+dx,1.29,z,-1),bar=face(tie,x+dx,.802,z,1);
     check('maxStopError',pad-y);check('maxStopError',bar-pad-(.48-gap));
   }
 }
 return row;
}
a.equal(frameOf(631),2136);a.equal(frameOf(637),2256);a.equal(frameOf(637,1),2287);
shot(2115);
for(let f=2116;f<=2327;f++)report.observations.push(shot(f));
for(const row of report.observations.toReversed())a.deepEqual(shot(row.f),row);
for(const d of [...S.days.slice(616),...S.days.slice(616).reverse()]){
 w.update(d,0,{phase:1});readScreen(d);
}
shot(2115);
w.dispose();process.stdout.write(JSON.stringify(report,null,2)+'\n');
console.error({...report,observations:report.observations.filter(v=>[2137,2146,2265,2266].includes(v.f))});
