// Meter-scale visualization of a drive interruption. Only the daily ledger
// determines production or inventory. The coast / run-up is illustrative.
import {C,Q,TWO,clamp,smooth,seeded} from './kit.js';
import {fitDistribution} from './distribution.js';
import {casing,pedestal,plaque} from './habitat.js';

export const driveSpec=Object.freeze({
  x:.21,y:2.53,z:3.87,travel:.49,seat:.112,tripFrames:11,stopFrames:7,
  resetFrames:9,latchFrame:4,rate:24
});
export function drivePose(rec,fault,day,t,opt){
  const {tripFrames,stopFrames,resetFrames,latchFrame,rate}=driveSpec;
  const p=opt.phase,trip=opt.offline&&day.sol===fault?.start;
  const restart=!opt.offline&&fault&&day.sol===fault.end+1;
  const coast=stopFrames/(rate*2),up=(resetFrames-latchFrame)/(rate*2);
  // One revolution / second. Integrate the two linear speed ramps in turns.
  // E05's boundary seconds are whole turns. Subtract the untravelled fraction
  // after reclosure to keep the motor's phase continuous across the cut.
  let turns=t,speed=1,engaged=opt.activation;
  if(fault&&day.sol>fault.end)turns-=resetFrames/rate-up-coast;
  if(opt.offline){
    const v=trip?clamp(p*tripFrames/stopFrames):1;
    turns=coast*(2*v-v*v);speed=1-v;engaged=trip?1-smooth(p*tripFrames/4):0;
  }else if(restart){
    const v=clamp((p*resetFrames-latchFrame)/(resetFrames-latchFrame));
    turns=coast+up*v*v;speed=v;engaged=smooth(p*resetFrames/latchFrame);
  }else if(!day.ledger?.water?.produced){
    speed=0;turns=0;
  }else if(rec.sol===day.sol&&p<1){
    // Hold at commissioning until all contacts close. Accelerate linearly
    // through the remaining 55% of the initial nine frame intervals.
    const u=clamp((p-.45)/.55);
    speed=u;turns=(.725+.275*u*u)*resetFrames/rate;
  }
  const rotation=-TWO*(turns+.127*Number(rec.id.slice(1)));
  return {speed,rotation,gap:driveSpec.travel*(1-engaged),closed:engaged>=1,
    vibration:.005*speed*Math.sin(rotation*7),online:!opt.offline};
}

