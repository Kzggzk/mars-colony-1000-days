import {C,Q,PI,TWO,clamp,smooth,seeded} from './kit.js';
import {rampSpec,cargoKinematics,landingPose,cabinSpec,cabinStation} from './motion.js';
import {casing,plaque} from './habitat.js';
export function pad(k,rec,root,vehicles,events){
  const b=k.batch(root);
  b.drum(0,.076,0,16.8,.159,C.dark,null,'paint',48);
  b.drum(0,.159,0,16.51,.087,0x766e65,null,'rubber',48);
  b.drum(0,.2,0,9.91,.01,0x615955,null,'rubber',48);
  for(const [inner,outer,white] of [[0,6.016,false],[6.016,6.3,true],[6.3,9.91,false]]){
    const floor=k.primitive('D:floor:'+inner,()=>new k.T.RingGeometry(inner,outer,96));
    b.shape(floor,0,rampSpec.padY,0,1,1,1,white?C.ceramic:0x615955,[-Q,0,0],white?'paint':'rubber');
  }
  // Paint is flush with the slab: a torus would be a raised obstruction.
  for(const r of [10.221,14.976,15.365]){
    const w=.064;
    const stripe=k.primitive('D:stripe:'+r,()=>new k.T.RingGeometry(r-w,r+w,96));
    b.shape(stripe,0,.208,0,1,1,1,r>12?C.ochre:C.ceramic,[-Q,0,0],'paint');
  }
  for(let j=0;j<24;j++){
    const a=j*TWO/24,x=Math.sin(a),z=Math.cos(a);
    b.cube(12.54*x,.213,12.54*z,.057,.023,7.611,C.dark,[0,a,0]);
    if(j%3===0){
      b.cube(12.12*x,.224,12.12*z,.479,.035,2.616,C.bright,[0,a,0]);
      b.cube(10.839*x,.224,10.839*z,1.673,.034,.473,C.bright,[0,a,0]);
    }
    b.drum(16.48*x,.281,16.48*z,.227,.28,C.dark,null,'paint',8);
    b.drum(16.48*x,.475,16.48*z,.143,.126,C.hot,null,'light',8);
  }
  for(const x of [-3.614,3.614])b.cube(x,.224,0,.822,.034,7.47,C.ceramic);
  b.cube(0,.224,0,7.75,.036,.824,C.ceramic);
  // Armoured service tower and deluge-free landing guidance beacons.
  for(const sx of [-1,1]){
    const x=sx*13.96,z=-7.893;
    b.drum(x,3.748,z,.157,7.104,C.steel,null,'paint',10);
    for(let j=0;j<6;j++)b.drum(x,.96+j*1.135,z,.168,.512,C.orange,null,'paint',10);
    b.cube(x,7.158,z,1.829,.454,.494,C.dark);
    for(const dx of [-.665,0,.665])b.cube(x+dx,7.165,z+.26,.441,.28,.042,C.hot,null,'light');
    b.pipe([x,5.91,z],[x-sx*1.78,.239,z-.472],.05,C.dark);
    b.pipe([x,5.91,z],[x+sx*.26,.239,z+2.22],.05,C.dark);
  }
  casing(b,-12.536,1.138,9.658,3.644,2.053,1.984,C.orange);
  plaque(b,rec.id,-12.536,1.333,10.725,2.333,C.ochre);
  b.flush();
  const ship=k.group(root),body=k.group(ship),cover=k.group(body),h=k.batch(cover),legs=k.group(ship),l=k.batch(legs);
  ship.visible=false;ship.name='Orbital courier • '+rec.id;vehicles.set(rec.id,ship);
  body.name='D • sprung cabin';cover.name='D • pressure shell';
  h.shape(k.primitive('D:outer',()=>new k.T.CylinderGeometry(.921,1,1,32,1,true,.386,TWO-.772)),0,3.99,0,2.984,4.672,2.984,C.ivory);
  h.drum(0,1.71,0,3.006,.594,C.dark,null,'metal',32);
  h.drum(0,2.058,0,2.976,.262,C.orange,null,'paint',32);
  // Side glazing only. No opaque disk at the transition across head height.
  h.shape(k.primitive('D:portholes',()=>new k.T.CylinderGeometry(.88,1,1,32,1,true)),0,6.696,0,2.78,.807,2.78,C.dark,null,'window');
  h.drum(0,7.817,0,2.512,1.615,C.ceramic,null,'paint',32,.442);
  h.drum(0,8.684,0,1.18,.24,C.orange,null,'paint',24);
  h.drum(0,8.887,0,.904,.21,C.steel,null,'metal',20);
  for(let i=0;i<12;i++){
    const a=i*TWO/12,x=Math.sin(a),z=Math.cos(a);
    h.cube(x*2.679,6.714,z*2.679,.147,.95,.175,C.steel,[-.344,a,0,'YXZ']);
    if(i!==0)h.cube(x*2.912,4.127,z*2.912,.089,4.113,.063,C.rim,[-.048,a,0,'YXZ']);
  }
  h.cube(0,5.535,2.639,2.334,1.72,.342,C.ivory);
  h.cube(0,4.754,2.589,2.271,.378,1.018,C.dark);
  h.cube(0,rampSpec.floorY-.171,2.18,2.241,.342,1.96,C.steel);
  for(const sign of [-1,1])h.cube(sign*rampSpec.track/2,rampSpec.floorY-.01,2.18,.21,.02,1.96,C.rim);
  h.cube(0,3.283,1.354,2.284,2.314,.311,C.dark);
  for(const s of [-1,1]){
    h.cube(s*1.126,3.662,2.538,.197,3.096,1.123,C.dark);
    h.cube(s*.911,4.408,2.333,.083,.188,1.391,C.hot,null,'light');
    h.cube(s*.894,3.418,1.706,.076,1.893,.039,C.ochre);
    h.cube(s*.937,2.337,2.21,.067,.073,1.86,C.ochre);
  }
  // Two 8-position status panels follow the actual flight manifest.
  const pips=[];
  const frame=k.group(body),f=k.batch(frame);
  // A half-shell in section mode retains the keel and deck supports.
  f.drum(0,1.761,0,2.984,.703,C.dark,null,'paint',32);
  f.drum(0,2.082,0,2.985,.168,C.orange,null,'paint',32);
  f.drum(0,4.359,0,2.931,.213,C.ivory,null,'paint',32);
  f.ring(0,4.502,0,2.825,.081,C.orange,[Q,0,0],'paint',36);
  f.shape(k.primitive('D:half',()=>new k.T.CylinderGeometry(.959,1,1,24,1,true,Math.PI/2,Math.PI)),0,3.191,0,2.941,2.282,2.941,C.ivory);
  for(let i=0;i<10;i++){
    const a=(i+.49)*TWO/10;
    f.cube(Math.sin(a)*2.69,3.17,Math.cos(a)*2.69,.165,2.217,.157,C.steel,[0,a,0]);
  }
  for(let i=0;i<4;i++){
    const a=i*Q+PI/4,x=Math.sin(a),z=Math.cos(a);
    const point=(r,y)=>[r*x,y,r*z];
    f.pipe(point(2.733,4.354),point(4.491,1.562),.146,C.steel,'metal',10);
    f.pipe(point(2.958,2.389),point(4.459,1.567),.117,C.dark,'metal',10);
    f.drum(x*1.77,1.158,z*1.77,.657,.738,C.steel,null,'metal',18,.57);
  }
  f.flush();
  const deck=k.batch(body);deck.drum(0,4.547,0,2.818,.265,C.dark,null,'paint',32);
  for(let i=0;i<cabinSpec.capacity;i++){
    const side=i%2?1:-1,{x,z}=cabinStation(i);
    deck.cube(x,cabinSpec.footY-.026,z,.812,.052,.753,C.rim);
    deck.cube(x,5.157,z-cabinSpec.backZ,.764,.974,.08,C.deep);
    deck.cube(x,5.674,z-cabinSpec.backZ,.638,.146,.116,C.orange);
    const theta=side*(.53+Math.floor((i%8)/2)*.127),dy=5.85-Math.floor(i/8)*.377;
    const dx=Math.sin(theta),dz=Math.cos(theta);
    h.cube(dx*2.879,dy,dz*2.879,.347,.366,.227,C.dark,[0,theta,0]);
    h.drum(dx*3.005,dy,dz*3.005,.126,.041,C.black,[Q,theta,0,'YXZ'],'paint',12);
    const lamp=k.group(cover,dx*3.028,dy,dz*3.028),p=k.batch(lamp);
    p.drum(0,0,0,.098,.037,C.ok,[Q,theta,0,'YXZ'],'light',12);p.flush();pips.push(lamp);
  }
  deck.flush();
  for(const side of [-1,1]){
    const rot=side*.745;
    h.cube(Math.sin(rot)*2.893,5.245,Math.cos(rot)*2.893,1.574,.069,.216,C.orange,[0,rot,0]);
    for(let j=0;j<5;j++){
      const angle=side*(1.19+j*.078);
      h.cube(2.893*Math.sin(angle),4.079,2.893*Math.cos(angle),.102,2.03,.116,C.rim,[0,angle,0]);
    }
    h.cube(side*1.154,3.68,3.102,.105,3.065,.061,C.orange);
    for(let i=0;i<9;i++)h.drum(side*1.145,2.293+i*.335,3.149,.039,.033,C.rim,[Q,0,0],'metal',6);
  }
  h.cube(0,5.653,2.884,1.87,.331,.32,C.dark);h.cube(0,5.662,3.055,.943,.102,.042,C.hot,null,'light');
  const ramp=k.group(body,0,rampSpec.floorY,rampSpec.hingeZ),r=k.batch(ramp);
  ramp.name='Cargo guides';
  // At full extension local +Y runs downhill. Local Z = 0 is the contact
  // plane. Guide tops are flush; recessed traction bars cannot lift a tyre.
  const half=rampSpec.length/2;
  r.cube(0,half,.123,2.114,rampSpec.length,.197,C.ceramic);
  for(let i=0;i<9;i++)r.cube(0,.159+i*.357,.041,.877,.085,.057,C.dark);
  for(const sign of [-1,1]){
    r.cube(sign*rampSpec.track/2,half,.025,.218,rampSpec.length,.05,C.ochre);
    r.cube(sign*.95,half,.038,.097,rampSpec.length,.065,C.steel);
  }
  r.cube(0,1.596,.231,.931,.214,.041,C.orange);
  r.flush();
  const plume=k.group(ship),jet=k.batch(plume);
  for(let i=0;i<4;i++){
    const a=i*Q+PI/4,x=Math.sin(a),z=Math.cos(a);
    const loc=(r,y)=>[x*r,y,z*r];
    h.pipe(loc(2.732,4.346),loc(4.491,1.562),.153,C.steel,'metal',10);
    h.pipe(loc(2.927,2.661),loc(4.446,1.566),.127,C.dark,'metal',10);
    h.pipe(loc(2.981,2.786),loc(4.773,1.14),.088,C.rim,'metal',10);
    l.pipe(loc(4.446,1.585),loc(5.27,.485),.112,C.rim,'chrome',10);
    l.drum(x*5.27,.364,z*5.27,.597,.222,C.dark,null,'metal',12);
    l.drum(x*5.27,.501,z*5.27,.391,.147,C.orange,null,'paint',12);
    h.drum(x*1.77,1.155,z*1.77,.678,.756,C.steel,null,'metal',18,.57);
    h.drum(x*1.77,.741,z*1.77,.677,.147,C.ink,null,'metal',18);
    jet.drum(x*1.77,-.693,z*1.77,.132,2.776,0xffac62,null,'light',12,3.695);
    jet.drum(x*1.77,.158,z*1.77,.511,1.04,C.hot,null,'light',14,1.17);
  }
  jet.flush();l.flush();h.flush();
  const cargo=k.group(body),load=k.batch(cargo);
  cargo.name='Cargo pallet';
  for(let i=0;i<2;i++)casing(load,0,.587+i*.776,0,1.416,.736,.846,i===1?C.orange:C.ochre);
  load.cube(0,.173,0,1.534,.102,1.117,C.dark);
  const axles=[];
  for(const sign of [-1,1]){
    const dz=sign*rampSpec.base/2;
    const a=k.group(cargo,0,0,dz),w=k.batch(a);
    a.name=sign===1?'Cargo front axle':'Cargo rear axle';
    w.drum(0,0,0,.052,rampSpec.track,C.steel,[0,0,Q],'metal',16);
    for(const sx of [-1,1]){
      const dx=sx*rampSpec.track/2;
      // 128 segments bound tyre chord error below 0.043 mm.
      w.drum(dx,0,0,rampSpec.radius,.116,C.black,[0,0,Q],'rubber',128);
      w.drum(dx+sx*.059,0,0,.084,.016,C.rim,[0,0,Q],'metal',24);
      w.cube(dx+sx*.071,.037,0,.012,.061,.023,C.orange);
      load.cube(dx-sx*.102,.07,dz,.079,.189,.127,C.steel);
    }
    w.flush();axles.push(a);
  }
  load.flush();
  const T=k.T,rnd=seeded(240919);
  const grains=new T.BufferGeometry(),count=1380,phase=[],col=new T.PointsMaterial({color:0xd69867,size:.268,transparent:true,opacity:.5,depthWrite:false});
  for(let i=0;i<count;i++)phase.push([rnd()*TWO,rnd(),rnd(),rnd()]);
  grains.setAttribute('position',new T.Float32BufferAttribute(new Float32Array(count*3),3));
  const cloud=new T.Points(grains,col);cloud.frustumCulled=false;root.add(cloud);
  const relevant=events.filter(e=>e.kind==='supply'&&e.targets.includes(rec.id));
  return function(day,time,opt){
    const flight=relevant.find(e=>e.start===day.sol);
    ship.visible=!!flight;cloud.visible=false;
    ship.userData.eventId=flight?.id||null;ship.userData.food=flight?.food||0;ship.userData.people=flight?.people||0;
    if(!flight)return;
    const phaseT=clamp(opt.phase),{altitude:y,suspension,gate}=landingPose(phaseT);
    ship.position.y=y;body.position.y=suspension;ramp.rotation.x=gate;
    plume.visible=phaseT<.58;
    plume.scale.y=Math.min(1+.046*Math.sin(time*73),.25+y*.349);
    plume.position.y=.725*(1-plume.scale.y);
    cover.visible=!opt.cut;frame.visible=!!opt.cut;
    pips.forEach((p,i)=>p.visible=i<flight.people&&phaseT>=.58);
    const travel=cargoKinematics(phaseT);
    cargo.position.set(0,travel.y,travel.z);cargo.rotation.x=travel.pitch;
    axles[0].rotation.x=travel.rear.spin-travel.pitch;
    axles[1].rotation.x=travel.front.spin-travel.pitch;
    cloud.visible=phaseT>.181&&phaseT<.841;
    if(cloud.visible){
      const position=grains.attributes.position,t=smooth((phaseT-.181)/.66);
      col.opacity=.404*Math.sin(t*PI);
      for(let i=0;i<count;i++){
        const [a,v,m,g]=phase[i],r=2.012+v*(5.6+t*9.8)+t*3.831;
        position.setXYZ(i,Math.sin(a)*r,.24+g*(.39+1.8*m)*Math.sin(t*PI),Math.cos(a)*r);
      }
      position.needsUpdate=true;
    }
  };
}
