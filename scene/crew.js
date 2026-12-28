import {C,Q,PI,TWO,smooth,clamp} from './kit.js';
import {landingPose,cabinSpec,cabinStation} from './motion.js';
import {layout} from './layout.js';

function astronaut(k,accent){
  const root=k.group(),body=k.batch(root);
  // Rigid feet fix the stance while the upper joints pivot around neck and elbow.
  for(const side of [-1,1]){
    const x=.154*side,z=side*.093;
    body.cube(x,.087,z+.046,.208,.158,.335,C.dark,[0,side*.105,0]);
    body.cube(x,.167,z+.067,.181,.115,.281,C.ivory);
    body.pipe([x,.165,z],[side*.143,.569,z+.056],.105,C.ceramic,'paint',8);
    body.pipe([side*.143,.55,z+.056],[side*.126,.872,0],.119,C.ivory,'paint',8);
    body.drum(x,.312,z+.022,.105,.071,accent,null,'paint',8);
    body.cube(x,.508,z+.133,.174,.164,.116,C.foam,[.165,0,0]);
    body.ball(side*.29,1.224,0,.133,.131,.135,C.ceramic,null,'paint',8);
    body.pipe([side*.303,1.235,0],[side*.382,.984,.056],.093,C.ceramic,'paint',8);
    body.pipe([side*.325,1.15,.018],[side*.356,1.071,.039],.096,accent,'paint',8);
  }
  body.drum(0,1.042,0,.237,.48,C.ceramic,null,'paint',10,1.156);
  body.drum(0,.888,0,.248,.077,C.dark,null,'paint',10);
  body.cube(0,1.093,.238,.296,.225,.091,C.dark);
  body.cube(.041,1.115,.289,.139,.073,.018,C.mint);
  body.cube(-.078,1.114,.289,.051,.073,.017,C.ochre);
  body.cube(0,1.161,-.244,.432,.578,.254,C.ivory);
  body.cube(0,1.311,-.377,.424,.092,.041,accent);
  body.cube(0,1.111,-.379,.28,.131,.034,C.steel);
  body.drum(0,1.314,0,.206,.084,C.dark,null,'paint',12);
  body.flush();
  const head=k.group(root,0,1.347,0),helmet=k.batch(head);
  helmet.ball(0,.213,0,.241,.262,.237,C.ceramic,null,'paint',12);
  helmet.ball(0,.212,.114,.213,.19,.189,0x233d49,null,'window',12);
  helmet.cube(0,.302,.259,.208,.027,.024,0x91bcc4,[-.279,0,0]);
  for(const s of [-1,1])helmet.drum(s*.222,.192,0,.084,.058,accent,[0,0,Q],'paint',8);
  helmet.flush();
  for(const s of [-1,1]){
    const arm=k.group(root,s*.38,.985,.059),b=k.batch(arm);
    b.drum(0,-.128,0,.089,.239,C.ivory,null,'paint',8);
    b.drum(0,-.233,0,.093,.058,C.dark,null,'paint',8);
    b.ball(0,-.303,.005,.086,.109,.086,C.ceramic,null,'paint',8);
    arm.rotation.y=-s*.413;b.flush();
  }
  return root;
}
export function makeCrew(k,scene,state){
  const people=new Map(),models=[C.orange,C.mint,C.ochre,C.deep].map(c=>astronaut(k,c)),roster=state?.crew||[];
  const arrivals=new Map((state?.events||[]).filter(e=>e.kind==='supply').map(e=>[e.id,e]));
  const homes={},manifest={};
  function add(rec,index){
    const g=models[index%4].clone();
    g.name=rec.id;g.userData.crewId=rec.id;g.userData.home=rec.home;
    const h=layout[rec.home]||layout.T01,n=(homes[rec.home]??=0),r=(manifest[rec.event]??=0);
    homes[rec.home]++;manifest[rec.event]++;
    const entry=arrivals.get(rec.event);
    const tall=.93+.079*(.5+.5*Math.sin(index*57.1));
    g.scale.setScalar(tall);
    const dx=rec.home==='T01'?[-4.87,-6.85,4.66,5.88][n%4]:(n%2===0?-1:1)*(2.724+1.161*(n%6>>1)+.42*Math.sin(index));
    const dz=rec.home==='T01'?[6.422,6.499,6.517,5.916][n%4]:5.226+Math.floor(n/6)*1.484+.374*Math.cos(index*2.63);
    const data={x:h.x+dx,z:h.z+dz,yaw:-Math.sign(dx)*(.84+.481*Math.sin(index)),rec,n,r,entry};
    g.userData.station=data;people.set(rec.id,g);scene.add(g);g.visible=false;
    return g;
  }
  roster.forEach((c,i)=>add(c,i));
  function update(day,t,opt){
    if(!roster.length)while(people.size<day.population){
      const n=people.size;
      add({id:'C'+String(n+1).padStart(3,'0'),home:n<4?'T01':'H'+String(1+Math.floor((n-4)/12)).padStart(2,'0'),sol:day.sol,event:'initial'},n);
    }
    let index=0;
    for(const g of people.values()){
      const {rec,x,z,yaw,r,entry}=g.userData.station;
      const i=index++;
      g.visible=i<day.population;
      if(!g.visible){g.userData.onBoard=false;continue}
      const landing=entry?.start===day.sol,pad=landing?layout[entry.targets[0]]:null;
      if(landing){
        // The ledger is a sol-end roll. No 2-second mass boarding animation.
        // Keep each member in the same indexed restraint as the courier settles.
        const {altitude,suspension}=landingPose(opt.phase),y=altitude+suspension;
        const pos=cabinStation(r);
        g.position.set(pad.x+pos.x,cabinSpec.footY-cabinSpec.heel*g.scale.y+y,pad.z+pos.z);
        g.rotation.y=0;
        g.userData.onBoard=true;
      }else{g.position.set(x,.018,z);g.rotation.y=yaw;g.userData.onBoard=false}
      // Clone child order follows build order. Stable across seeks and lighting changes.
      const head=g.children[1],left=g.children[2],right=g.children[3];
      head.rotation.y=.36*Math.sin(t*.82+4.37*i);head.rotation.x=.104+.139*Math.cos(t*.567+3.17*i);
      // Keep forearms tucked into the restraint footprint while aboard.
      left.rotation.x=landing?-.591-.097*Math.sin(t*.687+2.34*i):-.446-.29*Math.sin(t*.687+2.34*i);
      right.rotation.x=landing?-.696-.106*Math.sin(t*.768+2.53*i):-(i%4===0?1.584:.719)-.246*Math.sin(t*.768+2.53*i);
    }
  }
  return {people,update};
}
