// Optional local test only. No Playwright or browser dependency in the report.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {existsSync, readFileSync, writeFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {chromium} from 'playwright-core';

const [html,out]=process.argv.slice(2).map(x=>resolve(x));
const url=pathToFileURL(html).href;
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const state=JSON.parse(readFileSync(new URL('../data/state.json',import.meta.url)));
const exe=[process.env.CHROME_PATH,chromium.executablePath(),'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/chromium','/usr/bin/google-chrome','/usr/bin/chromium-browser'].find(v=>v&&existsSync(v));
assert.ok(exe,'Set CHROME_PATH to a local Chromium executable');
const browser=await chromium.launch({executablePath:exe,headless:true});
const qa={sha256:sha(readFileSync(html)),browser:browser.version(),offline:true,protocol:'file:',errors:[],externalRequests:[],downloads:{},clipboard:[],viewports:[]};
try{
  const context=await browser.newContext({offline:true,permissions:['clipboard-read','clipboard-write'],acceptDownloads:true,
    viewport:{width:1380,height:930},deviceScaleFactor:1});
  const page=await context.newPage();
  page.setDefaultTimeout(6000);
  page.on('pageerror',e=>qa.errors.push(e.stack));
  page.on('console',m=>{if(m.type()==='error')qa.errors.push(m.text().slice(0,240));});
  page.on('request',r=>{if(!/^(file|data|blob):/.test(r.url()))qa.externalRequests.push(r.url());});
  await page.goto(url);
  const at=id=>page.locator(id);
  const waitDay=t=>page.waitForFunction(sol=>document.querySelector('#dayInfo .panelHead h3').textContent==='Sol '+sol,t);
  const jump=async key=>{
    await page.evaluate(key=>{if(location.hash==='#'+key)route();else location.hash=key;},key);
    await page.waitForFunction(key=>location.hash.substring(1)===key,key);
    await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  };
  const search=async (query,hash)=>{
    await at('#query').fill(query);await at('#query').press('Enter');
    await page.waitForFunction(h=>location.hash==='#'+h,hash);
  };
  const shot=name=>page.screenshot({path:join(out,name+'.png')});
  await waitDay(1000);
  await shot('desktop');
  assert.equal(await at('details.source').count(),51);
  assert.equal(await at('.source .links a').count(),75);
  assert.equal(await at('#facilityList .facility').count(),8);
  assert.equal(await at('#facilityList .pill').count(),61);
  assert.equal(await at('#eventSelect option').count(),19);
  assert.match(await at('#water').innerText(),/91\.012%[\s\S]*2\.2848[\s\S]*91\.013%[\s\S]*5\.7248/);
  assert.match(await at('#cargo').innerText(),/475\.708/);
  assert.match(await at('#storm').innerText(),/110\.221/);
  assert.match(await at('#grid').innerText(),/4,297\.245/);
  const invalid=await page.evaluate(()=>[...document.querySelectorAll('a[href^="#"]')].map(a=>a.hash.slice(1)).filter(k=>
    !document.getElementById(k)&&!(k.startsWith('sol-')&&+k.slice(4)>=1&&+k.slice(4)<=1000)&&
    !(k.startsWith('module-')&&moMap.has(k.slice(7)))&&!(k.startsWith('crew-')&&peMap.has(k.slice(5)))&&
    !(k.startsWith('event-')&&evMap.has(k.slice(6)))));
  assert.deepEqual(invalid,[]);
  qa.checkedDays=await page.evaluate(()=>{
    let checked=0;
    for(let n=1;n<=1000;n++){
      renderDay(n);
      const cells=[...document.querySelectorAll('#dayInfo .ledger tbody td span')];
      if(cells.length!==47||cells.some(s=>!Number.isFinite(Number(s.title))))throw Error('Numeric cells at '+n);
      const values=[...document.querySelectorAll('#dayInfo .ledger .focus td span')];
      for(const [i,v] of values.entries())if(v.title!==rows[n-1][D.minimum[i].key+'_close'])throw Error('Ledger at '+n);
      if($('dayNumber').value!==''+n||$('previous').disabled!==(n===1)||$('next').disabled!==(n===1000))throw Error('Day bounds '+n);
      if(!cited.get('day').includes('sol='+n+'，'))throw Error('Citation at '+n);
      checked++;
    }
    return checked;
  });
  await search('Sol 936','sol-936');await waitDay(936);
  await at('#previous').click();await waitDay(935);
  await at('#next').click();await waitDay(936);
  await search('第 ９６７ 日','sol-967');await waitDay(967);
  await search('e17','event-E17');await waitDay(936);
  await shot('day-936');
  await search('I07','module-I07');await waitDay(941);
  assert.match(await at('#dayInfo').innerText(),/I07.*水冰矿/);
  await search('C128','crew-C128');await waitDay(967);
  assert.match(await at('#dayInfo').innerText(),/H11/);
  await page.locator('#query').fill('尘暴');
  await at('#results a[href="#event-E07"]').click();await waitDay(355);
  await at('#query').fill('1001');await at('#query').press('Enter');
  assert.match(await at('#results').innerText(),/查不到/);
  await at('#query').press('Escape');
  await at('#dayNumber').fill('0');await at('#dayNumber').press('Enter');
  assert.ok(await at('#dayError').isVisible());
  await waitDay(355);
  for(const e of state.events){
    await at('#eventSelect').selectOption(e.id);
    await waitDay(e.kind==='storm'?e.peak:e.start);
    assert.ok((await at('#dayInfo').innerText()).includes(e.title));
  }
  qa.events=state.events.length;
  await search('S18','source-S18');await page.waitForFunction(()=>document.querySelector('#source-S18').open);
  await at('#sourceKind').selectOption('D');
  assert.equal(await at('details.source:visible').count(),7);
  await at('#sourceQuery').fill('光周期');
  assert.ok((await at('details.source:visible').count())>0);
  await at('#clearSources').click();await at('#moreSources').click();
  assert.equal(await at('details.source:visible').count(),51);
  await search('D6','source-D6');
  await page.waitForFunction(()=>document.querySelector('#source-D6').open);
  await shot('source');
  async function verifyCopy(key){
    const expected=await page.evaluate(k=>cited.get(k),key);
    await at('button[data-copy="'+key+'"]').click();
    await page.waitForFunction(async s=>await navigator.clipboard.readText()===s,expected);
    const value=await page.evaluate(()=>navigator.clipboard.readText());
    assert.equal(value,expected);
    assert.ok(value.length>100);
    qa.clipboard.push({key,characters:value.length,sha256:sha(value)});
  }
  for(const k of ['source-D6','water','cargo','balance','grid','storm','day'])await verifyCopy(k);
  const fileData=await page.evaluate(()=>D.fileHashes);
  async function checkDownload(button,file,expected) {
    const promise=page.waitForEvent('download');
    await button.click(); const d=await promise;
    assert.equal(d.suggestedFilename(),file);
    const parts=[];for await (const b of await d.createReadStream())parts.push(b);
    const raw=Buffer.concat(parts);
    assert.equal(sha(raw),expected);
    qa.downloads[file]={bytes:raw.length,sha256:expected};
    await d.delete();
  }
  for(const [name,digest] of Object.entries(fileData))await checkDownload(at('#fileList [data-download="'+name+'"]'),name,digest);
  await jump('sol-936');await waitDay(936);
  const original=readFileSync(new URL('../data/ledger.csv',import.meta.url),'utf8').split(/\r?\n/);
  await checkDownload(at('#dayFile'),'sol-0936.csv',sha(original[0]+'\r\n'+original[936]+'\r\n'));
  await page.goto(url.split('#')[0]); await page.reload();await waitDay(1000);
  const pdf=await page.pdf({format:'A4',path:join(out,'print.pdf'),printBackground:true,tagged:true});
  qa.printPages=pdf.toString('latin1').match(/\/Type\s*\/Page\b/g)?.length;
  assert.ok(qa.printPages>=4&&qa.printPages<=6);
  await page.emulateMedia({media:'print'});
  assert.equal(await at('.facility .pill:visible').count(),61);
  assert.equal(await at('#printRefs a:visible').count(),10);
  assert.equal(await at('#downloads:visible').count(),0);
  await page.emulateMedia({media:'screen'});
  for(const width of [1380,990,820,768,430,390,360,320]){
    await page.setViewportSize({width,height:width<500?844:930});
    await jump('main');
    if(width===390)await shot('mobile');
    await at('#totals').evaluate(n=>{n.open=true;});
    const test=await page.evaluate(()=>{
      const clip=[...document.querySelectorAll('.chart text')].filter(n=>{
        const box=n.getBBox();return box.x<-.2||box.x+box.width>552.2;
      });
      return {width:innerWidth,pageOverflow:document.documentElement.scrollWidth-innerWidth,
        clippedAxisLabels:clip.map(n=>n.textContent),wideTables:[...document.querySelectorAll('.tableWrap')].filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>n.firstElementChild.getAttribute('aria-label'))};
    });
    qa.viewports.push(test);
    assert.equal(test.pageOverflow,0,'page overflow at '+width);
    assert.deepEqual(test.clippedAxisLabels,[]);
    assert.deepEqual(test.wideTables,[],'wide table at '+width);
    await at('#totals').evaluate(n=>{n.open=false;});
    if(width===390){
      await search('E17','event-E17');await waitDay(936);
      await shot('mobile-day');
      await jump('water');await shot('mobile-water');
    }
  }
  await page.setViewportSize({width:1380,height:930});
  await page.evaluate(()=>{Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true});});
  await at('[data-copy="cargo"]').click();
  await page.evaluate(()=>{delete navigator.clipboard;});
  assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),await page.evaluate(()=>cited.get('cargo')));
  qa.legacyCopy=true;
  await page.evaluate(()=>{Object.defineProperty(navigator,'clipboard',{value:undefined});document.execCommand=()=>false;});
  await at('[data-copy="grid"]').click();
  assert.ok(await at('#copyDialog').isVisible());
  assert.deepEqual(await page.evaluate(()=>{const e=$('copyText');return [e.value===cited.get('grid'),e.selectionStart===0,e.selectionEnd===e.value.length];}),[true,true,true]);
  qa.manualFallback=true;
  await at('#closeCopy').click();
  assert.deepEqual(qa.errors,[]);assert.deepEqual(qa.externalRequests,[]);
  qa.passed=true;
  console.log(JSON.stringify({passed:true,checkedDays:qa.checkedDays,events:qa.events,downloads:Object.keys(qa.downloads).length,
    clipboard:qa.clipboard.length,viewports:qa.viewports.length,printPages:qa.printPages}));
}finally{
  await browser.close();
  writeFileSync(join(out,'browser-qa.json'),JSON.stringify(qa,null,2)+'\n');
}
