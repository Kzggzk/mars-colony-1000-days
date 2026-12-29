#!/usr/bin/env python3
"""Independent raster diagnostics of every replaced source frame."""
from signed import *
from PIL import Image, ImageChops, ImageDraw
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
def pixels(p,sig):
    raw=p.read_bytes();must(h(raw)==sig,'PNG modified')
    return Image.open(BytesIO(raw)).convert('RGB')
def diff(row):
    i,j,s,r,t,clock=row
    a=pixels(s/f'{i:05}.png',r);b=pixels(t/f'{i:05}.png',j)
    d=ImageChops.difference(a,b);bands=d.split();z=ImageChops.lighter(ImageChops.lighter(bands[0],bands[1]),bands[2])
    hist=z.histogram();box=z.getbbox();m=sum(hist[1:]);high=sum(hist[16:]);sum255=sum(i*k for i,k in enumerate(hist))
    return dict(f=i,tc=tc(i),shot=clock['shot'],id=clock['id'],box=box,changed=m,percent=rd(100*m/sum(hist)),high=high,mean_abs_max_rgb=rd(sum255/sum(hist)),peak=z.getextrema()[1])
def grid(items,x,y,fn):
    # Inspect one frame per different shot, selecting the largest local change.
    tops=[]
    for row in sorted(items,key=lambda row:-row['high']):
        if row['shot']not in [v['shot']for v in tops]and row['high']:tops.append(row)
        if len(tops)>=6:break
    pane=Image.new('RGB',(3*340,len(tops)*190),'#111114')
    for n,r in enumerate(tops):
        b=r['box'];i=r['f'];a,c=[Image.open(p/f'{i:05}.png').convert('RGB')for p in [x,y]]
        d=ImageChops.difference(a,c);ds=d.convert('L').resize((a.width//56,a.height//56),Image.Resampling.BOX)
        q=int(np.argmax(np.array(ds)));u=int((q%ds.width+.5)*a.width/ds.width);v=int((q//ds.width+.5)*a.height/ds.height)
        left=min(max(u-168,0),a.width-336);top=min(max(v-84,0),a.height-168)
        for j,p in enumerate([a,c,d]):
            pane.paste(p.crop((left,top,left+336,top+168)),(340*j,190*n+18))
        r['detail']=[left,top,336,168]
        ImageDraw.Draw(pane).text((0,190*n),f"{r['shot']} {r['id']}  f{i}  {r['tc']}  old    /    revised    /    RGB abs diff   xy {left},{top}",fill='white')
    pane.save(fn)
    return [r['f']for r in tops]
def check(a):
    early=jsondata(a.out.parent/'early.json');clock=list(csv.DictReader((a.clock/'frames.csv').open()))
    report=dict(status='PASS',checker=proof(Path(__file__)),chains=proof(a.out.parent/'early.json'),rolls={})
    for name,old,stamp,new in [('landscape',Path('work/render/reel'),'reel-v1.json',a.src),('upright',Path('work/render/upright'),'mobile-v1.json',a.upright)]:
        prev=jsondata(old/stamp);current=jsondata(new/'delivery.json')
        changes=early['changes'][name]['frames'];copies=[]
        for i,(r,m)in enumerate(zip(prev['rows'],current['rows'])):
            must(r[:3]==m[:3]and (r[3]!=m[3])==(i in changes),'plate set changed')
            if i in changes:copies.append((i,m[3],old,r[3],new,clock[i]))
        with ThreadPoolExecutor(max_workers=2)as ex:r=list(ex.map(diff,copies))
        path=a.out.parent/(name+'-changes.png');ids=grid(r,old,new,path)
        report['rolls'][name]=dict(old=proof(old/stamp),new=proof(new/'delivery.json'),decoded=len(r),sameRGB=sum(x['changed']==0 for x in r),
            max_fraction=max(r,key=lambda z:z['percent']),max_mean=max(r,key=lambda z:z['mean_abs_max_rgb']),crops=ids,grid=proof(path),rows=r)
        print(name,len(r),ids,report['rolls'][name]['max_fraction'],flush=True)
    return report
if __name__=='__main__':
    a=arguments().parse_args();sys.exit(save(a.out,check(a)))
