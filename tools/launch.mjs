import {chromium} from 'playwright-core'
import {existsSync,mkdirSync} from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'

export async function launch(options={}) {
  const paths = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/usr/bin/google-chrome','/usr/bin/chromium','/usr/bin/chromium-browser','C:/Program Files/Google/Chrome/Application/chrome.exe',chromium.executablePath()]
  const executablePath=paths.find(p=>p&&existsSync(p))
  if(!executablePath)throw new Error('Set CHROME to your Chromium/Chrome binary')
  const args=['--enable-webgl','--enable-gpu','--ignore-gpu-blocklist','--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows','--no-first-run','--no-default-browser-check','--disable-component-update','--disable-sync']
  if(process.platform==='darwin')args.push('--use-angle=metal')
  if (process.env.SOFTWARE_GL) args.push('--use-angle=swiftshader','--enable-unsafe-swiftshader')
  const tmp=resolve('.cache/tmp')
  mkdirSync(tmp,{recursive:true})
  return await chromium.launch({executablePath,headless:true,args,env:{...process.env,TMPDIR:tmp},...options})
}
export async function openLocal(browser,{w=1440,h=900,file='index.html',hash='',query=''}={}) {
  let errors=[],network=[]
  const ctx=await browser.newContext({viewport:{width:w,height:h},deviceScaleFactor:1,offline:true,acceptDownloads:true})
  const page=await ctx.newPage()
  page.on('pageerror',e=>{errors.push(String(e));console.warn(String(e))})
  page.on('console',e=>{if(e.type()==='error'){errors.push(e.text());console.warn(e.text().slice(0,300))}})
  page.on('request',r=>{if(/^https?:/.test(r.url()))network.push(r.url())})
  const url=pathToFileURL(resolve(file))
  url.search=query;url.hash=hash
  await page.goto(url.href,{waitUntil:'load'})
  await page.waitForFunction(()=>window.sol1000?.ready, null,{timeout:90000})
  return {page,ctx,errors,network}
}
