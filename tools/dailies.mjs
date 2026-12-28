import {studio} from './studio.mjs'
import {writeFileSync,mkdirSync,readFileSync} from 'node:fs'
import {frameOf,shots,atFrame,tc} from '../film/timeline.js'
import assert from 'node:assert/strict'
const data=JSON.parse(readFileSync('data/state.json'))
const dir=process.argv[2]||'.cache/look',w=+(process.env.W||1280),h=+(process.env.H||720)
mkdirSync(dir,{recursive:true})
const s=await studio({w,h,cinema:!process.env.LIVE,samples:+(process.env.SAMPLES||2)})
const list=process.argv.slice(3)
const rec=[]
try{
 const through=data.days.length
 if(!list.length){
  for(const shot of shots.filter(a=>a.lo<=through))list.push('f'+Math.floor((shot.first+Math.min(shot.last,frameOf(through,1)))*.5))
 }
 for(let code of list){
  const [t,mode='film',sel]=code.split('-')
  const [which,p='.68']=t.split('_')
  const f=which.startsWith('f')?Number(which.slice(1)):frameOf(+which,+p)
  const start=Date.now()
  const {img,rec:camera,report}=await s.grab(f,mode,sel||null,'image/jpeg',.98)
  const d=data.days[camera.sol-1]
  assert.equal(report.sol,d.sol)
  assert.deepEqual([...report.visible].sort(),[...d.active].sort())
  assert.equal(report.crew.length,d.population)
  assert.equal(report.width,w);assert.equal(report.height,h)
  writeFileSync(dir+'/'+code+'.jpg',img)
  rec.push({name:code+'.jpg',ms:Date.now()-start,tc:tc(f),camera,report})
  console.log(code,'day',report.sol,report.visible.length,report.crew.length,Date.now()-start,'ms')
 }
 writeFileSync(dir+'/shots.json',JSON.stringify(rec,null,2)+'\n')
}finally{await s.close()}
