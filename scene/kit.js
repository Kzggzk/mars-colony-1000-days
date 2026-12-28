// A small geometry compiler. Merge painted metal by surface response, retaining
// object transforms only where an assembly genuinely moves or can be cut away.
export const C = Object.freeze({
  ceramic:0xe3ded2, bright:0xfff7e8, ivory:0xc9c3b6, foam:0x938b7f, steel:0x728087,
  rim:0xa5adb0, dark:0x2d393e, black:0x131a20, ink:0x0c1419, orange:0xef6c28,
  ochre:0xe9a230, mint:0x29a69b, deep:0x146265, blue:0x224267, tank:0xa6babe,
  paving:0x91705c, dust:0x9e6446, stone:0x704c3b, leaf:0x76a64a, herb:0x356638,
  ok:0x62ffe0, warn:0xff681f, hot:0xffdc90, cool:0xcbf7ff
});
export const PI=Math.PI, Q=PI/2, TWO=2*PI;
export const clamp = (x,a=0,b=1) => Math.max(a,Math.min(b,x));
export function smooth(x){ const t=clamp(x); return t*t*(3-2*t); }
export function seeded(seed=240919){
  let a=seed|0;return ()=>{a=(Math.imul(a,1664525)+1013904223)|0;return (a>>>0)/4294967296};
}
// Straight strokes for durable cut lettering. Starts at the lower left of the emblem.
const strokes = {
  N:'00064046',Q:'100105163645413010 2340',R:'00063645443303 2340',U:'060110304146','/':'0046',
  E:'46060040 0333',K:'0006 0346 0340', V:'0604204446',
  A:'000516364540 0343', T:'0646 260-20', H:'0006 4046 0343', B:'000636454433033241403000', G:'46460600404323',
  O:'103041453616050110', I:'0646 002040 2620', P:'00063645443303', D:'00062645413000',
  L:'060040', C:'4636160501103040', S:'46160504133342413000',
  0:'103041453616050110 0145',1:'152620 1030',2:'0516364544030040',3:'063645433342413000 1333',
  4:'064244 4640 0442',5:'4606033342413000',6:'463616050110304142331303',
  7:'06464510',8:'10304142331405163645443314020110',9:'010030414536160504132343',
  '-':'0343'
};
strokes.T='0646 2620';
strokes.G='4616050110404323';
strokes.B='000636454433033342413000';
strokes[4]='364640 360242';
strokes[8]='103041423303020110 033344453616050403';
strokes[3]='063645443342413000 1333';
strokes[6]='4616050110304142331303';
export function makeKit(T){
  const colors=new Map(), geo=new Map(), pool=new Set();
  const std=(cfg)=>new T.MeshStandardMaterial({vertexColors:true,...cfg});
  const mats={
    paint:std({metalness:.19,roughness:.56}),
    metal:std({metalness:.73,roughness:.34}),
    rubber:std({metalness:.03,roughness:.92}),
    chrome:std({metalness:.91,roughness:.16}),
    cell:std({metalness:.52,roughness:.29}),
    window:std({metalness:.78,roughness:.19}),
    glass:std({metalness:.09,roughness:.26,transparent:true,opacity:.23,depthWrite:false,side:T.DoubleSide,forceSinglePass:true}),
    light:new T.MeshBasicMaterial({vertexColors:true,toneMapped:false}),
    shade:std({metalness:.02,roughness:1}),
    foliage:std({metalness:0,roughness:.86,side:T.DoubleSide}),
    terrain:std({metalness:0,roughness:1})
  };
  const color=n=>{if(!colors.has(n))colors.set(n,new T.Color(n));return colors.get(n)};
  const primitive=(key,fn)=>{if(!geo.has(key))geo.set(key,fn());return geo.get(key)};
  const box=primitive('box',()=>new T.BoxGeometry(1,1,1));
  const rounded=(x,y,z)=>primitive('chamfer:'+x+','+y+','+z,()=>{
    const g=new T.BoxGeometry(1,1,1,3,3,3),a=g.attributes.position,b=g.attributes.normal;
    const sizes=[x,y,z],r=Math.min(.037,.17*Math.min(...sizes));
    for(let i=0;i<a.count;i++){
      const co=[a.getX(i),a.getY(i),a.getZ(i)],d=co.map(c=>Math.abs(c)>.49?Math.sign(c):0);
      const l=Math.hypot(...d),p=co.map((v,k)=>Math.sign(v)*(.5-r/sizes[k])+d[k]*r/(sizes[k]*l));
      a.setXYZ(i,...p);b.setXYZ(i,...d.map((v,k)=>v*sizes[k]));
    }
    return g;
  });
  const cyl=(n,top=1)=>primitive('c'+n+'|'+top,()=>new T.CylinderGeometry(top,1,1,n));
  const orb=(n)=>primitive('s'+n,()=>new T.SphereGeometry(1,n,Math.max(4,n>>1)));
  const tor=(n,m,d,sweep)=>primitive('t'+n+'|'+m+'|'+d+'|'+sweep,()=>new T.TorusGeometry(1,d,m,n,sweep));
  const v=new T.Vector3(),u=new T.Vector3(),w=new T.Vector3(),p=new T.Vector3();
  const vUp=new T.Vector3(0,1,0), sc=new T.Vector3(),q=new T.Quaternion(),eu=new T.Euler();
  const mx=new T.Matrix4(),nm=new T.Matrix3(); 
  const group=(parent,x=0,y=0,z=0)=>{const g=new T.Group();g.position.set(x,y,z);parent?.add(g);return g};
  const finalize=(geometry,mat,parent)=>{
    const mesh=new T.Mesh(geometry,mat);
    mesh.receiveShadow=mat!==mats.light;
    mesh.castShadow=mat!==mats.light&&mat!==mats.glass&&mat!==mats.shade;
    parent.add(mesh);pool.add(geometry);return mesh;
  };
  function batch(parent){
    const blocks={};
    function shape(g,x,y,z,sx,sy,sz,tint,rot,kind='paint'){
      const b=blocks[kind]??={pos:[],nor:[],col:[],indices:[]};
      const offset=b.pos.length/3, c=color(tint);
      if(rot?.isQuaternion)q.copy(rot);else if(rot)q.setFromEuler(eu.set(rot[0],rot[1],rot[2],rot[3]||'XYZ'));else q.identity();
      mx.compose(p.set(x,y,z),q,sc.set(sx,sy,sz));nm.getNormalMatrix(mx);
      const {position,normal}=g.attributes;
      for(let i=0;i<position.count;i++){
        v.fromBufferAttribute(position,i).applyMatrix4(mx);b.pos.push(v.x,v.y,v.z);
        u.fromBufferAttribute(normal,i).applyNormalMatrix(nm);b.nor.push(u.x,u.y,u.z);
        b.col.push(c.r,c.g,c.b);
      }
      if(g.index){for(const i of g.index.array)b.indices.push(offset+i)}
      else for(let i=0;i<position.count;i++)b.indices.push(offset+i);
    }
    function cube(x,y,z,sx,sy,sz,c,rot,m){
      const lo=Math.min(sx,sy,sz),hi=Math.max(sx,sy,sz);
      const soft=m!=='light'&&m!=='rubber'&&((lo>=.069&&hi>=.35&&hi<4.12)||(lo>.023&&hi<.803));
      shape(soft?rounded(sx,sy,sz):box,x,y,z,sx,sy,sz,c,rot,m);
    }
    function drum(x,y,z,r,h,c,rot,m,n=20,top=1){shape(cyl(n,top),x,y,z,r,h,r,c,rot,m)}
    function ball(x,y,z,rx,ry,rz,c,rot,m,n=16){shape(orb(n),x,y,z,rx,ry,rz,c,rot,m)}
    function ring(x,y,z,r,d,c,rot,m,n=32,sweep=TWO,tubeSteps=6){
      shape(tor(n,tubeSteps,d/r,sweep),x,y,z,r,r,r,c,rot,m);
    }
    function between(a,b,size,c,m,round,n){
      const dist=w.fromArray(b).sub(p.fromArray(a)).length();
      if(dist<1e-6)return;
      q.setFromUnitVectors(vUp,w.normalize());p.lerp(v.fromArray(b),.5);
      shape(round?cyl(n||8):box,p.x,p.y,p.z,size,dist,size,c,q,m);
    }
    function pipe(a,b,r,c,m,n){between(a,b,r,c,m,true,n)}
    function strut(a,b,size,c,m){between(a,b,size,c,m,false)}
    function text(value,x,y,z,h,c,m='paint',rotZ=0){
      const k=h/6, w=(6*value.length-2)*k, co=Math.cos(rotZ),si=Math.sin(rotZ);
      for(const [i,l] of [...value].entries()){
        const parts=strokes[l]?.split(' ')||[];
        for(const s of parts)for(let j=0;j<s.length-2;j+=2){
          const a=(6*i+Number(s[j]))*k-w/2, b=(Number(s[j+1])-3)*k;
          const dx=(s[j+2]-s[j])*k,dy=(s[j+3]-s[j+1])*k;
          const px=a+dx*.5,py=b+dy*.5; if(!dx&&!dy)continue;
          cube(x+co*px-si*py,y+si*px+co*py,z,Math.hypot(dx,dy)+.61*k,.94*k,k*.23,c,[0,0,rotZ+Math.atan2(dy,dx)],m);
        }
      }
    }
    function flush(){
      for(const [surface,b] of Object.entries(blocks)){
        if(!mats[surface])throw Error('Unbound scene material '+surface);
        const g=new T.BufferGeometry();
        for(const [key,a] of [['position',b.pos],['normal',b.nor],['color',b.col]])g.setAttribute(key,new T.Float32BufferAttribute(a,3));
        g.setIndex(b.indices);g.computeBoundingSphere();finalize(g,mats[surface],parent);delete blocks[surface];
      }
      return parent;
    }
    return {shape,cube,drum,ball,ring,pipe,strut,text,flush};
  }
  function dispose(){
    for(const g of [...geo.values(),...pool])g.dispose();
    for(const m of Object.values(mats))m.dispose();
    geo.clear();colors.clear();pool.clear();
  }
  return {T,batch,group,dispose,mats,primitive,color,pool};
}
