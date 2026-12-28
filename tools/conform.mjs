import fs from 'node:fs'
import {cameraLabel} from '../film/identity.js'
import {waterPair} from '../film/water.js'
import {landingPose} from '../scene/motion.js'
import {finaleTable} from '../film/finale.js'
import {lockTable} from '../film/lock.js'
import {permitTable,lastPermitTable} from '../film/permit.js'
import {receiptTable} from '../film/receipt.js'
import {busTable} from '../film/bus.js'
import {terminalTable} from '../film/terminal.js'
import {compressorTable} from '../film/compressor.js'
import {landingTable} from '../film/contact.js'
import path from 'node:path'
import {shots,frameOf,atFrame,tc,FPS,chapterList} from '../film/timeline.js'
import {directed} from '../film/camera.js'
import {portrait} from '../film/portrait.js'
import {anchors,layout} from '../scene/layout.js'
const data=JSON.parse(fs.readFileSync('data/state.json'))
const voice=JSON.parse(fs.readFileSync('film/voice.json'))
const out=process.argv[2]||'film/conform'
fs.mkdirSync(out,{recursive:true})
const through=data.days.length
const last=frameOf(through,1)
const write=(p,data)=>fs.writeFileSync(path.join(out,p),data)
const csv=(p,rows)=>write(p,rows.map(a=>a.map(s=>typeof s==='string'&&/[",\n]/.test(s)?'"'+s.replaceAll('"','""')+'"':s).join(',')).join('\n')+'\n')
const mobile=[],sections=[],frames=[],round=x=>+x.toFixed(6)
for(let i=0;i<=last;i++){
 const clock=atFrame(i),d=data.days[clock.sol-1],s=clock.shot,cam=directed(clock)
 if(!d.active.includes(s.target))throw Error('No '+s.target+' for '+d.sol)
 const b=portrait(clock)
 for(const key of ['eye','at','up','aperture','section','focus']){
   if(JSON.stringify(b[key])!==JSON.stringify(cam[key]))throw Error('Optical centre or cutaway changed in mobile version f'+i)
 }
 if(cam.section)sections.push({frame:i,shot:s.id,id:s.target})
 mobile.push([i,s.id,clock.sol,b.mm,b.shiftX??0,+!!b.section])
 const source=anchors[s.target],near=source[({machine:'macro',latch:'macro',clutch:'drive',reserve:'waterColumn',cut:'collar',switch:'macro',connect:'macro',tripBank:'trip',busBank:'bus',storage:'store',rotor:'axis',oxygenGrid:'oxygenGrid',oxygenLine:'axis',balance:'waterGrid',weatherGrid:'grid',firstYield:'yieldMeter',answer:'macro',crown:'macro'})[s.rig]]||source.center
 const delta=near.map((q,k)=>q-cam.eye[k]),fwd=cam.at.map((q,k)=>q-cam.eye[k]),distance=Math.hypot(...delta)
 const pan=(-fwd[2]*delta[0]+fwd[0]*delta[2])/(Math.hypot(fwd[0],fwd[2])*distance)
 frames.push([i,tc(i),clock.sol,round(clock.phase),s.id,s.target,s.rig,...cam.eye.map(round),...cam.at.map(round),cam.mm,cam.aperture,round(cam.focus),round(distance),round(pan),d.population,d.moduleCount,d.eventIds.join('|'),round(d.dust),...Object.values(d.ledger).map(x=>round(x.close))])
}
write('sections.json',JSON.stringify(sections,null,1)+'\n')
csv('portrait.csv',[['frame','shot','sol','lens_mm','shiftX_mm','section'],...mobile])
csv('frames.csv',[['frame','tc','sol','phase','shot','id','rig','x','y','z','tx','ty','tz','lens_mm','fstop','focus_m','source_m','pan','people','modules','event','dust','oxygen_kg','water_kg','food_kg','energy_kWh'],...frames])
csv('shots.csv',[['shot','in','out_exclusive','first_sol','last_sol','subject','camera','lens_mm','title','cut'],...shots.filter(s=>s.lo<=through).map(s=>[s.id,tc(s.first),tc(Math.min(s.last,last)+1),s.lo,Math.min(s.hi,through),s.target,s.rig,s.mm,s.title,s.why])])
csv('events.csv',[['id','start_sol','peak_sol','end_sol','start_tc','peak_tc','out_exclusive','targets','title'],...data.events.map(e=>[e.id,e.start,e.peak,e.end,tc(frameOf(e.start)),tc(frameOf(e.peak,.58)),tc(frameOf(e.end,1)+1),e.targets.join('|'),e.title])])
write('finale.json',JSON.stringify(finaleTable(data),null,1)+'\n')
write('lock.json',JSON.stringify(lockTable(),null,2)+'\n')
write('identities.json',JSON.stringify(frames.map(([f])=>cameraLabel(data,atFrame(f))).filter(Boolean),null,1)+'\n')
write('water-pair.json',JSON.stringify(frames.map(([f])=>waterPair(data,atFrame(f))).filter(Boolean),null,1)+'\n')
write('last-permit.json',JSON.stringify(lastPermitTable(data),null,2)+'\n')
write('permit.json',JSON.stringify(permitTable(data),null,2)+'\n')
write('receipt.json',JSON.stringify(receiptTable(data),null,2)+'\n')
write('bus.json',JSON.stringify(busTable(data),null,2)+'\n')
write('terminal.json',JSON.stringify(terminalTable(data),null,2)+'\n')
write('compressor.json',JSON.stringify(compressorTable(data),null,1)+'\n')
write('landings.json',JSON.stringify(landingTable(data),null,2)+'\n')
// The first living-quarters dolly continues to the actual cut. Its outgoing
// ambience decays over 24 ms, after the cut and without a velocity spike.
const bridges=[]
for(const s of shots.filter(s=>s.rig==='newBerth'&&s.first<=last)){
 const c=atFrame(s.first-1)
 const tail=directed({...c,frame:s.first,seconds:s.first/FPS})
 const source=anchors[c.shot.target].center
 bridges.push({frame:s.first,previous:c.shot.id,current:s.id,emitter:c.shot.target,source,
   eye:tail.eye,source_m:round(Math.hypot(...source.map((v,i)=>v-tail.eye[i]))),releaseSamples:1152})
}
write('room-bridge.json',JSON.stringify(bridges,null,2)+'\n')
write('lens-shift.json',JSON.stringify(frames.flatMap(([frame])=>{
 const p=directed(atFrame(frame))
 return p.shiftX?[{frame,shiftX_mm:p.shiftX}]:[]
}),null,2)+'\n')
const plume=[]
for(const ev of data.events.filter(e=>e.kind==='supply')){
 const id=ev.targets[0],pad=layout[id]
 for(let f=frameOf(ev.start);f<=frameOf(ev.start,1);f++){
   const c=atFrame(f),pose=landingPose(c.phase),xyz=[pad.x,pose.altitude+pose.suspension+.741,pad.z]
   plume.push({f,event:ev.id,id,sol:c.sol,xyz,ear:directed(c).eye,rig:c.shot.rig,thrust:c.phase<.58})
 }
}
write('plume.json',JSON.stringify(plume,null,1)+'\n')
write('layout.json',JSON.stringify({layout,anchors},null,2)+'\n')
const stamp=(s)=>{const t=Math.round(1000*s);return [Math.floor(t/3600000),Math.floor(t/60000)%60,Math.floor(t/1000)%60].map(v=>String(v).padStart(2,0)).join(':')+','+String(t%1000).padStart(3,0)}
for(const [code,k] of [['zh-Hans',4],['en',3]]){
 let words=voice.filter(v=>v[2]<(last+1)/FPS).map((v,i)=>[i+1,stamp(v[2]-.06)+' --> '+stamp(Math.min((last+1)/FPS,v[2]+v[1]-v[0]+.18)),v[k]].join('\n')).join('\n\n')+'\n'
 write(code+'.srt',words)
 write(code+'.vtt','WEBVTT\n\n'+words.replace(/(\d\d:\d\d:\d\d),/g,'$1.'))
}
// Retain the original recorded sentence regions, and export an additional
// display cut with frame-exclusive out points. The words must match the take.
const edit=JSON.parse(fs.readFileSync('film/reading.json'))
for(let i=0;i<edit.length;i++){
 const [start,end,id,english,chinese]=edit[i],v=voice[id-1]
 if(!Number.isInteger(start)||!Number.isInteger(end)||end-start<24||!v||!english||!chinese||
   start<(edit[i-1]?.[1]??0)||start/FPS<v[2]-.21||end/FPS>v[2]+v[1]-v[0]+.51)throw Error('Caption clock #'+(i+1))
}
for(const [i,v] of voice.entries()){
 if(edit.filter(e=>e[2]===i+1).map(e=>e[3]).join(' ')!==v[3])throw Error('Caption text #'+(i+1))
}
for(const [code,k] of [['zh-Hans',4],['en',3]]){
 const words=edit.filter(v=>v[0]<=last).map((v,i)=>[i+1,stamp(v[0]/FPS)+' --> '+stamp(Math.min(last+1,v[1])/FPS),v[k]].join('\n')).join('\n\n')+'\n'
 write('read-'+code+'.srt',words)
 write('read-'+code+'.vtt','WEBVTT\n\n'+words.replace(/(\d\d:\d\d:\d\d),/g,'$1.'))
}
const p=chapterList.filter(([s])=>s*FPS<=last)
write('chapters.ffmeta',';FFMETADATA1\n'+p.map(([s,title],i)=>'[CHAPTER]\nTIMEBASE=1/24\nSTART='+s*24+'\nEND='+(p[i+1]?.[0]*24||last+1)+'\ntitle='+title).join('\n')+'\n')
write('chapters.txt',p.map(([s,title])=>tc(s*FPS)+'  '+title).join('\n')+'\n')
console.log({through,count:frames.length,end:tc(last),out})
