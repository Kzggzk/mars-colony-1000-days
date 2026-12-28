// Read the live module meshes and compare the two physical scales to the
// actual ledger. No changes to the simulation or the acceptance tests.
import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld,anchors}=await import(root+'/scene/index.js');
const {frameOf,atFrame}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.ok(S.days.length>=400);
const w=createWorld(T,S),mesh=(obj,key)=>obj.getObjectByName('P • '+key+' daily energy');
const readings={sols:0,sites:{},maxBarError:0,maxEnergyError:0,maxMassError:0,maxAbsGrowth:0,scaleChecks:0,gauges:0,newModules:{},frames:[],projection:{}};
const near=(x,y,e=1e-8)=>a.ok(Math.abs(x-y)<e,'error '+x+' vs '+y);
for(const d of [...S.days,...S.days.slice().reverse()]){
  w.update(d,d.sol*.046,{phase:0,quality:'live',selected:'P04'});
  near(w.scene.userData.atmosphere.dust,d.dust);
  const visible=[...w.objects].filter(([id,g])=>g.visible).map(([id])=>id);
  a.deepEqual(visible.slice().sort(),d.active.slice().sort());
  let photovoltaic=0,base=0,mass=0;
  for(const [id,g] of w.objects){
    if(!g.visible){
      if(id.startsWith('P'))a.equal(g.userData.power,undefined);
      if(id.startsWith('G'))a.equal(g.userData.yieldKg,undefined);
      continue;
    }
    if(id.startsWith('P')){
      const db={};
      for(const key of ['PV','BASE']){
        const scale=mesh(g,key),region=new T.Box3().setFromObject(scale,true),width=region.max.x-region.min.x;
        const ratio=width/4;
        const pin=g.getObjectByName('P • '+key+' index');
        const expected=d.offline.includes(id)?0:key==='BASE'?1:1-d.dust;
        const shift=pin.getWorldPosition(new T.Vector3()).x-region.min.x;
        near(shift,width);near(ratio,expected);
        readings.maxBarError=Math.max(readings.maxBarError,Math.abs(ratio-expected));
        db[key]=ratio;
        if(key==='PV')photovoltaic+=114.4*ratio;
        else base+=40*88775.244/3600*.86*ratio;
        readings.scaleChecks++;
      }
      if(id==='P04'&&[347,348,351,355,360,365,366,367,377,400].includes(d.sol))readings.sites[d.sol]={...db,solar:d.solar,base:d.basePower,food:d.ledger.food.produced};
    }else if(id.startsWith('G')){
      const value=g.userData.yieldKg;
      if(d.sol<g.userData.commissioned+35)a.equal(value,0);
      else near(value,2*.62*88775.244/86400*(1-.45*d.dust));
      mass+=value;readings.gauges++;
    }
  }
  near(photovoltaic,d.solar);near(base,d.basePower);near(mass,d.ledger.food.produced);
  readings.maxEnergyError=Math.max(readings.maxEnergyError,Math.abs(photovoltaic-d.solar),Math.abs(base-d.basePower));
  readings.maxMassError=Math.max(readings.maxMassError,Math.abs(mass-d.ledger.food.produced));
  for(const id of d.commissioned)if(d.sol>300&&d.sol<=400)readings.newModules[id]=d.sol;
  readings.sols++;
}
a.equal(Object.keys(readings.newModules).length,6);
let previous;
const frames=readings.frames;
for(let f=frameOf(347);f<=frameOf(367,1);f++){
 const {sol,phase,seconds}=atFrame(f),day=S.days[sol-1],prev=S.days[sol-2];
 const interp=prev.dust*(1-phase)+day.dust*phase;
 w.update(day,seconds,{quality:'film',phase,selected:'P04'});
 const air={...w.scene.userData.atmosphere};
 const grains=w.scene.getObjectByName('Arcadia • windblown surface grains');
 near(air.dust,interp);a.equal(grains.visible,interp>1e-5);
 const record={f,sol,phase,seconds,...air};
 if(previous){
   const delta=Math.abs(air.dust-previous.dust);
   a.ok(delta<.041);readings.maxAbsGrowth=Math.max(readings.maxAbsGrowth,delta);
   if(previous.sol!==sol&&previous.sol>=348&&sol<=366)near(air.dust,previous.dust);
 }
 previous=record;
 w.update(day,seconds,{quality:'film',phase,selected:'P04',section:true});near(w.scene.userData.atmosphere.dust,day.dust);
 w.update(day,seconds,{quality:'film',phase,selected:'P04'});a.deepEqual(w.scene.userData.atmosphere,air);
 frames.push(record);
}
near(frames.find(q=>q.f===frameOf(355,1)).dust,.9);
near(frames.find(q=>q.f===frameOf(366,1)).dust,0);
for(const [key,eye,at,mm] of [['front','stormEye','storm',36],['power','powerEye','power',28]]){
 const cam=new T.PerspectiveCamera(Math.atan(20.25/(2*mm))*360/Math.PI,16/9,.04,3000);
 cam.position.fromArray(anchors.P04[eye]);cam.lookAt(...anchors.P04[at]);cam.updateMatrixWorld();
 const v=(x,y,z)=>{const a=new T.Vector3(x,y,z).project(cam);return [Math.round((.5+.5*a.x)*1920),Math.round((.5-.5*a.y)*1080)]};
 const sample=(x,y,z)=>Array.from({length:10},(_,i)=>v(x+.4*i,y,z));
 readings.projection[key]={PV:sample(74.8,1.355,58.598),BASE:sample(81.6,1.355,58.598)};
}
w.dispose();
console.log(JSON.stringify(readings,null,2));
