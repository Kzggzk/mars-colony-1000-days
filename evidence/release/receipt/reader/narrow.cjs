// Extra touch-only probe for the 390 x 844 layout. All changes are real page gestures.
const {chromium}=require('playwright-core');
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url'),crypto=require('node:crypto');
const portal=path.resolve(process.argv[2]||'SOL1000','index.html'),sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});
 const c=await browser.newContext({offline:true,viewport:{width:390,height:844},isMobile:true,hasTouch:true,acceptDownloads:false});
 const rec={portalSHA256:sha(portal),phoneEmulation:[390,844],httpRequests:0};
 c.on('request',r=>{if(/^https?:/i.test(r.url()))rec.httpRequests++});
 const p=await c.newPage();c.setDefaultTimeout(15000);
 const press=async loc=>{await loc.tap();await p.waitForTimeout(430)};
 const windowOf=async selector=>{
  const next=c.waitForEvent('page');await press(p.locator(selector));const q=await next;
  await q.waitForLoadState('domcontentloaded');await q.waitForTimeout(1850);return q;
 };
 const swipe=async(q,x0,y0,x1,y1)=>{
  const session=await c.newCDPSession(q);
  for(let i=0;i<=25;i++){
   await session.send('Input.dispatchTouchEvent',{type:i?'touchMove':'touchStart',touchPoints:[{x:x0+(x1-x0)*i/25,y:y0+(y1-y0)*i/25}]});await q.waitForTimeout(16);
  }
  await q.waitForTimeout(110);await session.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});await session.detach();await q.waitForTimeout(410)
 };
 const sample=async(q,name)=>{
  const row=await q.evaluate(()=>({file:decodeURIComponent(location.pathname.split('/').pop()),fragment:location.hash,layoutWidth:document.documentElement.scrollWidth,visibleWidth:window.visualViewport.width,left:window.visualViewport.pageLeft,scale:window.visualViewport.scale}));
  row.capture=name+'.jpg';await q.screenshot({path:row.capture,quality:90});row.imageSHA256=sha(row.capture);
  rec[name]=row;
 };
 try{
  await p.goto(pathToFileURL(portal).href);await press(p.getByRole('link',{name:'逐镜查证',exact:true}));
  await press(p.getByRole('button',{name:/撤掉这船粮/}));await press(p.locator('#proof'));
  const src=await windowOf('#localRecord');await sample(src,'narrow-original');await swipe(src,570,490,100,490);await sample(src,'narrow-scrolled');
  await src.close();await p.bringToFront();await press(p.locator('#return'));
  const ledger=await windowOf('#ledger');
  await swipe(ledger,210,725,210,541);await sample(ledger,'narrow-delivery');
  await swipe(ledger,210,725,210,534);await sample(ledger,'narrow-used');
  await swipe(ledger,210,717,210,592);await sample(ledger,'narrow-balance');
  await ledger.close();
 }finally{await browser.close();fs.writeFileSync('narrow.json',JSON.stringify(rec,null,2)+'\n')}
}
main();
