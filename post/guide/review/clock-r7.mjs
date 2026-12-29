/** R7 delivery. Execute trusted local documents with node:vm. No requests or browser plug-ins.
 * node clock-r7.mjs ENTRY PROJECT CONFORM
 * Plain local DOM stand-ins adapted from post/guide/guide-routes.mjs.
 */
import fs from 'node:fs'
import path from 'node:path'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const [entry,project]=process.argv.slice(2),folder=path.dirname(entry)
const read=n=>fs.readFileSync(n,'utf8'),sha=s=>createHash('sha256').update(s).digest('hex')
const daily=JSON.parse(read(path.join(project,'data/state.json'))).days
const html=read(entry),script=html.match(/<script>([\s\S]*?)<\/script>/)[1]
function fakeNode(tag='div'){
 const node={tag,paused:true,readyState:1,children:[],value:'',open:false,hidden:false,scrollTop:0,
  classList:{toggle(){}},attrs:{},setAttribute(key,v){this.attrs[key]=v},
  removeAttribute(key){delete this.attrs[key]},append(...a){this.children.push(...a)},
  appendChild(a){this.children.push(a);return a},replaceChildren(...a){this.children=a},
  pause(){this.paused=true},load(){},scrollIntoView(){},addEventListener(){},
  showModal(){this.open=true},close(){this.open=false},select(){this.selected=true}}
 Object.defineProperty(node,'textContent',{get(){return (this.own??'')+this.children.map(q=>q.textContent).join('')},set(q){this.own=String(q);this.children=[]}})
 return node
}
import {pathToFileURL} from 'node:url'
const conform=process.argv[4]||path.join(project,'.cache/conform-p05')
const rows=read(path.join(conform,'frames.csv')).trim().split(/\r?\n/).slice(1).map(s=>s.split(','))
assert.equal(rows.length,3456)
const ids=new Set([...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]))
function launch(hash='',defer=false,legacy=false,js=script){
 const stubs={},el=id=>{assert(ids.has(id),id);return stubs[id]??=fakeNode()}
 const video=el('player'),handlers={},jobs=[],docHandlers={},clipboard={async writeText(s){this.last=s}}
 const doc={addEventListener(k,fn){docHandlers[k]=fn},getElementById:el,createElement:fakeNode,createTextNode:t=>({tag:'#text',textContent:t}),execCommand:()=>false}
 Object.assign(video,{addEventListener(k,f){handlers[k]=f},load(){this.readyState=defer?0:1;this.currentTime=0;this.ended=false},pause(){if(!this.paused){this.paused=true;this.onpause()}},async play(){this.paused=false;this.onplay()}})
 if(!legacy)video.requestVideoFrameCallback=f=>jobs.push(f)
 const cx=vm.createContext({document:doc,navigator:{clipboard},location:{hash},URLSearchParams,TextEncoder,requestAnimationFrame:f=>jobs.push(f)})
 const evaluate=s=>vm.runInContext(s,cx,{timeout:9000})
 evaluate(js)
 return {evaluate,el,clipboard,video,handlers,jobs,docHandlers}
}
const CKEY='setup grow cave mine dust gas pad power water food lastdust pov last'.split(' ')
const CA=[53,404,741,1052,1387,1614,1875,2252,2608,2750,2893,3080,3264]
const CS=[1,40,151,235,355,446,535,636,798,872,936,967,1000]
const shots='01 06A 10 12A 16B 20A 25A 27B 33A 34A 36A 39A 40A'.split(' ')
const after='06A 08 11 15A 19A 23A 27A 30A 34A 35A 38B 40A done'.split(' ')
const first=s=>s==='done'?3456:rows.findIndex(r=>r[4]===s)
const starts=shots.map(first),ends=after.map(first)
assert.deepEqual(starts,[0,384,720,864,1283,1526,1872,2116,2590,2682,2828,3048,3144])
const alt=[
 [1,494,75,'07A','G01','harvest','第 75 日首收'],
 [3,960,228,'13A','I02','clutch','I02 停机过程'],
 [3,1056,236,'14A','I02','clutch','第 236 日复机过程'],
 [5,1656,451,'21C','O03','oxygenGrid','制氧全网'],
 [5,1680,455,'22A','O02','rotor','O02 复机过程'],
 [6,1968,573,'26A','D02','padShadow','第 573 日进场'],
 [7,2137,631,'28A','P07','tripBank','三路触点初分'],
 [7,2266,637,'29A','P07','tripBank','触点合闸'],
 [7,2288,638,'29B','P07','storage','第 638 日末满电'],
 [8,2635,825,'33B','I06','water','93% 与 90% 水量卡'],
 [9,2682,872,'34A','D02','roster','第 872 日名册'],
 [11,3088,967,'39C','D02','freight','坡板接通'],
 [11,3124,967,'39D','D02','permit','尚未许可'],
 [11,3125,967,'39D','D02','permit','许可接通'],
 [12,3366,1000,'41B','T01','crown','发信完毕，等待回灯']
]
for(const [i,f,s,h,id,rig] of alt){
 assert.deepEqual([Number(rows[f][2]),...rows[f].slice(4,7)],[s,h,id,rig])
 assert(starts[i]<=f && f<ends[i])
}
const abbr=Array.from({length:720},(_,n)=>n+(n<168?0:n<357?1948:n<453?2691:2736))
const cross=launch(),M=JSON.parse(JSON.stringify(cross.evaluate('M'))),C=M.claims,L=M.links
assert.deepEqual(cross.evaluate('[...phaseCuts]').join(','),starts.join(','))
assert.deepEqual(cross.evaluate('[...linkedUntil]').join(','),ends.join(','))
assert.deepEqual(M.short,abbr)
assert.deepEqual(C.map(q=>q.f),CA);assert.deepEqual(C.map(q=>q.sol),CS);assert.deepEqual(C.map(q=>q.k),CKEY)
assert.equal(C[12].title,'第 1,000 日还有 20 张空床，食物仍靠补给')
assert(C[12].eye.includes('第 988 日 H12 投运，床位从 136 增至 148。'))
assert(C[7].eye.includes('P07 表上的全站储电在第 636 日末为 5,302.755 kWh'))
for(const t of ['画面对应日末','查证卡单列所引日期','所列库存是日末值'])assert(html.includes(t))
const pad=(n,w=2)=>String(n).padStart(w,'0'),tc=f=>[Math.floor(f/1440),Math.floor(f/24)%60,f%24].map(n=>pad(n)).join(':')
const fmt=new Intl.NumberFormat('zh-CN',{maximumFractionDigits:1})
const loops=['oxygen','water','food','energy']
const report={scope:'Executed HTML script with simulated event loop and media controls. Actual decode checked separately.',hash:sha(html),starts,ends,CA,CS,alt,counts:[],switches:[],drive:[],endChecks:[]}
const check=(page,short,f,tally=null)=>{
 const el=page.el,src=short?abbr[f]:f
 const row=rows[src],day=+row[2],d=daily[day-1]
 const i=starts.findLastIndex(x=>x<=src),a=C[i]
 const relation=src>=ends[i]?'前段回看':row[4]===rows[CA[i]][4]?'本镜查证':'关联查证'
 if(tally){tally[relation]=(tally[relation]||0)+1;tally.total++;if(day!==CS[i])tally.dayDiff++}
 assert.equal(page.video.src,short?L.short:L.wide)
 assert.equal(+el('position').value,f)
 assert.equal(+el('position').max,short?719:3455)
 assert.equal(el('tc').textContent,tc(f))
 assert.equal(el('readout').textContent,(short?'原片 '+tc(src):'镜头 '+row[4])+' · '+row[5]+' · f'+src)
 assert.equal(el('same').attrs.href,L.pages[0]+'#frame='+src)
 assert.equal(el('day').textContent,'SOL '+pad(day,4))
 assert.equal(el('people').textContent,d.population+' 人 · '+d.moduleCount+' 模块')
 for(const k of loops)assert.equal(el(k).textContent,fmt.format(d.ledger[k].close))
 assert.equal(el('cueNo').textContent,pad(i+1)+' / 13　·　'+relation+' SOL '+pad(CS[i],4))
 assert.equal(el('claim').textContent,a.title)
 assert.equal(el('why').textContent,a.finding)
 assert.equal(el('look').textContent,a.eye)
 assert.equal(el('limit').textContent,a.scope)
 assert.equal(el('cue').textContent,tc(CA[i]))
 assert.equal(el('ledger').attrs.href,L.pages[0]+'#sol='+CS[i]+'&tab=life&loop='+a.loop)
 assert.equal(el('ledger').textContent,'查第 '+CS[i]+' 日收支 ↗')
 assert.equal(el('cues').children[i].attrs['aria-current'],'true')
 if(tally && (short?[452,453,482,483,527,528]:[3143,3144,3189,3219,3263,3264]).includes(f))report.endChecks.push({short,frame:f,src,day,shot:row[4],cue:el('cueNo').textContent,key:a.k})
 return i
}
for(const short of [false,true]){
 const page=launch(),{el,video:v,jobs}=page, limit=short?720:3456
 if(short)el('short').onclick()
 const tally={short,total:0,dayDiff:0}
 await el('play').onclick()
 for(let f=0;f<limit;f++){v.currentTime=f/24;jobs.shift()(0,{mediaTime:v.currentTime});check(page,short,f,tally)}
 v.ended=true;v.onended();check(page,short,limit-1)
 v.pause();v.ended=false;report.counts.push(tally)
 for(let f=limit-1;f>=0;f--){el('position').oninput({target:{value:String(f)}});assert.equal(Math.floor(v.currentTime*24),f);v.onseeked();check(page,short,f)}
 el('back').onclick();check(page,short,0)
 el('position').oninput({target:{value:99999}});el('next').onclick();check(page,short,limit-1)
}
for(const useShort of [false,true]){
 for(const [i,f] of CA.entries()){
  const pi=useShort?abbr.findIndex(v=>v>=starts[i]&&v<starts[i+1]||i===12&&v>=starts[i]):f
  if(pi<0)continue
  const page=launch('#'+(useShort?'brief=1&':'')+'frame='+pi),{el}=page
  assert.equal(check(page,useShort,pi),i)
  const buttons=alt.filter(a=>a[0]===i)
  assert.equal(el('compare').children.length,buttons.length)
  for(const [j,[,n,,,,,label]] of buttons.entries()){
    const p=launch('#'+(useShort?'brief=1&':'')+'frame='+pi),b=p.el('compare').children[j]
    assert.equal(b.textContent,label+' ↗');assert.equal(b.title,tc(n)+' · f'+n)
    b.onclick();assert.equal(Math.floor(p.video.currentTime*24),n);check(p,false,n)
    p.el('proof').onclick({preventDefault(){}})
    assert.equal(p.el('origin').textContent,'SOL '+pad(CS[i],4)+'　/　'+tc(CA[i])+'　/　f'+CA[i])
    await p.el('copy').onclick()
    assert(p.clipboard.last.includes('SOL '+CS[i]+' · 正片 '+tc(CA[i])+'（24 fps，f'+CA[i]+'）'))
    report.switches.push([useShort,pi,i+1,n])
  }
  el('jump').onclick();check(page,false,f)
  el('prevCue').onclick();check(page,false,CA[(i+12)%13])
  el('nextCue').onclick();check(page,false,f)
 }
}
for(const [i,f] of CA.entries()){
 const q=launch('#brief=1&frame=719',true),v=q.video
 q.el('cues').children[i].onclick();check(q,false,f);v.readyState=1;q.handlers.loadedmetadata();assert.equal(Math.floor(v.currentTime*24),f);check(q,false,f)
 const h=launch('#brief=1&frame=0&cue='+CKEY[i]);check(h,false,f)
}
assert.equal(report.switches.length,22)
for(const legacy of [false,true]){
 const q=launch('#frame=3144',false,legacy)
 await q.el('play').onclick();const stale=q.jobs.shift()
 q.el('short').onclick();await q.el('play').onclick();q.video.currentTime=453/24;q.jobs.shift()(0,{mediaTime:453/24});check(q,true,453)
 stale(0,{mediaTime:400/24});check(q,true,453)
 q.el('long').onclick();q.jobs.shift()(0,{mediaTime:6});check(q,false,0)
}
const {atFrame}=await import(pathToFileURL(path.join(project,'film/timeline.js')).href)
const {drivePose}=await import(pathToFileURL(path.join(project,'scene/ice.js')).href)
const S=JSON.parse(read(path.join(project,'data/state.json'))),fault=S.events.find(q=>q.id==='E05'),rec=S.modules.find(q=>q.id==='I02')
for(let f=0;f<3456;f++){
 const at=atFrame(f),day=daily[at.sol-1]
 assert.equal(at.sol,+rows[f][2])
 if(f<959||f>1066)continue
 const d=drivePose(rec,fault,day,at.seconds,{phase:at.phase,offline:day.offline.includes(rec.id),activation:1})
 assert.equal(d.closed,f<=960||f>=1060)
 assert.equal(d.online,f<960||f>=1056)
 assert.equal(d.speed===0,f>=967&&f<=1060)
 assert.equal(d.speed===1,f<=960||f>=1065)
 if([959,960,961,964,967,1055,1056,1060,1065].includes(f))report.drive.push({f,sol:at.sol,gap_m:d.gap,speed:d.speed,closed:d.closed,online:d.online})
}
assert.equal(report.drive.find(d=>d.f===964).gap_m,.49)
const neg=launch('',false,false,script.replace('2828,3048,3144]','2828,3048,3264]'))
const rejected=[]
for(const brief of [false,true]){
 if(brief)neg.el('short').onclick()
 const a=brief?453:3144,b=brief?528:3264
 const seek=neg.evaluate('seek')
 for(let f=a;f<b;f++){
   seek(f)
   assert.equal(neg.el('claim').textContent,C[11].title)
   assert.throws(()=>check(neg,brief,f),{name:'AssertionError'})
 }
 rejected.push(b-a)
}
report.R4cutNegative={method:'Reinsert original last cut 3264 in memory; unchanged anchor.',rejected}
report.status='PASS'
console.log(JSON.stringify(report))
