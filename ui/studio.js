import {createStage} from './render.js'
import data from '../data/state.json'
import {atFrame,frameOf,tc} from '../film/timeline.js'
const params=new URLSearchParams(location.search),canvas=document.querySelector('canvas')
const cinema=params.has('cinema')
export function boot(director){
const app=createStage(canvas,data,{cinema,director,msaa:Number(params.get('samples')??2)})
app.resize(Number(params.get('w')||innerWidth),Number(params.get('h')||innerHeight))
const max=frameOf(data.days.length,1)
function grab(frame,mode='film',selected=null,type='image/png',quality=.985,preset=null) {
 if(frame<0||frame>max)throw Error('Outside verified time')
 const rec=app.draw(frame,{mode,selected,free:preset,film:true})
 const img=type?canvas.toDataURL(type,quality).split(',')[1]:null
 const report=app.census()
 return {rec,report,img,tc:tc(frame)}
}
window.sol1000={ready:true,app,data,grab,atFrame,frameOf,tc,max}
}
if(!params.has('portrait'))boot()
