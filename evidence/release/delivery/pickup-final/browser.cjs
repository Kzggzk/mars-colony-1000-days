const {chromium}=require('playwright-core'),fs=require('fs'),url=require('url'),path=require('path'),crypto=require('crypto');
const pages=['web','kit'].map((tag,i)=>[tag,i?path.resolve('SOL1000-kit/index.html'):path.resolve(process.env.O,'赤昼-剪辑对照.html')]);
async function test(b,tag,source,w,h){
 const c=await b.newContext({offline:true,isMobile:w<700,hasTouch:w<700,viewport:{width:w,height:h}}),p=await c.newPage();
 const id=tag+'-'+w,rec={id,width:w,height:h,sourceSha256:crypto.createHash('sha256').update(fs.readFileSync(source)).digest('hex'),chrome:b.version(),errors:[],states:[],network:[]};
 c.on('request',r=>{if(/^https?:/.test(r.url()))rec.network.push(new URL(r.url()).hostname)});
 p.on('pageerror',e=>rec.errors.push(e.name));p.setDefaultTimeout(5000);
 const wait=async frame=>p.waitForFunction(f=>document.querySelector('#frame')?.innerText==='f'+f&&!document.querySelector('video').seeking&&document.querySelector('#readout')?.innerText.includes('kWh'),frame);
 const read=async name=>{
  await p.waitForTimeout(120);
  let s=await p.evaluate(()=>{let get=k=>document.querySelector(k),bounds=k=>{let r=get(k).getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(v=>+v.toFixed(2))};return {scrollY,width:document.documentElement.scrollWidth,frame:get('#frame').innerText,stamp:get('#tc').innerText,label:get('#readout').innerText,mode:get('#mode').innerText,meter:get('#meter').innerText,modeOn:get('#mode').getAttribute('aria-pressed'),meterOn:get('#meter').getAttribute('aria-pressed'),panel:bounds('.screen'),image:bounds('#new'),warning:get('#warn').innerText,seconds:get('video').currentTime}});
  rec.states.push({name,...s});if(['single','meter','meterFrom2252','restore'].includes(name))await p.screenshot({path:id+'-'+name+'.png'});
 };
 const touch=async sel=>{let a=p.locator(sel),r=await a.boundingBox();if(r.y<0||r.y+r.height>h){await a.scrollIntoViewIfNeeded();r=await a.boundingBox()}
  if(w<700)await p.touchscreen.tap(r.x+r.width/2,r.y+r.height/2);else await p.mouse.click(r.x+r.width/2,r.y+r.height/2)};
 try{
  await p.goto(url.pathToFileURL(source).href);await wait(2270);await read('load');
  if(w<700){await p.mouse.wheel(0,w===390?460:420);await read('scroll')}
  await touch('[data-f="2270"]');await wait(2270);await read('jump');
  await touch('#mode');await read('single');await touch('#mode');await read('pair');
  await touch('#meter');await wait(2270);await read('meter');
  await touch('#meter');await read('restore');
  await touch('[data-f="2252"]');await wait(2252);await read('in');
  await touch('#meter');await wait(2270);await read('meterFrom2252');
  await touch('#forward');await wait(2271);await read('outOfMeter');
  await touch('[data-f="2299"]');await wait(2299);await read('last');await touch('#forward');await wait(2300);await read('rejoin');
  await touch('[data-f="2251"]');await wait(2251);await read('handle');await touch('#forward');await wait(2252);await read('entry');
  if(w===390&&tag==='kit'){
   await p.evaluate(()=>{let v=document.querySelector('video');window.__pts=[];let cb=(_,s)=>{window.__pts.push(s.mediaTime);if(!v.ended)v.requestVideoFrameCallback(cb)};v.requestVideoFrameCallback(cb)});
   await touch('#replay');await p.waitForFunction(()=>document.querySelector('video').ended,null,{timeout:6500});await read('end');rec.pts=await p.evaluate(()=>window.__pts)
  }
 }catch(e){rec.errors.push([e.name,e.message.split('\n')[0].slice(0,100)])}finally{fs.writeFileSync(id+'.json',JSON.stringify(rec,null,2)+'\n');console.log(id,rec.states.length,rec.errors,rec.pts?.length);await c.close()}
}
(async()=>{const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});try{for(const [t,s]of pages)for(const [w,h]of [[390,844],[320,640],[1440,940]])await test(b,t,s,w,h)}finally{await b.close()}})()
