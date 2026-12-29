#!/usr/bin/env python3
"""Composite the original SOL 1000 title cues over the real 4K P07 retake in RGB."""
import argparse, json, os, subprocess as sp, sys, tempfile, importlib.util
from pathlib import Path

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=Path.cwd())
    ap.add_argument('--native',type=Path,required=True,help='Verified artist export by native/run.py')
    ap.add_argument('--driver',type=Path,help='Directory containing native/run.py')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--ffmpeg',default='ffmpeg')
    ap.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'))
    ap.add_argument('--node',default='node')
    ap.add_argument('--conform',type=Path,help='Optional already verified frame tables')
    o=ap.parse_args()
    o.native=o.native.resolve();o.root=o.root.resolve();o.out=o.out.resolve()
    spec=importlib.util.spec_from_file_location('native', (o.driver or o.root/'post/guide/native')/'run.py')
    n=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(n)
    load,sha,need=n.load,n.sha,n.need
    lock=load(o.root/'post/rebuild/lock.json')
    src=['data/state.json','film/graphics.json','film/reading.json','tools/titles.py',
         'film/type/SolSans-Bold.otf','film/type/SolSans-Regular.otf','tools/conform.mjs']
    for key in src:need(sha(o.root/key)==lock['src'][key],key)
    inp=o.native
    r=load(inp/'receipt.json')
    m=load(inp/'frames.json')
    o.profile=r['profile']
    need(o.profile in ('prores','prores-sw') and r['status']=='PASS','Clean retake receipt')
    need(r['framesSHA256']==sha(inp/'frames.json'),'Frame table')
    need(m['cameraSHA256']==sha(inp/'camera.json')=='12def4a12cbeaddddb3f8a2d32a128abaa859d1f73d893399b1e4af0cabcbb60','Use the supplied P07 take')
    need(m['range']==[2252,2300] and len(m['records'])==m['distinctImages']==m['count']==48,'Frame range')
    files=[]
    for f,row in enumerate(m['records'],2252):
        name=inp/'plates'/('%05d.png'%f)
        need(name.stat().st_size==row['bytes'] and sha(name)==row['sha256'] and row['plan']['f']==f,'Plate '+str(f))
        files.append(name)
    result=o.out/'Pickup-4K-Titles.mov'
    receipt=o.out/'titles.json'
    o.out.mkdir(parents=True,exist_ok=True)
    for p in [result,receipt]:need(not (p.exists() or p.is_symlink()),'Use a fresh output folder')
    args=n.codec_plan(o,m)
    i=args.index('-filter_complex')
    args[args.index('plates/%05d.png')]=str(inp/'plates'/'%05d.png')
    args[i+1]=args[i+1].replace('[base];[base]', '[base];[base][1:v]overlay=x=0:y=0:format=rgb:shortest=1:alpha=straight[print];[print]')
    need('[print]' in args[i+1],'Renderer interface')
    args[i:i]=['-f','rawvideo','-pixel_format','rgba','-video_size','3840x2160','-framerate','24','-i','pipe:0']
    with tempfile.TemporaryDirectory(prefix='retake-',dir=o.out)as d:
        temp=Path(d)
        con=o.conform.resolve()if o.conform else temp/'conform'
        if not o.conform:sp.run([o.node,'tools/conform.mjs',str(con)],cwd=o.root,check=True)
        fields=['frames.csv','identities.json','water-pair.json','sections.json']
        for key in fields:need(sha(con/key)==lock['conform'][key],'Conform '+key)
        for key in fields[1:]:
            need(all(not 2252<=p['frame']<2300 for p in load(con/key)),'Do not copy camera-bound titles')
        tmp=temp/result.name
        args[-1]=str(tmp)
        call=[sys.executable,'-B','tools/titles.py','--width','3840','--height','2160','--first','2252','--last','2299','--conform',str(con)]
        with sp.Popen(call,cwd=o.root,stdout=sp.PIPE)as layer:
            try:code=sp.call([o.ffmpeg,'-hide_banner','-v','error','-nostdin','-xerror']+args,stdin=layer.stdout,cwd=o.out)
            finally:layer.stdout.close()
            need(layer.wait()==0 and code==0,'Title encode')
        verification=n.packets(o,m,str(tmp))
        n.ff(o,['-threads','4','-i',str(tmp),'-map','0:v:0','-an','-f','null','-'])
        info=dict(schema='sol1000.native.print.1',name=tmp.name,profile=o.profile,range=m['range'],
                  inputs={k:lock['src'][k]for k in src},conform={k:lock['conform'][k]for k in fields},
                  framesSHA256=sha(inp/'frames.json'),cameraSHA256=sha(inp/'camera.json'),
                  bytes=tmp.stat().st_size,sha256=sha(tmp),ffmpeg=n.version(o.ffmpeg),status='PASS',**verification)
        tmp.rename(result)
        with receipt.open('x',encoding='utf8') as f:json.dump(info,f,ensure_ascii=False,indent=2);f.write('\n')
        print(result.name,info['bytes'],info['sha256'])
if __name__=='__main__':main()
