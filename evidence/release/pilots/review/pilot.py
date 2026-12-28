"""Verify native ProRes HQ 422 10-bit pilots. Run from workspace root with python3 -B."""
from pathlib import Path
import csv,hashlib,json,math,sys,time,subprocess
from types import SimpleNamespace
import numpy as np
W=Path(__file__).resolve().parent
sys.path.insert(0,str(W.parent/'distribution'))
import audit_media as q
R=Path('outputs/mars-colony-1000-days')
D=Path('work/render/master')
P=Path('work/render/pilot')
A=R/'.cache/sound'
C=R/'.cache/conform'
def ensure(value,msg):
    if not value: raise ValueError(msg)
def cmp422(a,path):
    # Keep ten-bit 4:2:2 throughout, no conversion of the decoded movie to 420 or 8 bit.
    crop='crop=3840:816:0:648'
    graph=(f'[0:v]trim=end_frame={a.n},{a.norm},{crop},split=4[a][b][c][d];'
           '[c]tpad=start=1:start_mode=clone[earlier];'
           '[d]trim=start_frame=1,setpts=PTS-STARTPTS[later];'
           f'[1:v]settb=1/24,setpts=N,format=yuv422p10le,{crop}[picture];'
           '[picture][a]psnr=shortest=1[x];[x][b]ssim=shortest=1,metadata=print:file=-:direct=1[matched];'
           '[matched][earlier]psnr=shortest=1,metadata=print:key=lavfi.psnr.mse.y:file=-:direct=1[tested];'
           '[tested][later]psnr=shortest=1,metadata=print:key=lavfi.psnr.mse.y:file=-:direct=1')
    raw,_=q.ff([*a.ref,'-i',path,'-filter_complex',graph,'-an','-frames:v',a.n,'-f','null','-'])
    lines=raw.decode().split('frame:')[1:]
    ensure(len(lines)==a.n*3-1,'native frame count')
    lines.sort(key=lambda t:int(t.split()[0]))
    table=[]
    for i in range(a.n):
        m=[]
        for s in lines[i*3:i*3+3]:
            ensure(int(s.split()[0])==i,'native order')
            m.append(dict(x.split('=',1) for x in s.splitlines()[1:] if '=' in x))
        if i==a.n-1: m.append({'lavfi.psnr.mse.y':'inf'})
        d=m[0]
        table.append([float(d['lavfi.'+k]) for k in ['psnr.mse_avg','psnr.psnr_avg','ssim.All','psnr.psnr.y','psnr.psnr.u','psnr.psnr.v','ssim.Y']]+[float(z['lavfi.psnr.mse.y']) for z in m])
    data=np.array(table)
    # Error ratios are invariant. Scale 10-bit MSE to 8-bit equivalent for project thresholds.
    data[:,[0,7,8,9]]*=(255/1023)**2
    return data
