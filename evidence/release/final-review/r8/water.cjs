const fs=require('node:fs'),path=require('node:path'),url=require('node:url'),crypto=require('node:crypto')
const W=__dirname, file=path.join(W,'field-r8.html')
const {chromium}=require(path.resolve('outputs/mars-colony-1000-days/node_modules/playwright-core'))
const sh=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex')
const report={filename:path.basename(file),sha256:sh(file),snapshots:[],errors:[],network:[]}
async function main(){
 let p,bw
 const snap=async n=>{await p.waitForTimeout(310);let q=path.join(W,n+'.png');await p.screenshot({path:q});let text=await p.locator('body').innerText();let controls=await p.locator('button:visible,input:visible,canvas:visible').evaluateAll(els=>els.map(e=>{let b=e.getBoundingClientRect();return[e.innerText||e.ariaLabel||e.title||e.placeholder,e.value,[b.x,b.y,b.width,b.height].map(Math.round),e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))]}));report.snapshots.push({n,viewport:p.viewportSize(),hash:sh(q),text,controls});fs.writeFileSync(path.join(W,'r8.json'),JSON.stringify(report,null,2));console.log(n)}
 try{
 bw=await chromium.launch({headless:true,executablePath:fs.existsSync(chromium.executablePath())?chromium.executablePath():'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',args:['--disable-background-networking','--disable-component-update','--mute-audio','--enable-unsafe-swiftshader']})
 report.version=bw.version()
 const ctx=await bw.newContext({offline:true,viewport:{width:320,height:568},isMobile:true,hasTouch:true,deviceScaleFactor:1,serviceWorkers:'block'})
 await ctx.route(/^https?:/i,async r=>{report.network.push(r.request().url());await r.abort()})
 p=await ctx.newPage();p.on('pageerror',e=>report.errors.push(String(e)));p.setDefaultTimeout(4000);p.setDefaultNavigationTimeout(18000)
 await p.goto(url.pathToFileURL(file).href+'#sol=1000&id=I06&view=macro');await p.waitForTimeout(490)
 let widths=[[320,568],[390,844],[667,375],[844,390],[1440,900]]
 const screen=async n=>{for(let [width,height]of widths){await p.setViewportSize({width,height});await snap(n+width)}}
 await screen("macro");await p.setViewportSize({width:320,height:568});await p.getByText('对照',{exact:true}).tap()
 for(let [name,rate]of [['low',/下沿/],['high',/上沿/]]){
   await p.getByRole('button',{name:rate}).tap()
   await p.getByText('对照实体总表',{exact:true}).tap()
   await screen(name);await p.setViewportSize({width:320,height:568})
 }
 console.log(report.network,report.errors)
 }finally{await bw?.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
