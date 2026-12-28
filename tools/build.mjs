import {build} from 'esbuild'
import {existsSync,readFileSync,writeFileSync,mkdirSync,renameSync,unlinkSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {dirname,resolve} from 'node:path'
import {FPS,frameOf} from '../film/timeline.js'
const read=p=>readFileSync(p,'utf8')
const state=JSON.parse(read('data/state.json'))
const path=process.argv[2]||'index.html',folder=dirname(path)
mkdirSync(folder,{recursive:true})
const base=process.env.MIX_FOLDER||'.cache/sound'
const sha=b=>createHash('sha256').update(b).digest('hex')
const wav=base+'/mix.wav'
const count=frameOf(state.days.length,1)+1
const scripts=await build({entryPoints:['ui/app.js'],bundle:true,minify:true,target:['es2022'],format:'iife',platform:'browser',write:false,legalComments:'inline',charset:'utf8',metafile:true})
let mp3
const fallback='film/sources/viewer.mp3'
if(existsSync(wav)){
 const cue=JSON.parse(read(base+'/mix.json'))
 if(cue.sample_rate!==48000||cue.frame_count!==count||cue.samples!==count*48000/FPS||cue.tracks.mix.sha256!==sha(readFileSync(wav)))throw Error('Mix out of date; conform the correct state first')
 mkdirSync('.cache',{recursive:true})
 const tmpFile='.cache/viewer-'+process.pid+'.mp3'
 execFileSync('ffmpeg',['-y','-nostdin','-v','error','-i',wav,'-map_metadata','-1','-c:a','libmp3lame','-b:a','192k','-write_xing','1','-f','mp3',tmpFile])
 mp3=readFileSync(tmpFile);unlinkSync(tmpFile)
 if(process.env.VIEWER_AUDIO==='1')writeFileSync(fallback,mp3)
}else{
 if(state.days.length!==1000||!existsSync(fallback))throw Error('Missing mix. Run the sound build first.')
 mp3=readFileSync(fallback)
}
const insert=(s,k,v)=>s.replace('/*'+k+'*/',()=>v)
const licenses=['three','mp4-muxer'].map(k=>'/* '+k+'\n'+read('node_modules/'+k+'/LICENSE')+' */').join('\n')
const earcut=read('docs/earcut-LICENSE.txt')
if(sha(earcut)!=='324139c19d87af03fda38afea1590e00ca354c4159bdb2ae9e9cec070cfa46a8')throw Error('Missing or altered ISC notice')
const embedded=licenses+'\n/* earcut 3.0.1, bundled in Three.js\n'+earcut+`
Three.js, Triangle.closestPointToPoint
Algorithm thanks to Real-Time Collision Detection by Christer Ericson,
published by Morgan Kaufmann Publishers, (c) 2005 Elsevier Inc.,
under the accompanying license, see chapter 5.1.5 for detailed explanation.
*/`
const js=embedded+'\n'+scripts.outputFiles[0].text.replace(/<\/script/ig,'<\\/script')
const html=insert(insert(insert(read('ui/template.html'),'CSS',read('ui/style.css')),'MIX','data:audio/mpeg;base64,'+mp3.toString('base64')),'BUNDLE',js)
if(/(src|href)=["']https?:/i.test(html.replace(/<a [^>]+>/ig,'')))throw Error('Unexpected external asset')
if(/\/Users\/|\/home\/\w+\//.test(html))throw Error('Unexpected private path')
writeFileSync(path+'.tmp',html);renameSync(path+'.tmp',path)
console.log(JSON.stringify({entry:path,bytes:Buffer.byteLength(html),days:state.days.length,frames:count,audioBytes:mp3.length,audioSha256:sha(mp3),sha256:sha(html)},null,2))
