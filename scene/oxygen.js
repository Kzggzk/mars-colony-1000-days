// An illustrative compressor drive and a shared network instrument.
// The simulation reports one production total, never per-unit production.
import {C,Q,TWO,clamp,smooth} from './kit.js';
import {plaque} from './habitat.js';

export const compressorSpec=Object.freeze({
  x:1.70,y:2.10,z:3.86,offset:.18,stroke:.39,
  rate:24,first:1608,tripSpan:26,release:6,braked:16,
  restart:1680,resetSpan:15,close:5
});
export function compressorPose(rec,event,day,t,opt){
  const {first,rate,tripSpan,release,braked,restart,resetSpan,close,stroke}=compressorSpec;
  const offline=!!opt.offline,phase=clamp(opt.phase);
  const atTrip=offline&&day.sol===event?.start,atReset=!offline&&day.sol===event?.end+1;
  const integral=u=>u*u*u*(1-.5*u);
  const endBrake=(first+.5*braked)/rate,up=resetSpan-close;
  let elapsed=t,speed=1,open=0;
  if(offline){
    const f=atTrip?phase*tripSpan:tripSpan,u=clamp(f/braked);
    elapsed=(first+braked*(u-integral(u)))/rate;
    speed=1-smooth(u);open=smooth(f/release);
  }else if(atReset){
    const f=phase*resetSpan,u=clamp((f-close)/up);
    elapsed=endBrake+up/rate*integral(u);
    speed=smooth(u);open=1-smooth(f/close);
  }else if(event&&day.sol>event.end){
    elapsed=endBrake+.5*up/rate+t-(restart+resetSpan)/rate;
  }
  if(!day.ledger.oxygen.produced){speed=0;elapsed=0}
  const i=Number(rec.id.slice(1)),omega=TWO*(.793+.017*i);
  const angle=-elapsed*omega-.61*i;
  return {angle,speed,omega,gap:stroke*open,closed:open===0,online:!offline};
}

// Twist diminishes towards the tip. Each blade is a closed shell with
// thickness on both faces. Its material and its timing mark rotate together.
function foil(k){
  return k.primitive('O:foil',()=>{
    const T=k.T,g=new T.BufferGeometry(),points=[],faces=[],n=10,m=5;
    const idx=(i,j,f)=>(f*(n+1)+i)*(m+1)+j;
    const quad=(a,b,c,d)=>faces.push(a,b,c,a,c,d);
    for(let f=0;f<2;f++)for(let i=0;i<=n;i++){
      const u=i/n,r=.216+u*.72,q=.48*u*u,si=Math.sin(q),co=Math.cos(q);
      const width=.065+.103*Math.sin(Math.PI*u*.776);
      for(let j=0;j<=m;j++){
        const v=2*j/m-1,h=.018*(1-v*v)-v*(.066-.031*u)+(f?-.012:.012);
        points.push(r*si+width*v*co,r*co-width*v*si,h);
        if(i&&j){
          const a=idx(i-1,j-1,f),b=idx(i-1,j,f),c=idx(i,j,f),d=idx(i,j-1,f);
          if(f)quad(a,d,c,b);else quad(a,b,c,d);
        }
      }
    }
    for(let i=0;i<n;i++){
      quad(idx(i,0,0),idx(i+1,0,0),idx(i+1,0,1),idx(i,0,1));
      quad(idx(i,m,0),idx(i,m,1),idx(i+1,m,1),idx(i+1,m,0));
    }
    for(let j=0;j<m;j++){
      quad(idx(0,j+1,0),idx(0,j,0),idx(0,j,1),idx(0,j+1,1));
      quad(idx(n,j,0),idx(n,j+1,0),idx(n,j+1,1),idx(n,j,1));
    }
    g.setAttribute('position',new T.Float32BufferAttribute(points,3));g.setIndex(faces);g.computeVertexNormals();
    return g;
  });
}

