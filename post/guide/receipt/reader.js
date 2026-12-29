// File links are activated only by the reader. No fetch calls or persistent storage.
const $=id=>document.getElementById(id)
const local=model.local
const base='https://github.com/Kzggzk/mars-colony-1000-days'
const src=base+'/blob/main/'
const linkPath=s=>s.split('/').map(encodeURIComponent).join('/')
const assetMap=new Map(model.assets.map(q=>[q.p,q]))
const archiveMap=new Map(model.archive.map(q=>[q.p,q]))
const allRows=[...model.archive,model.seal,...model.assets,...model.outer,...model.whole]
const vol=g=>['master','clean','shared'].includes(g)
const url=q=>base+'/releases/download/'+(vol(q.g)?'masters-v1.0.0':'v1.0.0')+'/'+encodeURIComponent(q.p)
const publicFile=name=>url(assetMap.get(name))
const path=p=>linkPath('赤昼-完整归档/'+p)
const exact=b=>b.toLocaleString('en-US')+' B'
function size(b) {
  const i=b<1000?0:b<1e6?1:b<1e9?2:3, v=b/1000**i
  return (i===0?v:v.toFixed(v<10||i===3?2:1))+' '+['B','KB','MB','GB'][i]
}
function el(tag,text,cls) {
  const x=document.createElement(tag)
  if(text!==undefined)x.textContent=text
  if(cls)x.className=cls
  return x
}
function out(a,h) {
  a.href=h;a.target='_blank';a.rel='noopener noreferrer'
  return a
}
function anchor(n,text,h,cls) {const a=out(el('a',text,cls),h);n.append(a);return a}
function button(n,text,fn,cls) {
  const x=el('button',text,cls)
  x.type='button';x.addEventListener('click',fn);n.append(x);return x
}
const note=(text,flag=false)=>{
  $('toast').textContent=text;$('toast').hidden=false
  clearTimeout(note.t);note.t=setTimeout(()=>$('toast').hidden=true,flag?4700:2300)
}
async function copy(text,from) {
  $('copyFallback').hidden=true
  let ok=false
  try{await navigator.clipboard.writeText(text);ok=true}catch{}
  const a=from||$('copyFallback')
  if(!ok) {
    a.value=text;a.hidden=false;a.focus({preventScroll:true});a.select();a.setSelectionRange(0,text.length)
    try{ok=document.execCommand('copy')===true}catch{}
    if(!from&&ok)a.hidden=true
    if(!ok)a.scrollIntoView({block:'center'})
  }
  const msg=ok?'已复制':'已选中文本，请按 Ctrl/Cmd+C 或长按复制'
  if(from)$('copied').textContent=msg
  else $('pageInfo').textContent=msg
  note(msg,!ok)
}
const anchorList=(id,xs)=>xs.forEach(([label,h])=>anchor($(id),label,h))
const pdf=local?linkPath('赤昼-一页查证.pdf'):src+'docs/'+linkPath('赤昼-一页查证.pdf')
const readme=src+'post/guide/'
anchorList('openers',local?[
 ['返回放映页',linkPath('先看这里.html')],['30 秒汇报',linkPath('赤昼-30秒汇报.mp4')],['离线演示器',linkPath('赤昼-离线演示器.html')],['打印用 PDF',pdf]
]:[['开箱包',publicFile('red-day-start.zip')],['30 秒汇报',publicFile('red-day-brief.mp4')],['打印用 PDF',pdf],['GitHub 源码',base]])
const accessory=(label,f,p)=>[label,local?linkPath(f):publicFile(p)]
anchorList('edit',[
 accessory('接片与复算','赤昼-接片与复算.zip','red-day-kit.zip'),
 accessory('有字换镜包','赤昼-4K换镜-有字.zip','red-day-native-master.zip'),
 accessory('无字换镜包','赤昼-4K换镜-无字.zip','red-day-native-clean.zip'),
 ...(local?[['4K 接点核验',linkPath('赤昼-4K接点核验.html')],['4 秒对照',linkPath('赤昼-剪辑对照.html')]]:[['4K 接点核验',src+'evidence/release/native/README.md']])
])
anchorList('learn',[
 local?['决策实验台',linkPath('赤昼-决策实验台.html')]:['离线实验包',publicFile('red-day-interactive.zip')],
 ['第 872 日依据',local?path('research/evidence/milestones/1000/last-batch.md'):src+'evidence/milestones/1000/last-batch.md'],['打印用 PDF',pdf]
])
anchorList('learnMore',[
 ['源码与成绩',base],['按用途下载',readme+'RECOVER.md'],['合并母版',readme+'MASTERS.md'],['发行记录',base+'/releases'],['收件单代码与许可',readme+'receipt/README.md']
])
$('sealHash').textContent=model.seal.h
$('pin').textContent=assetMap.get('red-day-resume.zip').h
$('fallbackCommand').textContent='python3 -IBS check-delivery.py --manifest-sha256 '+model.seal.h
out($('resume'),local?linkPath('赤昼-断点续传包.zip'):publicFile('red-day-resume.zip'))
const labels={
 start:['开箱','开箱就能看','30 秒汇报、720p 正片、3D 演示器、实验台和随片证据。解压后双击 SOL1000/index.html。','打印版一页 PDF 单独取。开箱包不含原生 4K。'],
 movies:['影片','6 部观看版','30 秒汇报、720p、1080p 正片、手机版、4K HEVC 有字和无字版。','观看版可直接播放。无字 4K 会自动合并 23 片。'],
 editing:['剪辑','剪辑工程和分轨','含无字代理、工程、模型、汇报版时间线和同起点 5 条 WAV。','解压 red-day-editorial.zip。试换一镜另取下方接片包。'],
 research:['查证','研究、试验和逐日证据','演示器、复算表、镜头可见面、独立审片记录、单因素试验及补给边界。','事件复验包会自动合并 40 片。'],
 source:['源码','原片复建环境','包含定版源码 613cb53、离线构建依赖和 Python 复建工具。','源码解压后看 HANDOFF.md。追加的换镜与收件工具同步在 GitHub 主线。'],
 master:['有字母版','原始有字 4K 母版','ProRes 422 HQ，24 fps，144 秒。61 卷与 3 件通用工具，字幕已经合成。','先留 26 GB。最后两行会核卷并写出一部 MOV。'],
 clean:['无字底片','原始无字 4K 底片','同长度、有声。去掉叠加字层，保留物理表盘与铭牌。共 61 卷与 3 件通用工具。','先留 26 GB。最后两行会核卷并写出一部 MOV。'],
 all:['完整归档','完整归档与互相可跳转的查证页','全取还会恢复入口和 600 项总表对应的内容。打开 red-day/index.html。另列的原生换镜包不在其中。','先留 32 GB。此组保留母版分卷，两部 ProRes 合并另需约 25 GB。']
}
const names={
 'red-day-archive-index.zip':'完整归档入口','red-day-start.zip':'开箱即用包','red-day-brief.mp4':'30 秒汇报',
 'red-day-preview.mp4':'720p 预览','red-day-1080p.mp4':'1080p 正片','red-day-portrait.mp4':'手机版','red-day-4k.mov':'有字 4K HEVC',
 'red-day-clean-4k.mov':'无字 4K HEVC','red-day-clean-hd.mp4':'1080p 无字有声代理','red-day-editorial.zip':'完整剪辑工程',
 'red-day-tracks.zip':'声音、字幕与章节','red-day-hardware.zip':'可编辑模型','red-day-brief-project.zip':'汇报版工程',
 'red-day-interactive.zip':'演示器、推演与复算表','red-day-visible.zip':'可见面复核','red-day-native-coverage.zip':'4K 可见面全证据',
 'red-day-critique.zip':'事件独立复验','red-day-lab.zip':'3 组单因素试验','red-day-food.zip':'干粮到货边界',
 'red-day-source.zip':'定版工程源码','red-day-offline-deps.zip':'离线构建依赖','red-day-python-rebuild.zip':'Python 复建工具',
 'red-day-resume.zip':'断点续传包','red-day-start-r1.zip':'早期 R1，仅供历史对照','red-day-kit.zip':'接片与复算',
 'red-day-native-master.zip':'4K 换镜包 · 有字','red-day-native-clean.zip':'4K 换镜包 · 无字',
 'red-day-catalog.json':'运输目录','restore-release.py':'恢复工具','red-day-masters.json':'母版分卷目录','join-masters.py':'母版合并工具'
}
let activeGroup='start'
function dispatch(g) {
  activeGroup=g
  for(const b of $('groups').children)b.setAttribute('aria-pressed',String(g===b.dataset.group))
  const q=model.groups[g]
  const pick=$('pick')
  pick.replaceChildren(new Option('取整组 · '+labels[g][0],''))
  if(q.select)for(const p of q.select)pick.add(new Option(names[p]+' · '+size(archiveMap.get(p).b),p))
  pick.hidden=!q.select||q.select.length===1
  paint()
}
function paint() {
  const g=activeGroup,x=labels[g],q=model.groups[g],only=$('pick').value
  const target=only||g==='start'&&'red-day-start.zip'
  const one=target?archiveMap.get(target):null
  const parts=target?model.assets.filter(r=>r.p===target||r.to===target).length:q.parts
  const n=q.files
  $('use').textContent=one&&only?names[target]:x[1]
  $('why').textContent=only?target:x[2]
  $('location').textContent=only?(parts>1?'工具按原顺序合并，最后再核整件摘要。':'可直取单件。命令只核所选文件。'):x[3]
  $('byteInfo').textContent=exact(one?one.b:q.size)+' · '+parts+' 个下载文件'+(!one&&parts!==n?' → '+n+' 件':'')
  const py=$('os').value,arg=g+(only?' --only '+only:'')
  const commands=['list','fetch','verify'].map(c=>py+' -IBS restore-release.py '+c+' '+arg+(c==='list'?'':' --dir ../red-day'))
  if(g==='master'||g==='clean') {
    const join=py+' -IBS ../red-day/母版分卷/join-masters.py '
    commands.push(join+'verify '+g, join+'join '+g+' --out ../movies')
  }
  $('command').value=commands.join('\n')
  $('copied').textContent=''
  const a=$('quick');a.replaceChildren()
  if(target&&local)anchor(a,'打开本机文件',path(target),'button primary')
  if(target&&parts===1)anchor(a,'GitHub 直取 ↗',publicFile(target),'button'+(local?'':' primary'))
  if(!target&&g==='all'&&local)anchor(a,'本机归档',path('index.html'),'button primary')
  if((g==='master'||g==='clean')&&local)anchor(a,'本机整片',linkPath(g==='master'?'赤昼-4K母版.mov':'赤昼-4K剪辑底片.mov'),'button primary')
  if(one)button(a,'查看摘要',()=>focusPath('archive',target))
  else if(g==='all')button(a,'查归档明细',()=>focusPath('archive',''))
  else if(g==='master'||g==='clean')button(a,'查看分卷',()=>focusPath('assets','SOL1000-'+g+'.mov.'))
  else if(!target)button(a,'查本组文件',()=>focusPath('archive','@'+g))
  a.hidden=!a.childElementCount
  fit()
}
function fit() {
  const t=$('command')
  t.style.height='auto'
  t.style.height=Math.max(t.scrollHeight+4,100)+'px'
}
window.addEventListener('resize',fit)
$('pick').onchange=paint;$('os').onchange=paint;$('copy').onclick=()=>copy($('command').value,$('command'))
for(const [k,q]of Object.entries(model.groups)) {
  const b=button($('groups'),'',()=>dispatch(k))
  b.dataset.group=k;b.append(el('strong',labels[k][0]),el('span',size(q.size)))
}
dispatch(activeGroup)

