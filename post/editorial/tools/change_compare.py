"""Check a real slip, graphic removal and audio gain edit in HD and after a native conform."""
import sys
sys.dont_write_bytecode=True
import argparse
import numpy as np
from PIL import Image
from model import *
from media_test import wav
def check_frame(video,frame,overlay=None,gframe=None):
    # Seek to whole seconds, then count exact integral frames within that second.
    layers=['-ss',str(frame//24),'-threads','3','-i',video]
    src=f"[0:v]select='eq(n,{frame%24})',setpts=PTS-STARTPTS,scale=iw:ih:flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:in_range=limited:out_range=full,format=rgb24"
    if overlay:
        layers+=['-ss',str(gframe//24),'-threads','2','-i',overlay]
        src+=f"[pic];[1:v]select='eq(n,{gframe%24})',setpts=PTS-STARTPTS,format=rgba[ink];[pic][ink]overlay=format=rgb:alpha=straight:eof_action=endall"
    src+=',scale=240:135:flags=area+accurate_rnd+full_chroma_int,format=rgb24[out]'
    raw=ff([*layers,'-filter_complex_threads','3','-filter_complex',src,'-map','[out]','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
    return np.frombuffer(raw,'u1').reshape(135,240,3).astype('i2')
def test(root,tmp,native,original):
    meta=read(tmp/'reopen.json')
    require(meta['modifiedTest'] and meta['trimDigest']==original['changedTrimHash'],'Edited trim readback')
    video=native or root/PROXY;title=root/(UHD if native else HD)
    edits=[]
    for n,pic,ink in [(2136,2140,2136),(3218,3218,None)]:
        with Image.open(tmp/('%04d.png'%n))as im:
            require(list(im.size)==meta['raster'],'Unexpected edited resolution')
            actual=np.asarray(im.convert('RGB').resize((240,135),Image.Resampling.BOX)).astype('i2')
        changed=check_frame(video,pic,title if ink!=None else None,ink)
        unchanged=check_frame(video,n,title,n)
        error=float(abs(actual-changed).mean());wrong=float(abs(actual-unchanged).mean())
        require(error<1.25 and wrong>error+.45,'Source substitution not observable '+str((n,error,wrong)))
        edits.append(dict(frame=n,sourceV1=pic,sourceV2=ink,expectedMAE8=round(error,6),originalMAE8=round(wrong,6)))
    ref=wav(root/wavefile('mix'))[0].astype('i8')*2-wav(root/wavefile('foley'))[0]
    b=np.frombuffer(ff(['-i',tmp/'sum.wav','-c:a','pcm_s32le','-f','s32le','-']),'<i4').reshape(-1,2)>>8
    require(NS<=len(b)<=NS+1024 and np.all(b[NS:]==0),'Unexplained audio overrun')
    difference=np.abs(2*b[:NS]-ref)
    require(difference.max()<=2,'Incorrect audio gain')
    values=(b[:NS]!=wav(root/wavefile('mix'))[0]).sum()
    require(values>NS//10,'No measurable sound change')
    return dict(dimensions=meta['raster'],trimDigest=meta['trimDigest'],frames=edits,allMediaRelative=meta['relativeCount'],foleyGain=.5,
        maxGainErrorLSB=float(difference.max())/2,audioSamplesPerChannel=NS,modifiedPCMValues=int(values),zeroTailPadding=len(b)-NS)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=BASE);p.add_argument('--scratch',type=Path,required=True)
    p.add_argument('--native',type=Path,required=True);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();tmp=a.scratch;rec=read(tmp/'edit.json')
    rec['hd']=test(a.root,tmp/'hd',None,rec)
    rec['uhd']=test(a.root,tmp/'uhd',a.native,rec)
    require(rec['hd']['modifiedPCMValues']==rec['uhd']['modifiedPCMValues'],'Conform changed audio')
    write(a.report,rec);print('Edit preserved in HD + UHD. Faults rejected:',len(rec['checks']))
if __name__=='__main__':main()
