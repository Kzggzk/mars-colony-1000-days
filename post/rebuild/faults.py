#!/usr/bin/env python3
"""Offline fault injection on a NEW scratch copy of the 2248–2269 clip, never on the supplied job."""
import sys
sys.dont_write_bytecode=True
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
from run import HERE,LOCK_SHA,need,read,save,digest,stamp
FIRST,LAST=2248,2269
VIEWS=('wide','phone')
def paths(folder,frame,view):
    p=folder/'plates'/view
    return p/f'{frame:05d}.png',p/'records'/f'{frame:05d}.json'
def damage(p):
    with p.open('r+b')as f:
        n=p.stat().st_size//2;f.seek(n)
        old=f.read(1)[0];f.seek(n);f.write(bytes([old^1]))
def before(root):
    x={}
    for view in VIEWS:
        for n in range(FIRST,LAST+1):
            pic,rec=paths(root,n,view)
            x[view+str(n)]=(digest(pic),digest(rec),pic.stat().st_mtime_ns,rec.stat().st_mtime_ns)
    return x
def clone(job,tmp):
    need(not tmp.exists()and not tmp.is_relative_to(job)and not job.is_relative_to(tmp),'Use a separate, new output directory')
    need(read(job/'project.json')['lockSHA256']==LOCK_SHA,'Job is not from this release')
    tmp.mkdir(parents=True)
    shutil.copyfile(job/'project.json',tmp/'project.json')
    for name in ('conform','sound','.studio'):
        shutil.copytree(job/name,tmp/name,symlinks=True,ignore=shutil.ignore_patterns('.cache'))
    for view in VIEWS:
        for n in range(FIRST,LAST+1):
            for p in paths(job,n,view):
                need(p.is_file()and not p.is_symlink(),'Only isolated plain files accepted')
                dst=tmp/p.relative_to(job);dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(p,dst)
    for media in ['wide-02248-02269-prores-sw.mov','phone-02248-02269-phone.mp4']:
        src=job/'prints'/media
        for file in (src,src.with_suffix('.print.json'),src.with_suffix('.ok.json')):
            to=tmp/file.relative_to(job);to.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(file,to)
def run(a):
    root=a.root.resolve();tmp=a.out.resolve();job=a.job.resolve()
    need(not tmp.is_relative_to(root)and not root.is_relative_to(tmp),'Choose a separate output tree')
    orig=before(job);clone(job,tmp)
    cases=[];events=tmp/'test-logs';events.mkdir()
    cmd=[sys.executable,'-B',HERE/'run.py','--root',root,'--out',tmp,'--clip',f'{FIRST}-{LAST}','--probe',a.probe]
    if a.chrome:cmd+=['--chrome',a.chrome]
    def check(name,audit=True,expect=''):
        start=time.monotonic()
        with (events/(name+'.log')).open('wb')as f:
            p=subprocess.run([*cmd,*(['--verify-only']if audit else [])],stdout=f,stderr=subprocess.STDOUT)
        result=read(tmp/'latest.json')
        if expect:
            need(p.returncode!=0 and result['status']=='FAIL'and expect in result.get('error',''),'Guard did not reject '+name+' correctly')
        else:need(not p.returncode and result['status']=='PASS','Recovery failed '+name+' '+result.get('error',''))
        item=dict(case=name,expected='REJECT'if expect else'PASS',observed='REJECT'if p.returncode else'PASS',
                  verifyOnly=audit,seconds=round(time.monotonic()-start,3))
        if expect:item['detector']=expect
        else:
            item['segments']={k:{key:v[key] for key in ('created','reused','mismatchedCount','selectionSHA256')}for k,v in result['segments'].items()}
            item['reusedPrints']=[q['reused']for q in result['prints']]
            item['soundRebuilt']=result['sound']['regenerated']
            item['conformRebuilt']=result['conform']['regenerated']
        cases.append(item);print(name,item['observed'],flush=True)
        return result
    baseline=check('baseline');initial=before(tmp)
    # One interrupted last frame and one broken wide frame.
    for file in paths(tmp,LAST,'wide'):file.unlink()
    pic,_=paths(tmp,2252,'wide');damage(pic);bad=digest(pic)
    check('incomplete-and-bit-damage',expect='Damaged wide plates')
    need(digest(pic)==bad and not paths(tmp,LAST,'wide')[0].exists(),'Audit silently repaired the altered input')
    # Both the phone picture and its job-local checksum claim the same *wrong* content.
    same,fake=paths(tmp,2253,'phone');damage(same)
    fields=read(fake);fields['sha256']=digest(same);save(fake,fields)
    # An unchanged image with an incorrect eye point must also be redrawn.
    _,pose=paths(tmp,2266,'phone');q=read(pose)
    q['cam']['eye'][0]+=.01;save(pose,q)
    fixed=check('recover-only-damaged-frames',False)
    now=before(tmp);changes=sorted(k for k in initial if initial[k][1:]!=now[k][1:])
    need(changes==['phone2253','phone2266','wide2252','wide2269'],'Unexpected write to a valid plate '+str(changes))
    need(all(now[k][0]==initial[k][0] for k in now),'Recovered picture does not match the original')
    for view in VIEWS:
        info=fixed['segments'][view];need((info['created'],info['reused'],info['mismatchedCount'])==(2,20,0),'Render count '+view)
        need(info['selectionSHA256']==baseline['segments'][view]['selectionSHA256'],'Clock or image changed')
    need(all(p['reused']for p in fixed['prints']),'Valid prints were needlessly replaced')
    # Verify the conform, PCM and finished media are also actively checked.
    damage(tmp/'conform/portrait.csv');check('damaged-mobile-projection-table',expect='conform changed')
    damage(tmp/'sound/foley.wav')
    a1=check('restore-projection-and-foley',False)
    need(a1['conform']['regenerated'] and a1['sound']['regenerated'],'Missing source recovery')
    damage(tmp/'sound/mix.wav');check('corrupted-master-pcm',expect='sound changed')
    a2=check('restore-master-pcm',False)
    need(a2['sound']['regenerated']and a2['sound']['mixSHA256']==baseline['sound']['mixSHA256'],'Incorrect restored PCM')
    damaged=tmp/'prints/phone-02248-02269-phone.mp4';damage(damaged)
    check('damaged-phone-print',expect='Missing or damaged print')
    a3=check('encode-only-phone',False)
    need([q['reused']for q in a3['prints']]==[True,False],'Incorrect print regeneration')
    end=check('final-reopen')
    need(all(q['reused']for q in end['prints'])and all(not q['created']for q in end['segments'].values()),'Resume missed reusable work')
    need(before(tmp)==now and before(job)==orig,'Untouched plates changed')
    record=dict(status='PASS',finished=stamp(),clip=[FIRST,LAST],inclusive=True,lockSHA256=LOCK_SHA,
        baselineFrames=44,untouched=40,rebuilt=changes,
        failures=['missing last PNG and record','altered PNG byte','altered phone PNG with locally matching checksum',
                  '10 mm eye offset in an otherwise valid receipt','altered projection CSV','foley payload damage',
                  '24-bit PCM corruption','corrupted AAC/AVC print'],
        allRecoveredFramesByteIdentical=True,originalJobUnchanged=True,confirmedCleanReuse=True,cases=cases)
    save(tmp/'faults.json',record)
    print('PASS •',len(cases),'checks. See faults.json')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=HERE.parents[1])
    p.add_argument('--job',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'));p.add_argument('--chrome')
    run(p.parse_args())
