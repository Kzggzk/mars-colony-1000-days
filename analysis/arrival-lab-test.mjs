// node analysis/arrival-lab-test.mjs /path/to/arrival-lab.html /path/to/qa [arrival-proof.json]
// Requires only the existing playwright-core package and a local Chromium.
// Set CHROME_PATH to select another installed Chrome. All contexts are offline.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {existsSync,mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {resolve,join,dirname} from 'node:path';
import {pathToFileURL} from 'node:url';
import {chromium} from 'playwright-core';

const [html,folder,optional]=process.argv.slice(2).map(p=>resolve(p));
assert.ok(html&&folder,'Provide a built HTML and a QA output folder');
mkdirSync(folder,{recursive:true});
const sha=x=>createHash('sha256').update(x).digest('hex');
const root=input=>readFileSync(new URL('../'+input,import.meta.url));
const state=JSON.parse(root('data/state.json'));
const cargo=JSON.parse(root('evidence/milestones/1000/cargo.json'));
const proofPath=optional||join(dirname(html),'arrival-proof.json');
const proof=existsSync(proofPath)?JSON.parse(readFileSync(proofPath)):null;
const path=pathToFileURL(html).href;
const exe=[process.env.CHROME_PATH,chromium.executablePath(),
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome',
  '/usr/bin/chromium','/usr/bin/chromium-browser'].find(f=>f&&existsSync(f));
assert.ok(exe,'Set CHROME_PATH to an existing Chromium');
const browser=await chromium.launch({headless:true,executablePath:exe});
const qa={htmlSha256:sha(readFileSync(html)),htmlBytes:readFileSync(html).length,
  generatorSha256:sha(root('analysis/arrival-lab.py')),templateSha256:sha(root('analysis/arrival-lab.html')),
  browser:browser.version(),offline:true,protocol:'file:',externalRequests:[],errors:[],widths:[],
  screenshots:{},testedCases:[],copies:[],controls:[]};
const close=(x,y)=>assert.ok(Number.isFinite(+x)&&Math.abs(+x-+y)<1e-7,x+' vs '+y);
const observe=page=>{
  page.setDefaultTimeout(8000);
  page.on('request',r=>{if(!/^(?:file|blob|data):/.test(r.url()))qa.externalRequests.push(r.url());});
  page.on('pageerror',e=>qa.errors.push(e.stack));
  page.on('console',item=>{if(item.type()==='error')qa.errors.push(item.text().slice(0,240));});
};
const screenshot=async(page,name)=>{
  const raw=await page.screenshot({path:join(folder,name+'.png')});
  qa.screenshots[name+'.png']=sha(raw);
};
const frames=page=>page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
const snap=page=>page.evaluate(()=>({id:batch.id,day:arrival,kg:decimal(mass),first:run.first||null,
  gap:kg(run.gap),actual:kg(run.closing),signed:kg(run.account),unservedDays:run.missDays,probe}));
