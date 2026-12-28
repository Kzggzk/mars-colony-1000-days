"""Compare 1080p frame grabs of the E12 load card. Nonsynthetic paired inputs."""
import sys, json, hashlib
from pathlib import Path
import numpy as np
from PIL import Image

def compare(old,new):
    samples=[]
    for f in range(2020,2054):
        pair=[]
        for directory in [old,new]:
            raw=directory/f'{f}.png'
            with Image.open(raw) as img:
                assert img.size==(1920,1080)
                a=np.asarray(img.convert('L'),dtype=float)
            # Keep the high-contrast printed rows inside the crop over the
            # entire dolly, excluding the card edges. Test parallax separately.
            q=a[470:688,785:1135]
            pair.append((a,hashlib.sha256(raw.read_bytes()).hexdigest(),float(np.sqrt(np.mean(np.diff(q,axis=1)**2)))))
        (x,hx,gx),(y,hy,gy)=pair
        off=np.count_nonzero((x!=y)[:,np.r_[0:485,1460:1920]])
        samples.append(dict(frame=f,before=hx,after=hy,beforeRMS=gx,afterRMS=gy,exteriorChanges=int(off)))
    changed=[r for r in samples if r['before']!=r['after']]
    assert [r['frame'] for r in changed]==[2021,2022,2023,2024]
    assert all(not r['exteriorChanges'] for r in samples)
    rest=(samples[0]['afterRMS']+samples[5]['afterRMS'])/2
    assert all(r['afterRMS']>2*r['beforeRMS'] and r['afterRMS']>.9*rest for r in changed)
    return dict(result='PASS',units='8-bit luma, adjacent horizontal difference, RMS',
                roi=[785,470,1135,688],controlFrames=[2020,2025],controlRMS=rest,
                gains=[r['afterRMS']/r['beforeRMS'] for r in changed],samples=samples)
if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