const scopes={archive:'归档',assets:'发行',whole:'合成长片',...(local?{outer:'本机文件'}:{})}
const types={index:'入口包内',shared:'两版共用',extra:'单独附件',tools:'续传辅助',old:'仅供历史对照',desk:'本机配套',original:'原始 ProRes',remount:'换镜后的 ProRes',seal:'总表自身'}
const category=q=>(labels[q.g]||[])[0]||types[q.g]||''
const groupLabel=(q,k)=>q.p==='SHA256SUMS'?(k==='assets'?'67 行运输辅助表':'归档总表'):names[q.p]||names[q.to]||''
function address(q,k) {
  if(k==='assets')return url(q)
  if(k==='archive') {
    if(local)return path(q.p)
    if(q.p==='接片与复算.zip')return publicFile('red-day-kit.zip')
    if(q.p==='赤昼-一页查证.pdf')return pdf
    const y=assetMap.get(q.p.split('/').pop())
    if(y&&y.h===q.h)return url(y)
    return ''
  }
  return local?linkPath(q.p):''
}
let scope='archive',page=0,selected=null
const norm=s=>String(s).normalize('NFC')
const baseName=s=>s.split('/').pop()
const amount=12
function focusPath(k,value) {
  scope=k;page=0;$('search').value=value;showRows()
  $('find').scrollIntoView({block:'start'})
}
function showRows() {
  const find=$('search').value.trim().toLowerCase().normalize('NFC')
  const custom=find.match(/^@(start|source|editing|research|movies|master|clean)$/)
  const rows=model[scope].map((q,i)=>({q,i})).filter(({q,i})=>{
    const hay=[q.p,q.h,category(q),groupLabel(q,scope),q.g,q.to||'',String(i+1).padStart(3,'0')].join(' ').toLowerCase()
    return !find|| (custom?q.g===custom[1]:find.split(/\s+/).every(w=>hay.includes(w)))
  })
  const n=rows.length,total=rows.reduce((a,x)=>a+x.q.b,0)
  const cards=$('rows');cards.replaceChildren()
  for(const b of $('tabs').children)b.setAttribute('aria-pressed',String(scope===b.dataset.tab))
  $('totals').textContent=(n?'找到 '+n+' 项 · '+exact(total)+' · '+size(total):'没有找到，检查路径或试试摘要前几位。')+(scope==='archive'?'　主归档不含总表自身。':scope==='assets'?'　分片与成品分别查。历史 R1 用于复看。':scope==='whole'?'　由分卷或换镜包合成。':'　顶层交付，不含本收件单和目录。')
  $('reset').hidden=!find
  $('pageInfo').textContent='';$('copyFallback').hidden=true
  for(const {q,i} of rows.slice(page*amount,(page+1)*amount)) {
    const r=el('div',undefined,'listrow')
    r.dataset.row=String(i+1)
    const a=el('div'),b=el('div'),c=el('div',undefined,'buttons')
    const info=el('div',undefined,'file-head')
    info.append(el('span',String(i+1).padStart(3,'0'),'num'),el('span',category(q)),el('b',groupLabel(q,scope)))
    a.append(info)
    const h=address(q,scope)
    if(h)anchor(a,q.p+(h.startsWith('https:')?' ↗':''),h,'path')
    else a.append(el('span',q.p,'path'))
    b.append(el('div',exact(q.b),'sizes'),el('div',q.h,'hash'))
    button(c,'复制摘要',()=>copy(q.h)).setAttribute('aria-label','复制摘要 '+q.p)
    button(c,'比对这项',()=>{selected=q;$('onepick').click()}).setAttribute('aria-label','比对这项 '+q.p)
    if(!h&&scope==='archive'){
      const g=q.g==='index'?'all':q.g==='shared'?'master':q.g
      if(model.groups[g])button(c,'取件',()=>{
        dispatch(g)
        if(model.groups[g].select?.includes(q.p)){$('pick').value=q.p;paint()}
        $('take').scrollIntoView()
      })
    }
    r.append(a,b,c);cards.append(r)
  }
  $('page').textContent=n?((page+1)+' / '+Math.ceil(n/amount)):'0 / 0'
  $('prev').disabled=page===0;$('next').disabled=(page+1)*amount>=n
}
for(const [k,v]of Object.entries(scopes)){
  const b=button($('tabs'),v+' '+model[k].length,()=>{scope=k;page=0;showRows()})
  b.dataset.tab=k
}
$('prev').onclick=()=>{if(page>0){page--;showRows();$('find').scrollIntoView()}}
$('next').onclick=()=>{page++;showRows();$('find').scrollIntoView()}
$('search').oninput=()=>{page=0;showRows()}
$('reset').onclick=()=>{focusPath(scope,'');$('search').focus({preventScroll:true})}
showRows()

