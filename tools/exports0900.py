"""Check the delivered 93% and 90% unrounded CSV, water card, passenger camera and recorded UI readouts.
Usage: python3 -B exports0900.py REPO QA/APP_DIR PATH_TO_VARIANT [PATH_TO_WATER_PAIR]
Reads materialized states only. No simulation or renderer calls.
"""
from pathlib import Path
import sys,csv,json,hashlib
r,ui,trial=map(Path,sys.argv[1:4])
card=Path(sys.argv[4]) if len(sys.argv)>4 else r/'evidence/09/water-pair.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def check(ok,why):
 if not ok:raise ValueError(why)
source=r/'data/state.json';clock=r/'.cache/conform/frames.csv'
states=[load(source),load(trial)]
for j,rate in zip(states,[.93,.9]):check(j['recovery']==rate and len(j['days'])==900,'range')
rows=list(csv.DictReader(clock.open()))
check(len(rows)==2800,'clock length')
cols=list(csv.DictReader((r/'data/ledger.csv').open()).fieldnames)
files={}; cells=0;mx=0
for j,n in zip(states,[93,90]):
 p=ui/f'SOL-900-r{n}.000.csv';files[p.name]=sha(p)
 table=list(csv.DictReader(p.open(encoding='utf-8-sig')))
 check(len(table)==900 and list(table[0])==cols,'csv headers')
 for d,a in zip(j['days'],table):
  for name,val in a.items():
   k,_,sub=name.partition('_')
   if k in d:target=d[k][sub] if sub else d[k]
   else:target=d['ledger'][k][sub]
   if target is None:target=''
   if isinstance(target,bool):target=str(target).lower()
   if isinstance(target,list):target='|'.join(target)
   if isinstance(target,str):check(target==val,(name,target,val))
   else:
    delta=abs(float(val)-target);mx=max(mx,delta)
    check(delta<1e-8,(name,target,val))
   cells+=1
pairs=load(card);index=[int(c['frame'])for c in rows if c['shot']=='33B']
check([p['frame']for p in pairs]==index==list(range(2635,2682)),'card alignment')
asserts=0
for a in pairs:
 ref=rows[a['frame']]
 check(a['label']=='日末存水' and a['unit']=='kg' and a['sol']==int(ref['sol']) and len(a['items'])==2,'pair')
 for item,j in zip(a['items'],states):
  d=j['days'][a['sol']-1];w=d['ledger']['water']
  check(item==dict(rate=j['recovery'],stored=w['close'],missing=w['shortfall'],net=w['demand']-w['recycled'],ice=w['produced'],energy=d['powerLoads']['water']),'card drift')
  asserts+=6
camera=ui/'SOL-872-D02-f2710.camera.json';lens=load(camera)
check((lens['sol'],lens['id'],lens['crewId'],lens['slot'],lens['start'],lens['last'],lens['style'])==(872,'D02','C112',15,2710,2769,'cabin'),'lens')
ref=rows[lens['start']]
eye=max(abs(v-float(ref[k]))for v,k in zip(lens['origin']['eye'],'xyz'));check(eye<5.1e-7 and lens['tc']==ref['tc'],'camera time')
s=ui/'result.json';observed=next(a['detail']for a in load(s)['checks']if a['name'].startswith('E16 loaded seats'))
check(observed['visor']==lens['origin'],'camera readback')
A,B=[j['days'][871]for j in states]
def record(d,rate):
 w=d['ledger']['water'];plan=w['demand']-20*d['population']*rate;net=w['demand']-w['recycled']
 return [plan,net,max(0,plan-w['open']-w['produced'])]
columns=[record(A,.93),record(B,.90)]
check(observed['nums']==[f'{v:.1f}' for pair in zip(*columns) for v in pair],'planned vs actual vs deficit')
w=B['ledger']['water']
check(observed['grid']==[f'{v:.1f}'for v in (w['demand']-w['recycled'],w['produced'],B['waterCapacity'],w['shortfall'])],'grid')
check(observed['readings']==[[2735,'HOLD · 180.00 mm'],[2752,'HOLD · 1.60 mm'],[2753,'EXIT · 触极'],[2752,'HOLD · 1.60 mm'],[2753,'EXIT · 触极']],'permit sequence')
files.update({p.name:sha(p)for p in [camera,s,*ui.glob('05-*.jpg')]})
out=dict(result='PASS',app=ui.name,files=files,source=sha(source),variant=sha(trial),clock=sha(clock),card=sha(card),cells=cells,maxError=mx,frames=len(index),checks=asserts,storedPairs=sorted(set(tuple(item['stored']for item in a['items'])for a in pairs)),eyeVsRoundedClock=eye,readouts=observed)
print(json.dumps(out,indent=2,ensure_ascii=False))
