// The remote 40 kWe plant is represented by its local distribution rack.
// The two transducers have independent, normalised daily energy scales.
import {C,Q,PI,clamp} from './kit.js';

const ratedPV=200*.22*2.6,ratedBase=40*88775.244/3600*.86;
function meter(k,b,root,side){
  const x=side*3.4,y=1.46,z=6.516,pv=side<0,led=pv?0xffb637:C.ok;
  const tag=pv?'PV':'BASE',width=4,start=x-.5*width,barY=y-.105;
  // Four mounting studs bridge the enclosure rails and the face plate.
  for(const dx of [-1.31,1.31])for(const dy of [-.48,.48]){
    b.drum(x+dx,y+dy,6.348,.077,.175,C.dark,[Q,0,0],'metal',12);
  }
  b.cube(x,y,6.442,4.72,1.46,.14,C.steel);
  b.cube(x,y,z,4.596,1.356,.07,C.black);
  for(const dx of [-2.202,2.202])for(const dy of [-.563,.563]){
    b.drum(x+dx,y+dy,z+.039,.043,.031,C.rim,[Q,0,0],'metal',6);
  }
  b.cube(x,barY,z+.04,4.054,.383,.027,C.steel);
  b.cube(x,barY,z+.056,4.012,.341,.015,C.ink);
  b.text(tag,x-(pv?1.119:.915),y+.37,z+.044,.322,led,'light');
  // Independent legends: sunlight and the local constant-supply terminal.
  if(pv){
    b.drum(x-1.795,y+.357,z+.044,.108,.016,led,[Q,0,0],'light',16);
    for(let i=0;i<8;i++){
      const a=i*PI/4;
      b.cube(x-1.795+.184*Math.sin(a),y+.357+.184*Math.cos(a),z+.044,.036,.088,.015,led,[0,0,-a],'light');
    }
  }else{
    for(let i=-1;i<=1;i++)b.cube(x-1.847,y+.348+i*.133,z+.044,.261,.073,.012,led,null,'light');
  }
  b.text('0',start,y-.495,z+.044,.175,C.bright,'light');
  b.text('50',x,y-.495,z+.044,.175,C.bright,'light');
  b.text('100',start+width-.109,y-.495,z+.044,.175,C.bright,'light');
  b.cube(x+2.189,y-.497,z+.044,.019,.208,.012,C.bright,[0,0,-.557],'light');
  for(const v of [-1,1])b.drum(x+2.189+.06*v,y-.497-.06*v,z+.044,.018,.015,C.bright,[Q,0,0],'light',10);
  for(let j=0;j<=10;j++){
    const u=start+j*width/10;
    b.cube(u,barY+.226,z+.055,j%5?.027:.049,j%5?.057:.108,.029,C.rim);
    if(j!==0&&j!==10)b.cube(u,barY,z+.089,.025,.336,.017,C.black);
  }
  const scale=k.group(root,start,barY,z+.072),bar=k.batch(scale);
  scale.name='P • '+tag+' daily energy';
  bar.cube(width/2,0,0,width,.311,.018,led,null,'light');bar.flush();
  const tip=k.group(root,0,barY,z+.094),point=k.batch(tip);
  tip.name='P • '+tag+' index';
  point.cube(0,0,0,.041,.413,.014,C.bright,null,'light');
  point.cube(0,.267,0,.15,.15,.018,led,[0,0,PI/4],'light');point.flush();
  // Both cables terminate at the switch bank. The two tracer lamps are
  // fed upstream of the latch, and scale independently of the display.
  const tracer=k.group(root),loop=k.batch(tracer);
  tracer.name='P • '+tag+' circuit';
  const p=[[side*1.154,.914,6.446],[side*.969,.914,6.446],[side*.969,.545,6.446],[side*.433,.545,6.446],[side*.433,1.475,6.446]];
  for(let j=1;j<p.length;j++){
    const a=p[j-1],c=p[j];b.pipe(a,c,.068,C.dark,'rubber',12);
    loop.pipe([a[0],a[1],6.509],[c[0],c[1],6.509],.023,led,'light',10);
  }
  for(const [px,py,pz] of p){
    b.ball(px,py,pz,.072,.072,.072,C.dark,null,'rubber',12);
    loop.ball(px,py,6.509,.026,.026,.026,led,null,'light',10);
  }
  loop.flush();
  return (value,connected)=>{
    const ratio=clamp(value/(pv?ratedPV:ratedBase));
    scale.scale.x=ratio;scale.visible=ratio>0;
    // Instantaneous contact indication is distinct from a full-sol total.
    tracer.visible=connected??(ratio>0);tip.position.x=start+width*ratio;
    scale.userData.kWh=value;scale.userData.fraction=ratio;
    return ratio;
  };
}

export function powerMeters(k,b,root){
  const pv=meter(k,b,root,-1),base=meter(k,b,root,1);
  return (day,offline,connected)=>{
    const on=day.active.filter(id=>id[0]==='P'&&!day.offline.includes(id)).length;
    const per=on&&!offline?1/on:0;
    const solar=day.solar*per,basePower=day.basePower*per;
    root.userData.power={solar,basePower,pvFraction:pv(solar,connected),baseFraction:base(basePower,connected)};
  };
}
