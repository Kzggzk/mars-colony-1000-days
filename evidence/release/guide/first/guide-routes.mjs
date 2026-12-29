/** Executes trusted, local delivered source with stubbed presentation methods.
 * No DOM, browser, network, external player, GPU or third-party library required.
 * Invoke from guide-review.py, never pass an untrusted page. */
import fs from 'node:fs'
import path from 'node:path'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
const [entry,project]=process.argv.slice(2),folder=path.dirname(entry)
const read=n=>fs.readFileSync(n,'utf8'),sha=s=>createHash('sha256').update(s).digest('hex')
const daily=JSON.parse(read(path.join(project,'data/state.json'))).days
const html=read(entry),script=html.match(/<script>([\s\S]*?)<\/script>/)[1]
function fakeNode(){
 return {paused:true,readyState:1,classList:{toggle(){}},attrs:{},setAttribute(key,v){this.attrs[key]=v},
 removeAttribute(key){delete this.attrs[key]},append(){},appendChild(a){return a},addEventListener(){},pause(){},load(){},scrollIntoView(){}}
}
const stubs={},el=id=>stubs[id]??=fakeNode()
const cx=vm.createContext({document:{addEventListener(){},getElementById:el,createElement:fakeNode},location:{hash:''},URLSearchParams,TextEncoder})
const evaluate=s=>vm.runInContext(s,cx,{timeout:9000})
evaluate(script)
const M=evaluate('M')
const {links:L,claims:C}=M
assert.equal(C.length,13)
const pages=L.pages.map(f=>read(path.join(folder,f)))
const field=pages[0]
const route=field.match(/function (\w+)\(\)\{let \w+=new URLSearchParams\(location\.hash\.slice\(1\)\)[\s\S]+?\}window\.addEventListener\("hashchange"/)
assert(route,'released 3D parser not found')
const dispatch=route[0].slice(0,route[0].indexOf('window.addEventListener'))
const dest=(href)=>{
 const [page,anchor]=href.split('#')
 assert.equal(page,L.pages[0])
 const s={},sink=vm.createContext({URLSearchParams,location:{hash:'#'+anchor},B:s,qt(v){s.mode=v},Yt(n){s.frame=n},Ur(n){s.sol=n},Ft(n){s.tab=n},ht(){},Na(){}})
 vm.runInContext(dispatch+';'+route[1]+'()',sink,{timeout:1000})
 return s
}
const dec=pages[1]
const payload=dec.match(/<script[^>]* id="payload">([\s\S]*?)<\/script>/)[1]
const core=dec.match(/<script id="core">([\s\S]*?)<\/script>/)[1]
const decx=vm.createContext({URLSearchParams,document:{getElementById:id=>({textContent:payload}),documentElement:{outerHTML:''}},location:{hash:''},window:{addEventListener(){}},TextEncoder})
const evalTrial=s=>vm.runInContext(s,decx,{timeout:6000})
evalTrial(core.slice(0,core.indexOf('function scope('))+'\n'+core.slice(core.indexOf('function parseValue('),core.indexOf('function route()'))+'\naudit()')
function trial(href){
 const [page,anchor]=href.split('#');assert.equal(page,L.pages[1])
 decx.location.hash='#'+anchor
 const a=evalTrial('readRoute()');assert(a,'decision page rejected route')
 const [key,v,sol]=a,q=evalTrial('model(...readRoute().slice(0,2))')
 assert(sol<=q.through)
 const {kind,value,res,through,first,firstGap,missDays,cum,net,close}=q
 return {kind,value,sol,res,through,first,firstGap,missDays,cum,net,close,selected:q.trace[sol].a[res],netToday:q.trace[sol].netToday}
}
const routes=[]
for(let i=0;i<C.length;i++){
 const c=C[i]
 evaluate('jump('+i+')')
 const l=el('ledger').attrs.href,t=el('trial').attrs.href,p=el('proof').attrs.href
 assert.equal(p,L.root+c.proof);assert.equal(el('claim').textContent,c.title)
 assert.equal(el('same').attrs.href,L.pages[0]+'#frame='+c.f)
 assert.equal(evaluate('src'),c.f);assert.equal(evaluate('sol'),c.sol)
 const ledger=dest(l);assert.equal(ledger.tab,'life');assert.equal(ledger.sol,c.sol)
 const action=c.trial?trial(t):dest(t)
 if(c.trial)assert.equal(t,L.pages[1]+'#'+c.trial);else assert.equal(action.frame,c.f)
 assert.equal(el('refLine').hidden,!c.ref);if(c.ref)assert.equal(el('ref').attrs.href,c.ref[1])
 routes.push({key:c.k,tc:el('cue').textContent,ledger,href:t,proof:p,action})
}
const ids=['oxygen','water','food','energy'],fmt=evaluate('nfmt')
const mismatches=[],ideal=[]
for(let i=0;i<daily.length;i++)for(let j=0;j<4;j++){
 const raw=daily[i].ledger[ids[j]].close,expect=fmt.format(raw),got=fmt.format(M.days[i][j+4])
 if(got!==expect)mismatches.push({sol:i+1,resource:ids[j],raw,observed:got,expected:expect})
 const legacy=fmt.format(Math.round(raw*1000)/1000)
 if(legacy!==expect)ideal.push({sol:i+1,resource:ids[j],raw,legacy,expected:expect})
}
const mapcheck=evaluate(`(()=>{
let count=0
for (const isShort of [false,true]){
 switchFilm(isShort)
 for(let f=0;f<(isShort?720:3456);f++){
  seek(f)
  const source=isShort?M.short[f]:f
  if(src!==source||sol!==M.clock[source]||fromTime(v.currentTime)!==f||$('same').attrs.href!==L.pages[0]+'#frame='+source)throw Error('time '+f)
  count++
 }
}
return count
})()`)
const result={node:process.version,htmlSHA256:sha(html),scope:'Extracted offline JS functions. UI sinks and video callbacks mocked. No browser, playback or GPU assertion.',pageSha256:pages.map(sha),mapcheck,rowsCompared:daily.length*4,mismatches,legacyDoubleRounding:ideal,routes}
process.stdout.write(JSON.stringify(result))
