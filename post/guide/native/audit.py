#!/usr/bin/env python3
"""Independent audit of the delivered P07 orbit. Never imported by run.py.
The earlier browser MP4 and optional frozen clean 4K master are references only.
"""
import os
for name in ['OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS','OMP_NUM_THREADS']:
    os.environ[name]='1'
from pathlib import Path
import argparse,csv,hashlib,json,math,subprocess
import numpy as np
START=2252
N=48
W,H=3840,2160
def need(r,s):
    if not r:raise ValueError(s)
def sha(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for chunk in iter(lambda:f.read(8<<20),b''):h.update(chunk)
    return h.hexdigest()
def load(path):return json.loads(path.read_bytes())
def clock(f):return '%02d:%02d:%02d:%02d'%(f//86400,f//1440%60,f//24%60,f%24)
def norm(x):return x/np.linalg.norm(x)
def point(eye,at,mm,focus):
    # Right-handed, Y up, measuring the film plane by its 36 mm horizontal gate.
    z=norm(eye-at);x=norm(np.cross([0.,1.,0.],z));y=np.cross(z,x)
    view=np.eye(4)
    view[:3,:3]=np.stack([x,y,z]);view[:3,3]=-view[:3,:3]@eye
    n=min(max(focus*.012,.022),4.);f=3600.
    proj=np.array([[mm/18,0,0,0],[0,mm*W/(18*H),0,0],[0,0,-(f+n)/(f-n),-2*f*n/(f-n)],[0,0,-1,0]])
    return view,proj
def err(a,b):return float(np.abs(np.asarray(a)-np.asarray(b)).max())
def project(pv,x,y,z):
    q=pv@[x,y,z,1.]
    need(q[3]>0,'cabinet behind eye')
    return (round((q[0]/q[3]+1)*W/2-.5),round((1-q[1]/q[3])*H/2-.5))
def cmd(source,*opts):
    return ['ffmpeg','-nostdin','-hide_banner','-xerror','-v','error','-filter_threads','2','-threads','2',
            *opts,'-i',str(source),'-an','-map','0:v:0']
def small(source,master=False):
    graph='scale=1280:720:flags=lanczos:in_range=tv:out_range=full:in_color_matrix=bt709,format=gray'
    params=[]
    if master:
        whole=START//24;offset=START-24*whole
        params=['-ss',str(whole)]
        graph=f'trim=start_frame={offset}:end_frame={offset+N},setpts=PTS-STARTPTS,'+graph
    raw=subprocess.check_output(cmd(source,*params)+['-vf',graph,'-fps_mode','passthrough','-f','rawvideo','-'])
    return np.frombuffer(raw,dtype=np.uint8).reshape(N,720,1280)
def rms(a):return float(np.sqrt(np.mean(a*a)))
def compare(a,b):
    a=a.astype('f4');b=b.astype('f4')
    q=a-a.mean();r=b-b.mean()
    return [round(float((q*r).mean()/(q.std()*r.std())),6),round(rms(a-b),5)]
def yenergy(frame):
    # A fixed safety-panel region in the actual decoded image. Frequencies
    # above 1/6 cycle per native pixel exceed a 1280 x 720 Nyquist band.
    sub=frame[990:1502,640:1152,:]
    y=.2126*sub[:,:,0]+.7152*sub[:,:,1]+.0722*sub[:,:,2]
    d=(y-y.mean())*np.outer(np.hanning(512),np.hanning(512))
    spec=np.abs(np.fft.fft2(d))**2
    f=np.abs(np.fft.fftfreq(512))>1/6
    return round(float(100*spec[f[:,None]|f[None,:]].sum()/spec.sum()),6)
def lamp_check(frame,centers,f):
    # Front of the seven lamps in scene/bus.js. Reconstruct the expected
    # optical polarity independently of the electrical simulation.
    values=[]
    for j,(x,y)in enumerate(centers):
        need(2<=x<W-2 and 2<=y<H-2,'lamp out of frame')
        rgb=frame[y-2:y+3,x-2:x+3].mean((0,1))
        margin=float(rgb[1]-rgb[0])
        isolated=3<=j<=5 and f<2266
        need(margin<-25 if isolated else margin>25,'lamp state mismatch f'+str(f)+' P0'+str(j+1))
        values.append(round(margin,2))
    return values
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('root','take','out'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--master',type=Path)
    p.add_argument('--reference',type=Path,help='Directory of the original 720p browser take and frames.csv')
    a=p.parse_args()
    need(not a.out.exists(),'Choose a new audit file')
    take=a.take;frozen=a.root/'evidence/release'
    source=a.reference or a.root/'post/guide/handoff/take'
    camera=take/'camera.json';movie=take/'Pickup-4K.mov';summary=take/'frames.json'
    proof=load(take/'receipt.json');timeline=load(summary);track=load(camera)
    need(sha(camera)==sha(source/'take.camera.json')=='12def4a12cbeaddddb3f8a2d32a128abaa859d1f73d893399b1e4af0cabcbb60','Not the P07 fixture')
    need(sha(source/'take.mp4')=='c74ee06bb64a027275595ab113b80ab44687d40bd68a0960fab5309a0bc0cba7','Browser reference differs')
    need(sha(source/'frames.csv')=='d157866a9bcfe9e34f5420d9c37b37d8858d78def09f776461680a015aacae46','Frame lookup differs')
    need(len(timeline['records'])==N and proof['count']==N and proof['start']==START and proof['sha256']==sha(movie)
         and proof['framesSHA256']==sha(summary) and proof['tmcdBinary']==START.to_bytes(4,'big').hex(),'Pickup receipt differs')
    with (source/'frames.csv').open(encoding='utf-8-sig',newline='')as f:
        rows=list(csv.DictReader(f))[START:START+N]
    states=load(a.root/'data/state.json')['days']
    film=load(frozen/'plates/final-4k.json')['rows']
    control=None
    if a.master:
        ref=load(frozen/'print/release-source.json')
        need(a.master.stat().st_size==ref['bytes']and sha(a.master)==ref['sha256'],'Master is not the frozen clean ProRes')
        control=small(a.master,True)
    native=small(movie)
    browser=small(source/'take.mp4')
    print('Reference images loaded',flush=True)
    # There is no dependency on ui/render.js or Three.js for this test.
    view0=track['origin'];target=np.array(view0['at']);base=np.array(view0['eye'])
    positions=[];maxErr=0.;metrics=[];allSigns=[]
    pipe=cmd(movie)+['-vf','scale=3840:2160:in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24','-f','rawvideo','-']
    with subprocess.Popen(pipe,stdout=subprocess.PIPE)as worker:
        try:
            for i,row in enumerate(rows):
                f=START+i;t=i/(N-1)
                day=states[int(row['sol'])-1]
                record=timeline['records'][i];cam=record['camera'];plan=record['plan']
                need(sha(take/'plates'/('%05d.png'%f))==record['sha256']!=film[f][3],'Original shot reused')
                need(plan['f']==int(row['frame'])==f and plan['tc']==row['tc']==clock(f) and plan['sol']==day['sol'] and
                     abs(plan['phase']-float(row['phase']))<=5.1e-7 and plan['shot']==row['shot'] and
                     plan['crew']==int(row['people']) and plan['modules']==int(row['modules'])and
                     abs(day['ledger']['energy']['close']-float(row['energy_kWh']))<=5.1e-7,'Timeline drift at '+str(f))
                angle=math.radians(12)*(3*t**2-2*t**3)
                v=complex(*(base-target)[[0,2]])*complex(math.cos(angle),-math.sin(angle))
                eye=target+np.array([v.real,base[1]-target[1],v.imag])
                view,projection=point(eye,target,view0['mm'],view0['focus'])
                peak=max(err(eye,cam['eye']),err(-view[2,:3],cam['forward']),err(view,np.array(cam['view']).reshape(4,4).T),
                         err(projection,np.array(cam['projection']).reshape(4,4).T),
                         err([cam['focus'],cam['aperture'],cam['focal']],[view0['focus'],6.,28.]))
                need(peak<1e-8,'Camera mismatch f'+str(f))
                maxErr=max(maxErr,peak);positions.append(eye.tolist())
                gl=record['gl']
                need((gl['targetW'],gl['targetH'],gl['samples'],gl['msaa'],gl['finish'])==(3840,2160,4,4,'B') and
                     all(gl[q]for q in ['aces','depth','hdr','shadows','halfFloat']) and record['networkRequests']==0,'Graphics path drift')
                centers=[project(projection@view,136-4.98+j*1.02,2.776,24+9.22+.052)for j in range(7)]
                rgb=np.frombuffer(worker.stdout.read(W*H*3),'u1').reshape(H,W,3)
                signs=lamp_check(rgb,centers,f);allSigns.append(signs)
                correlation,rmse=compare(native[i],browser[i])
                need(correlation>.97,'Different view from the browser at f'+str(f))
                report=dict(f=f,sol=plan['sol'],timecode=clock(f),angleDegrees=round(math.degrees(angle),8),eye=eye.tolist(),
                       energyKWh=day['ledger']['energy']['close'],lampPixels=centers,lampGreenMinusRed=signs,
                       browserLumaCorrelation=correlation,browserLumaRMSE=rmse,above720BandPercent=yenergy(rgb))
                if control is not None:
                    report['originalLumaCorrelation'],report['originalLumaRMSE']=compare(native[i],control[i])
                    need(report['originalLumaRMSE']>rmse+10,'Not distinguishable from original angle')
                metrics.append(report)
            need(len(metrics)==48 and worker.stdout.read(1)==b'' and worker.wait()==0,'Decode did not end at frame 48')
        except Exception:
            worker.kill()
            raise
    crossings={f'P0{j+1}':[m['f']for i,m in enumerate(metrics) if i and allSigns[i][j]*allSigns[i-1][j]<0]for j in range(7)}
    result=dict(status='PASS',audit='P07 orbit 12 degrees, 48 frames',cameraSHA256=sha(camera),movieSHA256=proof['sha256'],
        oldBrowserSHA256=sha(source/'take.mp4'),masterSHA256=ref['sha256'] if control is not None else None,
        reviewLuma='Downsampled to common 1280x720 comparison grid. Source and MOV use native 3840x2160.',
        cameraChecks=len(positions),maxAbsError=maxErr,firstEye=positions[0],lastEye=positions[-1],
        contacts=dict(decodedProbes=7*N,window='5x5 pixels, lamp surface',transitions=crossings,
            minAbsoluteMargin=min(abs(r) for z in allSigns for r in z),threshold=25),
        projectedDetail='Power cabinet ROI x640 y990 size512, Hann-windowed luma energy above 1/6 cycle/pixel on either axis',
        minimumHighBandPercent=min(m['above720BandPercent']for m in metrics),
        minBrowserCorrelation=min(m['browserLumaCorrelation']for m in metrics),
        minOriginalRMSE=min(m['originalLumaRMSE']for m in metrics)if control is not None else None,
        rows=metrics)
    with a.out.open('x',encoding='utf8')as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({k:v for k,v in result.items()if k!='rows'}))
if __name__=='__main__':main()
