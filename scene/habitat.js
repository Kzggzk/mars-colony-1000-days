import {C,Q,PI,TWO,clamp,smooth} from './kit.js';
import {steps,tentLight} from './footing.js';
import {fitLatch} from './latch.js';
import {waterLab} from './lab-water.js';
import {labBench} from './lab.js';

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
  if(id==='T01'){steps(k,parent,b,id,z);return fitLatch(k,parent,depth)}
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
  steps(k,parent,b,id,z);
  return (day,sec,options)=>{
    const t=day.commissioned?.includes(id)?options.phase*1.35:2.2;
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
  tentLight(k,root,b);
  b.flush();
  return (day,sec,opt)=>{shell.visible=!opt.cut;lock(day,sec,opt)};
}
// Longitudinal section through the habitation barrel. The existing airlock,
// floor slab and apron remain in place. Numbering is independent of occupancy.
function residenceSection(k,root,id){
  const T=k.T,room=k.group(root),b=k.batch(room);
  room.name='H • berth section';
  const floor=1.029,axis=3.052,lower=-.736,upper=Q;
  // Extrude a real annular sector. The open side is +Z, towards the viewer.
  function arc(x,width,inner,outer,tint,start=lower,end=upper){
    const shape=k.primitive(['H:arc',inner,outer,start,end].join('/'),()=>{
      const path=new T.Shape(),n=32;
      for(let i=0;i<=n;i++){
        const a=start+(end-start)*i/n;path[i?'lineTo':'moveTo'](outer*Math.cos(a),outer*Math.sin(a));
      }
      if(inner)for(let i=n;i>=0;i--){
        const a=start+(end-start)*i/n;path.lineTo(inner*Math.cos(a),inner*Math.sin(a));
      }else path.lineTo(0,0);
      path.closePath();
      return new T.ExtrudeGeometry(path,{depth:1,bevelEnabled:false});
    });
    b.shape(shape,x-width/2,axis,0,1,1,width,tint,[0,Q,0]);
  }
  arc(0,13.925,2.846,2.981,C.ivory);
  for(const x of [-6.67,-4.25,-1.91,1.91,4.25,6.67]){
    arc(x,.19,2.743,3.013,Math.abs(x)>6?C.orange:C.steel);
    arc(x,.058,2.721,2.743,C.rim);
  }
  for(const s of [-1,1]){
    arc(s*6.866,.176,0,2.846,C.steel);
    // The lower end-panel sector is closed to the slab at the cut plane.
    b.cube(s*6.866,(floor+axis)/2,-1.033,.176,axis-floor,2.066,C.steel,null,'rubber');
    b.cube(s*6.866,3.451,.016,.178,4.844,.039,C.orange);
    b.cube(s*6.866,3.451,.04,.052,4.744,.013,C.bright);
    for(const z of [-1.932,-.483]){
      b.cube(s*6.747,2.953,z,.066,3.73,.113,C.dark);
    }
  }
  b.cube(0,5.964,.028,13.924,.143,.063,C.orange);
  b.cube(0,5.929,.062,13.73,.019,.012,C.bright);
  for(const s of [-1,1]){
    // Stowage beam and reading lights, above the back of each bed bank.
    b.cube(s*4.29,4.967,-1.951,4.614,.221,.34,C.dark);
    b.cube(s*4.29,4.956,-1.773,4.383,.133,.027,C.rim);
    b.cube(s*4.29,4.933,-1.754,4.181,.057,.014,C.bright,null,'light');
    for(const x of [2.14,4.25,6.44]){
      b.strut([s*x,4.98,-1.92],[s*x,5.199,-1.823],.089,C.steel);
    }
  }
  // Retain the lower sill and its four mounting sockets where the exterior
  // diagonal braces terminate. The cut removes only the shell above this line.
  for(const side of [-1,1]){
    const x=side*4.288;
    b.cube(x,1.348,2.427,5.174,.638,.175,C.dark);
    b.cube(x,1.662,2.424,5.228,.055,.221,C.orange);
    b.cube(x,1.407,2.517,5.076,.341,.024,C.foam);
    b.cube(x,1.112,2.521,5.109,.045,.02,C.rim);
    for(const offset of [2.5,5]){
      b.cube(side*offset,1.551,2.542,.279,.281,.12,C.steel);
      for(const dx of [-.104,.104])b.drum(side*offset+dx,1.557,2.611,.02,.029,C.rim,[Q,0,0],'metal',8);
    }
    for(let i=0;i<5;i++){
      const cx=side*(2.237+i*1.024);
      b.cube(cx,1.041,1.041,1.014,.024,2.472,C.rim);
      for(let j=0;j<2;j++)b.cube(cx,1.057,.035+j*2.005,.901,.009,.029,C.steel);
    }
    b.cube(x,1.065,.189,5.065,.012,.051,C.ochre);
  }
  // A fixed module sign on the spine, above the vestibule. This is the
  // installed count. Neither the plate nor the bed IDs imply occupancy.
  for(const x of [-1.29,1.29]){
    b.cube(x,3.466,-2.301,.107,1.852,.205,C.steel);
    for(const y of [2.633,4.101])b.pipe([x,y,-Math.sqrt(2.88**2-(y-axis)**2)],[x,y,-2.39],.052,C.steel);
    b.pipe([x,4.12,-2.327],[x,4.12,-2.11],.062,C.dark);
    b.pipe([x,3.317,-2.327],[x,3.317,-2.11],.062,C.dark);
  }
  b.cube(0,3.695,-2.069,3.22,1.527,.157,C.ink);
  b.cube(0,3.611,-1.982,2.922,.025,.02,C.steel);
  b.text(id,0,4.007,-1.978,.463,C.bright,'light');
  b.text('12 BEDS',0,3.286,-1.978,.313,C.hot,'light');
  for(const s of [-1,1]){
    b.cube(s*1.269,4.006,-1.979,.195,.435,.024,s<0?C.mint:C.orange);
    b.cube(s*.862,1.783,-1.799,1.637,1.508,.624,C.steel);
    for(let row=0;row<3;row++){
      const y=1.296+row*.484;
      b.cube(s*.862,y,-1.465,1.538,.441,.054,C.ivory);
      b.cube(s*.862,y,-1.431,.468,.168,.033,C.dark);
      b.cube(s*.862,y,-1.395,.372,.062,.05,C.ochre);
      for(const dx of [-.633,.633])b.drum(s*.862+dx,y,-1.429,.046,.028,C.dark,[Q,0,0],'metal',8);
    }
  }
  // Rounded textile forms with a flat tangent at their support plane.
  const textile=k.primitive('H:soft',()=>{
    const g=new T.SphereGeometry(1,24,12),a=g.attributes.position;
    const swell=v=>Math.abs(v)<1e-9?0:Math.sign(v)*Math.pow(Math.abs(v),.46);
    for(let i=0;i<a.count;i++)a.setXYZ(i,swell(a.getX(i)),swell(a.getY(i)),swell(a.getZ(i)));
    g.computeVertexNormals();return g;
  });
  const z=-.936;
  for(const [c,x] of [-5.539,-3.183,3.183,5.539].entries()){
    const s=Math.sign(x),accent=s<0?C.mint:C.ochre;
    const fabric=s<0?0x397e82:0xb15e36;
    // Four continuous posts carry the three trays. The feet sit on the slab.
    for(const dx of [-1.112,1.112])for(const dz of [-.477,.477]){
      b.cube(x+dx,2.725,z+dz,.078,3.392,.078,C.dark);
      b.cube(x+dx,1.091,z+dz,.114,.124,.115,C.steel);
      b.cube(x+dx,4.436,z+dz,.102,.03,.104,accent);
    }
    b.cube(x,4.394,z-.477,2.146,.054,.078,C.steel);
    b.cube(x,1.225,z,2.12,.392,.969,C.dark);
    for(const dx of [-.52,.52]){
      b.cube(x+dx,1.223,z+.494,.997,.323,.041,C.foam);
      b.cube(x+dx,1.232,z+.524,.292,.119,.032,C.ink);
      b.cube(x+dx,1.229,z+.55,.218,.052,.024,C.rim);
      b.cube(x+dx+.171,1.231,z+.525,.047,.109,.034,accent);
    }
    for(let t=0;t<3;t++){
      const y=1.473+t*1.142,n=String(4*(2-t)+c+1).padStart(2,'0');
      const bed=k.group(room,x,y,z),a=k.batch(bed);bed.name='H • berth '+n;
      if(t)for(const end of [-1,1]){
        a.cube(end*.992,-.081,0,.162,.058,1.014,C.dark);
        for(const side of [-1,1])a.strut([end*1.104,-.231,side*.477],[end*.936,-.094,side*.477],.039,C.rim);
      }
      a.cube(0,0,0,2.146,.104,1.038,C.steel);
      a.cube(0,.128,0,2.058,.152,.931,C.ceramic);
      a.cube(0,.115,.468,1.988,.022,.013,C.foam);
      a.shape(textile,s*.727,.29,0,.257,.086,.359,C.bright,null,'rubber');
      a.cube(-s*.329,.249,0,1.337,.09,.927,fabric);
      a.shape(textile,s*.251,.332,0,.099,.038,.462,accent,null,'rubber');
      a.cube(-s*.789,.301,0,.089,.014,.925,C.ivory);
      a.cube(-s*.789,.234,.464,.089,.132,.014,C.ivory);
      a.cube(0,-.003,.535,2.121,.102,.033,C.dark);
      a.cube(-s*.276,.01,.555,1.401,.033,.013,accent);
      a.cube(s*.712,.045,.575,.61,.313,.051,C.ink);
      a.text(n,s*.712,.045,.608,.201,C.bright,'light');
      for(const dx of [-1.018,1.018])a.drum(dx,-.004,.557,.028,.024,C.rim,[Q,0,0],'metal',8);
      a.flush();
    }
  }
  for(const s of [-1,1]){
    for(const dx of [-.176,.176]){
      const x=s*4.361+dx;
      b.cube(x,2.542,-.238,.047,3.026,.061,C.rim);
      for(const y of [1.473,2.615,3.757])b.cube(x,y,-.341,.075,.065,.154,C.steel);
    }
    for(let i=0;i<8;i++)b.cube(s*4.361,1.308+i*.355,-.238,.307,.044,.078,i%3?C.steel:C.ochre);
  }
  b.flush();room.visible=false;return room;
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
  let dish,section,closed,labCut;
  if(lab){
    if(rec.id==='L04')labCut=labBench(k,root,s);
    if(rec.id==='L06')labCut=waterLab(k,root);
    for(const x of [-5.5,-3.25,3.25,5.5]){
      if(!labCut){
        casing(b,x,1.89,-1.19,1.94,1.77,1.5,C.mint);
        b.cube(x,3.09,-1.69,1.39,.71,.1,C.dark);b.cube(x,3.09,-1.625,1.17,.55,.021,C.deep);
      }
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
    closed=k.group(root);const original=k.batch(closed);bunkRoom(original,12);original.flush();
    section=residenceSection(k,root,rec.id);
    for(const x of [-4.5,0,4.5])casing(s,x,6.05,0,2.73,.82,1.32,C.orange);
  }
  b.flush();s.flush();
  return (day,t,opt)=>{
    shell.visible=!opt.cut;lock(day,t,opt);
    if(section){section.visible=!!opt.cut;closed.visible=!opt.cut}
    if(labCut)labCut.visible=!!opt.cut;
    if(dish)dish.rotation.y=PI+.98*Math.sin(.41*t+Number(rec.id.slice(1)));
  };
}
export function habitat(k,rec,root){
  if(rec.type==='T')return tent(k,rec,root);
  return residence(k,rec,root,rec.type==='L');
}
