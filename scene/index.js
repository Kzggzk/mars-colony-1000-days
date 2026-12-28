import {installFinish} from './finish.js';
import {installSurface,makeContacts} from './surface.js';
import {layout,anchors} from './layout.js';
import {makeKit,clamp,smooth} from './kit.js';
import {makeTerrain} from './terrain.js';
import {installAtmosphere} from './atmosphere.js';
import {habitat} from './habitat.js';
import {industry} from './industry.js';
import {shelter} from './shelter.js';
import {pad} from './pad.js';
import {makeCrew} from './crew.js';
import {fitFinale,finalePose} from './finale.js';
import {service,makeHighlight} from './service.js';

export {layout,anchors};
export {cabinView} from './cabin.js';
export function createWorld(THREE,state,{finish='B'}={}){
  const scene=new THREE.Scene(),kit=makeKit(THREE),land=makeTerrain(THREE,scene),wires=service(kit);
  kit.support=land.support;
  const objects=new Map(),vehicles=new Map(),builders=new Map(),marker=makeHighlight(kit,scene);
  const {people:crewObjects,update:updateCrew}=makeCrew(kit,scene,state,land.support);
  const contacts=makeContacts(THREE,scene,crewObjects,vehicles),disposeSurface=installSurface(THREE,kit.mats);
  const atmosphere=installAtmosphere(THREE,scene,kit.mats,land.sky,state);
  function install(rec){
    const {id,type}=rec,pos=layout[id];
    if(!pos)throw Error('Missing site for '+id);
    const g=kit.group(scene,pos.x,pos.y,pos.z);g.name=id;g.visible=false;g.userData.moduleId=id;
    g.userData.type=type;g.userData.commissioned=rec.sol;
    objects.set(id,g);
    const subsystem=kit.group(g,-pos.x,0,-pos.z);subsystem.name=id+' • umbilical';wires.connect(subsystem,id);
    let apply;
    if('THL'.includes(type))apply=habitat(kit,rec,g);
    else if('GIPO'.includes(type))apply=industry(kit,rec,g,state?.events||[]);
    else if(type==='B')apply=shelter(kit,rec,g,land.cavity);
    else if(type==='D')apply=pad(kit,rec,g,vehicles,state?.events||[]);
    else throw Error('Pending installation '+id);
    builders.set(id,apply);
  }
  for(const rec of state?.modules||[])install(rec);
  const coating=installFinish(THREE,{scene,objects},finish);
  let finale;
  function update(day,seconds=0,options={}){
    const closeout=finalePose(day,seconds);
    if(day.sol===1000)options={...options,latchSeconds:options.latchSeconds??closeout.latchSeconds};
    const active=new Set(day.active),offline=new Set(day.offline||[]);
    const phase=clamp(options.phase??1);
    let x0=0,x1=0,z0=0,z1=0;
    land.cavity.value.set(0,0,-1);
    for(const id of active)if(!objects.has(id))install({id,type:id[0],sol:day.sol});
    for(const [id,g] of objects){
      g.visible=active.has(id);g.userData.offline=offline.has(id);g.userData.active=g.visible;
      if(!g.visible){
        builders.get(id).reset?.();
        const ship=vehicles.get(id);
        if(ship){ship.visible=false;ship.userData.eventId=null;ship.userData.people=ship.userData.food=0}
        continue;
      }
      const {x,z,radius:r}=layout[id];
      x0=Math.min(x0,x-r);x1=Math.max(x1,x+r);z0=Math.min(z0,z-r);z1=Math.max(z1,z+r);
      const cut=!!options.section&&options.selected===id;
      const activation=day.sol===g.userData.commissioned?smooth((phase-.09)/.36):1;
      builders.get(id)(day,seconds,{...options,cut,phase,offline:offline.has(id),activation});
    }
    if(closeout.eligible&&!finale)finale=fitFinale(kit,objects);
    finale?.(closeout,options.section&&options.selected,seconds);
    if(closeout.eligible)scene.userData.closeout=closeout;else delete scene.userData.closeout;
    const selected=layout[options.selected];marker.visible=!!selected&&active.has(options.selected)&&options.quality!=='film'&&!options.section;
    if(marker.visible){marker.position.set(selected.x,0,selected.z);marker.scale.set(selected.radius,1,selected.radius)}
    updateCrew(day,seconds,{...options,phase});
    contacts.update(day,options);
    // Only the visual medium evolves between sol-end samples. Meters, stock
    // values and side-by-side inspection always use the original daily state.
    const now=day.dust||0,prior=state?.days?.[day.sol-2]?.dust??now;
    const dust=options.quality==='film'&&!options.section?prior+(now-prior)*phase:now;
    land.update(day,seconds,options,{cx:(x0+x1)*.5,cz:(z0+z1)*.5,r:Math.max(18,.55*Math.hypot(x1-x0,z1-z0)+4)},dust);
    atmosphere.update(day,seconds,dust);
    coating.sync(day);
    scene.userData.sol=day.sol;scene.userData.absoluteSeconds=seconds;
    scene.updateMatrixWorld(true);
  }
  function dispose(){
    const dynamic=new Set();
    scene.traverse(o=>{if(o.isPoints){dynamic.add(o.geometry);dynamic.add(o.material)}});
    for(const r of dynamic)r.dispose();
    coating.dispose();atmosphere.dispose();disposeSurface();contacts.dispose();land.dispose();kit.dispose();scene.clear();objects.clear();crewObjects.clear();builders.clear();vehicles.clear();
  }
  return {scene,update,objects,anchors,crewObjects,vehicles,dispose,
    setFinish:coating.set,get finish(){return coating.current()},finishReport:coating.report};
}
