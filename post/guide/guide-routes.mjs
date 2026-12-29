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
const idsInMarkup=new Set([...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]))
function launch(hash){
 const stubs={},el=id=>{assert(idsInMarkup.has(id),'unmatched DOM id '+id);return stubs[id]??=fakeNode()}
 const clipboard={last:null,denied:false,async writeText(t){if(this.denied)throw Error('mock denied');this.last=t}}
 const doc={addEventListener(){},getElementById:el,createElement:fakeNode,createTextNode:t=>({tag:'#text',textContent:t}),execCommand:()=>false}
 const cx=vm.createContext({document:doc,navigator:{clipboard},location:{hash},URLSearchParams,TextEncoder})
 const evaluate=s=>vm.runInContext(s,cx,{timeout:9000})
 evaluate(script)
 return {evaluate,el,clipboard}
}
const {evaluate,el,clipboard}=launch('')
const M=evaluate('M')
const {links:L,claims:C}=M
assert(html.includes('模型假设每批干粮自带库容，粮仓未设固定上限。'))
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
const routes=[],headers=['日账','氧 kg','水 kg','粮 kg','电 kWh'],labels=['日初','到货','生产','回收','需求','实供','损失','溢出','日末','欠供','容量']
const keys=['open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall','cap']
const resources=['oxygen','water','food','energy'],fixed=new Intl.NumberFormat('zh-CN',{maximumFractionDigits:4,useGrouping:false})
const catalog=el('files').children,filters=el('filters').children,groups={}
assert.equal(catalog.length,L.files.length)
for(let i=0;i<catalog.length;i++){
 const a=catalog[i],v=L.files[i];assert.equal(a.tag,'a');assert.equal(a.href,v.h)
 assert.equal(a.children[0].textContent,v.t);assert.equal(a.children[2].textContent,v.n)
 assert.equal(a.target,'_blank');assert.equal(a.rel,'noopener')
}
for(const b of filters){
 b.onclick()
 groups[b.textContent]=catalog.filter(a=>!a.hidden).length
 assert(catalog.every((a,i)=>!!a.hidden===(b.textContent!=='全部'&&L.files[i].c!==b.textContent)))
}
filters[0].onclick()
assert.equal(el('allSources').attrs.href,L.pages[2])
assert.equal(el('repo').attrs.href,M.repo)
assert.equal(el('source').attrs.href,M.repo+'/releases')
assert.equal(dest(el('cues').children.at(-1).href).sol,1000)
const checks={catalogFilters:groups,cueDeepLinks:0,mainDeepLinks:0,briefDeepLinks:0,dialogs:0,copy:0,copyFallback:0,modifiedClick:0,renderedExcerpts:0,tableCells:0,unboundedFoodCaps:0,columns:headers,rows:labels}
for(const f of [0,359,719]){
 const tab=launch('#brief=1&frame='+f)
 assert.equal(tab.evaluate('src'),M.short[f]);assert.equal(tab.evaluate('frame'),f)
 assert.equal(tab.el('openDirect').attrs.href,L.short);assert.equal(tab.el('player').src,L.short);checks.briefDeepLinks++
}

