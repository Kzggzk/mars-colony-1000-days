import {C,Q,PI,TWO,clamp,smooth,seeded} from './kit.js';
import {rampSpec,cargoKinematics,landingPose,cabinSpec,cabinStation} from './motion.js';
import {casing,plaque} from './habitat.js';
import {fitCabin} from './cabin.js';
import {layout} from './layout.js';
import {fitPermit} from './permit.js';
import {receiver,manifest} from './receipt.js';
import {fitTerminal} from './terminal.js';

// Local +Y follows the track, +Z points into the leaf. At full deployment
// the world drop is y sin(a) + z cos(a). Cut the toe against the pad plane
// and cut the heel against the bay sill, preserving the complete z=0 track.
function rampSection(k,front,back){
  return k.primitive('D:leaf:'+front+':'+back,()=>{
    const geo=new k.T.BoxGeometry(1,1,1),p=geo.attributes.position;
    const slope=Math.tan(rampSpec.angle);
    for(let i=0;i<p.count;i++){
      const z=Math.fround(p.getZ(i)<0?front:back);
      const heel=z*slope,toe=rampSpec.length-z/slope;
      const end=p.getY(i)>0;
      let y=Math.fround(end?toe:heel);
      // Round towards the interior at the two clipping planes.
      if(end&&y>toe)y=Math.fround(y-2**-22);
      if(!end&&y<heel)y=Math.fround(y+2**-26);
      p.setXYZ(i,p.getX(i),y,z);
    }
    geo.computeVertexNormals();return geo;
  });
}

