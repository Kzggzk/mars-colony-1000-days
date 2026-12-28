"""Independent readback of two revisions, fail outside nominated intervals.

python3 -B tools/retake.py OLD_FRAMES NEW_FRAMES OLD_SOUND NEW_SOUND \
  --pictures 0-71,2420-2466 --sound 0-71,2420-2466
"""
import argparse,hashlib,json,wave
from pathlib import Path
from itertools import groupby
def ranges(s):
    for block in s.split(','):
        a,_,b=block.partition('-')
        yield from range(int(a),int(b or a)+1)
def chunks(values):
    return [[g[0],g[-1]] for _,rows in groupby(enumerate(values),key=lambda r:r[1]-r[0]) for g in [[v for _,v in rows]]]
def digest(b):return hashlib.sha256(b).hexdigest()
def media(folder,i):
    path=folder/'records'/f'{i:05}.json'
    data=json.loads(path.read_text())
    assert data['verified'] and data['f']==i
    name=next(p for p in [folder/f'{i:05}.{suffix}' for suffix in ['jpg','png']] if p.is_file())
    assert name.stat().st_size==data['bytes'] and digest(name.read_bytes())==data['sha256']
    return data
def report(a):
    g={}
    pics=[sorted(p.name for p in (d/'records').glob('*.json')) for d in (a.old_frames,a.new_frames)]
    assert pics[0]==pics[1] and pics[0]
    n=len(pics[0]); which=[]
    g['frames']=n
    keys=[[],[]]
    for i in range(n):
        x,y=media(a.old_frames,i),media(a.new_frames,i)
        for k in ['sol','frameTime','crew','modules','ships','width','height','phase']:assert x[k]==y[k],(i,k)
        if x['sha256']!=y['sha256']:which.append(i)
        keys[0].append(x['sha256']);keys[1].append(y['sha256'])
    assert set(which)<=set(ranges(a.pictures)),chunks(which)
    g['pictures']={'count':len(which),'spans':chunks(which),'shaOfSequentialDigests':[digest(''.join(q).encode()) for q in keys]}
    g['sound']={}
    for track in ('mix','dialogue','foley','ambience','score'):
        with wave.open(str(a.old_sound/(track+'.wav')),'rb') as x,wave.open(str(a.new_sound/(track+'.wav')),'rb') as y:
            assert x.getparams()==y.getparams() and x.getparams()[:4]==(2,3,48000,n*2000)
            which=[];both=hashlib.sha256()
            for i in range(n):
                c=x.readframes(2000);v=y.readframes(2000)
                assert len(c)==len(v)==12000
                if c!=v:which.append(i)
                else:both.update(c)
            assert set(which)<=set(ranges(a.sound)),(track,chunks(which))
            if a.no_rescore and track in ('dialogue','score'):assert not which
            g['sound'][track]={'count':len(which),'spans':chunks(which),'sharedPcmSha256':both.hexdigest()}
    return dict(result='PASS',**g)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for arg in ['old_frames','new_frames','old_sound','new_sound']:p.add_argument(arg,type=Path)
    p.add_argument('--pictures',required=True);p.add_argument('--sound',required=True)
    p.add_argument('--no-rescore',action='store_true')
    print(json.dumps(report(p.parse_args()),indent=2))
