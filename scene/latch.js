import {C,Q,TWO,clamp,smooth,seeded} from './kit.js';

// Axial coordinates are referenced to the outside of the T01 hatch.
// The driven eccentric stops at the strike. Only the sprung handgrip rings down.
const spin=1.23,bias=Q-spin*.5,throwR=.104,followerR=.012,seat=throwR*Math.cos(bias);
const x=.83,y=1.69,z=6.965,stop=.355,axial=.179,aperture=.09,radius=.141;
const capZ=.310+radius-Math.sqrt(radius*radius-aperture*aperture);
export const latchSpec=Object.freeze({
  axis:[x,y,z],contact:[x+stop,y,z+axial],apex:[x,y,z+capZ],
  radius,aperture,halfAngle:Math.asin(aperture/radius),
  guide:.42,contactTime:.88,settle:1.047,stroke:seat*2,followerR,throwR
});
export function latchPose(seconds){
  const {guide,contactTime,settle}=latchSpec;
  const crank=spin*(1-smooth((seconds-guide)/(contactTime-guide)));
  const v=clamp((seconds-contactTime)/(settle-contactTime));
  const lever=crank-.075*Math.sin(TWO*v)*(1-v)**2;
  const px=throwR*Math.cos(bias+crank),py=throwR*Math.sin(bias+crank);
  return {crank,lever,px,py,gap:seat-px,locked:seconds>=contactTime};
}

