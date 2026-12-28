import {layout} from './layout.js';
import {helmetPose} from './helmet.js';
import {fitRestraints} from './restraints.js';
import {landingPose,cabinSpec,cabinStation,crewScale} from './motion.js';
import {C,TWO,PI,Q} from './kit.js';

// Slots follow the arrival manifest, starting at zero, in four banks of four.
// Retain a fixed upright sightline at visor height rather than inheriting
// the small idle helmet animation. The camera is tied to the moving cabin.
export function cabinView(id,phase,slot=0,crewId,seconds){
  const pad=layout[id];
  if(!pad||id[0]!=='D')throw RangeError('Flight pad '+id);
  const {altitude,suspension}=landingPose(phase),{x,z}=cabinStation(slot);
  const index=typeof crewId==='string'?Number(crewId.slice(1))-1:slot;
  const tall=crewScale(index),y=altitude+suspension;
  const eye=[pad.x+x,y+cabinSpec.footY+(1.56-cabinSpec.heel)*tall,pad.z+z];
  // When a specific restrained passenger is followed, transform the eye
  // through exactly the same neck joint as Helmet.localToWorld(0,.213,0).
  // Omitting seconds preserves legacy fixed-height cabin cameras.
  if(Number.isFinite(seconds)&&index>=96){
    const r=helmetPose(index,seconds,phase),h=.213*tall;
    const cx=Math.cos(r.x),sx=Math.sin(r.x),cy=Math.cos(r.y),sy=Math.sin(r.y),cz=Math.cos(r.z),sz=Math.sin(r.z);
    eye[0]-=cy*sz*h;eye[1]+=(cx*cz-sx*sy*sz-1)*h;eye[2]+=(sx*cz+cx*sy*sz)*h;
  }
  const outer=Math.abs(x)>.98,row=slot>>2;
  const angle=(outer?[75,75,49,40]:[105,75,51,39])[row]*Math.sign(x)*PI/180;
  const at=[pad.x+2.66*Math.sin(angle),y+6.174,pad.z+2.66*Math.cos(angle)];
  const focus=Math.hypot(...eye.map((v,i)=>at[i]-v));
  return {eye,at,up:[0,1,0],mm:17,aperture:6.3,focus,section:false};
}

