#!/usr/bin/env python3
"""Sample-aligned scene mix. Run conform.mjs first. Never generates a different score."""
import argparse,csv,hashlib,json,math,subprocess,wave
from pathlib import Path
import numpy as np
from scipy import signal,ndimage

SR,FPS=48000,24
spf=SR//FPS
p=argparse.ArgumentParser()
p.add_argument('--conform',type=Path,default=Path('film/conform'))
p.add_argument('--out',type=Path,default=Path('.cache/sound'))
args=p.parse_args()
dest=args.out
dest.mkdir(exist_ok=True,parents=True)
with (args.conform/'frames.csv').open() as f: rows=list(csv.DictReader(f))
frames=len(rows)
length=frames*spf
days=json.loads(Path('data/state.json').read_text(encoding='utf-8'))
assert len(days['days'])==int(rows[-1]['sol'])
voice=json.loads(Path('film/voice.json').read_text(encoding='utf-8'))
rnd=np.random.default_rng(int(days['seed']))
t=np.arange(length,dtype=np.float64)/SR
pi=np.pi
def decode(file):
    b=subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(file),'-vn','-ar',str(SR),'-ac','2','-f','f32le','-'])
    return np.frombuffer(b,'<f4').reshape(-1,2)
def buf():return np.zeros((length,2),'f4')
def unit(x):
    return x/(np.sqrt(np.mean(x**2))+.0000001)
def ramp(x):
    a=np.clip(x,0,1)
    return a*a*(3-2*a)
def filt(x,lo,hi,order=2):
    return signal.sosfilt(signal.butter(order,[lo,hi],btype='bandpass',fs=SR,output='sos'),x,axis=0).astype('f4')
def envelope(t0,t1,a=.04,b=.08):
    return ramp((t-t0)/a)*ramp((t1-t)/b)
def interpolate(key):
    return np.interp(t,np.arange(frames)/FPS,[float(row[key]) for row in rows]).astype('f4')
def add(dst,sec,x,pan=0.0,gain=1.0):
    offset=round(sec*SR)
    n=min(length-offset,len(x))
    if n<=0:return
    m=max(0,-offset)
    if m>=n:return
    y=x[m:n]*gain
    pan=float(np.clip(pan,-.94,.94))
    dst[offset+m:offset+n,0]+=y*math.sqrt(1-pan)
    dst[offset+m:offset+n,1]+=y*math.sqrt(1+pan)
def noise(n,lo,hi):
    return unit(filt(rnd.standard_normal(n).astype('f4'),lo,hi))
def osc(phase):return np.sin(2*pi*phase)
def local(sec):return np.arange(round(sec*SR))/SR
def db(amp):return round(float(20*np.log10(max(1e-12,amp))),3)
speech,fx,air,music=[buf() for _ in range(4)]
cue=[]
# The original performances are losslessly compressed and kept separately.
v=decode('film/sources/dialogue.flac')
src=decode('film/sources/score.flac')
assert len(src)==144*SR and len(v)==96*SR
music[:]=src[:length]*1.09
duck=np.zeros(length,'f4')
for k,(a,b,at,en,zh) in enumerate(voice):
    if at>=length/SR:continue
    first,last=round((a-.16)*SR),round((b+.22)*SR)
    x=v[first:last].mean(1)
    x=filt(x,72,13500)
    x=unit(x)*.085
    x=np.tanh(x*1.5)/1.5
    m=np.linspace(0,1,round(.06*SR))
    x[:len(m)]*=m
    x[-len(m):]*=m[::-1]
    # 1 quiet early reflection, one very soft lower band return.
    add(speech,at-.16,x,0.0,1)
    add(speech,at-.129,x,-.34,.064)
    add(speech,at-.089,filt(x,154,4400),.48,.030)
    duck=np.maximum(duck,envelope(at-.22,at+b-a+.42,.23,.38))
    cue.append(dict(name='VO'+str(k+1).zfill(2),t=at,words=en))
music*=((1-.47*duck)*ramp((t-2.5)/.84)*ramp((143.3-t)/2.1))[:,None]
# Absolute film time, projected distance, occupancy and dust govern the ambience.
distance=interpolate('source_m')
dust=interpolate('dust')
count=interpolate('modules')
motor=np.interp(t,np.arange(frames)/FPS,[float(days['days'][int(q['sol'])-1]['ledger']['energy']['produced']) for q in rows])
outside=np.interp(t,np.arange(frames)/FPS,[.14 if q['rig'] in ('latch','aisle','inside','cut') else 1.0 for q in rows])
vel=np.clip(np.gradient(distance)*SR,-12.,12.)
doppler=240/(240+vel)
load=0.28+.72*np.clip(motor/9500.,0.,1.)
phase=np.cumsum((49.6+.45*load+.045*osc(t*.434))*doppler)/SR
low=osc(phase)+.38*osc(phase*2+.22)+.12*osc(phase*3)
close=1/(1+distance/47)
wind=(.73+.14*osc(t*.071)+.1*osc(.234*t+.1))*(.0037+(.019*dust**1.2))*outside
for ch in range(2):
    air[:,ch]+=noise(length,45,366)*wind
    air[:,ch]+=noise(length,340,1450)*wind*(.116+dust*.11)
    air[:,ch]+=noise(length,185,820)*(.0019+.0022*(1-outside))*close
    air[:,ch]+=low*(.0029+.0071*load)*(.86+.15*close)
    air[:,ch]+=noise(length,32,78)*(.00078+.00157*load)