try{
  const context=await browser.newContext({offline:true,acceptDownloads:true,permissions:['clipboard-read','clipboard-write'],
    viewport:{width:1376,height:986},deviceScaleFactor:1});
  const page=await context.newPage();observe(page);
  const el=s=>page.locator(s);
  const click=s=>el(s).click();
  await page.goto(path+'#E08');
  await page.waitForSelector('#map svg');
  await frames(page);
  const meta=await page.evaluate(()=>({sources:lab.source,batches:lab.cases,matrix:lab.valid,bands:lab.bands,
    base:BASE.slice(1).map(kg),food:HARVEST.slice(1).map(kg),dry:DEMAND.slice(1).map(kg)}));
  assert.equal(meta.sources.state,sha(root('data/state.json')));
  assert.equal(meta.sources.ledger,sha(root('data/ledger.csv')));
  assert.equal(meta.sources.spec,sha(root('SPEC.md')));
  if(proof)assert.equal(meta.sources.proof,sha(readFileSync(proofPath)));
  assert.equal(meta.batches.length,10);assert.equal(meta.matrix,13333526);
  assert.equal(meta.bands,293);
  qa.inputs=meta.sources;
  for(const {sol,ledger} of state.days){
    close(meta.base[sol-1],ledger.food.close);
    close(meta.food[sol-1],ledger.food.produced);
    close(meta.dry[sol-1],ledger.food.demand);
  }
  qa.ledgerValuesChecked=state.days.length*3;
  await screenshot(page,'lab-desktop');
  const start=await snap(page);
  assert.equal(start.kg,'807');
  assert.equal(start.day,432);assert.equal(start.first,null);
  await click('#less');
  const reduced=await snap(page);
  assert.equal(reduced.first,465);close(reduced.gap,.468919863875);
  await click('#late');
  const late=await snap(page);
  assert.equal(late.day,433);assert.equal(late.first,432);close(late.gap,7.615022813875);
  await screenshot(page,'lab-late');
  await click('#exact');
  const exact=await snap(page);assert.equal(exact.kg,'806.468919863875');assert.equal(exact.first,null);
  for(const [kgText,expected] of [['806.468919863874',465],['806.468919863875',null],['806.468919863876',null]]){
    await el('#mass').fill(kgText);await el('#mass').press('Enter');
    const x=await snap(page);assert.equal(x.kg,kgText);assert.equal(x.first,expected);
  }
  await el('#date').fill('1001');await el('#date').press('Enter');
  assert.equal((await snap(page)).day,432);assert.ok(await el('#invalid').isVisible());
  await el('#mass').fill('-1');await el('#mass').press('Enter');
  assert.ok(await el('#invalid').isVisible());await click('#original');
  assert.equal((await snap(page)).day,377);
  await el('#map').focus();await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowDown');
  assert.equal((await snap(page)).kg,'2699');assert.equal((await snap(page)).day,378);
  await page.keyboard.press('Shift+ArrowRight');assert.equal((await snap(page)).day,388);
  await page.keyboard.press('End');assert.equal((await snap(page)).day,1000);
  await click('#zoom');assert.equal((await snap(page)).day,1000,'Plot scale must not change the plan');
  await click('#wholeCase');await click('#zoom');
  const box=await el('#map').boundingBox();
  await page.mouse.click(box.x+box.width*.79,box.y+box.height*.35);
  assert.equal((await snap(page)).first,432);
  await click('#wholeCase');await el('#trend').focus();await page.keyboard.press('Home');
  assert.equal((await snap(page)).probe,1);await page.keyboard.press('End');
  assert.equal((await snap(page)).probe,1000);
  await page.keyboard.press('ArrowLeft');assert.equal((await snap(page)).probe,999);
  await click('#localLine');
  const tb=await el('#trend').boundingBox();
  await page.mouse.click(tb.x+tb.width*.35,tb.y+tb.height*.5);
  assert.ok((await snap(page)).probe<440);
  qa.controls=['dateKeys','kgKeys','shift','graphPointer','trendPointer','trendKeys','viewOnlyScale',
               'decimalEquality','oneTrillionthKgNeighbours','invalidInputs','original'];
  for(const entry of cargo.rows){
    const key=entry.id;
    await click('#tabs [data-key="'+key+'"]');
    await page.waitForFunction(id=>batch.id===id,key);
    await click('#fullLast');
    const latest=await snap(page);
    assert.equal(latest.day,entry.latestVerifiedArrivalSol);
    assert.equal(+latest.kg,entry.deliveredKg);assert.equal(latest.first,null);
    const shown=await el('#late').isVisible();
    assert.equal(shown,!entry.delayCensored);
    if(shown){
      await click('#late');
      const l=await snap(page);
      assert.equal(l.first,entry.firstShortfallIfOmittedSol);
      close(l.gap,entry.firstShortfallIfOmittedKg);
      await click('#exact');assert.equal((await snap(page)).first,null);
      await click('#less');assert.ok((await snap(page)).first);
    }else{
      assert.match(await el('#why').innerText(),/极限没有观测到/);
      await screenshot(page,'lab-censored');
    }
    await click('#skip');
    const off=await snap(page);
    assert.equal(off.first,entry.firstShortfallIfOmittedSol);
    close(off.gap,entry.totalUnservedIfOmittedKg);
    close(off.actual,entry.closingIfOmittedKg);
    qa.testedCases.push({batch:key,latest:latest.day,omitted:off});
  }
  qa.replayed=await page.evaluate(()=>{
    // Compare actual daily service to inequalities on independent baseline closes.
    let trials=0,updates=0,bandEdges=0,dates=0,fullPlans=0;
    function verify(b,t,m){
      const r=evaluate(b,t,m);
      let first=0,previous=0n,firstFull=0;
      for(let i=b.start;i<=lab.through;i++){
        const raw=BASE[i]-b.weight+(i>=t?m:0n);
        const shortage=-raw>previous?-raw-previous:0n;
        if(shortage>0n){if(!first)first=i;}else if(first&&!firstFull)firstFull=i;
        previous+=shortage;
        if(r.bal[i]!==raw+previous||r.daily[i]!==shortage||r.cumulative[i]!==previous)throw Error(b.id+' step '+i);
        updates++;
      }
      if(r.first!==first||r.firstFull!==firstFull||r.gap!==previous)throw Error('Cumulative balance');
      if(!first)fullPlans++;
      trials++;
    }
    for(const b of batches){
      for(let u=b.start;u<=END;u++){
        verify(b,u,b.weight);
        dates++;
      }
      for(const [hi] of b.steps){
        for(const q of [BigInt(hi)-1n,BigInt(hi),BigInt(hi)+1n]){
          verify(b,b.last,q);
          bandEdges++;
        }
      }
    }
    return {trials,updates,dates,bandEdges,fullPlans};
  });
  assert.equal(qa.replayed.dates,4776);
  const copy=async(key)=>{
    const value=await page.evaluate(()=>citation());
    await click('header [data-copy]');
    await page.waitForFunction(async s=>(await navigator.clipboard.readText())===s,value);
    assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),value);
    qa.copies.push({key,sha256:sha(value)});
  };
  await click('#example16');
  const test=await snap(page);
  assert.equal(test.id,'E16');assert.equal(test.first,958);assert.equal(test.unservedDays,9);
  close(test.actual,747.4103828);close(test.signed,271.702773748525);close(test.gap,475.707609051475);
  await copy('E16');
  await el('#trend').scrollIntoViewIfNeeded();
  await el('#timelineJumps [data-probe="967"]').click();
  assert.equal((await snap(page)).probe,967);
  await el('.chartSection').evaluate(e=>e.scrollIntoView({block:'start'}));
  await page.evaluate(()=>{$('feedback').hidden=true;});
  await screenshot(page,'lab-inventory');
  const download=page.waitForEvent('download');await click('.chartSection [data-save]');
  const d=await download;const parts=[];
  for await(const part of await d.createReadStream())parts.push(part);
  const csv=Buffer.concat(parts);await d.delete();
  const [head,...daily]=csv.toString().trimEnd().split(/\r?\n/);
  assert.equal(daily.length,1000);
  const cols=head.split(',');
  let inventory=650,unmet=0;
  for(const line of daily){
    const r=Object.fromEntries(line.split(',').map((v,i)=>[cols[i],v]));
    const day=state.days[+r.sol-1].ledger.food;
    const delivered=+r.sol===872?0:day.delivered;
    close(r.openingKg,inventory);close(r.deliveryKg,delivered);
    const available=inventory+delivered+day.produced;
    const served=Math.min(available,day.demand);
    inventory=available-served;unmet+=day.demand-served;
    close(r.servedKg,served);close(r.actualClosingKg,inventory);
    close(r.cumulativeUnservedKg,unmet);close(r.signedClosingKg,inventory-unmet);
    close(Number(r.actualClosingTicks)/Number(r.ticksPerKg),inventory);
  }
  qa.download={rows:daily.length,sha256:sha(csv)};
  await page.goto(path+'#E08/432/806.5');await page.waitForFunction(()=>batch.id==='E08'&&decimal(mass)==='806.5');
  assert.equal((await snap(page)).day,432);
  await page.reload();assert.equal((await snap(page)).kg,'806.5');
  await copy('E08-decimal');await click('#wholeCase');
  const pdf=await page.pdf({format:'A4',path:join(folder,'lab-print.pdf'),printBackground:true});
  qa.print={pages:pdf.toString('latin1').match(/\/Type\s*\/Page\b/g)?.length,sha256:sha(pdf)};
  await page.emulateMedia({media:'print'});
  assert.ok(await el('#mapReading').isVisible());
  assert.match(await el('#mapReading').innerText(),/432.*807 kg/);
  await page.emulateMedia({media:'screen'});
  for(const width of [1920,1376,1024,900,831,810,768,540,430,390,360,320]){
    await page.setViewportSize({width,height:width<600?844:986});
    await page.evaluate(()=>scrollTo(0,0));await frames(page);
    const metrics=await page.evaluate(()=>{
      const overflow=document.documentElement.scrollWidth-innerWidth;
      const cut=[];
      for(const id of ['map','trend']){
        const graph=document.getElementById(id);
        for(const n of graph.querySelectorAll('text')){
          const q=n.getBBox();
          if(q.x< -1||q.y< -1||q.x+q.width>graph.clientWidth+1||q.y+q.height>graph.clientHeight+1)cut.push(n.textContent);
        }
      }
      return {width:innerWidth,overflow,cut};
    });
    qa.widths.push(metrics);assert.equal(metrics.overflow,0);assert.deepEqual(metrics.cut,[]);
  }
  const mobile=await browser.newContext({offline:true,viewport:{width:390,height:844},hasTouch:true,isMobile:true,deviceScaleFactor:1});
  const phone=await mobile.newPage();observe(phone);
  await phone.goto(path+'#E08');
  await screenshot(phone,'lab-mobile');
  const frame=await phone.locator('#map').boundingBox();
  await phone.touchscreen.tap(frame.x+frame.width*.79,frame.y+frame.height*.5);
  assert.equal((await snap(phone)).first,432);
  await phone.locator('#late').tap();await phone.locator('#status').scrollIntoViewIfNeeded();
  await screenshot(phone,'lab-mobile-late');
  await phone.locator('#example18').tap();
  assert.equal((await snap(phone)).first,null);
  qa.mobileTap=true;
  await mobile.close();
  await page.evaluate(()=>{Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true});});
  await click('#late');await click('header [data-copy]');
  await page.evaluate(()=>{delete navigator.clipboard;});
  assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),await page.evaluate(()=>citation()));
  qa.legacyClipboard=true;
  await page.evaluate(()=>{Object.defineProperty(navigator,'clipboard',{value:undefined});document.execCommand=()=>false;});
  await click('header [data-copy]');
  assert.deepEqual(await page.evaluate(()=>[$('manual').open,$('copyText').value===citation(),
    $('copyText').selectionStart===0,$('copyText').selectionEnd===$('copyText').value.length]),[true,true,true,true]);
  qa.manualClipboard=true;
  assert.deepEqual(qa.externalRequests,[]);assert.deepEqual(qa.errors,[]);
  qa.passed=true;
  console.log(JSON.stringify({passed:true,bytes:qa.htmlBytes,sha256:qa.htmlSha256,replayed:qa.replayed,
    screens:qa.widths.length,clips:qa.copies.length,csvRows:qa.download.rows,printPages:qa.print.pages}));
}finally{
  await browser.close();
  writeFileSync(join(folder,'lab-qa.json'),JSON.stringify(qa,null,2)+'\n');
}