function impeller(k,root,side=false){
  const unit=side?k.group(root,2.275,2.399,2.44):k.group(root,0,1.94,3.70);
  if(side){unit.rotation.y=Q;unit.scale.setScalar(.647)}
  const spin=k.group(unit),b=k.batch(unit),s=k.batch(spin);
  unit.name=side?'O • side intake':'O • front casing';
  spin.name=side?'O • auxiliary rotor':'O • main rotor';
  b.drum(0,0,-.238,1.189,.182,C.dark,[Q,0,0],'paint',56);
  b.drum(0,0,-.143,.994,.008,C.ink,[Q,0,0],'paint',56);
  for(const r of [.436,.685,.891])b.ring(0,0,-.132,r,.012,C.steel,null,'metal',48);
  const barrel=k.primitive('O:liner',()=>new k.T.CylinderGeometry(1,1,1,56,1,true));
  b.shape(barrel,0,0,.023,1.012,.359,1.012,C.steel,[Q,0,0],'foliage');
  b.shape(barrel,0,0,.023,1.153,.359,1.153,C.deep,[Q,0,0],'foliage');
  b.ring(0,0,.194,1.081,.081,C.mint,null,'paint',56);
  b.ring(0,0,.241,1.036,.022,C.rim,null,'metal',56);
  b.ring(0,0,.245,1.123,.018,C.dark,null,'rubber',56);
  const at=(q,r,z)=>[r*Math.sin(q),r*Math.cos(q),z];
  for(let i=0;i<16;i++){
    const q=(i+.5)*TWO/16;
    b.drum(...at(q,1.077,.276),.028,.023,C.rim,[Q,0,0],'metal',6);
    if(i%2===1)b.pipe(at(q,.983,-.132),at(q,.976,.203),.022,C.dark);
  }
  // A narrow protective grille is fixed to the lip, outside the hub sweep.
  for(let i=0;i<4;i++){
    const q=TWO*(i+.5)/8;
    b.pipe(at(q,-1.094,.274),at(q,1.094,.274),.012,C.steel,'metal',8);
  }
  b.ring(0,0,.274,.739,.009,C.steel,null,'metal',48);
  for(let j=0;j<8;j++){
    const q=j*TWO/8;
    s.shape(foil(k),0,0,0,1,1,1,j===0?C.ochre:j%2?C.rim:C.ceramic,[0,0,-q]);
    s.drum(...at(q,.191,.163),.022,.03,C.steel,[Q,0,0],'metal',6);
  }
  s.drum(0,0,-.0755,.117,.127,C.steel,[Q,0,0],'metal',24);
  s.drum(0,0,.026,.278,.241,C.orange,[Q,0,0],'paint',32);
  s.drum(0,0,.164,.141,.066,C.dark,[Q,0,0],'metal',12);
  s.drum(0,0,.208,.071,.036,C.steel,[Q,0,0],'metal',6);
  s.cube(0,.202,.155,.045,.113,.019,C.bright);
  const status=k.group(unit),glow=k.batch(status);
  status.name='O • intake running';
  glow.ring(0,0,.278,1.065,.012,C.ok,null,'light',56);
  b.flush();s.flush();glow.flush();
  return pose=>{spin.rotation.z=pose.angle;status.visible=pose.closed};
}

