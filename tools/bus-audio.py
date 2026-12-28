"""Read the actual 24-bit stems, compare measured contact and sample clocks.
Usage: python3 -B bus-audio.py ROOT mechanics.json prebasis-0600-0700.json
Requires NumPy. Uses only the supplied exact-cutoff files.
"""
import json,hashlib,pathlib,sys,math,csv,wave
import numpy as np
root=pathlib.Path(sys.argv[1]);geom=json.loads(pathlib.Path(sys.argv[2]).read_text());old=json.loads(pathlib.Path(sys.argv[3]).read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,w):
    if not ok:raise RuntimeError(w)
def load(f):return json.loads(f.read_text())
sound=root/'.cache/sound';conform=root/'.cache/conform'
paths=[root/'data/state.json',sound/'mix.json',sound/'sound-cues.json',conform/'frames.csv',conform/'bus.json']
hashes={str(x.relative_to(root)):sha(x.read_bytes()) for x in paths}
data,mix,cues=map(load,paths[:3]);bus=load(paths[-1]);rows=list(csv.DictReader(paths[3].read_text().splitlines()))
check(len(data['days'])==700 and len(rows)==mix['frame_count'] and mix['samples']==len(rows)*2000,'exact E14 clock')
check(geom['result']=='PASS' and hashes['data/state.json']==geom['hashes']['data/state.json'],'mechanical measurements')
tr={x['f']:x for x in geom['trace']}
check(sha((root/'evidence/06/mix.json').read_bytes())==old['signedMix'],'reference mix')
pcms={};mono={}
for k,h in old['pcm'].items():
    p=sound/(k+'.wav')
    check(sha(p.read_bytes())==mix['tracks'][k]['sha256'],'wav '+k)
    with wave.open(str(p)) as a:
        check(a.getparams()[:4]==(2,3,48000,len(rows)*2000),k+' format')
        pcm=a.readframes(old['checkedFrames']*2000);pcms[k]=sha(pcm)
        check(pcms[k]==h,'changed PCM '+k)
        # 48 kHz PCM, little endian, signed stereo.
        if k in ('foley','mix','dialogue'):
            a.setpos(2092*2000)
            raw=np.frombuffer(a.readframes((min(len(rows),2400)-2092)*2000),np.uint8).reshape(-1,3).astype(np.int32)
            samples=(raw[:,0]+(raw[:,1]<<8)+(raw[:,2]<<16));samples[samples>=2**23]-=2**24
            mono[k]=samples.reshape(-1,2).mean(axis=1)/2**23
original=paths[3].read_bytes().splitlines(True)[:2094];sub=b''.join(original)
check(sha(sub.replace(b',27A,P06,',b',27,P06,'))==old['fullFrameCSV'],'edited pre-600 camera path')
for n in range(len(rows)):
    c=rows[n];day=data['days'][int(c['sol'])-1]
    check([int(c['frame']),int(c['people']),int(c['modules']),c['event']]==[n,day['population'],day['moduleCount'],'|'.join(day['eventIds'])],f'clock {n}')
    for k,col in [('oxygen','oxygen_kg'),('water','water_kg'),('food','food_kg'),('energy','energy_kWh')]:
        check(abs(float(c[col])-day['ledger'][k]['close'])<.00000051,f'clock {n} {k}')
openF=next(n for n,q in tr.items() if q['gap']>1e-6)
bottomF=next(n for n,q in tr.items() if q['gap']>.479999)
seatedF=next(n for n,q in tr.items() if n>bottomF and q['gap']<1e-6)
fullF=next(n for n,q in tr.items() if n>seatedF and q['values'][0]==9600)
check([openF,bottomF,seatedF,fullF]==[bus[k] for k in ['open','bottom','seats','full']],'event positions')
for x in bus['samples']:
    f=x['f'];q=tr[f]
    check(x['sol']==q['sol'] and abs(x['gap']-q['gap'])<1e-6 and x['closed']==(q['closed']=='1111111'),'contact clock '+str(f))
    d=data['days'][q['sol']-1]
    check(x['online']==[f'P0{j}' not in d['offline'] for j in range(1,8)],'daily vs mechanical clock')
    for name in ('close','cap','demand','produced'):
        check(abs(x[name]-d['ledger']['energy'][name])<1e-6,'energy '+name)
