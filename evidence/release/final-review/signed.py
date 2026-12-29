#!/usr/bin/env python3
"""Release audit part 1. Full 24p programme, frozen receipts and audio, no application code."""
from pathlib import Path
import sys,re,csv,json,subprocess,hashlib,math,time
import numpy as np
from scipy import signal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'delivery'))
from pictures import proof,sha,must,tc,h,rd,ff,pcm24,options,save,pack,jsondata
from listening import floats,decode24,Q,SR,S,BLOCK,phase,peak_stats,loudness,gaps,discontinuity
ROOT=Path('outputs/mars-colony-1000-days')
HERE=Path(__file__).resolve().parent
TYPES={'release-hq':('prores','HQ','apch','yuv422p10le',3840,2160),
       'release-uhd':('hevc','Main 10','hvc1','yuv420p10le',3840,2160),
       'release-hd':('h264','High','avc1','yuv420p',1920,1080),
       'release-720':('h264','High','avc1','yuv420p',1280,720),
       'release-phone':('h264','High','avc1','yuv420p',1080,1920)}
def arguments():
    q=options();q.description=__doc__
    q.set_defaults(clock=ROOT/'.cache/conform-p05',audio=ROOT/'.cache/sound-p04')
    q.add_argument('--src',type=Path,default=Path('work/render/final'));q.add_argument('--upright',type=Path,default=Path('work/render/final-phone'))
    q.add_argument('--receipts',type=Path,default=ROOT/'evidence/release/print');q.add_argument('--media',type=Path,default=Path('work/render/print-final'))
    q.add_argument('--clean',type=Path,default=HERE/'latest/clean.json')
    return q
def cmp_source(a):
    master=jsondata(a.clean)
    must(master['status']=='PASS' and master['reference']['manifest']==proof(a.src/'delivery.json'),'clean audit mismatch')
    must(proof(a.clock/'frames.csv')==master['reference']['clock'] and proof(a.audio/'mix.wav')==master['reference']['mix'],'PCM or clock changed')
    return crossed(a,master['reference'],proof(a.clean))
def crossed(a,ref,prior=None):
    source=a.upright/'delivery.json'
    d=jsondata(source);rows=d['rows']
    must(d['status']=='PASS' and d['requested']==len(rows)==3456 and d['settings']['portrait'],'upright render receipt')
    clock=list(csv.DictReader((a.clock/'frames.csv').open(encoding='utf-8-sig')))
    portrait=list(csv.DictReader((a.clock/'portrait.csv').open(encoding='utf-8-sig')))
    must(len(clock)==len(portrait)==3456,'clock size')
    seen=[];chain=hashlib.sha256();total=0
    for j,(row,f,v) in enumerate(zip(rows,clock,portrait)):
        i,sol,shot,sig,size=row[:5];path=a.upright/f'{i:05d}.png'
        rc=jsondata(a.upright/'records'/f'{i:05d}.json')
        must(j==int(f['frame'])==int(v['frame'])==i==rc['f'] and rc['verified'] and tc(i)==f['tc']==rc['frameTime'],f'clock f{i}')
        must(sol==int(f['sol'])==int(v['sol'])==rc['sol'] and shot==v['shot']==f['shot']==rc['shot']and f['id']==rc['target'],f'identity f{i}')
        must((rc['width'],rc['height'])==(1080,1920) and abs(float(v['lens_mm'])-rc['cam']['mm'])<.00011 and abs(float(v['shiftX_mm'])-rc['cam'].get('shiftX',0))<.00011,f'portrait lens f{i}')
        b=path.read_bytes()
        must(len(b)==size==rc['bytes']and sig==h(b)==rc['sha256'],f'portrait bytes f{i}')
        seen.append([j,sig,rc['key']]);chain.update(f'{j} {sig}\n'.encode());total+=size
    must(len(set(z[1]for z in seen))==3456 and total==d['bytes']and pack(seen)==d['sequenceSHA256'],'portrait chain')
    return dict(clean_audit=prior,landscape=ref,portrait=dict(source=proof(source),bytes=total,clock=proof(a.clock/'portrait.csv'),plateListSha256=chain.hexdigest(),sequence=pack(seen)))
