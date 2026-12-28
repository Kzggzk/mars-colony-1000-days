"""Time a single local production command, keeping no environment or PIDs.

python3 tools/measure.py run .cache/metrics/test.json node --test tests/clock.test.mjs
python3 tools/measure.py summary .cache/metrics/*.json
Reports wait4 child CPU on POSIX. The sum of sampled resident sets can count
shared memory more than once and can miss very short peaks. No GPU-time claim.
"""
from pathlib import Path
from datetime import datetime,timezone
import os,sys,subprocess,time,json,re,shutil,hashlib

def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')

def family(root):
    try:
        lines=subprocess.check_output(['ps','-ax','-o','pid=,ppid=,rss='],text=True,stderr=subprocess.DEVNULL,timeout=2)
        table=[tuple(map(int,v.split())) for v in lines.splitlines() if len(v.split())==3]
    except (OSError,subprocess.SubprocessError,ValueError):
        return None
    ids={root}
    while True:
        old=len(ids)
        ids.update(i for i,p,_ in table if p in ids)
        if len(ids)==old:break
    return sum(r for i,_,r in table if i in ids)*1024

def dump(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(path)

def run(path,cmd):
    if not hasattr(os,'wait4'):
        raise OSError('Need a POSIX host for child usage. Run the underlying command directly elsewhere.')
    if not cmd or any(re.search(r'([/](?:Users|home)[/]|https?://|--?(token|password|key|secret)|gh[ops]_)',s,re.I) for s in cmd):
        raise ValueError('Use relative paths and non-sensitive local arguments')
    if path.exists():
        raise FileExistsError('Give every attempt its own receipt: '+str(path))
    path.parent.mkdir(exist_ok=True,parents=True)
    rec=dict(version=1,utcStart=now(),platform=sys.platform,command=cmd,
             diskFreeStart=shutil.disk_usage('.').free,exit=None)
    dump(path,rec)
    tick=time.monotonic()
    proc=subprocess.Popen(cmd)
    peaks=[];last=tick-2
    try:
        while True:
            pid,status,r=os.wait4(proc.pid,os.WNOHANG)
            if pid:
                proc.returncode=os.waitstatus_to_exitcode(status)
                break
            if time.monotonic()-last>2:
                value=family(proc.pid)
                if value is not None:peaks.append(value)
                last=time.monotonic()
            time.sleep(.12)
    except BaseException:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill();proc.wait()
        rec.update(interrupted=now(),exit=proc.returncode)
        dump(path,rec)
        raise
    rec.update(utcStop=now(),elapsedSeconds=round(time.monotonic()-tick,6),
               userCpuSeconds=round(r.ru_utime,6),systemCpuSeconds=round(r.ru_stime,6),
               wait4PeakRssBytes=r.ru_maxrss*(1 if sys.platform=='darwin' else 1024),
               sampledTreeRssBytes=max(peaks) if peaks else None,
               samples=len(peaks),diskFreeStop=shutil.disk_usage('.').free,exit=proc.returncode)
    dump(path,rec)
    return proc.returncode

def summary(paths):
    seen=set();items=[]
    for path in paths:
        data=Path(path).read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        if digest in seen: continue
        seen.add(digest)
        item=json.loads(data)
        if item.get('exit') is None or 'utcStop' not in item:raise ValueError('unfinished '+path)
        items.append(item)
    items.sort(key=lambda a:a['utcStart'])
    windows=[]
    for a in items:
        start,end=map(datetime.fromisoformat,(a['utcStart'],a['utcStop']))
        if end<start:raise ValueError('out of order')
        if windows and start<=windows[-1][1]:
            windows[-1][1]=max(end,windows[-1][1])
        else:windows.append([start,end])
    return dict(receipts=len(items),failed=sum(v['exit']!=0 for v in items),distinctWindows=len(windows),
                first=windows[0][0].isoformat(),last=windows[-1][1].isoformat(),
                unionSeconds=round(sum((b-a).total_seconds() for a,b in windows),3),
                taskSeconds=round(sum(x['elapsedSeconds'] for x in items),3),
                cpuSeconds=round(sum(x['userCpuSeconds']+x['systemCpuSeconds'] for x in items),3),
                peakSampledRssBytesPerTree=max(x['sampledTreeRssBytes'] or 0 for x in items),
                detail='Only measured jobs. Wall time is an interval union. CPU is accumulated compute, not elapsed time. RSS samples may overlap or miss peaks. No GPU or quota inference.')

if __name__=='__main__':
    task,*args=sys.argv[1:]
    if task=='run':sys.exit(run(Path(args[0]),args[1:]))
    if task!='summary' or not args:raise SystemExit(__doc__)
    print(json.dumps(summary(args),indent=2))
