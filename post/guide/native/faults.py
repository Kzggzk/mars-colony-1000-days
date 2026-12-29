#!/usr/bin/env python3
"""Destructive cases run only in a unique temporary directory, under --out's parent."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
MOV='Pickup-4K.mov'
def must(value,message):
    if not value:raise ValueError(message)
def sha(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for chunk in iter(lambda:f.read(4<<20),b''):h.update(chunk)
    return h.hexdigest()
def read(path):return json.loads(path.read_bytes())
def camera(path,data):
    with path.open('x',encoding='utf8') as f:json.dump(data,f,indent=2)
def corrupt(path):
    with path.open('r+b')as f:
        off=path.stat().st_size//2;f.seek(off)
        before=f.read(1)[0];f.seek(off);f.write(bytes([before^1]))
    return off
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('root','take','out'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--probe',default=os.environ.get('FFPROBE','ffprobe'))
    p.add_argument('--profile',choices=['prores','prores-sw'],default='prores' if sys.platform=='darwin' else 'prores-sw')
    p.add_argument('--chrome',default=os.environ.get('CHROME'))
    a=p.parse_args()
    take=a.take.resolve();out=a.out.resolve();root=a.root.resolve()
    must(out.parent.is_dir()and not out.exists(),'Use a new test report')
    spec=read(take/'camera.json')
    must(spec['style']=='orbit' and spec['last']>=spec['start']+5,'Use an orbit of six frames or longer')
    # Keep the trial outside the evidence tree even when its report will be
    # published beside the finished MOV. Any change to that tree is a failure.
    scratch=take.parent if out.is_relative_to(take) else out.parent
    with tempfile.TemporaryDirectory(dir=scratch,prefix='test-native-')as d:
        tmp=Path(d)
        env=dict(os.environ,TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp),PYTHONDONTWRITEBYTECODE='1')
        if a.chrome:env['CHROME']=a.chrome
        def run(track,job,*args,expect=0,reason=''):
            cmd=[sys.executable,'-IBS',str(HERE/'run.py'),'--root',str(root),'--out',str(job),'--camera',str(track),
                 '--probe',a.probe,'--profile',a.profile,*args]
            proc=subprocess.run(cmd,env=env,capture_output=True,text=True)
            must(proc.returncode==expect and reason in proc.stdout+proc.stderr,
                 'Expected '+str(expect)+' '+reason+'; obtained '+str(proc.returncode)+' '+(proc.stderr or proc.stdout)[-450:])
            return [json.loads(s)for s in proc.stdout.splitlines()if s.startswith('{')]
        def fingerprint():
            return {f.relative_to(take).as_posix():sha(f) for f in sorted(take.rglob('*')) if f.is_file()}
        initial=fingerprint()
        start=spec['start'];end=start+4
        trial=tmp/'branch.camera.json';job=tmp/'job'
        camera(trial,dict(spec,last=end))
        first=run(trial,job,'--stop-after','3',expect=3,reason='INCOMPLETE')
        must(first[-1]=={'status':'INCOMPLETE','made':3}and not(job/MOV).exists()and not(job/'receipt.json').exists(),'Interrupted output exposed')
        run(trial,job,'--check',expect=2,reason='Missing or damaged frame f'+str(start+3))
        frame=lambda f:job/'plates'/('%05d.png'%f)
        hashes=[sha(frame(f))for f in range(start,start+3)]
        damaged=corrupt(frame(start+1))
        run(trial,job,'--check',expect=2,reason='Missing or damaged frame f'+str(start+1))
        fixed=run(trial,job)
        must(fixed[0]['needed']==[start+1,start+3,start+4]and fixed[0]['reused']==2,'Wrong restart range')
        must(all(sha(frame(start+j))==h for j,h in enumerate(hashes)),'Plate differed after repair')
        run(trial,job,'--check')
        before=sha(job/MOV)
        invalid=tmp/'wrong.camera.json';camera(invalid,dict(read(trial),seed=1))
        run(invalid,job,'--check',expect=2,reason='轨迹格式')
        other=tmp/'lock.camera.json';camera(other,dict(read(trial),style='lock'))
        run(other,job,'--check',expect=2,reason='Changed camera')
        # The published summary and live reconstruction must agree.
        rec=job/'records'/('%05d.json'%(start+2))
        data=read(rec);data['record']['camera']['eye'][0]+=0.125
        rec.write_text(json.dumps(data),encoding='utf8')
        run(trial,job,'--check',expect=2,reason='Missing or damaged frame f'+str(start+2))
        redo=run(trial,job)
        must(redo[0]['needed']==[start+2] and sha(job/MOV)==before,'Extraneous change after receipt repair')
        offset=corrupt(job/MOV)
        run(trial,job,'--check',expect=2,reason='Missing or mismatched MOV receipt')
        recovered=run(trial,job)
        must(not recovered[0]['needed'] and sha(job/MOV)==before,'MOV regeneration mismatch')
        run(trial,job,'--check')
        print('PASS interruption, PNG/pose/MOV damage, seed and camera mismatch',flush=True)
        frozen=read(root/'evidence/release/plates/final-4k.json')
        records=read(take/'frames.json')['records']
        controls=[]
        for i in [0,-1]:
            row=records[i]['plan'];f=row['f']
            track=tmp/f'film-{f}.json';control=tmp/f'control-{f}'
            camera(track,dict(spec,start=f,last=f,id=row['target'],style='original',sol=row['sol'],tc=row['tc']))
            run(track,control)
            original=sha(control/'plates'/('%05d.png'%f))
            expected=frozen['rows'][f][3]
            # GPU identity is a separate gate. A different renderer may
            # be a valid installation but cannot claim byte parity here.
            must(original==expected,'Director control differs on this GPU at '+str(f))
            controls.append(dict(f=f,camera='original',matchedOriginalPNG=True,sha256=original,
                                 differsFromPickup=original!=records[i]['sha256']))
        must(initial==fingerprint(),'Reference run was modified')
        receipt=dict(status='PASS',sourceSHA256=initial['receipt.json'],unchangedReferenceFiles=len(initial),
                  isolatedVariant=dict(start=start,last=end,style='orbit',stoppedAfter=3,noPrematureMovie=True,
                        changedPNGByte=damaged,missingAndDamagedRejected=True,regenerated=fixed[0]['needed'],
                        originalThreeRestored=True,wrongSeedRejected=True,wrongCameraRejected=True,
                        poseTamperRejected=True,regeneratedReceipt=redo[0]['needed'],movieCorruptionByte=offset,
                        movieMismatchRejected=True,repairedMOVSHA256=before,restoredByteIdentical=True),
                  controls=controls)
    camera(out,receipt)
    print('PASS',json.dumps(controls))
if __name__=='__main__':main()
