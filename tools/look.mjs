import {openLocal,launch} from './launch.mjs'
import fs from 'node:fs'
const file=process.argv[2]||'.cache/desk.html',dir=process.argv[3]||'.cache/screens'
const names=process.argv.slice(4)
const b=await launch()
fs.mkdirSync(dir,{recursive:true})
try{
 const {page,ctx,errors,network}=await openLocal(b,{file,w:1440,h:900})
 console.log(await page.evaluate(()=>({count:sol1000.ui.day.sol,state:sol1000.app.census(),audio:[document.querySelector('audio').duration,document.querySelector('audio').readyState]})))
 for(const code of names){
  const [size,hash]=code.split('@'),[width,height]=size.split('x').map(Number)
  await page.setViewportSize({width,height})
  if(hash)await page.evaluate(h=>{location.hash=h},hash)
  await page.waitForTimeout(285)
  await page.screenshot({path:dir+'/'+code.replaceAll('=','_').replaceAll('&','-')+'.jpg',quality:94})
  console.log(code,await page.evaluate(()=>[sol1000.ui.day.sol,sol1000.ui.mode,...['#shell','#panel','#transport','#stage'].map(q=>{const e=document.querySelector(q);return [e.clientWidth,e.scrollWidth,e.clientHeight,e.scrollHeight]})]))
 }
 if(errors.length||network.length)throw Error('Capture is not clean')
}finally{await b.close()}
