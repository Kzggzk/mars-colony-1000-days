// Coordinates are local to a pad. +Z points out of the cargo bay. The
// unloaded ramp consists of two straight wheel guides sharing this profile.
// All values are metres and radians. Landing, roll-out and seating use the
// same eased suspension offset. No integration from the preceding frame.
import {clamp,smooth,Q} from './kit.js';

const floorY=2.32,padY=.2145,hingeZ=3.16,length=3.30;
const angle=Math.asin((floorY-padY)/length);
const sn=Math.sin(angle),cs=Math.cos(angle),toeZ=hingeZ+length*cs;
const radius=.1425,base=.74,track=1.152,initialZ=2.277,finishZ=7.173;
const frontJoin=hingeZ+radius*sn;
const lowerJoin=toeZ+radius*Math.tan(angle/2);
export const rampSpec=Object.freeze({
  floorY,padY,hingeZ,length,angle,toeZ,radius,base,track,initialZ,finishZ
});
// Four-by-four standing restraints share a single pitch with the crew models.
// The footplate is level with the lowest boot vertex, accounting for stature.
export const cabinSpec=Object.freeze({
  capacity:16,pitch:.978,footY:4.731,heel:.008,backZ:.463
});
export const crewScale=index=>.93+.079*(.5+.5*Math.sin(index*57.1));
export function cabinStation(i){
  if(!Number.isInteger(i)||i<0||i>=cabinSpec.capacity)throw Error('Cabin station '+i);
  return {x:(i%4-1.5)*cabinSpec.pitch,z:(Math.floor(i/4)-1.5)*cabinSpec.pitch};
}
export function landingPose(phase){
  const t=clamp(phase),s=1-clamp(t/.58),bounce=Math.max(0,t-.58);
  const settle=1-smooth((bounce-.124)/.04);
  const altitude=14.2*s*s+.75*s;
  const suspension=.213*s-.139*Math.sin(63*bounce)*Math.exp(-23*bounce)*settle;
  const gate=smooth((t-.60)/.152)*(Q+angle);
  return {altitude,suspension,gate};
}
export function cargoRailHeight(z){
  return z<=hingeZ?floorY:z>=toeZ?padY:floorY-(z-hingeZ)*sn/cs;
}
function centerHeight(z){
  if(z<=hingeZ)return floorY+radius;
  if(z<frontJoin)return floorY+Math.sqrt(radius*radius-(z-hingeZ)**2);
  return z<lowerJoin?floorY-(z-hingeZ)*sn/cs+radius/cs:padY+radius;
}
function axle(z,home){
  const y=centerHeight(z);
  let normal=0,distance=z-home,surface='bay';
  if(z>hingeZ&&z<frontJoin){
    // The crest is a convex corner. The centre follows a circular offset
    // while the contact point stays on the hinge.
    normal=Math.asin((z-hingeZ)/radius);
    distance=hingeZ-home+radius*normal;surface='hinge';
  }else if(z>=frontJoin&&z<lowerJoin){
    normal=angle;distance=hingeZ-home+radius*angle+(z-frontJoin)/cs;surface='slope';
  }else if(z>=lowerJoin){
    // The lower join is concave. Switch to the deck at dual contact.
    distance=hingeZ-home+radius*angle+(lowerJoin-frontJoin)/cs+z-lowerJoin;surface='apron';
  }
  const contactZ=z-radius*Math.sin(normal),contactY=y-radius*Math.cos(normal);
  const railY=cargoRailHeight(contactZ);
  return {z,y,surface,normal,bottomY:y-radius,contactZ,contactY,railY,gap:contactY-railY,spin:distance/radius};
}
export function cargoKinematics(phase){
  // The guides seat at .752. Hold the pallet for a full frame even on the
  // shortest 48-frame approach, and finish before the last exposure.
  const progress=smooth((clamp(phase)-.777)/.222);
  const z=initialZ+(finishZ-initialZ)*progress;
  // Simultaneous axle constraints, preserving rigid wheelbase as the front
  // pair breaks over the crest or reaches the apron before the rear pair.
  let lo=0,hi=angle;
  for(let i=0;i<42;i++){
    const beta=(lo+hi)*.5,dz=base*.5*Math.cos(beta);
    if(centerHeight(z-dz)-centerHeight(z+dz)>base*Math.sin(beta))lo=beta;
    else hi=beta;
  }
  const pitch=(lo+hi)*.5,dz=.5*base*Math.cos(pitch);
  const rear=axle(z-dz,initialZ-.5*base),front=axle(z+dz,initialZ+.5*base);
  return {progress,z,y:(rear.y+front.y)*.5,pitch,rear,front};
}