function contactor(k,root,id,b){
  const {x,y,z}=driveSpec;
  b.cube(x,1.046,3.346,1.621,1.594,.788,C.steel);
  b.cube(x,1.235,3.801,1.463,.697,.133,C.ivory);
  for(let j=0;j<6;j++)b.cube(x,1.048+j*.084,3.898,1.22,.038,.103,C.dark,[.193,0,0]);
  b.cube(x,y+.035,z-.484,1.884,2.045,.522,C.ivory);
  b.cube(x,y+.017,z-.233,1.811,1.973,.083,C.dark);
  b.cube(x-.113,y-.161,z-.176,1.267,1.263,.051,C.ink);
  for(const sign of [-1,1]){
    b.cube(x+sign*.865,y+.021,z-.047,.104,2.026,.418,C.steel);
    for(let j=0;j<5;j++)b.drum(x+sign*.865,y-.861+j*.445,z+.17,.036,.034,C.rim,[Q,0,0],'metal',6);
    b.cube(x+sign*.756,1.085,3.31,.126,1.673,.873,C.dark);
    b.cube(x+sign*.756,.293,3.36,.23,.088,.956,C.steel);
  }
  b.cube(x,y+1.02,z-.197,1.93,.078,.813,C.ochre);
  b.cube(x,y-.926,z-.082,1.841,.123,.472,C.dark);
  plaque(b,id,x-.12,y+.745,z-.147,1.044,C.orange);
  const fixed=k.group(root,x,y,z),f=k.batch(fixed);
  fixed.name='I • fixed contacts';
  const bar=k.group(root,x,y,z),c=k.batch(bar);
  bar.name='I • contact bridge';
  const copper=0xe09354;
  for(const dx of [-.438,-.135,.168]){
    f.drum(dx,.154,0,.103,.084,C.bright,null,'metal',20);
    f.drum(dx,.286,0,.076,.18,copper,null,'paint',16);
    f.cube(dx,.399,-.059,.221,.15,.265,C.steel);
    f.drum(dx,.393,.084,.049,.045,C.bright,[Q,0,0],'metal',6);
    c.drum(dx,.07,0,.103,.084,copper,null,'paint',20);
    c.cube(dx,-.018,0,.212,.092,.197,copper);
  }
  f.flush();
  c.cube(-.135,-.075,0,1.126,.123,.206,C.orange);
  c.cube(-.135,-.153,0,.618,.142,.175,C.rim);
  c.cube(-.135,-.063,.112,.798,.061,.023,C.black);
  for(let j=0;j<6;j++)c.cube(-.468+j*.132,-.063,.127,.046,.059,.01,C.ochre,[0,0,-.43]);
  for(const xx of [-.625,.355]){
    c.drum(xx,-.069,.119,.039,.037,C.bright,[Q,0,0],'metal',6);
    b.cube(x+xx,y-.292,z-.13,.09,1.09,.054,C.rim);
  }
  c.flush();
  // Ram and bridge meet throughout the stroke. The rear guide faces are
  // tangential at z - 103 mm, clear of the terminal and indicator circuits.
  const ram=k.group(root,x-.135,y-.835,z),push=k.batch(ram);ram.name='I • contact ram';
  push.drum(0,.5,0,.059,1,C.rim,null,'metal',16);push.flush();
  b.drum(x-.135,y-.865,z,.115,.06,C.steel,null,'paint',16);
  for(const dx of [-.519,.246])for(let i=0;i<4;i++)
    b.cube(x+dx,y-.793+i*.126,z-.138,.104,.044,.043,C.dark);
  // Tachometer and release pilot are separate. The rotor can coast with the
  // contactor visibly open and no signal of continued production.
  b.cube(x+.649,y-.132,z-.126,.255,1.527,.129,C.black);
  const pilot=[C.warn,C.ok].map(color=>{
    const g=k.group(root,x+.643,y+.717,z-.088),lamp=k.batch(g);
    lamp.drum(0,0,0,.113,.024,color,[Q,0,0],'light',24);
    lamp.flush();return g;
  });
  b.ring(x+.643,y+.717,z-.088,.125,.019,C.rim,null,'metal',24);
  const meter=k.group(root,x+.649,y-.609,z-.043),m=k.batch(meter);
  m.cube(0,.549,0,.13,1.098,.026,C.ok,null,'light');m.flush();
  for(let j=0;j<10;j++)b.cube(x+.649,y-.499+j*.1098,z-.019,.138,.023,.012,C.ink);
  for(const sign of [-1,1])b.cube(x+.649+sign*.108,y-.061,z-.035,.017,1.131,.031,C.steel);
  return pose=>{
    bar.position.y=y-pose.gap;
    ram.scale.y=.611-pose.gap;
    meter.visible=pose.speed>0;meter.scale.y=pose.speed;
    pilot[0].visible=!pose.closed;pilot[1].visible=pose.closed;
  };
}

