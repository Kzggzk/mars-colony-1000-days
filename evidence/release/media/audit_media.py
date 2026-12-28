#!/usr/bin/env python3
"""Independent read-only picture and audio checks for 24 fps, stereo 48 kHz delivery.
Only writes the requested JSON. See README.md for assumptions and limits.
"""
import argparse, csv, hashlib, json, math, re, struct, subprocess, sys
from collections import Counter
from pathlib import Path
import numpy as np

FF='ffmpeg'
FPS=24
HZ=48000
SPF=2000
GW,GH=160,90
P=dict(black_max_Y=24, black_fraction=.985, flash_Y=12, flash_UV=8, jump_Y=18,
       jump_UV=10, order_min_MAE=1.4, order_max_ratio=.52, order_margin=1.0,
       block_jump=40, block_return=8, block_minimum=3, freeze_intervals=4,
       nearzero_motion=.09, required_ref_motion=.7, min_psnr=28., min_ssim=.86,
       min_pooled_psnr=32., min_mean_ssim=.94, silence_db=-85., ref_active_db=-60.,
       drop_db=24., max_level_delta_db=.8, min_audio_corr=.98, max_lag=1,
       min_lag_gain=.003, min_lag_corr=.80, neighbour_gain_ratio=.18, neighbour_gain_mse=.50)
def check(ok,msg):
    if not ok: raise ValueError(msg)
def digest(data): return hashlib.sha256(data).hexdigest()
def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as fp:
        for part in iter(lambda:fp.read(2**20),b''): h.update(part)
    return h.hexdigest()
