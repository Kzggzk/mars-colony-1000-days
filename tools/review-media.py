"""Read-only verification of event edit, selected JPEGs, and AAC against PCM.
python3 -B review-media.py ROOT WORK_QA/events-07-r3 E13 E14
"""
import array,math,json,csv,hashlib,pathlib,re,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]);location=Path(sys.argv[2])
def check(ok,why):
    if not ok:raise ValueError(why)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
state=json.loads((root/'data/state.json').read_text())
framefile=root/'.cache/conform/frames.csv'
clock=list(csv.DictReader(framefile.read_text().splitlines()))
wav=root/'.cache/sound/mix.wav'
digest={str(p.relative_to(root)):sha(p) for p in [framefile,root/'data/state.json',wav]}
summary={};shared={};overlap=[]
for key in sys.argv[3:]:
    p=location/key;v=p/'review.mp4';meta=p/'review.json';r=json.loads(meta.read_text())
    check(r['event']==next(q for q in state['events'] if q['id']==key),key+' event')
    check(sha(v)==r['sha256'],key+' file')
    check(len(r['records'])==r['frames']==r['last']-r['first']+1,key+' range')
    check(len(set(row[-1] for row in r['records']))==r['frames'],key+' duplicate source frame')
    for j,record in enumerate(r['records']):
        f,tc,sol,ph,tar,nc,nu,off,ev,dust,ship,h=record;d=state['days'][sol-1]
        check(f==r['first']+j and tc==clock[f]['tc'] and int(clock[f]['sol'])==sol and clock[f]['id']==tar,key+' time')
        check(abs(ph-float(clock[f]['phase']))<=5.51e-6,key+' phase')
        check([nc,nu,off,ev,dust]==[d['population'],d['moduleCount'],'|'.join(d['offline']),'|'.join(d['eventIds']),round(d['dust'],4)],key+' state')
        if f in r['shots']:check(sha(p/f'f{f:04}-s{sol:04}.jpg')==h,key+' JPEG '+str(f))
        check(ship=='|'.join(o for e in state['events'] if e['start']==sol and e['kind']=='supply' for o in e['targets']),key+' carrier')
        if f in shared:
            check(record==shared[f],key+' overlap '+str(f));overlap.append(f)
        shared[f]=record
    cmd=['ffmpeg','-xerror','-i',str(v),'-vf','blackdetect=d=0.041:pix_th=0.04,freezedetect=n=-58dB:d=0.16','-af','ebur128=peak=true','-f','null','-']
    log=subprocess.run(cmd,capture_output=True,text=True,check=True).stderr
    check('960x540' in log and '24 fps' in log and '48000 Hz, stereo' in log,key+' format')
    check('black_start' not in log and 'freeze_start' not in log,key+' black/freeze')
    check(int(re.findall(r'frame=\s*(\d+)',log)[-1])==r['frames'],key+' decoded length')
    def decode(path,seek=0):
        return array.array('f',subprocess.check_output(['ffmpeg','-v','error','-ss',str(seek),'-i',str(path),'-vn','-t',str(r['frames']/24),'-ac','1','-f','f32le','-']))
    ref=decode(wav,r['first']/24);actual=decode(v)
    check(len(actual)==len(ref)==r['frames']*2000,key+' audio duration')
    def corr(offset=0,step=513):
        pairs=[(ref[j],actual[j+offset]) for j in range(4096,len(ref)-4096,step)]
        return sum(x*y for x,y in pairs)/math.sqrt(sum(x*x for x,y in pairs)*sum(y*y for x,y in pairs))
    best=max(range(-3000,3001,8),key=corr);best=max(range(best-7,best+8),key=corr)
    check(best==0 and corr(best)>.995 and corr(0,1)>.995,key+' time alignment or mix')
    summary[key]=dict(sha256=sha(v),reviewSha256=sha(meta),renderer=r['renderer'],checkedJPEGs=len(r['shots']),count=r['frames'],first=r['first'],last=r['last'],audioSamples=len(actual),bestShift=best,monoCorrGrid=corr(best),monoCorrDense=corr(0,1),blackAndFreeze=0,loudness=' '.join(log.split('Summary:')[-1].split('dBFS')[0].split())+' dBFS')
for f,h in digest.items():check(sha(root/f)==h,'changed '+f)
print(json.dumps(dict(result='PASS',hashes=digest,scope='24p, 960x540, 48 kHz, selected JPEGs, chronology and AAC fold-down against PCM',commonFrames=overlap,totalDistinctFrames=len(shared),reports=summary),indent=2))
