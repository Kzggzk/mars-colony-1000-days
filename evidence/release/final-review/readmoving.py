#!/usr/bin/env python3
"""Measure decoded Chinese subtitle presence, timing, local contrast and capture every line."""
from manifest import *
from scipy.ndimage import minimum_filter,maximum_filter,binary_dilation,uniform_filter
from PIL import Image,ImageDraw
def records(path):
    def frame(s):
        h,m,ss,ms=map(int,re.split('[:,]',s))
        return round((h*3600+m*60+ss+ms*.001)*24)
    result=[]
    for paragraph in path.read_text(encoding='utf-8-sig').strip().split('\n\n'):
        items=paragraph.strip().splitlines();left,right=items[1].split(' --> ')
        result.append(dict(id=int(items[0]),f0=frame(left),f1_exclusive=frame(right),zh=''.join(items[2:])))
    must(len(result)==30 and all(a['f1_exclusive']<=b['f0']for a,b in zip(result,result[1:])),'subtitle timeline')
    return result
def one_mask(text,img,offset,rect,native,mids):
    x0,y0,w,hg=rect;i0=text['f0']-offset;i1=text['f1_exclusive']-offset

    q=np.stack([img[j]for j in mids])
    lo=np.min(q,axis=0);hi=np.max(q,axis=0)
    stable=(lo>174)&(hi.astype('i2')-lo.astype('i2')<56)
    radius=max(2,round(native/420))
    med=np.median(q,axis=0).astype('u1')
    local=minimum_filter(med,size=2*radius+1)
    base=stable&(med.astype('i2')-local.astype('i2')>92)
    # Thin isolated speckle and exclude any template sliver touching a crop edge.
    mask=base&(uniform_filter(base.astype('f4'),size=2*radius+1)>.055)
    consistent=mask
    yy,xx=np.where(consistent);must(len(xx)>30,'missing stable strokes in cue '+str(text['id']))
    # Stroke versus the darkest near-neighbours, sampled in the very same pixels on every frame.
    bw=maximum_filter(consistent.astype('u1'),size=radius*2+1).astype(bool)
    outlines=bw & (med<=92)
    must(outlines.sum()>25,'missing outline')
    if len(xx)>5000:
        picks=np.linspace(0,len(xx)-1,5000).astype(int);yy,xx=yy[picks],xx[picks]
    yo,xo=np.where(outlines)
    if len(xo)>5000:
        picks=np.linspace(0,len(xo)-1,5000).astype(int);yo,xo=yo[picks],xo[picks]
    values=[]
    for j,a in enumerate(img):
        fg=a[yy,xx].astype('f4');bg=a[yo,xo].astype('f4')
        values.append([j+offset,rd(fg.mean()-bg.mean()),rd(np.mean(fg>=168)),int(np.median(fg)),int(np.median(bg))])
    active=values[i0:i1];edges=values[:i0]+values[i1:]
    worst=min(active,key=lambda x:x[1]);best=max(edges,key=lambda x:x[1])
    out=dict(**text,tc0=tc(text['f0']),width_native=int(xx.max()-xx.min()+1),height_native=int(yy.max()-yy.min()+1),
             bbox=[int(xx.min()+x0),int(yy.min()+y0),int(xx.max()+x0+1),int(yy.max()+y0+1)],
             activeFrames=len(active),minOutlineDelta=worst[1],leastFrame=worst[0],leastStrokeShare=min(z[2]for z in active),
             outsideMaxDelta=best[1],outsideFrame=best[0],sampledStrokes=len(xx),sampledEdges=len(xo),windows=values)
    bad=[r[0]for r in active if r[1]<72 or r[2]<.72]
    stray=[r[0]for r in edges if r[1]>=70]
    out.update(low=bad,overhang=stray)
    return out
def samples(text,img,offset,rect,native):
    a,b=text['f0'],text['f1_exclusive']
    cuts=[a,*[i for i in range(a+1,b)if shots[i]!=shots[i-1]],b]
    alternatives=[];bounds=[]
    for j,(lo,hi)in enumerate(zip(cuts,cuts[1:])):
        if hi-lo<5:continue
        mids=np.linspace(lo-offset,hi-1-offset,min(hi-lo,7)).round().astype(int)
        try: candidate=one_mask(text,img,offset,rect,native,mids)
        except ValueError:continue
        if candidate['sampledStrokes']<50:continue
        alternatives.append(candidate);bounds.append([lo,hi])
    must(alternatives,'no stable template: '+str(text['id']))
    vals=[max((op['windows'][k]for op in alternatives),key=lambda u:u[1])for k in range(len(img))]
    active=vals[2:-2];edges=vals[:2]+vals[-2:]
    worst=min(active,key=lambda x:x[1]);best=max(edges,key=lambda x:x[1])
    out=dict(**text,tc0=tc(a),activeFrames=len(active),minOutlineDelta=worst[1],leastFrame=worst[0],leastStrokeShare=min(z[2]for z in active),
             outsideMaxDelta=best[1],outsideFrame=best[0],windows=vals,
             referenceMasks=[dict(shot_interval=r,bbox=o['bbox'],strokes=o['sampledStrokes'])for o,r in zip(alternatives,bounds)])
    out['low']=[r[0]for r in active if r[1]<72 or r[2]<.72]
    out['overhang']=[r[0]for r in edges if r[1]>=70]
    return out,img[worst[0]-offset]
