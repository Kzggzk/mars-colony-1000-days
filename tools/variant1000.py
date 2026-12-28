"""Single-input 90% contrast. Uses a signed Sol 900 prior and the delivered Sol 1000 states.
python3 -B variant1000.py REPO PATH_TO_VARIANT
"""
import json,sys,hashlib
from pathlib import Path as P
from fractions import Fraction as Q
r,v=P(sys.argv[1]),P(sys.argv[2]);base=r/'data/state.json';old=r/'evidence/09/variant0900.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def test(b,msg):
 if not b:raise ValueError(msg)
hashes={'data/state.json':sha(base),'evidence/09/variant0900.json':sha(old)}
test(hashes['data/state.json']=='f444f61c50e3c664854eb6d0f98726dcc5186f02476b596f363f4862e1cf7330','signed baseline')
anchor='21b1e4ac01cce03b98540459a67711f292436b15854abbd264244b1cf033f1a9'
test(json.loads(old.read_bytes())['variant']==anchor,'signed 900 contrast')
b,g=(json.loads(k.read_bytes(),parse_float=Q) for k in [base,v])
prior=[]
for line in v.read_text().splitlines():
 if line.startswith('    {'):
  x=json.loads(line.rstrip(', '))
  if x.get('sol',x.get('start',0))>900:continue
 if line.startswith('  ],'):prior[-1]=prior[-1].rstrip(',')
 prior.append(line)
prefix=('\n'.join(prior)+'\n').encode()
test(hashlib.sha256(prefix).hexdigest()==anchor,'reconstructed comparison prefix')
p=json.loads(prefix,parse_float=Q)
test((len(b['days']),len(g['days']),len(p['days']))==(1000,1000,900),'prefix')
test(g['recovery']==Q(9,10) and b['recovery']==Q(93,100),'recovery')
for k in ['modules','events','crew','seed']:test(g[k]==b[k],k)
for k in ['modules','events','crew','days']:test(g[k][:len(p[k])]==p[k],'prior comparison '+k)
err=Q();checks=0
def near(a,q,name):
 global err,checks
 delta=abs(a-q);test(delta<=Q(1,100000),str((name,float(a),float(q))))
 err=max(err,delta);checks+=1
