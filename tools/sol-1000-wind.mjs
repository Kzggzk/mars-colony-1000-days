// Read the six-digit optical rows directly from their seven-segment mesh.
// Independent numerical reference: rated aperture, population surcharge,
// full-grid input minus load. Film haze and daily readings have distinct clocks.
import {strict as a} from 'node:assert';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
const root=resolve(process.argv[2]||'.'),T=createRequire(root+'/package.json')('three');
const {createWorld}=await import(root+'/scene/index.js'),{atFrame,frameOf}=await import(root+'/film/timeline.js');
const {directed,viewMatrix}=await import(root+'/film/camera.js'),{windSpec}=await import(root+'/scene/wind-grid.js');
const S=JSON.parse(readFileSync(root+'/data/state.json'));a.equal(S.days.length,1000);
const w=createWorld(T,S),cam=new T.PerspectiveCamera(),v=(...p)=>new T.Vector3(...p);
const root10=w.objects.get('P10'),find=name=>{let g=root10.getObjectByName('P10 • '+name);a.ok(g);return g};
const screen=find('ledger digits').children[0],glow=find('heat column'),rotor=find('circulation wheel'),station=find('grid');
const grain=w.scene.getObjectByName('Arcadia • windblown surface grains');
const attr=screen.geometry.attributes,position=attr.position,color=attr.color,stride=color.count/(3*6*7);
const codes=[63,6,91,79,102,109,125,7,127,111],getColor=i=>Math.max(color.getX(i),color.getY(i),color.getZ(i));
const report={samples:[],checks:0,segments:0,vertices:0,viewRays:0,screenClear:0,minDigitHeight:Infinity,physicalRays:0,maxMountError:0,maxColumnError:0,maxLedgerError:0,maxDustError:0,reversed:0,inspection:0};
const ray=(start,dir,nodes)=>{const hit=new T.Raycaster(start,dir).intersectObjects(nodes,false)[0];a.ok(hit,start.toArray()+' '+dir.toArray());return hit};
const view=(f,quality='film')=>{
 const t=atFrame(f),d=S.days[t.sol-1],c=directed(t);
 w.update(d,t.seconds,{phase:t.phase,selected:t.shot.target,section:c.section,quality,eye:c.eye});
 viewMatrix(T,cam,c,16/9);
 return {t,d,c};
};
const normal=(q)=>q.clone().project(cam),pv=new T.Matrix4(),save=new Map();
function decode(){
 let cursor=0,values=[];
 for(let i=0;i<3;i++){
  let row='';
  for(let j=0;j<6;j++){
   let mask=0;
   for(let bit=0;bit<7;bit++){
    const on=getColor(cursor)>.19;
    for(let c=0;c<stride;c++){a.equal(getColor(cursor++)>.19,on);report.vertices++}
    if(on)mask|=1<<bit;report.segments++;
   }
   a.ok(!mask||codes.includes(mask));row+=mask?String(codes.indexOf(mask)):' ';
  }
  values.push(Number(row.trim())*(i===2&&find('debit').visible?-1:1)/100);
 }
 return values;
}
function verify(f,reverse=false,quality='film'){
 const {t,d,c}=view(f,quality);
 a.ok(root10.visible);
 const expectedDust=quality==='film'&&!c.section?S.days[d.sol-2].dust*(1-t.phase)+d.dust*t.phase:d.dust;
 const {dust,ledgerDust,ambient,direct,extinction}=w.scene.userData.atmosphere;
 const air=Math.abs(dust-expectedDust);report.maxDustError=Math.max(report.maxDustError,air);
 a.ok(air<1e-12);a.equal(ledgerDust,d.dust);a.equal(grain.visible,dust>.00001);
 const expected= [d.active.filter(id=>id.startsWith('P')&&!d.offline.includes(id)).length*200*.22*2.6*(1-d.dust),13*d.population*d.dust,d.basePower+d.solar-Object.values(d.powerLoads).reduce((sum,x)=>sum+x,0)];
 const decoded=decode();
 for(const [i,value]of expected.entries()){
   const err=Math.abs(decoded[i]-value);report.maxLedgerError=Math.max(report.maxLedgerError,err);
   a.ok(err<=.00500001,[f,i,decoded[i],value].join(' '));
 }
 a.equal(glow.visible,d.dust>0);
 if(glow.visible){
   const y=new T.Box3().setFromObject(glow,true).max.y;
   const err=Math.abs(y-(.837+1.726*d.dust));
   report.maxColumnError=Math.max(report.maxColumnError,err);a.ok(err<1e-6);
 }
 const base=root10.userData.power;a.ok(Math.abs(base.pvFraction-(1-d.dust))<1e-9&&Math.abs(base.baseFraction-1)<1e-9);
 const q={f,sol:d.sol,phase:t.phase,dust,ledgerDust,ambient,direct,extinction,readings:decoded,flow:glow.visible?glow.scale.y:0,wheel:rotor.rotation.z};
 report.checks++;
 if(quality!=='film'){report.inspection++;return}
 if(reverse){a.deepEqual(save.get(f),q);report.reversed++;return}
 save.set(f,q);
 if(t.shot.rig==='weatherGrid'){
   const visible=[];root10.traverseVisible(m=>{if(m.isMesh&&!m.material.transparent)visible.push(m)});
   for(let j=0;j<position.count;j+=stride){
     const center=v();
     for(let b=0;b<stride;b++)center.add(v().fromBufferAttribute(position,j+b));
     screen.localToWorld(center.divideScalar(stride));
     const p=normal(center),h=ray(cam.position,center.clone().sub(cam.position).normalize(),visible);
     if(Math.abs(p.x)<=1&&Math.abs(p.y)<=1&&h.object===screen)report.screenClear++;
     report.viewRays++;
   }
   for(const y of windSpec.rows)for(const x of windSpec.columns){
      const pts=[-1,1].map(s=>normal(screen.localToWorld(v(x,y+s*windSpec.height/2,windSpec.plane))));
      report.minDigitHeight=Math.min(report.minDigitHeight,(pts[1].y-pts[0].y)*1080);
   }
 }
 if(f===frameOf(t.sol,1)&&[916,927,928,930,932,935,936,937,940,941,945,946,967,1000].includes(d.sol))report.samples.push(q);
}
const lo=frameOf(916),hi=frameOf(1000,1);
for(let f=lo;f<=hi;f++)verify(f);
for(let f=hi;f>=lo;f--)verify(f,true);
for(let sol=927;sol<=946;sol++)verify(frameOf(sol),false,'live');
view(frameOf(936,1));
const parts=station.children.filter(q=>q.isMesh),equipment=root10.children.filter(q=>q.isMesh);
for(const [x,z,dx,dz,y,below,above] of [
 ...[-1,1].map(s=>[164+s*1.813,60.25-.287,.328,.304,.31,parts,parts]),
 ...[-1,1].map(s=>[164+s*1.813,60.25-.287,.12,.14,.418,parts,parts]),
 ...[-1,1].map(s=>[164+s*1.813,60.25-.287,.12,.14,.61,parts,parts]),
 ...[-1,1].map(s=>[164+s*3.488,52+7.886,.84,.147,.31,parts,equipment])
]){
 for(const i of [-1,0,1])for(const j of [-1,0,1]){
  const top=ray(v(x+i*dx,y+.02,z+j*dz),v(0,-1,0),below),bot=ray(v(x+i*dx,y-.02,z+j*dz),v(0,1,0),above);
  const error=Math.max(Math.abs(top.point.y-y),Math.abs(bot.point.y-y));report.physicalRays+=2;
  report.maxMountError=Math.max(report.maxMountError,error);a.ok(error<1e-6,[x+i*dx,y,z+j*dz,top.point.y,bot.point.y]);
 }
}
view(frameOf(915));a.ok(!root10.visible&&!root10.userData.windGrid);
a.ok(report.screenClear===report.viewRays&&report.viewRays>0);a.ok(report.minDigitHeight>42);
report.hashes=Object.fromEntries(['scene/wind-grid.js','scene/industry.js','film/timeline.js','film/camera.js'].map(q=>[q,createHash('sha256').update(readFileSync(root+'/'+q)).digest('hex')]));
w.dispose();console.log(JSON.stringify({result:'PASS',...report},null,2));
