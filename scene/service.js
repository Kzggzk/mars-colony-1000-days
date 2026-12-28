import {layout} from './layout.js';
import {C,Q,TWO} from './kit.js';

// Service corridors are laid out once on a two-metre survey grid. The network
// only grows out from existing utility nodes. New takeoffs never move old ones.
function access(id){
  const {x,z}=layout[id];
  const offsets={T:[-8,0],H:[0,-6],I:[0,-6],G:[0,-8],P:[0,-10],O:[0,-6],B:[0,-16],D:[-18,0],L:[0,-6]};
  const [dx,dz]=offsets[id[0]];
  return [Math.round((x+dx)/2),Math.round((z+dz)/2)];
}
const gridKey=(x,z)=>(x+150)*500+z+150;
export function service(k){
  const blocked=new Set(),network=new Set();
  const sizes={T:[6,9],H:[8,6],G:[8,6],D:[16,16],L:[8,6],B:[12,13],I:[7,4.8],P:[11,8],O:[7,4.8]};
  for(const [id,{x,z}] of Object.entries(layout)){
    const [w,d]=sizes[id[0]];
    // Reserve the southern EVA apron at every habitat. The most southerly
    // footing is 8.31 m from the centre. Allow for boots plus 1.23 m of
    // trench cover, using two grid rows. Keep the north tie-in unchanged.
    const south=d+(id[0]==='H'?4:0);
    for(let i=Math.ceil((x-w)/2);i<=(x+w)/2;i++)for(let j=Math.ceil((z-d)/2);j<=(z+south)/2;j++){
      if(id[0]==='D'&&Math.hypot(i*2-x,j*2-z)>16.65)continue;
      blocked.add(gridKey(i,j));
    }
  }
  function connect(parent,id){
    const a=access(id),{x,z}=layout[id],b=k.batch(parent),head=[a[0],a[1],null];
    let tail=head;
    if(network.size){
      const queue=[head],seen=new Set([gridKey(...a)]);
      for(let cursor=0;cursor<queue.length;cursor++){
        const pos=queue[cursor],[i,j,prev]=pos;
        if(network.has(gridKey(i,j))){tail=pos;break}
        let dirs=[[0,-1],[1,0],[-1,0],[0,1]];
        if(prev)dirs.unshift([i-prev[0],j-prev[1]]);
        for(const [di,dj] of dirs){
          const nx=i+di,nz=j+dj,key=gridKey(nx,nz);
          if(seen.has(key)||blocked.has(key)||Math.abs(nx)>120||Math.abs(nz)>93)continue;
          queue.push([nx,nz,pos]);seen.add(key);
        }
      }
    }
    const pts=[];
    for(let t=tail;t;t=t[2]){
      const [i,j]=t;
      // The final grid point at (108,96) lies beyond the D02 elbow. It is
      // not a connection on the finished line and cannot seed a later takeoff.
      if(id!=='D02'||t!==head)network.add(gridKey(i,j));
      let n=pts.length;
      if(n>1&&((pts[n-1][0]===pts[n-2][0]&&pts[n-1][0]===2*i)||(pts[n-1][1]===pts[n-2][1]&&pts[n-1][1]===2*j)))pts.pop();
      pts.push([2*i,2*j]);
    }
    const end={T:[-5.62,0],H:[0,-2.93],G:[0,-4.54],I:[0,-3.41],O:[0,-2.84],L:[0,-3.06],P:[0,4.47],D:[-16.22,0],B:[0,-10.88]}[id[0]];
    // D02's western feed is one metre off the 2 m survey rows. Terminate
    // the long north–south run at the true centreline instead of doubling
    // back or running diagonally across the apron.
    if(id==='D02')pts.at(-1)[1]=z+end[1];
    pts.push([x+end[0],z+end[1]]);
    // Store this branch in the pad's own frame. Quantising the lead as a
    // world-space Float32 at x=109.78 and the socket locally at x=-16.22
    // would otherwise leave a 1.91 micrometre gap between mating faces.
    if(id==='D02'&&parent.position){
      for(const p of pts){p[0]+=parent.position.x;p[1]+=parent.position.z}
      parent.position.set(0,0,0);
    }
    const label={P:C.ochre,G:C.mint,I:C.tank,O:C.mint,H:C.orange,D:C.ochre,B:C.ivory,L:C.mint,T:C.orange}[id[0]];
    for(let i=1;i<pts.length;i++){
      const [x1,z1]=pts[i-1],[x2,z2]=pts[i],dist=Math.hypot(x2-x1,z2-z1);
      const angle=Math.atan2(x2-x1,z2-z1),rot=[0,angle,0];
      if(dist<.001)continue;
      b.cube((x1+x2)*.5,.011,(z1+z2)*.5,2.46,.031,dist+.23,C.paving,rot,'rubber');
      for(const side of [-1,1]){
        const dx=Math.cos(angle)*side,dz=-Math.sin(angle)*side;
        b.cube((x1+x2)*.5+dx*.62,.029,(z1+z2)*.5+dz*.62,.183,.019,dist,C.stone,rot,'rubber');
      }
      b.pipe([x1,.243,z1],[x2,.243,z2],.135,C.dark);
      b.pipe([x1,.394,z1],[x2,.394,z2],.064,label);
      for(let j=0;j<dist-.01;j+=4){
        const u=x1+j*(x2-x1)/dist,v=z1+j*(z2-z1)/dist;
        b.cube(u,.095,v,.613,.163,.324,C.steel,rot);
        b.cube(u,.32,v,.307,.288,.083,C.rim,rot);
        if(j===0){
          b.cube(u,.433,v,.481,.711,.461,C.dark,rot);
          b.cube(u,.67,v,.494,.14,.474,label,rot);
        }
      }
    }
    b.flush();
  }
  return {connect};
}
export function makeHighlight(k,scene){
  const marker=k.group(scene),b=k.batch(marker);
  for(let i=0;i<8;i++){
    const a=TWO*i/8;
    b.ring(0,.11,0,1,.006,C.ok,[Q,0,a],'light',10,.322,4);
  }b.flush();marker.visible=false;return marker;
}
