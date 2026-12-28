"""Recalculate the production intervals. Only receipt-bearing work is metered."""
from datetime import datetime
from pathlib import Path
import argparse,hashlib,json
from measure import summary
def require(ok,message):
    if not ok: raise ValueError(message)
def times(paths):
    items={p.stem:json.loads(p.read_text(encoding='utf-8'))for p in paths}
    init=datetime.fromisoformat('2026-12-28T09:38:17+00:00')
    end=items['encode-release-clean']['utcStop']
    groups={}; pending=[]
    for p in paths:
        v=items[p.stem]
        if v.get('exit') is None or not v.get('utcStop'):
            pending.append(p.stem)
            continue
        start,stop=map(datetime.fromisoformat,[v['utcStart'],v['utcStop']])
        require(init<=start<=stop,'start/end '+p.stem)
        group='picture' if v['utcStop']<=end else 'after'
        groups.setdefault(group,[]).append(p)
    valid=[p for g in groups.values()for p in g]
    control=summary(valid)
    union=control['unionSeconds']
    total=(datetime.fromisoformat(control['last'])-init).total_seconds()
    require(0<union<=total,'measured interval exceeds wall time')
    each=lambda arg:summary(arg) if arg else None
    elapsed=(datetime.fromisoformat(end)-init).total_seconds()
    return dict(start=init.isoformat(),pictureStop=end,pictureWallSeconds=elapsed,secondsOfFilm=144,
        pictureToFilm=round(elapsed/144,6),picture=each(groups['picture']),post=each(groups.get('after')),
        throughLastMeasuredJob=control,throughLastMeasuredJobSeconds=round(total,3),
        excludedMissingStop=sorted(pending),nonzero=sorted(p.stem for p in valid if items[p.stem]['exit']),
        tokenCount=None,fees=None,gpuComputeSeconds=None,sortedReceipts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)})
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dir',type=Path,default=Path('evidence/release/jobs'))
    parser.add_argument('--verify',type=Path)
    args=parser.parse_args()
    d=times(list(args.dir.glob('*.json')))
    if args.verify:
        require(d==json.loads(args.verify.read_text(encoding='utf-8')),'receipt or calculation changed')
        print('PASS',d['pictureWallSeconds'],d['pictureToFilm'],len(d['sortedReceipts']))
    else:print(json.dumps(d,indent=2,ensure_ascii=False))
