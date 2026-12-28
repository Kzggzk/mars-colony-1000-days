// node test-decision.mjs --project /repo --dir /decision [--demo /path/赤昼-离线演示器.html]
// All browser contexts are offline. Generated temporary files stay below --dir.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {parseArgs} from 'node:util';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {readFileSync,writeFileSync,existsSync,mkdtempSync,rmSync,copyFileSync} from 'node:fs';
import {resolve,dirname,join} from 'node:path';
import {spawnSync} from 'node:child_process';
const {values:opts}=parseArgs({options:{
 project:{type:'string'},dir:{type:'string'},demo:{type:'string'},python:{type:'string'},pictures:{type:'boolean'}
}});
const here=dirname(fileURLToPath(import.meta.url));
const project=resolve(opts.project??'.'),dir=resolve(opts.dir??here);
assert.ok(dir!==project&&!dir.startsWith(project+'/'),'Put outputs outside the project');
const read=f=>readFileSync(f);
const sha=x=>createHash('sha256').update(x).digest('hex');
const proof=JSON.parse(read(join(dir,'decision-proof.json'))),file=join(dir,proof.html);
const html=read(file),url=pathToFileURL(file).href;
assert.equal(sha(html),proof.sha256);
assert.equal(sha(read(join(here,'build-decision.py'))),proof.scriptSha256);
for(const [name,hash]of Object.entries(proof.inputSha256)){
 if(name==='说明.md')continue;
 assert.equal(sha(read(join(name==='verify-decision.py'?here:project,name))),hash,name);
}
const original=JSON.parse(read(join(project,'data/state.json')));
const require=createRequire(join(project,'package.json'));
const {chromium}=require('playwright-core');
const exe=[process.env.CHROME_PATH,process.env.CHROME,chromium.executablePath(),
 '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome',
 '/usr/bin/chromium','/usr/bin/chromium-browser','C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p=>p&&existsSync(p));
assert.ok(exe,'Set CHROME_PATH to Chromium');
const temp=mkdtempSync(join(dir,'.offline-test-'));
const qa={schema:'decision-offline-qa-v1',htmlSha256:proof.sha256,htmlBytes:html.length,
 testSha256:sha(read(fileURLToPath(import.meta.url))),proofSha256:sha(read(join(dir,'decision-proof.json'))),
 browser:null,offline:true,transport:'file:',unexpectedNetwork:[],uncaught:[],captures:{},pdf:[],viewportChecks:[],
 routes:[],saved:[],copies:[],faults:[],engineCrossCheck:proof.engineCrossCheck,referenceRows:proof.checkedAgainstGuideRows};
const demo=opts.demo?resolve(opts.demo):null;
const close=(a,b,lim=1e-8)=>assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=lim,a+' != '+b);
const H=1000,ES=165000000,WS=100000;
const tested=[];
let browser;
function observe(p){
 p.setDefaultTimeout(9500);
 p.on('request',r=>{if(!/^(file|blob|data):/.test(r.url()))qa.unexpectedNetwork.push(r.url().split(':')[0])});
 p.on('pageerror',e=>qa.uncaught.push(String(e.message).slice(0,170)));
 p.on('console',e=>{if(e.type()==='error')qa.uncaught.push(e.text().slice(0,140))});
}
async function waitReady(p){
 await p.waitForFunction(()=>!!document.documentElement.dataset.ready);
 const status=await p.evaluate(()=>[document.documentElement.dataset.ready,document.querySelector('#init').textContent.slice(0,120)]);
 assert.equal(status[0],'true',status[1]);
}
const paint=async p=>p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
async function capture(p,name){
 await paint(p);
 const raw=await p.screenshot({path:join(opts.pictures?dir:temp,name+'.png')});
 qa.captures[name]={sha256:sha(raw),width:raw.readUInt32BE(16),height:raw.readUInt32BE(20)};
}
async function download(p,selector,path){
 await p.locator(selector).waitFor({state:'visible'});
 await p.waitForTimeout(180);
 const [d]=await Promise.all([p.waitForEvent('download',{timeout:13000}),p.locator(selector).click()]);
 assert.equal(await d.failure(),null);await d.saveAs(path);
 return d.suggestedFilename();
}
async function current(p){
 return p.evaluate(()=>({kind:trial.kind,value:trial.value,sol:state.sol,first:trial.first,
  close:trial.close,through:trial.through,lowSol:trial.lowSol,refill:trial.refill,span:state.span,net:trial.net,
  selectedStock:here()?.close??null,selectedBaseline:actual().close,claim:textSummary(),hash:location.hash,
  link:$('go').getAttribute('href'),status:$('status').textContent,draw:range&&[range.lo,range.hi]}));
}
async function checkRoute(p,k,v,s){
 const a=await current(p);
 assert.deepEqual([a.kind,a.value,a.sol],[k,v,s]);
 assert.equal(a.link,'赤昼-离线演示器.html#sol='+s+'&tab=life');
 assert.equal(a.status,a.first?'出现欠供':'千日满供');
 assert.ok(a.draw[0]<=s&&s<=a.draw[1]);
 close(a.selectedBaseline,original.days[s-1].ledger[k==='W'?'water':k==='E13'?'energy':'food'].close);
 const params=new URLSearchParams(a.hash.slice(1));
 assert.equal(+params.get('sol'),s);assert.equal(params.size,3);
 assert.equal(a.claim.includes('/Users/'),false);
 qa.routes.push([k,v,s,a.first]);
 return a;
}
async function setHash(p,hash){
 await p.evaluate(key=>{if(location.hash==='#'+key)route();else location.hash=key;},hash);
 await paint(p);
}
async function selected(p,kind,x,day,span='focus'){
 const value=kind==='W'?x/1000:x;
 await setHash(p,kind+'='+value+'&sol='+day+'&span='+span);
 return checkRoute(p,kind,x,day);
}
// Independent all-input comparison. For electricity replay the original load row,
// for water recompute make-up in 10^-5 kg units and for food use interval minima.
async function sweep(p){
 const result={power:{},water:{},food:{},foodLots:[]};
 const all=original.days,old=all.map(d=>d.ledger.food.close),last=old[999];
 const testPower=await p.evaluate(()=>{
   const r=[];
   for(let v=632;v<=1000;v++){
    const t=model('E13',v);r.push([t.first,t.through,t.cum,t.low,t.lowSol,t.refill,t.close]);
   }
   return r;
 });
 let safe=0;
 for(let ret=632;ret<=1000;ret++){
  let b=Math.round(all[629].ledger.energy.close*ES),gap=0,when=null,m=Infinity,minSol=null,back=null;
  for(let i=630;i<1000;i++){
   const d=all[i],eg=d.ledger.energy;
   const unit=Math.round((40*88775.244/3600*.86+114.4*(1-d.dust))*ES);
   const on=d.active.filter(k=>k[0]==='P').length-(d.sol<ret?3:0);
   const remainder=b+unit*on-Math.round(eg.demand*ES);
   if(remainder<0){gap=-remainder/ES;when=d.sol;b=0;}
   else b=Math.min(remainder,eg.cap*ES);
   if(b<m){m=b;minSol=d.sol}
   if(when)break;
   if(!back&&d.sol>=ret&&b===eg.cap*ES)back=d.sol;
  }
  const [first,n,total,least,w,full,closing]=testPower[ret-632];
  assert.deepEqual([first,n,w,full],[when,when??1000,minSol,back]);close(total,gap);close(least,m/ES);close(closing,b/ES);
  if(first===null)safe++;
 }
 assert.equal(safe,13);
 result.power={inputs:369,pass:safe,fail:369-safe,latest:644,checked:['first','through','shortfall','minimum','minimumSol','firstFull','closing']};
 // Run 100,000 distinct rates, including both immediate decimal neighbours.
 const schedule=all.map(d=>[20*d.population,150000*d.active.filter(q=>q[0]==='G').length,
                             d.ledger.water.cap*WS,d.waterCapacity*WS]);
 let wet=0;
 for(let start=0;start<WS;start+=2500){
  const measured=await p.evaluate(start=>{
   const out=[];
   for(let v=start;v<start+2500;v++){
    const t=model('W',v);
    out.push([t.first,t.through,t.cum,Math.round(t.net*100000),Math.round(t.close*100000),t.missDays]);
   }
   return out;
  },start);
  for(let j=0;j<measured.length;j++){
   const rate=start+j,lost=WS-rate;
   let stock=450*WS,miss=0,crop=0,first=null,days=0;
   for(let f=0;f<schedule.length;f++){
    const [people,plants,cap,limit]=schedule[f];
    const available=stock+limit;
    const margin=available-plants-people*lost;
    if(margin<0){miss-=margin;crop+=Math.max(0,plants-available);stock=0;first??=f+1;days++}
    else stock=Math.min(margin,cap);
   }
   const q=measured[j];
   assert.deepEqual([q[0],q[1],q[3],q[4],q[5]],[first,1000,miss,stock,days]);
   close(q[2],crop/WS+(miss-crop)/lost);
   if(first===null)wet++;
  }
 }
 assert.equal(wet,8987);
 result.water={inputs:100000,minPercent:0,maxPercent:99.999,stepPoints:.001,pass:wet,fail:WS-wet,
  checked:['first','through','grossShortfall','netMakeupGap','closing','daysShort']};
 let meals=0,count=0;
 for(const e of original.events.filter(q=>q.kind==='supply')){
  const suffix=old.slice(e.start-1),floor=Math.min(...suffix);
  const measured=await p.evaluate(({id,kg})=>{
   const a=[];
   for(let x=0;x<=kg;x++){let r=model(id,x);a.push([r.first,r.cum,r.close,r.through])}
   return a;
  },{id:e.id,kg:e.food});
  let ok=0;
  for(let x=0;x<=e.food;x++){
   const subtract=e.food-x;
   const d=suffix.findIndex(n=>n<subtract),gap=Math.max(0,subtract-floor);
   const row=measured[x];
   assert.equal(row[0],d<0?null:d+e.start);assert.equal(row[3],1000);close(row[1],gap);close(row[2],last-subtract+gap);
   if(d<0)ok++;
  }
  const threshold=e.food-ok+1;
  assert.equal(threshold,proof.batches[e.id].floor);
  result.foodLots.push({id:e.id,minKg:threshold,inputs:measured.length,pass:ok,fail:measured.length-ok});
  count+=measured.length;meals+=ok;
 }
 assert.equal(count,35810);
 result.food={inputs:count,pass:meals,fail:count-meals,checked:['first','through','cumulativeUnserved','closing']};
 result.total=369+WS+count;
 assert.equal(result.total,136179);
 return result;
}