export function fitLatch(k,parent,depth){
  const T=k.T,root=k.group(parent,x,y,depth),axis=[Q,0,0],wear=seeded(19057);
  root.name='T01 • latch';
  function part(name,build){
    const g=k.group(root),b=k.batch(g);g.name='T01 • '+name;build(b);b.flush();return g;
  }
  function socket(b,x,y,z,r){
    b.drum(x,y,z+.003,r,.006,C.steel,axis,'metal',24);
    b.drum(x,y,z+.009,r*.79,.006,C.rim,axis,'chrome',12);
    b.drum(x,y,z+.0124,r*.38,.0008,C.ink,axis,'rubber',6);
  }
  part('escutcheon',b=>{
    for(const s of [-1,1]){
      b.cube(s*.158,0,.066,.08,.404,.042,C.dark,null,'metal');
      for(const u of [-.17,.413])socket(b,u,s*.188,.143,.025);
    }
    b.cube(.111,0,.103,.73,.56,.032,C.foam);
    b.cube(.111,0,.131,.696,.493,.024,C.dark,null,'metal');
    b.cube(.099,0,.148,.507,.071,.01,C.ink,null,'rubber');
    // Fixed bearing, carried at the left edge so the slot can travel behind it.
    b.cube(-.164,0,.184,.055,.154,.082,C.steel,null,'metal');
    b.cube(-.16,0,.2345,.067,.092,.019,C.rim,null,'metal');
    socket(b,-.167,0,.244,.016);
    // Leave a radial running fit even at the inscribed radius of the
    // 80-sided race. The separate annular thrust seat carries the rear face.
    b.ring(0,0,.2345,.129,.0095,C.rim,null,'metal',80,TWO,12);
    const thrust=k.primitive('T01:thrust',()=>new T.LatheGeometry(
      [[.117,.218],[.137,.218],[.137,.225],[.117,.225],[.117,.218]].map(([r,z])=>new T.Vector2(r,z)),80));
    b.shape(thrust,0,0,0,1,1,1,C.steel,axis,'metal');
    // Engraved scale and the two end points of the lever sweep.
    for(let i=0;i<=30;i++){
      const a=spin*i/30,d=.211;
      if(i<4)continue;
      b.cube(d*Math.cos(a),d*Math.sin(a),.1436,i%5?.014:.028,i%5?.002:.005,.0012,
        i===30?C.orange:C.ivory,[0,0,a]);
    }
    for(let j=0;j<9;j++)b.cube(.196+j*.017,.163,.144,.007,.032,.002,
      j===8?C.orange:C.ivory,[0,0,-.39]);
    b.cube(.082,-.185,.149,.238,.052,.012,C.ink,null,'rubber');
    b.text('01',.291,-.184,.144,.049,C.ivory);
    for(let j=0;j<64;j++){
      const u=wear()*.638-.21,v=(wear()>.5?1:-1)*(.222+.017*wear());
      b.cube(u,v,.1433,.002+.009*wear(),.0006+.0012*wear(),.0006,C.foam,[0,0,(wear()-.5)*.53]);
    }
  });
  part('keeper',b=>{
    b.cube((stop+.439)*.5,0,.184,.439-stop,.254,.082,C.rim,null,'metal');
    b.cube(.397,0,.232,.051,.154,.014,C.dark);
    for(const s of [-1,1])socket(b,.397,s*.098,.225,.014);
    b.cube(.366,0,.226,.008,.086,.002,C.ochre);
  });
  part('slide guide',b=>{
    // The guide is hollow. 1.5 mm clearance per side, 3 mm under its bridges.
    for(const s of [-1,1]){
      b.cube(.224,s*.0475,.17,.206,.040,.054,C.steel,null,'metal');
      for(const u of [.145,.304])socket(b,u,s*.0475,.213,.012);
    }
    for(const u of [.145,.304]){
      b.cube(u,0,.205,.037,.133,.016,C.rim,null,'metal');
      b.cube(u,0,.2136,.009,.056,.0012,C.ochre);
    }
  });
  const tongue=part('tongue',b=>{
    b.cube(stop*.5,0,axial,stop,.052,.03,C.bright,null,'chrome');
    b.cube(.273,0,.1947,.119,.013,.0014,C.orange);
    for(const s of [-1,1])b.cube(seat+s*(followerR+.007),.081,.179,.014,.11,.030,C.rim,null,'metal');
    b.cube(seat,.143,.179,.052,.014,.03,C.steel,null,'metal');
  });
  const follower=part('cam follower',b=>{
    b.drum(0,0,.192,followerR,.066,C.ochre,axis,'metal',48);
    b.drum(0,0,.206,.017,.011,C.rim,axis,'metal',32);
  });
  const disk=part('eccentric',b=>{
    b.drum(0,0,.235,.119,.020,C.steel,axis,'metal',80);
    b.drum(0,0,.26,.100,.03,C.orange,axis,'paint',72);
    for(let i=1;i<12;i++){
      const a=i*TWO/12;
      b.cube(.115*Math.cos(a),.115*Math.sin(a),.246,.006,.008,.002,C.ivory,[0,0,a]);
    }
  });
  const handle=part('hand lever',b=>{
    b.cube(.198,0,.261,.196,.083,.032,C.orange);
    b.cube(.237,0,.287,.121,.064,.020,C.black,null,'rubber');
    for(let i=0;i<6;i++)b.cube(.19+i*.019,0,.299,.005,.055,.004,C.steel,null,'metal');
    for(const s of [-1,1]){
      b.cube(.141,s*.027,.2777,.052,.003,.0014,C.ochre);
      for(let j=0;j<18;j++)b.cube(.126+.144*wear(),s*(.029+.005*wear()),.2774,
        .001+.008*wear(),.001,.0008,C.rim,[0,0,wear()-.5]);
    }
    socket(b,.145,0,.277,.014);
  });
  part('bezel',b=>{
    // The immobile front cap is centred on the bearing, ahead of the handle.
    b.drum(0,0,.2925,.097,.035,C.dark,axis,'metal',88);
    b.ring(0,0,.310,.0945,.004,C.rim,null,'chrome',96,TWO,12);
    b.ring(0,0,.294,.097,.0015,C.ochre,null,'paint',72);
  });
  const shape=k.primitive('T01:mirror',()=>{
    const g=new T.SphereGeometry(radius,112,32,0,TWO,0,latchSpec.halfAngle).rotateX(Q);
    // Use the actual pole vertex, not the rounded centre of a bounding sphere.
    return g.translate(0,0,-g.attributes.position.getZ(0));
  });
  const mat=k.mats.latchMirror=new T.MeshStandardMaterial({color:0xe6ecec,metalness:1,roughness:.041});
  const face=new T.Mesh(shape,mat);face.name='T01 • polished face';face.position.z=capZ;
  face.castShadow=face.receiveShadow=true;root.add(face);
  const led=c=>b=>{for(let i=0;i<7;i++)b.cube(.082+(i-3)*.031,-.185,.158,.028,.031,.006,c,null,'light')};
  const green=part('latched',led(C.ok)),amber=part('released',led(C.warn));
  // A directed reprise may supply a local clock. There is no internal
  // toggle: seeking either way is solely a function of the current sample.
  return (day,seconds,options={})=>{
    const p=latchPose(options.latchSeconds??seconds);
    root.userData.latch=p;
    handle.rotation.z=p.lever;disk.rotation.z=p.crank;
    follower.position.set(p.px,p.py,0);tongue.position.x=-p.gap;
    handle.userData.locked=green.visible=p.locked;amber.visible=!p.locked;
  };
}