// Inside-facing liner. It is only submitted for an on-board camera. The shell,
// suspension, footplates, travellers and hold all use the same sprung frame.
function liner(k,body,east){
  const room=k.group(body),b=k.batch(room),T=k.T;
  room.name='D • cabin liner';room.visible=false;
  const once=(name,make)=>k.primitive('D:liner:'+name,make);
  const cylinder=(r0,r1,y0,y1,col,kind='foliage')=>{
    const surface=once('wall:'+r0+':'+r1,()=>new T.CylinderGeometry(r1,r0,1,72,1,true));
    b.shape(surface,0,(y0+y1)/2,0,1,y1-y0,1,col,null,kind);
  };
  cylinder(2.764,2.707,4.674,5.927,C.steel);
  cylinder(2.707,2.706,5.927,5.982,C.ochre);
  cylinder(2.705,2.517,5.982,6.736,0x82bcbb,'glass');
  cylinder(2.517,2.434,6.736,6.921,C.ivory);
  b.drum(0,6.956,0,2.445,.074,C.steel,null,'paint',48);
  b.drum(0,6.892,0,1.059,.112,C.dark,null,'paint',48);
  for(const r of [.698,1.674,2.258])b.ring(0,6.825,0,r,.035,C.cool,[Q,0,0],'light',48);
  b.ring(0,6.766,0,2.437,.047,C.dark,[Q,0,0],'paint',48);
  b.ring(0,5.956,0,2.691,.031,C.rim,[Q,0,0],'metal',48);
  b.ring(0,5.851,0,2.706,.017,C.cool,[Q,0,0],'light',48);
  b.ring(0,4.774,0,2.754,.029,C.hot,[Q,0,0],'light',48);
  // Tie the service panel into the two forward uprights and the sill rail.
  b.cube(0,6.046,2.467,1.304,.389,.02,C.dark);
  for(const side of [-1,1]){
    b.cube(side*1.085,5.94,2.428,.177,.902,.119,C.steel);
    b.cube(side*1.102,5.94,2.363,.057,.416,.017,C.ochre);
    for(const h of [5.615,6.265])b.drum(side*1.102,h,2.36,.031,.026,C.rim,[Q,0,0],'paint',6);
  }
  for(let i=0;i<12;i++){
    const q=TWO*i/12,s=Math.sin(q),c=Math.cos(q),t=q+PI/12;
    const rail=(r,h)=>[s*r,h,c*r];
    const station=(r,h)=>[Math.sin(t)*r,h,Math.cos(t)*r];
    b.strut(rail(2.686,5.904),rail(2.467,6.822),.138,C.ivory);
    b.strut(rail(2.623,5.929),rail(2.395,6.775),.046,C.steel);
    b.strut(rail(.898,6.879),rail(2.465,6.879),.082,C.rim);
    for(const v of [-1,1]){
      const a=q+v*.032;
      b.pipe([2.692*Math.sin(a),5.929,2.692*Math.cos(a)],[2.503*Math.sin(a),6.733,2.503*Math.cos(a)],.016,C.black);
    }
    b.cube(...station(2.47,6.795),.826,.132,.113,C.dark,[0,t,0]);
    b.cube(...station(2.404,6.784),.721,.04,.025,C.cool,[0,t,0],'light');
    b.cube(...station(2.692,5.842),.48,.106,.085,C.dark,[0,t,0]);
    b.cube(...station(2.642,5.842),.238,.035,.017,C.ochre,[0,t,0]);
    if(i!==0&&i!==11){
      // The two aft corner seat backs and head rests run through this
      // bulkhead. Split each of their vents into separately bolted plenums,
      // leaving a 248 mm chase centred 100 mm off the local vent axis.
      // Each louvre terminates inside its own sill, clear of the restraints.
      // The east-pad transport also seats passengers in the front row.
      // The original west-pad transport retains its solid forward grilles.
      const aft=i===4?1:i===7?-1:0,forward=east?(i===1?1:i===10?-1:0):0;
      const vent=(r,y,w,h,d,colour,lip=0)=>{
        // At the forward corners the full forearm arc fits the bulkhead
        // but needs a recess in the grille and its black backing only.
        if(!aft&&(!forward||!lip)){b.cube(...station(r,y),w,h,d,colour,[0,t,0]);return}
        const mid=aft ? .100*aft : .064*forward,half=(aft ? .124 : .077)+lip,[x,,z]=station(r,y);
        for(const [lo,hi] of [[-w/2,mid-half],[mid+half,w/2]]){
          const dx=(lo+hi)/2;
          b.cube(x+dx*Math.cos(t),y,z-dx*Math.sin(t),hi-lo,h,d,colour,[0,t,0]);
        }
      };
      vent(2.691,5.459,.862,.568,.101,C.deep);
      vent(2.631,5.459,.738,.432,.023,C.black,.012);
      for(let j=0;j<6;j++)vent(2.613,5.289+j*.068,.677,.037,.018,C.steel,.020);
      for(const v of [-1,1])for(const h of [5.216,5.702]){
        const a=t+v*.144;
        b.drum(Math.sin(a)*2.652,h,Math.cos(a)*2.652,.017,.061,C.rim,[Q,a,0,'YXZ'],'paint',6);
      }
    }
    for(const h of [6.069,6.544]){
      const r=2.559-(h-6.069)*.27;
      b.drum(s*r,h,c*r,.03,.075,C.rim,[Q,q,0,'YXZ'],'metal',6);
    }
  }
  b.flush();return room;
}

function stores(k,body){
  const racks=k.group(body),b=k.batch(racks);
  racks.name='D • supply hold';racks.visible=false;
  for(const side of [-1,1])for(const stack of [0,1]){
    const x=side*.763,y=2.672+1.012*stack;
    b.cube(x,y,-1.302,1.476,1.012,1.442,stack?C.ivory:C.rim);
    for(const s of [-1,1]){
      b.cube(x+s*.477,y,-1.304,.083,1.012,1.486,C.deep);
      b.cube(x+s*.65,y,-.555,.085,.883,.061,C.dark);
    }
    b.cube(x,y+.338,-.559,1.016,.08,.045,C.ochre);
    b.cube(x,y-.273,-.559,.871,.089,.047,C.dark);
  }
  b.cube(0,3.162,-.46,2.95,.913,.164,C.steel);
  b.flush();return racks;
}

