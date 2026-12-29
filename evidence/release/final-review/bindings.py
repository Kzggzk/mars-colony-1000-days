#!/usr/bin/env python3
"""Read-back of both historical and customer file trees, by programme name and encoded bytes."""
from signed import *
def check(a):
    dest=Path('outputs');prior=Path('work/render/print-p05/previous')
    jobs=[]
    for part,folder in [('P05',HERE),('release',HERE/'latest')]:
        root=prior if part=='P05'else dest
        f=jsondata(folder/'receipt-audio.json')['films'];c=jsondata(folder/'clean.json')['media']
        jobs+=[(part,root,v['movie'],v['movie']['name'])for v in [*f.values(),*c]]
    b=jsondata(HERE/'latest/brief.json')['program']
    jobs.append(('brief',dest,b,'赤昼-30秒汇报.mp4'))
    results=[]
    for part,root,reference,name in jobs:
        file=root/name
        before=file.stat();u=proof(file);after=file.stat()
        verdict=u['sha256']==reference['sha256']and u['bytes']==reference['bytes']and(before.st_ino,before.st_mtime_ns,before.st_size)==(after.st_ino,after.st_mtime_ns,after.st_size)
        print(part,name,u['sha256'][:12],verdict,flush=True)
        results.append(dict(stage=part,product=u,master_name=reference['name'],verified=verdict))
    return dict(status='PASS'if len(results)==15 and all(q['verified']for q in results)else'FAIL',checker=proof(Path(__file__)),scope='P05 prior location, release and brief retrieved from outputs/ after audit on rendering tree',readback=results)
if __name__=='__main__':
    a=arguments().parse_args();sys.exit(save(a.out,check(a)))
