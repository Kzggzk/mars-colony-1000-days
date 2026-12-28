// Acceptance run of the external service interlock. The pressure hatch,
// crew assignments and all four daily ledgers are independent of this test.
import {C,Q} from './kit.js';
import {layout} from './layout.js';
import {latchSpec} from './latch.js';

const rows=[
 // host, socket X, socket height, socket Z, luminous centre height
 ['I07',-2.30,10.518,0,12.13],
 ['B04',-3.07,4.438,.63,7.52],
 ['H08',0,6.46,0,8.93],
 ['T01',.597,6.087,0,8.93],
 ['G08',.65,5.571,0,8.32],
 ['P03',8.91,3.77,4.224,7.54],
 ['P06',8.91,3.77,4.224,7.54],
 ['P10',8.91,3.77,4.224,8.93]
];
const point=(id,x,y,z)=>Object.freeze([layout[id].x+x,y,layout[id].z+z]);
const relays=Object.freeze(rows.map(([id,x,y,z,h],i)=>Object.freeze({
 id,at:136.21+.348*i,point:point(id,x,h,z),foot:point(id,x,y,z),
 echo:point('H01',(i-3.5)*1.39,8.08,0),echoAt:140.54+.24*(7-i)
})));
export const finaleSpec=Object.freeze({
 commissioned:988,relays,receiver:'H01',
 reply:Object.freeze({id:'P10',at:139.42,point:point('P10',0,6.8,4.224)}),
 release:141.25,guide:141.90,contact:142.36,settle:142.527,contactPoint:latchSpec.contact
});

export function finalePose(day,seconds){
 const {release,guide,contact,settle,reply}=finaleSpec;
 const fin=day.sol===1000,eligible=day.sol>=finaleSpec.commissioned;
 const can=id=>day.active.includes(id)&&!day.offline.includes(id);
 const signals=[],echoes=[];
 let valid=fin&&can('H01');
 for(const p of relays){
   valid=valid&&can(p.id);
   signals.push(valid&&seconds>=p.at);
 }
 const answered=valid&&seconds>=reply.at;
 for(const p of relays)echoes.push(answered&&seconds>=p.echoAt);
 const cycle=answered&&seconds>=release;
 const travel=latchSpec.contactTime-latchSpec.guide;
 // The first leg withdraws just the inspection tongue. The second leg
 // follows the original crank profile, with its original 167 ms ring-down.
 let latchSeconds=latchSpec.settle;
 if(cycle&&seconds<settle){
   if(seconds<guide)latchSeconds=latchSpec.contactTime-travel*(seconds-release)/(guide-release);
   else if(seconds<contact)latchSeconds=latchSpec.guide+travel*(seconds-guide)/(contact-guide);
   else latchSeconds=latchSpec.contactTime+(seconds-contact);
 }
 return {eligible,signals,echoes,answered,latchSeconds,cycle,sealed:true};
}

