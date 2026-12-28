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
locations=json.loads((args.conform/'layout.json').read_text(encoding='utf-8'))
anchors=locations['anchors']
sites=locations['layout']
landings=json.loads((args.conform/'landings.json').read_text(encoding='utf-8'))
def site(id,x,y,z):
    r=sites[id]
    return [r['x']+x,r['y']+y,r['z']+z]
def emit(row,id,anchor):
    keys={'machine':'macro','latch':'macro','switch':'macro','clutch':'drive','reserve':'waterColumn','cut':'collar','connect':'macro','tripBank':'trip','busBank':'bus','storage':'store','rotor':'axis','oxygenLine':'axis','oxygenGrid':'oxygenGrid','balance':'waterGrid','weatherGrid':'grid','firstYield':'yieldMeter','answer':'macro','crown':'macro'}
    anchor=anchor or keys.get(row['rig'],'center')
    return anchors[id][anchor] if isinstance(anchor,str) else anchor
def location(row,source):
    ear=[float(row[i]) for i in ('x','y','z')]
    forward=[float(row[i])-v for i,v in zip(('tx','ty','tz'),ear)]
    dx,dy,dz=(x-y for x,y in zip(source,ear))
    dist=math.hypot(dx,dy,dz)
    projected=(-forward[2]*dx+forward[0]*dz)/(math.hypot(forward[0],forward[2])*dist)
    return ear,dist,projected
def occlusion(ear,source,id,day):
    # Conservative cylinder proxies only for intervening buildings.
    count=0
    dx,dy,dz=(x-y for x,y in zip(source,ear))
    for k in day['active']:
        if k==id or k[0] in 'PD':continue
        q=sites[k]
        scale=((q['x']-ear[0])*dx+(q['z']-ear[2])*dz)/max(.001,dx*dx+dz*dz)
        if .03<scale<.97 and ear[1]+scale*dy<anchors[k]['center'][1]*1.3:
            if math.hypot(ear[0]+dx*scale-q['x'],ear[2]+dz*scale-q['z'])<q['radius']*.43:
                count+=1
    return min(3,count)
streams={}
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
def noise(n,lo,hi,*keys):
    # A longer cut, a different call order, or a new sound must not alter
    # the noise in an existing take. Normalize on a fixed calibration head.
    assert keys
    uid=json.dumps([int(days['seed']),lo,hi,*keys],ensure_ascii=True,separators=(',',':'))
    key=hashlib.sha256(uid.encode('ascii')).digest()
    assert key.hex() not in streams,uid
    rng=np.random.Generator(np.random.PCG64(int.from_bytes(key[:16],'little')))
    cal=48000
    a=filt(rng.standard_normal(max(n,cal)).astype('f4'),lo,hi)
    anchor=a[:cal]
    scale=np.sqrt(np.mean(anchor**2))+.0000001
    streams[key.hex()]=dict(name=uid,calibration=hashlib.sha256(anchor.tobytes()).hexdigest(),samples=n)
    return a[:n]/scale
def osc(phase):return np.sin(2*pi*phase)
def local(sec):return np.arange(round(sec*SR))/SR
def db(amp):return round(float(20*np.log10(max(1e-12,amp))),3)
speech,fx,air,music=[buf() for _ in range(4)]
cue=[]
spots=[]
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
    if k==11:
        # Cut six frames of *silence* between the two sentences.  The last
        # voiced sibilant must clear the return to charging at f2256.
        assert en=="Three feeds just dropped out. We're drawing on the batteries."
        splice=2198*spf-round((at-.16)*SR)
        gap=6*spf
        overlap=480
        assert splice>overlap and splice+gap+overlap<len(x)
        assert np.max(np.abs(x[splice-overlap:splice+gap]))<.0005
        fade=ramp(np.linspace(0,1,overlap))
        x[splice-overlap:splice]=(1-fade)*x[splice-overlap:splice]+fade*x[splice+gap-overlap:splice+gap]
        x[splice:-gap]=x[splice+gap:].copy()
        x[-gap:]=0
    # 1 quiet early reflection, one very soft lower band return.
    add(speech,at-.16,x,0.0,1)
    add(speech,at-.129,x,-.34,.064)
    add(speech,at-.089,filt(x,154,4400),.48,.030)
    duck=np.maximum(duck,envelope(at-.22,at+b-a+.42,.23,.38))
    cue.append(dict(name='VO'+str(k+1).zfill(2),t=at,words=en))
