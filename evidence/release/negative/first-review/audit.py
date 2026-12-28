#!/usr/bin/env python3
"""Independent QA of the frozen 3456-frame 4K negative B. No timeline or renderer calls."""
import argparse,csv,hashlib,json,math,re,subprocess,struct,time
from pathlib import Path
from collections import Counter
from itertools import groupby
import numpy as np
from PIL import Image,ImageDraw
N=3456
STAMP='9e8ba111ec426c673bb5058e2d16e21f4ceec03f79efb8206d42d62ba7b19a6e'
CLOCK='cb4485a63d90f67bc4b173a4db94fdef9a287fe185b70b8a8a54d4612ab9f813'
SIZE=(3840,2160)
THRESHOLDS=dict(dark_y=24,dark_fraction=.985,bright_y=227,bright_fraction=.985,jump_y=18,jump_uv=10,flash_y=12,flash_uv=8,
                local_jump=40,local_return=8,local_count=3,occlusion_dY=34,flat_max_sd=6,flat_min_shift=.20,
                adjacent_swap_min=1.0,adjacent_swap_ratio=.68,near_still_y=.070,near_still_count=5)
def need(ok,reason):
    if not ok: raise ValueError(reason)
def digest(buf):return hashlib.sha256(buf).hexdigest()
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for p in iter(lambda:f.read(2**20),b''):h.update(p)
    return h.hexdigest()
def tc(f):return f'{f//86400:02d}:{(f//1440)%60:02d}:{(f//24)%60:02d}:{f%24:02d}'
def load(p):return json.loads(p.read_text())
def rnd(x):return round(float(x),6)
def mark(f):return dict(f=int(f),tc=tc(int(f)))
def signature(d):return digest(json.dumps(d,separators=(',',':')).encode())
def blocks(indices):
    ans=[]
    for _,g in groupby(enumerate(indices),lambda x:int(x[1])-x[0]):
        seq=[int(i) for j,i in g]
        ans.append([seq[0],seq[-1]])
    return ans