air*=((1-.89*envelope(0,2.6,.01,.7))*(1-.35*duck)*ramp((143.7-t)/3.3))[:,None]
# Material impulse bank. Each impact has a mechanical return channel plus two
# short reflections. Projected distance attenuates and delays the airborne component.
def hit(sec,kind='steel',amp=.20,side=0.0,dist=None,tag=None,mass=1.0):
    if sec<0 or sec>=length/SR:return
    j=min(frames-1,max(0,round(sec*FPS)))
    r=rows[j]
    dist=float(r['source_m']) if dist is None else dist
    pan=np.clip(float(r['pan'])*1.5+side,-.86,.86)
    a=local(1.42)
    bands={'steel':[(194,.9,.12),(478,.53,.135),(1317,.43,.086),(2937,.33,.049),(4861,.21,.025)],
           'clamp':[(127,.7,.102),(692,.43,.124),(1837,.62,.064),(3471,.25,.066)],
           'foot':[(49,.88,.164),(93,.58,.12),(148,.58,.08),(374,.2,.024)],
           'relay':[(372,.77,.036),(1188,.81,.034),(2196,.54,.026),(5412,.17,.05)]}[kind]
    x=np.zeros(len(a))
    for hz,g,decay in bands:
        x+=g*osc(hz*a/(mass**.31)+.021*osc(42*a))*np.exp(-a/decay)
    x+=noise(len(a),150,11300)*np.exp(-a/.008)*.48
    x*=ramp(a/.00055)
    x=x/np.max(np.abs(x))
    gain=amp*(1+dist/18)**(-.4)
    cutoff=max(750.,12700./(1+dist/29.))
    wet=filt(x,25,cutoff)
    add(fx,sec,x,pan,.66*gain)
    add(fx,sec+dist/240,wet,pan,.48*gain)
    add(fx,sec+.019+dist/250,wet,-pan*.47,.14*gain)
    add(fx,sec+.057+dist/240,wet,-pan*.82,.069*gain)
    cue.append(dict(name=tag or kind,t=round(sec,5),frame=j,sol=int(r['sol']),id=r['id'],shape=kind,pan=round(float(pan),3),distance_m=round(dist,3),air_delay_s=round(dist/240,5)))
def servo(start,end,gain,pan=.0,fr=255):
    if start>=length/SR:return
    a=local(end-start)
    w=ramp(a/.045)*ramp((end-start-a)/.063)
    rotor=osc(np.cumsum((fr*(.29+.71*w)+.8*osc(a*39)))/SR)
    x=(.45*rotor+.17*osc(a*fr*2.08)+.45*noise(len(a),520,1890))*.8*w
    add(fx,start,x,pan,gain)
def jet(start,end,amp):
    a=local(end-start)
    g=ramp(a/.16)*ramp((end-start-a)/.125)
    core=noise(len(a),36,204)+.14*noise(len(a),260,4100)
    add(fx,start,g*(core+.47*osc(46*a+2.8*a**2)),.03,amp)
    for side in [-.55,.55]:
        add(fx,start+.01,g*noise(len(a),49,310),side,.21*amp)
# Opening latch and a return in the far field at the close.
servo(.36,.9,.021,.06,375)
hit(.42,'relay',.117,-.12,1.6,'T01 guide')
hit(.88,'clamp',.438,.08,.95,'T01 contact')
hit(1.047,'steel',.119,-.09,1.3,'T01 settle')
hit(1.816,'relay',.045,-.6,7.,'acknowledgement')
span={}
for i,row in enumerate(rows):
    day=int(row['sol'])
    if day not in span:span[day]=[i,i]
    span[day][1]=i
for rec in days['modules']:
    day=rec['sol']
    if day==1:continue
    first,last=span[day];at=(first+.55*(last-first))/FPS
    pos=json.loads((args.conform/'layout.json').read_text())['layout'][rec['id']]
    frame=rows[int(at*FPS)]
    vx,vy,vz=(float(frame[k]) for k in ['x','y','z'])
    u,v=pos['x']-vx,pos['z']-vz
    dist=math.hypot(u,vy-1,v)
    direction_x,direction_z=float(frame['tx'])-vx,float(frame['tz'])-vz
    azimuth=(direction_x*v-direction_z*u)/max(1.,math.hypot(direction_x,direction_z)*dist)
    hit(at,'relay',.087,azimuth,dist,rec['id']+' commissioned')