music*=((1-.47*duck)*ramp((t-2.5)/.84)*ramp((143.3-t)/2.1))[:,None]
# Absolute film time, projected distance, occupancy and dust govern the ambience.
distance=interpolate('source_m')
tails={q['frame']:q for q in json.loads((args.conform/'room-bridge.json').read_text())}
for cut,handle in tails.items():
    edge=cut*spf; stop=edge+handle['releaseSamples']
    assert handle['previous']==rows[cut-1]['shot'] and handle['current']==rows[cut]['shot']
    assert abs(math.dist(handle['eye'],handle['source'])-handle['source_m'])<.000001
    # Last segment goes to the true outgoing lens position at the cut,
    # never to a listener in another building.
    distance[edge-spf:edge]=np.interp(t[edge-spf:edge],[(cut-1)/FPS,cut/FPS],
        [float(rows[cut-1]['source_m']),handle['source_m']])
    distance[edge:stop]=handle['source_m']+(distance[edge:stop]-handle['source_m'])*ramp(np.arange(stop-edge)/(stop-edge))
dust=interpolate('dust')
count=interpolate('modules')
motor=np.interp(t,np.arange(frames)/FPS,[float(days['days'][int(q['sol'])-1]['ledger']['energy']['produced']) for q in rows])
outside=np.interp(t,np.arange(frames)/FPS,[.14 if q['rig'] in ('latch','aisle','inside','cut','cabin','bunks','crown','answer') else 1.0 for q in rows])
# The machine oscillator uses the absolute production clock. The listener
# receives a local retarded copy, so shot changes cannot shift the carrier
# phase of any later shot. Use a short structure-only bridge at each cut.
load=0.28+.72*np.clip(motor/9500.,0.,1.)
phase=np.cumsum(49.6+.45*load+.045*osc(t*.434))/SR
motorSignal=osc(phase)+.38*osc(phase*2+.22)+.12*osc(phase*3)
low=motorSignal.copy()
start=0
while start<frames:
    end=start+1
    while end<frames and rows[end]['shot']==rows[start]['shot']:end+=1
    clip=slice(start*spf,end*spf)
    x=np.arange(start*spf,end*spf)
    positions=[float(q['source_m']) for q in rows[start:end]]
    release=0
    if end in tails:
        positions.append(tails[end]['source_m'])
        release=tails[end]['releaseSamples']
    dist=np.interp(x,np.arange(start,start+len(positions))*spf,positions)
    bridge=ramp((x-start*spf)/(.024*SR))*ramp((end*spf+release-1-x)/(.024*SR))
    delayed=x-dist*SR/240
    # Linear interpolation in source time, with no extrapolation before f0.
    base=np.clip(np.floor(delayed).astype('i8'),0,length-2)
    airPath=np.where(delayed>=0,motorSignal[base]+(delayed-base)*(motorSignal[base+1]-motorSignal[base]),0)
    low[clip]+=.31*bridge*(airPath-low[clip])
    start=end
# Incoming and outgoing propagation are evaluated separately. Add the
# decaying tail after the new listener's 24 ms fade-in has been calculated.
for cut,handle in tails.items():
    n=handle['releaseSamples']; k=cut*spf
    x=np.arange(k,k+n); u=x-handle['source_m']*SR/240
    arrival=np.interp(u,np.arange(int(u[0])-1,int(u[-1])+3),
        motorSignal[int(u[0])-1:int(u[-1])+3])
    low[k:k+n]+=.31*ramp((k+n-1-x)/n)*(arrival-motorSignal[k:k+n])
close=1/(1+distance/47)
wind=(.73+.14*osc(t*.071)+.1*osc(.234*t+.1))*(.0037+(.019*dust**1.2))*outside
for ch in range(2):
    air[:,ch]+=noise(length,45,366,'environment',ch)*wind
    air[:,ch]+=noise(length,340,1450,'environment',ch)*wind*(.116+dust*.11)
    air[:,ch]+=noise(length,185,820,'environment',ch)*(.0019+.0022*(1-outside))*close
    air[:,ch]+=low*(.0029+.0071*load)*(.86+.15*close)
    air[:,ch]+=noise(length,32,78,'environment',ch)*(.00078+.00157*load)
