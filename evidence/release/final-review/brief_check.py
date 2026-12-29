#!/usr/bin/env python3
"""Second-pass brief audit after blind timing recovery.
Dialogue placement is checked separately from synchronization of action sounds.
"""
from signed import *
from resolve import optimum,cdist
from PIL import Image,ImageDraw
def lm(p):
    raw,log=ff(['-threads','5','-i',p,'-an','-vf','crop=1080:540:540:270,scale=360:180:flags=area,format=yuv420p,extractplanes=y','-fps_mode','passthrough','-f','rawvideo','-'])
    return np.frombuffer(raw,'u1').reshape(-1,180*360)
def mont(x,y,fn):
    im=Image.new('L',(734,7*198))
    for k in range(7):
        j=383+k;i=j+2691
        for dx,a,t in [(0,x[j],j),(370,y[i],i)]:
            im.paste(Image.fromarray(a.reshape(180,360)),(dx,k*198+15))
            ImageDraw.Draw(im).text((dx,k*198),str(t),fill=230)
    im.save(fn)
def check(args):
    w=args.out.parent;orig=jsondata(w/'brief.json');p=args.brief;master=args.media/orig['long']['name']
    must(proof(p)==orig['program']and proof(master)==orig['long'],'brief inputs')
    a=lm(p);b=lm(master)
    cuts=[[0,167,0],[168,356,2116],[357,452,3048],[453,719,3189]]
    order=[];pairs=[];rows=[];choices=[]
    for lo,hi,start in cuts:
        m=hi-lo+1
        for k in range(m):
            j=k+lo;i=k+start;order.append(i)
            d=cdist(a[j:j+1],b[max(i-1,0):i+2],'sqeuclidean')[0]/a.shape[1]
            if i==0:d=np.insert(d,0,np.inf)
            if i==3455:d=np.append(d,np.inf)
            rows.append([j,i,rd(d[1]),rd(d[0])if i else None,rd(d[2])if i<3455 else None])
            if d[1]>=min(d):continue
            choices.append(j)
    for j in range(719):
        k=order[j];l=order[j+1]
        m=cdist(a[j:j+2],b[[k,l]],'sqeuclidean')/a.shape[1];pairs.append([j,rd(m[1,0]+m[0,1]-m[0,0]-m[1,1])])
    suspects=[v[0]for v in rows if v[2]>=.65 or v[2]>min(z for z in v[3:]if z is not None)]
    windows=[]
    for k in suspects:
        if not windows or k>windows[-1][1]+3:windows.append([max(0,k-2),min(719,k+2)])
        else:windows[-1][1]=min(719,k+2)
    result=[]
    for l,r in windows:
        q=cdist(a[l:r+1],b[order[l:r+1]],'sqeuclidean')/a.shape[1]
        perm,score,margin,alt=optimum(q)
        result.append(dict(first=l,last=r,identity=perm==list(range(len(q))),runner_up_gap=rd(margin),assignment=[k+l for k in perm]))
    path=w/'brief-interior.png';mont(a,b,path)
    print('image',max(rows,key=lambda r:r[2]),min(pairs,key=lambda v:v[1]),len(suspects),str(result)[:260],flush=True)
    y=floats(ff(['-i',p,'-map','0:a:0','-af','atrim=end_sample=1440000','-f','f32le','-'])[0])
    line=[];lagtracks={};soundrows=[]
    for j,i in enumerate(order):
        line.append([j,i])
    for name in ['mix','foley','ambience','dialogue']:
        path0=args.audio/(name+'.wav')
        z=decode24(pcm24(path0)[0]).astype('f4')/Q
        for j,i in enumerate(order):
            i*=2000
            line[j].extend([rd(cosine(y[2000*j:2000*(j+1)],z[i:i+2000])),dbamp(rms(z[i:i+2000]))])
        lagtracks[name]=proof(path0)
        for start,stop in [(360,381),(382,390),(393,414),(415,433),(434,451),(453,461)]:
            lo=order[start]*2000;hi=(order[stop]+1)*2000
            lo0=lo-(20*SR if name=='dialogue'else 2000);hi0=min(len(z),hi+(20*SR if name=='dialogue'else 2000))
            clip=y[start*2000:(stop+1)*2000]
            corr=signal.correlate(z[lo0:hi0].mean(axis=1),clip.mean(axis=1),mode='valid',method='fft')
            peak=int(np.argmax(corr));sample=lo0+peak
            lag=sample-lo;v=rd(cosine(z[sample:sample+len(clip)],clip))
            soundrows.append([name,start,stop,lag,v,dbamp(rms(clip)),dbamp(rms(z[lo:hi]))])
    print('sound',[(r[0],r[1],r[3],r[4])for r in soundrows if r[4]>.1],flush=True)
    verified=min(pairs,key=lambda v:v[1])[1]>0 and all(v['identity']and v['runner_up_gap']>0 for v in result)
    return dict(status='PASS'if verified else'REVIEW',checker=proof(Path(__file__)),brief_report=proof(w/'brief.json'),program=proof(p),long=proof(master),cuts=cuts,
                scope='Mapping inferred from full-frame coarse blind search. Additional 1080 x 540 crop at 540,270 to exclude editorial cards, area-subsampled to 360 x 180 luminance. RAW visual matching; audio comparison against allocated long-form positions only.',
                estimate=rows,atypical=suspects,assignment_windows=result,minimum_exchange_margin=min(pairs,key=lambda v:v[1]),exchange_margins=pairs,detail=proof(path),
                sound_clips=lagtracks,columns=['short','long','mix_rho','mix_dBFS','foley_rho','foley_dBFS','ambience_rho','ambience_dBFS','speech_rho','speech_dBFS'],audio=line,
                timing_columns=['stem','first','last','source lag samples at peak mono dot product','stereo_rho_at_peak','short_dBFS','long_dBFS'],timing=soundrows)
if __name__=='__main__':
    p=arguments();p.add_argument('--brief',type=Path,default=Path('work/render/brief-final/brief-30s.mp4'));a=p.parse_args();sys.exit(save(a.out,check(a)))
