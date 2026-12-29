"""Compare real Blender stills and PCM to independently decoded reference material."""
import sys
sys.dont_write_bytecode=True
import argparse
import numpy as np
from PIL import Image
from model import *
from media_test import wav
def reference(p,frames,alpha=None):
    # Select only the specified indices. Keep cross-cut PTS alignment for independent alpha compositing.
    select="select='"+'+'.join(f'eq(n,{f})'for f in frames)+"'"
    listing=['-threads','5','-i',p]
    down='scale=240:135:flags=area+accurate_rnd+full_chroma_int,format=rgb24'
    prep=select+',scale=iw:ih:flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:in_range=limited:out_range=full,format=rgb24'
    if alpha:
        listing+=['-threads','2','-i',alpha]
        graph=f'[0:v]{prep}[source];[1:v]{select},format=rgba[overlay];[source][overlay]overlay=format=rgb:alpha=straight:eof_action=endall,{down}[v]'
    else:graph=f'[0:v]{prep},{down}[v]'
    raw=ff([*listing,'-filter_complex_threads','4','-filter_complex',graph,'-map','[v]','-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','-'])
    require(len(raw)==240*135*3*len(frames),'Independent raster count')
    return np.frombuffer(raw,'u1').reshape(len(frames),135,240,3)
def stills(root,temp,native=None):
    rec=read(temp/'reopen.json');frames=rec['rendered'];expected=tuple(rec['raster'])
    tm=extract(root);require(len(frames)>0,'No VSE rendering')
    targets={s['srcIn']for s in tm['shots']}|{s['srcOut']-1 for s in tm['shots']}
    mids={(q[0]+q[1])//2 for q in tm['speech']}
    rgb=[]
    for f in frames:
        with Image.open(temp/('%04d.png'%f))as im:
            require(im.size==expected,'Blender render dimension')
            rgb.append(np.asarray(im.convert('RGB').resize((240,135),Image.Resampling.BOX)))
    a=np.stack(rgb)
    clip=native or root/PROXY;alpha=root/UHD if native else root/HD
    print('Decoding selected indices',len(frames),flush=True)
    b=reference(clip,frames,alpha)
    diff=np.abs(a.astype('i2')-b.astype('i2'))
    value=diff.mean((1,2,3));low=diff[:,112:].mean((1,2,3));tag=diff[:,4:16,6:48].mean((1,2,3))
    print('Blender vs reference',np.median(value),np.mean(value),np.max(value),frames[value.argmax()],np.max(low),np.max(tag),flush=True)
    rows=[dict(frame=f,shot=next(sh['shot']for sh in tm['shots']if sh['start']<=f<sh['end']),
            RGB8=round(float(value[i]),6),lowerCaptionArea=round(float(low[i]),6),upperDayArea=round(float(tag[i]),6))for i,f in enumerate(frames)]
    csvwrite(temp/'difference.csv',rows)
    require(max(value)<1.25 and max(low)<2 and max(tag)<2,'Blender render differs from the frame-matched FFmpeg reference')
    report=dict(status='PASS',reopen=rec,samples=len(frames),entryExitFrames=len(set(frames)&targets),spokenMidpoints=len(set(frames)&mids),
          compareResolution=[240,135],meanMAE8=round(float(value.mean()),6),worstMAE8=round(float(value.max()),6),worstFrame=frames[value.argmax()],
          peakLowerBandMAE8=round(float(low.max()),6),peakUpperDayMAE8=round(float(tag.max()),6))
    return report,rows
def sound(root,temp):
    results=[]
    for name in ['sum',*STEMS,'mix']:
        archive=temp/name;readback=read(archive/'reopen.json')
        k=name if name!='mix'else 'sum'
        code='mix'if name=='sum' else name
        a=wav(root/wavefile(code))[0]
        b=np.frombuffer(ff(['-i',archive/(k+'.wav'),'-c:a','pcm_s32le','-f','s32le','-']),'<i4').reshape(-1,2)>>8
        require(NS<=len(b)<=NS+1024 and np.all(b[NS:]==0),'Audio worker nonempty padding '+name)
        residual=abs(b[:NS]-a)
        peak=int(residual.max());print(name,'frames',len(b),'peak LSB',peak,flush=True)
        require(peak<=1,'Sound path '+name)
        results.append(dict(mode=readback['mode'],solo=k,reference=code,channels=2,verifiedSamples=NS,peakErrorLSB=peak,
                            extraZeroTail=len(b)-NS,mismatchedValues=int(np.count_nonzero(residual))))
    return dict(status='PASS',renders=results)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=BASE);p.add_argument('--scratch',type=Path,required=True)
    p.add_argument('--native',type=Path);p.add_argument('--audio',action='store_true');p.add_argument('--report',type=Path,required=True)
    a=p.parse_args()
    if a.audio:doc=sound(a.root,a.scratch)
    else:
        doc,rows=stills(a.root,a.scratch,a.native)
        csvwrite(a.report.with_suffix('.csv'),rows)
    write(a.report,doc)