air*=((1-.89*envelope(0,2.6,.01,.7))*(1-.35*duck)*ramp((143.7-t)/3.3))[:,None]
# Material impulse bank. Each impact has a mechanical return channel plus two
# short reflections. Projected distance attenuates and delays the airborne component.
def hit(sec,kind='steel',amp=.20,side=0.0,anchor=None,tag=None,mass=1.0,emitter=None):
    if sec<0 or sec>=length/SR:return
    j=min(frames-1,max(0,round(sec*FPS)))
    r=rows[j]
    active=days['days'][int(r['sol'])-1]
    emitter=emitter or r['id']
    assert emitter in active['active'],(emitter,r)
    xyz=emit(r,emitter,anchor)
    ear,dist,projection=location(r,xyz)
    walls=occlusion(ear,xyz,emitter,active)
    pan=np.clip(projection*1.5+side,-.86,.86)
    a=local(1.42)
    bands={'steel':[(194,.9,.12),(478,.53,.135),(1317,.43,.086),(2937,.33,.049),(4861,.21,.025)],
           'clamp':[(127,.7,.102),(692,.43,.124),(1837,.62,.064),(3471,.25,.066)],
           'foot':[(49,.88,.164),(93,.58,.12),(148,.58,.08),(374,.2,.024)],
           'relay':[(372,.77,.036),(1188,.81,.034),(2196,.54,.026),(5412,.17,.05)]}[kind]
    x=np.zeros(len(a))
    for hz,g,decay in bands:
        x+=g*osc(hz*a/(mass**.31)+.021*osc(42*a))*np.exp(-a/decay)
    x+=noise(len(a),150,11300,'contact',kind,emitter,tag,round(sec*SR),xyz)*np.exp(-a/.008)*.48
    # This contactor sits in a ribbed body on the long feed and a
    # smaller relay box on H01. Both transmit a muted, low mechanical knock.
    if tag and tag.endswith((' outward',' repeat')):
        box=tag.endswith(' repeat')
        x*=.43*np.exp(-a/.044)
        v=1.15 if box else .94
        x+=(1.11*osc(v*116*a/(mass**.27))+.74*osc(v*219*a)+.35*osc(v*641*a))*np.exp(-a/(.047 if box else .072))
        x+=.57*noise(len(a),340,6000,'solenoid',tag)*np.exp(-a/.010)
        x+=.54*osc((v*270+6)*a)*np.exp(-np.maximum(0,a-.007)/.022)*ramp((a-.007)/.00094)
    if tag and tag.startswith('E18 ') and (tag.endswith(' wheels') or tag.endswith(' pallet')):
        x+=.54*noise(len(a),160,2520,'guide',tag)*np.exp(-a/.020)
        x+=.93*osc(243*a)*np.exp(-a/.068)
    x*=ramp(a/.00055)
    x=x/np.max(np.abs(x))
    gain=amp*(1+dist/18)**(-.4)
    cutoff=max(750.,12700./((1+dist/29.)*(1+.87*walls)))
    wet=filt(x,25,cutoff)*.72**walls
    add(fx,sec,x,pan,.66*gain)
    add(fx,sec+dist/240,wet,pan,.48*gain)
    add(fx,sec+.019+dist/250,wet,-pan*.47,.14*gain)
    add(fx,sec+.057+dist/240,wet,-pan*.82,.069*gain)
    spots.append([round(sec*SR),emitter,kind,xyz,mass,amp,tag or kind])
    cue.append(dict(name=tag or kind,t=round(sec,5),frame=j,sol=int(r['sol']),id=r['id'],emitter=emitter,source_xyz_m=xyz,side=float(side),occluders=walls,resonance_ratio=mass,shape=kind,pan=round(float(pan),5),distance_m=round(dist,5),air_delay_s=round(dist/240,5)))
def servo(start,end,gain,pan=.0,fr=255):
    if start>=length/SR:return
    a=local(end-start)
    w=ramp(a/.045)*ramp((end-start-a)/.063)
    rotor=osc(np.cumsum((fr*(.29+.71*w)+.8*osc(a*39)))/SR)
    x=(.45*rotor+.17*osc(a*fr*2.08)+.45*noise(len(a),520,1890,'drive',fr,round(start*SR),pan))*.8*w
    add(fx,start,x,pan,gain)
def wind_burst(start,end,amp):
    a=local(end-start)
    g=ramp(a/.16)*ramp((end-start-a)/.125)
    j=round(start*SR)
    d=dust[j:j+len(a)]
    cover=outside[j:j+len(a)]
    # Dust flux and gusts drive the radiator and the left-to-right grit.
    # No independent pseudo-landing rumble beneath the storm.
    g*=d*cover*(.72+.18*osc(.72*a)+.10*osc(1.35*a))
    core=noise(len(a),43,245,'weather',round(start*SR))+.15*noise(len(a),385,2380,'weather',round(start*SR))
    add(fx,start,g*(core+.39*osc(87*a+1.2*osc(2.75*a))),.03,amp)
    for side in [-.69,.69]:
        add(fx,start+.010+.044*(side+1),g*noise(len(a),70,410,'weather',round(start*SR),side),side,.35*amp)
        rasp=noise(len(a),1420,6320,'weather',round(start*SR),side)*np.power(np.abs(noise(len(a),28,55,'weather',round(start*SR),side)),2)
        add(fx,start+.003+.041*(side+1),rasp*g,side,.07*amp)
