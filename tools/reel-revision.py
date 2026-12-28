"""Bound a visual-only pick-up to a list of allowed frames. Verify the
container audio and same-length origin sheets from both versions."""
from pathlib import Path
import argparse,hashlib,json,subprocess as sp,csv

a=argparse.ArgumentParser()
a.add_argument('before',type=Path)
a.add_argument('after',type=Path)
a.add_argument('oldClock',type=Path)
a.add_argument('newClock',type=Path)
a.add_argument('--allowed',required=True)
a.add_argument('--fields',default='lens_mm')
args=a.parse_args()
if not __debug__: raise ValueError('Assertions are required')
def sha(b):return hashlib.sha256(b).hexdigest()
def reel(p):
    j=json.loads((p/'review.json').read_bytes())
    f=p/'review.mp4'
    assert sha(f.read_bytes())==j['sha256']
    audio=sp.check_output(['ffmpeg','-loglevel','error','-i',str(f),'-vn','-ar','48000','-ac','2','-f','s32le','-'])
    assert len(audio)>=j['frames']*2000*8
    assert [r[0] for r in j['records']]==list(range(j['first'],j['last']+1))
    for z in p.glob('f*-s*.jpg'):
        n=int(z.name.split('-')[0][1:])
        assert sha(z.read_bytes())==j['records'][n-j['first']][-1]
    return j,sha(audio),len(audio)//8
def clock(p):
    with p.open() as f:return list(csv.DictReader(f))
def allowed():
    for s in args.allowed.split(','):
        v=[int(k) for k in s.split('-')]
        assert 1<=len(v)<=2 and v[0]<=v[-1]
        yield from range(v[0],v[-1]+1)
frames=set(allowed())
first,a,n=reel(args.before)
last,b,m=reel(args.after)
assert n==m and a==b and first['event']==last['event'] and first['frames']==last['frames']
assert first['columns']==last['columns']
diff=[]
for p,q in zip(first['records'],last['records']):
    assert p[:-1]==q[:-1]
    if p[-1]!=q[-1]:diff.append(p[0])
assert sorted(frames)==diff
c,d=clock(args.oldClock),clock(args.newClock)
assert len(c)==len(d)
changes={}
for i,(p,q) in enumerate(zip(c,d)):
    assert p.keys()==q.keys() and i==int(p['frame'])==int(q['frame'])
    if p==q:continue
    fields=[k for k in p if p[k]!=q[k]]
    assert set(fields)<=set(args.fields.split(',')) and i in frames
    changes[i]={k:[p[k],q[k]] for k in fields}
assert set(changes)==frames
print(json.dumps(dict(result='PASS',before=first['sha256'],after=last['sha256'],
   clockLength=len(c),clockSha256=[sha(f.read_bytes()) for f in [args.oldClock,args.newClock]],
   fullDecodedAudioPerChannel=n,decodedAudioS32LE=a,commonFrames=first['frames'],changed=changes),indent=2))