def audit(label,lo,hi):
    start=time.monotonic(); spans={}
    def stamp(name):
        nonlocal start
        spans[name]=round(time.monotonic()-start,3);start=time.monotonic()
    path=P/(label+'.mov'); m=P/(label+'.json')
    report=q.readjson(m)
    ensure((report['first'],report['last'],report['frames'],report['status'])==(lo,hi,hi+1-lo,'PASS'),'incorrect boundaries')
    identity=q.sig(path)
    ensure(report['sha256']==identity['sha256'] and report['bytes']==identity['bytes'],'movie bytes')
    for p in [C/'frames.csv',C/'chapters.ffmeta',A/'mix.wav',R/'data/state.json',R/'film/reading.json',R/'film/type/SolSans-Bold.otf',R/'film/type/SolSans-Regular.otf',C/'identities.json',C/'water-pair.json']:
        ensure(q.sha(p)==report['source'][p.name],f'reference changed {p.name}')
    with path.open('rb') as fp: head=fp.read(2**20)
    ensure(b'colrnclc'+bytes([0,1,0,1,0,1]) in head,'ISO nclc')
    a=SimpleNamespace(first=lo,last=hi,manifest=D/'pilot.json',source=D,mix=A/'mix.wav',mix_manifest=A/'mix.json',clock=C/'frames.csv',safe=None)
    inputs,clock=q.readsrc(a)
    seq=hashlib.sha256()
    for f in range(lo,hi+1):
        info=q.readjson(D/'records'/('%05d.json'%f))
        seq.update(f"{f} {info['sha256']}\n".encode())
    ensure(report['plateListSha256']==seq.hexdigest(),'PNG manifest for cut')
    timer=q.track_clock(path)
    ensure(timer==dict(timescale=48000,video=a.n*2000,audio=a.n*2000),'track clock')
    stamp('validate')
    master=A/'mix.wav'
    raw,_=q.ff(['-i',path,'-map','0:a:0','-c:a','pcm_s24le','-f','s24le','-'])
    wav,_=q.ff(['-i',master,'-af',f'atrim=start_sample={lo*2000}:end_sample={(hi+1)*2000}','-c:a','pcm_s24le','-f','s24le','-'])
    ensure(raw==wav and q.digest(wav)==report['audioPCM24Sha256'] and len(raw)==a.n*12000,'master PCM mismatch')
    pcm,codec,packets=q.pcm(path)
    ensure('pcm_s24le' in codec and len(pcm)==a.n*2000,'PCM24 clock')
    cue_list=q.readjson(A/'sound-cues.json')
    cues=[z for z in cue_list if lo<=z.get('frame',round(24*z.get('t',-1)))<=hi]
    stamp('audio')
    a.norm='format=rgb24,scale=3840:2160:flags=lanczos+accurate_rnd+full_chroma_int:in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv422p10le'
    b=q.Problems(lo)
    g,tb,rows,info,color=q.grid(a,path)
    video=q.validate_frames(a,g,tb,rows,b)
    ensure(video['pixel_format']==['yuv422p10le'] and 'prores (HQ)' in info and 'apch' in info,info)
    ensure(color==[dict(range='tv',matrix='bt709',primaries='bt709',transfer='bt709',frames=a.n)],str(color))
    stamp('mov')
    ref=q.grid(a)
    motion,rows2=q.transitions(a,ref,g,clock,(648,1464),b)
    stamp('png')
    diff=cmp422(a,path)
    quality=q.quality(a,diff,(648,1464),b)
    stamp('mse')
    for i,z in enumerate(rows2):
        z.extend([q.rr(diff[i,1]),q.rr(diff[i,2]),q.rr(diff[i,7]),q.rr(diff[i,8]) if i else None,q.rr(diff[i,9]) if i+1<a.n else None,int(rows[i][1]),int(rows[i][2]),rows[i][-1]])
    ensure(identity==q.sig(path),'changed input')
    status='FAIL' if any(t['level']=='FAIL' for t in b.items) else 'REVIEW' if b.items else 'PASS'
    text=[line for line in q.readjson(R/'film/reading.json') if line[0]<=hi and line[1]>lo]
    output=dict(status=status,**identity,receipt=q.sig(m),reference=inputs,plateList=seq.hexdigest(),video=video,stream=info,color=color,
       iso=timer,container='nclc 1-1-1',motion=motion,compression=quality,checks=b.reduce(),per_frame_fields=['f','Y','U','V','YUV_MAE','Y_motion','CGI_Y_motion','closest_other_f','closest_other_MAE','psnr_dB','ssim','mse_Y8eq','mse_Y_prior_ref_8eq','mse_Y_next_ref_8eq','pts','duration','plane_checksums'],per_frame=rows2,
       audio=dict(stream=codec,packets=packets,master_samples_half_open=[lo*2000,(hi+1)*2000],samples=len(pcm),sample_errors=0,pcm24_sha256=q.digest(wav),loudness=q.loudness(path),cues=cues),
       captions=text,elapsed_s=spans)
    print(label,status,identity['sha256'],quality['pooled_psnr_dB'],quality['mean_ssim'],quality['neighbours']['pairs_in_true_order'],b.reduce()['counts'],spans,flush=True)
    return output
def main():
    docs=[]
    for t in [('latch-v2',0,71),('landing',3048,3143),('relay',3264,3455)]:
        docs.append(audit(*t))
    pack=dict(script=q.sha(__file__),basis=q.sha(q.__file__),ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],thresholds=q.P,media=docs)
    with (W/'pilot.json').open('x') as out: json.dump(pack,out,ensure_ascii=False,allow_nan=False,separators=(',',':'))
if __name__=='__main__': main()