# A continuous source follows the centroid of the four engine bells. Keep
# its structure channel sync-locked. Interpolating the airborne path delay
# yields Doppler within each cut; never infer velocity across a picture cut.
plume=json.loads((args.conform/'plume.json').read_text(encoding='utf-8'))
flight_log=[]
def flyby(ev):
    path=[p for p in plume if p['event']==ev['id']]
    t0=path[0]['f']/FPS-.38
    end=next(p for p in path if not p['thrust'])['f']/FPS
    assert end==landings[ev['id']]['touch']/FPS
    timeline=local(end-t0+.5)
    clock=timeline+t0
    env=ramp(timeline/.18)*ramp((end+.035-clock)/.135)
    broad=noise(len(clock),33,218,'flight',ev['id']); hiss=noise(len(clock),285,5250,'flight',ev['id'])
    body=osc(np.cumsum(45.1+6.6*env+1.54*osc(timeline*2.3))/SR)*.50
    flow=env*(broad+body+.172*hiss)
    baffled=filt(flow,26,490)
    begin=0
    records=[]
    while begin<len(path):
        stop=begin+1
        while stop<len(path) and path[stop]['rig']==path[begin]['rig']:stop+=1
        piece=path[begin:stop]
        cabin=piece[0]['rig']=='cabin'
        ptime=np.array([p['f']/FPS for p in piece])
        dist=[];pans=[];walls=[]
        for p in piece:
            row=rows[p['f']]
            ear,dd,pp=location(row,p['xyz'])
            assert math.dist(p['ear'],ear)<.000001
            dist.append(dd)
            pans.append(min(.85,max(-.85,pp*1.5)))
            walls.append(occlusion(ear,p['xyz'],p['id'],days['days'][p['sol']-1])+int(cabin))
        attenuation=1/(1+np.interp(clock,ptime,dist)/32)**.63
        pan=np.interp(clock,ptime,pans)*(.4 if cabin else 1)
        occ=np.interp(clock,ptime,walls)
        delay=np.interp(clock,ptime,dist)/240
        # Short equal-clock overlap bridges listener changes without pitch jumps.
        gate=(ramp((clock-ptime[0]+.017)/.034) if begin else 1.)
        if stop<len(path):gate=gate*ramp((path[stop]['f']/FPS-clock+.017)/.034)
        for i,p in enumerate(piece):
            records.append(dict(frame=p['f'],xyz=p['xyz'],listener=p['ear'],event=p['event'],
                rig=p['rig'],thrust=p['thrust'],distance_m=dist[i],azimuth_pan=pans[i],
                received_pan=pans[i]*(.4 if cabin else 1),occlusion=walls[i],air_s=dist[i]/240,
                pathSlope=0 if not i else (dist[i]-dist[i-1])*FPS/240))
        # Baffled upper register when listening through a pressure hull.
        dry=(.56 if cabin else .32)*baffled
        airpath=np.interp(clock-delay,clock,baffled if cabin else flow,left=0,right=0)
        y=attenuation*gate*(.051*dry+.062*airpath*.67**occ)
        for ch,sign in enumerate([-1.,1.]):
            x=y*np.sqrt(1+sign*pan)
            k=round(t0*SR);n=min(len(x),length-k)
            fx[k:k+n,ch]+=x[:n]
        begin=stop
    flight_log.extend(records)


def grid_trip(ev):
    b=json.loads((args.conform/'bus.json').read_text(encoding='utf-8'))
    id=b['id']
    assert ev['targets']==b['generatorIds'] and id=='P07'
    # A 4 Hz cycle pickup drops its next expected low pulse. The three
    # simultaneous electrical releases are distinct from the two end stops.
    for j,p in enumerate(b['pilot']):
        hit(p['f']/FPS,'foot',.158 if j%2==0 else .114,0,p['xyz'],'bus cycle',.385,p['origin'])
    for feed,xyz in zip(ev['targets'],b['contacts']):
        hit(b['open']/FPS,'relay',.092,0,xyz,feed+' disconnected',.79,id)
        hit(b['seats']/FPS,'steel',.142,0,xyz,feed+' seated',1.23,id)
    for j,stop in enumerate(b['stops']):
        hit(b['bottom']/FPS,'clamp',.259,0,stop,'bus stop '+str(j+1),1.67,id)
    # The drive is tied to the frame derivative of the 480 mm slide.
    for lo,hi in [(b['first'],b['bottom']),(b['reset'],b['seats'])]:
        points=[q for q in b['samples'] if lo<=q['f']<=hi]
        x=local((hi-lo)/FPS)
        gap=np.interp(x*FPS,range(len(points)),[q['gap'] for q in points])
        speed=np.abs(np.gradient(gap))*SR
        _,dist,pan=location(rows[lo],b['contacts'][1])
        motor=osc(np.cumsum(76+89*speed)/SR)+.24*noise(len(x),443,2580,'trip drive',lo)
        dry=motor*speed*ramp(x/.018)*ramp((x[-1]-x)/.018)
        add(fx,lo/FPS,dry,pan,.037)
        add(fx,lo/FPS+dist/240,filt(dry,60,3400),pan,.013)
    # Converter whine represents instantaneous direction of the displayed
    # daily net transfer, not an engineering prediction of current or load.
    for first,last in [(b['bottom'],b['reset']),(b['seats'],b['full'])]:
        samples=[q for q in b['samples'] if first<=q['f']<last]
        sec=first/FPS
        index=np.arange(len(samples)*spf)
        t=index/SR
        field=np.arange(len(samples))*spf
        rate=np.interp(index,field,[s['delta']/2200 for s in samples])
        distance=[];stereo=[]
        for s in samples:
            _,dist,pan=location(rows[s['f']],anchors[id]['store'])
            distance.append(dist);stereo.append(pan)
        d=np.interp(index,field,distance);pan=np.interp(index,field,stereo)
        # The phase clock is the inverter, not the varying camera distance.
        phase=np.cumsum(97+rate*8+.48*osc(t*2.1))/SR
        body=.78*osc(phase)+.36*osc(phase*2)+.23*osc(phase*9)
        dry=body*(.93+.07*osc(t*6))*ramp(t/.12)*ramp((t[-1]-t)/.16)
        dry*=.026/(1+d/22)
        # Avoid interpreting editorial cuts as a physical speed.
        src=0
        while src<len(samples):
            stop=src+1
            while stop<len(samples) and rows[first+stop]['shot']==rows[first+src]['shot']:stop+=1
            a=src*spf;c=stop*spf
            di=np.interp(index[a:c],field[src:stop],distance[src:stop])
            reflected=np.interp(index[a:c]-di*SR/240,index,dry,left=0)
            tissue=ramp((index[a:c]-a)/672)*ramp((c-1-index[a:c])/672)
            l,r=a+first*spf,c+first*spf
            for ch,direction in [(0,-1),(1,1)]:
                fx[l:r,ch]+=np.sqrt((1+direction*np.clip(pan[a:c],-.84,.84))*.5)*(.62*dry[a:c]+.38*reflected*tissue)
            src=stop