function reserveGauge(k,root,b,id){
  const bottom=2.253,span=1.719;
  b.cube(4.75,3.113,.511,.687,2.041,.205,C.dark);
  b.cube(4.75,3.113,.628,.422,1.837,.053,C.black);
  for(const side of [-1,1]){
    b.cube(4.75+side*.318,3.113,.63,.058,2.076,.132,C.steel);
    for(let j=0;j<=10;j++){
      const h=bottom+span*j*.1,w=j%5===0?.146:.083;
      b.cube(4.75+side*(.29-.5*w),h,.674,w,.027,.041,j<3?C.ochre:C.ceramic);
    }
  }
  for(const h of [bottom-.058,bottom+span+.058]){
    b.drum(4.75,h,.711,.147,.112,C.rim,null,'metal',12);
    b.pipe([4.75,h,.72],[4.75,h,.432],.069,C.deep);
  }
  const column=k.group(root,4.75,bottom,.716),gauge=k.batch(column);
  column.name='I • colony water reserve';
  gauge.drum(0,span*.5,0,.098,span,0x28cbd0,null,'light',14);
  gauge.flush();
  // A second, explicitly calibrated 95–100% expanded scale. Below 95% the
  // pointer withdraws and the amber down-chevron replaces any numeric reading.
  const base=2.426,range=1.361;
  b.cube(3.687,3.113,.57,1.408,2.041,.346,C.steel);
  b.cube(3.687,3.113,.75,1.291,1.972,.066,C.dark);
  b.cube(3.961,3.108,.789,.472,1.581,.024,C.ink);
  b.cube(3.96,3.108,.814,.048,1.511,.039,C.steel);
  for(const h of [2.21,4.013]){
    b.pipe([3.177,h,.702],[3.177,h,.052],.073,C.deep);
    b.pipe([4.04,h,.702],[4.04,h,.052],.073,C.deep);
    for(const x of [3.095,4.283])b.drum(x,h,.808,.034,.057,C.rim,[Q,0,0],'metal',6);
  }
  for(let i=0;i<=25;i++){
    const yy=base+range*i/25,long=i%5===0;
    b.cube(3.676+(long?0:.045),yy,.81,long?.197:.107,long?.02:.012,.022,long?C.ceramic:C.rim);
    if(long)b.text(String(95+i/5),3.33,yy,.813,.111,C.bright);
  }
  const percent=(x,y,z)=>{
    b.cube(x,y,z,.148,.017,.018,C.bright,[0,0,.9]);
    for(const j of [-1,1])b.ring(x+j*.048,y-j*.034,z,.016,.008,C.bright,null,'paint',10);
  };
  percent(3.33,4.004,.821);
  b.text(id,3.962,4.004,.811,.119,C.ceramic);
  b.cube(3.964,2.213,.812,.364,.103,.029,C.black);
  b.cube(5.296,3.113,.515,.439,2.041,.227,C.dark);
  for(const j of [0,1,2])b.text(String(j*50),5.287,bottom+span*j*.5,.646,.101,C.bright);
  for(const h of [2.518,3.727])b.pipe([5.296,h,.471],[5.296,h,.163],.062,C.rim);
  percent(5.288,3.717,.645);
  for(const j of [-1,1])b.cube(4.255,base+range*.5+j*range*.51,.81,.043,.096,.031,C.ochre);
  const carrier=k.group(root,3.96,base,.875),c=k.batch(carrier);
  carrier.name='I • 95–100% pointer';
  c.cube(0,0,.017,.333,.085,.117,C.ochre);
  c.cube(0,0,.079,.282,.022,.013,C.hot,null,'light');
  for(const side of [-1,1])c.cube(-.181,side*.019,.082,.1,.022,.017,C.hot,[0,0,side*.39],'light');
  c.flush();
  const low=k.group(root,3.964,2.213,.845),l=k.batch(low);
  low.name='I • below 95%';
  for(const side of [-1,1])l.cube(side*.059,0,0,.136,.026,.026,C.warn,[0,0,side*.418],'light');
  l.flush();
  return day=>{
    const {close=0,cap=0}=day.ledger?.water||{},fraction=cap>0?clamp(close/cap):0;
    column.visible=fraction>0;column.scale.y=fraction;
    const limit=fraction<.95;
    carrier.visible=!limit;low.visible=limit;
    carrier.position.y=base+range*clamp((fraction-.95)/.05);
    root.userData.waterGauge={scope:'colony',kg:close,capacity:cap,fraction,expanded:!limit};
  };
}

