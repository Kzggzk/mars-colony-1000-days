import {C,PI,Q,TWO} from './kit.js';

// L04 has a dedicated sample examination bay. The cases and optical bench
// are props, not measures of scientific output or new stores in the ledger.
export function labBench(k,parent,exterior){
  const room=k.group(parent),b=k.batch(room),T=k.T;
  room.name='L04 • optical bench';
  const rear=k.primitive('L04:liner',()=>new T.CylinderGeometry(1,1,1,36,1,true,Q,Q+.727));
  b.shape(rear,0,3.052,0,2.975,13.916,2.975,C.ivory,[0,0,Q],'foliage');
  b.cube(0,5.978,.038,13.917,.118,.11,C.mint);
  for(const x of [-6.671,-4.25,-1.91,1.91,4.25,6.671]){
    for(let i=0;i<14;i++){
      const at=j=>[x,3.052+2.921*Math.sin(-.748+j*(Q+.748)/14),-2.921*Math.cos(-.748+j*(Q+.748)/14)];
      b.strut(at(i),at(i+1),.139,C.steel);
    }
  }
  for(const s of [-1,1]){
    // Bench top is exactly 2.029 m above datum, 1 m above the cabin floor.
    const desk=s*4.398;
    b.cube(desk,1.970,-.413,4.593,.118,1.476,C.dark);
    b.cube(desk,1.958,.331,4.386,.035,.019,C.mint);
    for(const x of [desk-1.975,desk+1.975])for(const z of [-.972,.133]){
      b.cube(x,1.470,z,.151,.882,.151,C.steel);
      b.cube(x,1.069,z,.289,.08,.291,C.ink);
    }
    b.cube(desk,1.196,-.421,4.353,.074,.952,C.steel);
    for(const i of [-1,0,1]){
      const x=desk+i*1.209;
      b.cube(x,1.556,-.319,1.162,.646,.945,C.ivory);
      b.cube(x,1.571,.168,1.064,.464,.04,C.dark);
      b.cube(x,1.647,.214,.379,.097,.064,C.rim);
      b.cube(x+.396,1.45,.194,.128,.084,.021,C.orange);
    }
    b.cube(desk,1.351,-1.774,4.537,.644,.72,C.steel);
    b.cube(desk,4.101,-1.774,4.537,.179,.72,C.deep);
    b.cube(desk,4.081,-1.401,4.317,.049,.037,C.bright,null,'light');
    for(const x of [desk-2.144,desk+2.144]){
      b.cube(x,2.84225,-1.818,.145,2.3385,.185,C.dark);
      b.cube(x,3.857,-1.718,.151,.224,.029,C.ochre);
    }
    // Individually capped core tubes with two shock-retaining crossbars.
    for(const z of [-1.897,-1.559])b.cube(desk,2.199,z,4.202,.082,.056,C.foam);
    for(let j=0;j<12;j++){
      const x=desk+(j-5.5)*.329;
      b.drum(x,2.019,-1.726,.112,.692,j%2?C.ceramic:C.foam,null,'paint',12);
      b.drum(x,2.421,-1.726,.121,.112,j%3?C.deep:C.orange,null,'paint',12);
    }
    for(const x of [desk-1.017,desk+1.017]){
      b.cube(x,3.198,-1.773,1.797,1.093,.39,C.dark);
      b.cube(x,3.198,-1.569,1.612,.897,.048,C.ink);
      b.cube(x,3.878,-1.773,.208,.267,.201,C.steel);
      b.cube(x,3.143,-1.539,1.474,.016,.021,C.steel);
      b.cube(x,3.175,-1.538,.014,.761,.021,C.steel);
      for(const rad of [.134,.272])b.ring(x,3.153,-1.522,rad,.009,C.ok,null,'light',32);
      for(const u of [-1,1])for(let j=0;j<5;j++){
        b.cube(x+u*.597,2.948+j*.106,-1.528,.196,.026,.019,j===1?C.hot:C.rim,null,'light');
      }
    }
    // Longitudinal section sill also receives the diagonal exterior bracing.
    b.cube(s*4.286,1.347,2.431,5.158,.636,.178,C.steel);
    b.cube(s*4.286,1.665,2.431,5.171,.039,.182,C.mint);
    for(const x of [s*2.5,s*5])b.cube(x,1.53,2.542,.251,.261,.101,C.dark);
  }
  for(const x of [-5.522,-3.274]){
    b.cube(x,2.083,-.341,1.312,.108,.959,C.steel);
    b.cube(x,2.725,-.702,.207,1.176,.166,C.ivory);
    b.cube(x,3.254,-.365,.318,.118,.603,C.ivory);
    b.drum(x,3.314,-.119,.187,.312,C.dark,null,'paint',22);
    b.drum(x,3.532,-.119,.162,.124,C.orange,null,'paint',22);
    b.drum(x,3.071,-.119,.135,.174,C.rim,null,'metal',22);
    b.drum(x,2.865,-.119,.091,.238,C.dark,null,'paint',22);
    b.drum(x,2.716,-.119,.114,.06,C.cool,null,'light',22);
    b.drum(x,2.193,-.119,.273,.112,C.ink,null,'paint',24);
    b.drum(x,2.277,-.119,.183,.056,C.rim,null,'metal',24);
    b.drum(x,2.397,-.119,.109,.184,C.stone,null,'rubber',9);
  }
  for(const x of [3.274,5.522]){
    b.drum(x,2.121,-.42,.567,.184,C.steel,null,'paint',32);
    b.drum(x,2.77,-.42,.478,1.114,C.cool,null,'glass',28);
    b.drum(x,3.406,-.42,.567,.158,C.deep,null,'paint',32);
    b.drum(x,3.569,-.42,.215,.168,C.rim,null,'metal',20);
    b.drum(x,3.713,-.42,.134,.12,C.ochre,null,'paint',16);
    b.drum(x,2.324,-.42,.319,.222,C.ink,null,'paint',18);
    b.drum(x,2.636,-.42,.19,.402,C.dust,null,'rubber',9);
    for(let j=0;j<4;j++){
      const q=PI/4+j*Q;
      b.drum(x+.52*Math.cos(q),2.77,-.42+.52*Math.sin(q),.024,1.114,C.rim,null,'metal',8);
    }
  }
  for(const x of [-1.154,1.154])b.cube(x,2.635,-1.802,.116,3.212,.179,C.steel);
  b.cube(0,3.655,-1.624,2.972,1.237,.19,C.ink);
  b.text('L04',0,3.81,-1.513,.442,C.bright,'light');
  b.text('OPTICS',0,3.321,-1.513,.212,C.ok,'light');
  // Low-profile radiator on the exterior follows the actual cabin crown.
  exterior.cube(-.374,6.102,0,2.819,.199,1.404,C.deep);
  for(let j=0;j<14;j++)exterior.cube(-1.607+.19*j,6.299,0,.066,.195,1.368,C.rim);
  b.flush();room.visible=false;return room;
}