def terminal(ev):
    bank=json.loads((args.conform/'terminal.json').read_text(encoding='utf-8'))
    pad=bank['id']
    assert (bank['event'],pad)==(ev['id'],'D02')
    a,b,c=bank['transitions']
    # The drive is not constant speed. Use the horizontal carriage speed and
    # then vertical detent velocity, preserving the intervening hold.
    for start,end,channel,at,fr,gain in [(bank['first'],a['frame'],'travel',a['xyz'],154,.034),
                                          (a['frame']+1,b['frame'],'drop',b['xyz'],215,.029)]:
        pts=[r for r in bank['samples'] if start<=r['f']<=end]
        dx=np.maximum(np.gradient([r[channel] for r in pts]),0)
        speed=np.interp(np.arange((end-start)*spf)/spf,np.arange(len(dx)),dx/np.max(dx))
        t=np.arange(len(speed))/SR
        drive=osc(np.cumsum(fr*(.48+.84*speed))/SR)
        dry=(drive+.37*noise(len(t),287,2300,'D02 motor',channel))*speed*ramp(t/.031)*ramp((t[-1]-t)/.035)
        _,d,p=location(rows[start],at)
        add(fx,start/FPS,dry,p,gain*.72)
        add(fx,start/FPS+d/240,dry,p,gain*.32/(1+d/26))
    for item,kind,level,mass in [(a,'steel',.225,1.55),(b,'clamp',.251,1.08),(c,'relay',.104,.47)]:
        hit(item['frame']/FPS,kind,level,0,item['xyz'],'D02 '+item['name'],mass,pad)
    # Instrument telemetry from the two energised rows, not acoustic LED noise.
    for pair in bank['circuits']:
        hit(pair['frame']/FPS,'relay',.053,0,pair['xyz'],pair['name'],.61,pad)

