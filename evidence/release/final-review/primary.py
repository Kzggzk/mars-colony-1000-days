#!/usr/bin/env python3
"""Independent verification of the final phone programme and both immutable negative chains."""
from signed_video import *
from pictures import validate_source
def primary(a):
    a.negative=a.src/'delivery.json';a.source=a.src
    source,clock,marks=validate_source(a)
    refs=crossed(a,source)
    before=jsondata(Path('work/render/reel/reel-v1.json'));phbefore=jsondata(Path('work/render/upright/mobile-v1.json'))
    changes={}
    for name,old,folder in [('landscape',before,a.src),('upright',phbefore,a.upright)]:
        new=jsondata(folder/'delivery.json')
        k='33402e4f9d8bb6eea2adc0eb07c6617441dabfeb0f6a38b2dfc5b6135eac53ea' if name=='landscape'else'ff2c05a77be42797fc0b7ec50ee593774fdb4fe1e8839f6a1adb05c6238201b4'
        must(new['sequenceSHA256']==k,'wrong final source')
        delta=[]
        for r,s in zip(old['rows'],new['rows']):
            must(r[:3]==s[:3],'time or shot changed')
            if r[3]!=s[3]:delta.append(r[0])
        changes[name]=dict(sequence=k,updated=len(delta),frames=delta)
        print(name,'changed',len(delta),flush=True)
    b=pcm24(a.audio/'mix.wav')[0];x=decode24(b).astype(np.float32)/Q
    media={}
    for name in ['release-phone','release-720','release-hd']:
        media[name]=check_one(a,name,refs,x,h(b),marks)
        must(media[name]['issues']==[],'early receipt issue')
        print(name,media[name]['movie']['sha256'],flush=True)
    path=a.out/'early.json';save(path,dict(status='PASS',sources=refs,checker=proof(Path(__file__)),changes=changes,films=media))
    film=media['release-phone']['movie'];p=a.media/film['name']
    must(film['sha256']=='47dddae6c37412cf69ce7a51acca070412b50880f2744a44821db72a38433be0','mobile SHA mismatch')
    with tempfile.TemporaryDirectory(dir=a.out)as folder:q=comparator('release-phone',a,p,None,folder)
    v=framecheck(q['frames'],clock,q['depth'])
    must(proof(p)==film,'replaced while reading')
    print(v['status'],v['pooled_psnr'],v['single_nearer_other'][:10],v['issues'][:5])
    save(a.out/'early-phone.json',dict(**q,**v,movie=film,receipts=proof(path),checker=proof(Path(__file__))))
if __name__=='__main__':primary(arguments().parse_args())
