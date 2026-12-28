import {C,Q,PI,TWO,clamp,smooth,seeded} from './kit.js';
import {casing,pedestal,plaque} from './habitat.js';

function latch(k,root,b,x,y,z){
  b.cube(x,y,z-.116,.82,.84,.21,C.dark);
  b.cube(x,y,z+.006,.67,.73,.032,C.steel);
  b.cube(x,y,z+.021,.24,.44,.02,C.black);
  for(const s of [-1,1]){
    b.cube(x+s*.211,y,z+.031,.08,.405,.05,C.rim);
    for(const t of [-1,1])b.drum(x+s*.26,y+t*.296,z+.055,.029,.041,C.bright,[Q,0,0],'metal',6);
  }
  const rocker=k.group(root,x,y,z+.089),lever=k.batch(rocker);
  lever.drum(0,0,0,.08,.363,C.black,[0,0,Q],'metal',20);
  for(const s of [-1,1])lever.cube(s*.122,.132,0,.044,.268,.075,C.rim,null,'metal');
  lever.drum(0,.254,0,.063,.482,C.orange,[0,0,Q],'paint',16);lever.flush();
  const status=[C.warn,C.ok].map(tint=>{
    const obj=k.group(root,x,y+.298,z+.065),lamp=k.batch(obj);
    lamp.cube(0,0,0,.277,.052,.018,tint,null,'light');lamp.flush();return obj;
  });
  return level=>{rocker.rotation.x=(1-level)*2.76+.18;status[0].visible=level<.97;status[1].visible=!status[0].visible};
}
function power(k,rec,root){
  const b=k.batch(root),lid=k.group(root),solar=k.batch(lid);
  // Four 10 m × 5 m banks on inclined racks, 200 m² of nominal aperture.
  const tilt=.305,cs=Math.cos(tilt),sn=Math.sin(tilt);
  for(const xc of [-5.27,5.27])for(const zc of [-4.922,.285]){
    const y=1.69;
    const slab=(u,v,w,d,h,tint,material='paint',offset=0)=>{
      solar.cube(xc+u,y-sn*v+cs*offset,zc+cs*v+sn*offset,w,h,d,tint,[tilt,0,0],material);
    };
    slab(0,0,10.18,5.13,.116,C.rim,'metal');slab(0,0,10,5,.026,0x182d48,'cell',.081);
    for(let t=0;t<=20;t++)slab(-5+t*.5,0,t%4?.012:.059,5,.014,t%4?0x4c6680:0x81939d,'paint',.108);
    for(let t=0;t<=10;t++)slab(0,-2.5+t*.5,10,t%5?.01:.043,.017,t%5?0x536986:0x81939d,'paint',.112);
    for(const dx of [-4,0,4]){
      b.drum(xc+dx,.139,zc,.367,.294,C.dark,null,'paint',8);
      b.cube(xc+dx,.867,zc,.173,1.53,.183,C.steel);
      for(const s of [-1,1])b.strut([xc+dx,.44,zc],[xc+dx,y-s*1.72*sn-.058,zc+s*1.72*cs],.089,C.rim);
    }
    b.pipe([xc-4,.434,zc],[xc+4,.434,zc],.064,C.ochre);
  }
  b.cube(0,.15,5.08,17.48,.32,3.36,C.dark);
  for(const x of [-7.33,-4.71,-2.09,2.09,4.71,7.33])casing(b,x,1.32,5.075,2.36,1.98,2.44,C.ochre);
  b.cube(0,1.28,5.3,1.571,2.36,2.21,C.ivory);
  const lever=latch(k,root,b,0,1.5,6.65);plaque(b,rec.id,0,2.164,6.424,1.045,C.ochre);
  for(const s of [-1,1]){
    b.cube(s*8.91,1.89,4.224,.218,3.746,.258,C.steel);
    b.cube(s*8.91,3.425,4.224,.241,.291,.274,C.ochre);
    b.cube(s*8.91,3.698,4.224,.266,.144,.278,C.bright,null,'light');
    b.pipe([s*9.29,.338,-5.65],[s*9.29,.338,5.2],.106,C.dark);
    b.pipe([s*9.28,.338,5.2],[s*8.19,.338,5.2],.106,C.dark);
  }
  b.flush();solar.flush();
  return (day,t,opt)=>{lid.visible=!opt.cut;lever(opt.offline?0:opt.activation)};
}
function ice(k,rec,root){
  const b=k.batch(root),canopy=k.group(root),s=k.batch(canopy),x=-2.3;
  pedestal(b,13.82,8.9,C.deep);
  b.drum(x,.37,0,1.84,.302,C.dark);b.ring(x,.538,0,1.504,.124,C.orange,[Q,0,0]);
  b.drum(x,.54,0,1.11,.114,0x435b62);
  for(const dx of [-1,1])for(const dz of [-1,1]){
    b.strut([x+dx*2.18,.24,dz*2.31],[x+dx*.847,9.18,dz*.91],.21,C.ivory);
    b.cube(x+dx*2.18,.432,dz*2.31,.646,.428,.688,C.steel);
    for(let i=0;i<4;i++){
      const y=.692+i*2.04,w=2.23-i*.312;
      b.strut([x+dx*(w-.12),y,dz*w],[x-dx*(w-.436),y+2.04,dz*(w-.308)],.084,C.steel);
      b.strut([x+dx*(w-.125),y,dz*w],[x+dx*(w-.435),y+2.04,-dz*(w-.312)],.069,C.rim);
    }
  }
  s.cube(x,9.239,0,2.36,.444,2.372,C.dark);
  s.drum(x,9.912,0,.808,1.031,C.orange);
  s.drum(x,10.471,0,.73,.094,C.ivory);
  s.cube(x-1,9.86,-.805,.123,1.213,.117,C.dark);
  s.ball(x-1,10.516,-.805,.081,.129,.086,C.hot,null,'light',8);
  const shaft=k.group(root,x,.597,0),drill=k.batch(shaft);
  drill.drum(0,3.78,0,.253,8.681,C.steel,null,'metal',18);
  for(let i=0;i<72;i++){
    const r=i*.498;
    drill.cube(.371*Math.sin(r),i*.068,.371*Math.cos(r),.257,.066,.373,i%12<3?C.ochre:C.rim,[0,r,.238],'metal');
  }
  for(let i=0;i<4;i++)drill.drum(0,5.004+i*.239,0,.515,.117,C.dark,null,'metal',16);
  drill.drum(0,5.923,0,.613,.721,C.orange);
  drill.cube(0,5.97,.602,.107,.58,.044,C.dark);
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
  const lever=latch(k,root,b,.39,1.056,3.925);
  b.cube(.39,.918,3.45,1.052,1.343,.736,C.ivory);
  // Remote reserve indicator. Every station reads the colony ledger. Its
  // position on one drum does not assign that drum the entire stored mass.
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
  gauge.flush();b.flush();s.flush();drill.flush();
  const update=(day,t,opt)=>{
    const work=day.ledger?.water?.produced||0;
    const {close=0,cap=0}=day.ledger?.water||{},fraction=cap>0?clamp(close/cap):0;
    column.visible=fraction>0;column.scale.y=fraction;
    root.userData.waterGauge={scope:'colony',kg:close,capacity:cap,fraction};
    shaft.rotation.y=opt.offline||!work?0:-t*3.941;
    shaft.position.y=.597+(opt.offline?.42:.131*Math.sin(1.8*t));canopy.visible=!opt.cut;
    lever(opt.offline?0:opt.activation);
  };
  update.reset=()=>{delete root.userData.waterGauge};
  return update;
}
function oxygen(k,rec,root){
  const b=k.batch(root),cap=k.group(root),s=k.batch(cap);pedestal(b,14.43,8.71,C.mint);
  for(const sx of [-4.46,4.46]){
    b.drum(sx,.395,-.21,1.68,.301,C.dark);
    b.drum(sx,3.443,-.21,1.63,5.904,C.ivory,null,'paint',28);
    s.ball(sx,6.391,-.21,1.624,1.024,1.622,C.ceramic,null,'paint',20);
    s.drum(sx,7.47,-.21,.423,.178,C.steel);
    for(const h of [1.036,5.575,5.984])b.drum(sx,h,-.21,1.654,h===5.984?.149:.336,h<2?C.dark:C.deep,null,'paint',28);
    for(const x of [-.47,.47]){
      b.pipe([sx+x,.568,1.409],[sx+x,5.352,1.409],.049,C.steel,'metal');
      b.pipe([sx+x,5.352,1.409],[sx+x,5.352,1.091],.05,C.steel,'metal');
    }
    for(let i=0;i<11;i++)b.pipe([sx-.47,.775+i*.419,1.422],[sx+.47,.775+i*.419,1.422],.033,C.rim,'metal');
    b.pipe([sx,2.213,-1.41],[sx,2.213,-2.84],.166,C.deep);
    b.pipe([sx,2.213,-2.84],[0,2.213,-2.84],.166,C.deep);
    b.pipe([sx,1.205,.944],[sx,1.205,2.83],.157,C.mint);
    b.pipe([sx,1.205,2.83],[0,1.205,2.83],.157,C.mint);
  }
  b.cube(0,1.924,-.604,4.36,3.263,4.383,C.dark);
  for(let x=-1;x<=1;x++){
    b.drum(x*1.3,3.624,-1.069,.484,1.32,C.steel,null,'metal',14);
    for(let j=0;j<4;j++)b.drum(x*1.3,3.684+j*.181,-1.069,.526,.071,C.orange,null,'paint',14);
  }
  b.cube(0,1.917,2.438,4.15,3.18,1.903,C.ceramic);
  b.drum(0,1.94,3.45,1.201,.256,C.dark,[Q,0,0],'paint',32);
  b.ring(0,1.94,3.617,1.064,.099,C.mint,null,'paint',32);
  const rotor=k.group(root,0,1.94,3.657),blades=k.batch(rotor);
  for(let i=0;i<10;i++){const a=i*TWO/10;
    blades.cube(.577*Math.sin(a),.577*Math.cos(a),0,.199,.691,.062,C.steel,[0,.32,-a+.269],'metal');
  }
  blades.drum(0,0,.039,.293,.274,C.orange,[Q,0,0],'paint',24);
  blades.drum(0,0,.194,.121,.086,C.dark,[Q,0,0],'metal',6);
  for(let i=0;i<8;i++){const a=i*TWO/8;b.pipe([0,1.94,3.9],[1.129*Math.sin(a),1.94+1.129*Math.cos(a),3.9],.019,C.rim,'metal')}
  plaque(b,rec.id,0,3.349,3.414,1.082,C.mint);
  const lever=latch(k,root,b,1.555,1.521,3.624);
  b.flush();s.flush();blades.flush();
  return (day,t,opt)=>{cap.visible=!opt.cut;rotor.rotation.z=opt.offline||!day.ledger?.oxygen?.produced?0:-t*5.073;lever(opt.offline?0:opt.activation)};
}
function greenhouse(k,rec,root){
  const b=k.batch(root),shell=k.group(root),s=k.batch(shell),T=k.T;
  pedestal(b,15.84,10.54,C.mint);
  const arch=k.primitive('G:skin',()=>new T.CylinderGeometry(1,1,1,24,1,false,-Q,PI));
  // Local cylinder axis +Y maps to east-west, local +Z becomes up.
  s.shape(arch,0,.516,0,5,15.62,5,0x93d3c9,[-Q,0,-Q,'XYZ'],'glass');
  for(let i=0;i<=12;i++){
    const x=-7.8+i*1.3;
    s.ring(x,.515,0,5,i%3?.058:.097,i%3?C.ivory:C.ceramic,[0,Q,0],'paint',20,PI,5);
    for(const side of [-1,1])b.cube(x,.412,side*5,.19,.364,.244,C.dark);
  }
  for(let i=0;i<=6;i++){
    const a=i*PI/6;
    s.cube(0,.517+5*Math.sin(a),5*Math.cos(a),15.68,.108,.103,i===0||i===6?C.mint:C.rim,[0,0,0]);
  }
  for(const x of [-7.803,7.803]){
    s.cube(x,2.734,0,.202,4.472,.184,C.steel);
    s.cube(x,1.621,0,.272,2.671,2.414,C.ceramic);
    s.cube(x,1.571,0,.348,2.462,1.963,C.dark);
    for(const z of [-.455,.455])s.cube(x,1.523,z,.404,2.303,.855,C.ivory);
  }
  const rows=k.group(root,0,.962,0),leaves=k.batch(rows),produce=k.group(rows),fruit=k.batch(produce);
  // Fold each leaf about a central vein. Broad leaves arc downward near the tip.
  const leaf=k.primitive('G:leaf',()=>{
    const g=new T.BufferGeometry(),pos=[],idx=[];
    for(let j=0;j<6;j++){
      const u=j/5,w=.021+.48*Math.pow(Math.sin(Math.PI*u),.77);
      for(let a=-1;a<=1;a++)pos.push(a*w,1.11*Math.sin(2.37*u)-Math.abs(a)*w*.39,u);
      if(j!==5)for(let a=0;a<2;a++){const n=j*3+a;idx.push(n,n+3,n+1,n+1,n+3,n+4)}
    }
    g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setIndex(idx);g.computeVertexNormals();return g;
  });
  const rnd=seeded(240919+Number(rec.id.slice(1)));
  // Four 12.5 m × 2 m growing beds. 1.3 m clear central aisle.
  for(const z of [-3.805,-1.655,1.655,3.805]){
    b.cube(0,.587,z,12.61,.619,2.043,C.ivory);
    b.cube(0,.922,z,12.5,.106,2,C.dark);
    for(const dz of [-.967,.967]){
      b.pipe([-6.251,.989,z+dz],[6.251,.989,z+dz],.032,C.tank);
      for(let n=-6;n<=6;n+=2)b.cube(n,.972,z+dz,.084,.116,.084,C.deep);
    }
    b.pipe([-6.394,.741,z+.946],[6.394,.741,z+.946],.058,C.mint);
    for(let x=-6;x<=6;x+=.5){
      for(const dz of [-.64,0,.64]){
        const h=.296+rnd()*.18,phi=rnd()*PI,pz=z+dz;
        leaves.pipe([x,0,pz],[x,h,pz],.012,0x467033,'paint',5);
        for(let j=0;j<6;j++){
          const ang=phi+j*2.39996,l=.244+rnd()*.084-.012*j;
          const green=[0x3a6537,0x749541,0x6d9144,0x648339,0x91ac53,0x4f7b3c][(rnd()*6)|0];
          leaves.shape(leaf,x,.058+j*.143*h,pz,l*.678,l*(.26+j*.062),l,green,[-.074*j,ang,(rnd()-.5)*.37,'YXZ'],'foliage');
        }
        if(rnd()>.683){
          const dx=.079*Math.cos(phi),dz=.079*Math.sin(phi);
          fruit.pipe([x,h,pz],[x+dx,h-.011,pz+dz],.012,0x57833a,'paint',5);
          fruit.ball(x+dx,h-.061,pz+dz,.061,.066,.06,0xbc4e1d,null,'paint',8);
          fruit.drum(x+dx,h,pz+dz,.037,.018,0x699545,null,'paint',5,.34);
        }
      }
    }
    if(Math.abs(z)<2)for(const sign of [-1,1]){
      const p=z+sign*.655;
      s.cube(0,3.39,p,12.48,.103,.107,0xfedab8,null,'light');
      s.cube(0,3.474,p,12.55,.086,.157,C.steel);
      for(const xx of [-5.2,0,5.2])s.pipe([xx,3.508,p],[xx,.515+Math.sqrt(25-p*p),p],.023,C.dark);
    }
  }
  for(const x of [-7.8,7.8]){
    s.cube(x,1.73,0,.445,.596,1.672,C.deep);
    for(const z of [-.361,.361])s.cube(x,1.737,z,.468,.459,.577,0x28505d,null,'window');
    for(const z of [-1.372,1.372]){
      s.cube(x,1.598,z,.192,2.58,.159,C.steel);
      s.cube(x,2.324,z,.24,.584,.194,C.ok,null,'light');
    }
    s.cube(x,2.991,0,.358,.167,3.33,C.ochre);
  }
  b.cube(0,.279,0,14.84,.055,1.107,C.steel);
  for(let x=-7;x<=7;x++)b.cube(x,.315,0,.037,.026,1.033,C.ochre);
  casing(b,-1.043,.978,5.21,2.111,1.901,1.204,C.mint);
  b.cube(1.55,.994,5.096,1.462,1.962,.637,C.ceramic);
  b.cube(1.55,.627,5.43,.751,.283,.073,C.dark);
  for(const x of [1.37,1.73])b.pipe([x,.65,5.45],[x,.101,5.938],.088,C.deep);
  const lever=latch(k,root,b,1.55,1.43,5.6);
  plaque(b,rec.id,-1.061,1.35,5.842,1.344,C.mint);
  const channels=[];
  for(let j=0;j<4;j++){
    const g=k.group(root);const a=k.batch(g);
    for(const z of [-4.94,4.94])a.cube(-5.8+j*3.87,.85,z,3.68,.083,.085,C.ok,null,'light');
    a.flush();channels.push(g);
  }
  // A light-tight harvest interlock. The two sample carriers remain on
  // telescoping guides; no cargo mesh is spawned when the ledger first credits food.
  const tray=k.group(root),boxes=k.batch(tray),slats=[];
  const centerX=5.02,doorZ=6.328,rollY=1.405,rollR=.132,initialZ=5.607;
  tray.name='Harvest • extraction deck';
  b.cube(centerX,.044,6.121,3.021,.087,2.704,C.dark);
  for(const dx of [-1.611,1.611]){
    b.cube(centerX+dx,.842,4.966,.224,.309,.244,C.dark);
    b.cube(centerX+dx,.842,5.074,.143,.229,.071,C.mint);
  }
  b.cube(centerX,.758,4.875,3.146,1.518,.123,C.steel);
  b.cube(centerX,1.751,5.611,3.343,.221,1.632,C.ivory);
  b.cube(centerX,1.524,6.447,3.044,.269,.073,C.ivory);
  b.cube(centerX,1.409,6.473,2.923,.067,.068,C.dark);
  b.cube(centerX,1.749,6.471,3.321,.11,.089,C.dark);
  for(const sign of [-1,1]){
    const px=centerX+sign*1.549;
    b.cube(px,.828,5.563,.136,1.633,1.472,C.ceramic);
    b.cube(px,.803,6.31,.154,1.559,.133,C.dark);
    b.cube(px,.807,6.383,.062,1.212,.024,C.ochre);
    b.cube(px,.61,5.476,.165,.194,1.234,C.orange);
    for(const y of [.103,1.532])b.drum(px,y,6.394,.042,.044,C.rim,[Q,0,0],'metal',6);
  }
  for(let j=0;j<11;j++){
    const slat=k.group(root),bar=k.batch(slat);
    bar.cube(0,0,0,2.957,.116,.068,j===0?C.ochre:C.steel);
    bar.cube(0,.025,.035,2.931,.041,.02,j===0?C.orange:C.rim);
    if(j===0)bar.cube(0,-.032,.052,.477,.036,.065,C.dark);
    bar.flush();slats.push(slat);
  }
  const permit=[C.hot,C.ok].map(tint=>{
    const panel=k.group(root),lamp=k.batch(panel);
    for(let i=0;i<5;i++)lamp.cube(centerX+(i-2)*.299,1.749,6.522,.242,.071,.019,tint,null,'light');
    lamp.flush();return panel;
  });
  for(let i=0;i<2;i++){
    const x=4.31+1.42*i;
    for(const sign of [-1,1]){
      const rx=x+sign*.457;
      b.cube(rx,.053,6.083,.131,.107,2.697,C.rim);
      b.cube(rx,.108,7.426,.136,.218,.064,C.ochre);
    }
    boxes.cube(x,.159,initialZ,1.388,.105,1.129,C.dark);
    casing(boxes,x,.735756,initialZ,1.344,1.016,1.031,C.ochre);
    boxes.cube(x,.586,initialZ+.579,.714,.31,.09,C.deep);
    for(const s of [-1,1])boxes.ball(x+s*.067,.606,initialZ+.636,.099,.045,.025,C.leaf,[0,0,s*.63],'paint',10);
    boxes.cube(x,.548,initialZ+.635,.026,.113,.031,C.bright);
    for(let j=0;j<7;j++)boxes.cube(x-.123+j*.042,1.151,initialZ+.531,.013+.012*(j%2),.092,.011,C.dark);
  }
  boxes.flush();b.flush();s.flush();leaves.flush();fruit.flush();
  return (day,t,opt)=>{
    const age=day.sol-rec.sol,active=opt.activation;
    shell.visible=!opt.cut;
    const growth=smooth(clamp(age/35));
    rows.scale.y=.133+growth*(1-(day.dust||0)*.22);produce.visible=age>=31;
    const dispatch=age<35?0:age===35?opt.phase:1;
    const lift=1.409*smooth((dispatch-.026)/.404);
    slats.forEach((g,i)=>{
      const y=.1665+i*.119+lift,bend=Math.max(0,y-rollY),angle=Math.min(Q,bend/rollR);
      g.rotation.x=-angle;
      g.position.set(centerX,Math.min(y,rollY)+rollR*Math.sin(angle),doorZ-rollR*(1-Math.cos(angle))-Math.max(0,bend-Q*rollR));
    });
    permit[0].visible=dispatch<.425;permit[1].visible=!permit[0].visible;
    tray.position.z=1.188*smooth((dispatch-.429)/.525);
    tray.userData.interlockOpen=dispatch>=.425;
    tray.userData.dispatched=dispatch>=.954;

    lever(active);channels.forEach((g,i)=>g.visible=active>=.84&&(age>0||opt.phase>.46+i*.117));
  };
}
export function industry(k,rec,root){
  return ({P:power,I:ice,O:oxygen,G:greenhouse})[rec.type](k,rec,root);
}
