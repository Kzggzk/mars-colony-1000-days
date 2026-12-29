// Run in an empty evidence directory. Inputs are a new extraction and a local Chrome.
// Use only real clicks/taps. DOM, video counters, location and file references are read-only.
const {chromium}=require('playwright-core');
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url'),crypto=require('node:crypto');
const base=path.resolve(process.argv[2]||'SOL1000'), phone=process.argv[3]==='phone';
const portal=path.join(base,'index.html'),sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const width=phone?390:1440,height=phone?844:960,tag=phone?'phone':'desktop',f=phone?2750:2252,day=phone?872:636,tc=phone?'01:54:14':'01:33:20';
const log={viewport:[width,height],touchEmulation:phone,offline:true,portalSHA256:sha(portal),actions:[],httpRequests:0,errors:[],evidence:[],verifications:[]};
const check=(name,ok)=>{log.verifications.push({name,ok:!!ok});if(!ok)console.log('Check failed:',name)};
async function main(){
 const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});
 const c=await b.newContext({offline:true,viewport:{width,height},isMobile:phone,hasTouch:phone,acceptDownloads:false});
 log.chromeMajor=b.version().split('.')[0];c.setDefaultTimeout(13000);
 c.on('request',r=>{if(/^https?:/i.test(r.url()))log.httpRequests++});
 c.on('page',q=>q.on('pageerror',e=>log.errors.push(e.name)));
 const p=await c.newPage();
 const tap=async(loc,description)=>{await(phone?loc.tap():loc.click());log.actions.push(description);await p.waitForTimeout(290)};
 const popup=async(loc,description,settle=500)=>{
  const next=c.waitForEvent('page');await tap(loc,description);const q=await next;
  await q.waitForLoadState('domcontentloaded');await q.waitForTimeout(settle);return q
 };
 const back=async q=>{await q.close();await p.bringToFront();await p.waitForTimeout(210)};
 const read=async(q,key,match=[],photo=false)=>{
  await q.waitForTimeout(190);
  const obs=await q.evaluate(()=>{
   const v=document.querySelector('video');
   return {file:decodeURIComponent(location.pathname.split('/').pop()),hash:location.hash,scrollWidth:document.documentElement.scrollWidth,
    frame:document.querySelector('#position,#scrub')?.value,param:document.querySelector('#param')?.value,
    text:document.body.innerText,video:v?{time:v.currentTime,duration:v.duration,paused:v.paused,ended:v.ended,muted:v.muted,width:v.videoWidth,height:v.videoHeight,error:v.error?.code??null,decodedAudio:v.webkitAudioDecodedByteCount,decodedFrames:v.webkitDecodedFrameCount}:undefined}
  });
  const content=obs.text;delete obs.text;
  obs.visibleSignals=match.filter(s=>content.includes(s));
  if(match.length)check(key+' text',obs.visibleSignals.length===match.length);
  if(photo){obs.capture=tag+'-'+key+'.jpg';await q.screenshot({path:obs.capture,quality:88});obs.imageSHA256=sha(obs.capture)}
  log.evidence.push({key,...obs});console.log(tag,key,obs.frame||obs.param||obs.video?.time||'');
  return {...obs,content}
 };
 try{
  await p.goto(pathToFileURL(portal).href);await read(p,'opening',['逐镜查证','汇报','正片']);
  await tap(p.locator('#short'),'汇报');
  if(await p.locator('#start').isVisible())await tap(p.locator('#start'),'播放汇报');
  else if(await p.locator('video').evaluate(v=>v.paused))await tap(p.locator('#play'),'播放');
  for(const n of [1,9,16,22]){
   await p.waitForFunction(t=>document.querySelector('video').currentTime>=t,n,{timeout:20000});
   const cur=await read(p,'at'+n,[],n===16);
   check('brief playback '+n,cur.video.duration===30&&!cur.video.paused&&!cur.video.muted&&!cur.video.error&&cur.video.decodedFrames>0)
  }
  await p.waitForFunction(()=>document.querySelector('video').ended,null,{timeout:18000});
  const end=await read(p,'end');
  check('played to natural end',end.video.ended&&end.video.time===30&&end.video.decodedAudio>0&&!end.video.error);
  await tap(p.getByRole('link',{name:'逐镜查证',exact:true}),'逐镜查证');await p.waitForTimeout(360);
  await tap(p.getByRole('button',{name:phone?/撤掉这船粮/:/再晚 1 日/}),phone?'撤掉这船粮':'再晚 1 日');
  await p.waitForTimeout(440);
  const cue=await read(p,'cue',[tc,'f'+f,phone?'第 958 日首次缺粮':'少 756.424 kWh','SOL '+String(day).padStart(4,'0')],true);
  check('film time and frame',cue.video.paused&&cue.video.duration===144&&Math.floor(cue.video.time*24)===f&&Number(cue.frame)===f);
  await tap(p.locator('#proof'),'查本项依据');
  const proof=await read(p,'proof',['工程记录原文','本地原文','第 '+day+' 日收支',phone?'475.708':'756.4238968'],true);
  log.resources={};
  for(const id of ['localRecord','csv','sheet']){
   const rel=await p.locator('#'+id).getAttribute('href');
   if(!rel.startsWith('research/')||rel.includes('..'))throw Error('outside archive');
   const fp=path.join(base,rel);log.resources[id]={rel,bytes:fs.statSync(fp).size,sha256:sha(fp)}
  }
  const raw=await popup(p.locator('#localRecord'),'本地原文');const source=await read(raw,'original',[phone?'475.708':'756.4238968']);
  const witness=log.resources.localRecord;witness.lines=phone?[11,21,30]:[3];
  const lines=fs.readFileSync(path.join(base,witness.rel),'utf8').split(/\r?\n/);
  check('original file, indicated hash, exact lines',source.file===path.basename(witness.rel)&&proof.content.includes(witness.sha256)&&witness.lines.every(n=>lines[n-1]&&proof.content.includes(lines[n-1])&&source.content.includes(lines[n-1])));
  await back(raw);await tap(p.locator('#return'),'回到影片');
  const view=await popup(p.locator('#same'),'在 3D 里看这一帧',2500);
  const scene=await read(view,'same3d',['00:'+tc,phone?'E16':'E13',phone?'11,061.01':'5,302.8','退出正片'],true);
  check('3D film scrub and frame deep link',scene.hash==='#frame='+f&&Number(scene.frame)===f);
  await tap(view.locator('#play'),'播放 3D');await view.waitForFunction(n=>Number(document.querySelector('#scrub').value)>n,f);
  await tap(view.locator('#play'),'暂停 3D');const later=await read(view,'moving');
  check('3D playback advanced',Number(later.frame)>f);await back(view);
  const lab=await popup(p.locator('#trial'),'只改 1 项试试');
  const trials=phone?[
    ['counter',0,['第 958 日首次缺粮','27.228','475.708','第 872 日']],
    ['limit',476,['千日满供'],'最低 476 kg'],
    ['minus',475,['出现欠供','第 966 日'],'少 1 kg'],
    ['restore',6100,['千日满供'],'原版']
   ]:[
    ['counter',645,['第 644 日首次缺电','756.424']],
    ['limit',644,['千日满供','最迟第 644 日恢复供电','69.624'],'最迟 644'],
    ['restore',637,['千日满供','比最迟恢复日早 7 日','5,302.755'],'原版 637']
   ];
  for(const [k,expect,match,button] of trials){
   if(button)await tap(lab.getByRole('button',{name:button,exact:true}),button);
   const row=await read(lab,k,match,true);check('input '+k,Number(row.param.replaceAll(',',''))===expect);
   row.content.split('\n').filter(s=>s.includes('满供')||s.includes('首次缺')||s.includes('欠供')||s.includes('原版一致')).slice(0,3).forEach(t=>console.log(k,t.slice(0,55)));
  }
  await back(lab);
  const book=await popup(p.locator('#ledger'),'查第 '+day+' 日收支',2000);
  const ledger=await read(book,'ledger',phone?['干粮日账','Sol 872','6,100.0000','11,061.0143']:['储电日账','Sol 636','5,302.7555','3,850.7871','4,566.9945'],true);
  check('actual day ledger',ledger.hash.includes('sol='+day)&&ledger.hash.includes(phone?'loop=food':'loop=energy'));await back(book);
  check('no horizontal page overflow',log.evidence.every(r=>r.key==='original'||r.scrollWidth<=width));
  check('no HTTP request and no page exception',!log.httpRequests&&!log.errors.length);
 }catch(e){log.errors.push(e.name+' at step '+log.actions.length);console.log('failed at',log.actions.at(-1),e.name)}
 finally{
  await b.close();log.completed=!log.errors.length&&log.verifications.length>0&&log.verifications.every(v=>v.ok);
  fs.writeFileSync(tag+'.json',JSON.stringify(log,null,2)+'\n');if(!log.completed)process.exitCode=1;
 }
}
main();