def titlecheck(a,name,t):
    receipt=a.receipts/(name+'.json');d=jsondata(receipt)
    must(d['status']=='PASS' and not d['clean']and d['frames']==3456,'signed print required')
    p=a.media/d['file'];head=proof(p);must(head['sha256']==d['sha256'],'check fingerprint')
    width,height=d['width'],d['height'];mobile=width<height
    if mobile:rect=(32,1520,1016,235);nom=1080
    else:
        nom=width;rect=(round(width*.03),round(height*.844),round(width*.94),round(height*.113))
    rect=tuple(i-i%2 for i in rect);cx,cy,cw,ch=rect
    args=['ffmpeg','-v','error','-nostdin','-xerror','-threads','5','-i',str(p),'-an','-vf',f'crop={cw}:{ch}:{cx}:{cy},extractplanes=y,format=gray','-fps_mode','passthrough','-f','rawvideo','-']
    n=0;rows=[];oops=[];sequence=[]
    with subprocess.Popen(args,stdout=subprocess.PIPE)as proc:
        try:
            virtual=0;carry=[]
            for item in t:
                first=item['f0']-2;end=item['f1_exclusive']+2
                frames=[x for i,x in carry if i>=first]
                while n<end:
                    b=proc.stdout.read(cw*ch);must(len(b)==cw*ch,'incomplete frame')
                    if n>=first:frames.append(np.frombuffer(b,dtype='u1').reshape(ch,cw))
                    n+=1
                must(len(frames)==end-first,'wrong crop count')
                data,still=samples(item,frames,first,rect,nom)
                rows.append(data);sequence.append((item['id'],data['leastFrame'],Image.fromarray(still).copy()))
                if data['low']or data['overhang']:oops.append([data['id'],data['low'],data['overhang']])
                carry=list(enumerate(frames[-4:],end-4))
            while True:
                b=proc.stdout.read(cw*ch)
                if not b:break
                must(len(b)==cw*ch,'truncated end');n+=1
            must(proc.wait()==0 and n==3456,'decoded frame count')
        finally:
            proc.stdout.close()
            if proc.poll()is None:proc.terminate()
    must(head==proof(p),'print changed')
    tilew=670 if mobile else 645;tileh=round(tilew*ch/cw)
    grids=[]
    for group in range(3):
        image=Image.new('L',(tilew+75,(tileh+2)*10),24);draw=ImageDraw.Draw(image)
        for j,(idx,i,pic)in enumerate(sequence[10*group:10*group+10]):
            y=j*(tileh+2);image.paste(pic.resize((tilew,tileh),Image.Resampling.LANCZOS),(75,y))
            draw.text((4,y+tileh//2-9),f'{idx:02d} f{i}',fill=230)
        dest=a.out/(name+'-sub-'+str(group)+'.png');image.save(dest);grids.append(proof(dest))
    return dict(status='REVIEW' if oops else'PASS',movie=head,receipt=proof(receipt),checker=proof(Path(__file__)),text=proof(a.clock/'read-zh-Hans.srt'),
            frames=n,active=sum(v['activeFrames']for v in rows),region=[cx,cy,cw,ch],sample_columns=['frame','stroke_minus_outline_luma','share_strokes_at_least_168','median_stroke','median_nearby_outline'],
            method='Up to seven samples of each shot within a cue (segments of at least five frames) define stable bright stroke and dark outline masks at native pixel scale. Use the best-contrasting template per frame. Re-evaluate every active frame and two frames outside each end. Printed image text identity is reviewed separately.',
            minimumDelta=min(v['minOutlineDelta']for v in rows),minimumShare=min(v['leastStrokeShare']for v in rows),
            maximumBoundaryDelta=max(v['outsideMaxDelta']for v in rows),issues=oops,grids=grids,rows=rows)
if __name__=='__main__':
    q=arguments();q.add_argument('names',nargs='+');a=q.parse_args()
    shots=[r['shot']for r in csv.DictReader((a.clock/'frames.csv').open(encoding='utf-8-sig'))]
    timeline=records(a.clock/'read-zh-Hans.srt')
    for n in a.names:
        dest=a.out/(n+'-sub.json');must(not dest.exists(),'new name')
        v=titlecheck(a,n,timeline);print(n,v['status'],v['minimumDelta'],v['minimumShare'],v['maximumBoundaryDelta'],str(v['issues'])[:430],flush=True)
        save(dest,v)
