#!/usr/bin/env python3
"""Black-box frame-to-long-form comparison of the final 30 second brief."""
from signed import *
from listening import independent_I,ST
def thumbnail(p):
    return ff(['-copyts','-threads','5','-i',p,'-an','-vf','showinfo,crop=1440:600:240:240,scale=64:26:flags=area,format=yuv420p,extractplanes=y,format=gray','-fps_mode','passthrough','-f','rawvideo','-'])
def audio(p):
    b,log=ff(['-copyts','-i',p,'-map','0:a:0','-af','aformat=sample_fmts=fltp,ashowinfo','-f','f32le','-'])
    lines=re.findall(r'\] n:(\d+) pts:(-?\d+) .*? channels:(\d+) chlayout:(\S+) rate:(\d+) nb_samples:(\d+)',log)
    off=0
    for i,(idx,pts,ch,layout,sr,size)in enumerate(lines):
        must((int(idx),int(pts),ch,layout,int(sr))==(i,off,'2','stereo',48000),'AAC order')
        off+=int(size)
    y=floats(b);must(SR*30<=off==len(y)<SR*30+1024,'AAC padding');padding=off-SR*30;tail=y[SR*30:];y=y[:SR*30]
    raw,eb=ff(['-i',p,'-af','atrim=end_sample=1440000,'+ST+',ebur128=peak=true:dualmono=true','-f','null','-'])
    def value(k):return float(re.search(r'\s'+k+r':\s+(-?[.0-9]+)',eb.split('Summary:')[-1]).group(1))
    measured=independent_I(y);must(abs(value('I')-measured['I_LUFS'])<.12,'loudness check')
    return y,dict(decoded=off,padding=padding,tail_peak_dBFS=dbamp(np.abs(tail).max())if padding else None,program_pcm_f32le=h(y.tobytes()),
              independent=measured,LUFS_I=value('I'),dBTP=value('Peak'),LRA=value('LRA'),peaks=peak_stats(y),phase=phase(y),zero=gaps(y),steps=discontinuity(y))
def match(p,master):
    data,log=thumbnail(p)
    x=re.findall(r'\] n:\s*(\d+) pts:\s*(-?\d+) pts_time:\S+\s+duration:\s*(-?\d+)\s+duration_time:\S+\s+fmt:(\S+).*?sar:(\S+) s:(\d+)x(\d+) i:(\S+).*? plane_checksum:\[([^\]]+)\] mean:\[([^\]]+)\]',log)
    must(len(x)==720,'frame count')
    for i,r in enumerate(x):must(r[:8]==(str(i),str(i*512),'512','yuv420p','1/1','1920','1080','P'),f'video frame clock f{i}')
    must(len({s[8]for s in x})==720,'repeated brief frame')
    colors=set(re.findall(r'color_range:(\S+) color_space:(\S+) color_primaries:(\S+) color_trc:(\S+)',log))
    ref=thumbnail(master)[0];A=np.frombuffer(data,'u1').reshape(720,-1).astype('f8');B=np.frombuffer(ref,'u1').reshape(3456,-1).astype('f8')
    # No editorial timeline supplied. Independently locate edit runs by their best visual match.
    from scipy.spatial.distance import cdist
    diff=cdist(A,B,'sqeuclidean')/A.shape[1]
    must(np.isfinite(diff).all() and diff.min()>=0,'non-finite or negative distance')
    idx=np.argmin(diff,axis=1)
    order=[]
    for j,i in enumerate(idx):
        order.append([j,int(i),rd(diff[j,i]),rd(np.partition(diff[j],1)[1]),x[j][8]])
    jumps=(np.where(np.diff(idx)!=1)[0]+1).tolist()
    # Use long runs to infer boundaries; list ambiguous matches rather than silently realign them.
    runs=[]
    for a,b in zip([0,*jumps],[*jumps,720]):
        runs.append([a,b-1,int(idx[a]),int(idx[b-1]),rd(np.median(diff[np.arange(a,b),idx[a:b]]))])
    return idx,dict(unique_frames=720,colour_tags=[list(z)for z in colors],runs=runs,columns=['frame','nearest_long_frame','mse_luma','second_best_mse','plane_checksum'],matches=order)
def check(a):
    p=a.brief;master=a.media/'赤昼-1080p正片.mp4';r=jsondata(a.receipts/'release-hd.json')
    before=proof(p);must(sha(master)==r['sha256'],'reference changed')
    q=json.loads(subprocess.check_output([a.probe,'-v','error','-show_streams','-show_chapters','-of','json',p]))
    chapters=q['chapters'];must(len(chapters)==4,'chapter count')
    v=next(z for z in q['streams']if z['codec_type']=='video');s=next(z for z in q['streams']if z['codec_type']=='audio')
    must(v['time_base']=='1/12288' and v['duration_ts']==368640 and v['start_pts']==s['start_pts']==0 and s['duration_ts']==1440000 and s['time_base']=='1/48000','track clocks')
    idx,record=match(p,master)
    y,metrics=audio(p)
    b=pcm24(a.audio/'mix.wav')[0];ref=decode24(b).astype('f4')/Q
    checks=[]
    for j,i in enumerate(idx):
        block=y[j*2000:(j+1)*2000];u=ref[i*2000:(i+1)*2000]
        checks.append([j,int(i),rd(cosine(u,block)),dbamp(rms(u)),dbamp(rms(block))])
    metrics['same_frame_correlations']=checks
    metrics['histogram_percentiles']=list(map(rd,np.percentile([z[2]for z in checks],[0,5,25,50,75,95,100])))
    must(before==proof(p),'brief changed')
    report=dict(status='PASS',scope='technical decoded continuity; review edits manually',program=before,checker=proof(Path(__file__)),long=proof(master),mix=proof(a.audio/'mix.wav'),chapters=chapters,video=record,audio=metrics)
    print('video',record['colour_tags'],len(record['runs']),record['runs'][:15],flush=True)
    print('audio',[metrics[k]for k in ['padding','LUFS_I','dBTP','LRA','histogram_percentiles']])
    return report
if __name__=='__main__':
    p=arguments();p.add_argument('--brief',type=Path,default=Path('work/render/brief-final/brief-30s.mp4'));a=p.parse_args()
    sys.exit(save(a.out,check(a)))