for(let i=0;i<C.length;i++){
 const c=C[i]
 el('cues').children[i].onclick()
 assert.equal(evaluate('active'),i)
 const l=el('ledger').attrs.href,t=el('trial').attrs.href,p=el('proof').attrs.href
 assert.equal(p,L.root+c.proof);assert.equal(el('claim').textContent,c.title)
 assert.equal(el('same').attrs.href,L.pages[0]+'#frame='+c.f)
 assert.equal(evaluate('src'),c.f);assert.equal(evaluate('sol'),c.sol)
 const ledger=dest(l);assert.equal(ledger.tab,'life');assert.equal(ledger.sol,c.sol)
 const action=c.trial?trial(t):dest(t)
 if(c.trial)assert.equal(t,L.pages[1]+'#'+c.trial);else assert.equal(action.frame,c.f)
 assert.equal(el('refLine').hidden,!c.ref);if(c.ref)assert.equal(el('ref').attrs.href,c.ref[1])
 assert.equal(ledger.loop,c.loop);assert.equal(ledger.mode,'whole')
 assert.equal(l,L.pages[0]+'#sol='+c.sol+'&tab=life&loop='+c.loop)
 assert.equal(dest(el('same').attrs.href).frame,c.f)
 for(const [name,field] of [['why','finding'],['limit','scope'],['look','eye']])assert.equal(el(name).textContent,c[field])
 for(const [prefix,key]of [['#cue='+c.k,'cueDeepLinks'],['#frame='+c.f,'mainDeepLinks']]){
   const tab=launch(prefix)
   assert.equal(tab.evaluate('src'),c.f);assert.equal(tab.evaluate('sol'),c.sol)
   assert.equal(tab.evaluate('active'),i);assert.equal(tab.el('ledger').attrs.href,l);assert.equal(tab.el('player').src,L.wide);checks[key]++
 }
 const proof=el('proof'),dialog=el('inspect');let intercepted=false
 proof.onclick({ctrlKey:true,preventDefault(){intercepted=true}})
 assert(!dialog.open&&!intercepted);checks.modifiedClick++
 proof.onclick({preventDefault(){intercepted=true}});assert(dialog.open&&intercepted);checks.dialogs++
 assert.equal(el('issue').textContent,c.title);assert.equal(el('decision').textContent,c.finding);assert.equal(el('caution').textContent,c.scope)
 const label=el('cue').textContent,sol=String(c.sol).padStart(4,'0')
 assert.equal(el('origin').textContent,'SOL '+sol+'　/　'+label+'　/　f'+c.f)
 assert.equal(el('asOf').textContent,'原案 · 第 '+c.sol+' 日收支')
 const source=read(path.join(project,c.proof)),delivered=read(path.join(folder,p))
 assert.equal(source,delivered);assert.equal(c.head,sha(source))
 assert.equal(el('checksum').textContent,c.proof+'　·　SHA-256　'+c.head)
 const lines=source.split(/\r?\n/),citations=el('citations').children
 assert.equal(citations.length,c.evidence.length)
 for(let j=0;j<citations.length;j++){
   const quote=citations[j],[num,text]=c.evidence[j]
   assert.equal(quote.tag,'q');assert.equal(quote.children.length,2)
   assert.equal(quote.children[0].textContent,'L'+num);assert.equal(quote.children[1].tag,'#text')
   assert.equal(quote.children[1].textContent,lines[num-1]);assert.equal(text,lines[num-1]);checks.renderedExcerpts++
 }
 const url=M.repo+'/blob/main/'+c.proof+'#L'+c.evidence[0][0]
 const links={localRecord:p,onlineRecord:url,csv:L.root+'data/ledger.csv',sheet:L.root+'analysis/SOL-1000.ods'}
 for(const [id,received]of Object.entries(links))assert.equal(el(id).attrs.href,received)
 const table=el('balances').children
 assert.equal(table.length,12)
 assert.deepEqual(table[0].children.map(cell=>cell.textContent),headers)
 assert(table[0].children.every(cell=>cell.tag==='th'&&cell.scope==='col'))
 const shown=[]
 for(let row=0;row<keys.length;row++){
   const cells=table[1+row].children
   assert.equal(table[1+row].tag,'tr');assert.equal(cells.length,5)
   assert.equal(cells[0].tag,'th');assert.equal(cells[0].scope,'row');assert.equal(cells[0].textContent,labels[row])
   shown.push(cells.slice(1).map(x=>x.textContent))
   for(let col=0;col<4;col++){
     const resource=resources[col],key=keys[row],raw=daily[c.sol-1].ledger[resource][key],v=cells[col+1]
     assert.equal(c.values[row][col],raw);assert.equal(v.tag,'td')
     if(raw===null){
      assert(resource==='food'&&key==='cap')
      assert.equal(v.textContent,'未设上限','Unlimited cargo capacity must not be displayed as zero')
      checks.unboundedFoodCaps++
     }else assert.equal(v.textContent,fixed.format(raw),c.k+' '+key+' '+resource)
     checks.tableCells++
   }
 }
 el('return').onclick();assert(!dialog.open)
 clipboard.denied=false;await el('copy').onclick()
 const text=clipboard.last
 for(const expected of ['SOL '+c.sol,'f'+c.f,label,c.title,c.finding,c.scope,url,...(c.ref||[])])assert(text.includes(expected))
 checks.copy++
 clipboard.denied=true;await el('copy').onclick();assert(el('dialog').open&&el('plain').selected)
 assert.equal(el('plain').value,text);el('close').onclick();assert(!el('dialog').open);checks.copyFallback++
 routes.push({key:c.k,tc:label,ledger,href:t,proof:p,action,dialog:{excerptLines:c.evidence.map(v=>v[0]),proofSHA256:c.head,online:url,display:shown,copySHA256:sha(text)}})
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
const result={node:process.version,htmlSHA256:sha(html),scope:'Extracted offline JS functions. UI sinks and video callbacks mocked. No browser, playback or GPU assertion.',pageSha256:pages.map(sha),mapcheck,checks,rowsCompared:daily.length*4,mismatches,legacyDoubleRounding:ideal,routes}
process.stdout.write(JSON.stringify(result))
