"""After changing only the V2 source, verify overlay pixels, V1 slip and the deliberately muted shot."""
import sys
sys.dont_write_bytecode=True
import argparse
from model import *
from change_compare import check_frame
import numpy as np
from PIL import Image
def verify(root,tmp,overlay,edit,out):
    rec=read(tmp/'reopen.json')
    require(rec['trimDigest']==read(edit)['changedTrimHash']and rec['modifiedTest'],'Edit was not preserved')
    require(rec['tracks']['foley']['volume']==.5 and rec['videoCounts']==[92,92],'Volume or layer count changed')
    rows=[]
    for n in rec['rendered']:
        f=n+4 if 2136<=n<2156 else n
        has=not 3189<=n<3219
        with Image.open(tmp/('%04d.png'%n))as im:
            actual=np.asarray(im.convert('RGB').resize((240,135),Image.Resampling.BOX)).astype('i2')
        expected=check_frame(root/PROXY,f,overlay if has else None,n if has else None)
        previous=check_frame(root/PROXY,f,root/HD if has else None,n if has else None)
        err=float(abs(actual-expected).mean());old=float(abs(actual-previous).mean())
        require(err<.75,'Overlay composite mismatch')
        caption=float(abs(actual[115:130]-expected[115:130]).mean())
        prior=float(abs(actual[115:130]-previous[115:130]).mean())
        print(n,err,old,caption,prior,flush=True)
        if n in (30,55,80,2137):require(prior>caption+0.5,'Caption change missing')
        else:require((expected==previous).all(),'Unexpected change outside caption')
        rows.append(dict(frame=n,sourceV1=f,sourceV2=n if has else None,englishMAE=round(err,6),chineseMAE=round(old,6),captionBandMAE=round(caption,6),originalBandMAE=round(prior,6)))
    require(len(rows)==8,'Expected eight points')
    write(out,dict(status='PASS',replacedSources=rec['videoCounts'][1],allVerified=rec['matchedStrips'],
                   sha256=sha(overlay),mode='English speech, original graphic labels',frames=rows))
    print('PASS • all V2 sources replaced, other edits retained')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=BASE);p.add_argument('--scratch',type=Path,required=True)
    p.add_argument('--title',type=Path,required=True);p.add_argument('--edit',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();verify(a.root,a.scratch,a.title,a.edit,a.out)