pilot=[x for x in cues if x['name']=='bus cycle']
timing=list(range(openF-37,openF-1,6))+list(range(seatedF+6,seatedF+36,6))
check([x['frame'] for x in pilot]==timing,'pulse cadence')
physical=[]
for x in cues:
    name=x['name'];f=x.get('frame',0)
    if name in ['bus stop 1','bus stop 2']:
        site=[134.08 if name.endswith('1') else 136.12,1.118,33.22]
        check(f==bottomF,'stop')
    elif name.split(' ')[0] in ['P04','P05','P06'] and name.split(' ')[-1] in ['seated','disconnected']:
        site=[134.08+(int(name[2])-4)*1.02,2.12,33.22]
        check(f==(seatedF if name.endswith('seated') else openF),'contact')
    elif name=='bus cycle':
        site=[108,1.5,58.65] if int(rows[f]['sol'])<617 else [134.08+((timing.index(f) if f<openF else timing.index(f)-6)%3)*1.02,2.12,33.22]
    else:continue
    row=rows[f]
    check(x['id']==row['id'] and x['sol']==int(row['sol']) and x['emitter']==('P06' if int(row['sol'])<617 else 'P07'),'source clock')
    check(math.dist(x['source_xyz_m'],site)<1e-6 and abs(x['t']-f/24)<=.0000051,'source coordinates')
    eye=[float(row[k]) for k in 'xyz'];aim=[float(row['t'+k]) for k in 'xyz']
    dx,_,dz=[p-q for p,q in zip(site,eye)];ax,_,az=[p-q for p,q in zip(aim,eye)]
    distance=math.dist(eye,site);pn=1.5*(ax*dz-az*dx)/(distance*math.hypot(ax,az))
    pan=max(-.86,min(.86,pn+x['side']))
    for a,b in zip([x['distance_m'],x['pan'],x['air_delay_s']],[distance,pan,distance/240]):
        check(abs(a-b)<=.0000051,'receiver '+name)
    physical.append([f,name,site,distance,pan,distance/240])
check(len(physical)==19,'unexpected or missing source')
def segment(k,f,n=4000):return mono[k][(f-2092)*2000:(f-2092)*2000+n]
def db(x):return 20*math.log10(max(abs(x),1e-12))
def rms(x):return db(np.sqrt(np.mean(x*x)))
def pulse_db(k,f,n=4000):
    x=segment(k,f,n);freq=np.fft.rfftfreq(n,1/48000);amp=np.abs(np.fft.rfft(x*np.hanning(n)))*4/n
    return db(max(amp[(freq>=55)&(freq<=77)]))
levels={}
for k in ['foley','mix']:
    levels[k]=dict(before=[pulse_db(k,f) for f in timing[:6]],missed=pulse_db(k,openF-1),
                   quiet=[pulse_db(k,f) for f in range(bottomF+14,geom['reset']-4,6)],after=[pulse_db(k,f) for f in timing[6:]])
    p=levels[k]
    p['quietDrop_dB']=float(np.median(p['before']+p['after'])-np.median(p['quiet']))
    p['missingFirst_dB']=float(np.median(p['before'])-p['missed'])
check(levels['foley']['quietDrop_dB']>20 and levels['foley']['missingFirst_dB']>8,'inaudible pulse evidence')
voice=[x for x in cues if x['name'] in ['VO12','VO13']]
rmsPerFrame=[(f,rms(segment('dialogue',f,2000))) for f in range(2256,2399)]
for path in paths:check(hashes[str(path.relative_to(root))]==sha(path.read_bytes()),'changed input')
print(json.dumps(dict(result='PASS',hashes=hashes,checkedFrames=old['checkedFrames'],pcm=pcms,referencePaths=2093,changedShotId='27A',relabelledRows=sub.count(b',27A,P06,'),physical=physical,cycle=timing,levels=levels,voice=voice,lastSpokenFrame=max(f for f,x in rmsPerFrame if x>-55),voiceAtE14=[x for x in rmsPerFrame if x[0]>=2328 and x[1]>-55],scope='Clock, geometry, PCM, tone relative energy. Verify the meaning of the voice separately in the actual edit.'),indent=2))