function breaker(k,root,b,id){
  const {x,y,z,offset}=compressorSpec;
  const house=k.group(root,x,y,z),box=k.batch(house);
  house.name='O • breaker housing';
  box.cube(0,-.085,-.354,.966,2.563,.254,C.ivory);
  box.cube(0,-.064,-.221,.896,2.425,.056,C.dark);
  box.cube(0,-.051,-.171,.737,1.134,.059,C.black);
  for(const sign of [-1,1]){
    box.cube(sign*.418,-.057,-.087,.077,2.469,.371,C.steel);
    box.cube(sign*.331,-.17,-.136,.045,.947,.054,C.rim);
    for(const h of [-1.157,-.631,.495,1.049])box.drum(sign*.418,h,.11,.024,.042,C.rim,[Q,0,0],'metal',6);
  }
  box.cube(0,1.203,-.127,1.007,.095,.73,C.orange);
  box.cube(0,-1.238,-.119,.959,.127,.722,C.dark);
  box.cube(0,-.895,-.085,.729,.352,.228,C.steel);
  box.cube(0,-.736,-.032,.416,.034,.297,C.steel);
  for(let i=0;i<4;i++)box.cube(0,-1.092+i*.057,.046,.594,.031,.06,C.ink);
  box.cube(0,.831,-.103,.775,.52,.204,C.steel);
  plaque(box,id,.005,.911,.011,.813,C.ochre);
  box.cube(0,.633,.037,.763,.18,.087,C.black);
  const lights=[C.warn,C.ok].map((color,i)=>{
    const lamp=k.group(house),l=k.batch(lamp);
    lamp.name=i?'O • closed lamp':'O • isolated lamp';
    l.cube(0,.632,.085,.643,.083,.015,color,null,'light');
    l.flush();return lamp;
  });
  box.flush();
  const fixed=k.group(house),f=k.batch(fixed),slide=k.group(house),s=k.batch(slide);
  fixed.name='O • fixed poles';slide.name='O • moving bridge';
  for(const dx of [-offset,offset]){
    f.drum(dx,.037,0,.102,.074,C.bright,null,'metal',24);
    f.drum(dx,.177,0,.074,.207,0xdf9151,null,'paint',18);
    f.cube(dx,.331,-.061,.227,.159,.277,C.steel);
    f.drum(dx,.329,.096,.047,.047,C.bright,[Q,0,0],'metal',6);
    s.drum(dx,-.037,0,.102,.074,0xfaaa54,null,'paint',24);
    s.drum(dx,-.122,.113,.029,.045,C.steel,[Q,0,0],'metal',6);
  }
  s.cube(0,-.117,0,.71,.086,.218,C.orange);
  s.cube(0,-.202,0,.46,.084,.17,C.rim);
  for(let j=-2;j<=2;j++)s.cube(j*.061,-.113,.114,.033,.059,.012,C.black,[0,0,-.31]);
  const ram=k.group(house,0,-.719,0),p=k.batch(ram);
  ram.name='O • actuator rod';
  p.drum(0,.5,0,.091,1,C.rim,null,'chrome',24);
  f.flush();s.flush();p.flush();
  return pose=>{
    slide.position.y=-pose.gap;
    ram.scale.y=.475-pose.gap;
    lights[0].visible=!pose.closed;lights[1].visible=pose.closed;
  };
}