def source(a):
    manifest=a.source/'negative-v2.json'; table=a.root/'.cache/conform/frames.csv'
    need(sha(manifest)==STAMP and sha(table)==CLOCK,'unannounced negative or frame table')
    data=load(manifest)
    with table.open() as f:clock=list(csv.DictReader(f))
    need(data['status']=='PASS' and data['requested']==len(data['rows'])==len(clock)==N,'negative incomplete')
    need(data['settings']['samples']==4 and data['settings']['clock']==24,'sample count or fps')
    seq=[]; cams=[]; loaded=[]; total=0; unique=set(); patch=[]; read_receipts=hashlib.sha256()
    for f,(line,r) in enumerate(zip(data['rows'],clock)):
        i,sol,shot,h,nb,ms=line
        receipt=(a.source/'records'/f'{f:05d}.json').read_bytes()
        read_receipts.update(receipt)
        rd=json.loads(receipt)
        need((i,str(i),sol,shot)==(f,r['frame'],int(r['sol']),r['shot']),f'frame clock disagreement {f}')
        need((rd['f'],rd['sol'],rd['shot'],rd['frameTime'],rd['target'],rd['sha256'],rd['bytes'])==(f,sol,shot,tc(f),r['id'],h,nb),f'receipt mismatch f{f}')
        need((rd['width'],rd['height'])==SIZE and rd['verified'] is True and r['tc']==tc(f),f'unverified exposure f{f}')
        need(rd['crew']==int(r['people']) and rd['modules']==int(r['modules']),f'roster f{f}')
        if f:
            prev=clock[f-1]
            need(sol-int(prev['sol']) in (0,1),f'sol skip f{f}')
            if sol==int(prev['sol']):need(rd['phase']>loaded[-1]['phase'],f'reversed time f{f}')
        cam=rd['cam']
        for k,v in zip(('x','y','z','tx','ty','tz','lens_mm','fstop','phase'),[*cam['eye'],*cam['at'],cam['mm'],cam['aperture'],rd['phase']]):
            need(abs(float(r[k])-v)<5.1e-7,f'camera or phase mismatch f{f} {k}')
        p=a.source/f'{i:05d}.png'
        blob=p.read_bytes()
        need(blob[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',blob[16:26])==(*SIZE,8,6),f'not native RGBA8 f{f}')
        need(len(blob)==nb and digest(blob)==h,f'PNG replaced f{f}')
        total+=nb
        need(h not in unique,f'repeated PNG f{f}')
        unique.add(h)
        if rd['utc']>=data['started']:patch.append(f)
        loaded.append(rd);seq.append([i,h,rd['key']]);cams.append(cam)
    need(total==data['bytes'] and signature(seq)==data['sequenceSHA256'],'wrong order or sequence checksum')
    need(set(int(x['sol']) for x in clock)==set(range(1,1001)),'missing day')
    need(len(patch)==data['created'],'new plates count')
    # Compare the frozen film scripts, do not call any production engine or simulator.
    film={p:sha(a.root/p)==h for p,h in data['inputSha256'].items() if p.startswith('film/')}
    need(all(film.values()),'changed film scripts')
    cuts=[i for i in range(1,N) if clock[i]['shot']!=clock[i-1]['shot']]
    sections=[i for i in range(1,N) if cams[i]['section']!=cams[i-1]['section']]
    info=dict(name=manifest.name,sha256=STAMP,clock=CLOCK,sequence=signature(seq),receipts=read_receipts.hexdigest(),bytes=total,
              png=len(unique),rgba8=True,size=SIZE,days=1000,frame_order=True,films=film,amended=blocks(patch),
              cut_count=len(cuts),section_changes=sections,sections_inside_shot=sorted(set(sections)-set(cuts)),
              exposure_counts=dict(Counter(str(x['exposures']) for x in loaded)))
    return clock,loaded,cuts,sections,info
def decode(a):
    args=['ffmpeg','-nostdin','-v','info','-nostats','-xerror','-hide_banner','-filter_threads','3','-threads','6','-err_detect','crccheck+explode',
        '-framerate','24','-start_number','0','-i',str(a.source/'%05d.png'),'-vf',
        'showinfo,scale=320:180:flags=area:out_range=tv:out_color_matrix=bt709,format=yuv444p',
        '-fps_mode','passthrough','-frames:v',str(N),'-f','rawvideo','-']
    run=subprocess.run(args,capture_output=True)
    err=run.stderr.decode('utf-8','replace')
    need(run.returncode==0,'FFmpeg decode error '+err[-700:])
    raw=np.frombuffer(run.stdout,np.uint8).reshape(-1,3,180,320)
    stamps=re.findall(r'\] n:\s*(\d+) pts:\s*(-?\d+) pts_time:\S+\s+duration:\s*(-?\d+).*? fmt:(\S+).*?s:(\d+)x(\d+) i:(\S+).*?checksum:([A-F0-9]+)',err)
    need('config in time_base: 1/24, frame_rate: 24/1' in err,'unexpected frame timebase')
    need(len(raw)==N==len(stamps),f'incomplete image decode {len(raw)}/{len(stamps)}')
    ids=[]
    for i,(n,pts,dur,fmt,w,h,scan,c) in enumerate(stamps):
        need((int(n),int(pts),dur,fmt,w,h,scan)==(i,i,'1','rgba','3840','2160','P'),f'bad exposure f{i}')
        ids.append(c)
    pairs=[(ids[i],digest(raw[i].tobytes())) for i in range(N)]
    need(len(set(pairs))==N,'repeat decoded image')
    return raw,ids,dict(planes='rgba8',full_raster_checksums_unique=len(set(ids)),unique_with_area_grid=len(set(pairs)),
                       fingerprint=signature(pairs),time_base='1/24',start=0,last=N-1,return_code=run.returncode)
def mae(a,b):return float(abs(a.astype(np.int16)-b).mean())
def scene(g,breaks,allowed,coarse=True):
    """No render receipts involved. Works for the real grid and copied/injected raw observations."""
    n=len(g);T=THRESHOLDS; cuts=set(breaks); allow=set(allowed); issues=[]
    def note(k,i,hard=False,**extra):issues.append(dict(kind=k,**mark(i),level='FAIL' if hard else 'REVIEW',**extra))
    centers=g.mean((2,3));luma=g[:,0]
    tiles=luma.reshape(n,18,10,32,10).mean(axis=(2,4))
    # 32x18 block means and central flatness for external occlusion or a stuck cover.
    middle=luma[:,45:135,80:240]
    flat=middle.std(axis=(1,2))
    previous={}; dark=[];white=[];dY=[];dUV=[];impulse=[];impc=[];local=[];motion=[];edge=[];aff=[];turn=[]
    for i,pic in enumerate(luma):
        key=digest(g[i].tobytes())
        if key in previous:note('same_grid',i,True,prior=previous[key])
        previous[key]=i
        dark.append(float((pic<=T['dark_y']).mean()));white.append(float((pic>=T['bright_y']).mean()))
        if dark[-1]>=T['dark_fraction']:note('black',i,True)
        if white[-1]>=T['bright_fraction']:note('white',i,True)
        d=centers[i]-centers[i-1] if i else np.zeros(3)
        dY.append(float(d[0]));dUV.append(float(max(abs(d[1:]))))
        motion.append(mae(pic,luma[i-1]) if i else 0.)
        edge.append((mae(pic[:,1:],pic[:,:-1])+mae(pic[1:],pic[:-1]))/2)
        center=middle[i];frac=float(np.mean((center<=T['dark_y'])|(center>=T['bright_y'])))
        aff.append(frac)
        if i and i not in cuts:
            if abs(dY[i])>=T['jump_y'] or dUV[i]>=T['jump_uv']:
                note('section' if i in allow else 'jump',i,Y=rnd(dY[i]),UV=rnd(dUV[i]))
            if ((frac-aff[-2]>=T['flat_min_shift'] and flat[i]<=T['flat_max_sd']) or
                (flat[i]<=T['flat_max_sd'] and flat[i-1]>2*T['flat_max_sd'] and abs(center.mean()-middle[i-1].mean())>T['occlusion_dY'])):
                note('center_cover',i,True,flat=rnd(flat[i]))
        if i==0 or i+1>=n or i in cuts or i+1 in cuts:
            impulse.append(0.);impc.append(0.);local.append(0);turn.append(0.);continue
        def pulse(x):
            a=x[i]-x[i-1];b=x[i]-x[i+1]
            return np.where(a*b>0,np.minimum(abs(a),abs(b)),0.)
        jump=pulse(centers)
        impulse.append(float(jump[0]));impc.append(float(max(jump[1:])))
        if impulse[-1]>=T['flash_y'] or impc[-1]>=T['flash_uv']:note('flash',i,True,Y=rnd(impulse[-1]),UV=rnd(impc[-1]))
        mask=(pulse(tiles)>T['local_jump']) & (abs(tiles[i+1]-tiles[i-1])<T['local_return'])
        count=int(mask.sum());local.append(count)
        if count>=T['local_count']:note('patch',i,False,tiles=count,first_yx=list(map(int,np.argwhere(mask)[0])))
        # A single wrong frame usually makes both edges larger than the skip.
        m1=motion[i];m2=mae(pic,luma[i+1]);skip=mae(luma[i+1],luma[i-1])
        turn.append((min(m1,m2)-skip)/max(.05,min(m1,m2)))
        coarse_left=float(abs(tiles[i]-tiles[i-1]).mean())
        coarse_right=float(abs(tiles[i]-tiles[i+1]).mean())
        coarse_skip=float(abs(tiles[i-1]-tiles[i+1]).mean())
        m0=min(coarse_left,coarse_right)
        if min(m1,m2)>5 and turn[-1]>.65:note('single_spike',i,False,relative=rnd(turn[-1]),scale='pixels')
        elif coarse and m0>5 and coarse_skip<.35*m0:
            note('single_spike',i,False,relative=rnd(1-coarse_skip/m0),scale='tiles')
    for a,b in blocks([i for i in range(1,n) if motion[i]<T['near_still_y'] and i not in cuts and i not in allow]):
        if b-a+1>=T['near_still_count']:note('near_still',a,False,last=b)
    gains=[]
    for i in range(1,n-2):
        if any(f in cuts or f in allow for f in (i,i+1,i+2)):continue
        current=motion[i]+motion[i+2]
        exchanged=mae(luma[i-1],luma[i+1])+mae(luma[i],luma[i+2])
        dist=lambda a,b:float(abs(tiles[a]-tiles[b]).mean())
        prior=dist(i-1,i)+dist(i+1,i+2);alt=dist(i-1,i+1)+dist(i,i+2)
        if current-exchanged>T['adjacent_swap_min'] and exchanged<current*T['adjacent_swap_ratio']:
            note('pair_swap',i,False,other=i+1,observed=rnd(current),reordered=rnd(exchanged),scale='pixels')
        elif coarse and prior-alt>T['adjacent_swap_min'] and alt<prior*T['adjacent_swap_ratio']:
            note('pair_swap',i,False,other=i+1,observed=rnd(prior),reordered=rnd(alt),scale='tiles')
        gains.append([rnd(current-exchanged),i])
    measurements=dict(Y=centers[:,0],U=centers[:,1],V=centers[:,2],dY=dY,dUV=dUV,impulseY=impulse,impulseUV=impc,
                      flash_tiles=local,motion=motion,edge=edge,black=dark,white=white,central_extreme=aff,central_sd=flat,spike=turn)
    return issues,measurements,sorted(gains,reverse=True)[:8]
def challenge(g):
    cases=[]
    def expect(case,fn,k,f):
        v=g[32:72].copy()
        fn(v)
        flags,_,_=scene(v,[],[])
        original=scene(v,[],[],False)[0]
        matched=next((r for r in flags if r['kind']==k and r['f']==f),None)
        if k is None:ok=not flags
        else:ok=matched is not None
        cases.append(dict(case=case,hit=ok,first_pass_hit=(not original if k is None else any(r['kind']==k and r['f']==f for r in original)),expected=k,global_f=None if f is None else f+32,detector_local=matched,counts=dict(Counter(r['kind'] for r in flags))))
    def fill(v,n):v[14,0]=n;v[14,1:]=128
    def repeat(v):v[14]=v[13]
    def foreign(v):v[14]=g[2699]
    def hold(v):v[14:21]=v[13]
    def swap(v):v[[14,15]]=v[[15,14]]
    def fade(v):v[14,0]=np.clip(v[14,0].astype(int)+48,16,235)
    def uv(v):v[14,2]=np.clip(v[14,2].astype(int)+44,16,240)
    def patch(v):v[14,0,70:110,120:190]=235
    def block(v):v[14:17,0,45:135,80:240]=16
    expect('control',lambda v:None,None,None)
    expect('black',lambda v:fill(v,16),'black',14)
    expect('white',lambda v:fill(v,235),'white',14)
    expect('repeat',repeat,'same_grid',14)
    expect('freeze',hold,'near_still',14)
    expect('reorder',swap,'pair_swap',14)
    expect('foreign',foreign,'single_spike',14)
    expect('luma_flash',fade,'flash',14)
    expect('chroma_flash',uv,'flash',14)
    expect('bright_patch',patch,'patch',14)
    expect('center_cover',block,'center_cover',14)
    return cases
def img(g):
    y=g[0].astype(np.float32)-16;u=g[1].astype(np.float32)-128;v=g[2].astype(np.float32)-128
    rgb=np.stack((1.16438*y+1.79274*v,1.16438*y-.21325*u-.53291*v,1.16438*y+2.11240*u),axis=-1)
    return Image.fromarray(np.clip(rgb,0,255).astype('u1'))
def sheet(g,frames,out,cols,width):
    height=width*9//16
    pics=Image.new('RGB',(cols*(width+2),math.ceil(len(frames)/cols)*(height+16)),(20,20,23))
    pen=ImageDraw.Draw(pics)
    for j,f in enumerate(frames):
        x=j%cols*(width+2);y=j//cols*(height+16)
        p=img(g[f])
        if p.width!=width:p=p.resize((width,height),Image.Resampling.LANCZOS)
        pics.paste(p,(x,y));pen.text((x+3,y+height),f'f{f:04d}     {tc(f)}',fill='white')
    pics.save(out,quality=92,subsampling=0)
def story(g,cuts,s,frames,folder):
    for st in range(0,N,288):
        sheet(g,list(range(st,st+288,3)),folder/f'overview-{st:04d}.jpg',8,184)
    for j in range(0,len(cuts),12):
        frameset=[i+off for i in cuts[j:j+12] for off in (-2,-1,0,1)]
        sheet(g,frameset,folder/f'joins-{j:02d}.jpg',4,240)
    for a,b,name in [(495,551,'07B'),(2904,2946,'37A'),(239,286,'04'),(2208,2255,'28C')]:
        sheet(g,range(a,b+1),folder/f'patch-{name}.jpg',6,216)
    choices=[]
    for n,row in enumerate(frames):
        if row['kind'] in ['section','near_still','same_grid']:continue
        f=row['f']
        if all(abs(f-j)>3 for j in choices):choices.append(f)
    for j in range(0,min(len(choices),72),12):
        fs=[f+k for f in choices[j:j+12] for k in (-2,-1,0,1,2) if 0<=f+k<N]
        sheet(g,fs,folder/f'suspect-{j:02d}.jpg',5,208)
    flagged=sorted({q['f'] for q in frames}|{q['other'] for q in frames if 'other' in q})
    for j in range(0,len(flagged),48):sheet(g,flagged[j:j+48],folder/f'flags-{j:03d}.jpg',6,224)
    return choices
def summarize(g,d,clock,cams,cuts,sections):
    summaries=[];indices=np.arange(N)
    starts=[0]+cuts
    for lo,end in zip(starts,cuts+[N]):
        r=clock[lo]
        cs=np.array([v['cam']['eye'] for v in cams[lo:end]])
        shift=np.linalg.norm(np.diff(cs,axis=0),axis=1)
        summaries.append(dict(first=lo,last=end-1,shot=r['shot'],id=r['id'],rig=r['rig'],n=end-lo,
             subjects=[clock[lo]['sol'],clock[end-1]['sol']],movement_m=rnd(shift.sum()),step_peak_m=rnd(shift.max()),
             camera_step_f=int(lo+1+shift.argmax()),min_motion=rnd(min(d['motion'][lo+1:end])),
             median_motion=rnd(np.median(d['motion'][lo+1:end])),cut_mae=rnd(d['motion'][lo]),contrast_min=rnd(min(d['central_sd'][lo:end])),
             local_flash_peak=int(max(d['flash_tiles'][lo:end])),min_edge=rnd(min(d['edge'][lo:end])),
             raw_first_last_MAE=rnd(mae(g[lo,0],g[end-1,0]))))
    windows=[]
    for i in range(N-47):
        if any(i<j<i+48 for j in cuts):continue
        windows.append([rnd(np.mean(d['motion'][i+1:i+48])),i])
    def extreme(metric,lo=False,within=False):
        ix=[i for i in indices if i and (not within or i not in cuts)]
        j=(min if lo else max)(ix,key=lambda v:d[metric][v] if metric=='spike' else abs(d[metric][v]))
        return dict(**mark(j),value=rnd(d[metric][j]))
    stats={k:extreme(k,lo=k in ('central_sd','edge'),within=True) for k in ['dY','dUV','impulseY','impulseUV','motion','central_sd','central_extreme','edge','black','white','flash_tiles','spike']}
    return summaries,dict(peaks=stats,quietest_48=min(windows),busiest_48=max(windows))
def extra(g,clock,cams,a):
    unit=g[216:288]
    y,x=np.indices((180,320));theta=np.arctan2(y-90,x-145);r=np.hypot(y-90,x-145)
    measures=[];counts=[]
    for Y,U,V in unit:
        mask=(Y>=70)&(U<93)&(V>130)&(V<190)&(r>52)&(r<130)
        counts.append(int(mask.sum()))
        measures.append(np.angle(np.exp(1j*theta[mask]).mean()))
    degrees=np.rad2deg(np.unwrap(measures))
    transitions=np.diff(degrees)
    terms=unit[:,0].reshape(72,18,10,32,10).mean((2,4))
    power=abs(np.fft.rfft((terms-terms.mean(0))*np.hanning(72)[:,None,None],axis=0))**2
    tone=power.sum((1,2));band=tone[3:].sum()
    fan=dict(first=216,last=287,minimum_gold_pixels=min(counts),gold_azimuth_degrees=[rnd(v) for v in degrees],
        step_min_deg=rnd(transitions.min()),step_max_deg=rnd(transitions.max()),
        increasing_steps=int((transitions>0).sum()),dominant_hz=rnd((tone[3:].argmax()+3)*24/72),
        band6to7_over1hz=rnd(tone[18:22].sum()/band),method='32x18 tile luma, 72-frame centered Hann DFT, DC through 2/3 Hz excluded')
    paths=[];dropped=[]
    for contact in (2710,3080):
        path=[dict(f=i,phase=cams[i]['phase'],eye_y=cams[i]['cam']['eye'][1],aim_y=cams[i]['cam']['at'][1],
                   previous_MAE=rnd(mae(g[i,0],g[i-1,0]))) for i in range(contact,contact+6)]
        paths.append(path);dropped.append(np.diff([x['eye_y'] for x in path]))
    p=load(a.source/'pilot.json')
    current=load(a.source/'negative-v2.json')['rows']
    pilot_same=[r[0] for r in p['rows'] if r[3]==current[r[0]][3]]
    returns=dict(eyes=paths,matched_aim_and_phase=all((u['phase'],u['aim_y'])==(v['phase'],v['aim_y']) for u,v in zip(*paths)),
                 step_correlation=rnd(np.corrcoef(*dropped)[0,1]),prior_native_PNGs=len(pilot_same),
                 landing_witness=all(i in pilot_same for i in range(3080,3086)))
    return dict(rotor=fan,recoil=returns)
def main(a):
    a.output.mkdir(parents=True,exist_ok=True)
    t=time.monotonic()
    clock,cams,cuts,sections,info=source(a)
    print('native bytes, receipts and clock verified',info,'sec',round(time.monotonic()-t,1),flush=True)
    g,ids,pixels=decode(a)
    print('decoded',pixels,'sec',round(time.monotonic()-t,1),flush=True)
    flags,d,swaps=scene(g,cuts,sections)
    witness=extra(g,clock,cams,a)
    tests=challenge(g)
    print('self-test',[(z['case'],z['hit']) for z in tests],flush=True)
    counts=dict(Counter(z['kind'] for z in flags));print('flags',counts,flush=True)
    index=story(g,cuts,sections,flags,a.output)
    shots,stats=summarize(g,d,clock,cams,cuts,sections)
    print(stats,flush=True)
    status='FAIL' if any(v['level']=='FAIL' for v in flags) or any(not z['hit'] for z in tests) else 'REVIEW' if flags else 'PASS'
    rows=[[f,ids[f],cams[f]['shot'],cams[f]['sol']]+[rnd(a[f]) for a in d.values()] for f in range(N)]
    out=dict(status=status,script_sha256=sha(Path(__file__)),timing_s=rnd(time.monotonic()-t),thresholds=THRESHOLDS,
             source=info,decode=pixels,witness=witness,counts=counts,flags=flags,suspect_frames=index,tests=tests,shots=shots,
             features=stats,swap_hypotheses=swaps,columns=['f','rgba_adler32','shot','sol']+list(d),frames=rows)
    need(sha(a.source/'negative-v2.json')==STAMP and sha(a.root/'.cache/conform/frames.csv')==CLOCK,'source changed')
    (a.output/'audit.json').write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
    print(status,'sec',round(time.monotonic()-t,1),flush=True)
    return int(status=='FAIL')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('outputs/mars-colony-1000-days'))
    p.add_argument('--source',type=Path,default=Path('work/render/master'))
    p.add_argument('--output',type=Path,default=Path(__file__).resolve().parent)
    raise SystemExit(main(p.parse_args()))
