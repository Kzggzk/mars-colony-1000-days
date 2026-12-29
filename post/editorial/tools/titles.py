"""Render a straight-alpha graphics-only movie from the bundled typography source, never the picture."""
import sys
sys.dont_write_bytecode=True
import argparse,runpy,hashlib
from model import *
def paint(root,mode,lang,start,end,target,proof=None,reading=None):
    w,h=(3840,2160) if mode=='uhd' else (1920,1080)
    src=root/'source'
    lib=runpy.run_path(str(src/'tools/titles.py'))
    p=lib['Plates'](src/'conform',w,h)
    if reading:
        alt=read(reading)
        require([q[:3] for q in p.captions]==[q[:3] for q in alt],'Only replace caption text at fixed cues')
        p.captions=alt
    if lang=='none':p.captions=[]
    if lang=='en':
        for q in p.captions:q[4]=q[3]
        def speak(text,f):
            x=p.W*.173 if f<72 else p.W/2
            size=40
            while size>=25 and lib['face'](p.dim(size),False).getlength(text)>p.dim(p.W*(.31 if f<72 else .92)):size-=1
            require(size>=25,'Please shorten the English caption or split the cue')
            p.words(x,p.H-85,text,size,False,'ms',outline=2.1)
        p.caption=speak
    require(0<=start<end<=FRAMES,'Frame interval')
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp=target.with_suffix('.partial.mov')
    require(not tmp.exists(),'Unfinished render exists. Choose another filename.')
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-xerror','-nostdin','-y','-f','rawvideo','-pix_fmt','rgba','-s',f'{w}x{h}','-framerate','24',
         '-i','pipe:0','-an','-map_metadata:g','-1','-filter_threads','3','-vf','format=argb,setsar=1','-c:v','qtrle','-g','24','-threads','2','-pix_fmt','argb',
         '-r','24','-fps_mode','cfr','-video_track_timescale','48000','-movflags','+faststart',str(tmp)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    digest=hashlib.sha256(); records=[]; hash1=hashlib.sha256()
    try:
        for f in range(start,end):
            img=p.frame(f);buff=img.tobytes('raw','RGBA');proc.stdin.write(buff);digest.update(buff)
            hash1.update(buff)
            row=p.frames[f]
            if f+1==end or row['shot']!=p.frames[f+1]['shot']:
                records.append(dict(shot=row['shot'],lastFrame=f,sha256=hash1.hexdigest()));hash1=hashlib.sha256()
            if f%240==0:print(mode,lang,f,flush=True)
        proc.stdin.close();require(proc.wait()==0,'Alpha encoder failed');p.check()
        os.replace(tmp,target)
    except BaseException:
        if proc.poll()is None:proc.kill()
        proc.wait()
        if tmp.exists():tmp.unlink()
        raise
    result=dict(name=target.name,width=w,height=h,source='source/tools/titles.py',format='QuickTime Animation / straight RGBA',language=lang,
                start=start,end=end,frames=end-start,bytes=target.stat().st_size,sha256=sha(target),rawSHA256=digest.hexdigest(),shotHashes=records,glyphs=len(p.glyphs))
    if proof:write(proof,result)
    print('RGBA',w,h,digest.hexdigest(),result['bytes'],flush=True)
    return result
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--root',type=Path,default=BASE);cli.add_argument('--size',choices=['hd','uhd'],default='hd')
    cli.add_argument('--speech',choices=['zh-Hans','en','none'],default='zh-Hans')
    cli.add_argument('--start',type=int,default=0);cli.add_argument('--end',type=int,default=FRAMES)
    cli.add_argument('--out',type=Path,required=True);cli.add_argument('--record',type=Path)
    cli.add_argument('--reading',type=Path,help='Edited bilingual reading.json')
    args=cli.parse_args()
    require(args.out.suffix.lower()=='.mov','Select a .mov output')
    require(not args.out.exists(),'Output exists. Select a different file.')
    paint(args.root,args.size,args.speech,args.start,args.end,args.out,args.record,args.reading)