async function controls(p){
 const el=s=>p.locator(s),click=s=>el(s).click();
 const type=async(s,x)=>{await el(s).fill(String(x));await el(s).press('Enter')};
 let a=await checkRoute(p,'E13',644,643);
 assert.equal(a.refill,648);close(a.selectedStock,69.6235244);
 await capture(p,'desktop');
 await click('#reverse');a=await checkRoute(p,'E13',645,644);
 assert.equal(a.first,644);assert.equal(a.through,644);
 await capture(p,'first-gap');
 await click('#next');a=await checkRoute(p,'E13',645,645);
 assert.equal(a.selectedStock,null);
 assert.equal(await el('#entries td:nth-child(3)').first().textContent(),'—');
 await click('#previous');await click('#minus');await checkRoute(p,'E13',644,643);
 await click('#plus');await checkRoute(p,'E13',645,644);
 await type('#param',632);await checkRoute(p,'E13',632,631);
 await type('#param',1000);await checkRoute(p,'E13',1000,644);
 assert.equal(await el('#param').inputValue(),'1000');
 for(const value of ['631','1001','1e3','-1','6.8','']){
  await type('#param',value);assert.ok(await el('#inputError').isVisible());
  assert.equal((await current(p)).value,1000);qa.faults.push('输入拦截 E13 '+(value||'空白'));
 }
 await click('#presets [data-value="644"]');await click('#expand');
 assert.equal(await el('#slider').getAttribute('min'),'632');assert.equal(await el('#slider').getAttribute('max'),'1000');
 await el('#slider').focus();await el('#slider').press('End');assert.equal((await current(p)).value,1000);
 await el('#slider').press('Home');assert.equal((await current(p)).value,632);
 await el('#slider').press('ArrowRight');assert.equal((await current(p)).value,633);
 await click('#presets [data-value="644"]');await click('#find');assert.equal(await p.evaluate(()=>document.activeElement.id),'probe');
 await type('#probe',637);await checkRoute(p,'E13',644,637);
 await type('#probe','0001');await checkRoute(p,'E13',644,1);
 await type('#probe','1001');assert.ok(await el('#findError').isVisible());assert.equal((await current(p)).sol,1);
 await type('#probe',643);await click('#all');
 assert.deepEqual((await current(p)).draw,[1,1000]);
 await click('#focus');
 const pt=await p.evaluate(()=>{const r=$('chart').getBoundingClientRect();return [r.x+range.left+(640-range.lo)*(range.right-range.left)/(range.hi-range.lo),r.top+r.height/2]});
 await p.mouse.click(...pt);await checkRoute(p,'E13',644,640);
 await el('#chart').press('ArrowRight');assert.equal((await current(p)).sol,641);
 await el('#chart').press('ArrowUp');assert.equal((await current(p)).sol,651);
 await el('#chart').press('End');assert.equal((await current(p)).sol,1000);
 await el('#chart').press('Home');assert.equal((await current(p)).sol,1);
 await click('[data-mode=water]');a=await checkRoute(p,'W',91013,1000);
 close(a.close,5.7248);assert.equal(a.first,null);
 await click('#reverse');a=await checkRoute(p,'W',91012,1000);close(a.net,2.2848);
 await click('#plus');await checkRoute(p,'W',91013,1000);
 await type('#param','90');a=await checkRoute(p,'W',90000,498);close(a.net,10653.5);
 for(const v of ['-1','100','91.0123','90%']){
  await type('#param',v);assert.ok(await el('#inputError').isVisible());assert.equal((await current(p)).value,90000);
  qa.faults.push('输入拦截 W '+v);
 }
 await click('[data-mode=food]');a=await checkRoute(p,'E16',476,966);assert.equal(a.first,null);
 await click('#reverse');a=await checkRoute(p,'E16',475,966);close(a.close,747.4103828);
 await type('#param','0');a=await checkRoute(p,'E16',0,958);assert.equal(a.first,958);
 await type('#probe','967');a=await checkRoute(p,'E16',0,967);assert.ok(a.selectedStock>0);
 await capture(p,'food-after-gap');
 for(const [key,b]of Object.entries(proof.batches)){
  await el('#batch').selectOption(key);
  const c=await current(p);
  assert.equal(c.kind,key);assert.equal(c.value,b.floor);assert.equal(c.first,null);
  await click('#reverse');
  assert.equal((await current(p)).first,b.floor?b.binding:null);
 }
 await el('#batch').selectOption('E18');await type('#param','3001');assert.ok(await el('#inputError').isVisible());
 qa.faults.push('输入拦截 E18 超原运量');
 await click('[data-mode=power]');await checkRoute(p,'E13',644,643);
 for(const key of ['W=90&E16=7','E13=640&sol=1001','E13=644&E13=645','W=1e3','E01=0','__proto__=3','E16=20&rate=1','E18=%3Csvg%3E']){
  await setHash(p,key);await checkRoute(p,'E13',644,643);qa.faults.push('无效入口 '+key);
 }
 await setHash(p,'E18');await checkRoute(p,'E18',0,1000);
 await setHash(p,'E08');assert.equal((await current(p)).kind,'E08');
}
async function layouts(p){
 for(const [width,height] of [[320,740],[360,760],[375,812],[390,844],[420,890],[430,932],[480,850],[640,850],
     [651,870],[740,950],[800,930],[810,910],[900,930],[1024,820],[1360,930],[1920,1080]]){
  await p.setViewportSize({width,height});await paint(p);
  const cases=await p.evaluate(async()=>{
   const samples=[];
   for(const [k,v,s]of [['E13',644,643],['E13',645,710],['E13',1000,644],['W',99999,1000],['W',0,1],['W',91012,1000],
       ['E16',475,966],['E16',6100,980],['E18',0,1000]]){
    state.exact=k!=='E13';redraw(k,v,s);
    await new Promise(resolve=>requestAnimationFrame(resolve));
    const overflow=Array.from(document.querySelectorAll('.console *,.daybody *,header *,footer *'))
      .filter(el=>el.clientWidth>0&&el.scrollWidth>el.clientWidth+3&&el.tagName.toLowerCase()!=='svg')
      .map(el=>[el.id||el.tagName,el.scrollWidth-el.clientWidth]).slice(0,7);
    const rect=q=>$(q).getBoundingClientRect();
    const rchart=rect('chart'),right=rchart.right;
    for(const el of document.querySelectorAll('#chart text')){
     const q=el.getBoundingClientRect();
     if(q.left<rchart.left-0.8||q.right>rchart.right+0.8||q.top<rchart.top-0.8||q.bottom>rchart.bottom+0.8)
      overflow.push(['svg-text',el.textContent]);
    }
    const r=rect('param'),m=rect('minus'),a=rect('plus'),d=rect('decision');
    const largeText=d.width>0&&r.left>=m.right-1&&r.right<=a.left+1;
    samples.push({k,v,overflow,width:document.body.scrollWidth,html:document.documentElement.scrollWidth,largeText,right});
   }
   state.exact=false;return samples;
  });
  for(const c of cases){
   assert.ok(c.largeText&&c.width<=width+1&&c.html<=width+1&&c.right<=width,JSON.stringify({width,c}));
   assert.equal(c.overflow.length,0,JSON.stringify({width,c}));
  }
  qa.viewportChecks.push({width,height,scenarios:cases.length,overflow:0});
  if(width===390||width===740||width===1024){
   await selected(p,'E13',644,643);await p.evaluate(()=>scrollTo(0,0));await capture(p,'layout-'+width);
  }
 }
 await p.setViewportSize({width:1360,height:930});
 await p.emulateMedia({media:'print'});
 for(const [kind,v,s]of [['E13',644,643],['E13',645,700],['W',91012,1000],['E16',475,966],['E18',0,1000]]){
  await selected(p,kind,v,s);
  const raw=await p.pdf({format:'A4',preferCSSPageSize:true,printBackground:true});
  const count=Array.from(raw.toString('latin1').matchAll(/\/Type\s*\/Page\b/g)).length;
  assert.ok(raw.length>15000);assert.equal(count,1,'A4 page count '+kind);
  qa.pdf.push({kind,v,s,pages:count,bytes:raw.length,sha256:sha(raw)});
 }
 await p.emulateMedia({media:'screen'});await paint(p);
}
async function downloads(p,context){
 const variants=[['E13',644,643],['E13',645,644],['E13',632,631],['E13',1000,1000],
  ['W',0,2],['W',82750,204],['W',88750,335],['W',90000,498],['W',91012,1000],['W',91013,1000],
  ['W',99999,932],['E02',0,157],['E16',476,966],['E16',475,966],['E16',0,1000],['E18',0,1000]];
 for(const [k,v,s]of variants){
  const a=await selected(p,k,v,s,k==='E16'?'all':'focus');
  const name=k+'-'+v;
  console.log('Bundle',name,s);
  const zip=join(temp,name+'.zip'),table=join(temp,name+'.tsv');
  await download(p,'#bundle',zip);
  await p.waitForFunction(()=>!document.querySelector('#bundle').disabled);
  await download(p,'#tsv',table);
  tested.push({k,v,sol:s,first:a.first,through:a.through,zipSha256:sha(read(zip)),tableSha256:sha(read(table))});
  if(v===644||v===91012||v===475){
   const clone=join(temp,name+'.html');
   await download(p,'#save',clone);
   const file=read(clone);
   assert.equal(file.toString().includes('/Users/'),false);
   const child=await context.newPage();observe(child);
   await child.goto(pathToFileURL(clone).href);await waitReady(child);
   const card=await current(child);
   assert.deepEqual(card,a,'Saved page differs');
   qa.saved.push({name,bytes:file.length,sha256:sha(file),anchor:card.hash});
   await child.close();
   await p.locator('#copy').click();
   const copy=await p.evaluate(()=>window.clipResult);
   assert.equal(copy,a.claim);
   assert.ok(copy.includes('原始日账 SHA-256')&&copy.includes('其他条件沿用原版'));
   qa.copies.push({name,bytes:Buffer.byteLength(copy),sha256:sha(copy)});
  }
 }
 await p.evaluate(()=>{window.showManual=true});
 await p.locator('#copy').click();
 assert.ok(await p.locator('dialog').isVisible());
 assert.equal(await p.locator('#copyText').inputValue(),(await current(p)).claim);
 await p.locator('#close').click();await p.evaluate(()=>{window.showManual=false});
 qa.clipboard='使用隔离页面的 Clipboard API 测试替身，核复制内容及权限被拒时的手动复制框。没有写入系统剪贴板。';
}
// Test the actual offline sister file using a temporary private copy.
async function linkDemo(ctx){
 if(!demo){qa.sibling={tested:false};return}
 const sibling=join(temp,'赤昼-离线演示器.html');
 copyFileSync(demo,sibling);
 const clone=await ctx.newPage();observe(clone);
 await clone.goto(pathToFileURL(join(temp,'E13-644.html')).href);await waitReady(clone);
 const [tab]=await Promise.all([ctx.waitForEvent('page',{timeout:20000}),clone.locator('#go').click()]);
 observe(tab);await tab.waitForFunction(()=>window.sol1000?.ready,null,{timeout:90000});
 const hits=[];
 for(const [k,v,s]of [['E13',644,643],['W',91012,1000],['E16',475,966]]){
  const a=await selected(clone,k,v,s);
  const target=new URL(a.link,clone.url()).href;
  assert.ok(target.startsWith(pathToFileURL(sibling).href+'#sol='));
  if(tab.url()!==target)await tab.goto(target);
  await tab.waitForFunction(day=>window.sol1000.ui.day.sol===day,s,{timeout:45000});
  const q=await tab.evaluate(()=>({s:sol1000.ui.day.sol,base:sol1000.state.recovery,tab:sol1000.ui.tab,
     closes:Object.values(sol1000.ui.day.ledger).map(a=>a.close),hash:location.hash}));
  assert.equal(q.base,.93);assert.equal(q.tab,'life');assert.equal(q.hash,'#sol='+s+'&tab=life');
  assert.deepEqual(q.closes,Object.values(original.days[s-1].ledger).map(v=>v.close));
  hits.push(q);
 }
 qa.sibling={tested:true,sha256:sha(read(sibling)),hits};await tab.close();await clone.close();
}

