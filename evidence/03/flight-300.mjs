// Same-frame camera reversibility, physical glazing, boarding manifest, and
// isolated cutaways. Run from the workspace root with the full 300-sol prefix.
import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld,cabinView}=await import(root+'/scene/index.js');
const {frameOf,atFrame}=await import(root+'/film/timeline.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,300);
const w=createWorld(T,S),V=(...a)=>new T.Vector3(...a),vec=a=>V().fromArray(a),world=g=>g.getWorldPosition(V());
const ship=w.vehicles.get('D01'),group=name=>{const g=ship.getObjectByName('D • '+name);a.ok(g,name);return g};
const hold=group('supply hold'),liner=group('cabin liner'),deck=group('seat indicators'),body=group('sprung cabin'),shell=group('pressure shell');
const seats=Array.from({length:16},(_,i)=>group('station '+String(i+1).padStart(2,'0')));
const passenger=id=>w.crewObjects.get(id),helmet=id=>passenger(id).getObjectByName('Helmet');
const masked=()=>[...w.crewObjects.keys()].filter(id=>!helmet(id).visible);
const witness={sols:{},groundEyes:0,cutaways:0,waits:0};
const same=(m,n)=>a.deepEqual(m.matrixWorld.elements,n);
const show=(day,t,phase,opt={})=>w.update(day,t,{phase,quality:'film',selected:'D01',...opt});
for(const sol of [88,177,264]){
  const d=S.days[sol-1],e=S.events.find(e=>e.kind==='supply'&&e.start===sol);
  a.equal(e.people,d.arrivals.length);a.equal(e.food,d.ledger.food.delivered);
  const first=frameOf(sol),last=frameOf(sol,1);
  const rec=witness.sols[sol]={event:e.id,arrivals:d.arrivals,food:e.food,first,last,masked:0,passengerFrames:0,matrixChecks:0,eyeError:0,innerRoofGap:99,glassHits:[]};
  const plate=hold.getObjectByName('D • waybill '+e.id),repeater=liner.getObjectByName('D • waybill '+e.id);
  for(let f=first;f<=last;f++){
    const {sol:now,phase,seconds}=atFrame(f);a.equal(now,sol);
    show(d,seconds,phase);a.ok(shell.visible&&!liner.visible&&!hold.visible&&!deck.visible&&ship.visible);a.deepEqual(masked(),[]);
    a.equal(ship.userData.eventId,e.id);a.equal(ship.userData.food,e.food);a.equal(ship.userData.people,e.people);
    const crew=d.arrivals.map(passenger);
    const tracked=[ship,body,ship.getObjectByName('Cargo guides'),ship.getObjectByName('Cargo pallet'),...crew];
    const poses=tracked.map(g=>g.matrixWorld.elements.slice());
    const check=()=>tracked.forEach((g,i)=>{same(g,poses[i]);rec.matrixChecks++});
    const offset=world(body).y;
    for(const [i,g] of crew.entries()){
      a.ok(g.visible&&g.userData.onBoard);a.equal(g.userData.station.r,i);
      const slot=cabinView('D01',phase,i,g.name),point=helmet(g.name).localToWorld(V(0,.213,0));
      const err=point.distanceTo(vec(slot.eye));rec.eyeError=Math.max(rec.eyeError,err);a.ok(err<.18);
      rec.passengerFrames++;
      const ray=new T.Raycaster(point,V(0,1,0));
      const reach=ray.intersectObjects(liner.children.filter(o=>o.isMesh),false)[0]?.point.y;
      const roof=reach-new T.Box3().setFromObject(helmet(g.name),true).max.y;
      a.ok(roof>.16,g.name+' inner ceiling clearance '+roof);rec.innerRoofGap=Math.min(rec.innerRoofGap,roof);
      if(f===last){
        const eye=vec(slot.eye),out=vec(slot.at).sub(eye).normalize();
        const outside=eye.clone().addScaledVector(out,6);
        const peek=new T.Raycaster(outside,out.clone().negate());
        const pane=peek.intersectObjects(shell.children.filter(g=>g.isMesh),false)[0];
        a.ok(pane,'glazing '+g.name);
        rec.glassHits.push([g.name,pane.object.material.roughness,pane.point.y-offset]);
        a.equal(pane.object.material.roughness,.19,g.name+' aperture blocked');
      }
    }
    const i=f%e.people,id=d.arrivals[i],c=cabinView('D01',phase,i,id);
    show(d,seconds,phase,{eye:c.eye});a.ok(liner.visible&&repeater.visible&&deck.visible&&!hold.visible&&!plate.visible);
    a.deepEqual(masked(),[id]);rec.masked++;check();
    show(d,seconds,phase,{section:true});a.ok(!shell.visible&&!liner.visible&&!repeater.visible&&hold.visible&&deck.visible&&plate.visible);a.deepEqual(masked(),[]);check();
    a.equal(hold.children.filter(v=>v.visible&&v.name.startsWith('D • waybill')).length,1);
    a.equal(seats.filter(g=>g.visible).length,e.people);
    for(const [j,g] of seats.entries()){a.equal(g.visible,j<e.people);a.equal(g.userData.occupant,d.arrivals[j]??null)}
    show(d,seconds,phase);a.ok(!liner.visible&&!hold.visible&&!deck.visible&&!plate.visible&&!repeater.visible&&shell.visible);check();
  }
  for(const end of [sol+1,sol,sol-1,1]){
    const day=S.days[end-1];show(day,0,.7,{section:true});if(end===sol)continue;
    a.ok(!ship.visible&&!hold.visible&&!liner.visible&&!deck.visible);a.ok(seats.every(u=>!u.visible&&u.userData.occupant===null));
    a.equal(ship.userData.eventId,null);a.equal(ship.userData.people,0);a.equal(ship.userData.food,0);
    a.deepEqual(masked(),[]);witness.waits++;
  }
}
const d=S.days[299],t=frameOf(d.sol)/24;
show(d,t,1);
for(const g of w.crewObjects.values()){
  const eye=helmet(g.name).localToWorld(V(0,.213,0)),matrix=g.matrixWorld.elements.slice();
  show(d,t,1,{eye:eye.toArray()});a.deepEqual(masked(),[g.name]);same(g,matrix);
  show(d,t,1,{eye:eye.clone().add(V(0,.181,0)).toArray()});a.deepEqual(masked(),[]);same(g,matrix);witness.groundEyes++;
}
for(const sol of [254,255,256,278,279,280,300,255,254,1]){
  const day=S.days[sol-1];
  for(const selected of ['B02','B01','O03','D01']){
    const f=frameOf(sol,1),{seconds,phase}=atFrame(f);show(day,seconds,phase,{section:true,selected});
    for(const [id,start] of [['B01',151],['B02',255],['O03',279]]){
      const g=w.objects.get(id);a.equal(g.visible,sol>=start);
      if(id.startsWith('B')){
        const tunnel=g.getObjectByName('B • underground pressure corridor');
        a.equal(tunnel.visible,g.visible&&selected===id);
        if(sol>=start)a.equal(g.userData.shelter.ready,true);else a.equal(g.userData.shelter,undefined);
      }else if(sol>=start){
        const rotor=g.children.find(o=>Math.abs(o.position.z-3.657)<1e-6);
        a.ok(rotor);a.equal(rotor.rotation.z,-seconds*5.073);
      }
    }
    witness.cutaways++;
  }
}
w.dispose();
writeFileSync(process.argv[2]||'.cache/flight-300.json',JSON.stringify(witness,null,2));
console.log(JSON.stringify(witness,(k,v)=>k==='glassHits'||k==='arrivals'?v.length:v));
