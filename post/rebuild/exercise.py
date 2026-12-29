#!/usr/bin/env python3
"""Isolated small regression test. Requires an unused --out directory."""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True
import argparse, hashlib, json, os, shutil, subprocess, time
from pathlib import Path


def require(ok, why):
    if not ok:
        raise RuntimeError(str(why))


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def load(file):
    return json.loads(file.read_text(encoding='utf8'))


def dump(file, obj):
    file.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path.cwd())
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--deps', type=Path)
    p.add_argument('--chrome', type=Path)
    p.add_argument('--probe', type=Path)
    a = p.parse_args()
    root, top = a.root.resolve(), a.out.resolve()
    driver = root/'post/rebuild/seek.py'
    require(driver.is_file() and not top.exists() and not top.is_relative_to(root), 'Use installed seek.py and a fresh --out outside the repo.')
    top.mkdir(parents=True)
    job = top/'job'
    runner = [sys.executable, '-B', str(driver), '--out', str(job)]
    for flag in ('deps', 'chrome', 'probe'):
        if getattr(a, flag):
            runner.extend(['--'+flag, str(getattr(a, flag).resolve())])
    views = ('wide', 'phone')
    refs = {v: load(root/'evidence/release/plates'/('final-%s.json'%('4k' if v == 'wide' else v))) for v in views}
    def pair(v, f, base=job/'plates'):
        return base/v/f'{f:05d}.png', base/v/f'records/{f:05d}.json'
    def stat(v, f):
        return [(sha(x), x.stat().st_mtime_ns) if x.exists() else None for x in pair(v,f)]
    def released(v, f):
        return refs[v]['rows'][f][3]
    report = dict(status='RUNNING', scripts={k:sha(driver.parent/k) for k in ('seek.py', 'run.py','lock.json')},
                  release={v:r['sequenceSHA256'] for v,r in refs.items()}, operations=[])
    def run(name, selection, changes=None, verify=False, fails=False, clip=False, extra=()):
        frames = (list(range(selection[0], selection[-1]+1)) if clip else sorted(set(selection)))
        flags = (['--clip','%d-%d'%(frames[0],frames[-1])] if clip else ['--frames',','.join(map(str,selection))])
        if verify:
            flags += ['--verify-only']
        flags.extend(extra)
        watched = sorted({0,53,2252,3264,*frames})
        before = {(v,f):stat(v,f) for v in views for f in watched}
        with (top/(name+'.log')).open('w') as log:
            r = subprocess.run([*runner,*flags], stdout=log, stderr=subprocess.STDOUT)
        summary = load(job/'latest.json')
        status = 'FAIL' if fails else 'PASS'
        require(summary['status'] == status and r.returncode == (2 if fails else 0), [name, summary.get('error')])
        observed = {v: [f for f in watched if before[v,f] != stat(v,f)] for v in views}
        if changes is not None:
            require(observed == {v:changes.get(v,[]) for v in views}, [name, 'changed', observed])
        d = dict(name=name, flags=flags, expected=status, status=status,
                 requested=len(frames), written=observed, verified={}, retainedWithoutTouch={})
        if fails:
            reason = summary.get('error','')
            require('Damaged phone' in reason or 'receipt-mismatch' in reason, reason)
            d['failure'] = 'receipt-mismatch' if 'receipt-mismatch' in reason else 'picture'
        else:
            for v in views:
                seg = summary['segments'][v]
                audit = load(job/'plates'/v/'audit.json')
                require(seg['verifiedRows']==len(frames) and seg['mismatchedCount']==0 and audit['requested']==len(frames), name)
                require([row[:5] for row in audit['rows']]==[refs[v]['rows'][f][:5] for f in frames], name)
                require(all(sha(pair(v,f)[0]) == released(v,f) for f in frames), name)
                d['verified'][v] = dict(rows=len(frames), sequenceSHA256=seg['selectionSHA256'])
                d['retainedWithoutTouch'][v] = [f for f in frames if f not in observed[v]]
                if not verify:
                    prep = summary['seek'][v]
                    require(all(b['drawn'][0]==0 and b['zeroSHA256']==released(v,0) for b in prep['batches']), name)
                    d['verified'][v]['draws'] = [b['drawn'] for b in prep['batches']]
                    require([f for b in prep['batches'] for f in b['installed']] == observed[v], name)
            if clip:
                d['prints'] = [dict(profile=x['profile'], size=x['dimensions'], sound=x['audio']) for x in summary['prints']]
            report.update(tools=summary['tools'], sound=summary['sound']['mixSHA256'])
        report['operations'].append(d)
        dump(top/'proof.json', report)
        print('OK', name, status, observed, flush=True)
    mainFrames = [53,2252,3264]
    allFour = [0,*mainFrames]
    run('fresh',mainFrames,{v:mainFrames for v in views})
    require(all(not any(stat(v,0)) for v in views), 'Unrequested zero frame leaked')
    run('also-zero',allFour,{v:[0] for v in views})
    run('all-cached',allFour,{},extra=['--workers','4'])
    pair('phone',3264)[0].rename(top/'parked.png')
    run('hole',allFour,{'phone':[3264]})
    # Generate a genuine direct, unprimed single-frame draw locally. No
    # external PNG is read. On an unaffected driver simulate corruption.
    cold = top/'cold'/'phone'
    cmd = ['node','tools/render.mjs','--out',str(cold),'--workers','1','--width','1080','--height','1920',
           '--samples','4','--quality','.985','--format','png','--portrait','--ranges','3264','--task','cold','--recheck']
    env = dict(os.environ, TMPDIR=str(job/'tmp'), TEMP=str(job/'tmp'), TMP=str(job/'tmp'))
    if a.chrome:
        env['CHROME']=str(a.chrome.resolve())
    with (top/'cold.log').open('w') as l:
        subprocess.run(cmd, cwd=job/'.studio', env=env, stdout=l,stderr=subprocess.STDOUT,check=True)
    doc = load(cold/'cold.json')
    require(doc['status']=='PASS' and doc['inputSha256']==refs['phone']['inputSha256'] and doc['shared']==refs['phone']['shared'], 'Different cold inputs')
    source = pair('phone',3264,top/'cold')
    pic,rec = pair('phone',3264)
    correct = load(rec)
    bad = load(source[1])
    report['cold'] = dict(sha256=sha(source[0]), expected=sha(pic), browser=bad['browser'], gpu=bad['renderer'],
                          matching={k:correct[k]==bad[k] for k in ('f','sol','shot','key','cam','width','height','crew','modules','phase','exposures')})
    require(all(report['cold']['matching'].values()), 'Variable inputs')
    if sha(pic)!=sha(source[0]):
        import numpy as np
        from PIL import Image
        with Image.open(source[0]) as a0, Image.open(pic) as b0:
            delta = np.abs(np.asarray(a0).astype('i2')-np.asarray(b0).astype('i2'))
        yy,xx = np.where(delta.max(axis=2)>0)
        report['cold'].update(changedPixels=len(xx), maxAbsoluteChannel=int(delta.max()),
                              boundsXYInclusive=[int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max())] if len(xx) else None,
                              fault='actual cold start')
        shutil.copyfile(source[0],pic)
        shutil.copyfile(source[1],rec)
    else:
        pic.write_bytes(pic.read_bytes()+b'broken')
        bad.update(bytes=pic.stat().st_size,sha256=sha(pic))
        dump(rec,bad)
        report['cold'].update(fault='simulated invalid PNG with matching local receipt')
    require(sha(pic)==load(rec)['sha256'] and sha(pic)!=released('phone',3264), 'Fault was not installed')
    run('reject-wrong-image',mainFrames,{},verify=True,fails=True)
    run('repair-wrong-image',mainFrames,{'phone':[3264]})
    run('verify-restored',mainFrames,{},verify=True)
    for f in (0,2252):
        receipt = pair('phone',f)[1]
        record = load(receipt)
        record['cam']['eye'][0] += .00001
        dump(receipt,record)
    run('reject-camera',allFour,{},verify=True,fails=True)
    run('repair-camera',allFour,{'phone':[0,2252]})
    run('disjoint',[3455,53,216,1608,2252,3264,3282,3347,3378,3391,3427,3264])
    run('local-print',[3264,3267],{v:[3265,3266,3267] for v in views},clip=True)
    run('verify-print',[3264,3267],{},verify=True,clip=True)
    report['status']='PASS'
    dump(top/'proof.json',report)
    print('PASS • proof.json')


if __name__ == '__main__':
    main()