for ev in days['events']:
    a,b=span[ev['start']][0],span[ev['end']][1]
    lo,hi=a/FPS,(b+1)/FPS
    if ev['kind']=='supply':
        ground=(a+math.ceil(.58*(b-a)))/FPS
        jet(max(.1,lo-.38),ground+.068,.049)
        for j,x in enumerate([-.17,.33,-.42,.1]):
            hit(ground+[0,.027,.064,.108][j],'foot',[.62,.31,.25,.16][j],x,None,ev['id']+' strut '+str(j+1),2.7)
        servo(lo+(hi-lo)*.60,lo+(hi-lo)*.78,.025,.16,143)
        hit(lo+(hi-lo)*.77,'clamp',.192,.12,None,ev['id']+' ramp',1.44)
        hit(hi-.065,'steel',.104,-.22,None,ev['id']+' pallet',1.35)
    if ev['kind']=='fault':
        for index,t0 in enumerate(np.arange(lo-3.,lo-.11,.5)):
            hit(t0,'foot' if index%2==0 else 'relay',.124,-.28+.54*(index%2),tag='load pulse')
        hit(lo-.075,'clamp',.162,-.24,tag=ev['id']+' trip')
        servo(lo-.46,lo-.025,.023,.18,181)
        for j in range(len(ev['targets'])):
            hit(hi+j*.124,'steel',.201,-.49+j*.45,tag=ev['id']+' reclose')
        servo(hi,hi+1.38,.018,-.24,171)
        for j in range(4):hit(hi+.18+j*.5,'foot',.128,.35,tag='load returns')
    if ev['kind']=='storm':
        jet(lo,hi,.008)
    if ev['id']=='E03':
        m=(b-a)/FPS
        servo(lo+.072*m,lo+.561*m,.022,-.23,110)
        hit(lo+.561*m,'foot',.214,-.23,tag='B01 lift seat',mass=1.9)
        servo(lo+.512*m,lo+.809*m,.017,.23,244)
        hit(lo+.809*m,'clamp',.189,.19,tag='B01 pressure door')
        hit(lo+.934*m,'relay',.116,.48,tag='B01 interlock')
    elif ev['kind']=='expansion':
        servo(lo,lo+.71,.018,.31,327)
        hit(lo+.71,'clamp',.171,.2,tag=ev['id']+' connected')
for s in [7.1,7.55,8.,8.45,8.9,9.4]:
    hit(s,'foot',.098,side=-.21,tag='well piston')
servo(9.015,11.91,.014,-.055,164)
for s in [20.71,21.27,21.83,22.39,22.95]:
    hit(s,'foot',.064,.21*math.cos(5.61*s),tag='walkway transducer')
servo(19,20.52,.019,-.3,215)
hit(20.56,"clamp",.121,-.17,tag="first harvest")
if frames==3456:
    for j in range(8):
        hit(136.21+.348*j,'relay',.18-.011*j,-.655+.157*j,3+21*j,'relay echo')
    hit(139.42,'foot',.39,.06,60,'array answer',2.75)
    hit(142.36,'clamp',.237,.09,1.05,'T01 final')
    hit(142.54,'steel',.066,-.16,1.38,'mechanical return')
fx*=(1-.32*duck)[:,None]
# Whole-program trim and common gain control keep all stems exactly additive.
tracks={'dialogue':speech,'foley':fx,'ambience':air,'score':music}
master=sum(tracks.values())
window=(ramp(t/.025)*ramp((length/SR-t)/.24)).astype('f4')
peak=np.max(np.abs(master),axis=1)
ceil=ndimage.maximum_filter1d(peak,size=4801,mode='nearest')
g=ndimage.uniform_filter1d(np.minimum(1.64,.74/np.maximum(ceil,.001)),size=1921)
g*=window
info={'frame_count':frames,'sample_rate':SR,'bits':24,'samples':length,'tracks':{}}
mix=np.zeros((length,2),np.int32)
def save(name,i):
    assert int(np.max(np.abs(i)))<2**23
    vals=i/8388608.
    out=dest/(name+'.wav')
    with wave.open(str(out),'wb') as f:
        f.setparams((2,3,SR,len(i),'NONE','not compressed'))
        f.writeframes(np.ascontiguousarray(i.astype('<i4').reshape(-1).view('u1').reshape(-1,4)[:,:3]).tobytes())
    info['tracks'][name]={'sample_peak_dB':db(np.max(np.abs(vals))),'rms_dB':db(np.sqrt(np.mean(vals**2))),'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
for name,y in tracks.items():
    n=np.rint(y*g[:,None]*8388608.).astype(np.int32)
    save(name,n);mix+=n
save('mix',mix)
(dest/'sound-cues.json').write_text(json.dumps(sorted(cue,key=lambda x:x['t']),ensure_ascii=False,indent=2)+'\n')
(dest/'mix.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(info,indent=1))