async function touchTest(browser){
 const context=await browser.newContext({hasTouch:true,isMobile:true,offline:true,viewport:{width:390,height:844},
              deviceScaleFactor:2,serviceWorkers:'block'});
 const p=await context.newPage();observe(p);
 await p.goto(url);await waitReady(p);
 assert.equal((await current(p)).sol,643);
 await p.locator('#plus').tap();assert.equal((await current(p)).first,644);
 await p.locator('#minus').tap();
 await p.locator('#chart').scrollIntoViewIfNeeded();
 const [x,y]=await p.evaluate(()=>{const c=$('chart').getBoundingClientRect();
   return [c.left+range.left+(638-range.lo)*(range.right-range.left)/(range.hi-range.lo),c.top+c.height*.65]});
 await p.touchscreen.tap(x,y);
 await checkRoute(p,'E13',644,638);
 await p.locator('#next').tap();assert.equal((await current(p)).sol,639);
 await p.locator('[data-mode=water]').tap();await checkRoute(p,'W',91013,1000);
 await p.locator('#reverse').tap();await checkRoute(p,'W',91012,1000);
 await p.locator('[data-mode=food]').tap();await checkRoute(p,'E16',476,966);
 await p.evaluate(()=>window.scrollTo(0,0));await capture(p,'touch');
 qa.touch={width:390,height:844,dpr:2,actions:['plus','minus','curve','next','water','water-fault','food']};
 await context.close();
}


