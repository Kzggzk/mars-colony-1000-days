// All lengths in metres. +Z faces south. Only active modules have geometry.
const sites = {
  T: [[0,0]],
  H: [[0,24],[-24,24],[24,24],[0,48],[-24,48],[24,48],[0,72],[-24,72],[24,72],[0,96],[-24,96],[24,96]],
  G: [[24,0],[48,0],[24,-24],[48,-24],[72,0],[72,-24],[24,-48],[48,-48],[72,-48],[24,-72],[48,-72],[72,-72]],
  L: [[0,-24],[0,-48],[-24,-24],[-24,-48],[0,-72],[-24,-72]],
  O: [[-24,0],[-48,0],[-72,0],[-48,24],[-72,24],[-96,0],[-96,24]],
  P: [[52,24],[80,24],[52,52],[80,52],[108,24],[108,52],[136,24],[136,52],[164,24],[164,52]],
  I: [[-48,-24],[-72,-24],[-48,-48],[-72,-48],[-48,-72],[-72,-72],[-96,-48]],
  B: [[-92,55],[-58,55],[-58,91],[-92,91],[-126,55]],
  D: [[112,-32],[126,95]]
};
// radius: fitted view envelope. 'macro' is the actuated component, 'close' its safe camera.
const views = {
  T: {radius:8,center:[0,2.6,0],macro:[.83,1.69,7.115],close:[1.26,1.803,8.08],eye:[-1.86,1.67,10],pov:[.2,1.7,6.2],front:[10,5.5,17],section:[6,9,13]},
  H: {radius:10,center:[0,2.7,0],macro:[.83,1.69,5.85],close:[1.3,1.86,6.85],front:[12,6,20]},
  G: {radius:11,center:[0,2.5,0],macro:[1.55,1.43,5.6],close:[2.4,1.95,7.2],eye:[-6,1.75,.02],pov:[6,1.35,0],front:[13,7,20],section:[-8,8,12],
    yieldMeter:[-1.043,.876,5.959],yieldEye:[-.683,1.32,8.404]},
  I: {radius:10,center:[0,3.9,0],macro:[-.76,2.48,2.72],close:[-1.65,2.84,9.27],eye:[-3.25,1.67,5.6],pov:[-2.3,3.15,0],front:[13,8,17],
    waterColumn:[4.75,3.113,.716],gaugeEye:[5.81,3.43,4.38],
    drive:[.21,2.53,3.87],driveEye:[-.45,2.82,7.47],clutch:[-.76,2.48,2.72],clutchEye:[-1.65,2.84,8.81],
    reserve:[4.07,3.11,.84],reserveEye:[4.57,3.27,5.39]},
  O: {radius:10,center:[0,3,0],macro:[0,1.94,3.66],close:[1.2,2.48,5.9],front:[11,6.75,15],
    rotorEye:[.86,2.21,7.9],rotor:[.44,1.99,3.73],axis:[0,1.94,3.7],
    breakEye:[2.094,2.39,6.728],breaker:[1.7,2.1,3.86],
    lineEye:[7.1,2.9,9.35],line:[-3.4,2.16,3.1],
    oxygenEye:[-2.13,2.47,8.96],oxygenGrid:[-2.42,2.01,3.67]},
  P: {radius:13.2,center:[0,1.8,0],macro:[0,1.5,6.65],close:[1.19,2.25,8.44],eye:[7,1.65,8.2],pov:[-4,1.1,2.2],front:[16,11,20],
    power:[0,1.46,6.51],powerEye:[1.4,3.04,16.7],storm:[-2,2.05,0],stormEye:[13,6.5,24],
    pv:[-3.4,1.46,6.57],base:[3.4,1.46,6.57]},
  D: {radius:19,center:[0,2.4,0],macro:[0,1.45,3.35],close:[1.7,2.55,6.31],eye:[-8,1.65,11],pov:[0,4,0],front:[23,12,33],section:[19,25,28]},
  L: {radius:10,center:[0,3,0],macro:[3.2,7.1,0],close:[5.8,8.8,4],front:[14,8,17]},
  B: {radius:15,center:[0,1.7,0],macro:[.83,1.69,6.9],close:[1.47,1.87,8.37],eye:[-2.8,1.68,10.8],pov:[0,1.964,5.11],front:[16,8,24],section:[10,16.7,19],shaft:[-3.07,.075,.63],lower:[-3.07,-7.47,.63],collar:[.397,-5.91,.63],refuge:[4.87,-5.91,.63]}
};
export const layout = {}, anchors = {};
for (const [key,list] of Object.entries(sites)) list.forEach(([x,z],n)=>{
  const id = key + String(n+1).padStart(2,'0'), {radius,...points} = views[key];
  layout[id]=Object.freeze({x,z,y:0,yaw:0,radius});
  const target = {...points,eye:points.eye||[-3.25,1.68,radius+.5],pov:points.pov||points.center,section:points.section||[8,11,13]};
  if(id==='L06')Object.assign(target,{cells:[4.22,3.045,.15],cellsEye:[5.60,3.74,7.90],rack:[0,2.87,0],rackEye:[4.60,8.4,18]});
  if(id==='I06')Object.assign(target,{waterGrid:[3.625,2.026,4.292],waterEye:[4.015,2.39,11.10]});
  if(id==='P10')Object.assign(target,{grid:[0,2.11,8.25],gridEye:[.9,2.82,15.48],thermal:[3.35,1.95,8.25],thermalEye:[5.10,2.62,14.65]});
  if(id==='P07')Object.assign(target,{busEye:[0,2.48,19.36],bus:[0,1.91,9.20],
    tripEye:[-.95,2.34,14.25],trip:[-.90,1.99,9.22],storeEye:[3.5,2.07,16.02],store:[3.56,1.86,9.22]});
  if(id==='D02')Object.assign(target,{close:[-12.18,2.02,12.37],macro:[-12.5,1.62,7.98],contact:[-12.26,1.62,7.98],detent:[-12.62,1.92,7.98]});
  anchors[id] = Object.freeze(Object.fromEntries(Object.entries(target).map(([k,[dx,y,dz]])=>[k,Object.freeze([x+dx,y,z+dz])])));
});
Object.freeze(layout);
Object.freeze(anchors);

