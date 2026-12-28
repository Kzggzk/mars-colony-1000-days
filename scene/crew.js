import {welcome} from './welcome.js';
import {C,Q,PI,TWO} from './kit.js';
import {landingPose,cabinSpec,cabinStation,crewScale} from './motion.js';
import {helmetPose} from './helmet.js';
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
  head.name='Helmet';
  helmet.ball(0,.213,0,.241,.262,.237,C.ceramic,null,'paint',20);
  helmet.ball(0,.212,.114,.213,.19,.189,0x233d49,null,'window',20);
  helmet.cube(0,.302,.259,.208,.027,.024,0x91bcc4,[-.279,0,0]);
  // Recessed headset rings and service socket stay inside the shoulder span.
  for(const s of [-1,1]){
    helmet.drum(s*.219,.192,0,.099,.044,C.deep,[0,0,Q],'paint',16);
    helmet.drum(s*.246,.192,0,.085,.017,accent,[0,0,Q],'paint',16);
    helmet.drum(s*.257,.192,0,.057,.009,C.steel,[0,0,Q],'paint',16);
    helmet.drum(s*.263,.192,0,.041,.006,C.rim,[0,0,Q],'paint',12);
    for(const v of [-1,1])helmet.drum(s*.256,.192+v*.07,0,.007,.005,C.rim,[0,0,Q],'paint',6);
    helmet.cube(s*.266,.192,0,.003,.009,.054,C.deep,[s*.32,0,0]);
  }
  helmet.drum(0,.213,-.207,.098,.058,C.steel,[Q,0,0],'paint',16);
  helmet.drum(0,.213,-.241,.077,.014,C.dark,[Q,0,0],'paint',16);
  helmet.cube(0,.213,-.251,.099,.026,.008,accent);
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
// Erode a nearby terrain triangle by the yawed, scaled outline of both boots.
// Project the requested station onto the remaining valid patch. Feet and legs
// share this rigid transformation; no sole, ankle or shin is stretched.
function footing(T,support,home,rec,dx,dz,yaw,tall,prior){
  const vec=(...args)=>new T.Vector3(...args),up=vec(0,1,0);
  const target=vec(home.x+dx,0,home.z+dz),turn=new T.Quaternion().setFromAxisAngle(up,yaw);
  const boots=[];
  for(const side of [-1,1])for(const i of [-1,1])for(const j of [-1,1]){
    const point=vec(i*.104,0,j*.1675).applyAxisAngle(up,side*.105);
    boots.push(point.add(vec(side*.154,0,side*.093+.046)).multiplyScalar(tall));
  }
  let best;
  for(const tri of support(target.x,target.z)){
    const {a,b,c}=tri,normal=tri.getNormal(vec()),rotation=new T.Quaternion().setFromUnitVectors(up,normal).multiply(turn);
    const wx=c.x-a.x,wz=b.z-a.z;
    let minU=0,minV=0,maxSum=1;
    for(const p of boots){
      const point=p.clone().applyQuaternion(rotation),u=point.x/wx,v=point.z/wz;
      minU=Math.max(minU,-u);minV=Math.max(minV,-v);maxSum=Math.min(maxSum,1-u-v);
    }
    minU+=.009;minV+=.009;maxSum-=.013;
    if(minU+minV>=maxSum)continue;
    const at=(u,v)=>a.clone().addScaledVector(c.clone().sub(a),u).addScaledVector(b.clone().sub(a),v);
    const patch=new T.Triangle(at(minU,minV),at(minU,maxSum-minU),at(maxSum-minV,minV));
    const nearest=patch.closestPointToPoint(target,vec());
    for(const p of [nearest,patch.a,patch.b,patch.c,patch.getMidpoint(vec())]){
      const distance=p.distanceToSquared(target);
      if(best&&distance>=best.distance)continue;
      const x=Math.abs(p.x-home.x),z=p.z-home.z;
      if(x<2.21||x>6.33||z<4.67||z>8.31)continue;
      if(rec.home==='T01'&&(x<4.2?z<6.18:Math.hypot(x,z)<7.61))continue;
      if(prior.some(q=>q.distanceToSquared(p)<1.15**2))continue;
      best={distance,p,rotation,normal};
    }
  }
  if(!best)throw Error('No terrain support at '+rec.id);
  prior.push(best.p);
  const origin=best.p.clone().addScaledVector(best.normal,-cabinSpec.heel*tall);
  return {x:origin.x,y:origin.y,z:origin.z,rotation:best.rotation};
}
export function makeCrew(k,scene,state,support){
  const people=new Map(),models=[C.orange,C.mint,C.ochre,C.deep].map(c=>astronaut(k,c)),roster=state?.crew||[];
  const arrivals=new Map((state?.events||[]).filter(e=>e.kind==='supply').map(e=>[e.id,e]));
  const homes={},manifest={},prior=[];
  const point=new k.T.Vector3(),eye=new k.T.Vector3();
  function add(rec,index){
    const g=models[index%4].clone();
    g.name=rec.id;g.userData.crewId=rec.id;g.userData.home=rec.home;
    const h=layout[rec.home]||layout.T01,n=(homes[rec.home]??=0),r=(manifest[rec.event]??=0);
    homes[rec.home]++;manifest[rec.event]++;
    const entry=arrivals.get(rec.event);
    const tall=crewScale(index);
    g.scale.setScalar(tall);
    const dx=rec.home==='T01'?[-3.12,-4.78,4.66,5.88][n%4]:(n%2===0?-1:1)*(2.724+1.161*(n%6>>1)+.42*Math.sin(index));
    const dz=rec.home==='T01'?[6.39,6.43,6.517,5.916][n%4]:5.226+Math.floor(n/6)*1.484+.374*Math.cos(index*2.63);
    const yaw=-Math.sign(dx)*(.84+.481*Math.sin(index));
    const data={...footing(k.T,support,h,rec,dx,dz,yaw,tall,prior),yaw,rec,n,r,entry};
    g.userData.station=data;people.set(rec.id,g);scene.add(g);g.visible=false;
    return g;
  }
  roster.forEach((c,i)=>add(c,i));
  function update(day,t,opt){
    if(opt.eye)eye.fromArray(opt.eye);
    if(!roster.length)while(people.size<day.population){
      const n=people.size;
      add({id:'C'+String(n+1).padStart(3,'0'),home:n<4?'T01':'H'+String(1+Math.floor((n-4)/12)).padStart(2,'0'),sol:day.sol,event:'initial'},n);
    }
    let index=0;
    for(const g of people.values()){
      const {rec,x,y,z,rotation,r,entry}=g.userData.station;
      const i=index++;
      g.visible=i<day.population;
      if(!g.visible){g.userData.onBoard=false;g.children[1].visible=true;continue}
      const landing=entry?.start===day.sol,pad=landing?layout[entry.targets[0]]:null;
      if(landing){
        // The ledger is a sol-end roll. No 2-second mass boarding animation.
        // Keep each member in the same indexed restraint as the courier settles.
        const {altitude,suspension}=landingPose(opt.phase),y=altitude+suspension;
        const pos=cabinStation(r);
        g.position.set(pad.x+pos.x,cabinSpec.footY-cabinSpec.heel*g.scale.y+y,pad.z+pos.z);
        g.quaternion.identity();
        g.userData.onBoard=true;
      }else{g.position.set(x,y,z);g.quaternion.copy(rotation);g.userData.onBoard=false}
      // Clone child order follows build order. Stable across seeks and lighting changes.
      const head=g.children[1],left=g.children[2],right=g.children[3];
      head.rotation.y=.36*Math.sin(t*.82+4.37*i);head.rotation.x=.104+.139*Math.cos(t*.567+3.17*i);
      head.rotation.z=0;
      if(landing&&entry.start>=670){
        // The upper body is braced by the yokes. Small differences in
        // anticipation and impact response remain at the neck joint.
        const angles=helmetPose(i,t,opt.phase);
        head.rotation.x=angles.x;head.rotation.y=angles.y;head.rotation.z=angles.z;
      }
      // C113–128 retain their flight restraints and all original footing
      // transforms. Only neck and elbows are articulated once on the surface.
      // Restore the lateral elbow axis on every seek back into the cabin.
      const cohort=rec.event==='E18'&&i>=112&&i<128;
      const response=cohort&&!landing&&day.sol>967?welcome(i+1,t):null;
      if(response)head.rotation.set(...response.head);
      // An eye inside its own helmet must see through the visor. Only this
      // child is masked. The same condition serves surface and flight shots.
      head.visible=!opt.eye||head.localToWorld(point.set(0,.213,0)).distanceToSquared(eye)>=.18**2;
      // Keep forearms tucked into the restraint footprint while aboard.
      if(response){
        left.rotation.set(...response.left);right.rotation.set(...response.right);
        continue;
      }
      if(cohort){left.rotation.z=0;right.rotation.z=0}
      left.rotation.x=landing?-.591-.097*Math.sin(t*.687+2.34*i):-.446-.29*Math.sin(t*.687+2.34*i);
      right.rotation.x=landing?-.696-.106*Math.sin(t*.768+2.53*i):-(i%4===0?1.584:.719)-.246*Math.sin(t*.768+2.53*i);
    }
  }
  return {people,update};
}
