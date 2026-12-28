// Perspective fit of the live installation. Project envelopes against the four
// side planes, accounting for the fact that the nearest sites are also larger.
// x ± h*(back·p) and y ± v*(back·p) define the limiting plane intercepts.
import {layout} from '../scene/layout.js'
const unit=v=>{const s=Math.hypot(...v);return v.map(x=>x/s)}
const back=unit([.39,.655,.643]),right=unit([back[2],0,-back[0]])
const up=[back[1]*right[2],back[2]*right[0]-back[0]*right[2],-back[1]*right[0]]
const lens=28
export function overviewFit(day,aspect){
 const h=.5*36/lens*.862*Math.min(1,aspect),v=.5*36/lens*.774/Math.max(1,aspect)
 // D includes an approaching 24 m craft. Buildings are fitted with a
 // conservative upright square enclosing service fittings, people and mast.
 function fit(axis,tan){
  let left=Infinity,right=-Infinity
  for(const id of day.active){
   const {x,z,radius}=layout[id],height=id.startsWith('D')?25:12
   const r=id[0]==='T'?11.3:radius
   for(const s of [-1,1]){
    const a=axis[0]+s*tan*back[0],b=axis[1]+s*tan*back[1],c=axis[2]+s*tan*back[2]
    const bound=x*a+z*c+s*r*(Math.abs(a)+Math.abs(c))+b*(s*b>0?height:-.1)
    if(s>0)right=Math.max(right,bound)
    else left=Math.min(left,bound)
   }
  }
  return {mid:(left+right)/2,distance:(right-left)/(2*tan)}
 }
 const a=fit(right,h),b=fit(up,v)
 const z=day.active.reduce((m,id)=>m+(layout[id].x*back[0]+layout[id].z*back[2])/day.active.length,0)
 const distance=Math.max(z+28,a.distance,b.distance)
 const at=right.map((n,i)=>a.mid*n+b.mid*up[i]+z*back[i])
 return {eye:at.map((p,i)=>p+(distance-z)*back[i]),at,mm:lens}
}
