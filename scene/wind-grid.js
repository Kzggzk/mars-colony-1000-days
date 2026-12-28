// Colony meter at P10. Values are sol totals; the moving air is sampled
// separately. HEAT denotes the dust surcharge in resident support, not the
// entire load of the greenhouses, nor an invented local power output.
import {C,Q,TWO,clamp} from './kit.js';
import {anchors} from './layout.js';
const codes=[63,6,91,79,102,109,125,7,127,111];
export const windSpec=Object.freeze({
 id:'P10',face:anchors.P10.grid,eye:anchors.P10.gridEye,thermal:anchors.P10.thermal,
 labels:['PV','HEAT','NET'],rows:[.518,-.197,-.912],columns:[-.344,.028,.400,.772,1.257,1.629],
 dot:1.0145,height:.351,plane:.013,flowBase:.837,flowTravel:1.726
});
export function windPose(day){
 const e=day.ledger.energy;
 const heat=day.powerLoads.residents-33*day.population;
 const values=[day.solar,Math.abs(heat)<1e-9?0:heat,e.produced-e.demand];
 const display=values.map(n=>{
   if(!Number.isFinite(n)||Math.abs(n)>=9999.995)throw Error('Grid dial range');
   return (Math.round(n*100)/100).toFixed(2);
 });
 const ratio=clamp(values[1]/(13*day.population));
 return {values,display,ratio,base:day.basePower,total:e.produced,load:e.demand,net:e.produced-e.demand,
   supply:e.used,shortfall:e.shortfall,flowY:windSpec.flowBase+windSpec.flowTravel*ratio};
}
function units(b){
 const h=.171;
 for(const [i,c] of [...'KWH/SOL'].entries()){
   const x=1.251+(i-3)*h,y=1.114;
   if(c!=='W')b.text(c,x,y,.006,h,C.bright,'light');
   else for(const [a,u,d,v]of [[-2,3,-1,-3],[-1,-3,0,0],[0,0,1,-3],[1,-3,2,3]])
     b.cube(x+(a+d)*h/12,y+(u+v)*h/12,.006,(Math.hypot(d-a,v-u)+.49)*h/6,h*.137,.005,C.bright,[0,0,Math.atan2(v-u,d-a)],'light');
 }
}
function grid(k,root){
 const p=k.group(root,0,2.11,8.25),b=k.batch(p);
 p.name='P10 • grid';
 const {rows,columns,labels,dot,height,plane}=windSpec;
 // Foot flange contacts the original power rack at z=6.760 and runs
 // under the optical meter and both circulation modules.
 b.cube(0,.137-2.11,7.83-8.25,9.62,.346,2.14,C.dark,null,'rubber');
 for(const s of [-1,1]){
   const x=s*1.813;
   b.cube(x,.364-2.11,-.287,.683,.108,.641,C.steel,null,'rubber');
   b.cube(x,.514-2.11,-.287,.258,.192,.295,C.rim,null,'rubber');
   for(const a of [-1,1])b.drum(x+.256*a,.439-2.11,-.287,.038,.042,C.rim,null,'metal',6);
 }
 b.cube(0,0,-.307,4.676,3,.558,C.steel,null,'metal');
 b.cube(0,0,-.014,4.497,2.842,.028,C.ink,null,'rubber');
 b.cube(0,1.547,-.192,4.756,.094,.799,C.deep,null,'rubber');
 for(const s of [-1,1])for(const a of [-1,1]){
   b.drum(s*2.291,a*1.381,-.009,.026,.038,C.rim,[Q,0,0],'metal',8);
   b.drum(s*2.291,a*1.381,.012,.012,.004,C.black,[Q,0,0],'rubber',6);
 }
 b.text('P10',-1.615,1.114,.006,.212,C.hot,'light');
 b.text('GRID',-.548,1.114,.006,.183,C.bright,'light');units(b);
 b.cube(-.884,-.192,.003,.012,2.037,.006,C.steel);
 const ink=k.group(p),m=k.batch(ink);ink.name='P10 • ledger digits';
 const minus=k.group(p,-.665,rows[2],.009),n=k.batch(minus);
 minus.name='P10 • debit';n.cube(0,0,0,.174,.041,.008,C.warn,null,'light');n.flush();
 const hues=[C.hot,0xff8260,C.ok];
 for(const [j,y]of rows.entries()){
   b.text(labels[j],-1.547,y,.007,.232,C.bright,'light');
   b.cube(0,y+.351,.003,4.168,.012,.006,j?C.steel:C.mint);
   b.drum(dot,y-.15,.009,.026,.008,hues[j],[Q,0,0],'light',16);
   for(const x of columns)for(const [u,v,h] of [[0,1,1],[1,.5,0],[1,-.5,0],[0,-1,1],[-1,-.5,0],[-1,.5,0],[0,0,1]]){
     const a=height*.5,d=height*.308,s=height*.112;
     m.cube(x+d*u,y+a*v,plane-.004,h?d*1.68:s,h?s:a*.82,.008,C.ink,null,'light');
   }
 }
 for(let j=0;j<31;j++)b.cube(-1.956+j*.13,-1.308,.003,.047,.052,.006,j%5?C.dark:C.rim);
 b.flush();m.flush();
 const attr=ink.children[0].geometry.attributes.color,stride=attr.count/(7*18);
 let last='';
 return pose=>{
   minus.visible=pose.net<-.005;
   const key=pose.display.join('/');
   if(key===last)return;
   let at=0;
   for(const [j,value] of pose.display.entries()){
     const word=value.replace('-','').replace('.','').padStart(6,' ');
     const color=j===2&&minus.visible?C.warn:hues[j];
     for(const c of word)for(let bit=0;bit<7;bit++){
       const bright=c!==' '&&(codes[Number(c)]&(1<<bit));
       const tint=k.color(bright?color:0x1a262e);
       for(let i=0;i<stride;i++)attr.setXYZ(at++,tint.r,tint.g,tint.b);
     }
   }
   attr.needsUpdate=true;last=key;
 };
}
function manifold(k,root){
 const b=k.batch(root),axial=[Q,0,0];
 for(const s of [-1,1]){
   const x=s*3.488;
   b.cube(x,1.849,7.886,1.891,3.078,.466,C.deep,null,'metal');
   b.cube(x,1.895,8.129,1.738,2.827,.020,C.dark,null,'rubber');
   for(const dx of [-.741,.741])for(const y of [.585,3.166])b.drum(x+dx,y,8.157,.054,.036,C.rim,axial,'metal',8);
   for(const dx of [-.383,.383]){
     const a=x+dx;
     b.pipe([a,.75,7.653],[a,.75,7.302],.082,C.dark,'rubber',12);
     b.pipe([a,.75,7.302],[a,.310,7.302],.082,C.steel,'metal',12);
     b.drum(a,.75,7.614,.105,.078,C.ochre,axial,'paint',12);
     b.drum(a,.35,7.302,.122,.08,C.rim,null,'metal',12);
   }
   b.text(s>0?'HEAT':'BASE',x,3.006,8.147,.206,s>0?C.hot:C.ok,'light');
 }
 // Metered orange column in the supply leg. It is a position witness of
 // the heat demand, not a liquid inventory or a Kelvin scale.
 for(const [x,color]of [[2.955,C.orange],[4.009,C.mint]]){
   b.pipe([x,.669,8.231],[x,2.747,8.231],.084,color,'metal',20);
   for(const y of [.718,1.74,2.701]){
     b.drum(x,y,8.231,.113,.069,C.rim,null,'metal',20);
     b.cube(x,y,8.154,.319,.119,.03,C.steel,null,'rubber');
   }
 }
 for(const y of [.669,2.747])b.pipe([2.955,y,8.231],[4.009,y,8.231],.084,C.steel,'metal',20);
 b.cube(3.482,1.70,8.162,.681,1.921,.046,C.ink,null,'rubber');
 const gauge=k.group(root,3.482,.837,8.202),c=k.batch(gauge);
 gauge.name='P10 • heat column';
 c.cube(0,.5,0,.386,1,.034,0xff7d3a,null,'light');c.flush();
 for(let i=0;i<=20;i++)b.cube(3.753,.837+i*.0863,8.193,i%5?.053:.105,.018,.016,C.bright);
 // Remote baseload circulation. This wheel runs at constant speed despite
 // dust, and is isolated from the heat demand transducer.
 const hub=k.group(root,-3.488,1.719,8.219),fan=k.batch(hub);hub.name='P10 • circulation wheel';
 b.drum(-3.488,1.719,8.149,.791,.020,C.ink,axial,'rubber',48);
 b.drum(-3.488,1.719,8.174,.122,.03,C.steel,axial,'metal',32);
 const flange=k.primitive('P10:rotor flange',()=>{
   const face=new k.T.Shape(),centre=new k.T.Path();
   face.absarc(0,0,.779,0,TWO,false);centre.absarc(0,0,.633,0,TWO,true);
   face.holes.push(centre);
   return new k.T.ExtrudeGeometry(face,{depth:.056,bevelEnabled:false,curveSegments:24});
 });
 b.shape(flange,-3.488,1.719,8.159,1,1,1,C.steel,null,'metal');
 b.ring(-3.488,1.719,8.267,.738,.052,C.rim,null,'metal',48);
 b.ring(-3.488,1.719,8.238,.652,.023,C.ok,null,'light',48);
 fan.drum(0,0,0,.141,.060,C.ochre,axial,'metal',28);
 for(let i=0;i<11;i++){
   const a=i*TWO/11;
   fan.cube(.359*Math.cos(a),.359*Math.sin(a),0,.512,.089,.039,i?C.ivory:C.mint,[0,0,a-.186]);
 }
 fan.flush();b.flush();
 return (p,seconds)=>{
   hub.rotation.z=seconds*2.44;
   gauge.scale.y=Math.max(.0001,1.726*p.ratio);gauge.visible=p.ratio>0;
 };
}
export function fitWindGrid(k,root){
 const read=grid(k,root),drive=manifold(k,root);
 return (day,seconds)=>{
   const pose=windPose(day);root.userData.windGrid=pose;
   read(pose);drive(pose,seconds);
 };
}
