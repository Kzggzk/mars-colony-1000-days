const path=require('path'),fs=require('fs'),url=require('url'),crypto=require('crypto'),{chromium}=require('playwright-core');
const d=process.cwd(),pdir=process.env.O,flats=[path.join(pdir,'赤昼-剪辑对照.html'),path.resolve('opened/SOL1000-kit/index.html')];
async function run(b,index,w,h){
 const tag=(index?'kit':'web')+w,src=flats[index],mobile=w<600;
 const c=await b.newContext({offline:true,viewport:{width:w,height:h},isMobile:mobile,hasTouch:mobile,acceptDownloads:false});
 const j={tag,sha256:crypto.createHash('sha256').update(fs.readFileSync(src)).digest('hex'),browser:b.version(),w,h,issues:[],requests:[],clicks:[],range:[],played:[]};
 c.on('request',q=>{if(/^https?:/.test(q.url()))j.requests.push(new URL(q.url()).hostname)});
 const p=await c.newPage();p.setDefaultTimeout(4800);p.on('pageerror',e=>j.issues.push(e.name));
 const shot=async n=>p.screenshot({path:tag+'-'+n+'.jpg',quality:90});
 const save=()=>fs.writeFileSync(tag+'.json',JSON.stringify(j,null,2));
 const tap=async sel=>{const a=p.locator(sel);await a.scrollIntoViewIfNeeded();await(mobile?a.tap():a.click())};
 const ready=async f=>await p.waitForFunction(f=>!document.querySelector('video').seeking&&document.querySelector('#frame').innerText==='f'+f&&document.querySelector('#readout').innerText.includes('kWh'),f);
 const state=async(label,f,cap=false)=>{
  if(f)await ready(f);
  const q=await p.evaluate(()=>{const t=k=>document.querySelector('#'+k),v=t('video');return{frame:t('frame').innerText,tc:t('tc').innerText,shot:t('shot').innerText,energy:t('readout').innerText,cut:t('cut').innerText,offset:t('cutframe').innerText,currentTime:v.currentTime,paused:v.paused,muted:v.muted,speed:v.playbackRate,ready:v.readyState,warning:t('warn').innerText,doc:[innerWidth,document.documentElement.scrollWidth],bounds:['orig','new','readout','frame','back','forward','replay','mode'].map(k=>{let r=t(k).getBoundingClientRect();return [k,...[r.x,r.y,r.width,r.height].map(Math.round)]})}});
  j.clicks.push({label,...q});if(cap)await shot(label);
 };
 const getPix=async()=>p.evaluate(()=>{const c=document.createElement('canvas');c.width=480;c.height=135;let ctx=c.getContext('2d');for(let i=0;i<2;i++)ctx.drawImage(document.getElementById(i?'new':'orig'),240*i,0,240,135);return c.toDataURL('image/png').split(',')[1]});
 try{
  await p.goto(url.pathToFileURL(src).href);await state('start',2270,true);
  j.links=await p.locator('a[href]').evaluateAll(xs=>xs.map(a=>[a.innerText,a.getAttribute('href')]));
  j.text=await p.locator('.notes').innerText();
  fs.mkdirSync(tag,{recursive:true});
  for(let f of [2251,2252,2256,2270,2299,2300]){
   await tap('[data-f="'+f+'"]');await state('tap'+f,f,f===2270);
   fs.writeFileSync(tag+'/tap'+f+'.png',Buffer.from(await getPix(),'base64'));
  }
  await tap('#back');await state('back',2299);await tap('#forward');await state('forward',2300);
  if(!mobile){await p.keyboard.press('ArrowLeft');await state('leftKey',2299);await p.keyboard.press('ArrowRight');await state('rightKey',2300)}
  await tap('[data-f="2270"]');await ready(2270);await tap('#mode');await state('enlarge',2270,true);
  await tap('#mode');await tap('#audio');await p.locator('#speed').selectOption('.5');await state('mutedHalf',2270);
  await p.locator('#speed').selectOption('1');await tap('#audio');
  if(index===0 || w===390){
   const full=w===1440||w===390;
   const list=full?Array.from({length:96},(_,i)=>2228+i):[2228,2250,2251,2252,2253,2255,2256,2269,2270,2298,2299,2300,2301,2322,2323];
   for(let f of list){
    await p.locator('#scrub').evaluate((x,f)=>{x.value=f;x.dispatchEvent(new Event('input',{bubbles:true}))},f);await ready(f);
    fs.writeFileSync(tag+'/'+f+'.png',Buffer.from(await getPix(),'base64'));
    j.range.push(await p.evaluate(()=>['frame','readout','cut','cutframe'].map(x=>document.getElementById(x).innerText)));
   }
   await state('endSeek',2323,true);
   save();
   await p.evaluate(()=>{window.__frames=[];let v=document.querySelector('video');function obs(_,x){window.__frames.push([x.mediaTime,document.getElementById('frame').innerText]);if(!v.ended)v.requestVideoFrameCallback(obs)}v.requestVideoFrameCallback(obs)});
   await tap('#replay');await p.waitForFunction(()=>document.querySelector('video').ended,null,{timeout:6500});await p.waitForTimeout(75);await state('endPlay',2323);
   j.played=await p.evaluate(()=>window.__frames);fs.writeFileSync(tag+'/endPlay.png',Buffer.from(await getPix(),'base64'));
  }
  await tap('summary');j.info=await p.locator('details').innerText();
 }catch(e){j.issues.push([e.name,e.message.split('\n')[0].replace(/file:.*/,'[local]').slice(0,150)])}
 finally{save();console.log(tag,j.clicks.length,j.range.length,j.issues,j.played.length,j.played.at(-1));await c.close()}
}
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});try{await run(b,0,1440,940);await run(b,1,390,844);await run(b,0,320,640);await run(b,1,1280,800)}finally{await b.close()}})();
