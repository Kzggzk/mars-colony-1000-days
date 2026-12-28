"""Proof that thumbnail, timing and 10-bit MSE/SSIM evidence can share one decode pass."""
from pilot import *
import tempfile,re
def bench(item):
    f=item['reference']['first'];n=len(item['per_frame'])
    crop='crop=3840:816:0:648'
    norm='format=rgb24,scale=3840:2160:flags=lanczos+accurate_rnd+full_chroma_int:in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv422p10le'
    grid='scale=160:90:flags=area:out_range=tv:out_color_matrix=bt709,format=yuv444p'
    with tempfile.TemporaryDirectory(dir=W) as root:
        files=[Path(root)/(str(i)+'.txt') for i in range(3)]
        def meta(j):return 'metadata=print:'+('key=lavfi.psnr.mse.y:' if j else '')+'file='+str(files[j])
        graph=(f'[0:v]trim=end_frame={n},{norm},split=2[png][src];'
               f'[png]{grid}[r];'
               '[1:v]showinfo,split=2[mov][clip];'
               f'[mov]{grid}[t];[r][t]vstack=inputs=2:shortest=1[outgrid];'
               f'[src]{crop},split=4[a][b][c][d];'
               '[c]tpad=start=1:start_mode=clone[earlier];'
               '[d]trim=start_frame=1,setpts=PTS-STARTPTS[later];'
               f'[clip]settb=1/24,setpts=N,format=yuv422p10le,{crop}[picture];'
               f'[picture][a]psnr=shortest=1[x];[x][b]ssim=shortest=1,{meta(0)}[matched];'
               f'[matched][earlier]psnr=shortest=1,{meta(1)}[tested];'
               f'[tested][later]psnr=shortest=1,{meta(2)}[y]')
        t=time.monotonic()
        raw,log=q.ff(['-copyts','-framerate',24,'-start_number',f,'-i',D/'%05d.png','-i',P/item['name'],'-filter_complex',graph,
                      '-map','[outgrid]','-fps_mode','passthrough','-an','-f','rawvideo','pipe:1','-map','[y]','-an','-f','null','-'])
        elapsed=time.monotonic()-t
        arr=np.frombuffer(raw,dtype='u1').reshape(n,3,180,160)
        ref,out=arr[:,:,:90,:],arr[:,:,90:,:]
        checks=re.findall(r'\] n:\s*(\d+) pts:\s*(-?\d+) pts_time:\S+\s+duration:\s*(-?\d+).*? plane_checksum:\[([^\]]+)\]',log)
        ensure(len(checks)==n,'check count')
        rows=[]
        for i,p in enumerate(files):
            data=p.read_text().split('frame:')[1:]
            ensure(len(data)==n-(i==2),'metadata count')
            rows.append([dict(x.split('=',1) for x in row.splitlines()[1:] if '=' in x) for row in data])
        for i,old in enumerate(item['per_frame']):
            ensure([int(z) for z in checks[i][:3]]==[i,old[14],old[15]] and checks[i][3]==old[16],f'PTS or checksum f{f+i}')
            ensure([q.rr(z.mean()) for z in out[i]]==old[1:4],f'grid output f{f+i}')
            ensure(q.rr(q.l1(ref[i,:,27:61,:],out[i,:,27:61,:]))==old[4],f'changed center comparison f{f+i}')
            ensure([float(rows[0][i][key]) for key in ('lavfi.psnr.psnr_avg','lavfi.ssim.All')]==old[9:11],f'changed native SSIM or PSNR f{f+i}')
            for j in range(3):
                if old[11+j] is None:continue
                ensure(q.rr(float(rows[j][i]['lavfi.psnr.mse.y'])*(255/1023)**2)==old[11+j],f'swap cost f{f+i} direction {j}')
    separate=sum(item['elapsed_s'][k] for k in ('mov','png','mse'))
    return dict(file=item['name'],frames=n,separate_s=round(separate,4),combined_decode_s=round(elapsed,4),matches=True)
if __name__=='__main__':
    root=q.readjson(W/'pilot.json')
    timings=[]
    for d in root['media']:
        result=bench(d);print(result,flush=True);timings.append(result)
    report=dict(pilot_sha256=q.sha(W/'pilot.json'),script=q.sha(__file__),timings=timings)
    (W/'timing.json').write_text(json.dumps(report,indent=2)+'\n')
