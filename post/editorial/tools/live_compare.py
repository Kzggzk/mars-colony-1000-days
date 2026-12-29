"""Compare editable title output to the independent picture-plus-label composite with no dialogue."""
import sys
sys.dont_write_bytecode=True
import argparse
import numpy as np
from PIL import Image
from model import *
from vse_compare import reference
def current(path,small=True):
    with Image.open(path)as im:
        p=im.convert('RGB')
        if small:p=p.resize((240,135),Image.Resampling.BOX)
        return np.asarray(p)
def changed(folder,scale):
    a=current(folder/'0055.png',False);b=current(folder/'changed/0055.png',False)
    y,x=np.where(np.any(a!=b,axis=2));h,w=a.shape[:2]
    require(len(x)>1000*scale*scale,'Text edit had no effect')
    rect=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
    require(x.min()>.04*w and x.max()<.34*w and y.min()>.84*h and y.max()<.97*h,'Rewritten first caption escaped its area')
    return dict(frame=55,changedPixels=len(x),affectedBounds=rect)
def group(root,tmp,tm,master,rows):
    tag='uhd' if master else 'hd';scale=2 if master else 1
    clip=master or root/PROXY;title=root/(LABEL_UHD if master else LABEL_HD)
    result={};indices=[];ref=None
    for lang in ('zh-Hans','en'):
        folder=tmp/(lang+'-'+tag);rec=read(folder/'reopen.json')
        require(rec['totalStrips']==218 and rec['liveTextCount']==30 and rec['language']==lang,'Text project structure')
        require(rec['raster']==[1920*scale,1080*scale],'Live text raster')
        frames=rec['rendered']
        if ref is None:
            indices=frames;print('Reference',tag,len(indices),'frames',flush=True);ref=reference(clip,indices,title)
        require(indices==frames,'Caption sampling changed')
        picture=[];ink=[];off=[];coverage=[]
        for i,n in enumerate(indices):
            cm=current(folder/('%04d.png'%n))
            diff=np.abs(cm.astype('i2')-ref[i].astype('i2'))
            active=next((j+1 for j,q in enumerate(tm['speech'])if q[0]<=n<q[1]),0)
            strip=diff[110:131]
            count=int((strip.max(axis=-1)>24).sum())
            (ink if active else off).append(count)
            picture.append(float(diff[:110].mean()))
            if active:coverage.append(active)
            rows.append(dict(raster=tag,language=lang,frame=n,cue=active,bottomPixels=count,upperImageMAE=round(picture[-1],6)))
        require(set(coverage)==set(range(1,31)),'Unrendered cue')
        print(lang,tag,'active samples',len(ink),'minimum text pixels',min(ink),'inactive maximum',max(off,default=0),'peak picture',max(picture),flush=True)
        require(min(ink)>35 and max(off,default=0)<10 and max(picture)<1.25,'Text visibility or boundary check failed')
        if not master:require(len(ink)==90 and len(off)==60,'Expected in, midpoint, last and two outside samples per spoken cue')
        result[lang]=dict(app=rec['blender'],totalStrips=218,textStrips=30,font=rec['font'],typeSize=rec['typeSize'],testedFrames=len(frames),
            occupied=len(ink),outside=len(off),minimumVisiblePixels=min(ink),maximumOutOfCuePixels=max(off,default=0),
            peakPictureMAE8=round(max(picture),6),firstCueEdit=changed(folder,scale))
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=BASE);p.add_argument('--scratch',type=Path,required=True)
    p.add_argument('--native',type=Path);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();tm=extract(a.root);rows=[]
    doc=dict(status='PASS',reference='Same timeline without speech, 240x135 RGB8, rows 110:131, absolute difference > 24')
    doc['hd']=group(a.root,a.scratch,tm,None,rows)
    if a.native:doc['uhd']=group(a.root,a.scratch,tm,a.native,rows)
    write(a.report,doc);csvwrite(a.report.with_suffix('.csv'),rows)