def compressor(ev):
    bank=json.loads((args.conform/'compressor.json').read_text(encoding='utf-8'))
    pad=bank['id']
    assert (ev['id'],pad)==('E09','O02')
    # The two poles open together, run to a shared mechanical stop, then
    # meet again. No load pulse from the isolated unit while it is stopped.
    for i,post in enumerate(bank['electrodes']):
        hit(bank['firstOpen']/FPS,'relay',.163,0,post,'O02 pole '+str(i+1)+' opens',.98,pad)
        hit(bank['contact']/FPS,'clamp',.155,0,post,'O02 pole '+str(i+1)+' seats',1.12,pad)
    hit(bank['fullyOpen']/FPS,'clamp',.165,.02,bank['stop'],'O02 limit',1.23,pad)
    servo((bank['contact']-5)/FPS,bank['contact']/FPS,.013,.39,240)
    # Eight vanes pass a fixed casing. Turn the low pulse train into
    # audible structure-borne harmonics. The pilot channel is a sonification.
    points=bank['samples']
    first=points[0]['f']
    idx=np.arange(len(points)*spf)
    pf=[q['f'] for q in points]
    sample=idx/spf+first
    pan=[];delay=[];trans=[];atten=[]
    for q in points:
        r=rows[q['f']]
        ear,dd,pp=location(r,bank['axis'])
        assert math.dist(ear,q['eye'])<1e-6
        oc=occlusion(ear,bank['axis'],pad,days['days'][q['sol']-1])
        trans.append(.73**oc);pan.append(np.clip(pp*1.5,-.86,.86))
        delay.append(dd/240*SR);atten.append(1/(1+dd/22)**.6)
    def curve(key):return np.interp(sample,pf,[q[key] for q in points])
    cycle=-curve('angle')/2/np.pi*bank['blades']
    speed=curve('speed')
    edge=ramp(idx/(.074*SR))*ramp((len(idx)-idx)/(.095*SR))
    pressure=.78+.18*osc(cycle)+.04*osc(cycle*2.12)
    surface=noise(len(idx),321,1870,'compressor',pad)
    y=(.89*osc(cycle*13)+.42*osc(cycle*26+.003)+.29*osc(cycle*37)+.206*surface)*pressure*edge*speed
    # Delay slopes are continuous within one shot. Never Doppler the listener cut.
    a=0;dry=np.zeros(len(y));wet=np.zeros(len(y))
    while a<len(points):
        b=a+1
        while b<len(points) and points[b]['rig']==points[a]['rig']:b+=1
        seg=slice(a*spf,b*spf)
        def band(values):return np.interp(sample[seg],pf[a:b],values[a:b])
        dry[seg]=y[seg]*.56
        wet[seg]=np.interp(idx[seg]-band(delay),idx,y,left=0,right=0)*band(trans)*.63
        a=b
    force=.021*(dry+wet)*np.interp(sample,pf,atten)
    for ch,sign in enumerate([-1,1]):
        fx[first*spf:first*spf+len(idx),ch]+=force*np.sqrt(1+sign*np.interp(sample,pf,pan))
    # Only the neighbouring unit provides the distant tick during the hold.
    for f in (1636,1648,1660,1672):
        hit(f/FPS,'relay',.063,0,'axis','O03 response',1.33,'O03')
    cue.append(dict(name='O02 blade signal',t=round(first/FPS,5),frame=first,sol=points[0]['sol'],
                    id=pad,emitter=pad,source_xyz_m=bank['axis'],blades=bank['blades'],shape='drive',
                    pan=round(float(pan[0]),5),side=0,air_delay_s=round(delay[0]/SR,5),
                    distance_m=round(delay[0]*240/SR,5),
                    haltFrame=bank['halt'],contactFrame=bank['contact'],nominalFrame=bank['nominal'],
                    stoppedDirectPeak=float(np.max(np.abs(dry[(bank['halt']-first)*spf:(bank['contact']-first)*spf])))))

# Opening latch and a return in the far field at the close.
servo(.36,.9,.021,.06,375)
for stroke in json.loads((args.conform/'lock.json').read_text()):
    assert round(stroke['t']*SR)==stroke['sample']
    hit(stroke['t'],stroke['shape'],stroke['gain'],0,stroke['xyz'],stroke['name'],1.,'T01')
    cue[-1].update(emissionSample=stroke['sample'],firstExposure=stroke['visible'])
hit(1.816,'relay',.045,-.43,'center','acknowledgement')
span={}
for i,row in enumerate(rows):
    day=int(row['sol'])
    if day not in span:span[day]=[i,i]
    span[day][1]=i
for rec in days['modules']:
    day=rec['sol']
    if day==1 or rec['id']=='D02':continue
    first,last=span[day];at=(first+.55*(last-first))/FPS
    hit(at,'relay',.087,0,'macro',rec['id']+' commissioned',emitter=rec['id'])
