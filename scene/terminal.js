import {C,PI,Q,TWO,smooth,clamp} from './kit.js';
import {layout} from './layout.js';
const pad=layout.D02;
const here=(x,y,z)=>Object.freeze([pad.x+x,y,pad.z+z]);
const lineX=10.26;
const beacons=Object.freeze(Array.from({length:10},(_,i)=>{
  const z=10-i*20/9;
  return Object.freeze({id:'D02-B'+String(i+1).padStart(2,'0'),frame:1897+i,left:here(-lineX,.432,z),right:here(lineX,.432,z)});
}));
export const terminalSpec=Object.freeze({
  origin:here(-12.5,1.62,7.98),contact:here(-12.26,1.62,7.98),detent:here(-12.62,1.92,7.98),
  contactFrame:1885,detentFrame:1891,armedFrame:1892,beacons
});
// Connector and beacon states are absolute functions of the selected sol,
// its sub-frame phase, and the reading of the film clock. No timers to reset.
export function terminalPose(sol,phase,seconds=0){
  const f=sol<535?-1:sol>535?35:34*clamp(phase);
  const travel=.66*smooth(f/13),drop=.29*smooth((f-14)/5);
  const engaged=f>=13,locked=f>=19,armed=f>=20;
  const pairs=beacons.filter(b=>1872+f+1e-8>=b.frame).length;
  const wave=((seconds*24-1907)/2.125%14+14)%14;
  const sweep=sol>535&&wave<10?Math.floor(wave):-1;
  return {travel,drop,engaged,locked,armed,pairs,sweep};
}