// Keep inspectable mechanical subassemblies under the same moving pallet.
// The case corner rails carry the load. Four elastomer buttons at each
// interface transfer compression into the deck, clear of the thin case skin.
function palletParts(k,cargo){
  const part=(name,draw)=>{
    const first=cargo.children.length,b=k.batch(cargo);draw(b);b.flush();
    for(const m of cargo.children.slice(first))m.name='Cargo '+name;
  };
  const width=1.416,h=.736,spacing=.776,center=.587,xRail=width*.419,zPad=.277;
  const railH=h*.516,underside=center-railH,deck=.19;
  const joint=center+railH,jointEnd=center+spacing-railH,top=joint+spacing;
  const sides=[-1,1];
  for(let i=0;i<2;i++)part(i?'upper case':'lower case',b=>{
    casing(b,0,center+i*spacing,0,width,h,.846,i?C.orange:C.ochre);
  });
  part('deck',b=>{
    // Raised wings leave each rolling tyre 17.5 mm overhead clearance.
    b.cube(0,(.122+deck)/2,0,.998,deck-.122,1.117,C.dark);
    for(const s of sides)b.cube(s*.633,(.16+deck)/2,0,.268,deck-.16,1.117,C.dark);
  });
  for(const [name,bottom,upper] of [['foot pads',deck,underside],['stack pads',joint,jointEnd]]){
    part(name,b=>{
      for(const sx of sides)for(const sz of sides)
        b.cube(sx*xRail,(bottom+upper)/2,sz*zPad,.054,upper-bottom,.138,C.ochre,null,'rubber');
    });
  }
  part('clamp rails',b=>{
    for(const sz of sides)b.cube(0,top+.022,sz*zPad,1.322,.044,.127,C.steel);
  });
  part('tie downs',b=>{
    for(const sx of sides){
      const x=sx*.383;
      b.cube(x,top+.054,0,.074,.02,.946,C.deep);
      for(const sz of sides){
        b.cube(x,(deck+top+.044)/2,sz*.461,.074,top+.044-deck,.024,C.deep);
        b.cube(x,deck+.047,sz*.504,.166,.094,.062,C.steel);
        b.cube(x,.978,sz*.488,.122,.132,.03,C.dark);
        b.cube(x,.978,sz*.516,.069,.081,.026,C.ochre);
      }
    }
  });
  // Fixed spindle and bored axle blocks. The wheel faces rotate against
  // the spindle ends. Both the bore and journal share the same 128 sides.
  const block=k.primitive('D:spindle-block',()=>{
    const s=new k.T.Shape();
    s.moveTo(-.079,.122);s.lineTo(.079,.122);s.lineTo(.079,-.039);
    s.lineTo(.041,-.08);s.lineTo(-.041,-.08);s.lineTo(-.079,-.039);s.closePath();
    const bore=new k.T.Path();bore.absarc(0,0,.052,0,TWO,false);
    s.holes.push(bore);
    return new k.T.ExtrudeGeometry(s,{depth:.082,steps:1,bevelEnabled:false,curveSegments:64});
  });
  part('spindles',b=>{
    for(const sz of sides)b.drum(0,0,sz*rampSpec.base/2,.052,rampSpec.track-.116,C.steel,[0,0,Q],'metal',128);
  });
  part('axle blocks',b=>{
    for(const sx of sides)for(const sz of sides)
      b.shape(block,sx*.443-.041,0,sz*rampSpec.base/2,1,1,1,C.steel,[0,Q,0]);
  });
}
// A single tag spans the two cases. The figures always refer to the
// flight-wide manifest, never to the contents of either illustrated case.
function palletDocument(k,cargo,flights){
  const entries=flights.map(event=>{
    const tag=k.group(cargo,.736,.975,0),b=k.batch(tag);
    tag.name='D02 • batch '+event.id;tag.rotation.y=Q;
    tag.userData={eventId:event.id,flightTotalKg:event.food,flightPassengers:event.people};
    if(event.id==='E15'||event.id==='E18'){
      tag.visible=false;return {event,tag,register:manifest(k,tag,event)};
    }
    b.cube(0,0,-.014,.736,.690,.028,C.steel,null,'rubber');
    b.cube(0,0,.0005,.703,.655,.001,C.ink);
    b.cube(0,.153,.0015,.657,.009,.001,C.mint);
    b.cube(.071,.238,.0015,.005,.096,.001,C.rim);
    // F is drawn locally to avoid changing pre-existing equipment legends.
    b.cube(-.302,.238,.002,.008,.056,.002,C.bright,null,'light');
    b.cube(-.285,.263,.002,.035,.008,.002,C.bright,null,'light');
    b.cube(-.287,.238,.002,.031,.008,.002,C.bright,null,'light');
    b.text('LT '+event.id,-.107,.238,.002,.051,C.bright,'light');
    b.text(String(event.people)+' P',.196,.238,.002,.051,C.ok,'light');
    b.text('TOTAL',0,.047,.002,.078,C.bright,'light');
    b.text(String(event.food)+' KG',0,-.104,.002,.087,C.hot,'light');
    for(const side of [-1,1])for(const end of [-1,1]){
      b.drum(side*.327,end*.299,.002,.012,.007,C.rim,[Q,0,0],'metal',8);
    }
    b.cube(0,-.199,.0015,.657,.009,.001,C.mint);
    for(let i=0;i<18;i++)b.cube(-.265+i*.031,-.255,.002,.014,.05,.002,i%3?C.steel:C.mint,[0,0,-.31]);
    tag.visible=false;b.flush();return {event,tag};
  });
  return (flight,arrivals)=>{for(const {event,tag,register} of entries){
    tag.visible=flight===event;
    if(tag.visible)register?.(arrivals);
  }};
}
export function pad(k,rec,root,vehicles,events){
  const b=k.batch(root),east=rec.id==='D02';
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
    b.shape(stripe,0,.208,0,1,1,1,r>12?(east?C.mint:C.ochre):C.ceramic,[-Q,0,0],'paint');
  }
  for(let j=0;j<24;j++){
    const a=j*TWO/24,x=Math.sin(a),z=Math.cos(a);
    b.cube(12.54*x,.213,12.54*z,.057,.023,7.611,C.dark,[0,a,0]);
    if(j%3===0&&(!east||j===12)){
      b.cube(12.12*x,.224,12.12*z,.479,.035,2.616,C.bright,[0,a,0]);
      b.cube(10.839*x,.224,10.839*z,1.673,.034,.473,C.bright,[0,a,0]);
    }
    if(east)continue;
    b.drum(16.48*x,.281,16.48*z,.227,.28,C.dark,null,'paint',8);
    b.drum(16.48*x,.475,16.48*z,.143,.126,C.hot,null,'light',8);
  }
  // Keep the H clear of all four circular soles, including their outer rims.
  for(const x of [-3.614,3.614])b.cube(x,.224,0,.822,.034,6.106,C.ceramic);
  b.cube(0,.224,0,7.75,.036,.824,C.ceramic);
  // Armoured service tower and deluge-free landing guidance beacons.
  if(!east)for(const sx of [-1,1]){
    const x=sx*13.96,z=-7.893;
    b.drum(x,3.748,z,.157,7.104,C.steel,null,'paint',10);
    for(let j=0;j<6;j++)b.drum(x,.96+j*1.135,z,.168,.512,C.orange,null,'paint',10);
    b.cube(x,7.158,z,1.829,.454,.494,C.dark);
    for(const dx of [-.665,0,.665])b.cube(x+dx,7.165,z+.26,.441,.28,.042,C.hot,null,'light');
    b.pipe([x,5.91,z],[x-sx*1.78,.239,z-.472],.05,C.dark);
    b.pipe([x,5.91,z],[x+sx*.26,.239,z+2.22],.05,C.dark);
  }
  if(!east)casing(b,-12.536,1.138,9.658,3.644,2.053,1.984,C.orange);
  if(!east)plaque(b,rec.id,-12.536,1.333,10.725,2.333,C.ochre);
  b.flush();
  const terminal=east?fitTerminal(k,root):null;
  const ship=k.group(root),body=k.group(ship),cover=k.group(body),h=k.batch(cover),legs=k.group(ship),l=k.batch(legs);
  ship.visible=false;ship.name='Orbital courier • '+rec.id;vehicles.set(rec.id,ship);
  body.name='D • sprung cabin';cover.name='D • pressure shell';
  legs.name='D • unsprung pads';
  const socketY=1.257,kneeY=1.562,shock=k.group(ship,0,socketY,0),rod=k.batch(shock);
  shock.name='D • damper rods';
  // Match the actual inside sill below the shortest traveller's sightline.
  // The side wall ends here even when culled from inside the cabin.
  const sill=5.963,glazingBase=sill-.018;
  h.shape(k.primitive('D:outer',()=>new k.T.CylinderGeometry(.921,1,1,32,1,true,.386,TWO-.772)),0,(1.654+sill)/2,0,2.984,sill-1.654,2.984,C.ivory);
  h.drum(0,1.71,0,3.006,.594,C.dark,null,'metal',32);
  h.drum(0,2.058,0,2.976,.262,C.orange,null,'paint',32);
  // Side glazing only. No opaque disk at the transition across head height.
  h.shape(k.primitive('D:portholes',()=>new k.T.CylinderGeometry(.88,1,1,32,1,true)),0,(7.0995+glazingBase)/2,0,2.78,7.0995-glazingBase,2.78,C.dark,null,'window');
  h.drum(0,7.817,0,2.512,1.615,C.ceramic,null,'paint',32,.442);
  h.drum(0,8.684,0,1.18,.24,C.orange,null,'paint',24);
  h.drum(0,8.887,0,.904,.21,C.steel,null,'metal',20);
  for(let i=0;i<12;i++){
    const a=i*TWO/12,x=Math.sin(a),z=Math.cos(a);
    h.cube(x*2.667,6.505,z*2.667,.147,1.29,.134,C.steel,[-.28,a,0,'YXZ']);
    if(i!==0)h.cube(x*2.876,4.013,z*2.876,.089,3.881,.063,C.rim,[-.055,a,0,'YXZ']);
  }
  h.cube(0,5.535,2.639,2.334,1.72,.342,C.ivory);
  h.cube(0,4.754,2.589,2.271,.378,1.018,C.dark);
  // The sill and both rails are load-bearing. Keep the same surveyed
  // surfaces under the tyres when the front pressure skin is sectioned.
  const cargoSill=batch=>{
    batch.cube(0,rampSpec.floorY-.171,2.18,2.241,.342,1.96,C.steel);
    for(const sign of [-1,1])batch.cube(sign*rampSpec.track/2,rampSpec.floorY-.01,2.18,.21,.02,1.96,C.rim);
  };
  cargoSill(h);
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
  frame.name='D • load-bearing section';
  cargoSill(f);
  // A half-shell in section mode retains the keel and deck supports.
  f.drum(0,1.761,0,2.984,.703,C.dark,null,'paint',32);
  f.drum(0,2.082,0,2.985,.168,C.orange,null,'paint',32);
  f.drum(0,4.359,0,2.931,.213,C.ivory,null,'paint',32);
  f.ring(0,4.502,0,2.825,.081,C.orange,[Q,0,0],'paint',36);
  f.shape(k.primitive('D:half',()=>new k.T.CylinderGeometry(.959,1,1,24,1,true,Math.PI/2,Math.PI)),0,3.191,0,2.941,2.282,2.941,C.ivory,null,'foliage');
  // The passenger compartment is sectioned on the same longitudinal plane
  // as the hold. Keep the rear pressure wall and its curved window frames.
  // This assembly moves with the sprung decks and is never drawn in POV.
  const rear=(y0,y1,r0,r1,color,kind='foliage')=>{
    const wall=k.primitive('D:section:'+y0,()=>new k.T.CylinderGeometry(r1,r0,1,36,1,true,Q,PI));
    f.shape(wall,0,(y0+y1)*.5,0,1,y1-y0,1,color,null,kind);
  };
  rear(4.446,5.824,2.878,2.827,C.steel);
  rear(5.824,5.97,2.827,2.799,C.ivory);
  rear(5.97,6.958,2.799,2.526,0x67a1ad,'glass');
  rear(6.958,7.052,2.526,2.505,C.ivory);
  const station=(a,r,y)=>[Math.sin(a)*r,y,Math.cos(a)*r];
  for(let j=0;j<=36;j++){
    const a=Q+j*PI/36;
    if(j<36)for(const [r,y,d,c] of [[2.846,4.545,.08,C.orange],[2.788,5.91,.049,C.dark],[2.524,7.044,.073,C.orange]]){
      f.pipe(station(a,r,y),station(a+PI/36,r,y),d,c);
    }
    if(j%6)continue;
    const color=j===0||j===36?C.orange:C.ivory;
    f.strut(station(a,2.875,4.463),station(a,2.796,5.925),.143,color);
    f.strut(station(a,2.796,5.925),station(a,2.525,7.058),.143,color);
    for(const [r,h] of [[2.806,4.754],[2.734,5.831],[2.47,6.944]]){
      f.drum(...station(a,r,h),.048,.064,C.rim,[Q,a,0,'YXZ'],'metal',6);
    }
  }
  for(let i=0;i<10;i++){
    const a=(i+.49)*TWO/10;
    if(Math.cos(a)>.8)continue; // Open centre bay between the door jambs.
    f.cube(Math.sin(a)*2.69,3.17,Math.cos(a)*2.69,.165,2.217,.157,C.steel,[0,a,0]);
  }
  for(let i=0;i<4;i++){
    const a=i*Q+PI/4,x=Math.sin(a),z=Math.cos(a);
    const point=(r,y)=>[r*x,y,r*z];
    f.pipe(point(2.733,4.354),point(4.491,1.562),.146,C.steel,'metal',10);
    f.pipe(point(2.958,2.389),point(4.459,1.567),.117,C.dark,'metal',10);
    f.pipe(point(2.958,2.389),point(2.736,2.031),.13,C.steel,'metal',10);
    f.ball(x*2.958,2.389,z*2.958,.154,.154,.154,C.steel,null,'metal',12);
    f.drum(x*1.77,1.158,z*1.77,.657,.738,C.steel,null,'metal',18,.57);
  }
  f.flush();
  const deck=k.batch(body);deck.drum(0,4.547,0,2.818,.265,C.dark,null,'paint',32);
  for(let i=0;i<cabinSpec.capacity;i++){
    const side=i%2?1:-1,{x,z}=cabinStation(i);
    deck.cube(x,cabinSpec.footY-.026,z,.812,.052,.753,C.rim);
    deck.cube(x,5.157,z-cabinSpec.backZ,.764,.974,.08,C.deep);
    deck.cube(x,5.674,z-cabinSpec.backZ,.638,.146,.116,C.orange);
    const theta=side*(.53+Math.floor((i%8)/2)*.127),dy=5.798-Math.floor(i/8)*.327;
    const dx=Math.sin(theta),dz=Math.cos(theta);
    h.cube(dx*2.864,dy,dz*2.864,.347,.308,.257,C.dark,[0,theta,0]);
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
  // Match the Float32 sill mesh exactly at the common hinge plane.
  const ramp=k.group(body,0,rampSpec.floorY,Math.fround(rampSpec.hingeZ)),r=k.batch(ramp);
  ramp.name='Cargo guides';
  // At full extension local +Y runs downhill. Local Z = 0 is the contact
  // plane. Guide tops are flush; recessed traction bars cannot lift a tyre.
  r.shape(rampSection(k,.0245,.2215),0,0,0,2.114,1,1,C.ceramic);
  for(let i=0;i<9;i++)r.cube(0,.159+i*.357,.0185,.877,.085,.012,C.dark);
  for(const sign of [-1,1]){
    r.shape(rampSection(k,0,.0245),sign*rampSpec.track/2,0,0,.218,1,1,C.ochre);
    r.shape(rampSection(k,.0055,.0245),sign*.95,0,0,.097,1,1,C.steel);
  }
  r.cube(0,1.596,.2365,.931,.214,.03,C.orange);
  r.flush();
  const plume=k.group(ship),jet=k.batch(plume);
  for(let i=0;i<4;i++){
    const a=i*Q+PI/4,x=Math.sin(a),z=Math.cos(a);
    const loc=(r,y)=>[x*r,y,z*r];
    h.pipe(loc(2.732,4.346),loc(4.491,1.562),.153,C.steel,'metal',10);
    h.pipe(loc(2.927,2.661),loc(4.446,1.566),.127,C.dark,'metal',10);
    h.pipe([2.741*x+.656*z,2.786,2.741*z-.656*x],loc(4.529,1.548),.088,C.rim,'metal',10);
    l.pipe(loc(4.491,1.11),loc(5.27,.485),.123,C.rim,'chrome',12);
    l.drum(x*4.491,1.1145,z*4.491,.168,.285,C.steel,null,'paint',16);
    l.drum(x*4.491,1.206,z*4.491,.174,.049,C.ochre,null,'paint',16);
    rod.drum(x*4.491,.5,z*4.491,.089,1,C.rim,null,'chrome',14);
    h.ball(x*4.491,kneeY,z*4.491,.173,.164,.173,C.dark,null,'paint',14);
    l.drum(x*5.27,.364,z*5.27,.597,.222,C.dark,null,'metal',12);
    // 38.5 mm replaceable abrasion pad. Its lower face and the undisturbed
    // hardstand share the same datum as the unloaded ramp and landing tyres.
    const thickness=.253-rampSpec.padY;
    l.drum(x*5.27,rampSpec.padY+thickness*.5,z*5.27,.587,thickness,C.black,null,'rubber',12);
    l.drum(x*5.27,.501,z*5.27,.391,.147,C.orange,null,'paint',12);
    h.drum(x*1.77,1.155,z*1.77,.678,.756,C.steel,null,'metal',18,.57);
    h.drum(x*1.77,.741,z*1.77,.677,.147,C.ink,null,'metal',18);
    jet.drum(x*1.77,-.693,z*1.77,.132,2.776,0xffac62,null,'light',12,3.695);
    jet.drum(x*1.77,.158,z*1.77,.511,1.04,C.hot,null,'light',14,1.17);
  }
  jet.flush();l.flush();rod.flush();h.flush();
  const cargo=k.group(body);
  cargo.name='Cargo pallet';
  palletParts(k,cargo);
  const axles=[];
  for(const sign of [-1,1]){
    const dz=sign*rampSpec.base/2;
    const a=k.group(cargo,0,0,dz),w=k.batch(a);
    a.name=sign===1?'Cargo front axle':'Cargo rear axle';
    for(const sx of [-1,1]){
      const dx=sx*rampSpec.track/2;
      // 128 segments bound tyre chord error below 0.043 mm.
      w.drum(dx,0,0,rampSpec.radius,.116,C.black,[0,0,Q],'rubber',128);
      w.drum(dx+sx*.066,0,0,.084,.016,C.rim,[0,0,Q],'metal',24);
      w.cube(dx+sx*.08,.037,0,.012,.061,.023,C.orange);
    }
    w.flush();axles.push(a);
  }
  const T=k.T,rnd=seeded(240919);
  const grains=new T.BufferGeometry(),count=1380,phase=[],col=new T.PointsMaterial({color:0xd69867,size:.268,transparent:true,opacity:.5,depthWrite:false});
  col.onBeforeCompile=shader=>{
    shader.fragmentShader=shader.fragmentShader.replace('#include <map_particle_fragment>',
      '#include <map_particle_fragment>\ndiffuseColor.a*=1.0-smoothstep(.09,.5,length(gl_PointCoord-.5));');
  };
  for(let i=0;i<count;i++)phase.push([rnd()*TWO,rnd(),rnd(),rnd()]);
  grains.setAttribute('position',new T.Float32BufferAttribute(new Float32Array(count*3),3));
  const cloud=new T.Points(grains,col);cloud.frustumCulled=false;root.add(cloud);
  const relevant=events.filter(e=>e.kind==='supply'&&e.targets.includes(rec.id));
  const cabin=fitCabin(k,body,layout[rec.id],relevant);
  const batch=east?palletDocument(k,cargo,relevant):null;
  const full=relevant.filter(e=>e.id==='E16'||e.id==='E18').map(e=>fitPermit(k,cover,pips,e));
  const permit=(...args)=>{for(const update of full)update(...args)};
  const intake=relevant.find(e=>e.id==='E15');
  const receive=intake?receiver(k,root,intake):null;
  const reset=()=>{
    permit?.(null);receive?.(null);batch?.(null);cabin(null,[],0,{});cloud.visible=plume.visible=frame.visible=false;
    cover.visible=true;pips.forEach(p=>p.visible=false);
  };
  const update=(day,time,opt)=>{
    const flight=relevant.find(e=>e.start===day.sol);
    terminal?.(day,time,opt,flight);batch?.(flight,day.arrivals);receive?.(flight,opt.phase);
    ship.visible=!!flight;cloud.visible=false;
    ship.userData.eventId=flight?.id||null;ship.userData.food=flight?.food||0;ship.userData.people=flight?.people||0;
    if(!flight){reset();return}
    const phaseT=clamp(opt.phase),{altitude:y,suspension,gate}=landingPose(phaseT);
    ship.position.y=y;body.position.y=suspension;ramp.rotation.x=gate;
    cabin(flight,day.arrivals,y+suspension,opt);
    shock.scale.y=kneeY+suspension-socketY;
    plume.visible=phaseT<.58;
    plume.scale.y=Math.min(1+.046*Math.sin(time*73),.25+y*.349);
    plume.position.y=.725*(1-plume.scale.y);
    cover.visible=!opt.cut;frame.visible=!!opt.cut;
    pips.forEach((p,i)=>p.visible=i<flight.people&&phaseT>=.58);
    permit?.(flight,day.arrivals,phaseT);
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
  update.reset=()=>{reset();terminal?.reset()};
  return update;
}
