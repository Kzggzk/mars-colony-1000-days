#!/usr/bin/env python3
"""Native per-frame technical check of all printed editions after receipt-audio.json."""
from signed import *
from pictures import review,T
import tempfile
N=3456
def framecheck(positions,clock,depth):
    report=review(positions,clock)
    peak=2**depth-1
    report['pooled_psnr']=rd(10*math.log10(peak**2/np.mean([v[7]for v in positions])))
    report['minimum_pair_margin_Y_squared']=report.pop('least_pair_margin_mse10')
    report['max_same_shot_meanY_delta_and_frame']=report.pop('within_shot_max_delta_Y10')
    if report['pooled_psnr']<T['pooled_psnr']:report['status']='FAIL'
    if report['single_nearer_other']and report['status']=='PASS':report['status']='REVIEW'
    return report
def comparator(name,a,p,master,folder):
    code,prof,tag,fmt,w,hg=TYPES[name]
    depth=8 if fmt=='yuv420p'else 10
    source=name in ['release-hq','release-phone']
    if source:
        # Preserve the entire output for PTS and identity checks. Compare the central image area where titles are absent.
        folder_source=a.src if name=='release-hq' else a.upright
        input0=['-framerate',24,'-i',folder_source/'%05d.png']
        source_filters=f'format=rgb24,scale={w}:{hg}:flags=lanczos+accurate_rnd+full_chroma_int:in_range=full:out_range=limited:out_color_matrix=bt709,format={fmt}'
        cx,cy,cw,ch=(0,680,3840,800) if name=='release-hq' else (0,610,1080,700)
        cut=f',crop={cw}:{ch}:{cx}:{cy}'
    else:
        input0=['-i',master];cx,cy,cw,ch=0,0,w,hg
        source_filters=f'scale={w}:{hg}:flags=lanczos+accurate_rnd+full_chroma_int:in_range=limited:out_range=limited:in_color_matrix=bt709:out_color_matrix=bt709,format={fmt}'
        cut=''
    files=[Path(folder)/(str(i)+'.log') for i in range(3)]
    def stat(i):return 'metadata=print:'+('key=lavfi.psnr.mse.y:'if i else '')+"file='"+str(files[i])+"'"
    graph=(f'[0:v]trim=end_frame={N},{source_filters}{cut},settb=1/24,setpts=N,split=4[r][s][u][v];'
           '[u]tpad=start=1:start_mode=clone,settb=1/24,setpts=N[prev];[v]trim=start_frame=1,settb=1/24,setpts=N[next];'
           f'[1:v]trim=end_frame={N},showinfo@dst,settb=1/24,setpts=N,format={fmt}{cut}[out];'
           '[out][r]psnr=shortest=1[p];'
           f'[p][s]ssim=shortest=1,{stat(0)}[q];'
           f'[q][prev]psnr=shortest=1,{stat(1)}[aa];'
           f'[aa][next]psnr=shortest=1,{stat(2)}[end]')
    _,log=ff(['-copyts','-filter_complex_threads','5','-threads','5',*input0,'-threads','5','-i',p,'-filter_complex',graph,'-map','[end]','-an','-f','null','-'])
    must('config in time_base: 1/48000, frame_rate: 24/1' in log,'time base')
    x=re.findall(r'\] n:\s*(\d+) pts:\s*(-?\d+) pts_time:\S+\s+duration:\s*(-?\d+)\s+duration_time:\S+\s+fmt:(\S+).*?sar:(\S+) s:(\d+)x(\d+) i:(\S+).*? plane_checksum:\[([^\]]+)\] mean:\[([^\]]+)\]',log)
    must(len(x)==N,f"{name} showinfo rows {len(x)}")
    colors=re.findall(r'color_range:(\S+) color_space:(\S+) color_primaries:(\S+) color_trc:(\S+)',log)
    must(len(colors)==N and set(colors)=={('tv','bt709','bt709','bt709')},f'{name} frame-level tags')
    metrics=[]
    for j,o in enumerate(files):
        chunks=o.read_text().split('frame:')[1:]
        must(len(chunks)==N-int(j==2),f'metric count for {name} pass {j}')
        must(all(int(s.split()[0])==i for i,s in enumerate(chunks)),f'out of sequence metric {name}')
        metrics.append([dict(l.split('=',1)for l in s.splitlines()[1:]if '=' in l)for s in chunks])
    out=[]
    for i,(idx,pts,dur,pix,sar,xw,xh,scan,checksum,means) in enumerate(x):
        must((int(idx),int(pts),int(dur),pix,sar,int(xw),int(xh),scan)==(i,i*2000,2000,fmt,'1/1',w,hg,'P'),f'{name} timestamp, dimensions or interlacing f{i}')
        r=metrics[0][i];v=[float(r['lavfi.'+k])for k in ['psnr.mse_avg','psnr.psnr_avg','ssim.All','psnr.psnr.y','psnr.psnr.u','psnr.psnr.v','ssim.Y','ssim.U','ssim.V','psnr.mse.y']]
        v.extend([float(metrics[1][i]['lavfi.psnr.mse.y'])if i else None,float(metrics[2][i]['lavfi.psnr.mse.y'])if i+1<N else None])
        out.append([i,int(pts),int(dur),checksum,*map(int,means.split()),*v])
    must(sum(x[16]==x[17]for x in out)<max(2,N//20) and sum(x[16]==x[18]for x in out)<max(2,N//20),'adjacent reference indistinguishable')
    return dict(reference='native PNG selected interior'if source else '4K printed ProRes downconverted to target format',reference_region_xywh=[cx,cy,cw,ch],
                tested_frame_xywh=[0,0,w,hg],depth=depth,frames=out)
def run_video(a):
    meta=jsondata(a.receipt)
    must(meta['status']=='PASS','receipt prerequisites')
    clock=list(csv.DictReader((a.clock/'frames.csv').open(encoding='utf-8-sig')))
    must(proof(a.clock/'frames.csv')==meta['sources']['landscape']['clock'],'wrong clock')
    main=meta['films']['release-hq']['movie'];master=a.media/main['name']
    must(proof(master)==main,'master replaced before audit')
    for key in a.name or list(TYPES):
        dest=a.out/(key+'.json')
        if dest.exists():
            prior=jsondata(dest);must(prior['movie']==meta['films'][key]['movie'] and prior['checker']==proof(Path(__file__)),'conflicting prior');continue
        t=time.monotonic();r=meta['films'][key]['movie'];p=a.media/r['name']
        must(proof(p)==r,'movie changed before audit')
        print(key,'start',flush=True)
        with tempfile.TemporaryDirectory(dir=a.out)as folder:q=comparator(key,a,p,master,folder)
        d=framecheck(q['frames'],clock,q['depth'])
        must(proof(p)==r and proof(master)==main,'input replaced during audit')
        row=dict(**d,**q,thresholds=T,movie=r,printed_reference=main if not key in ['release-hq','release-phone']else None,
            checker=proof(Path(__file__)),receipts=proof(a.receipt),seconds=rd(time.monotonic()-t),
            columns=['frame','pts','duration','whole_picture_YUV_adler','meanY','meanU','meanV','mse','psnr','ssim','psnrY','psnrU','psnrV','ssimY','ssimU','ssimV','mseY','mseY_prev','mseY_next'])
        print(key,d['status'],d['pooled_psnr'],d['metrics']['ssim'],d['least_pair_first'],d['minimum_pair_margin_Y_squared'],len(d['single_nearer_other']),len(d['issues']),d['issues'][:2],flush=True)
        save(dest,row)
if __name__=='__main__':
    q=arguments();q.description=__doc__;q.add_argument('--receipt',type=Path,default=HERE/'latest/receipt-audio.json')
    q.add_argument('--name',choices=list(TYPES),action='append')
    a=q.parse_args();must(a.out.is_dir(),'--out existing directory')
    run_video(a)
