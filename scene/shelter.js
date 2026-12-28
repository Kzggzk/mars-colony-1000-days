// Synthetic survey and fit-out. Elevations are authored metre-scale assumptions.
// Removing the front envelope exposes the same shaft, rails, service riser and
// vessel. The conceptual shelter contributes no permanent beds to the ledger.
import {C,Q,PI,TWO,seeded,smooth,clamp} from './kit.js';
import {airlock,plaque,casing} from './habitat.js';
import {layout} from './layout.js';
export const shelterSpec=Object.freeze({
  cutRadius:13.32,shaftX:-3.07,shaftZ:.63,shaftRadius:1.886,deckY:-7.47,baseY:-8.52,
  capsuleY:-5.91,capsuleX:4.87,capsuleZ:.63,capsuleR:2.145,capsuleLength:7.29
});
export function shelterPose(phase){
  const p=clamp(phase);
  return {
    car:-.414+(shelterSpec.deckY+.414)*smooth((p-.072)/.489),
    stroke:.974*smooth((p-.512)/.297),
    contact:p>=.809,
    ready:p>=.934
  };
}
// Fractured, stratified basalt blocks. Each prototype has its own bedding
// inclination and chisel plane; smaller fragments occupy the skirt of each fan.
function basalt(k,index){
  return k.primitive('B:basalt:'+index,()=>{
    const T=k.T,rnd=seeded(41321+761*index),N=9+index%3;
    const coords=[],idx=[],profile=[[-.83,.57],[-.42,.99],[-.19,1],[-.098,.93],[-.036,.968],[.39,.863],[.447,.782],[.506,.821],[.766,.524],[.901,.246]];
    const wobble=Array.from({length:N},()=>.817+.39*rnd()),dip=(rnd()-.5)*.551;
    for(let j=0;j<profile.length;j++)for(let i=0;i<N;i++){
      const t=i*TWO/N+.014*Math.sin(i*4.74+j*.67),r=wobble[i]*profile[j][1];
      const x=Math.sin(t)*r,z=Math.cos(t)*r;
      const y=profile[j][0]+dip*x+.059*Math.sin(i*3.84+index)+.037*rnd();
      coords.push(x,y,z);
      if(j+1<profile.length){
        const a=j*N+i,b=j*N+(i+1)%N;idx.push(a,b,a+N,b,b+N,a+N);
      }
    }
    const start=(profile.length-1)*N;
    for(let i=1;i<N-1;i++)idx.push(start,start+i,start+i+1,0,i+1,i);
    const raw=new T.BufferGeometry();
    raw.setAttribute('position',new T.Float32BufferAttribute(coords,3));raw.setIndex(idx);
    const stone=raw.toNonIndexed();raw.dispose();stone.computeVertexNormals();return stone;
  });
}
function fans(k,b,rnd){
  const T=k.T,palette=[0x80543d,0x704935,0x87533f,0x624338,0x593c32,0x90573d];
  const small=k.primitive('B:chips',()=>new T.IcosahedronGeometry(1,0));
  for(const [cx,cz,ax,az,height] of [[-8.29,-2.16,1.926,4.27,1.94],[-6.12,5.12,2.864,1.64,1.067],[6.741,3.08,1.91,3.46,1.35],[5.948,-6.785,3.044,1.85,.976]]){
    for(let j=0;j<72;j++){
      const q=rnd()*TWO,r=Math.sqrt(rnd())*(j<10?.906:1.51);
      const x=cx+Math.sin(q)*r*ax,z=cz+Math.cos(q)*r*az;
      if(Math.hypot(x,z)>12.811||x<6.2&&x>1.687&&z<-.53&&z>-4.68||Math.abs(x)<3.389&&z>2.013||Math.hypot(x+3.07,z-.63)<4.183)continue;
      const s=j<10?(1.47-.69*r)*(.774+.578*rnd()):(.023+.561*rnd()**3)*(1.693-r*.71);
      const h=s*height*(.31+rnd()*.617);
      b.shape(j<20?basalt(k,j%7):small,x,-.089+h*.157,z,s*(.979+rnd()*.49),h,s*(.698+rnd()*.36),palette[(rnd()*6)|0],[.146*rnd(),rnd()*TWO,.233*rnd()],'rubber');
    }
  }
}
function stoneFaces(k,section,id){
  const T=k.T,R=shelterSpec.cutRadius;
  const rnd=seeded(99021+parseInt(id.slice(1)));
  const geo=new T.BufferGeometry(),pos=[],colors=[],indices=[],color=new T.Color();
  const M=84;
  const layers=[.061,-.331,-.511,-1.036,-1.294,-1.724,-1.98,-2.097,-2.81,-3.896,-4.047,-4.449,-4.687,-5.823,-6.38,-6.72,-7.215,-7.985,-8.85,-9.3];
  const basalt=[0x8e5742,0x774b3c,0x643b32,0x975943,0x5a3b36,0x734331,0x4b322b,0x753f30,0x643d30,0x462d27,0x764233,0x4b3630,0x472c26,0x593428,0x6b3c2c,0x47302b,0x38241f,0x6b4133,0x402d26,0x31241d];
  for(let j=0;j<layers.length;j++)for(let i=0;i<M;i++){
    const q=i*TWO/M;
    const scallop=.33*Math.sin(q*5)+.2*Math.cos(q*7)+.157*Math.sin(q*11);
    const r=j===0?R+.21:R-.611+scallop+Math.sin(j*2.603)*.143+(rnd()-.5)*.48;
    const elev=j===0?layers[j]:layers[j]+.112*Math.sin(q*4)+.19*Math.sin(q*2)+.067*(rnd()-.5);
    pos.push(r*Math.sin(q),elev,r*Math.cos(q));
    color.setHex(basalt[j]).multiplyScalar(.86+.21*rnd());
    colors.push(color.r,color.g,color.b);
    if(j<layers.length-1){
      const a=j*M+i,b=j*M+(i+1)%M;
      indices.push(a,b,a+M,b,b+M,a+M);
    }
  }
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  geo.setIndex(indices);geo.computeVertexNormals();
  const mesh=new T.Mesh(geo,k.mats.terrain);mesh.receiveShadow=true;mesh.name='Basalt • exposed section';
  k.pool.add(geo);section.add(mesh);
  const b=k.batch(section);
  b.drum(0,-9.341,0,R,.694,0x342722,null,'rubber',72);
  b.ring(0,.061,0,R+.057,.082,0x815243,[Q,0,0],'rubber',72);
  const block=k.primitive('B:talus',()=>new T.DodecahedronGeometry(1,0));
  for(let j=0;j<170;j++){
    const a=rnd()*TWO,r=10.78+rnd()*1.63,s=.082+rnd()*.62;
    b.shape(block,r*Math.cos(a),-8.993,r*Math.sin(a),s*1.3,s*.91,s,basalt[9+(j%8)],[rnd(),rnd(),rnd()],'rubber');
  }
  // Rear abutments and a visible intrusion behind the shaft support the surface
  // catwalk. No part of the upper landing is left hovering over the opening.
  for(let i=0;i<17;i++){
    const x=-9.2+i*1.12,z=-5.33-2.16*rnd(),r=1.23+.71*rnd();
    b.drum(x,-4.614,z,r,8.769,basalt[(i+2)%10],null,'rubber',7,.664);
    for(let j=0;j<3;j++)b.drum(x,-2.86-j*2.1,z,r*(.835+j*.07),.18,basalt[(i+j+5)%12],null,'rubber',7);
  }
  b.flush();
}
function topworks(k,rec,root){
  const {id}=rec,{shaftX:x,shaftZ:z}=shelterSpec;
  const outer=k.group(root);outer.name='B • removable upper enclosure';
  const b=k.batch(outer),a=k.batch(root);
  const T=k.T,rnd=seeded(18341+parseInt(id.slice(1)));
  fans(k,b,rnd);
  b.drum(x,1.589,z,3.938,3.021,C.steel,null,'paint',12);
  b.drum(x,.463,z,4.067,.454,C.dark,null,'paint',12);
  b.drum(x,2.857,z,4.05,.278,C.orange,null,'paint',12);
  b.drum(x,3.398,z,4.072,.891,C.ivory,null,'paint',12,.737);
  b.drum(x,3.948,z,3.101,.214,C.dark,null,'paint',12);
  b.drum(x,4.144,z,2.744,.227,C.ceramic,null,'paint',12);
  b.drum(x,4.259,z,1.876,.106,C.dark,null,'paint',24);
  b.drum(x,4.338,z,1.652,.086,C.ivory,null,'paint',24);
  for(let j=0;j<8;j++){
    const q=j*PI/4;
    b.cube(x+1.523*Math.sin(q),4.418,z+1.523*Math.cos(q),.177,.098,.406,C.steel,[0,q,0]);
    b.drum(x+1.531*Math.sin(q),4.486,z+1.531*Math.cos(q),.069,.041,C.orange,null,'paint',6);
  }
  b.cube(x,4.408,z,1.914,.057,.264,C.orange);b.cube(x,4.41,z,.275,.056,1.911,C.orange);
  for(let j=0;j<12;j++){
    const q=j*TWO/12,dx=Math.sin(q),dz=Math.cos(q);
    b.cube(x+dx*3.932,1.532,z+dz*3.932,.187,2.848,.164,C.rim,[0,q,0]);
    b.drum(x+2.866*dx,4.108,z+2.866*dz,.095,.157,C.orange,null,'paint',6);
    if(j!==1&&j!==2){
      const a=q+PI/12;
      b.cube(x+3.819*Math.sin(a),1.965,z+3.819*Math.cos(a),1.232,.467,.132,C.dark,[0,a,0]);
      b.cube(x+3.899*Math.sin(a),1.965,z+3.899*Math.cos(a),1.077,.296,.046,0x386676,[0,a,0],'window');
    }
  }
  b.cube(0,1.665,3.452,3.518,3.083,4.639,C.ivory);
  b.cube(0,3.143,3.477,3.625,.308,4.749,C.dark);
  for(const q of [1.843,2.898,3.953])b.cube(0,1.653,q,3.661,3.394,.128,C.orange);
  const lock=airlock(k,outer,id,b,6.75,C.orange);
  plaque(b,id,0,3.479,6.726,1.205,C.orange);
  b.cube(0,3.821,6.567,1.551,.613,.227,C.dark);
  b.cube(0,3.988,6.658,1.369,.251,.129,C.steel);
  for(let i=0;i<4;i++){
    const x0=i*.683-1.024;
    b.cube(x0,3.36,3.931,.123,.144,4.529,C.steel);
  }
  for(const xx of [-1.84,1.84]){
    b.cube(xx,2.366,4.894,.152,.77,1.659,C.steel);
    for(let i=0;i<7;i++)b.cube(xx*1.048,2.352,4.21+i*.221,.091,.612,.105,C.dark,[.21,0,0]);
  }
  // Two separate large-bore ducts on the southern face of the service stack.
  for(const q of [2.78,4.94]){
    a.drum(q,2.158,-3.22,.756,4.295,C.ivory,null,'paint',20);
    for(const y of [.55,2.349,3.647])a.drum(q,y,-3.22,.806,.187,C.dark,null,'paint',20);
    a.drum(q,4.299,-3.22,.839,.681,C.dark,null,'paint',20);
    for(let i=0;i<4;i++)a.drum(q,4.089+i*.131,-3.22,.88,.064,C.rim,null,'paint',20);
    a.drum(q,4.721,-3.22,.952,.211,C.ochre,null,'paint',20,.71);
    a.pipe([q,1.383,-3.22],[q,1.383,-1.192],.303,C.deep,'paint',12);
    a.pipe([q,1.383,-1.192],[q,.074,-1.192],.303,C.deep,'paint',12);
    a.ball(q,1.383,-1.192,.309,.32,.31,C.mint,null,'paint',12);
  }
  a.cube(3.868,.145,-2.591,4.185,.371,3.821,C.dark);
  a.cube(3.82,.392,-2.636,4.041,.126,3.892,C.steel);
  for(const dx of [-1,1]){
    a.cube(x+dx*1.416,1.753,z-3.673,.218,3.888,.213,C.dark);
    a.drum(x+dx*1.416,3.618,z-3.673,.22,.307,C.ochre,null,'paint',12);
  }
  plaque(a,id,x,2.863,z-3.576,3.312,C.orange);
  // Stand-off power connection sits at the end of the same physical supply run.
  casing(a,0,.754,-10.67,2.523,1.489,1.367,C.ochre);
  a.pipe([0,.301,-10.15],[0,.301,-3.448],.179,C.dark);
  a.pipe([0,.56,-10.15],[0,.56,-3.448],.071,C.ochre);
  casing(a,0,.756,-3.459,1.313,1.415,.807,C.ochre);
  a.cube(0,.118,-6.908,.751,.286,6.738,C.dark);
  a.pipe([-.245,.757,-3.342],[-1.662,.757,-3.342],.118,C.steel);
  a.pipe([.247,.757,-3.341],[2.319,.757,-3.341],.118,C.steel);
  a.pipe([-1.662,.757,-3.342],[-1.662,.059,-3.342],.118,C.steel);
  a.cube(x,2.113,z-3.611,2.91,.243,.196,C.dark);
  for(const zz of [-9.511,-7.521,-5.37])a.cube(0,.246,zz,.623,.531,.197,C.steel);
  a.flush();b.flush();
  return {outer,lock};
}
function shaft(k,sub){
  const {shaftX:x,shaftZ:z,shaftRadius:r,deckY:y,baseY:floor}=shelterSpec;
  const b=k.batch(sub),T=k.T;
  const shell=k.primitive('B:shaft-liner',()=>new T.CylinderGeometry(1,1,1,32,1,true,PI*.81,PI*.944));
  b.shape(shell,x,-3.998,z,r,8.184,r,0x536468,null,'foliage');
  const annulus=k.primitive('B:landing',()=>new T.RingGeometry(1.856,3.986,48,1,.686,PI*1.056));
  b.shape(annulus,x,.087,z,1,1,1,C.steel,[-Q,0,0],'foliage');
  // Radial supports under the cut deck and a painted exposed edge at each end.
  const low=.686,high=low+PI*1.056;
  const fascia=k.primitive('B:landing-fascia',()=>new T.CylinderGeometry(1,1,1,48,1,true,low+Q,high-low));
  b.shape(fascia,x,-.065,z,3.98,.301,3.98,C.steel,null,'foliage');
  for(let i=0;i<=10;i++){
    const q=low+(high-low)*i/10,dx=Math.cos(q),dz=-Math.sin(q);
    const a=(rr,h)=>[x+rr*dx,h,z+rr*dz];
    b.strut(a(1.849,-.126),a(3.989,-.126),.191,C.dark);
    b.strut(a(1.875,-1.624),a(3.911,-.157),.158,C.steel);
    b.strut(a(1.875,-.954),a(3.094,-.141),.099,C.ochre);
    b.drum(x+3.732*dx,.126,z+3.732*dz,.102,.047,C.steel,null,'metal',6);
    if(i>0&&i<10){
      const last=q-(high-low)*.1;
      b.pipe(a(3.93,.089),a(3.93,.722),.039,C.dark);
      if(i>1)for(const h of [.419,.733])b.pipe(a(3.93,h),[x+3.93*Math.cos(last),h,z-3.93*Math.sin(last)],.028,C.ochre);
    }
    if(i===0||i===10){
      for(let j=0;j<13;j++){
        const r0=1.901+j*.155;
        b.cube(x+r0*dx,.018,z+r0*dz,.153,.261,.242,j%2?C.dark:C.ochre,[0,q,0]);
      }
    }
  }
  b.ring(x,.109,z,3.852,.042,C.ochre,[-Q,0,.686],'paint',48,PI*1.056);
  b.drum(x,floor-.083,z,3.267,.783,C.dark,null,'paint',24);
  // Recess the bottom stop by the complete 299 mm height of the moving
  // carriage. Its underside lands on the platen, flush with the outer apron.
  const stop=k.group(sub,x,y-.299,z),platen=k.batch(stop);
  stop.name='B • lower bearing';
  platen.drum(0,-.275,0,2.26,.55,C.rim,null,'paint',36);
  platen.flush();
  const apron=k.primitive('B:apron',()=>new T.RingGeometry(1.549,2.26,36));
  const rim=k.primitive('B:apron-rim',()=>new T.CylinderGeometry(1,1,1,36,1,true));
  b.shape(apron,x,y,z,1,1,1,C.steel,[-Q,0,0]);
  for(const rr of [1.549,2.26])b.shape(rim,x,y-.1495,z,rr,.299,rr,C.rim,null,'foliage');
  b.ring(x,y+.009,z,1.566,.021,C.ochre,[Q,0,0],'paint',36);
  for(const a of [-1.361,-.672,.13,.924,1.845,2.65]){
    const dx=Math.cos(a),dz=-Math.sin(a);
    b.cube(x+dx*r,-4.112,z+dz*r,.137,8.572,.132,C.rim,[0,a,0]);
  }
  for(const h of [-7.74,-6.053,-4.366,-2.679,-.992,.075]){
    b.ring(x,h,z,r,.127,h===.075||h===-7.74?C.orange:C.ivory,[Q,0,0],'paint',36);
    b.ring(x,h-.142,z,r+.024,.043,C.steel,[Q,0,0],'metal',36);
  }
  for(const h of [-7.42,-4.685,-1.941]){
    b.ring(x,h,z,r+.017,.031,C.ochre,[Q,0,0],'paint',36);
  }
  b.cube(x-1.422,-3.422,z+.565,.092,8.601,.125,C.ochre);
  b.cube(x-1.422,-3.422,z-.272,.092,8.601,.125,C.ochre);
  for(let j=0;j<25;j++)b.pipe([x-1.422,y+.194+j*.331,z-.273],[x-1.422,y+.194+j*.331,z+.564],.041,C.rim,'metal',8);
  const ways=k.group(sub,x,0,z),guide=k.batch(ways);ways.name='B • guide faces';
  for(const dx of [-.846,.846]){
    guide.cube(dx,-3.56,-1.18,.134,8.408,.14,C.steel);
    guide.cube(dx,-3.56,-1.088,.079,8.408,.044,C.ochre);
    for(const h of [-7.377,-6.053,-4.366,-2.679,-.992,.075]){
      b.cube(x+dx,h,z-1.427,.154,.148,.455,C.steel);
    }
  }
  guide.flush();
  const lift=k.group(sub,x,0,z),car=k.batch(lift);lift.name='B • guide platform';
  car.cube(0,-.152,0,2.075,.294,1.835,C.orange);
  // Sliding shoes back onto the guide faces at local z = -1.066 m.
  for(const dx of [-.846,.846])car.cube(dx,-.14,-.98725,.142,.204,.1575,C.rim);
  car.cube(0,.007,0,2.061,.035,1.82,C.dark);
  for(const dx of [-.919,.919]){
    for(const dz of [-.786,.774])car.cube(dx,.473,dz,.081,.964,.077,C.ochre);
    car.cube(dx,.944,0,.066,.081,1.679,C.ochre);
    car.cube(dx,.503,0,.053,.063,1.679,C.ivory);
  }
  for(let j=-4;j<=4;j++)car.cube(j*.221,.034,0,.058,.015,1.673,C.rim);
  car.cube(0,1.008,-.783,1.922,.097,.109,C.ochre);
  car.cube(0,-.145,.951,2.083,.206,.094,0xffb321,null,'light');
  for(const side of [-1,1]){
    car.cube(side*1.047,-.138,0,.063,.19,1.85,0xffb321,null,'light');
    car.cube(side*.916,.515,.783,.109,.827,.097,0xffca48,null,'light');
    car.cube(side*.914,.941,0,.112,.106,1.721,0xffa72d,null,'light');
  }
  for(let j=0;j<7;j++)car.cube(-.894+j*.298,-.143,1.011,.118,.152,.029,C.dark,[0,0,.47]);
  car.cube(0,.947,.792,1.948,.11,.119,C.ochre);
  car.cube(0,.947,.855,1.661,.073,.03,C.hot,null,'light');
  car.flush();
  // Upper rock anchors, steel legs and the gallery floor.
  b.cube(.557,-8.781,.142,19.08,.613,7.707,0x534942);
  b.cube(.514,-8.409,.107,18.892,.133,7.577,C.dark);
  for(let i=0;i<5;i++)b.cube(1.1+i*1.787,-8.244,.622,.213,.319,5.854,C.steel);
  for(const xx of [2.092,5.621])for(const zz of [-3.925,-1.05]){
    b.cube(xx,-4.237,zz,.212,8.514,.219,C.steel);
    b.cube(xx,-.116,zz,.393,.217,.401,C.ochre);
  }
  for(let i=0;i<4;i++){
    const h=-.253-i*1.929;
    b.strut([2.092,h,-3.925],[5.621,h-1.897,-3.925],.138,C.rim);
    b.strut([5.621,h,-3.925],[2.092,h-1.897,-3.925],.132,C.rim);
  }
  for(const xx of [2.78,4.94]){
    b.pipe([xx,.149,-3.22],[xx,-4.868,-3.22],.382,C.ivory,'paint',16);
    b.pipe([xx,-4.868,-3.22],[xx,-4.868,-.913],.382,C.ivory,'paint',16);
    b.ball(xx,-4.868,-3.22,.398,.402,.397,C.steel);
    b.pipe([xx,.136,-1.192],[xx,-4.918,-1.192],.301,C.deep,'paint',12);
    b.pipe([xx,-4.918,-1.192],[xx,-4.918,-.62],.301,C.deep,'paint',12);
    for(const y of [-.963,-2.644,-4.318])b.drum(xx,y,-3.22,.422,.144,C.dark,null,'paint',16);
  }
  for(const xx of [-.89,.89])b.cube(xx,-4.016,-10.655,.271,8.303,.311,C.steel);
  b.cube(0,-4.655,-10.655,2.716,8.148,1.402,0x534239);
  b.cube(0,-.27,-10.655,2.936,.556,1.741,C.steel);
  for(const zz of [-9.511,-7.521,-5.37]){
    b.cube(0,-4.234,zz,.393,8.436,.418,C.dark);
    b.cube(0,-.158,zz,.829,.274,.719,C.steel);
  }
  b.cube(0,-4.086,-3.419,.734,8.097,.533,C.steel);
  b.pipe([.103,.148,-3.093],[.103,-5.558,-3.093],.116,C.ochre);
  b.pipe([.103,-5.558,-3.093],[.103,-5.558,-1.934],.116,C.ochre);
  b.pipe([.103,-5.558,-1.934],[1.863,-5.558,-1.934],.116,C.ochre);
  b.pipe([1.863,-5.558,-1.934],[1.863,-5.558,-1.325],.116,C.ochre);
  for(const xx of [.103,1.863])b.ball(xx,-5.558,-1.934,.127,.127,.127,C.steel);
  b.pipe([-1.664,.075,-3.342],[-1.664,-2.269,-3.342],.114,C.steel);
  b.pipe([-1.664,-2.269,-3.342],[-1.664,-2.269,.173],.114,C.steel);
  b.flush();
  return lift;
}
function chamber(k,sub,id){
  const {capsuleX:x,capsuleY:y,capsuleZ:z,capsuleR:r,capsuleLength:l}=shelterSpec;
  const b=k.batch(sub),T=k.T;
  const skin=k.primitive('B:liner',()=>new T.CylinderGeometry(1,1,1,40,1,true,.297,3.942));
  b.shape(skin,x,y,z,r,l,r,C.ivory,[0,0,-Q],'foliage');
  for(const sx of [-1,1]){
    const xx=x+sx*l*.5;
    b.drum(xx,y,z,r+.062,.317,C.steel,[0,0,Q],'paint',32);
    b.drum(xx+sx*.192,y,z,r*.932,.121,C.ivory,[0,0,Q],'paint',32);
    b.drum(xx+sx*.28,y,z,1.432,.197,C.dark,[0,0,Q],'paint',32);
    b.drum(xx+sx*.413,y,z,1.164,.136,C.mint,[0,0,Q],'paint',32);
  }
  b.cube(x,-7.517,z,l,.157,2.935,C.dark);
  b.cube(x,-7.416,z,l,.06,2.763,C.steel);
  for(let j=0;j<7;j++){
    const xx=x-l*.5+l*j/6;
    b.ring(xx,y,z,r+.065,.109,j%3===0?C.orange:C.steel,[0,Q,0],'paint',40);
    b.ring(xx,y,z,r+.053,.04,C.ivory,[0,Q,0],'paint',40);
    b.cube(xx,-8.191,z,.272,.459,1.936,C.dark);
    if(j>0&&j<6){
      b.cube(xx,-6.898,z-.885,.869,.859,.749,C.deep);
      b.cube(xx,-6.842,z-.56,.854,.158,.527,C.ivory);
      b.cube(xx,-6.237,z-1.199,.817,1.226,.155,C.mint,[-.115,0,0]);
      b.cube(xx,-5.632,z-1.187,.694,.219,.284,C.ivory);
      b.cube(xx,-7.316,z+.824,.91,.032,.101,C.ochre);
    }
  }
  b.cube(x,-4.784,z-1.059,6.89,.106,.184,C.rim);
  b.cube(x,-4.846,z-1.059,6.701,.072,.106,C.hot,null,'light');
  b.cube(x,-6.773,z+1.434,l,.101,.115,C.ochre);
  b.cube(x,-6.275,z+1.809,l,.074,.086,C.ochre);
  b.cube(x,-6.55,z+1.984,7.03,.239,.174,C.dark);
  b.cube(x,-5.966,z-1.412,6.859,.132,.146,C.ochre);
  // Forward structural saddle. The ID and its backing sit entirely ahead of
  // the pressure ribs and stay visible from either end of the gallery.
  for(const sx of [-1,1]){
    const xx=x+sx*l/6;
    b.cube(xx,-7.841,z+1.847,.214,1.127,.317,C.steel);
    b.cube(xx,-8.304,z+1.831,.544,.181,.634,C.dark);
    b.strut([xx,-8.273,z+1.877],[xx,-7.943,z+1.045],.139,C.ochre);
  }
  b.cube(x,-7.534,z+1.957,2.862,1.066,.215,C.steel);
  plaque(b,id,x,-7.534,z+2.101,2.371,C.orange);
  for(const xx of [x-1.305,x+1.305])for(const h of [-7.177,-7.914]){
    b.drum(xx,h,z+2.093,.069,.079,C.dark,[Q,0,0],'paint',6);
  }
  b.drum(-1.124,y,z,1.212,1.527,0x435156,[0,0,Q],'paint',32);
  for(const xx of [-1.331,-1.122,-.692])b.drum(xx,y,z,1.251,.097,C.ceramic,[0,0,Q],'paint',32);
  b.drum(-.598,y,z,1.255,.053,C.ochre,[0,0,Q],'paint',32);
  for(let j=0;j<8;j++){
    const q=j*TWO/8;
    b.cube(-.947,y+1.221*Math.sin(q),z+1.221*Math.cos(q),.476,.182,.095,C.ivory,[-q,0,0]);
    b.cube(-.947,y+1.277*Math.sin(q),z+1.277*Math.cos(q),.298,.098,.032,C.orange,[-q,0,0]);
  }
  b.drum(-.433,y,z,1.321,.149,C.orange,[0,0,Q],'paint',24);
  b.drum(.846,y,z,1.348,.187,C.ceramic,[0,0,Q],'paint',32);
  b.ring(.814,y,z,1.35,.063,C.ochre,[0,Q,0],'paint',32);
  b.cube(.869,y,z+1.403,.422,.704,.138,C.dark);
  b.cube(.869,y,z+1.486,.294,.5,.046,C.black);
  const collar=k.group(sub),c=k.batch(collar);collar.name='B • transfer collar';
  c.drum(-1.097,y,z,1.122,1.734,C.ivory,[0,0,Q],'paint',24);
  c.drum(-.322,y,z,1.267,.166,C.orange,[0,0,Q],'paint',32);
  c.ring(-.315,y,z,1.26,.052,0xffa827,[0,Q,0],'light',32);
  c.drum(-.428,y,z,1.209,.064,C.dark,[0,0,Q],'paint',32);
  for(let j=0;j<5;j++)c.drum(-.552-j*.176,y,z,1.136,.053,C.steel,[0,0,Q],'metal',24);
  // The sleeve end at x = -0.230 travels 0.974 m to the mating land at
  // x = 0.744. The visible safety ring stays 9 mm behind that contact plane.
  for(let j=0;j<10;j++){
    const a=j*TWO/10;
    c.drum(-.331,y+1.148*Math.sin(a),z+1.148*Math.cos(a),.056,.179,C.rim,[0,0,Q],'metal',6);
  }
  c.flush();b.flush();
  const seat=signal(k,sub,.869,y+.104,z+1.522,.232);
  const latch=signal(k,sub,.869,y-.104,z+1.522,.232);
  return {collar,seat,latch};
}
function signal(k,parent,x,y,z,w=.368){
  const lamps=[C.warn,C.ok].map(color=>{
    const g=k.group(parent,x,y,z),b=k.batch(g);
    b.cube(0,0,0,w,.145,.115,color,null,'light');b.flush();return g;
  });
  return isReady=>{lamps[0].visible=!isReady;lamps[1].visible=isReady};
}
export function shelter(k,rec,root,cavity){
  const sub=k.group(root),{outer,lock}=topworks(k,rec,root),{x,z}=layout[rec.id];
  sub.name='B • underground pressure corridor';sub.visible=false;
  stoneFaces(k,sub,rec.id);
  const lift=shaft(k,sub),{collar,seat,latch}=chamber(k,sub,rec.id);
  const shaftBars=Array.from({length:5},(_,i)=>signal(k,sub,-3.07,.075-1.687*i,2.565,.77));
  const galleryBars=Array.from({length:6},(_,i)=>signal(k,sub,1.867+i*1.21,-6.55,2.688,.787));
  const gate=signal(k,root,-3.07,2.098,-2.933,2.318);
  const top=signal(k,outer,0,3.989,6.745,1.185);
  const update=(day,seconds,options)=>{
    const phase=day.sol===rec.sol?options.phase:1;
    const pose=shelterPose(phase);
    sub.visible=!!options.cut;outer.visible=!sub.visible;
    if(sub.visible)cavity.value.set(x,z,shelterSpec.cutRadius);
    lift.position.y=pose.car;collar.position.x=pose.stroke;
    seat(pose.contact);latch(pose.ready);
    gate(pose.ready);top(pose.ready);lock(day,seconds,options);
    shaftBars.forEach((show,i)=>show(phase>=.087+.102*i));
    galleryBars.forEach((show,i)=>show(phase>=.812+.024*i));
    root.userData.shelter={...pose,section:sub.visible};
  };
  update.reset=()=>{
    sub.visible=false;outer.visible=true;
    delete root.userData.shelter;
  };
  return update;
}
