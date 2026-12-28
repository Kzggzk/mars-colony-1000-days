import {C,Q,PI,TWO,clamp,smooth} from './kit.js';

export function casing(b,x,y,z,w,h,d,accent=C.orange){
  b.cube(x,y,z,w,h,d,C.ceramic);
  b.cube(x,y+h*.29,z+d*.508,w*.99,.115*h,.016,accent);
  for(const s of [-1,1]){
    b.cube(x+s*w*.419,y,z,w*.066,h*1.032,d*1.048,C.dark);
    b.cube(x+s*w*.419,y+h*.42,z+d*.534,w*.045,h*.095,.044,C.rim);
  }
  b.cube(x,y-h*.11,z+d*.515,w*.43,.31*h,.032,C.dark);
  for(let j=-1;j<=1;j++)b.cube(x,y-h*(.11+j*.075),z+d*.536,w*.39,h*.022,.046,C.steel);
}
export function plaque(b,id,x,y,z,w=1.45,accent=C.orange){
  b.cube(x,y,z,w,.41*w,.064,C.dark);
  b.cube(x-w*.424,y,z+.037,w*.07,.334*w,.015,accent);
  b.text(id,x+w*.044,y,z+.047,.223*w,C.bright);
}
export function pedestal(b,w,d,accent=C.mint){
  b.cube(0,.085,0,w,.18,d,C.dark);
  b.cube(0,.202,0,w-.19,.094,d-.19,C.steel);
  for(const s of [-1,1]){
    b.cube(s*(w*.5-.18),.262,0,.15,.034,d-.32,accent);
    for(const u of [-1,1]){
      b.drum(s*(w*.5-.44),.15,u*(d*.5-.43),.3,.3,C.black,null,'paint',8);
      b.drum(s*(w*.5-.44),.32,u*(d*.5-.43),.18,.05,C.rim,null,'paint',8);
    }
  }
}
export function airlock(k,parent,id,b,depth,accent=C.orange){
  const a=1.69,z=depth;
  b.cube(0,1.75,z-1.23,3.28,3.28,2.22,C.ivory);
  b.cube(0,3.45,z-1.26,3.38,.18,2.4,C.dark);
  for(const x of [-1.53,1.53]){
    b.cube(x,1.77,z-1.26,.17,3.4,2.32,C.dark);
    b.cube(x,1.77,z-.081,.13,3.34,.08,accent);
    for(const y of [.57,2.83])b.cube(x,y,z-.023,.089,.48,.042,C.bright,null,'light');
  }
  b.drum(0,a,z-.12,1.43,.25,C.dark,[Q,0,0],'metal',48);
  b.drum(0,a,z+.014,1.265,.062,C.ceramic,[Q,0,0],'paint',48);
  b.ring(0,a,z+.018,1.32,.048,C.rim,null,'metal',48);
  b.ring(0,a,z+.055,1.18,.027,C.black,null,'rubber',56);
  b.ring(0,a,z+.059,1.121,.014,C.foam,null,'metal',48);
  for(let i=0;i<16;i++){
    const q=i*PI/8,dx=Math.cos(q),dy=Math.sin(q);
    b.drum(dx*1.375,a+dy*1.375,z+.044,.03,.04,C.rim,[Q,0,0],'metal',6);
    if(i%4===2)b.cube(dx*1.264,a+dy*1.264,z+.048,.093,.29,.049,accent,[0,0,q]);
  }
  b.drum(-.19,a+.375,z+.075,.415,.109,C.dark,[Q,0,0],'metal',36);
  b.drum(-.19,a+.375,z+.137,.338,.038,0x1f4653,[Q,0,0],'window',32);
  b.ring(-.19,a+.375,z+.14,.365,.026,C.rim,null,'metal',40);
  b.cube(-.12,a-.48,z+.06,.86,.024,.02,accent);
  b.text(id,-.12,a-.34,z+.061,.19,C.dark);
  // Guide plate, retaining bracket, bolt heads and individual rivet sockets.
  const x=.83;
  b.cube(x+.111,a,z+.081,.73,.56,.065,C.foam);
  b.cube(x+.111,a,z+.119,.696,.493,.048,C.dark,null,'metal');
  b.cube(x+.177,a,z+.144,.34,.047,.009,0x070a0e);
  b.cube(x+.385,a,z+.183,.108,.254,.089,C.rim,null,'metal');
  b.cube(x+.346,a,z+.233,.039,.154,.031,C.dark);
  for(const s of [-1,1]){
    b.cube(x+.17,a+s*.089,z+.161,.35,.027,.046,C.steel,null,'metal');
    for(const t of [-.17,.413]){
      b.drum(x+t,a+s*.188,z+.153,.025,.024,C.rim,[Q,0,0],'metal',12);
      b.drum(x+t,a+s*.188,z+.167,.011,.008,C.black,[Q,0,0],'metal',6);
    }
  }
  for(let j=0;j<6;j++)b.cube(x+.073+j*.041,a+.181,z+.151,.017,.049,.014,j===5?C.orange:C.ivory,[0,0,-.45]);
  b.drum(x,a,z+.18,.124,.081,C.steel,[Q,0,0],'metal',40);
  const arm=k.group(parent,x,a,z+.214),lever=k.batch(arm);
  lever.drum(0,0,.017,.086,.073,C.orange,[Q,0,0],'paint',32);
  lever.cube(.138,0,.024,.28,.091,.058,C.orange);
  lever.cube(.238,0,.055,.133,.066,.03,C.black);
  for(let i=0;i<6;i++)lever.cube(.189+.019*i,0,.072,.006,.053,.007,C.steel);
  lever.drum(0,0,.056,.05,.023,C.rim,[Q,0,0],'chrome',24);
  lever.drum(0,0,.07,.018,.01,C.ink,[Q,0,0],'paint',6);
  lever.flush();
  const pin=k.group(parent,x,a,z+.179),bolt=k.batch(pin);
  bolt.cube(.176,0,.002,.327,.055,.043,C.bright,null,'chrome');bolt.flush();
  const lamp=k.group(parent,x+.005,a-.185,z+.156),indicator=k.batch(lamp);
  indicator.cube(.077,0,0,.214,.034,.014,C.ok,null,'light');indicator.flush();
  const red=k.group(parent,x+.005,a-.185,z+.156),stop=k.batch(red);
  stop.cube(.077,0,0,.214,.034,.014,C.warn,null,'light');stop.flush();
  for(let i=0;i<3;i++){
    b.cube(0,.31-i*.104,z+.2+i*.315,1.99,.126,.32,C.dark);
    b.cube(0,.379-i*.104,z+.30+i*.315,1.97,.018,.054,C.ochre);
  }
  return (day,sec,options)=>{
    const t=id==='T01'?sec:(day.commissioned?.includes(id)?options.phase*1.35:2.2);
    const dt=Math.max(0,t-.88),rack=smooth((t-.38)/.5);
    arm.rotation.z=(1-rack)*1.23-.059*Math.sin(dt*36)*Math.exp(-dt*12);
    pin.position.x=x-.12*(1-smooth((t-.63)/.25));lamp.visible=t>=.88;red.visible=!lamp.visible;
    arm.userData.locked=lamp.visible;
  };
}
function bunkRoom(b,count){
  for(let j=0;j<count;j++){
    const x=(j%2?1:-1)*(count>4?2.76+2.18*Math.floor(j/6):2.86),tier=Math.floor(j/2)%3;
    const z=count>4?-1.83:(j<2?-1.64:.12),y=count>4?.92+tier*.92:.89;
    b.cube(x,y,z,2.04,.15,.94,C.dark);b.cube(x,y+.145,z,1.97,.15,.87,C.ceramic);
    b.cube(x+Math.sign(x)*.71,y+.25,z,.43,.12,.655,C.bright);
    b.cube(x-Math.sign(x)*.36,y+.235,z,1.1,.05,.82,j%2?C.deep:C.orange);
    for(const a of [-.965,.965])b.cube(x+a,y*.5,z,.082,y,.073,C.steel);
  }
  b.drum(0,.92,0,.12,1.03,C.dark);
  b.drum(0,1.465,0,1.15,.09,C.ivory);
  b.cube(0,1.77,0,.81,.49,.079,C.dark,[.15,0,0]);b.cube(0,1.77,.045,.705,.372,.019,C.mint,[.15,0,0]);
  b.cube(.55,1.57,.32,.22,.11,.29,C.ochre);
}
function tent(k,rec,root){
  const {id}=rec,b=k.batch(root),shell=k.group(root),skin=k.batch(shell),T=k.T;
  b.drum(0,.172,0,5.90,.335,C.dark,null,'paint',48);
  b.drum(0,.386,0,5.73,.165,C.ivory,null,'paint',48);
  for(let j=0;j<12;j++){
    const q=(j+.5)*TWO/12,x=Math.sin(q),z=Math.cos(q);
    b.drum(5.8*x,.165,5.8*z,.34,.3,C.steel,null,'metal',8);
    b.drum(5.8*x,.387,5.8*z,.206,.195,C.dark,null,'paint',8);
    b.cube(5.63*x,.615,5.63*z,.34,.29,.22,C.ochre,[0,q,0]);
    if(j===0||j===11)continue;
    const a=[x*5.41,1.96,z*5.41],e=[x*7.53,.06,z*7.53];
    b.pipe(a,e,.035,C.steel,'metal');b.drum(e[0],.075,e[2],.17,.18,C.orange,null,'paint',6);
  }
  bunkRoom(b,4);
  skin.drum(0,1.029,0,5.56,1.15,C.ceramic,null,'paint',48);
  skin.drum(0,.741,0,5.6,.33,C.orange,null,'paint',48);
  skin.drum(0,1.18,0,5.61,.11,C.dark,null,'paint',48);
  skin.shape(k.primitive('T:canopy',()=>new T.SphereGeometry(1,64,14,0,TWO,0,Q)),0,1.56,0,5.57,4.35,5.57,C.ceramic);
  for(let j=0;j<16;j++){
    const theta=j*TWO/16,dx=Math.sin(theta),dz=Math.cos(theta);
    const path=t=>[5.57*Math.cos(t)*dx,1.562+4.36*Math.sin(t),5.57*Math.cos(t)*dz];
    for(let i=0;i<11;i++)skin.pipe(path(Q*i/12),path(Q*(i+1)/12),.062,j%4?C.foam:C.steel,'paint',6);
    skin.cube(5.594*dx,1.1,5.594*dz,.123,1.055,.138,C.steel,[0,theta,0]);
    if(j%2===1&&j!==1&&j!==15){
      const x=5.53*dx,z=5.53*dz;
      skin.drum(x,1.95,z,.36,.24,C.dark,[Q,theta,0,'YXZ'],'paint',20);
      skin.drum(x*1.024,1.95,z*1.024,.28,.04,0x20546a,[Q,theta,0,'YXZ'],'window',20);
    }
  }
  skin.ring(0,1.585,0,5.575,.071,C.dark,[Q,0,0],'paint',64);
  skin.drum(0,5.883,0,1.08,.196,C.dark,null,'paint',32);
  skin.drum(0,6.017,0,.842,.14,C.ivory,null,'paint',32);
  skin.drum(0,6.137,0,.38,.129,C.orange);
  skin.drum(0,6.88,0,.041,1.42,C.dark);
  skin.ball(0,7.595,0,.074,.082,.074,C.hot,null,'light',8);
  skin.flush();
  const lock=airlock(k,root,id,b,6.965);
  plaque(b,id,0,3.47,6.938,1.1);
  for(const s of [-1,1]){
    casing(b,s*3.48,.72,4.92,1.3,1.33,1.31,s<0?C.mint:C.orange);
    b.pipe([s*1.64,.36,5.42],[s*2.93,.36,5.42],.082,C.dark);
    b.pipe([s*1.68,.53,5.42],[s*2.89,.53,5.42],.046,C.mint);
    for(let i=0;i<2;i++)b.drum(s*(2.55+.11*i),2.056,4.35-i*.31,.153,1.51,C.ivory);
  }
  b.cube(-4.57,1.97,4.51,.091,3.92,.092,C.dark);
  b.cube(-4.57,3.71,4.51,.18,.47,.17,C.ok,null,'light');
  b.flush();
  return (day,sec,opt)=>{shell.visible=!opt.cut;lock(day,sec,opt)};
}
function residence(k,rec,root,lab){
  const b=k.batch(root),shell=k.group(root),s=k.batch(shell);
  pedestal(b,14.84,7.12,lab?C.mint:C.orange);
  b.cube(0,.685,0,13.86,.688,5.8,C.ivory);
  for(const side of [-1,1]){
    b.cube(0,.915,side*2.91,13.8,.29,.13,C.dark);
    for(const x of [-5,-2.5,2.5,5])b.pipe([x,.31,side*3.25],[x,1.65,side*2.52],.091,C.steel);
    if(!lab)for(const x of [-5.3,-3.25,3.25,5.3]){
      s.cube(x,2.78,side*2.94,1.39,1.04,.23,C.dark);
      s.cube(x,2.78,side*3.083,1.17,.826,.079,0x305973,null,'window');
      s.cube(x,3.37,side*3.11,1.58,.09,.45,C.ivory,[-.165*side,0,0]);
    }
  }
  s.drum(0,3.052,0,2.981,13.925,lab?C.ivory:C.ceramic,[0,0,Q],'paint',28);
  for(const x of [-6.67,-4.25,-1.91,1.91,4.25,6.67])s.drum(x,3.052,0,3.013,.19,Math.abs(x)>6?(lab?C.mint:C.orange):C.steel,[0,0,Q],'paint',28);
  for(const side of [-1,1]){
    s.ball(side*6.91,3.052,0,.78,2.985,2.985,C.ceramic,[0,0,Q*2],'paint',18);
    s.drum(side*7.47,3.051,0,1.681,.40,C.dark,[0,0,Q],'paint',20);
    s.drum(side*7.752,3.051,0,1.46,.207,C.ivory,[0,0,Q],'paint',20);
    s.drum(side*7.873,3.051,0,.92,.091,lab?C.mint:C.orange,[0,0,Q],'paint',20);
  }
  const lock=airlock(k,root,rec.id,b,5.685,lab?C.mint:C.orange);
  plaque(b,rec.id,0,3.49,5.66,1.27,lab?C.mint:C.orange);
  let dish;
  if(lab){
    for(const x of [-5.5,-3.25,3.25,5.5]){
      casing(b,x,1.89,-1.19,1.94,1.77,1.5,C.mint);
      b.cube(x,3.09,-1.69,1.39,.71,.1,C.dark);b.cube(x,3.09,-1.625,1.17,.55,.021,C.deep);
      s.cube(x,2.75,2.91,1.72,.83,.19,C.dark);
      for(let i=0;i<4;i++)s.cube(x,2.47+i*.18,3.029,1.61,.064,.09,C.rim);
    }
    s.cube(3.2,5.96,0,2.25,.27,1.83,C.dark);s.drum(3.2,6.48,0,.26,1.03,C.steel);
    dish=k.group(shell,3.2,7.01,0);const head=k.batch(dish);
    head.drum(0,0,0,1.61,.61,C.ivory,[Q-.46,0,0],'paint',28,.22);
    head.ring(0,-.14,-.27,1.61,.063,C.mint,[-.46,0,0],'paint',32);
    head.pipe([0,-.12,-.32],[0,-.66,-1.43],.063,C.dark);
    head.ball(0,-.66,-1.43,.15,.15,.15,C.orange);head.flush();
    s.drum(-3.4,6.89,0,.82,1.78,C.ceramic);
    s.ball(-3.4,7.715,0,.85,.62,.85,C.bright);
    for(let i=0;i<2;i++)s.drum(-5.5+i*.5,6.78+i*.49,0,.06,1.87+i*1.2,C.dark);
  }else{
    bunkRoom(b,12);
    for(const x of [-4.5,0,4.5])casing(s,x,6.05,0,2.73,.82,1.32,C.orange);
  }
  b.flush();s.flush();
  return (day,t,opt)=>{
    shell.visible=!opt.cut;lock(day,t,opt);
    if(dish)dish.rotation.y=PI+.98*Math.sin(.41*t+Number(rec.id.slice(1)));
  };
}
export function habitat(k,rec,root){
  if(rec.type==='T')return tent(k,rec,root);
  return residence(k,rec,root,rec.type==='L');
}
