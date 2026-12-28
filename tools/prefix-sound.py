#!/usr/bin/env python3
"""Verify that extending the cut cannot reshuffle old event or ambient noise.
The shorter reference must be mixed with the current mix code. Exclude its
last 12 frames (the 240 ms listening fade and gain lookahead)."""
import argparse,hashlib,wave,json
from pathlib import Path

def compare(a,b,pad=12):
    def read(root,label):return json.loads((root/(label+'.json')).read_text())
    def sha(v):return hashlib.sha256(v).hexdigest()
    m,n=read(a,'mix'),read(b,'mix')
    assert m['frame_count']<n['frame_count']
    prior,later=read(a,'streams'),read(b,'streams')
    assert all(later[k]['calibration']==v['calibration'] and later[k]['name']==v['name'] for k,v in prior.items())
    before=m['frame_count']-pad
    out=dict(priorFrames=m['frame_count'],newFrames=n['frame_count'],tailFadeExcludedFrames=pad,checkedFrames=before,
             sharedStreams=len(prior),newStreams=len(later)-len(prior),prefixSHA256={},samplesPerChannel=before*2000)
    for kind in ('mix','foley','dialogue','score','ambience'):
        heads=[]
        for root,info in ((a,m),(b,n)):
            path=root/(kind+'.wav')
            assert sha(path.read_bytes())==info['tracks'][kind]['sha256']
            with wave.open(str(path),'rb') as f:
                assert f.getparams()[:4]==(2,3,48000,info['samples'])
                heads.append(f.readframes(before*2000))
        assert heads[0]==heads[1],kind+' changed'
        out['prefixSHA256'][kind]=sha(heads[0])
    return dict(result='PASS',**out)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('before',type=Path)
    p.add_argument('after',type=Path)
    a=p.parse_args()
    print(json.dumps(compare(a.before,a.after),indent=2))