for ev in days['events']:
    a,b=span[ev['start']][0],span[ev['end']][1]
    lo,hi=a/FPS,(b+1)/FPS
    if ev['kind']=='supply':
        contact=landings[ev['id']]
        ground=contact['touch']/FPS
        pad=contact['id']
        flyby(ev)
        for j,foot in enumerate(contact['feet']):
            # Separate turbine low end from all four simultaneous physical foot contacts.
            hit(ground,'foot',[.227,.204,.198,.209][j],0,foot,ev['id']+' strut '+str(j+1),2.66+.04*j,pad)
        hit(contact['compress']/FPS,'steel',.133,0,site(pad,0,1.562-contact['travel_m'],0),ev['id']+' peak compression',2.14,pad)
        hit(contact['rebound']/FPS,'relay',.075,0,site(pad,0,1.562,0),ev['id']+' suspension settled',1.19,pad)
        servo((contact['opening']-1)/FPS,contact['ramp']/FPS,.025,.16,143)
        hit(contact['ramp']/FPS,'clamp',.192,.12,contact['toe'],ev['id']+' ramp',1.44,pad)
        if ev['start']>=377:
            # One rigid axle crosses the lower guide at a time. Its sound
            # originates between the simultaneous left/right contacts.
            servo(contact['roll']/FPS,contact['stop']/FPS,.019,.03,91)
            for axle in contact['axles']:
                hit(axle['f']/FPS,'foot',.253 if ev['id']=='E18' else .134,0,axle['xyz'],ev['id']+' '+axle['key']+' wheels',.865,pad)
        hit(contact['stop']/FPS,'steel',.186 if ev['id']=='E18' else .104,-.22,contact['pallet'],ev['id']+' pallet',1.35,pad)
    if ev['id']=='E09':
        compressor(ev)
    elif ev['id']=='E13':
        grid_trip(ev)
    elif ev['kind']=='fault':
        for index,t0 in enumerate(np.arange(lo-3.,lo-.11,.5)):
            hit(t0,'foot' if index%2==0 else 'relay',.124,-.28+.54*(index%2),tag='load pulse')
        hit(lo-.075,'clamp',.162,-.24,tag=ev['id']+' trip')
        if ev['id']=='E05':
            hit(961/FPS,'relay',.129,-.31,tag='I02 isolation')
            hit(967/FPS,'foot',.275,.07,tag='I02 brake',mass=1.95)
            for m in range(8):
                hit(lo+.33+m*.50,'relay',.103,0,'drive','I01 pulse',emitter='I01')
            hit(1060/FPS,'clamp',.187,-.12,tag='I02 live')
        servo(lo-.46,lo-.025,.023,.18,181)
        for j in range(len(ev['targets'])):
            hit(hi+j*.124,'steel',.201,-.49+j*.45,anchor='macro',tag=ev['id']+' reclose',emitter=ev['targets'][j])
        servo(hi,hi+1.38,.018,-.24,171)
        for j in range(4):hit(hi+.18+j*.5,'foot',.128,.35,tag='load returns')
    if ev['kind']=='storm':
        wind_burst(lo,hi,.023)
    if ev['id']=='E03':
        m=(b-a)/FPS
        servo(lo+.072*m,lo+.561*m,.022,-.23,110)
        hit(lo+.561*m,'foot',.214,-.23,'lower',tag='B01 lift seat',mass=1.9)
        servo(lo+.512*m,lo+.809*m,.017,.23,244)
        hit(lo+.809*m,'clamp',.189,.19,tag='B01 pressure door')
        hit(lo+.934*m,'relay',.116,.48,tag='B01 interlock')
    elif ev['id']=='E11':
        terminal(ev)
    elif ev['kind']=='expansion':
        servo(lo,lo+.71,.018,.31,327)
        hit(lo+.71,'clamp',.171,.2,tag=ev['id']+' connected')
for s in [7.1,7.55,8.,8.45,8.9,9.4]:
    hit(s,'foot',.098,side=-.21,tag='well piston')
servo(9.015,11.91,.014,-.055,164)
for s in [20.71,21.27,21.83,22.39,22.95]:
    hit(s,'foot',.064,.21*math.cos(5.61*s),tag='walkway transducer')
servo(19,20.52,.019,-.3,215)
hit(493/FPS,"clamp",.121,-.17,anchor=site("G01",5.02,.159,7.3595),tag="first harvest",emitter="G01")
if frames>1451:
    servo(1430/FPS,1450/FPS,.021,-.3,215)
    hit(1451/FPS,"clamp",.132,-.17,anchor=site("G04",5.02,.159,7.3595),tag="fourth harvest",emitter="G04")
receipt=json.loads((args.conform/'receipt.json').read_text())
if receipt:
    # End stops in the G09 vestibule replace the single-frame dispatch.
    servo(2479/FPS,2487/FPS,.015,-.17,243)
    servo(2487/FPS,2497/FPS,.022,-.11,179)
    hit(2497/FPS,'clamp',.152,-.17,site('G09',5.02,.159,7.3595),'ninth harvest',.96,'G09')
    # Separate rolling, lifting, gripping and confirmation. Unit pitch is a
    # design reference, not the declared mass of the entire delivery.
    r=receipt
    assert landings['E15']['stop']==r['stop'] and r['id']=='D02'
    for channel,begin,finish,place,fr,gain in [
        ('lift',r['stop'],r['seat'],r['shoes'][-1],98,.037),
        ('angle',r['seat'],r['lock'],r['pivot'],205,.029)]:
        v=[a for a in r['path'] if begin<=a['f']<=finish]
        n=(finish-begin)*spf
        q=np.arange(n)/spf
        p=np.arange(len(v))
        rate=np.abs(np.gradient(np.interp(q,p,[a[channel] for a in v])))*SR
        speed=rate/np.max(rate)
        ear=[location(rows[a['f']],place)[1:] for a in v]
        pan=np.interp(q,p,[np.clip(x[1]*1.5,-.86,.86) for x in ear])
        delay=np.interp(q,p,[x[0]/240 for x in ear])
        phase=np.cumsum(fr*(1+.75*speed))/SR
        tone=.59*osc(phase)+.26*osc(phase*2.43)+.26*noise(n,265,3140,'coupling motor',channel,begin)
        dry=tone*speed*ramp(q/.65)*ramp((q[-1]-q)/.84)
        airpath=np.interp(q-delay*FPS,q,filt(dry,70,5600),left=0,right=0)
        src=gain*(.62*dry+.42*airpath)
        for ch,sign in enumerate([-1,1]):
            fx[begin*spf:finish*spf,ch]+=src*np.sqrt(1+sign*pan)
    for j,pt in enumerate(r['shoes']):
        hit(r['seat']/FPS,'foot',.088,0,pt,'E15 shoe '+str(j+1),1.33,'D02')
    hit(r['lock']/FPS,'clamp',.281,0,r['jaw'],'E15 jaw',1.09,'D02')
