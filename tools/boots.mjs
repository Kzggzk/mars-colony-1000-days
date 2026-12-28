// Actual mesh verification for all exterior stations, both boots, Sol 1–250.
import {strict as a} from 'node:assert';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
const root=resolve('.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js');
const s=JSON.parse(readFileSync(root+'/data/state.json')),w=createWorld(T,s);
const at=(...xyz)=>new T.Vector3(...xyz),ray=new T.Raycaster();
const ground=w.scene.getObjectByName('Arcadia • procedural basalt / regolith');
const report={days:250,dirty:0,standings:0,aboard:0,stations:[],uniqueBoots:0,cornerRays:0,shinRays:0,worst:0,highestTilt:0,closestPair:Infinity};
w.update(s.days[249],45.25,{phase:1});
const solids=[ground];for(const g of w.objects.values())if(g.visible)g.traverseVisible(o=>{if(o.isMesh)solids.push(o)});
const occupants=[...w.crewObjects.values()].filter(g=>g.visible),stations=new Map();
for(const g of occupants){
  const body=g.children.filter(q=>q.isMesh);
  const q=g.quaternion.clone();
  stations.set(g.name,g.matrixWorld.clone());
  const up=at(0,1,0).applyQuaternion(q),tilt=Math.acos(up.y)*180/Math.PI;
  report.highestTilt=Math.max(report.highestTilt,tilt);
  for(const h of occupants)if(h!==g)report.closestPair=Math.min(report.closestPair,g.position.distanceTo(h.position));
  const pose={id:g.name,at:g.position.toArray(),tilt,legs:[]};report.stations.push(pose);
  for(const side of [-1,1]){
    const vertices=new Map();
    for(const mesh of body){
      const pos=mesh.geometry.attributes.position;
      for(let i=0;i<pos.count;i++){
        const p=at().fromBufferAttribute(pos,i).applyMatrix4(mesh.matrix);
        if(Math.sign(p.x)===side&&p.y<.2)vertices.set(p.toArray().join('/'),p);
      }
    }
    const cloud=[...vertices.values()],min=Math.min(...cloud.map(p=>p.y));
    const sole=cloud.filter(p=>p.y<min+1e-6);
    a.equal(sole.length,4);report.uniqueBoots++;
    const corners=sole.map(p=>p.clone().applyMatrix4(g.matrixWorld));
    corners.push(corners.reduce((q,p)=>q.add(p),at()).multiplyScalar(.25));
    const rec={cornerGaps:[],covered:null};
    for(const p of corners){
      ray.set(p.clone().add(at(0,.372,0)),at(0,-1,0));ray.far=.69;
      const result=ray.intersectObjects(solids,false)[0];
      a.ok(result&&result.object===ground,g.name+' not on regolith');
      const gap=p.y-result.point.y;
      a.ok(Math.abs(gap)<1e-6,'gap '+gap);
      report.worst=Math.max(report.worst,Math.abs(gap));rec.cornerGaps.push(gap);report.cornerRays++;
    }
    // Intersect through ankle and shin from both ends. The union of the true
    // boot, upper, calf, thigh and torso volumes must be continuous.
    let levels=[];
    for(const direction of [-1,1]){
      const origin=at(side*.154+.0031,direction>0?-.04:1.16,side*.093+.0117).applyMatrix4(g.matrixWorld);
      ray.set(origin,up.clone().multiplyScalar(direction));ray.far=g.scale.y*1.2;
      for(const hit of ray.intersectObjects(body,false)){
        const y=g.worldToLocal(hit.point.clone()).y;
        if(y>-.001&&y<1.16)levels.push([y,direction]);
      }
      report.shinRays++;
    }
    levels.sort((a,b)=>a[0]-b[0]);
    let inside=0;
    for(const [y,dv] of levels){
      inside+=dv;
      if(inside===0&&y<.86)throw Error(g.name+' discontinuity at '+y);
    }
    a.ok(Math.abs(levels[0][0]-min)<1e-6&&inside>0);
    rec.covered=[levels[0][0],1.16];pose.legs.push(rec);
  }
}
for(const d of [...s.days.slice(0,250),...s.days.slice(0,250).reverse()]){
  w.update(d,.173*d.sol,{phase:.805,selected:'T01'});
  for(const g of occupants)if(g.visible){
    if(g.userData.onBoard){
      a.ok(d.arrivals.includes(g.name));a.equal(g.quaternion.w,1);report.aboard++;continue;
    }
    report.standings++;
    if(!g.matrixWorld.equals(stations.get(g.name)))report.dirty++;
  }
}
a.equal(report.dirty,0);
w.dispose();writeFileSync(process.argv[2]||'.cache/boots.json',JSON.stringify(report,null,2));
console.log(JSON.stringify({...report,stations:report.stations.length}));
