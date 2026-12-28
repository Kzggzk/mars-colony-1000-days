// E16. The landing manifest is a sol-end record. An independent contactor
// grants egress only after the sprung deck, ramp and first trolley have
// stopped. Its lamps indicate permission, not that anyone has stepped off.
import {C,Q,smooth} from './kit.js';
import {layout} from './layout.js';
import {landingPose,cargoKinematics,rampSpec,cabinSpec} from './motion.js';

const {x:X,z:Z}=layout.D02;
const py=5.54,pz=3,bridge=.107,stop=.042,row=-.296,plane=.044,stroke=.180;
const start=.99910,end=.9997428571428572;
const points=Array.from({length:16},(_,i)=>[-.885+i%4*.137,.331-Math.floor(i/4)*.129,bridge+.018]);
const sides=Array.from({length:16},(_,i)=>{
  const angle=(i%2?1:-1)*(.53+Math.floor((i%8)/2)*.127);
  return [X+3.028*Math.sin(angle),5.798-Math.floor(i/8)*.327,Z+3.028*Math.cos(angle)];
});
export const permitSpec=Object.freeze({
  event:'E16',pad:'D02',start,end,stroke,contact:[X+stop,py+row,Z+pz+plane],
  face:[X,py,Z+pz+bridge+.018],lights:points.map(([x,y,z])=>[X+x,py+y,Z+pz+z]),sides
});
export const lastPermitSpec=Object.freeze({...permitSpec,event:'E18'});
export function permitPose(phase){
  const {altitude,suspension,gate}=landingPose(phase);
  const parked=phase>=start&&altitude===0&&suspension===0&&gate===Q+rampSpec.angle&&cargoKinematics(phase).progress===1;
  const u=!parked?0:phase>=end?1:smooth((phase-start)/(end-start));
  const gap=stroke*(1-u),permitted=parked&&gap===0;
  return {gap,parked,permitted,tip:[X+stop-gap,py+row+altitude+suspension,Z+pz+plane]};
}
function plate(k,base,flight,arrivals){
  const g=k.group(base),b=k.batch(g);
  const ids=arrivals[0]+'-'+arrivals.at(-1).slice(1);
  g.name=flight.id+' • manifest';
  g.userData={ids,flight:flight.id,seats:flight.people,capacity:cabinSpec.capacity};
  if(flight.id==='E18'){
    g.userData.flightTotalKg=flight.food;
    b.text(flight.id+' '+ids,.310,.386,bridge+.008,.099,C.bright,'light');
    b.text(flight.people+'/'+cabinSpec.capacity,.310,.186,bridge+.009,.141,C.cool,'light');
    b.text('TOTAL '+flight.food+' KG',.310,-.026,bridge+.008,.096,C.hot,'light');
  }else{
    b.text(ids,.310,.304,bridge+.008,.130,C.bright,'light');
    b.text(flight.people+'/'+cabinSpec.capacity,.307,.036,bridge+.009,.193,C.cool,'light');
  }
  b.flush();
}
function display(k,base,proceed,id){
  const g=k.group(base),b=k.batch(g),color=proceed?C.ok:C.warn;
  g.name=id+(proceed?' • EXIT':' • HOLD');
  if(proceed){
    b.text('E',.331,row,.009,.128,color,'light');
    b.text('IT',.651,row,.009,.128,color,'light');
    for(const s of [-1,1])b.cube(.459,row,.009,.168,.019,.005,color,[0,0,s*.986],'light');
  }else b.text('HOLD',.523,row,.009,.128,color,'light');
  for(const [x,y,z] of points)b.drum(x,y,z,.046,.012,color,[Q,0,0],'light',24);
  b.flush();return g;
}
export function fitPermit(k,cover,pips,event){
  const id=event.id;
  const bank=k.group(cover),panel=k.group(bank,0,py,pz),b=k.batch(panel);
  bank.name='D02 • '+id+' permit';bank.visible=false;
  panel.name=id+' • door panel';
  // Two sill feet and two back brackets carry the instrument on the
  // forward hatch. The front stops short of the closed ramp's back face.
  for(const s of [-1,1]){
    b.cube(s*.814,4.9835-py,-.081,.216,.081,.125,C.steel,null,'metal');
    b.cube(s*.814,-.301,-.1775,.158,.226,.025,C.dark);
    b.cube(s*.986,.153,-.057,.069,.586,.266,C.dark,null,'metal');
    for(const u of [-1,1]){
      const dz=u>0?bridge:0;
      b.drum(s*1.002,u*.448,dz+.004,.022,.036,C.rim,[Q,0,0],'metal',12);
      b.drum(s*1.002,u*.448,dz+.0225,.009,.001,C.ink,[Q,0,0],'rubber',6);
    }
  }
  // Bridge the pre-existing projecting service light without changing
  // its mesh or any earlier flight. Two side rails bear on the hatch.
  b.cube(0,-.328,-.0895,2.105,.376,.151,C.steel,null,'metal');
  b.cube(0,-.328,-.007,1.953,.291,.014,C.ink,null,'rubber');
  b.cube(0,.188,.0845,2.105,.656,.017,C.steel,null,'metal');
  b.cube(0,.188,.100,1.953,.620,.014,C.ink,null,'rubber');
  b.cube(-.356,.189,bridge+.002,.009,.571,.004,C.deep);
  for(const [i,[x,y]] of points.entries()){
    b.drum(x,y,bridge+.006,.062,.012,C.steel,[Q,0,0],'metal',24);
    if(i<4)b.cube(x,.420,bridge+.0015,.062,.009,.003,C.mint);
  }
  b.flush();
  // The middle 138 mm of the sliding member is present in both positions.
  // A four-face shoe stays within this overlap even with the edge chamfers.
  const ways=k.group(panel),guides=k.batch(ways);
  ways.name=id+' • crosshead guides';
  for(const s of [-1,1])guides.cube(-.210,row+s*.040,.032,.110,.024,.064,C.rim,null,'metal');
  guides.cube(-.210,row,.012,.110,.056,.024,C.steel,null,'metal');
  guides.cube(-.228,row,.070,.036,.104,.012,C.dark,null,'metal');
  guides.cube(-.228,row,.077,.016,.059,.002,C.ochre);
  guides.flush();
  const fixedDrive=k.group(panel),pack=k.batch(fixedDrive);
  fixedDrive.name=id+' • linear drive';
  pack.cube(-.736,row,.044,.292,.140,.088,C.steel,null,'metal');
  pack.drum(-.570,row,.044,.041,.040,C.deep,[0,0,Q],'metal',32);
  pack.cube(-.742,row,.090,.211,.068,.004,C.ink);
  for(let j=0;j<5;j++)pack.cube(-.817+.038*j,row,.094,.015,.046,.004,C.ochre,[0,0,-.34]);
  pack.flush();
  const ram=k.group(panel,-.550,row,.044),rod=k.batch(ram);
  ram.name=id+' • pushrod';
  rod.drum(.5,0,0,.011,1,C.rim,[0,0,-Q],'chrome',32);rod.flush();
  const fixed=k.group(panel),seat=k.batch(fixed);
  fixed.name=id+' • fixed pole';
  seat.cube(stop+.052,row,plane,.104,.128,.088,0xc58a60,null,'metal');
  seat.cube(stop+.052,row,.092,.031,.092,.008,C.ochre);seat.flush();
  const slider=k.group(panel),shoe=k.batch(slider);
  slider.name=id+' • bolt';
  shoe.cube(stop-.159,row,plane,.318,.056,.040,C.rim,null,'chrome');
  shoe.cube(stop-.025,row,.066,.023,.038,.004,C.orange);shoe.flush();
  const amber=k.group(bank),lights=k.batch(amber);
  amber.name=id+' • side hold';
  for(const [i,lamp] of pips.entries()){
    const {x,y,z}=lamp.position,angle=Math.atan2(x,z);
    lights.drum(x,y,z,.098,.037,C.warn,[Q,angle,0,'YXZ'],'light',12);
  }
  lights.flush();
  const hold=display(k,panel,false,id),exit=display(k,panel,true,id);
  let printed=false;
  return (flight,arrivals,phase)=>{
    bank.visible=flight===event;
    if(!bank.visible){
      delete bank.userData.permit;hold.visible=exit.visible=amber.visible=false;
      slider.position.x=-stroke;ram.scale.x=.550+stop-.318-stroke;return;
    }
    if(!printed){plate(k,panel,event,arrivals);printed=true}
    const pose=permitPose(phase);
    bank.userData.permit=pose;
    slider.position.x=-pose.gap;ram.scale.x=.550+stop-.318-pose.gap;
    amber.visible=hold.visible=!pose.permitted;exit.visible=pose.permitted;
    for(const [i,lamp] of pips.entries())lamp.visible=pose.permitted&&i<arrivals.length;
  };
}
