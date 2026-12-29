const {chromium}=require('playwright-core'),fs=require('fs'),u=require('url'),path=require('path');
(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});
 let records=[];
 for(let [width,height] of [[390,844],[320,640],[1440,940]]){
  const c=await b.newContext({offline:true,isMobile:width<600,hasTouch:true,viewport:{width,height}}),p=await c.newPage();
  let j={width,height,states:[]};records.push(j);
  await p.goto(u.pathToFileURL(path.resolve('opened/SOL1000-kit/index.html')).href);await p.waitForFunction(()=>document.getElementById('readout').innerText.includes('7,474.6'));
  const snap=async k=>{await p.waitForTimeout(220);let z=await p.evaluate(()=>{let bbox=sel=>{let b=document.querySelector(sel).getBoundingClientRect();return {top:b.y,bottom:b.bottom,width:b.width,height:b.height,x:b.x+b.width/2,y:b.y+b.height/2}};return {scrollY,plate:bbox('#new'),mode:bbox('#mode'),jump:bbox('[data-f="2270"]'),label:document.querySelector('#mode').innerText}});j.states.push({k,...z});if(width===390)await p.screenshot({path:'manual-'+k+'.jpg',quality:90});return z};
  let z=await snap('before');
  if(z.mode.bottom<height&&z.mode.top>0){
   await p.touchscreen.tap(z.mode.x,z.mode.y);z=await snap('after');
   if(z.mode.bottom>height)await p.mouse.wheel(0,180);
   z=await snap('restore');await p.touchscreen.tap(z.mode.x,z.mode.y);z=await snap('normal')
  }
  if(width<600){
   await p.mouse.wheel(0,width===390?460:420);z=await snap('scrolled');
   await p.touchscreen.tap(z.jump.x,z.jump.y);z=await snap('jump');
   await p.touchscreen.tap(z.mode.x,z.mode.y);z=await snap('enlarged');
  }
  console.log(width,j.states.map(x=>[x.k,Math.round(x.plate.top),Math.round(x.plate.bottom),Math.round(x.plate.width)]));await c.close();
 }
 await b.close();fs.writeFileSync('zoom.json',JSON.stringify(records,null,2));
})()
