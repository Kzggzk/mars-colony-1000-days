"""Read-only Sol 700. Rebuild four balances as fractions from the dated SPEC,
then verify raw storage in both directions. Never evaluate the production engine.
Usage: python3 -B bus-audit.py <root> > bus-audit-0700.json
"""
import csv,hashlib,json,re,sys
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
root=Path(sys.argv[1]).resolve()
def sha(b):return hashlib.sha256(b).hexdigest()
def test(b,msg):
    if not b:raise ValueError(msg)
files=['SPEC.md','data/state.json','data/ledger.csv','data/modules.csv','data/crew.csv','data/events.csv']
hashes={f:sha((root/f).read_bytes()) for f in files}
test(hashes['SPEC.md']=='8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67','SPEC hash')
raw=(root/'data/state.json').read_text()
data=json.loads(raw,parse_float=Q)
test((len(data['days']),data['seed'],data['recovery'])==(700,240919,Q(93,100)),'exact Sol 700 only')
earlier=[]
for line in raw.splitlines():
    if line.startswith('    {'):
        e=json.loads(line.rstrip(', '))
        if e.get('sol',e.get('start',0))>600:continue
    if line.startswith('  ],'):earlier[-1]=earlier[-1].rstrip(',')
    earlier.append(line)
six=sha(('\n'.join(earlier)+'\n').encode())
test(six=='8ac377ce8e5d56af24476e1722fa3b0ed22ab744e38f7c5adaa5a33ac260ba67','signed prefix 600')
spec=(root/'SPEC.md').read_text()
calendar={int(s):id for line in spec.splitlines() if re.match(r'\|0[1-7]\|',line)
          for s,id in re.findall(r'(\d+) ([THGBLOIPD]\d\d)',line)}
test(len(calendar)==44,'calendar count')
test([(m['sol'],m['id']) for m in data['modules']]==list(calendar.items()),'installation')
arrivals={1:('INITIAL',4,0),88:('E02',8,850),177:('E04',12,1450),264:('E06',12,2500),377:('E08',12,2700),466:('E10',12,3850),573:('E12',12,4300),670:('E14',12,5450)}
off=['P04','P05','P06']
for eid,kind,day,last,targets,people,food in [('E13','fault',631,636,off,0,0),('E14','supply',670,670,['D02'],12,5450)]:
    e=next(e for e in data['events'] if e['id']==eid)
    test([e[k] for k in ('kind','start','peak','end','targets','people','food')]==[kind,day,day,last,targets,people,food],eid)
csvdata=list(csv.DictReader((root/'data/ledger.csv').read_text().splitlines()))
test(len(csvdata)==700,'csv rows')
with (root/'data/crew.csv').open() as f:
    csvcrew=[dict(r,sol=int(r['sol'])) for r in csv.DictReader(f)]
test(csvcrew==data['crew'] and len(data['crew'])==84,'crew')
err=Q();nchecks=0
def near(a,b,k):
    global err,nchecks
    delta=abs(Q(a)-b)
    test(delta<=Q(1,10**5),f'{s} {k} got {float(a)} want {float(b)}')
    err=max(err,delta);nchecks+=1
def both(a,b,k):
    near(a,b,k)
    near(c[k],b,'csv '+k)
def pair(k,v):
    test(row[k]==v and c[k]=='|'.join(v),f'{s} {k}')