function stem(b,x,y,z,cap,width){
 b.cube(x,y+.054,z,width*1.2,.108,width,C.dark,null,'rubber');
 const len=cap-y-.108;
 b.cube(x,y+.108+len*.5,z,width*.79,len,width*.77,C.steel,null,'rubber');
 b.cube(x,cap-.079,z,width,.158,width*.91,C.ochre,null,'metal');
}
// Dynamic lens, support and optics are separate. A translucent 3D volume
// gives the lens a short scatter skirt even in the reflected cubemap.
function glass(k,host,point,name,width,height,depth,level=1,at=null,reply=false){
 const T=k.T,[xx,y,zz]=point,x=xx-host.position.x,z=zz-host.position.z;
 const fixture=k.group(host,x,y,z),b=k.batch(fixture);
 fixture.name=name;
 const core=k.group(fixture),c=k.batch(core);core.name=name+' • lens';
 c.cube(0,0,0,width,height,depth,C.bright,null,'light');c.flush();
 const lit=core.children[0],mat=new T.MeshBasicMaterial({color:0x111e23,toneMapped:false});
 mat.name=name;k.mats[name]=mat;lit.material=mat;lit.castShadow=false;lit.receiveShadow=false;
 for(const s of [-1,1]){
   // B04's high-angle header uses the shallow shroud. The lower
   // bearing spans the full width of the pedestal on every site.
   const lip=host.name==='B04'&&s>0 ? .026 : .080;
   b.cube(0,s*(height*.5+.055),0,width+.24,.11,depth+2*lip,C.ink,null,'rubber');
   b.cube(s*(width*.5+.05),0,0,.1,height,depth+.08,C.steel,null,'rubber');
   for(const side of [-1,1])b.drum(s*(width*.5+.05),0,side*(depth*.5+.057),.026,.034,C.rim,[Q,0,0],'metal',6);
 }
 b.flush();
 const glowMaterial=new T.ShaderMaterial({
   transparent:true,depthWrite:false,blending:T.AdditiveBlending,
   uniforms:{tint:{value:new T.Color()}},
   vertexShader:`varying vec3 n; varying vec3 d;
     void main(){vec4 p=modelViewMatrix*vec4(position,1.);n=normalMatrix*normal;
     d=-p.xyz;gl_Position=projectionMatrix*p;}`,
   fragmentShader:`varying vec3 n; varying vec3 d;uniform vec3 tint;
     void main(){float w=clamp(dot(normalize(n),normalize(d)),0.,1.);
       gl_FragColor=vec4(tint,w*w*w*.24);}`
 });
 k.mats[name+' • scatter']=glowMaterial;
 const glow=new T.Mesh(k.primitive('inspection light',()=>new T.SphereGeometry(1,24,16)),glowMaterial);
 glow.name=name+' • scatter';glow.scale.set(width*.79,height*1.54,depth*1.93);glow.renderOrder=61;fixture.add(glow);
 const steady=glow.scale.clone();
 return (visible,signal,seconds=0)=>{
   fixture.visible=visible;glow.visible=!!signal;fixture.userData.status=signal;
   mat.color.setHex(signal===2?0x48ffe4:signal===1?0xffb349:0x15242b);
   if(signal)mat.color.multiplyScalar(2.51*level);
   glowMaterial.uniforms.tint.value.copy(mat.color);
   // Emission rises once on switch-on, then decays into the steady skirt.
   // No change to the light housing, true source or eight mirror repeaters.
   if(at!==null){
     glow.scale.copy(steady);
     if(signal){
       const burst=Math.exp(-Math.max(0,seconds-at)*6.4),gain=.658+.59*burst;
       // Keep the long return lamp's scatter inside its own 15.6 m
       // window. The next amber relay, 8.91 m to the east, remains clear.
       if(reply)glow.scale.set(steady.x*(.461*gain),steady.y*(2.42*gain),steady.z*(1.89*gain));
       else glow.scale.set(steady.x*(2.29*gain),steady.y*(3.05*gain),steady.z*(2.55*gain));
       glowMaterial.uniforms.tint.value.multiplyScalar(.736+.515*burst);
     }
   }
 };
}
export function fitFinale(k,objects){
 const route=relays.map((r,i)=>{
   const [id,x,y,z,h]=rows[i],host=objects.get(id),mount=k.group(host),b=k.batch(mount);
   mount.name=id+' • link pedestal';
   const half=.51;
   stem(b,x,y,z,h-half-.11,id==='G08'?.061:id==='B04'?.169:.184);
   for(const side of [-1,1]){
    b.strut([x,id==='P10'?6.40:y+.36,z],[x+side*1.23,h-half-.167,z],.094,C.steel);
    b.cube(x+side*1.23,h-half-.16,z,.18,.10,.19,C.dark,null,'rubber');
   }
   b.flush();
   const beam=glass(k,host,r.point,id+' • inspection relay',3.70,half*2,.91,1.4,r.at);
   const repeat=glass(k,objects.get('H01'),r.echo,'H01 • '+id+' repeater',1.135,1.04,.505);
   return (show,showEcho,stage,seconds)=>{
     mount.visible=show;beam(show,stage,seconds);repeat(showEcho,stage);
   };
 });
 const bar=k.group(objects.get('H01')),b=k.batch(bar);
 bar.name='H01 • signal bridge';
 b.cube(0,7.325,0,11.32,.25,.68,C.steel,null,'rubber');
 for(const x of [-4.5,0,4.5])stem(b,x,6.46,0,7.20,.326);
 b.flush();
 const p10=objects.get('P10'),rack=k.group(p10),c=k.batch(rack);
 rack.name='P10 • return bridge';
 // The east mast is shared with the last transmitter. Two flanges support
 // the long return lens at either end and a triangulated lower chord.
 // At y=5.810 each gusset bears against the underside of a shoe.
 // Both shoe tops at y=6.018 seat the continuous 120 mm lower chord.
 // The west shoe rests on its post. The east is flush to the shared mast.
 const cheek=8.91-.184*.79/2;
 stem(c,-8.91,3.77,4.224,5.810,.184);
 for(const side of [-1,1]){
   const end=side<0?9.04:cheek,inner=6.76;
   c.cube(side*(end+inner)/2,5.914,4.224,end-inner,.208,.295,C.steel,null,'rubber');
   const gusset=k.primitive('P10:brace:'+side,()=>{
     const section=new k.T.Shape();
     section.moveTo(side*cheek,4.250);section.lineTo(side*cheek,4.50);
     section.lineTo(side*7.245,5.810);section.lineTo(side*6.946,5.810);
     section.closePath();
     return new k.T.ExtrudeGeometry(section,{depth:.146,bevelEnabled:false});
   });
   c.shape(gusset,0,0,4.151,1,1,1,C.steel,null,'metal');
 }
 c.cube(0,6.078,4.224,15.84,.12,.356,C.deep,null,'rubber');c.flush();
 const reply=glass(k,p10,finaleSpec.reply.point,'P10 • return lamp',15.60,1.104,.769,1.9,finaleSpec.reply.at,true);
 return (pose,cut,seconds)=>{
   const active=id=>pose.eligible&&cut!==id;
   bar.visible=active('H01');rack.visible=active('P10');
   route.forEach((set,i)=>set(active(rows[i][0]),active('H01'),pose.echoes[i]?2:pose.signals[i]?1:0,seconds));
   reply(active('P10'),pose.answered?2:0,seconds);
 };
}