examples={};inverse=[];changed=[];shortages=[]
for data in [b,g]:
 iniW=Q(450);iniE=Q(1200);w,e=iniW,iniE
 miss=Q();r0=data['recovery'];inv=[]
 for i,(day,ref) in enumerate(zip(data['days'],b['days']),1):
  test(ref.keys()==day.keys(),'extra fields')
  for group in ('ledger','margins','powerLoads','cumulativeShortfall'):test(day[group].keys()==ref[group].keys(),'spurious '+group)
  for k in ('oxygen','food','beds'):test(day['margins'][k]==ref['margins'][k],k+' margin drift')
  for k in ('oxygen','water','food','energy'):test(day['ledger'][k].keys()==ref['ledger'][k].keys(),k+' inventory schema')
  for key in ref.keys()-set(['ledger','margins','powerLoads','waterResidentUsed','waterGreenhouseUsed','cumulativeShortfall','feasible']):
   test(day[key]==ref[key],key+' changed')
  for key in ('oxygen','food'):test(day['ledger'][key]==ref['ledger'][key],key+' changed')
  n=day['population'];count=lambda tag,online=False:sum(k.startswith(tag) and not (online and k in day['offline'])for k in day['active'])
  wells=count('I',True);green=count('G');pred=20*n;top=Q(3,2)*green
  new=pred*(1-r0)+top;watercap=800+400*count('I');maxin=32*wells
  fresh=min(maxin,new+watercap-w);available=w+fresh;forplants=min(top,available)
  residential=min(pred,(available-forplants)/(1-r0));actual=forplants+residential
  recovery=residential*r0;grossdef=pred+top-actual;netdef=new-forplants-residential*(1-r0)
  remain=available+recovery-actual;miss+=grossdef
  netdial=pred+top-recovery
  test(remain>=0 and remain<=watercap and grossdef>=0 and netdef>=0 and netdial-fresh==grossdef+w-remain,'water balance')
  for k,value in dict(open=w,produced=fresh,used=actual,demand=pred+top,shortfall=grossdef,close=remain,recycled=recovery,loss=0,spill=0,delivered=0,cap=watercap).items():
   near(day['ledger']['water'][k],value,'water '+k)
  for key,value in dict(waterGreenhouseUsed=forplants,waterResidentUsed=residential,waterCapacity=maxin).items():near(day[key],value,key)
  near(day['margins']['water'],maxin-new,'water margin')
  near(day['cumulativeShortfall']['water'],miss,'cumulative deficit')
  for z in ('oxygen','food','energy'):near(day['cumulativeShortfall'][z],0,z+' deficit')
  test(day['feasible']==(miss==0),'feasibility')
  spend=Q(11,5)*fresh
  loads=day['powerLoads']
  for k in ('residents','standby','greenhouse','oxygen'):test(loads[k]==ref['powerLoads'][k],'load changed')
  near(loads['water'],spend,'water charge')
  draw=sum(val for k,val in loads.items() if k!='water')+spend
  prod=day['basePower']+day['solar'];cap=1200*(1+count('P'))
  over=max(0,e+prod-draw-cap);battery=e+prod-draw-over
  test(battery>=0,'energy')
  for k,value in dict(open=e,produced=prod,demand=draw,used=draw,spill=over,close=battery,cap=cap,delivered=0,loss=0,shortfall=0,recycled=0).items():
   near(day['ledger']['energy'][k],value,'energy '+k)
  near(day['margins']['energy'],prod-draw,'energy margin')
  inv.append((w,e,fresh+recovery-actual,prod-draw-over,remain,battery))
  if i>900 or i in (779,780,781,790,800,801,818,823,824,825,831,832,846,867,871,872,873,889,900):
   examples.setdefault(str(i),{})[str(r0)]={k:float(v)for k,v in dict(n=n,plants=green,residentGoal=pred,waterGoal=pred+top,residentialUsed=residential,greenUsed=forplants,actualRecovery=recovery,planNet=new,dialNet=netdial,dialGap=grossdef,netShortfall=netdef,capacity=maxin,mine=fresh,storage=remain,cumulativeUnserved=miss,waterKWh=spend,batteryKWh=battery).items()}
  if data is g and grossdef>0:shortages.append(i)
  w,e=remain,battery
 for x,y,dw,de,a,z in reversed(inv):
  test((w,e)==(a,z),'inverse turn')
  w-=dw;e-=de;test((w,e)==(x,y),'inverse delta')
 test((w,e)==(iniW,iniE),'recovered stocks')
 inverse.append(2*len(inv))
test(miss==106535,'terminal cumulative shortage')
for k,a in examples.items():
 x,y=a.values()
 test(abs((y['planNet']-x['planNet'])-.6*y['n'])<1e-8,'recovery differential')
test([examples[str(i)]['9/10']['dialGap'] for i in [825,832,872]]==[150,165,485],'counterfactual steps')
test([examples[str(i)]['9/10']['netShortfall'] for i in [825,832,872]]==[15,16.5,48.5],'fresh gaps')
test([examples[str(i)]['9/10']['dialGap'] for i in [900,924,936,941,966,967,1000]]==[485,500,500,180,180,500,500],'trial variation')
test(examples['900']['9/10']['cumulativeUnserved']==65200,'previous total')
test(min(shortages)==498 and len(shortages)==444,'outage days')
test(examples['936']['9/10']['batteryKWh']==13200 and examples['1000']['9/10']['planNet']==274,'terminal values')
test(sha(base)==hashes['data/state.json'] and sha(old)==hashes['evidence/09/variant0900.json'],'changed input')
print(json.dumps(dict(result='PASS',hashes=hashes,variant900=anchor,variant=sha(v),checks=checks,largestDifference=float(err),reverse=inverse,firstUnmet=min(shortages),daysUnmet=len(shortages),totalUnserved=float(miss),samples=examples),indent=2))