def rms(x):return np.sqrt(np.mean(np.square(x,dtype=np.float64)))
def cosine(x,y):return float(np.mean(x*y,dtype=np.float64)/max(1e-16,rms(x)*rms(y)))
def dbamp(r):return rd(20*math.log10(max(1e-12,float(r))))
def difference(x,y):
    # Compare each one-second programme interval against the master at +/- 1 frame.
    out=[];alerts=[]
    for t in range(144):
        a,b=t*SR,(t+1)*SR
        u=x[a:b];v=y[a:b]
        per=[]
        for k in range(2):
            xx=u[:,k].astype('f8');yy=v[:,k].astype('f8')
            cc=signal.correlate(yy,xx,mode='full',method='fft')[SR-1-2000:SR+2000]
            per.append([int(cc.argmax())-2000,rd(cosine(xx,yy)),dbamp(rms(xx)/max(1e-12,rms(xx-yy)))])
        out.append([t,dbamp(rms(u)),*per[0],*per[1]])
        if any(abs(z[0])>1 or z[1]<.96 for z in per)and rms(u)>1e-3:alerts.append(t)
    return dict(rms_delta=dbamp(rms(y)/rms(x)),snr_dB=dbamp(rms(x)/rms(y-x)),lr_corr=[rd(cosine(x[:,i],y[:,i]))for i in [0,1]],
            lagMaxAbs=max(max(abs(z[2]),abs(z[5]))for z in out),windowAlerts=alerts,
            columns=['second','reference_dBFS','lag_L_samples','rho_L','snr_L','lag_R_samples','rho_R','snr_R'],windows=out)
def check_audio(p,doc,x,xhash,pcm):
    if pcm:
        b,packets=pcm24(p);must(h(b)==xhash==doc['audioPCM24Sha256'],'decoded PCM mismatch')
        return dict(decoded_sha256=h(b),source_sha256=xhash,sample_frames=S,packets=packets,nonzero_channel_samples=0)
    b,log=ff(['-copyts','-i',p,'-map','0:a:0','-af','aformat=sample_fmts=fltp,ashowinfo','-f','f32le','-'])
    vv=re.findall(r'\] n:(\d+) pts:(-?\d+) .*? channels:(\d+) chlayout:(\S+) rate:(\d+) nb_samples:(\d+)',log);off=0
    for i,(idx,pts,ch,layout,sr,m) in enumerate(vv):
        must((int(idx),int(pts),ch,layout,sr)==(i,off,'2','stereo','48000'),f'AAC timestamp error {i}')
        off+=int(m)
    y=floats(b)
    must(off==len(y)==S and np.isfinite(y).all(),'decoded AAC length/padding')
    d=difference(x,y);l=loudness(p,'aformat=sample_fmts=fltp',y)
    return dict(decoded_f32le_sha256=h(b),source_sha256=xhash,sample_frames=off,packets=len(vv),delta=d,stereo=phase(y),levels=peak_stats(y),
        loudness=l,silence=gaps(y),discontinuity=discontinuity(y))