def sign(obj): return digest(json.dumps(obj,separators=(',',':'),ensure_ascii=False).encode())
def sig(path): return dict(name=Path(path).name,sha256=sha(path),bytes=Path(path).stat().st_size)
def tc(f):
    return '%02d:%02d:%02d:%02d'%(f//86400,(f//1440)%60,(f//24)%60,f%24)
def rr(x): return round(float(x),6) if np.isfinite(x) else ('+inf' if x>0 else '-inf')
def db(x): return 20*np.log10(np.maximum(1e-12,x))
def stats(x):
    x=np.asarray(x,float)
    return {k:rr(v) for k,v in (('min',x.min()),('p01',np.sort(x)[int(.01*(len(x)-1))]),('median',np.median(x)),('mean',x.mean()),('max',x.max()))}
def ff(args):
    r=subprocess.run([FF,'-hide_banner','-v','info','-nostats','-nostdin','-xerror','-filter_threads','2','-filter_complex_threads','2',*map(str,args)],capture_output=True)
    log=r.stderr.decode('utf-8','replace')
    if r.returncode: raise ValueError('decoder error: '+log[-1800:])
    return r.stdout,log
def readjson(path): return json.loads(Path(path).read_text())
def readsrc(a):
    manifest=readjson(a.manifest)
    check(manifest['status']=='PASS','render manifest is incomplete')
    settings=manifest['settings']
    check(settings['clock']==FPS,'not a 24 fps render clock')
    w,h=settings['w'],settings['h']
    rows=manifest['rows']
    check(len(rows)==manifest['requested'],'incomplete frame list')
    with a.clock.open(encoding='utf-8-sig',newline='') as f: clock=list(csv.DictReader(f))
    for i,r in enumerate(clock):
        check((int(r['frame']),r['tc'])==(i,tc(i)),f'broken clock f{i}')
    a.last=len(clock)-1 if a.last is None else a.last
    check(0<=a.first<=a.last<len(clock),'requested interval outside clock')
    entries=[]; section_flags=[]
    for row in rows:
        f,sol,shot,image,nb=row[:5]
        rec=readjson(a.source/'records'/('%05d.json'%f))
        check(f<len(clock) and (sol,shot)==(int(clock[f]['sol']),clock[f]['shot']),f'clock and manifest differ f{f}')
        check((rec['f'],rec['sol'],rec['shot'],rec['sha256'],rec['bytes'],rec['width'],rec['height'],rec['verified'])==(f,sol,shot,image,nb,w,h,True),f'unverified CGI entry f{f}')
        entries.append([f,image,rec['key']])
        if a.first<=f<=a.last: section_flags.append(bool(rec['cam']['section']))
    check(sign(entries)==manifest['sequenceSHA256'],'frame sequence does not match render signature')
    selected=[r for r in rows if a.first<=r[0]<=a.last]
    check([r[0] for r in selected]==list(range(a.first,a.last+1)),'non-contiguous CGI reference')
    check(len(selected)>=2,"need two exposures for native adjacent-frame test")
    a.ext=settings['ext']
    check(a.ext in ('jpg','png'),'expected camera-original JPEG or PNG reference')
    for f,_,_,image,nb,*_ in selected:
        src=a.source/('%05d.%s'%(f,a.ext))
        check(src.stat().st_size==nb and sha(src)==image,f'CGI bytes differ f{f}')
    if a.mix_manifest is not None:
        check(sha(a.mix)==readjson(a.mix_manifest)['tracks']['mix']['sha256'],'mismatched mix WAV')
    unique=len(set(r[3] for r in selected))
    check(unique==len(selected),'duplicate CGI image in reference')
    a.w,a.h,a.n=w,h,a.last-a.first+1
    a.pattern=str(a.source/('%05d.'+a.ext))
    a.ref=['-framerate',FPS,'-start_number',a.first,'-i',a.pattern]
    a.norm='scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p'
    return dict(manifest=sig(a.manifest),clock=sig(a.clock),mix=sig(a.mix),mix_manifest=sig(a.mix_manifest) if a.mix_manifest else None,
                sequenceSHA256=sign(entries),selectedImageSHA256=sign([[r[0],r[3]] for r in selected]),
                section_changes=[a.first+i for i in range(1,len(section_flags)) if section_flags[i]!=section_flags[i-1]],verified_unique=unique,first=a.first,last=a.last,canvas_px=[w,h],frames=a.n),clock[a.first:a.last+1]

def grid(a,p=None):
    vf=('showinfo' if p else a.norm)+f',scale={GW}:{GH}:flags=area:out_range=tv:out_color_matrix=bt709,format=yuv444p'
    raw,log=ff([*(['-copyts','-i',p] if p else a.ref),'-map','0:v:0','-an','-vf',vf,'-fps_mode','passthrough',
                *([] if p else ['-frames:v',a.n]),'-f','rawvideo','-'])
    z=np.frombuffer(raw,np.uint8).reshape(-1,3,GH,GW)
    check(len(z)==a.n,f'frame count {len(z)} vs {a.n}')
    if not p: return z
    bases=re.findall(r'config in time_base: (\d+)/(\d+), frame_rate: (\d+)/(\d+)',log)
    check(len(bases)==1,'missing or variable decoded video time base')
    rows=re.findall(r'\] n:\s*(\d+) pts:\s*(-?\d+) pts_time:\S+\s+duration:\s*(-?\d+)\s+duration_time:\S+\s+fmt:(\S+).*?sar:(\S+) s:(\d+)x(\d+) i:(\S+).*? plane_checksum:\[([^\]]+)\]',log)
    check(len(rows)==len(z),f'showinfo mismatch {len(rows)}/{len(z)}')
    colors=Counter(re.findall(r'color_range:(\S+) color_space:(\S+) color_primaries:(\S+) color_trc:(\S+)',log))
    check(sum(colors.values())==len(z),'missing per-frame color metadata')
    color=[dict(range=k[0],matrix=k[1],primaries=k[2],transfer=k[3],frames=v) for k,v in colors.items()]
    return z,tuple(map(int,bases[0])),rows,stream(log,'Video'),color
def stream(log,kind):
    rows=re.findall(r'^\s*Stream #0:[^:]+: '+kind+r': ([^\n]+)',log.split('Stream mapping:')[0],re.M)
    check(len(rows)==1,'missing or ambiguous '+kind+' stream')
    return rows[0]
def roi(a,titled):
    if not titled: return 0,a.h
    top,bottom=a.safe if a.safe else (.30,.60 if a.w<a.h else .68)
    check(0<=top<bottom<=1,'invalid safe region')
    y1=math.ceil(a.h*top/2)*2; y2=math.floor(a.h*bottom/2)*2
    check(y2-y1>=a.h*.25,'safe region covers less than one quarter of picture')
    return y1,y2
def native(a,path,band):
    y1,y2=band
    crop=f'crop=iw:{y2-y1}:0:{y1}'
    # The nominal pair, preceding exposure and following exposure share the same decoder.
    # Only one source frame lacks a successor. There are exactly 2N-2 real neighbour tests.
    graph=(f'[0:v]trim=end_frame={a.n},{a.norm},{crop},split=4[a][b][c][d];'
           '[c]tpad=start=1:start_mode=clone[earlier];'
           '[d]trim=start_frame=1,setpts=PTS-STARTPTS[later];'
           f'[1:v]settb=1/24,setpts=N,format=yuv420p,{crop}[picture];'
           '[picture][a]psnr=shortest=1[x];[x][b]ssim=shortest=1,metadata=print:file=-:direct=1[matched];'
           '[matched][earlier]psnr=shortest=1,metadata=print:key=lavfi.psnr.mse.y:file=-:direct=1[tested];'
           '[tested][later]psnr=shortest=1,metadata=print:key=lavfi.psnr.mse.y:file=-:direct=1')
    raw,_=ff([*a.ref,'-i',path,'-filter_complex',graph,'-an','-frames:v',a.n,'-f','null','-'])
    lines=raw.decode().split('frame:')[1:]
    check(len(lines)==a.n*3-1,f'native comparison count {len(lines)} vs {a.n*3-1}')
    table=[]
    lines.sort(key=lambda t:int(t.split()[0]))
    for i in range(a.n):
        data=[]
        for s in lines[i*3:i*3+3]:
            check(int(s.split()[0])==i,'native comparison reordered')
            data.append(dict(x.split('=',1) for x in s.splitlines()[1:] if '=' in x))
        if i==a.n-1: data.append({"lavfi.psnr.mse.y":"inf"})
        d=data[0]
        table.append([float(d['lavfi.'+k]) for k in ['psnr.mse_avg','psnr.psnr_avg','ssim.All','psnr.psnr.y','psnr.psnr.u','psnr.psnr.v','ssim.Y']]+
                     [float(q['lavfi.psnr.mse.y']) for q in data])
    return np.array(table)

# The ISO movie track duration is distinct from trailing decoded AAC padding.
def track_clock(p):
    def boxes(src,start,end):
        while start+8<=end:
            src.seek(start); ln,t=struct.unpack('>I4s',src.read(8)); off=8
            if ln==1: ln=struct.unpack('>Q',src.read(8))[0]; off+=8
            if ln==0: ln=end-start
            check(off<=ln<=end-start,'invalid ISO media box extent')
            yield t,start+off,start+ln
            start+=ln
    def props(src,u,v):
        return {k:(s,e) for k,s,e in boxes(src,u,v)}
    def data(src,box):
        start,end=box; src.seek(start); return src.read(min(end-start,256))
    with p.open('rb') as fp:
        top=props(fp,0,p.stat().st_size)
        if b'moov' not in top: return None
        b,e=top[b'moov']
        head=data(fp,props(fp,b,e)[b'mvhd'])
        pos=20 if head[0] else 12
        scale=int.from_bytes(head[pos:pos+4],'big')
        d={}
        for k,u,v in boxes(fp,b,e):
            if k!=b'trak': continue
            tr=props(fp,u,v); hdr=data(fp,tr[b'tkhd'])
            md=props(fp,*tr[b'mdia']); kind=data(fp,md[b'hdlr'])[8:12].decode()
            pos=28 if hdr[0] else 20
            duration=int.from_bytes(hdr[pos:pos+(8 if hdr[0] else 4)],'big')
            if kind in ('vide','soun'):
                check(kind not in d,'ambiguous track duration')
                d[kind]=duration
        check(scale>0 and 'soun' in d and 'vide' in d,'missing movie tracks')
        return dict(timescale=scale,video=d['vide'],audio=d['soun'])

def pcm(p):
    raw,log=ff(['-copyts','-i',p,'-map','0:a:0','-vn','-af','ashowinfo','-f','f32le','-'])
    rows=re.findall(r'\] n:(\d+) pts:(-?\d+) .*? channels:(\d+) chlayout:(\S+) rate:(\d+) nb_samples:(\d+)',log)
    check(len(rows)>0,'no decoded audio packets')
    offset=0
    for i,(n,pts,ch,layout,rate,size) in enumerate(rows):
        check((int(n),int(pts),ch,layout,int(rate))==(i,offset,'2','stereo',HZ),f'audio timebase, channels or gap at packet {i} pts {pts} vs {offset}')
        offset+=int(size)
    z=np.frombuffer(raw,'<f4').reshape(-1,2)
    check(len(z)==offset and np.isfinite(z).all(),'invalid or truncated PCM')
    return z,stream(log,'Audio'),len(rows)

class Problems:
    def __init__(self,first):
        self.first=first; self.items=[]
    def add(self,code,i,detail,level='FAIL'):
        f=self.first+int(i)
        self.items.append(dict(code=code,level=level,frame=f,tc=tc(f),local_frame=int(i),detail=detail))
    def reduce(self):
        count=Counter(r['code'] for r in self.items)
        ordered=sorted(self.items,key=lambda r:(r['frame'],r['code']))
        return dict(counts=dict(count),issues=ordered)

def validate_frames(a,g,tb,rows,b):
    num,den,rate,base=tb
    if num<=0 or den<=0 or rate!=base*FPS: b.add('FRAME_RATE',0,str(tb))
    seen={}
    for i,row in enumerate(rows):
        n,pts,dur,fmt,sar,w,h,field,checksum=row
        if int(n)!=i or int(pts)*num*FPS!=i*den: b.add('FRAME_PTS',i,dict(pts=int(pts),expected=i*den/num/FPS))
        if int(dur)*num*FPS!=den: b.add('FRAME_DURATION',i,dict(duration=int(dur)))
        if (int(w),int(h),sar,field)!=(a.w,a.h,'1/1','P'): b.add('FRAME_FORMAT',i,[w,h,sar,field])
        key=checksum+digest(g[i].tobytes())
        if key in seen: b.add('DUPLICATE_FRAME',i,dict(other_f=a.first+seen[key],planes=checksum))
        seen[key]=i
    return dict(time_base=list(tb[:2]),fps_ratio=list(tb[2:]),decoded=len(rows),
                first_pts=int(rows[0][1]),last_pts=int(rows[-1][1]),unique=len(seen),
                pixel_format=sorted(set(r[3] for r in rows)),pts_duration_plane_fingerprint=sign(rows))
def quality(a,arr,band,b):
    mse,psnr,ssim,y,u,v,ys,nominal,earlier,later=arr.T
    candidates=np.column_stack([earlier,later])
    candidates[0,0]=candidates[-1,1]=math.inf
    better=np.min(candidates,axis=1)
    advantage=nominal-better
    tied=np.where((better-nominal)<.05)[0]
    for i in np.where((advantage>P['neighbour_gain_mse']) & (advantage>P['neighbour_gain_ratio']*nominal))[0]:
        match=int(i-1 if earlier[i]<later[i] else i+1)
        b.add('NATIVE_ORDER',i,dict(best_f=match+a.first,nominal_Y_mse=rr(nominal[i]),other_Y_mse=rr(better[i])))
    # Whole-pair assignment is insensitive to a still background or motion
    # prediction biased toward a previous exposure. Compare original vs swapped.
    margin=later[:-1]+earlier[1:]-nominal[:-1]-nominal[1:]
    for i in np.where(margin<=0.)[0]:
        b.add('SWAPPED_PAIR' if margin[i]<0 else 'AMBIGUOUS_PAIR',i,dict(next_f=int(i)+1+a.first,
               expected_cost=rr(nominal[i]+nominal[i+1]),exchanged_cost=rr(later[i]+earlier[i+1])),
               'FAIL' if margin[i]<0 else 'REVIEW')
    comparative=dict(strict_nearest=int((nominal<better).sum()),tested_pairs=2*a.n-2,
                     pairs_in_true_order=int((margin>0).sum()),paired_comparisons=len(margin),
                     minimum_swap_margin_Y_mse=rr(margin.min()),closest_pair_first=a.first+int(margin.argmin()),
                     tied_or_uncertain=[a.first+int(i) for i in tied],max_wrong_advantage=rr(advantage.max()))
    check(np.isfinite(ssim).all() and np.isfinite(mse).all() and np.all(mse>=0),'invalid psnr or ssim values')
    pooled=10*math.log10(255**2/mse.mean()) if mse.mean()>0 else math.inf
    for i in np.where((psnr<P['min_psnr'])|(ssim<P['min_ssim']))[0]:
        b.add('NATIVE_QUALITY',i,dict(psnr_db=rr(psnr[i]),ssim=rr(ssim[i])))
    if pooled<P['min_pooled_psnr'] or ssim.mean()<P['min_mean_ssim']:
        b.add('POOLED_QUALITY',ssim.argmin(),dict(psnr_db=rr(pooled),ssim=rr(ssim.mean())))
    def describe(seq):
        idx=int(np.argmin(seq)); return dict(**stats(seq),worst_f=a.first+idx,tc=tc(a.first+idx))
    return dict(neighbours=comparative,region_y_half_open=list(band),width=a.w,native_samples=len(arr),pooled_psnr_dB=rr(pooled),
                mean_ssim=rr(ssim.mean()),psnr=describe(psnr),ssim=describe(ssim),ssim_Y=describe(ys),
                psnr_Y=describe(y),psnr_U=describe(u),psnr_V=describe(v))

def l1(x,y): return float(np.mean(np.abs(x.astype(np.int16)-y)))
def transitions(a,src,out,clock,band,b):
    # Area means avoid counting differences from isolated DCT coefficients as motion.
    left,high=math.ceil(GH*band[0]/a.h),math.floor(GH*band[1]/a.h)
    yb=np.s_[:,left:high,:]
    n=len(out)
    cut=np.array([False]+[clock[i]['shot']!=clock[i-1]['shot'] for i in range(1,n)])
    events=[]; motion=[]; ref_motion=[]; losses=[]; ambiguous=0
    totals=out.mean(axis=(2,3)); ref=src.mean(axis=(2,3))
    blocks=out[:,0].reshape(n,9,10,16,10).mean(axis=(2,4))
    originals=src[:,0].reshape(n,9,10,16,10).mean(axis=(2,4))
    dark=np.zeros(n); alts=[]; frozen=0; frz_max=0
    for i,sample in enumerate(out):
        dark[i]=np.mean(sample[0]<=P['black_max_Y'])
        if dark[i]>=P['black_fraction']: b.add('BLACK_FRAME',i,dict(dark_fraction=rr(dark[i])))
        one=sample[yb]; true=src[i][yb]
        losses.append(l1(one,true))
        curr=l1(one[0],out[i-1][yb][0]) if i else 0
        wanted=l1(true[0],src[i-1][yb][0]) if i else 0
        motion.append(curr); ref_motion.append(wanted)
        if i and not cut[i] and curr<P['nearzero_motion'] and wanted>P['required_ref_motion']:
            frozen+=1
            if frozen==P['freeze_intervals']: b.add('FREEZE',i-frozen+1,dict(end_frame=a.first+i,frames=frozen))
        else: frozen=0
        frz_max=max(frz_max,frozen)
        if n>1:
            # Compare to other CGI exposures directly. Local PTS and ordered muxing alone do not detect swaps.
            nearby=[j for j in range(max(0,i-3),min(n,i+4)) if j!=i]
            best,match=min((l1(one,src[j][yb]),j) for j in nearby)
            diff=losses[-1]-best
            if losses[-1]>=P['order_min_MAE'] and diff>P['order_margin'] and best<P['order_max_ratio']*losses[-1]:
                b.add('ORDER_MISMATCH',i,dict(best_f=match+a.first,expected_cost=rr(losses[-1]),best_cost=rr(best)))
            if best-losses[-1]<.15: ambiguous+=1
            alts.append([match+a.first,rr(best)])
        else: alts.append([-1,0])
        # The protected center is common even if a card or title is on screen.
        delta=one.mean(axis=(1,2))-true.mean(axis=(1,2))
        if abs(delta[0])>P['flash_Y'] or max(abs(delta[1:]))>P['flash_UV']:
            b.add('YUV_DRIFT',i,[rr(v) for v in delta])
        if i==0: continue
        d=totals[i]-totals[i-1]; src_d=ref[i]-ref[i-1]
        if not cut[i] and (abs(d[0])>=P['jump_Y'] or max(abs(d[1:]))>=P['jump_UV']):
            inherited=bool(max(abs(src_d-d))<3.)
            b.add('SOURCE_JUMP' if inherited else 'UNMARKED_JUMP',i,dict(dYUV=[rr(x) for x in d],source=[rr(x) for x in src_d]),'REVIEW' if inherited else 'FAIL')
        if cut[i] or i+1==n or cut[i+1]: continue
        def impulse(x):
            x1=x[i]-x[i-1]; x2=x[i]-x[i+1]
            return np.where(x1*x2>0,np.minimum(abs(x1),abs(x2)),0)
        imp=impulse(totals)
        if imp[0]>=P['flash_Y'] or max(imp[1:])>=P['flash_UV']:
            inherited=bool(max(abs(impulse(ref)-imp))<3)
            b.add('SOURCE_FLASH' if inherited else 'FLASH',i,dict(impulse_YUV=[rr(x) for x in imp]),'REVIEW' if inherited else 'FAIL')
        affected=((impulse(blocks)>P['block_jump']) & (abs(blocks[i-1]-blocks[i+1])<P['block_return']) &
                  (impulse(originals)<P['block_jump']/2))
        if int(affected.sum())>=P['block_minimum']:
            b.add('LOCAL_FLASH',i,dict(blocks=int(affected.sum()),first_yx=list(map(int,np.argwhere(affected)[0]))))
        events.append([i,abs(d[0]),max(abs(d[1:])),imp[0],max(imp[1:])])
    def peak(k):
        if not events:return None
        e=max(events,key=lambda v:v[k])
        return dict(f=e[0]+a.first,tc=tc(e[0]+a.first),value=rr(e[k]))
    result=dict(full_grid=[GW,GH],compared_grid_rows=[left,high],shots=int(cut.sum())+1,
                cut_frames=[int(i)+a.first for i in np.where(cut)[0]],frames_tested_for_impulse=len(events),
                dark_fraction_max=rr(dark.max()),darkest_f=int(dark.argmax())+a.first,
                longest_near_still_while_reference_moves=frz_max,ambiguous_neighbours=ambiguous,
                center_YUV_MAE=stats(losses),center_Y_motion=stats(motion),source_Y_motion=stats(ref_motion),
                within_shot_peak_dY=peak(1),within_shot_peak_dUV=peak(2),peak_flash_Y=peak(3),peak_flash_UV=peak(4))
    audit=[[a.first+i,rr(totals[i,0]),rr(totals[i,1]),rr(totals[i,2]),rr(losses[i]),rr(motion[i]),rr(ref_motion[i]),*alts[i]] for i in range(n)]
    return result,audit
def corr(x,y):
    return float(np.sum(x*y,dtype=np.float64)/(np.sqrt(np.sum(x*x,dtype=np.float64)*np.sum(y*y,dtype=np.float64))+1e-19))
def rms(x): return np.sqrt(np.mean(x*x,dtype=np.float64))
def lag(x,y,m):
    """Best positive lag means delivery is late. Compare a fixed-width reference to all sliding windows."""
    X=x[m:-m].astype(float)
    Y=y.astype(float)
    k=len(X); fft=1<<(len(Y)+k-1).bit_length()
    points=np.fft.irfft(np.fft.rfft(X[::-1],fft)*np.fft.rfft(Y,fft),fft)[k-1:k+2*m]
    power=np.r_[0.,np.cumsum(Y**2)]
    r=points/np.sqrt(np.maximum(1e-27,(power[k:]-power[:-k])*np.sum(X*X)))
    j=int(np.argmax(r))
    return j-m,float(r[m]),float(r[j])

def runs(mask):
    on=np.concatenate(([False],mask,[False])).astype(np.int8); di=np.diff(on)
    return [(int(a),int(b)) for a,b in zip(np.where(di==1)[0],np.where(di==-1)[0])]
def sound(a,master,out,b):
    check(len(master)==len(out)==a.n*SPF,'unequal clip audio reference')
    # 5 ms RMS with 2.5 ms hop, including the final partial interval.
    hop=120
    windows=np.arange(0,len(out),hop); ends=np.minimum(windows+2*hop,len(out))
    def levels(x):
        s=np.vstack((np.zeros((1,2)),np.cumsum(x*x,axis=0,dtype=np.float64)))
        return db(np.sqrt(np.maximum((s[ends]-s[windows])/(ends-windows)[:,None],0.)))
    mx=levels(master); ox=levels(out)
    channels=[]; lagrows=[]
    for ch in [0,1]:
        x=master[:,ch]; y=out[:,ch]
        cc=corr(x,y); level=float(db(rms(y))-db(rms(x)))
        quiet=ox[:,ch]<P['silence_db']; active=mx[:,ch]>P['ref_active_db']
        low=(mx[:,ch]-ox[:,ch])>P['drop_db']
        for first,end in runs((quiet|low)&active):
            b.add('AUDIO_DROPOUT',windows[first]//SPF,dict(channel=ch,sample=a.first*SPF+int(windows[first]),
                  end_exclusive=a.first*SPF+int(ends[end-1]),min_dBFS=rr(ox[first:end,ch].min()),max_drop_dB=rr((mx-ox)[first:end,ch].max())))
        if cc<P['min_audio_corr'] or abs(level)>P['max_level_delta_db']:
            b.add('AUDIO_DIFFERENCE',0,dict(channel=ch,correlation=rr(cc),gain_dB=rr(level)))
        peak=int(np.argmax(abs(y-x)))
        last_ref=np.flatnonzero(abs(x)>10**(P['silence_db']/20))
        last_out=np.flatnonzero(abs(y)>10**(P['silence_db']/20))
        channels.append(dict(ref_rms_dBFS=rr(db(rms(x))),rms_dBFS=rr(db(rms(y))),sample_peak_dBFS=rr(db(np.max(np.abs(y)))),
                   ref_correlation=rr(cc),gain_dB=rr(level),snr_dB=rr(db(rms(x))-db(rms(y-x))),
                   max_error_sample=peak+a.first*SPF,max_error_tc=tc(peak//SPF+a.first),
                   last_active_ref_sample=int(last_ref[-1])+a.first*SPF if len(last_ref) else None,
                   last_active_sample=int(last_out[-1])+a.first*SPF if len(last_out) else None,
                   error_peak_abs=rr(np.max(abs(y-x))),opposite_correlation=rr(corr(master[:,1-ch],y)),
                   quiet_intervals_samples=[[int(windows[i])+a.first*SPF,int(ends[j-1])+a.first*SPF] for i,j in runs(quiet)]))
    # Single-channel slips are not necessarily apparent after summing stereo.
    for start in range(0,len(out),HZ//2):
        end=min(len(out),start+HZ//2)
        if end-start<8000: start=max(0,end-HZ//2)
        result=[int(start+a.first*SPF),int(end+a.first*SPF)]
        for c in range(2):
            x=master[start:end,c]; y=out[start:end,c]
            offset,zero,best=lag(x,y,min(2400,len(x)//4)); result.extend([offset,rr(zero),rr(best)])
            active=float(db(rms(x)))>P['ref_active_db']
            if active and abs(offset)>P['max_lag'] and best-zero>P['min_lag_gain'] and best>P['min_lag_corr']:
                b.add('AUDIO_SHIFT',start//SPF,dict(channel=c,lag_samples=offset,zero=rr(zero),best=rr(best)))
            if active and corr(x,y)<.92: b.add('AUDIO_LOCAL_ERROR',start//SPF,dict(channel=c,correlation=rr(corr(x,y))))
        lagrows.append(result)
    mid=out.mean(axis=1); side=(out[:,0]-out[:,1])*.5
    sideRef=(master[:,0]-master[:,1])*.5
    if db(rms(sideRef))>-65 and (abs(db(rms(side))-db(rms(sideRef)))>2 or corr(sideRef,side)<.90):
        b.add('STEREO_FIELD',0,dict(side_corr=rr(corr(sideRef,side)),side_delta_db=rr(db(rms(side))-db(rms(sideRef)))))
    return dict(channels=channels,mid_peak_dBFS=rr(db(np.max(np.abs(mid)))),side_corr=rr(corr(sideRef,side)),
                side_minus_mid_dB=rr(db(rms(side))-db(rms(mid))),lag_windows=len(lagrows),
                worst_abs_lag_samples=max(abs(r[c]) for r in lagrows for c in (2,5)),
                zero_lag_windows=sum(r[2]==r[5]==0 for r in lagrows),columns=['start','end_exclusive','lag_L','zero_r_L','best_r_L','lag_R','zero_r_R','best_r_R'],lags=lagrows)
def loudness(p):
    _,log=ff(['-i',p,'-vn','-af','ebur128=peak=true:framelog=verbose','-f','null','-'])
    row=log.rsplit('Summary:',1)[-1]
    def get(k): return rr(float(re.search(k+r':\s+([-0-9.]+)',row)[1]))
    return dict(I_LUFS=get('I'),LRA_LU=get('LRA'),true_peak_dBTP=get('Peak'))
def analyse(a,src,master,clock,path,titled):
    identification=sig(path)
    b=Problems(a.first)
    band=roi(a,titled)
    timing=track_clock(path) if path.suffix.lower() in ('.mp4','.mov','.m4v') else None
    if timing and (timing['video']*FPS!=timing['timescale']*a.n or timing['audio']*FPS!=timing['timescale']*a.n):
        b.add('TRACK_DURATION',a.n-1,timing)
    g,tb,rows,info,color=grid(a,path)
    if any(x['matrix']!='bt709' or x['range']!='tv' for x in color):
        b.add('COLOR_MATRIX',0,color)
    if len(color)>1: b.add('COLOR_METADATA_CHANGE',0,color)
    video=validate_frames(a,g,tb,rows,b)
    video['stream']=info; video['color']=color
    motion,details=transitions(a,src,g,clock,band,b)
    arr=native(a,path,band)
    loss=quality(a,arr,band,b)
    audio,astream,packets=pcm(path)
    padding=len(audio)-SPF*a.n
    if not (padding==0 or (timing and 0<padding<1024 and timing['audio']*FPS==a.n*timing['timescale'] and 'aac' in astream)):
        b.add('AUDIO_COUNT',a.n-1,dict(samples=len(audio),expected=SPF*a.n))
    if len(audio)<SPF*a.n:
        audio=np.pad(audio,((0,-padding),(0,0)))
    audio=audio[:SPF*a.n]
    aqa=sound(a,master,audio,b)
    aqa.update(stream=astream,packets=packets,decoded_samples=SPF*a.n+padding,tail_padding=padding,
               compared_samples=len(audio),PCM_f32le_SHA256=digest(audio.tobytes()),meter=loudness(path))
    for i,item in enumerate(details):
        item.extend([rr(arr[i,1]),rr(arr[i,2]),rr(arr[i,7]),rr(arr[i,8]) if i else None,rr(arr[i,9]) if i+1<a.n else None,int(rows[i][1]),int(rows[i][2]),rows[i][-1]])
    check(sig(path)==identification,'video changed during inspection')
    status='FAIL' if any(r['level']=='FAIL' for r in b.items) else ('REVIEW' if b.items else 'PASS')
    return dict(**identification,titled=titled,status=status,iso_tracks=timing,video=video,
                motion=motion,compression=loss,audio=aqa,**b.reduce(),columns=['f','Y','U','V','YUV_MAE','Y_motion','CGI_Y_motion',
                'closest_other_f','closest_other_MAE','psnr_dB','ssim','mse_Y','mse_Y_prior_ref','mse_Y_next_ref','pts','duration','plane_checksums'],frames=details)
def base(a):
    meta,clock=readsrc(a)
    reference=grid(a)
    master,codec,packets=pcm(a.mix)
    check(0<=a.mix_origin<=a.first,'mix must cover the start of this interval')
    check(len(master)>=(a.last+1-a.mix_origin)*SPF,'mix is shorter than required clock')
    meta.update(mix_origin=a.mix_origin,mix_audio=codec,mix_packets=packets,mix_samples=len(master),mix_meter=loudness(a.mix))
    return meta,reference,master[(a.first-a.mix_origin)*SPF:(a.last+1-a.mix_origin)*SPF],clock
def options():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True,help='CGI directory, %%05d.jpg or PNG and records/')
    p.add_argument('--manifest',type=Path,help='render manifest, defaults to SOURCE/previz.json')
    p.add_argument('--clock',required=True,type=Path)
    p.add_argument('--mix',required=True,type=Path)
    p.add_argument('--mix-manifest',type=Path)
    p.add_argument('--mix-origin',type=int,default=0,help='global frame at the start of the reference WAV')
    p.add_argument('--first',type=int,default=0)
    p.add_argument('--last',type=int,help='inclusive global frame')
    p.add_argument('--safe',type=float,nargs=2,metavar=('TOP','BOTTOM'),help='fractional vertical bounds, titled footage only')
    p.add_argument('--clean',action='append',type=Path,default=[])
    p.add_argument('--titled',action='append',type=Path,default=[])
    p.add_argument('--out',type=Path,required=True)
    return p
def run(a):
    check(a.clean or a.titled,'specify --clean and/or --titled')
    if a.manifest is None: a.manifest=a.source/'previz.json'
    ffver=subprocess.check_output([FF,'-version'],text=True).splitlines()[0]
    meta,src,master,clock=base(a)
    records=[]
    for mode,paths in ((False,a.clean),(True,a.titled)):
        for path in paths:
            print(f'checking {path}',file=sys.stderr,flush=True)
            try: record=analyse(a,src,master,clock,path,mode)
            except (OSError,ValueError,IndexError,TypeError,struct.error) as ex:
                record=dict(name=path.name,status='FAIL',titled=mode,decoder_error=str(ex))
            print(path.name,record['status'],record.get('counts',record.get('decoder_error')),file=sys.stderr,flush=True)
            records.append(record)
    check(all(meta[k]==v for k,v in readsrc(a)[0].items()),'source or metadata changed during inspection')
    state='FAIL' if any(r['status']=='FAIL' for r in records) else ('REVIEW' if any(r['status']=='REVIEW' for r in records) else 'PASS')
    return dict(version=1,script_sha256=sha(__file__),ffmpeg=ffver,numpy=np.__version__,status=state,
                rate=[FPS,HZ,SPF],thresholds=P,reference=meta,deliveries=records)
def main():
    a=options().parse_args()
    check(a.out.suffix=='.json' and not a.out.exists(),'--out must name a new JSON report')
    try: result=run(a)
    except Exception as ex: result=dict(status='FAIL',invalid_input=str(ex))
    with a.out.open('x',encoding='utf-8') as f: f.write(json.dumps(result,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n')
    print(result['status'],a.out,result.get('invalid_input',''))
    return {'PASS':0,'REVIEW':2,'FAIL':1}[result['status']]
if __name__=='__main__': sys.exit(main())
