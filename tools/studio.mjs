import {build} from 'esbuild'
import {mkdirSync,writeFileSync} from 'node:fs'
import {launch,openLocal} from './launch.mjs'
export async function studio({w=1280,h=720,cinema=true,samples=2,browser=null,portrait=false}={}){
 const js=(await build({entryPoints:[portrait?'ui/portrait.js':'ui/studio.js'],bundle:true,minify:true,platform:'browser',write:false,format:'iife',legalComments:'inline',charset:'utf8'})).outputFiles[0].text
 mkdirSync('.cache',{recursive:true})
 const file='.cache/studio-'+process.pid+'.html'
 writeFileSync(file,'<!doctype html><meta charset="utf-8"><style>*{margin:0}body{background:#111}canvas{display:block}</style><canvas></canvas><script>'+js.replace(/<\/script/ig,'<\\/script')+'</script>')
 const b=browser||await launch()
 try{
  const bundle=await openLocal(b,{w,h,file,query:'w='+w+'&h='+h+(cinema?'&cinema&samples='+samples:'')+(portrait?'&portrait':'')})
  const grab=async (...args)=>{
    const shot=await bundle.page.evaluate(a=>window.sol1000.grab(...a),args)
    if(bundle.errors.length||bundle.network.length)throw Error('Render error '+bundle.errors.join(' / ').slice(0,1500))
    if(shot.img)shot.img=Buffer.from(shot.img,'base64')
    return shot
  }
  return {...bundle,grab,browser:b,close:async()=>{await bundle.ctx.close();if(!browser)await b.close()}}
 }catch(err){ if(!browser)await b.close();throw err }
}