def check_one(a,name,reference,x,xhash,marks):
    r=a.receipts/(name+'.json');d=jsondata(r);p=a.media/d['file'];movie=proof(p)
    must(d['status']=='PASS' and not d['clean']and d['frames']==3456 and d['first']==0 and d['last']==3455 and d['fps']==24,'receipt mismatch')
    must(d['sha256']==movie['sha256']and movie['bytes']==d['bytes'],'changed since receipt')
    for n,b in [('frames.csv',a.clock),('portrait.csv',a.clock),('mix.wav',a.audio),('chapters.ffmeta',a.clock),('sections.json',a.clock),('identities.json',a.clock),('water-pair.json',a.clock)]:
        must(sha(b/n)==d['source'][n],f'reference mismatch {n}')
    expected=reference['portrait' if name=='release-phone' else 'landscape']['plateListSha256']
    must(d['plateListSha256']==expected,'source chain mismatch')
    q=json.loads(subprocess.check_output([a.probe,'-loglevel','error','-show_streams','-show_chapters','-of','json',p]))
    v=[s for s in q['streams']if s['codec_type']=='video'];s=[s for s in q['streams']if s['codec_type']=='audio']
    must(len(v)==len(s)==1,'stream count');v=v[0];s=s[0]
    info=lambda r,fields:{k:r.get(k,'unknown')for k in fields.split()}
    code,profile,tag,pixel,w,hh=TYPES[name]
    must((v['codec_name'],v['profile'],v['codec_tag_string'],v['pix_fmt'],v['width'],v['height'])==TYPES[name],'video profile')
    must((v['r_frame_rate'],v['avg_frame_rate'],v['sample_aspect_ratio'],int(v['nb_frames']))==('24/1','24/1','1:1',3456),'cadence')
    must((d['width'],d['height'])==(w,hh)and(v['color_range'],v['color_space'],v['color_transfer'],v['color_primaries'])==('tv','bt709','bt709','bt709'),'colour tags')
    pcm=code!='h264'
    must((s['codec_name'],s['channels'],s['sample_rate'])==('pcm_s24le'if pcm else'aac',2,'48000'),'audio stream')
    for stream in [v,s]:must(stream['time_base']=='1/48000'and stream['start_pts']==0 and stream['duration_ts']==S,'physical track duration')
    with p.open('rb')as src:must((b'colrnclc'if pcm else b'colrnclx')+bytes([0,1,0,1,0,1])in src.read(4194304),'colour atom')
    chapters=q['chapters'];must(len(chapters)==len(marks)==11,'chapters')
    mis=[]
    for (lo,hi,title),chapter in zip(marks,chapters):
        must(chapter['tags']['title']==title,'chapter title')
        mis.extend([abs(float(chapter[k])-int(t)/24)for k,t in [('start_time',lo),('end_time',hi)]])
    must(max(mis)<1e-6,'chapter offset')
    a1=check_audio(p,d,x,xhash,pcm)
    issues=[]
    if not pcm:
        if a1['delta']['windowAlerts']:issues.append('AAC block shift or low correlation')
        if a1['delta']['snr_dB']<20 or abs(a1['delta']['rms_delta'])>.4:issues.append('AAC output differs')
        if a1['loudness']['dBTP']>-1 or a1['levels']['rails']:issues.append('AAC peak')
        if a1['silence']['internal_max_samples']>BLOCK:issues.append('internal zero')
    return dict(movie=movie,receipt=proof(r),plateListSha256=expected,chapters=len(marks),chapter_error_us=rd(max(mis)*1e6),audio=a1,issues=issues,
                stream=info(v,'codec_name profile codec_tag_string width height sample_aspect_ratio pix_fmt field_order time_base nb_frames avg_frame_rate start_pts duration_ts bit_rate'),
                sound=info(s,'codec_name sample_rate channels duration_ts time_base nb_frames start_pts bit_rate'))
def run(a):
    before=time.monotonic();master=cmp_source(a);print('portrait plates certified',flush=True)
    b=pcm24(a.audio/'mix.wav')[0];xhash=h(b);x=decode24(b).astype(np.float32)/Q
    must(xhash==master['landscape']['pcm24'],'source PCM mismatch')
    marks=re.findall(r'TIMEBASE=1/24\s+START=(\d+)\s+END=(\d+)\s+title=([^\n\r]+)',(a.clock/'chapters.ffmeta').read_text())
    d=dict(status='PASS',checker=proof(Path(__file__)),sources=master,films={})
    for name in TYPES:
        r=check_one(a,name,master,x,xhash,marks)
        d['films'][name]=r
        print(name,r['issues'],r['audio'].get('delta',{}).get('snr_dB'),flush=True)
        if r['issues']:d['status']='REVIEW'
    d['seconds']=rd(time.monotonic()-before)
    return d
if __name__=='__main__':
    a=arguments().parse_args()
    must(not a.out.exists(),'new path')
    try:d=run(a)
    except Exception as exc:
        import traceback;traceback.print_exc();d=dict(status='FAIL',failure=str(exc))
    sys.exit(save(a.out,d))
