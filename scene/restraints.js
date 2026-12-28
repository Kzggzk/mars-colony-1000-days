// Retrofit on the seventh transport. Every yoke is sized from the same suit
// as the occupant. The footplate is the datum, independent of ship altitude.
import {C,Q} from './kit.js';
import {cabinSpec,cabinStation,crewScale} from './motion.js';

function bowProfile(k){
  return k.primitive('D:yoke',()=>{
    // Extrude the side section across the shoulder. The underside rests
    // on the pad at 1.401 m in suit coordinates. Local -X becomes +Z.
    const path=new k.T.Shape();
    path.moveTo(.369,.69);path.lineTo(.369,1.244);
    path.quadraticCurveTo(.369,1.493,.132,1.493);
    path.lineTo(-.075,1.493);
    path.quadraticCurveTo(-.288,1.493,-.288,1.269);
    path.lineTo(-.288,1.204);path.lineTo(-.202,1.204);
    path.lineTo(-.202,1.265);path.quadraticCurveTo(-.202,1.401,-.074,1.401);
    path.lineTo(.132,1.401);
    path.quadraticCurveTo(.286,1.401,.286,1.244);path.lineTo(.286,.69);path.closePath();
    return new k.T.ExtrudeGeometry(path,{depth:.09,bevelEnabled:false,curveSegments:9});
  });
}
function restraint(k,assembly,id,i){
  const {x,z}=cabinStation(i),scale=crewScale(Number(id.slice(1))-1);
  const height=cabinSpec.footY-cabinSpec.heel*scale;
  const mount=k.group(assembly,x,0,z),bearings=k.batch(mount);
  mount.name='D • support '+id;
  const pad=k.group(mount),packing=k.batch(pad);pad.name='D • lumbar '+id;
  // Centre the elastomer shim in the uninterrupted strip of the pack,
  // below the service socket and above the rounded edge of the pack shell.
  const back=-.371*scale,face=-cabinSpec.backZ+.058;
  packing.cube(0,5.656,(back+face)/2,.321,.024,back-face,C.dark,null,'rubber');
  packing.flush();
  const frame=k.group(mount,0,height,0),b=k.batch(frame);
  frame.name='D • shoulder rig '+id;frame.scale.setScalar(scale);
  const accent=[C.ochre,C.mint,C.orange,C.deep][i>>2];
  for(const s of [-1,1]){
    // Brackets terminate on the broad face of the fixed green backboard.
    const datum=-cabinSpec.backZ+.04,end=-.369*scale;
    bearings.cube(s*.33*scale,5.492,(end+datum)/2,.064,.128,end-datum,C.rim,null,'rubber');
    b.shape(bowProfile(k),s*.336-.045,0,0,1,1,1,C.ink,[0,Q,0]);
    b.cube(s*.314,1.378,0,.129,.046,.138,C.dark,null,'rubber');
    b.cube(s*.336,1.501,0,.092,.016,.148,accent);
    b.cube(s*.336,1.502,-.084,.093,.018,.019,C.bright);
    b.drum(s*.336,1.254,.244,.055,.107,C.steel,[0,0,Q],'metal',16);
    b.drum(s*.396,1.254,.244,.033,.015,C.ochre,[0,0,Q],'paint',10);
    // The chest webbing leaves the suit control interface exposed.
    const upper=[s*.336,1.246,.25],mid=[s*.221,1.147,.267],endBelt=[s*.206,.928,.311];
    b.strut(upper,mid,.069,C.dark,'rubber');
    b.strut(mid,endBelt,.069,C.dark,'rubber');
    b.strut([s*.312,1.225,.285],[s*.221,1.145,.302],.017,accent);
    b.strut([s*.221,1.145,.302],[s*.208,.953,.341],.017,accent);
    b.cube(s*.166,.922,.314,.112,.096,.071,C.rim);
    b.cube(s*.336,1.094,-.371,.089,.092,.025,accent);
  }
  b.cube(0,.922,.316,.281,.102,.065,C.dark);
  b.cube(0,.922,.357,.125,.085,.026,C.ochre);
  b.cube(0,.923,.372,.073,.027,.009,C.ink);
  bearings.flush();b.flush();
}

// One reusable assembly per manifest; only occupied stations carry a yoke.
// Retain the same 16-station arrangement and all of the original deck mounts.
export function fitRestraints(k,body){
  const flown=new Map();
  return (flight,arrivals)=>{
    if(flight?.start>=670&&!flown.has(flight.id)){
      const rig=k.group(body);rig.name='D • passenger restraints '+flight.id;
      arrivals.forEach((id,i)=>restraint(k,rig,id,i));
      flown.set(flight.id,rig);
    }
    for(const [id,rig] of flown)rig.visible=id===flight?.id;
  };
}
