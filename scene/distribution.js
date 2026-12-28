// I06 carries the colony-wide water balance. It does not measure the output
// of this well alone. All four channels use the same exported sol-end state.
import {C,Q} from './kit.js';
import {anchors} from './layout.js';
const codes=[0x3f,0x06,0x5b,0x4f,0x66,0x6d,0x7d,0x07,0x7f,0x6f];
export const distributionSpec=Object.freeze({
  centre:anchors.I06.waterGrid,eye:anchors.I06.waterEye,
  rows:['NET','MINE','MAX','GAP'],rowY:[.574,.027,-.520,-1.067],
  digits:[-.169,.222,.613,1.004,1.489],height:.297,plane:.013,
  counterX:[-.843,-.659,.139],counterY:1.126,counterHeight:.181
});
export function distributionPose(day){
  const {demand,recycled,produced,shortfall}=day.ledger.water;
  const values=[demand-recycled,produced,day.waterCapacity,shortfall];
  const display=values.map(value=>{
    if(!Number.isFinite(value)||value<0||value>=9999.95)throw Error('Water balance outside meter range');
    return (Math.round(value*10)/10).toFixed(1);
  });
  const greenhouses=day.active.filter(id=>id[0]==='G').length;
  const wells=day.active.filter(id=>id[0]==='I').length;
  return {values,display,shortage:shortfall>0,greenhouses,wells};
}
// Local strokes avoid any change to earlier equipment markings.
function rowTag(b,text,x,y,z,h){
  const w=h/6;
  for(let i=0;i<text.length;i++){
    const q=x+(i-(text.length-1)/2)*h,c=text[i];
    if(c!=='M'&&c!=='X'){b.text(c,q,y,z,h,C.bright,'light');continue}
    for(const [x0,y0,x1,y1] of c==='M'?[[-2,-3,-2,3],[-2,3,0,.3],[0,.3,2,3],[2,3,2,-3]]:[[-2,3,2,-3],[-2,-3,2,3]]){
      b.cube(q+(x0+x1)*w/2,y+(y0+y1)*w/2,z,(Math.hypot(x1-x0,y1-y0)+.5)*w,.9*w,.22*w,C.bright,
        [0,0,Math.atan2(y1-y0,x1-x0)],'light');
    }
  }
}
export function fitDistribution(k,root){
  const {centre,rows,rowY,digits,height,plane,counterX,counterY,counterHeight}=distributionSpec;
  const [x,y,z]=centre,face=k.group(root,x-root.position.x,y,z-root.position.z),b=k.batch(face);
  face.name='I06 • distribution';
  // Two feet land on the steel pedestal top at y=0.249 m. The cabinet is
  // in front of the existing pump cases, not cut into their fascia.
  for(const s of [-1,1]){
    const dx=s*1.1395;
    b.cube(dx,.299-y,-.175,.479,.1,.367,C.dark,null,'metal');
    b.cube(dx,.455-y,-.148,.193,.212,.142,C.steel,null,'metal');
    for(const sign of [-1,1])b.drum(dx+sign*.177,.363-y,-.175,.029,.028,C.rim,null,'metal',6);
    b.cube(dx,.523-y,-.073,.119,.039,.008,C.ochre);
    b.pipe([dx,.378-y,-.219],[dx,.378-y,-.315],.025,C.deep,'rubber',16);
    b.pipe([dx,.378-y,-.315],[dx,.378-y,-.4985],.025,C.steel,'metal',16);
  }
  b.cube(0,0,-.123,4.096,2.93,.198,C.steel,null,'metal');
  b.cube(0,0,-.012,3.916,2.781,.024,C.ink,null,'rubber');
  b.cube(0,1.47,-.037,4.025,.01,.312,C.deep);
  for(const side of [-1,1])for(const vert of [-1,1]){
    b.drum(side*1.998,vert*1.386,-.014,.024,.02,C.rim,[Q,0,0],'chrome',8);
    b.drum(side*1.998,vert*1.386,-.002,.011,.004,C.dark,[Q,0,0],'rubber',6);
  }
  // Count installed greenhouse and water modules independently of their
  // current output. The tags are counts followed by type, never station IDs.
  b.text('GRID',-1.455,counterY,.006,.177,C.bright,'light');
  b.text('KG/SOL',1.287,counterY,.006,.176,C.bright,'light');
  b.text('G',-.397,counterY,.006,.164,C.ok,'light');
  b.text('/',-.128,counterY,.006,.182,C.rim,'light');
  b.text('I',.395,counterY,.006,.164,C.cool,'light');
  for(const x of [-.998,.656])b.cube(x,counterY,.003,.009,.273,.006,C.steel);
  b.cube(-.514,-.254,.003,.012,2.144,.006,C.steel);
  const panel=k.group(face),ink=k.batch(panel);
  panel.name='I06 • water digits';
  const countPanel=k.group(face),countInk=k.batch(countPanel);
  countPanel.name='I06 • station counts';
  const tints=[0xaddbff,C.ok,C.hot,C.rim];
  function addDigit(target,x,y,size){
    for(const [u,v,horizontal] of [[0,1,1],[1,.5,0],[1,-.5,0],[0,-1,1],[-1,-.5,0],[-1,.5,0],[0,0,1]]){
      const h=size*.5,w=size*.30,g=size*.119;
      target.cube(x+u*w,y+v*h,plane-.004,horizontal?w*1.67:g,horizontal?g:h*.822,.008,C.ink,null,'light');
    }
  }
  for(const x of counterX)addDigit(countInk,x,counterY,counterHeight);
  for(let j=0;j<rows.length;j++){
    const yr=rowY[j];
    rowTag(b,rows[j],-1.241,yr,.006,.212);
    b.cube(0,yr+.272,.003,3.69,.012,.006,j?C.dark:C.deep);
    for(const dx of digits)addDigit(ink,dx,yr,height);
    b.drum(1.2465,yr-.131,.009,.024,.008,tints[j],[Q,0,0],'light',16);
  }
  b.flush();ink.flush();countInk.flush();
  function writer(panel,places){
    const colors=panel.children[0].geometry.attributes.color;
    const stride=colors.count/(places*7);
    return (n,c,tint)=>{
      let start=n*7*stride;
      for(let bit=0;bit<7;bit++){
        const on=c!==' '&&(codes[Number(c)]&(1<<bit));
        const col=k.color(on?tint:0x19252b);
        for(let b=0;b<stride;b++)colors.setXYZ(start++,col.r,col.g,col.b);
      }
      colors.needsUpdate=true;
    };
  }
  const setValue=writer(panel,rows.length*digits.length),setCount=writer(countPanel,3);
  let last='';
  return day=>{
    const pose=distributionPose(day),key=pose.display.join('/')+'/'+pose.shortage+'/'+pose.greenhouses+'/'+pose.wells;
    root.userData.waterDistribution=pose;
    if(key===last)return;
    last=key;
    const population=String(pose.greenhouses).padStart(2,' ')+pose.wells;
    if(population.length!==3)throw Error('Installed count outside meter range');
    for(let n=0;n<3;n++)setCount(n,population[n],n<2?C.ok:C.cool);
    let index=0;
    for(const [j,n] of pose.display.entries()){
      const str=n.replace('.','').padStart(digits.length,' ');
      for(const c of str)setValue(index++,c,j===3&&pose.shortage?C.warn:tints[j]);
    }
  };
}
