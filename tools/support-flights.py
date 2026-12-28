"""Expand two sealed read-only physical checks to all installed landing sites.
No changes to the two source files. The in-memory variant only supplies the
existing state cutoff, flight ranges, target pad and full sampling interval.
"""
import hashlib,json,subprocess,sys
from pathlib import Path
r=Path(sys.argv[1]).resolve()
end=int(sys.argv[2])
assets=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok,why):
 if not ok:raise RuntimeError(why)
st=(r/'data/state.json').read_bytes()
j=json.loads(st)
check(len(j['days'])==end,'require exact exported cutoff')
files=['data/state.json','scene/pad.js','scene/cabin.js','scene/motion.js','scene/kit.js','scene/layout.js','scene/index.js','film/timeline.js']
hashes={s:sha((r/s).read_bytes()) for s in files}
flights=[e for e in j['events'] if e['kind']=='supply' and e['start']<=end]
m=(r/'film/timeline.js').as_uri()
script=f"import {{atFrame,frameOf}} from {json.dumps(m)}; console.log(JSON.stringify({json.dumps([e['start'] for e in flights])}.map(s=>[frameOf(s),frameOf(s,1)])))"
bounds=json.loads(subprocess.check_output(['node','--input-type=module','-'],input=script,text=True))
by={}
for evt,(lo,hi) in zip(flights,bounds):
 pad=evt['targets'][0]
 check(pad in ['D01','D02'] and hi>=lo and evt['start']==evt['end'],'nonexistent pad or interval')
 by.setdefault(pad,[]).append([evt['id'],lo,hi])
keys={'guide-geometry':'ed15e97bb6918b72de02fbe66c73dfb9ac9d7989c3e58fc69ddc87856ecc9093','pallet-contact':'1564ee5a7b56bd91a0bb3fd5f7b9984d311da7edbccae3ea549c5bf58f4b2ba7'}
reports={}
for pad,schedule in by.items():
 reports[pad]={}
 for name,signature in keys.items():
  script=(assets/(name+'.mjs')).read_bytes()
  check(sha(script)==signature,'archived checker mismatch '+name)
  src=script.decode().replace('!==250','!=='+str(end)).replace("'D01'",repr(pad))
  if name=='guide-geometry':
   src=src.replace("[['E02',552,623],['E04',816,863]]",json.dumps(schedule)).replace('hi-19','lo')
  else:src=src.replace('[[552,623],[816,863]]',json.dumps([q[1:] for q in schedule]))
  run=subprocess.run(['node','--input-type=module','-',str(r)],input=src,capture_output=True,text=True)
  check(run.stdout,run.stderr)
  result=json.loads(run.stdout)
  check(run.returncode==0 and result['result']=='PASS' and not result['errors'],name+' '+pad+': '+str(result['errors']))
  if name=='guide-geometry':
   check(set(result['reports'])==set(q[0] for q in schedule),'missing guide cases')
   for event,lo,hi in schedule:
    q=result['reports'][event]
    check(q['loadSamples']==hi-lo+1 and q['frames']==[lo,hi],'incomplete frame sampling')
  else:check(result['frames']==sum(hi-lo+1 for _,lo,hi in schedule),'incomplete support sampling')
  reports[pad][name]={'inMemorySha256':sha(src.encode()),'measurements':result}
check(all(sha((r/f).read_bytes())==h for f,h in hashes.items()),'source changed during test')
print(json.dumps(dict(result='PASS',through=end,sourceHashes=hashes,archivedSha256=keys,schedule=by,reports=reports),indent=2))