// A manifest row is addressed by relative path. Equal digests in different directories are separate rows.
const byLength=new Map(),byName=new Map()
for(const q of allRows) {
  const s=norm(baseName(q.p))
  if(!byName.has(s))byName.set(s,[])
  byName.get(s).push(q)
  if(!byLength.has(q.b))byLength.set(q.b,[])
  byLength.get(q.b).push(q)
}
const sealRows=[model.seal,...model.archive]
const checkedNames=new Set(sealRows.map(q=>q.p))
const job={n:0,worker:null,ticket:null,href:'',busy:false,deadline:null}
const hide=(id,on)=>$(id).hidden=on
const mark=(text,tone='')=>{$('verdict').textContent=text;$('verdict').dataset.tone=tone}
function release() {
  clearTimeout(job.deadline)
  job.worker?.terminate();job.worker=null
  if(job.href)URL.revokeObjectURL(job.href)
  job.href='';job.busy=false;job.n++
  hide('cancel',true)
  for(const k of ['filepick','dirpick','onepick'])$(k).value=''
}
function clearRun() {
  release(); $('results').replaceChildren()
  job.ticket=null;hide('run',true);hide('report',true);hide('clear',true)
  $('progress').value=0;$('progressText').textContent='';mark('')
}
const verdicts={ok:'相符',missing:'未找到',conflict:'路径重复',size:'长度不符',sha:'摘要不符',unknown:'清单外',read:'读取失败',alias:'名称不同',wrong:'目标不符'}
function showResult(d) {
  const row=el('div',undefined,'result')
  row.dataset.status=d.status
  const status=el('strong',verdicts[d.status],d.status==='ok'?'ok':d.status==='alias'||d.status==='unknown'?'check':'bad')
  const a=el('div');a.append(el('b',d.name))
  if(d.hint)a.append(el('p',d.hint))
  if(d.digest)a.append(el('p','SHA-256 '+d.digest,'mono'))
  if(d.expected&&d.expected!==d.digest)a.append(el('p','预期 '+d.expected,'mono'))
  row.append(status,a)
  if(d.status==='ok')$('results').append(row)
  else $('results').prepend(row)
}
function finish(result,reason='') {
  const d=job.ticket
  if(!d)return
  const counts={}
  for(const r of d.records)counts[r.status]=(counts[r.status]||0)+1
  const pass=counts.ok||0,aliases=counts.alias||0
  const complete=d.records.length===d.targets
  const folder=d.mode==='archive'
  const ok=complete&&pass===d.targets&&result==='end'&&(!folder||d.targets===601)
  d.status=result==='end'?ok?'pass':'check':result
  d.finished=new Date().toISOString()
  d.counts=counts;d.reason=reason
  const old=Number($('progress').value)
  release()
  hide('report',false);hide('clear',false)
  let title,detail
  if(result==='cancelled'){
    title='已取消，尚未核完';detail='本次已核 '+d.records.length+' / '+d.targets+' 项。再选文件会重新核对。'
  } else if(result==='error') {
    title='核对未完成';detail=reason+' 可在归档目录运行下方只读命令。'
  } else if(folder) {
    title=ok?'完整归档通过 · 600 项和总表均相符':'归档未通过 · 请查下方明细'
    const inside=d.records.filter(r=>r.name!=='SHA256SUMS'&&r.status==='ok').length
    const seal=d.records.find(r=>r.name==='SHA256SUMS')
    detail='归档 '+inside+' / 600 项相符，总表'+(seal?verdicts[seal.status]:'未查')+'。未找到 '+(counts.missing||0)+' 项，其余异常 '+(d.targets-pass-(counts.missing||0))+' 项。另有 '+d.ignored+' 个未列文件未读取。'
  } else {
    title=ok?'所选文件通过':pass+aliases===d.targets&&aliases?'内容相符，请确认文件名':'有文件待核对'
    detail='相符 '+pass+' / '+d.targets+' 项。'+(aliases?'另有 '+aliases+' 项名称不同。':'')+'仅核对本次选择，没有核验整个目录。'
  }
  mark(title,ok?'ok':result==='cancelled'?'':'bad')
  $('progressText').textContent=detail
  $('progress').value=complete&&result==='end'?1:old
  $('results').scrollTop=0
}
function dossier(files,folder,target) {
  let ignored=0
  if(!folder)return {ignored,entries:files.map(file=>({name:norm(file.name),file,target}))}
  const paths=new Map()
  for(const f of files) {
    const pp=norm(f.webkitRelativePath||'').split('/')
    if(pp.length<2||pp.some(x=>x==='..'||x==='.'||!x))throw Error('无法读取安全的相对路径，请重新选中完整归档目录。')
    const p=pp.slice(1).join('/')
    if(!checkedNames.has(p)){ignored++;continue}
    if(!paths.has(p))paths.set(p,[])
    paths.get(p).push(f)
  }
  const entries=sealRows.map(q=>{
    const a=paths.get(q.p)||[]
    return {name:q.p,target:q,file:a.length===1?a[0]:null,issue:a.length===0?'missing':a.length!==1?'conflict':''}
  })
  return {entries,ignored}
}
function begin(raw,folder=false,target=null) {
  const files=Array.from(raw)
  if(!files.length)return
  if(job.busy){note('正在核对。请先取消或等待本次结束。');return}
  clearRun();hide('run',false);$('verify').scrollIntoView({block:'start'})
  const ticket=job.ticket={product:'SOL 1000',schema:1,archiveSHA256:model.seal.h,mode:folder?'archive':target?'specified':'files',started:new Date().toISOString(),targets:0,ignored:0,status:'running',records:[]}
  const token=job.n
  let plan
  try{plan=dossier(files,folder,target)}catch(e){return finish('error',e.message)}
  const entries=plan.entries
  ticket.ignored=plan.ignored;ticket.targets=entries.length
  const total=entries.reduce((a,e)=>a+(e.file?.size||0),0)
  let k=0,accounted=0,serial=0,inFlight=null
  job.busy=true;hide('cancel',false)
  try{
    job.href=URL.createObjectURL(new Blob([workerBody],{type:'text/javascript'}))
    job.worker=new Worker(job.href)
  }catch{return finish('error','此浏览器未能启动校验器。')}
  const worker=job.worker
  const eventProgress=(part=0)=>{
    const f=inFlight
    const x=total?Math.min(1,(accounted+part)/total):k/entries.length
    $('progress').value=x
    $('progressText').textContent=(100*x).toFixed(1)+'% · '+size(Math.min(accounted+part,total))+' / '+size(total)+(f?'　'+f.name:'')
  }
  const record=(status,hint='',value='')=>{
    const {name,file,target:q}=inFlight
    const d={name,status,hint,bytes:file?.size??null,digest:value}
    if(q){d.path=q.p;d.expected=q.h;d.expectedBytes=q.b}
    ticket.records.push(d)
    showResult(d)
    accounted+=file?.size||0
    inFlight=null;k++
  }
  function advance(){
    if(token!==job.n||!job.busy)return
    while(k<entries.length) {
      const row=inFlight=entries[k]
      const {file:f,name,target:q}=row
      if(row.issue){record(row.issue);continue}
      if(q&&f.size!==q.b){record('size',exact(f.size)+'，目标 '+q.p+' 应为 '+exact(q.b));continue}
      const expected=byName.get(name)||[]
      if(!q&&!byLength.has(f.size)) {
        if(expected.length)record('size',exact(f.size)+'，名称对应 '+[...new Set(expected.map(x=>exact(x.b)))].join(' 或 '))
        else record('unknown','此长度未收录，没有读取内容。')
        continue
      }
      mark('核对中 · '+(k+1)+' / '+entries.length)
      eventProgress()
      serial++
      worker.postMessage({id:serial,file:f})
      arm()
      return
    }
    finish('end')
  }
  function arm(){
    clearTimeout(job.deadline)
    job.deadline=setTimeout(()=>{if(token===job.n)finish('error','读取长时间没有响应。')},90000)
  }
  worker.onerror=e=>{e.preventDefault();if(token===job.n)finish('error','校验器执行失败。')}
  worker.onmessageerror=()=>{if(token===job.n)finish('error','校验器消息无法解析。')}
  worker.onmessage=({data:m})=>{
    if(token!==job.n||!job.busy||!inFlight||m.id!==serial)return
    const {name,target:q,file:f}=inFlight
    if(m.error){record('read',m.error);return finish('error',m.error)}
    if(m.total!==f.size||!Number.isSafeInteger(m.loaded)||m.loaded<0||m.loaded>f.size)return finish('error','进度与文件长度不符。')
    arm();eventProgress(m.loaded)
    if(!m.sha256)return
    if(m.loaded!==f.size||!/^[a-f0-9]{64}$/.test(m.sha256))return finish('error','校验器未完整读取文件。')
    const hash=m.sha256
    if(q){
      if(q.h!==hash)record('sha','与指定的 '+q.p+' 不符。',hash)
      else if(!folder&&baseName(q.p)!==name)record('alias','内容与 '+q.p+' 一致。',hash)
      else record('ok',folder?'':q.p,hash)
    } else {
      const expected=byName.get(name)||[]
      const matched=(byLength.get(f.size)||[]).filter(s=>s.h===hash)
      const named=matched.filter(s=>baseName(s.p)===name)
      const paths=xs=>[...new Set(xs.map(s=>{
        if(s.p==='SHA256SUMS')return s.g==='seal'?'600 行归档总表':'67 行运输辅助表'
        return s.p
      }))].join('、')
      if(named.length) {
        const hint=paths(named)
        const history=named.some(s=>s.g==='old')
        record('ok',history?'历史 R1，仅供对照。':hint+(hint.includes('、')?'。同内容有多个位置，未核目录。':''),hash)
      } else if(expected.length) {
        record(expected.some(s=>s.b===f.size)?'sha':'size','与同名记录不符。'+(matched.length?'实际内容对应 '+paths(matched)+'。':''),hash)
      } else if(matched.length)record('alias','内容与 '+paths(matched)+' 一致。',hash)
      else record('unknown','未匹配到已知内容。',hash)
    }
    advance()
  }
  advance()
}
for(const [b,input]of [['choose','filepick'],['directory','dirpick']]){
  $(b).onclick=()=>{
    if(job.busy){note('请先完成或取消这次核对。');return}
    if(b==='directory'&&!('webkitdirectory'in $(input))){$('verify').nextElementSibling.open=true;note('请改用下方的只读核验命令。',true);return}
    $(input).click()
  }
}
$('filepick').onchange=e=>begin(e.target.files)
$('dirpick').onchange=e=>begin(e.target.files,true)
$('onepick').onchange=e=>{if(selected)begin(e.target.files,false,selected);selected=null}
$('cancel').onclick=()=>{if(job.busy)finish('cancelled')}
$('clear').onclick=clearRun
$('report').onclick=()=>{
  if(!job.ticket||job.busy)return
  const href=URL.createObjectURL(new Blob([JSON.stringify(job.ticket,null,2)+'\n'],{type:'application/json'}))
  const a=el('a');a.href=href;a.download='SOL1000-收件-'+job.ticket.status+'.json'
  document.body.append(a);a.click();a.remove()
  setTimeout(()=>URL.revokeObjectURL(href),30000)
}
for(const type of ['dragover','drop'])window.addEventListener(type,e=>{if(e.dataTransfer?.types.includes('Files'))e.preventDefault()})
for(const type of ['dragenter','dragover'])$('verify').addEventListener(type,e=>{e.preventDefault();$('verify').classList.add('dragging')})
$('verify').ondragleave=e=>{if(!$('verify').contains(e.relatedTarget))$('verify').classList.remove('dragging')}
$('verify').ondrop=e=>{
  e.preventDefault();$('verify').classList.remove('dragging')
  if([...e.dataTransfer.items].some(x=>x.webkitGetAsEntry?.()?.isDirectory))return note('目录请用“核对整个归档”选择。',true)
  begin(e.dataTransfer.files)
}
window.addEventListener('pagehide',()=>{if(job.busy)finish('cancelled');else release()})