export function ice(k,rec,root,events){
  const b=k.batch(root),canopy=k.group(root),s=k.batch(canopy),x=-2.3;
  pedestal(b,13.82,8.9,C.deep);
  foundation(k,b,x,rec.id);
  for(const dx of [-1,1])for(const dz of [-1,1]){
    b.strut([x+dx*2.18,.24,dz*2.31],[x+dx*.847,9.18,dz*.91],.21,C.ivory);
    b.cube(x+dx*2.18,.432,dz*2.31,.646,.428,.688,C.steel);
    for(let i=0;i<4;i++){
      const y=.692+i*2.04,w=2.23-i*.312;
      if(dz<0||i>=2)b.strut([x+dx*(w-.12),y,dz*w],[x-dx*(w-.436),y+2.04,dz*(w-.308)],.084,C.steel);
      b.strut([x+dx*(w-.125),y,dz*w],[x+dx*(w-.435),y+2.04,-dz*(w-.312)],.069,C.rim);
    }
  }
  s.cube(x,9.239,0,2.36,.444,2.372,C.dark);
  s.drum(x,9.912,0,.808,1.031,C.orange);
  s.drum(x,10.471,0,.73,.094,C.ivory);
  s.cube(x-1,9.86,-.805,.123,1.213,.117,C.dark);
  s.ball(x-1,10.516,-.805,.081,.129,.086,C.hot,null,'light',8);
  const shaft=rotor(k,root,x);
  for(const sx of [2.471,4.75]){
    b.drum(sx,.335,-.562,1.075,.172,C.dark);
    b.drum(sx,2.312,-.562,1.048,3.852,C.ivory);
    b.ball(sx,4.239,-.562,1.044,.493,1.04,C.ceramic);
    for(const y of [1.476,3.714])b.drum(sx,y,-.562,1.066,.24,C.deep);
    b.pipe([sx,4.522,-.562],[sx,5.002,-.562],.113,C.dark);
    b.pipe([sx,5.002,-.562],[.547,5.002,-.562],.115,C.dark);
    b.pipe([sx,1.205,.18],[sx,1.205,2.064],.123,C.mint);
    casing(b,sx,1.174,2.88,2.11,1.847,1.827,C.mint);
  }
  b.pipe([.547,5.002,-.562],[.547,.891,-.562],.119,C.dark);
  b.pipe([.547,.891,-.562],[-1.121,.891,-.562],.119,C.dark);
  b.cube(-4.96,.986,3.782,2.1,1.462,.74,C.ceramic);
  plaque(b,rec.id,-4.96,1.172,4.172,1.53,C.mint);
  const drive=contactor(k,root,rec.id,b),gauge=reserveGauge(k,root,b,rec.id);
  const distribution=rec.id==='I06'?fitDistribution(k,root):null;
  const fault=events.find(e=>e.kind==='fault'&&e.targets.includes(rec.id));
  const lamps=[C.warn,C.ok].map(col=>{
    const g=k.group(root,x,9.912,0),q=k.batch(g);
    q.ring(0,0,0,.826,.062,col,[Q,0,0],'light',24);
    q.flush();return g;
  });
  b.flush();s.flush();
  const update=(day,t,opt)=>{
    const pose=drivePose(rec,fault,day,t,opt);
    gauge(day);drive(pose);distribution?.(day);
    shaft.rotation.y=pose.rotation;
    shaft.position.y=.602+pose.vibration;
    canopy.visible=!opt.cut;
    lamps[0].visible=!opt.cut&&!pose.closed;lamps[1].visible=!opt.cut&&pose.closed;
    root.userData.drive=pose;
  };
  update.reset=()=>{delete root.userData.waterGauge;delete root.userData.drive;delete root.userData.waterDistribution};
  return update;
}