function display(k,g,event,isInside){
  const y=isInside?6.046:3.162,z=isInside?2.435:-.351;
  const screen=k.group(g,0,y,z),b=k.batch(screen);
  screen.name='D • waybill '+event.id;screen.visible=false;
  if(isInside){screen.rotation.y=PI;screen.scale.setScalar(.456)}
  b.cube(0,0,0,2.798,.782,.105,C.black);
  b.cube(-.669,.125,.063,.023,.441,.011,C.rim);
  b.text(event.id,-.981,.124,.067,.175,C.ochre,'light');
  b.text(String(event.food)+' KG',.327,.086,.071,.234,C.cool,'light');
  for(let i=0;i<cabinSpec.capacity;i++){
    b.cube((i-7.5)*.157,-.23,.071,.121,.066,.015,i<event.people?C.ok:C.dark,null,'light');
  }
  b.flush();return screen;
}

// The forward pallet rail is vacant in E14. Mount the roster on the
// exposed deck ahead of the four empty restraints, clear of their pads.
function rosterPlate(k,body,flight,arrivals){
  const plate=k.group(body,0,4.6795,2.125),b=k.batch(plate);
  plate.rotation.x=-Q;plate.name='D • roster '+flight.id;
  const serial=arrivals[0]+'-'+arrivals.at(-1).slice(1);
  const seats=flight.people+'/'+cabinSpec.capacity;
  plate.userData={first:arrivals[0],last:arrivals.at(-1),seats:flight.people,capacity:cabinSpec.capacity};
  b.cube(0,0,.032,2.584,.453,.064,C.steel,null,'rubber');
  b.cube(0,0,.071,2.513,.402,.014,C.ink);
  b.cube(.209,0,.087,.016,.279,.015,C.steel);
  b.text(serial,-.509,0,.089,.157,C.bright,'light');
  b.text(seats,.729,0,.089,.164,C.ok,'light');
  for(const side of [-1,1]){
    b.cube(side*1.204,0,.084,.049,.361,.012,C.orange);
    for(const sign of [-1,1])b.drum(side*1.12,sign*.16,.086,.021,.017,C.rim,[Q,0,0],'metal',6);
  }
  b.flush();return plate;
}
export function fitCabin(k,body,pad,events){
  const cabin=liner(k,body,pad===layout.D02),hold=stores(k,body),deck=k.group(body),b=k.batch(deck);
  deck.name='D • seat indicators';deck.visible=false;
  const stations=[];
  for(let i=0;i<cabinSpec.capacity;i++){
    const {x,z}=cabinStation(i);
    b.cube(x,4.734,z+.347,.519,.006,.045,C.black);
    const g=k.group(deck,x,0,z),l=k.batch(g);
    g.name='D • station '+String(i+1).padStart(2,'0');
    l.cube(0,4.741,.347,.462,.008,.026,C.ok,null,'light');
    l.cube(0,5.758,-cabinSpec.backZ,.391,.022,.073,C.ok,null,'light');
    l.flush();stations.push(g);
  }
  b.flush();
  const screens=events.map(e=>({event:e,inner:display(k,cabin,e,true),section:display(k,hold,e,false)}));
  const restraints=fitRestraints(k,body);
  let roster;
  return (flight,arrivals,offset,opt)=>{
    restraints(flight,arrivals);
    const eye=opt.eye,y=eye?.[1]-offset;
    const inside=!!flight&&!!eye&&!opt.cut&&y>4.685&&y<6.862&&Math.hypot(eye[0]-pad.x,eye[2]-pad.z)<2.64;
    cabin.visible=inside;hold.visible=!!flight&&!!opt.cut;
    deck.visible=cabin.visible||hold.visible;
    const show=hold.visible&&flight.id==='E14'&&arrivals.length===flight.people;
    if(show&&!roster)roster=rosterPlate(k,body,flight,arrivals);
    if(roster)roster.visible=show;
    for(const [i,g] of stations.entries()){
      g.userData.occupant=flight?arrivals[i]||null:null;
      g.visible=!!g.userData.occupant;
    }
    for(const q of screens){
      q.inner.visible=cabin.visible&&q.event===flight;
      q.section.visible=hold.visible&&q.event===flight;
    }
  };
}