function checkPacks(){
 const python=String.raw`
import sys,runpy,json,zipfile,copy,csv,io
from pathlib import Path
v=runpy.run_path(sys.argv[1])
folder=Path(sys.argv[2])
data={};neg=[]
for f in sorted(folder.glob('*.zip')):
    raw=v['contents'](f)
    with zipfile.ZipFile(f) as z:assert z.testzip()is None
    assert raw['daily.tsv']==f.with_suffix('.tsv').read_bytes()
    assert raw['verify-decision.py']==Path(sys.argv[1]).read_bytes()
    data[f.stem]=v['verify'](raw)
def changes(label,which='E13-645',name=None,fix=False,modify=None,slot=None):
    z=v['contents'](folder/(which+'.zip'))
    doc=json.loads(z['decision.json'])
    if name:
        z[name]+=b' '
        if fix:doc['sha256'][name]=v['digest'](z[name])
    if modify:modify(doc)
    if slot:
        t,col,val=slot
        table=list(csv.reader(io.StringIO(z['daily.tsv'].decode('utf-8-sig')),delimiter='\t'))
        table[t][table[0].index(col)]=val
        out=io.StringIO()
        csv.writer(out,delimiter='\t',lineterminator='\r\n').writerows(table)
        z['daily.tsv']=out.getvalue().encode('utf-8-sig')
        doc['sha256']['daily.tsv']=v['digest'](z['daily.tsv'])
    z['decision.json']=json.dumps(doc,ensure_ascii=False).encode('utf8')
    try:v['verify'](z)
    except Exception as e:neg.append(dict(cause=label,detected=str(e)[:100]))
    else:raise AssertionError('Undetected tamper '+label)
changes('原始账改字节',name='data/ledger.csv')
changes('改日历并改文件哈希',name='data/events.csv',fix=True)
changes('改原状态并改文件哈希',name='data/state.json',fix=True)
changes('日报没有重签',name='daily.tsv')
changes('改变核验器',name='verify-decision.py')
changes('伪装达标',modify=lambda q:q.update(passed=True))
changes('隐藏首次欠供',modify=lambda q:q.update(first=None))
changes('改变截止日',modify=lambda q:q.update(through=1000))
changes('多条件入口',modify=lambda q:q.update(anchor='E13=645&W=90&sol=644&span=focus'))
changes('参数越界',modify=lambda q:q.update(value=631))
changes('把未算误记为零',slot=(645,'试验日末','0'))
changes('把缺电当日制氧记为成功',slot=(644,'试验氧气生产_kg','61'))
changes('篡改供电差额',slot=(644,'日末差额','0'))
changes('零短缺改为极小正数',which='E13-644',slot=(643,'当日未供','0.000000000001'))
changes('漏记回收率的净缺口',which='W-91012',slot=(1000,'净补水缺口_kg','0'))
changes('混淆毛缺与净缺',which='W-90000',slot=(498,'试验水未供_kg','1'))
changes('新粮抵销旧缺',which='E16-0',slot=(967,'累计未供','0'))
changes('改干粮到货日',which='E16-475',slot=(872,'试验干粮送达_kg','6100'))
print(json.dumps(dict(data=data,corruptions=neg),ensure_ascii=False))
`;
 const run=spawnSync(opts.python||'python3',['-IB','-c',python,join(here,'verify-decision.py'),temp],
        {encoding:'utf8',timeout:150000,maxBuffer:1<<20});
 assert.equal(run.status,0,run.stderr);
 const x=JSON.parse(run.stdout);
 assert.equal(Object.keys(x.data).length,tested.length);assert.equal(x.corruptions.length,18);
 for(const row of tested){
  const proof=x.data[row.k+'-'+row.v];
  assert.ok(proof);
  assert.deepEqual([proof.kind,proof.value,proof.first,proof.through],[row.k,row.v,row.first,row.through]);
  assert.equal(proof.tsvCells,59000);assert.equal(proof.passed,row.first===null);
  row.independent=proof;
 }
 qa.zipTests=tested;qa.fileTamper=x.corruptions;
}
async function integrity(ctx){
 const file1=join(temp,'damaged-input.html');
 const source=html.toString();
 const changed=source.replace('"schema":"chizhou-decision-1"','"schema":"chizhou-decision-X"');
 assert.notEqual(sha(changed),sha(source));
 writeFileSync(file1,changed);
 const p=await ctx.newPage();observe(p);
 await p.goto(pathToFileURL(file1).href);await p.waitForFunction(()=>document.documentElement.dataset.ready==='error');
 assert.equal(await p.locator('#lab').isVisible(),false);
 assert.ok((await p.locator('#init').textContent()).includes('指纹'));
 qa.faults.push('原始输入载荷损坏，浏览器不显示结论');
 await p.close();
}
try{
 browser=await chromium.launch({headless:true,executablePath:exe,args:['--disable-background-networking','--use-angle=swiftshader','--enable-unsafe-swiftshader'],
  env:{...process.env,TMPDIR:temp}});
 qa.browser=browser.version();
 const ctx=await browser.newContext({offline:true,acceptDownloads:true,viewport:{width:1360,height:930},
      serviceWorkers:'block',deviceScaleFactor:1});
 await ctx.addInitScript(()=>{
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:{async writeText(text){
    if(window.showManual)throw new Error('Clipboard denied');
    window.clipResult=text;
  }}});
 });
 const p=await ctx.newPage();observe(p);
 await p.goto(url);await waitReady(p);
 assert.equal(await p.evaluate(()=>navigator.onLine),false);
 await controls(p);
 console.log('Browser controls passed.');
 await layouts(p);
 console.log('Layout checks passed.');
 await downloads(p,ctx);
 console.log('Download checks passed.');
 await integrity(ctx);
 await touchTest(browser);
 console.log('Touch checks passed.');
 await linkDemo(ctx);
 console.log('Baseline-only companion checked:',qa.sibling.tested);
 qa.sweep=await sweep(p);
 console.log('Exhaustive UI sweep passed:',qa.sweep.total);
 await ctx.close();
 checkPacks();
 assert.deepEqual(qa.unexpectedNetwork,[]);assert.deepEqual(qa.uncaught,[]);
 assert.equal(sha(read(file)),proof.sha256);
 qa.accepted=true;
 writeFileSync(join(dir,'decision-qa.json'),JSON.stringify(qa,null,2)+'\n');
 console.log('Checked',qa.zipTests.length,'independent data bundles and',qa.fileTamper.length,'corruptions.');
}finally{
 if(browser)await browser.close();
 rmSync(temp,{recursive:true,force:true});
}