function foundation(k,b,x,id){
  b.drum(x,.34,0,1.78,.182,C.dark,null,'paint',40);
  b.ring(x,.503,0,1.508,.124,C.orange,[Q,0,0],'paint',40);
  const seat=k.primitive('I:bearing-plate',()=>new k.T.RingGeometry(.274,1.11,40));
  const side=k.primitive('I:bearing-sleeve',()=>new k.T.CylinderGeometry(1,1,1,40,1,true));
  b.shape(seat,x,.576,0,1,1,1,0x435b62,[-Q,0,0]);
  for(const radius of [.274,1.11])b.shape(side,x,.5035,0,radius,.145,radius,C.steel,null,'foliage');
  b.ring(x,.586,0,.327,.038,C.dark,[Q,0,0],'paint',36);
  b.ring(x,.594,0,.38,.023,C.rim,[Q,0,0],'metal',36);
  b.shape(side,x,8.899,0,.508,.236,.508,C.steel,null,'foliage');
  b.ring(x,8.781,0,.465,.053,C.dark,[Q,0,0],'paint',36);
  b.ring(x,.566,0,.78,.066,C.steel,[Q,0,0],'paint',36);
  for(let j=0;j<18;j++){
    const q=j*TWO/18,dx=Math.sin(q),dz=Math.cos(q);
    b.drum(x+1.287*dx,.459,1.287*dz,.059,.093,C.rim,null,'metal',6);
    b.cube(x+.931*dx,.589,.931*dz,.115,.054,.183,j%2?C.ochre:C.rim,[0,q,0]);
  }
  // Entry utility run and vacuum pickup are mechanically anchored on the
  // skirt, clear of the rotating helix.
  b.cube(0,.588,-3.539,.868,.678,.841,C.dark);
  b.cube(0,.96,-3.539,1.009,.11,.913,C.ochre);
  b.pipe([0,.784,-3.539],[.547,.784,-3.539],.126,C.deep);
  b.pipe([.547,.784,-3.539],[.547,.784,-.562],.126,C.deep);
  b.pipe([.547,.784,-.562],[.547,1.026,-.562],.124,C.dark);
  b.cube(-1.119,.553,-.562,.448,.586,.511,C.steel);
  b.drum(-1.119,.814,-.562,.184,.142,C.dark,null,'paint',12);
  b.pipe([.21,.584,3.403],[.21,.584,1.133],.104,C.black);
  b.pipe([.21,.584,1.133],[-.946,.584,1.133],.104,C.black);
  b.drum(-.978,.508,1.133,.207,.342,C.steel,null,'paint',12);
  for(const h of [.293,.468,.643])b.drum(-.978,h,1.133,.224,.034,C.ochre,null,'paint',12);
  for(const zz of [1.472,2.272,2.861])b.cube(.21,.432,zz,.32,.369,.127,C.steel);
  const rnd=seeded(1231+parseInt(id.slice(1)));
  const chip=k.primitive('I:tailings',()=>new k.T.IcosahedronGeometry(1,0));
  for(let i=0;i<166;i++){
    const sign=i%2?1:-1,rad=.05+rnd()**3*.32;
    const xx=sign*(7.266+rnd()**2*1.92),zz=(rnd()-.5)*8.52;
    b.shape(chip,xx,-.009,zz,rad,.23*rad+rad*rnd()*.46,rad*(.79+.41*rnd()),[0x8c5942,0x86513c,0x533831,0x704236][i%4],[.11*rnd(),rnd()*TWO,rnd()*.533],'rubber');
  }
}
function rotor(k,root,x){
  const shaft=k.group(root,x,.602,0),b=k.batch(shaft);
  shaft.name='I • auger';
  // A continuous helical flight, with a second material on the cutting edge.
  const flight=(inner,outer,key)=>{
    const geometry=k.primitive('I:flight:'+key,()=>{
      const raw=new k.T.BufferGeometry(),pos=[],indices=[];
      for(let j=0;j<=640;j++){
        const theta=j*TWO/64,h=.257+j*4.66/640;
        for(const side of [-1,1])for(const r of [inner,outer]){
          const t=r<.55?.026:.017;
          pos.push(Math.sin(theta)*r,h+t*side,Math.cos(theta)*r);
        }
        if(j>0){
          const a=j*4-4;
          const strip=(u,v)=>indices.push(a+u,a+v,a+u+4,a+v,a+v+4,a+u+4);
          strip(1,0);strip(2,3);
          if(key==='rim')strip(3,1);
        }
      }
      for(const a of [0,2560])indices.push(a,a+1,a+2,a+1,a+3,a+2);
      raw.setAttribute('position',new k.T.Float32BufferAttribute(pos,3));raw.setIndex(indices);
      const flat=raw.toNonIndexed();raw.dispose();flat.computeVertexNormals();return flat;
    });
    b.shape(geometry,0,0,0,1,1,1,key==='rim'?C.ochre:C.steel,null,'foliage');
  };
  flight(.24,.537,'core');flight(.537,.594,'rim');
  b.drum(0,3.9845,0,.253,8.257,C.steel,null,'metal',24);
  for(let i=0;i<120;i++){
    const a=i*TWO/12,h=.257+.466*i/12;
    b.cube(.592*Math.sin(a),h,.592*Math.cos(a),i%12===0?.202:.096,.069,.064,
      i%12===0?C.ceramic:i%12<4?C.orange:C.dark,[0,a,.123,'YXZ']);
  }
  for(let i=0;i<4;i++)b.drum(0,5.004+i*.239,0,.515,.117,C.dark,null,'metal',16);
  b.drum(0,5.923,0,.613,.721,C.orange);
  b.cube(0,5.97,.602,.107,.58,.044,C.dark);
  b.drum(0,8.106,0,.354,.409,C.dark,null,'paint',24);
  b.flush();return shaft;
}