def release_signal(permit):
    if not permit:return
    event=permit['event']
    # The panel is an indicator, not 32 tiny motors. One linear actuator,
    # one contact, one mechanical transient from the verified fixed pole.
    start,end=permit['stop'],permit['exit']
    assert start==landings[event]['stop'] and event in ('E16','E18')
    u=[p for p in permit['path'] if start<=p['f']<=end]
    q=np.arange((end-start)*spf)/spf
    a=np.arange(len(u))
    gap=np.interp(q,a,[p['gap'] for p in u])
    speed=-np.gradient(gap)*SR
    mixrate=speed/np.max(speed)
    move=osc(np.cumsum(134+205*speed)/SR)+.34*noise(len(q),520,3640,'exit servo',start)
    tissue=mixrate*ramp(q/.45)*ramp((q[-1]-q)/.78)
    loc=[location(rows[p['f']],p['tip'])[1:] for p in u]
    az=np.clip(np.interp(q,a,[k[1] for k in loc])*1.5,-.86,.86)
    dt=np.interp(q,a,[k[0]/240 for k in loc])
    dry=.023*tissue*move
    retarded=np.interp(q-dt*FPS,q,filt(dry,80,4900),left=0,right=0)
    for ch,s in enumerate([-1,1]):
        fx[start*spf:end*spf,ch]+=(.68*dry+.42*retarded)*np.sqrt(1+s*az)
    hit(end/FPS,'relay',.293,0,permit['contact'],event+' exit permit',1.22,'D02')
release_signal(json.loads((args.conform/'permit.json').read_text()))
release_signal(json.loads((args.conform/'last-permit.json').read_text()))
if frames==3456:
    # The return is a physical repeater on H01, visible in the T01 crown.
    # Stage one voice per contact. Do not manufacture eight more on T01.
    proof=json.loads((args.conform/'finale.json').read_text())
    assert proof['start']==3264 and len(proof['path'])==192
    for s in proof['cues']:
        hit(s['t'],s['shape'],s['gain'],0,s['xyz'],s['name'],s['mass'],s['emitter'])
        cue[-1].update(emissionSample=s['emissionSample'],firstExposure=s['firstExposure'])
    # Follow the inspection bolt velocity in both directions. Keep the final
    # free ring-down exposed, as in the first shot.
    start,stop=141.25,142.36
    h=[x for x in proof['path'] if start*FPS-1<=x['f']<=stop*FPS+1]
    tick=np.arange(round(start*SR),round(stop*SR))
    disp=np.interp(tick/SR,[x['f']/FPS for x in h],[x['gap'] for x in h])
    speed=np.abs(np.gradient(disp))*SR
    rate=np.minimum(1,speed/.40)
    note=osc(np.cumsum(89+277*rate)/SR)
    body=(.54*note+.32*noise(len(tick),112,1440,'inspection','T01'))*rate
    body*=ramp((tick-tick[0])/1200)*ramp((tick[-1]-tick)/1200)
    for i,sign in enumerate([-1,1]):
        fx[tick,i]+=.029*body*np.sqrt(1+sign*.13)
    # Lower the harmonic wash under the last four long-range relays.
    music*=(1-.42*envelope(137.24,139.70,.50,.24))[:,None]
    # The score recedes before the last landing and leaves the brass and
    # steel responses alone. No new musical source is required.
    music*=(1-ramp((t-123.6)/1.4)*(1-ramp((t-128.8)/1.4)))[:,None]
    music*=ramp((140.33-t)/1.08)[:,None]
    air*=ramp((142.20-t)/1.35)[:,None]
fx*=(1-(.32-.24*envelope(136.06,139.67,.24,.21))*duck)[:,None]
# Whole-program trim and common gain control keep all stems exactly additive.
tracks={'dialogue':speech,'foley':fx,'ambience':air,'score':music}
master=sum(tracks.values())
window=(ramp(t/.025)*ramp((length/SR-t)/.24)).astype('f4')
# Keep both a conventional (L+R)/2 downmix and equal-power summation
# below full scale, including the short high-crest togetherness of the latch.
peak=np.maximum(np.max(np.abs(master),axis=1),np.abs(master.sum(axis=1))*.616)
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
(dest/'site.json').write_text(json.dumps(sorted(spots,key=lambda x:x[0]),separators=(',',':'),ensure_ascii=False)+'\n')
(dest/'sound-cues.json').write_text(json.dumps(sorted(cue,key=lambda x:x['t']),ensure_ascii=False,indent=2)+'\n')
(dest/'flight.json').write_text(json.dumps(flight_log,indent=1)+'\n')
(dest/'streams.json').write_text(json.dumps(streams,indent=1,sort_keys=True)+'\n')
(dest/'mix.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(info,indent=1))