// D02 has a western feed, a draw-out switchgear bay and two inset rows of
// approach lights. Route every above-grade assembly outside the foot circles.
function connector(k,root){
  const [x,y,z]=terminalSpec.origin;
  const bay=k.group(root,x-pad.x,y,z-pad.z),b=k.batch(bay);
  bay.name='D02 • west switchgear';
  const part=(name,make,parent=bay)=>{
    const group=k.group(parent),ink=k.batch(group);group.name='D02 • '+name;make(ink);ink.flush();return group;
  };
  // Lower plate is bedded directly on the .2025 m peripheral slab.
  b.cube(0,-1.33475,-.592,3.596,.1655,1.484,C.dark);
  b.cube(0,-.129,-.921,3.416,2.246,.961,C.ivory);
  b.cube(0,-.125,-.423,3.279,2.087,.048,C.steel);
  b.cube(0,.06,-.388,3.146,1.548,.029,C.ink);
  b.cube(0,1.041,-.538,3.632,.094,1.708,C.dark);
  b.cube(0,1.048,.318,3.564,.037,.019,C.mint);
  for(const sign of [-1,1]){
    b.cube(sign*1.626,-.111,-.396,.108,2.21,.528,C.dark);
    b.cube(sign*1.626,.799,-.122,.113,.342,.028,C.orange);
    b.cube(sign*1.626,-.102,-.124,.117,1.031,.028,C.rim);
    b.cube(sign*1.619,-1.172,-.541,.226,.157,1.129,C.steel);
    for(const h of [-1.012,-.642,-.375,.293,.63,.907]){
      b.drum(sign*1.626,h,-.101,.029,.031,C.foam,[Q,0,0],'metal',6);
    }
  }
  // Keep the ID on the fixed half, visible during the full switching cycle.
  b.cube(.965,.674,-.204,1.163,.557,.351,C.dark);
  b.cube(.476,.678,-.022,.078,.453,.026,C.mint);
  b.text('D02',1.02,.694,.003,.279,C.bright,'light');
  b.cube(-1.031,.674,-.214,.92,.469,.323,C.steel);
  b.cube(-1.031,.674,-.044,.85,.415,.044,C.ink);
  for(let j=0;j<3;j++)b.cube(-1.199+j*.154,.675,-.014,.06,.205,.018,C.ochre,[0,0,-.433]);
  b.cube(-.722,.675,-.014,.032,.268,.018,C.bright);
  for(const side of [-1,1]){
    const u=side*.774;
    b.cube(u,-.961,-.264,1.487,.484,.287,C.ceramic);
    b.cube(u,-.957,-.113,1.348,.359,.027,C.dark);
    for(let j=0;j<8;j++)b.cube(u-.535+j*.154,-.957,-.086,.033,.234,.039,C.rim,[0,0,-.175]);
  }
  b.cube(0,-.633,-.024,3.141,.127,.728,C.dark);
  b.cube(0,-.627,.346,2.985,.039,.017,C.orange);
  for(let i=0;i<16;i++)b.cube(-1.355+.093*i,-.626,.356,.016,.052,.008,C.black,[0,0,-.45]);
  // The shoe slides on the two ground rails. Top face at -.438 m.
  for(const offset of [-.168,.168])b.cube(-.595,-.50375,offset,1.76,.1315,.112,C.rim,null,'metal');
  // Axial guide and the fixed output bushing. The contact faces are the only
  // opposing elements to reach x=.240. No cosmetic rim penetrates either face.
  b.cube(-1.472,-.119,-.013,.179,.901,.714,C.steel);
  b.drum(-1.332,0,0,.245,.101,C.deep,[0,0,Q],'metal',32);
  b.drum(-1.252,0,0,.202,.059,C.rim,[0,0,Q],'metal',28);
  b.cube(1.186,-.118,-.029,.731,.903,.666,C.deep);
  b.cube(1.186,-.117,.314,.635,.801,.024,C.dark);
  b.cube(1.186,-.16,.332,.559,.213,.026,C.ink);
  for(const h of [-.431,.165])for(const u of [.967,1.405])b.drum(u,h,.346,.029,.032,C.rim,[Q,0,0],'metal',6);
  b.drum(.666,0,0,.324,.309,C.ivory,[0,0,Q],'paint',40);
  b.drum(.442,0,0,.351,.139,C.dark,[0,0,Q],'paint',40);
  for(let n=0;n<3;n++)b.drum(.541+n*.109,0,0,.328,.037,C.deep,[0,0,Q],'paint',40);
  b.drum(.339,0,0,.298,.067,C.rim,[0,0,Q],'metal',40);
  part('stationary contact',s=>s.drum(.27275,0,0,.197,.0655,0xcf7940,[0,0,Q],'paint',40));
  b.cube(.442,-.46025,0,.096,.2185,.414,C.steel);
  const carriage=k.group(bay);carriage.name='D02 • plug carriage';
  part('slider',s=>{
    s.cube(-.119,-.362,0,.57,.152,.485,C.steel);
    s.cube(-.119,-.265,0,.268,.042,.246,C.dark);
    s.cube(-.119,-.361,.247,.487,.069,.021,C.mint);
    s.drum(-.175,0,0,.244,.431,C.ochre,[0,0,Q],'paint',36);
    s.drum(.07425,0,0,.236,.0675,C.dark,[0,0,Q],'metal',36);
    for(let i=0;i<4;i++)s.drum(-.351+i*.029,0,0,.252,.012,C.dark,[0,0,Q],'rubber',36);
    s.cube(-.12,.222,0,.246,.156,.296,C.steel);
  },carriage);
  part('moving contact',s=>s.drum(.174,0,0,.176,.132,0xf9af60,[0,0,Q],'paint',36),carriage);
  const piston=part('drawbar',s=>s.drum(.5,0,0,.127,1,C.rim,[0,0,Q],'chrome',24));
  piston.position.x=-1.2225;
  // A spring shoe falls only after the horizontal shuttle is seated.
  b.cube(-.12,.916,0,.605,.156,.522,C.ivory);
  b.cube(-.12,.831,0,.41,.014,.402,C.steel);
  b.cube(-.12,.921,.273,.482,.057,.033,C.orange);
  const rod=part('retainer rod',s=>s.drum(-.12,-.5,0,.074,1,C.rim,null,'chrome',20));
  rod.position.y=.824;
  const latch=part('retainer',s=>{
    s.cube(-.12,.654,0,.189,.128,.252,C.orange);
    s.cube(-.12,.654,.134,.125,.056,.021,C.ink);
  });
  const open=part('inhibit',s=>s.cube(1.186,-.16,.354,.434,.118,.022,C.warn,null,'light'));
  const ready=part('interlock',s=>s.cube(1.186,-.16,.354,.434,.118,.022,C.ok,null,'light'));
  const sense=part('continuity',s=>s.cube(1.186,.045,.346,.387,.035,.02,C.hot,null,'light'));
  b.flush();
  return state=>{
    carriage.position.x=state.travel-.66;
    piston.scale.x=.172+state.travel;
    latch.position.y=-state.drop;
    rod.scale.y=.106+state.drop;
    sense.visible=state.engaged;open.visible=!state.armed;ready.visible=state.armed;
  };
}
export function fitTerminal(k,root){
  const oper=connector(k,root),b=k.batch(root);
  const rails=k.group(root),track=k.batch(rails);
  rails.name='D02 • guide rails';
  const rings=k.group(root),rim=k.batch(rings),approach=k.group(root),high=k.batch(approach),landed=k.group(root),safe=k.batch(landed);
  rings.name='D02 • perimeter';approach.name='D02 • approach';landed.name='D02 • on stand';
  // Flush optical inlays sit outside the circular load area and wheel path.
  for(const s of [-1,1]){
    // Keep both rows clear of the cabinet and the 9.91 m raised deck.
    // The rail is shimmed above the pavement marks, on paired steel feet.
    track.cube(s*lineX,.26,0,.676,.055,21.716,C.dark);
    for(const d of [-.299,.299])track.cube(s*lineX+d,.295,0,.037,.015,21.632,C.rim);
    for(const item of beacons)for(const d of [-.231,.231]){
      const stop=clamp(item.left[2]-pad.z,-9.68,9.68);
      track.cube(s*lineX+d,.2175,stop,.054,.03,.151,C.steel,null,'rubber');
    }
    for(const u of [-1,1]){
      b.cube(s*4.584,.215,12.293+u*.281,3.715,.024,.194,C.mint,[0,s*u*.153,0]);
      b.cube(s*2.694,.215,12.293,.141,.024,1.344,C.ivory);
    }
  }
  // A ground stencil is readable from the southern ingress.
  const label=k.group(root,0,.228,12.294),ink=k.batch(label);
  label.rotation.x=-Q;ink.text('D02',0,0,0,1.339,C.ivory);ink.flush();
  track.flush();
  const rows=beacons.map((pair,i)=>{
    const lit=k.group(root),glow=k.batch(lit),tick=k.group(root),pulse=k.batch(tick);
    const off=k.group(root),unlit=k.batch(off);off.name=pair.id+' • dark';
    lit.name=pair.id;tick.name=pair.id+' • sweep';
    for(const [x,y,z] of [pair.left,pair.right]){
      const u=x-pad.x,v=z-pad.z;
      b.cube(u,.33575,v,.537,.0965,1.756,C.steel);
      unlit.cube(u,y,v,.526,.096,1.485,C.ink,null,'rubber');
      glow.cube(u,y,v,.526,.096,1.485,C.ok,null,'light');
      for(const dz of [-.803,.803])b.cube(u,.42,v+dz,.495,.072,.064,C.rim);
      pulse.cube(u,.49,v,.496,.02,1.446,C.bright,null,'light');
    }
    unlit.flush();glow.flush();pulse.flush();
    return state=>{lit.visible=i<state.pairs;off.visible=!lit.visible;tick.visible=i===state.sweep};
  });
  for(let j=0;j<24;j++){
    // Leave space at both tower bases, the incoming feed and the cabinet.
    if([8,16,18,20].includes(j))continue;
    const a=j*TWO/24,x=Math.sin(a)*16.24,z=Math.cos(a)*16.24;
    b.drum(x,.271,z,.211,.137,C.dark,null,'paint',10);
    b.drum(x,.4195,z,.129,.16,C.deep,null,'window',10);
    rim.drum(x,.4195,z,.139,.161,C.ok,null,'light',10);
    b.drum(x,.51,z,.162,.021,C.rim,null,'metal',10);
  }
  // Wind-resistant twin spars and four landing-state lamps at each end.
  for(const s of [-1,1]){
    const x=s*13.73,z=-7.203;
    b.cube(x,.332,z,1.262,.259,1.572,C.dark);
    for(const side of [-1,1]){
      const dx=side*.389;
      b.cube(x+dx,.518,z,.351,.113,.651,C.steel);
      b.cube(x+dx,3.682,z,.146,6.215,.169,C.ivory);
      for(let j=0;j<5;j++){
        b.cube(x+dx,1.216+j*1.185,z,.16,.535,.184,C.deep);
        b.strut([x+dx,1.216+j*1.185,z+side*.102],[x-dx,2.401+j*1.185,z+side*.102],.054,C.steel);
      }
    }
    b.cube(x,7.132,z,1.861,.685,.471,C.dark);
    b.cube(x,7.493,z,1.972,.037,.599,C.mint);
    for(let j=0;j<4;j++){
      const u=x+(j-1.5)*.444;
      b.cube(u,7.105,z+.237,.367,.381,.009,C.ink);
      high.cube(u,7.105,z+.25,.343,.337,.02,C.hot,null,'light');
      safe.cube(u,7.105,z+.25,.343,.337,.02,C.ok,null,'light');
    }
    b.cube(x,6.372,z+.152,1.259,.612,.159,C.dark);
    b.text('D02',x,6.38,z+.239,.34,C.bright);
    b.cube(x,7.6695,z,.214,.316,.21,C.steel);
    rim.drum(x,7.987,z,.152,.319,C.ok,null,'light',12);
  }
  // Armoured incoming line from the access corridor turns inside the rim.
  const route=[[-16.22,.394,0],[-15.51,.394,0],[-14.215,.394,5.628],[-12.5,.394,6.235],[-12.5,.394,6.593]];
  for(let j=0;j<route.length-1;j++){
    const a=route[j],p=route[j+1];b.pipe(a,p,.09,C.dark,'rubber',12);
    if(j) b.ball(...a,.139,.139,.139,C.deep,null,'paint',12);
    if(j===1)for(let i=0;i<4;i++){
      const u=(i+.5)/4,x=a[0]+u*(p[0]-a[0]),z=a[2]+u*(p[2]-a[2]);
      b.cube(x,.254,z,.374,.103,.225,C.steel);
      b.drum(x,.394,z,.109,.151,C.mint,[Q,.226,0,'YXZ'],'paint',12);
    }
  }
  b.flush();rim.flush();high.flush();safe.flush();
  const display=(state,down)=>{
    oper(state);rows.forEach(step=>step(state));
    rings.visible=state.armed;approach.visible=state.armed&&!down;landed.visible=state.armed&&down;
  };
  const update=(day,t,opt,flight)=>{
    const state=terminalPose(day.sol,opt.phase,t),down=!!flight&&opt.phase>=.58;
    display(state,down);
    root.userData.terminal={...state,down};
  };
  update.reset=()=>{display(terminalPose(0,0),false);delete root.userData.terminal};
  update.reset();return update;
}