// All illuminated segment centres lie on the physical instrument panel.
// Retain the full ledger value for inspection. Only the face rounds to .01 kg.
const codes=[0x3f,0x06,0x5b,0x4f,0x66,0x6d,0x7d,0x07,0x7f,0x6f];
function network(k,root){
  const face=k.group(root,-2.55,2.048,3.696),b=k.batch(face);
  face.name='O • network instrument';
  const places=[],panel=k.group(face),ink=k.batch(panel);
  panel.name='O • network segments';
  const add=(x,y,size,color)=>{
    const h=size*.5,w=size*.279,g=.116*size;
    for(const [dx,dy,flat] of [[0,1,1],[1,.5,0],[1,-.5,0],[0,-1,1],[-1,-.5,0],[-1,.5,0],[0,0,1]]){
      ink.cube(x+dx*w,y+dy*h,.023,flat?w*1.7:g,flat?g:h*.834,.009,C.ink,null,'light');
    }
    places.push(k.color(color));
  };
  for(const side of [-1,1]){
    b.cube(side*.788,-1.542,-.184,.112,.444,.232,C.steel);
    b.cube(side*.788,-1.761,-.184,.381,.076,.487,C.ink);
    b.cube(side*.788,-1.648,-.184,.212,.121,.279,C.orange);
    b.pipe([side*.788,-1.549,-.223],[side*.788,-1.249,-.299],.043,C.rim);
  }
  b.cube(0,0,-.175,2.356,2.932,.318,C.steel);
  b.cube(0,0,-.024,2.213,2.799,.064,C.ink);
  for(const shift of [-1,1])for(const vertical of [-1,1])b.drum(shift*1.134,vertical*1.386,-.012,.034,.037,C.rim,[Q,0,0],'metal',6);
  b.text('O2 NET',-.518,1.138,.018,.181,C.bright,'light');
  b.text('KG/SOL',-.593,.832,.018,.117,C.rim,'light');
  b.cube(.378,1.018,.013,.007,.428,.01,C.steel);
  add(.553,1.045,.222,C.ok);add(.934,1.045,.222,C.bright);
  b.cube(.742,1.045,.022,.026,.297,.013,C.rim,[0,0,-.434],'light');
  const scales=[];
  for(const [j,[tag,col]] of [['CAP',C.hot],['REQ',0xb1dcff],['OUT',C.ok]].entries()){
    const y=.464-.66*j;
    b.text(tag,-.689,y,.018,.182,C.bright,'light');
    for(let i=0;i<5;i++)add(-.177+i*.249+(i>=3?.079:0),y,.267,col);
    b.drum(.492,y-.111,.023,.023,.014,col,[Q,0,0],'light',10);
    b.cube(0,y-.267,.018,1.994,.102,.013,C.steel);
    const strip=k.group(face,-.984,y-.267,.032),l=k.batch(strip);
    strip.name='O • '+tag+' scale';
    l.cube(.984,0,0,1.968,.077,.012,col,null,'light');l.flush();
    scales.push(strip);
    for(let i=1;i<10;i++)b.cube(-.984+i*.1968,y-.267,.043,.011,.098,.01,C.ink);
  }
  ink.flush();b.flush();
  const colors=panel.children[0].geometry.attributes.color;
  const stride=colors.count/(7*places.length),dark=k.color(0x162127);
  let last=null;
  return day=>{
    const all=day.active.filter(id=>id.startsWith('O'));
    const installed=all.length,online=all.filter(id=>!day.offline.includes(id)).length;
    const {demand,produced}=day.ledger.oxygen,capacity=day.oxygenCapacity;
    const values=[capacity,demand,produced],span=installed*88775.244/3600;
    const digits=[online,installed];
    for(const [i,kg] of values.entries()){
      const str=String(Math.round(kg*100)).padStart(4,'0').padStart(5,' ');
      for(const ch of str)digits.push(ch===' '?-1:Number(ch));
      scales[i].scale.x=kg/span;scales[i].visible=kg>0;
      scales[i].userData.kg=kg;
    }
    const stamp=digits.join(',');
    if(stamp!==last){
      for(const [j,num] of digits.entries()){
        for(let i=0;i<7;i++){
          const color=((codes[num]??0)&(1<<i))?places[j]:dark;
          for(let n=0;n<stride;n++)colors.setXYZ((j*7+i)*stride+n,color.r,color.g,color.b);
        }
      }
      colors.needsUpdate=true;last=stamp;
    }
    return {installed,online,capacity,demand,produced};
  };
}

export function fitOxygen(k,rec,root,b,cap,events){
  const fault=events.find(e=>e.kind==='fault'&&e.targets.includes(rec.id));
  // Shim the compressor and its control cabinet onto the common plinth.
  for(const side of [-1,1]){
    b.cube(side*1.629,.288,2.438,.49,.078,1.886,C.dark);
    b.cube(side*1.629,.27075,-.6545,.49,.0435,4.115,C.steel);
    b.cube(side*1.629,.33,3.044,.513,.16,.268,C.deep);
    b.cube(side*1.629,.352,3.044,.332,.113,.277,C.ochre);
    b.pipe([side*1.771,1.205,3.05],[side*1.771,1.205,2.843],.119,C.steel);
  }
  const sideId=k.group(root,2.095,3.513,2.44),sign=k.batch(sideId);
  sideId.rotation.y=Q;sideId.name='O • side number';
  plaque(sign,rec.id,0,0,0,1.356,C.mint);sign.flush();
  const front=impeller(k,root),lateral=impeller(k,root,true);
  const trip=breaker(k,root,b,rec.id),instrument=network(k,root);
  const update=(day,t,opt)=>{
    cap.visible=!opt.cut;
    const pose=compressorPose(rec,fault,day,t,opt);
    front(pose);lateral(pose);trip(pose);
    root.userData.compressor={...pose,network:instrument(day)};
  };
  update.reset=()=>{cap.visible=true;delete root.userData.compressor};
  return update;
}
