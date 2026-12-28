// Vertical camera chart. Each entry is (focal ratio relative to the 36 mm
// horizontal gate, horizontal point of interest in the original negative).
// Keep the optical centre in 3D, the focus plane, roll, exposure, day and
// time. Use a 20.25 × 36 mm gate, moving the principal point where needed.
// Values for a changing composition are [start,end,xStart,xEnd].
import {directed} from './camera.js'
import {shots} from './timeline.js'
export const chart={
 '01':[.67,.85,.50,.48], '02':[.626], '03':[.722], '04':[.704,.70,.47,.47],
 '05':[.68], '06A':[.84], '06B':[.70], '07A':[.70,.74,.5,.57], '07B':[.785],
 '08':[.78], '09A':[.61], '09B':[.60], '09C':[.604], '10':[.64,.525,.50,.468], '11':[.674],
 '12A':[.73], '12B':[.61], '13A':[.61], '13B':[.691], '14A':[.61], '14B':[.635],
 '15A':[.84], '15B':[.704], '16A':[.675], '16B':[.683], '17A':[.683],
 '17B':[.59], '17C':[.683], '18A':[.683], '18B':[.683], '18C':[.68],
 '19A':[.8], '19B':[.687], '20A':[.719], '20B':[.577,.577,.50,.50],
 '21A':[.577], '21B':[.60], '21C':[.556], '22A':[.577], '22B':[.556],
 '23A':[.70], '23B':[.765,.655,.50,.50], '24A':[.712], '24B':[.68], '25A':[.619], '25B':[.66],
 '25C':[.597], '26A':[.644], '26B':[.68], '26C':[.74], '27A':[.67],
 '27B':[.508,.508,.483,.483], '28A':[.508,.508,.483,.483], '28B':[.607], '28C':[.638,.638,.55,.55],
 '29A':[.541], '29B':[.638,.638,.55,.55], '30A':[.678], '30B':[.676],
 '31':[.672], '31B':[.604], '31C':[.72], '31D':[.767],
 '32A':[.729], '32B':[.716], '32C':[.746], '33A':[.602,.602,.435,.435], '33B':[.58],
 '34A':[.687], '34B':[.83], '34C':[.75], '34D':[.66],
 '35A':[.59], '35B':[.73], '35C':[.74], '36A':[.659], '36B':[.595], '36C':[.659],
 '37A':[.79], '37B':[.747], '37C':[.659], '38A':[.659], '38B':[.77],
 '39A':[.834], '39B':[.856], '39C':[.766], '39D':[.67], '40A':[.566],
 '40B':[.61], '40C':[.636], '41A':[.576,.576,.461,.464], '41B':[.93,.65,.475,.497]
}
if(shots.some(s=>!chart[s.id])||Object.keys(chart).length!==shots.length)throw Error('Unmapped mobile shot')
export function portrait(clock){
 const {frame,shot}=clock,p=directed(clock)
 const t=Math.max(0,Math.min(1,(frame-shot.first)/Math.max(1,shot.last-shot.first)))
 const [a,b=a,x=.5,y=x]=chart[shot.id]
 const s=t*t*(3-2*t),ratio=a+(b-a)*s,center=x+(y-x)*s
 const mm=p.mm*ratio,shift=((p.shiftX??0)+(center-.5)*36)*ratio
 return {...p,mm,...(shift||p.shiftX!=null?{shiftX:shift}:{})}
}
