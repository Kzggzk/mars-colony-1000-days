// The E15 receiving fixture restrains a representative trolley at its four
// deck wings. The manifest is the entire flight, not a scale on this trolley.
import {C,Q,TWO,smooth,seeded} from './kit.js';
import {rampSpec} from './motion.js';
import {layout} from './layout.js';

const {x:X,z:Z}=layout.D02,park=Z+rampSpec.finishZ;
const lifting=[.99910,.99955],locking=[.99955,.9998714285714286];
const positions=[[-.733,-.445],[-.733,.445],[.733,-.445],[.733,.445]];
export const receiptSpec=Object.freeze({
  event:'E15',pad:'D02',lifting,locking,
  shoes:positions.map(([x,z])=>[X+x,.517,park+z]),
  pivot:[X+1.072,.619,park+.445],jaw:[X+.741,.547,park+.445],
  manifest:[X+.736,.357+.752,park],normal:[1,0,0],stroke:.176,travel:1.1
});
function ease(t,[a,b]){return t<=a?0:t>=b?1:smooth((t-a)/(b-a))}
export function receiptPose(phase){
  const lift=.176*ease(phase,lifting),angle=-1.1*(1-ease(phase,locking));
  const [x,y,z]=receiptSpec.pivot,cs=Math.cos(angle),sn=Math.sin(angle);
  return {lift,angle,top:.341+lift,engaged:phase>=lifting[1],locked:phase>=locking[1],
    jaw:[x-.331*cs+.072*sn,y-.331*sn-.072*cs,z]};
}
function ring(k,b,inner,outer,base,height,tint){
  const key=['E15-sleeve',inner,outer,height].join('/');
  const g=k.primitive(key,()=>new k.T.LatheGeometry(
    [[inner,0],[outer,0],[outer,height],[inner,height],[inner,0]].map(([r,y])=>new k.T.Vector2(r,y)),48));
  b.shape(g,0,base,0,1,1,1,tint,null,'metal');
}
function liftColumn(k,base,[x,z],i){
  const root=k.group(base,x,0,z),b=k.batch(root);root.name='E15 • jack '+i;
  b.cube(0,.22225,0,.127,.0155,.178,C.steel,null,'metal');
  for(const sx of [-1,1])for(const sz of [-1,1])
    b.drum(.047*sx,.235,.067*sz,.009,.01,C.rim,null,'metal',6);
  ring(k,b,.033,.041,.230,.097,C.deep);
  ring(k,b,.041,.046,.305,.015,C.ochre);b.flush();
  const middle=k.group(root),m=k.batch(middle);
  ring(k,m,.025,.0325,.231,.097,C.rim);m.flush();
  const piston=k.group(root),p=k.batch(piston);
  p.drum(0,.2805,0,.024,.097,C.rim,null,'chrome',48);p.flush();
  // The working fluid stays within both bores, continuous from the base to
  // the nested pistons. The annular and central pistons share the stroke.
  const inner=k.group(root,0,.230,0),f=k.batch(inner);
  f.drum(0,.5,0,.022,1,C.ink,null,'rubber',32);f.flush();
  const outer=k.group(root,0,.230,0),a=k.batch(outer);ring(k,a,.026,.031,0,1,C.dark);a.flush();
  const shoe=k.group(root,0,.329,0),s=k.batch(shoe);shoe.name='E15 • shoe '+i;
  s.cube(0,.006,0,.050,.012,.124,C.ochre,null,'rubber');s.flush();
  return lift=>{
    middle.position.y=lift/2;piston.position.y=lift;shoe.position.y=.329+lift;
    inner.scale.y=.002+lift;outer.scale.y=.001+lift/2;
  };
}
function clampArm(k,base){
  const pivot=k.group(base,1.072,.619,.445),b=k.batch(pivot),axial=[Q,0,0];
  pivot.name='E15 • kingpin';
  // Single rear cheek leaves the face of the pawl and its pad in sight.
  b.cube(0,-.37725,-.060,.259,.0545,.226,C.steel,null,'metal');
  b.cube(0,-.136,-.087,.162,.428,.078,C.deep);
  b.drum(0,0,0,.034,.096,C.steel,axial,'chrome',64);
  b.drum(0,0,.054,.050,.012,C.rim,axial,'metal',32);
  b.drum(0,0,.067,.026,.014,C.dark,axial,'rubber',6);
  b.drum(0,0,.075,.013,.002,C.ochre,axial,'metal',6);
  for(const sx of [-1,1])for(const sz of [-1,1])
    b.drum(.105*sx,-.343,-.060+.084*sz,.013,.014,C.rim,null,'metal',6);
  b.cube(.048,-.255,-.002,.066,.19,.092,C.dark);
  b.cube(.087,-.243,-.064,.012,.142,.151,C.black);
  b.flush();
  const arm=k.group(pivot),bar=k.batch(arm);
  arm.name='E15 • retaining arm';
  const shape=k.primitive('E15:pawl',()=>{
    const T=k.T,path=new T.Shape(),hole=new T.Path(),r=.072,t=.026,q=Math.asin(t/r);
    path.moveTo(-.346,-t);path.lineTo(-r*Math.cos(q),-t);
    path.absarc(0,0,r,-Math.PI+q,Math.PI-q,false);path.lineTo(-.346,t);path.closePath();
    hole.absarc(0,0,.0345,0,TWO,false);path.holes.push(hole);
    return new T.ExtrudeGeometry(path,{depth:.096,steps:1,bevelEnabled:false,curveSegments:48});
  });
  bar.shape(shape,0,0,-.048,1,1,1,C.orange,null,'paint');
  bar.cube(-.331,-.0395,0,.030,.027,.078,C.steel,null,'metal');
  for(let i=0;i<5;i++)bar.cube(-.111-i*.043,0,.0487,.018,.039,.0014,C.ink,[0,0,-.4]);
  const rand=seeded(780015);
  for(let j=0;j<31;j++)bar.cube(-.071-.264*rand(),(j%2?1:-1)*(.021+.004*rand()),.04825,
    .003+.014*rand(),.0008,.0005,C.rim,[0,0,rand()*.2-.1]);
  bar.flush();
  const jaw=k.group(arm,-.331,-.072,0),p=k.batch(jaw);jaw.name='E15 • jaw';
  p.cube(0,.0095,0,.030,.019,.078,C.ochre,null,'rubber');p.flush();
  const status=[C.warn,C.ok].map((color,i)=>{
    const lamp=k.group(pivot),l=k.batch(lamp);lamp.name=i?'E15 • locked':'E15 • pending';
    l.cube(.096,-.243,-.064,.006,.099,.101,color,null,'light');
    l.cube(.048,-.255,.047,.044,.117,.006,color,null,'light');l.flush();return lamp;
  });
  return pose=>{arm.rotation.z=pose.angle;status[0].visible=!pose.locked;status[1].visible=pose.locked};
}
export function receiver(k,root,event){
  const rack=k.group(root,0,0,rampSpec.finishZ);rack.name='D02 • E15 receiver';rack.visible=false;
  const columns=positions.map((pos,i)=>liftColumn(k,rack,pos,i+1)),close=clampArm(k,rack);
  return (flight,phase=0)=>{
    rack.visible=flight===event;
    const pose=receiptPose(rack.visible?phase:0);
    for(const lift of columns)lift(pose.lift);
    close(pose);
    if(rack.visible)rack.userData.pose=pose;else delete rack.userData.pose;
  };
}
// An enamel manifest plate covers both cases. Every quantity comes from the
// arrival event. The small lower line is the passenger interval, not a mass.
export function manifest(k,tag,event){
  const b=k.batch(tag),rand=seeded(158);tag.position.y=.752;
  b.cube(0,0,-.014,.758,.744,.028,C.steel,null,'rubber');
  // A cheek above the slip extends the mount onto the upper case wall.
  b.cube(0,.4665,-.018,.758,.189,.020,C.steel,null,'metal');
  b.cube(0,.469,-.005,.462,.069,.006,C.deep);
  for(const side of [-1,1]){
    b.cube(side*.301,.466,-.001,.094,.132,.014,C.dark);
    for(const sign of [-1,1]){
      b.drum(side*.301,.466+sign*.037,.011,.019,.01,C.rim,[Q,0,0],'chrome',12);
      b.drum(side*.301,.466+sign*.037,.0165,.010,.001,C.ink,[Q,0,0],'rubber',6);
    }
  }
  for(let j=0;j<10;j++)b.cube((j-4.5)*.041,.469,-.001,.017,.046,.002,j===9?C.ochre:C.rim,[0,0,-.39]);
  b.cube(0,0,.001,.712,.701,.002,C.ink,null,'rubber');
  for(const side of [-1,1]){
    b.cube(0,side*.205,.00275,.658,.009,.0015,C.mint);
    for(const end of [-1,1]){
      b.drum(side*.353,end*.343,.003,.015,.007,C.rim,[Q,0,0],'metal',16);
      b.drum(side*.353,end*.343,.007,.007,.001,C.ink,[Q,0,0],'rubber',6);
    }
  }
  for(let j=0;j<90;j++){
    const x=(rand()-.5)*.680,y=(j%2?1:-1)*(.354+.015*rand());
    b.cube(x,y,.0003,.003+.022*rand(),.0015,.0006,j%3?C.foam:C.rim,[0,0,(rand()-.5)*.3]);
  }
  const F=(x,y,h)=>{
    b.cube(x-.33*h,y,.003,.14*h,1.12*h,.002,C.bright,null,'light');
    b.cube(x,y+.5*h,.003,.74*h,.14*h,.002,C.bright,null,'light');
    b.cube(x-.027*h,y,.003,.69*h,.14*h,.002,C.bright,null,'light');
  };
  F(-.292,.274,.057);b.text('LT '+event.id,-.092,.274,.003,.057,C.bright,'light');
  b.cube(.11,.274,.003,.004,.092,.002,C.mint);
  b.text(event.people+' P',.232,.274,.003,.047,C.ok,'light');
  F(-.243,.11,.056);b.text('OOD TOTAL',.040,.11,.003,.056,C.bright,'light');
  b.text(String(event.food),-.091,-.062,.004,.122,C.hot,'light');
  b.text('KG',.245,-.084,.004,.069,C.bright,'light');
  b.flush();
  let serial='';
  return arrivals=>{
    const code=arrivals[0]+'-'+arrivals.at(-1).slice(1);
    if(serial===code)return;
    if(serial)throw Error('Flight roster changed in an existing manifest');
    serial=code;tag.userData.crewRange=code;
    b.text(code,0,-.274,.003,.057,C.cool,'light');b.flush();
  };
}
