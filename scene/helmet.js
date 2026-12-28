import {clamp,smooth} from './kit.js';

export function helmetPose(i,t,p){
  const phase=clamp(p);
  const approach=smooth((phase-.155-(i%4)*.019)/.30);
  const dt=Math.max(0,phase-.58);
  const response=Math.sin(76*dt)*Math.exp(-25*dt);
  const brace=approach*(1-smooth(dt/.17));
  const x=.051+.052*Math.cos(t*.798+2.321*i)+.103*brace+.149*response;
  const y=(.285-.143*brace)*Math.sin(t*.91+4.738*i);
  const z=.025*Math.sin(2.81*i)*brace+.021*Math.cos(i*.43)*response;
  return {x,y,z};
}