K=['oxygen','water','food','energy']
init=dict(zip(K,[180,450,650,1200]))
close=init.copy();source=Q(88775244,1000)
per_ox=Q(83,100)*source/86400;per_food=Q(62,100)*source/86400
per_pv=Q(200*22*26,1000);per_base=Q(40*86,100)*source/3600
N=0;tables={};crew=[];inverse={};checks={}
for s,(row,c) in enumerate(zip(data['days'],csvdata),1):
    installed={v:k for k,v in calendar.items() if k<=s}
    pair('active',list(installed))
    pair('commissioned',[calendar[s]] if s in calendar else [])
    off_now=['I02'] if 228<=s<=235 else ['O02'] if 446<=s<=454 else off if 631<=s<=636 else []
    pair('offline',off_now)
    if s>600:pair('eventIds',['E13'] if off_now else ['E14'] if s==670 else [])
    eid,n,grams=arrivals.get(s,('',0,0))
    new=[]
    for j in range(N+1,N+n+1):
        person=f'C{j:03}'
        home='T01' if j<=4 else f'H{1+(j-5)//12:02}'
        test(home in installed,'home '+home)
        crew.append(dict(id=person,sol=s,event=eid,home=home));new.append(person)
    pair('arrivals',new);N+=n
    counts=Counter(k[0] for k in installed if k not in off_now)
    M=len(installed);P=counts['P'];G=counts['G']
    mature=sum(k[0]=='G' and s-d>=35 for k,d in installed.items())
    dust=Q(9,10)*min(Q(s-347,8),Q(366-s,11)) if 348<=s<=365 else 0
    pv=per_pv*P*(1-dust);base=per_base*P
    for k,v in dict(sol=s,population=N,moduleCount=M,beds=4+12*counts['H'],mature=mature,dust=dust,basePower=base,solar=pv).items():both(row[k],v,k)
    cap=[260+180*sum(k[0]=='O' for k in installed),800+400*sum(k[0]=='I' for k in installed),None,1200*(1+sum(k[0]=='P' for k in installed))]
    demand=[N*per_ox,20*N+Q(3,2)*G,N*per_food]
    recyc=Q(93,100)*20*N
    outputs=[min(source*counts['O']/3600,demand[0]+cap[0]-close['oxygen']),min(32*counts['I'],demand[1]-recyc+cap[1]-close['water']),mature*per_food*2*(1-Q(45,100)*dust),pv+base]
    loads=dict(residents=(33+13*dust)*N,standby=6*M,greenhouse=120*G,oxygen=12*outputs[0],water=Q(22,10)*outputs[1])
    for k,v in loads.items():both(row['powerLoads'][k],v,'powerLoads_'+k)
    draw=sum(loads.values());demand.append(draw)
    start=close.copy()
    for i,k in enumerate(K):
        ring=row['ledger'][k]
        delivery=grams if i==2 else 0
        recovered=recyc if i==1 else 0
        without=start[k]+outputs[i]+delivery+recovered-demand[i]
        test(without>=0,f'{s} {k} short')
        close[k]=min(cap[i],without) if cap[i]!=None else without
        spill=without-close[k]
        if cap[i]!=None:both(ring['cap'],cap[i],k+'_cap')
        for name,v in dict(open=start[k],produced=outputs[i],delivered=delivery,recycled=recovered,demand=demand[i],used=demand[i],spill=spill,close=close[k],loss=0,shortfall=0).items():
            both(ring[name],v,k+'_'+name)
        if i==3:
            inverse[s]=(start[k],close[k],pv+base,draw,spill)
            both(row['margins']['energy'],pv+base-draw,'margins_energy')
    if 630<=s<=639 or s in (617,625,642,653,669,670,671,684,700):
        tables[s]=dict(s=s,gen=P,powerCap=cap[3],pv=float(pv),base=float(base),draw=float(draw),delta=float(pv+base-draw),start=float(start['energy']),close=float(close['energy']),share=float(close['energy']/cap[3]),spill=float(spill),food=float(close['food']),cargo=grams,crew=new)
test(crew==data['crew'],'crew / home mismatch')
b=close['energy']
for s in range(700,0,-1):
    old,end,generation,demand,spill=inverse[s]
    test(b==end,'reverse close')
    b+=demand+spill-generation
    test(b==old,'reverse open')
test(b==init['energy'],'initial battery')
lowest=min(range(601,701),key=lambda s:inverse[s][1])
restored=next(s for s in range(lowest+1,701) if inverse[s][1]==9600)
test((lowest,restored)==(636,638),'recovery chronology')
test(all(inverse[s][2:]==inverse[631][2:] for s in range(631,637)),'nonuniform isolation loads')
drop=inverse[631][3]-inverse[631][2]
test(inverse[636][1]+6*drop==9600 and inverse[636][1]>0,'reserve drop')
test(inverse[637][1]-inverse[636][1]==inverse[638][1]+inverse[638][4]-inverse[637][1],'refill')
checks=dict(stepKWh=float(drop),drawKWh=float(6*drop),lostGenerationKWh=float(18*(per_base+per_pv)),minSol=lowest,minKWh=float(inverse[lowest][1]),minRationalKWh=str(inverse[lowest][1]),restoredSol=restored,groundedHome=dict(Counter(c['home'] for c in crew if c['event']=='E14')),final={k:float(x) for k,x in close.items()})
for f,h in hashes.items():test(sha((root/f).read_bytes())==h,'input changed '+f)
print(json.dumps(dict(result='PASS',hashes=hashes,signed600=six,method='integer fractions, exact inverse storage, JSON and CSV',days=700,compared=nchecks,maxErr=float(err),checks=checks,samples=tables),indent=2))
