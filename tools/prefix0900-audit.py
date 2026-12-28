"""Read-only Sol 900. Rebuild four balances as fractions from the dated SPEC,
then verify raw storage in both directions. Never evaluate the production engine.
Usage: python3 -B prefix0900-audit.py <root> > prefix0900-audit.json
"""
import math,csv,hashlib,json,re,sys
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
test((len(data['days']),data['seed'],data['recovery'])==(900,240919,Q(93,100)),'exact Sol 900 only')
earlier=[]
for line in raw.splitlines():
    if line.startswith('    {'):
        e=json.loads(line.rstrip(', '))
        if e.get('sol',e.get('start',0))>800:continue
    if line.startswith('  ],'):earlier[-1]=earlier[-1].rstrip(',')
    earlier.append(line)
eight=sha(('\n'.join(earlier)+'\n').encode())
test(eight=='9ee25b7434db3f917031b07f7a8ea30dd2b99557c469beb906241249f4a32232','signed prefix 800')
csvOld={}
for name,rows,expected in [('modules', 50, '0b759687d5a0a02b7488bf0ec853886390d2abad07b04ece07ef94b9140c8b35'), ('ledger', 800, '4d77ec8dacef7621e090771b90ed9a7dca928d7c1c88ed016d70f07f5c41e1c5'), ('crew', 96, '640708ce1bc75972c5be68da795a2c98b5e64224df7924ea435bff082ca4cf1a'), ('events', 15, 'ffc0ff29d6ca5a89253c1b6de526aeeba529b8add23a7eded9eb7bb5b24ac00d')]:
    table=(root/'data'/(name+'.csv')).read_bytes()
    csvOld[name]=sha(b''.join(table.splitlines(True)[:rows+1]))
    test(expected==csvOld[name],'CSV prefix '+name)
    if name!='ledger':
        lines=list(csv.DictReader(table.decode().splitlines()))
        test(len(lines)==len(data[name]),name+' size')
        for a,b in zip(lines,data[name]):
            for k,v in a.items():
                want=b.get(k,'')
                if k=='peakDust' and v!='':test(Q(v)==want,name+' peakDust');continue
                test(v==('|'.join(want) if isinstance(want,list) else str(want)),name+' '+k)
spec=(root/'SPEC.md').read_text()
calendar={int(s):id for line in spec.splitlines() if re.match(r'\|0[1-9]\|',line)
          for s,id in re.findall(r'(\d+) ([THGBLOIPD]\d\d)',line) if int(s)<=900}
test(len(calendar)==56,'calendar count')
test([(m['sol'],m['id']) for m in data['modules']]==list(calendar.items()),'installation')
arrivals={1:('INITIAL',4,0),88:('E02',8,850),177:('E04',12,1450),264:('E06',12,2500),377:('E08',12,2700),466:('E10',12,3850),573:('E12',12,4300),670:('E14',12,5450),780:('E15',12,5600),872:('E16',16,6100)}
off=['P04','P05','P06']
for eid,kind,day,last,targets,people,food in [('E13','fault',631,636,off,0,0),('E14','supply',670,670,['D02'],12,5450),('E15','supply',780,780,['D02'],12,5600),('E16','supply',872,872,['D02'],16,6100)]:
    e=next(e for e in data['events'] if e['id']==eid)
    test([e[k] for k in ('kind','start','peak','end','targets','people','food')]==[kind,day,day,last,targets,people,food],eid)
csvdata=list(csv.DictReader((root/'data/ledger.csv').read_text().splitlines()))
test(len(csvdata)==900,'csv rows')
with (root/'data/crew.csv').open() as f:
    csvcrew=[dict(r,sol=int(r['sol'])) for r in csv.DictReader(f)]
test(csvcrew==data['crew'] and len(data['crew'])==112,'crew')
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
allStocks=[]
events=[(40,40),(88,88),(151,151),(177,177),(228,235),(264,264),(348,365),(377,377),(446,454),(466,466),(535,535),(573,573),(631,636),(670,670),(780,780),(872,872)]
test(len(data['events'])==16 and [(r['start'],r['end']) for r in data['events']]==events,'event interval list')
for s,(row,c) in enumerate(zip(data['days'],csvdata),1):
    installed={v:k for k,v in calendar.items() if k<=s}
    pair('active',list(installed))
    pair('commissioned',[calendar[s]] if s in calendar else [])
    off_now=['I02'] if 228<=s<=235 else ['O02'] if 446<=s<=454 else off if 631<=s<=636 else []
    pair('offline',off_now)
    pair('eventIds',[f'E{i:02}' for i,(a,b) in enumerate(events,1) if a<=s<=b])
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
    ls=(42+Q(360*(s-1)*10000,6685921))%360
    temp=-55+17*math.sin(math.radians(float(ls)))-6*float(dust)
    for key,value in dict(ls=ls,temp=temp,oxygenCapacity=source*counts['O']/3600,waterCapacity=32*counts['I'],waterResidentUsed=20*N,waterGreenhouseUsed=Q(3,2)*G).items():
        both(row[key],value,key)
    for key,value in dict(beds=4+12*counts['H']-N,oxygen=source*counts['O']/3600-demand[0],water=32*counts['I']-demand[1]+recyc,food=outputs[2]-demand[2]).items():
        both(row['margins'][key],value,'margins_'+key)
    test(row['feasible'] is True and c['feasible']=='true','feasibility')
    test(row['ledger']['food']['cap'] is None and c['food_cap']=='','food cap')
    for key in K:both(row['cumulativeShortfall'][key],0,'cumulativeShortfall_'+key)
    increments={}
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
        increments[k]=delivery+recovered+outputs[i]-demand[i]-spill
        if i==3:
            inverse[s]=(start[k],close[k],pv+base,draw,spill)
            both(row['margins']['energy'],pv+base-draw,'margins_energy')
    allStocks.append((s,start,close.copy(),increments))
    if 801<=s<=900 or 630<=s<=639 or s in (617,625,642,653,669,670,671,684,700,701,705,706,707,717,718,719,727,728,729,741,742,743,750,751,762,763,764,765,766,778,779,780,781,782,787,788,789,800):
        tables[s]=dict(s=s,oxygenMade=float(outputs[0]),oxygenCapacity=float(cap[0]),oxygenRate=float(source*counts["O"]/3600),oxygenClose=float(close["oxygen"]),oxygenOpen=float(start["oxygen"]),foodDeficit=float(demand[2]-outputs[2]),beds=4+12*counts["H"],gen=P,powerCap=cap[3],pv=float(pv),base=float(base),draw=float(draw),delta=float(pv+base-draw),start=float(start['energy']),close=float(close['energy']),share=float(close['energy']/cap[3]),spill=float(spill),food=float(close['food']),cargo=grams,crew=new,installed=M,greenhouses=G,mature=mature,waterMade=float(outputs[1]),population=N,oxygen=float(demand[0]),usedFood=float(demand[2]),waterGross=float(demand[1]),waterRecovered=float(recyc),waterClose=float(close['water']),waterOpen=float(start['water']),waterNet=float(demand[1]-recyc),loadKWh={k:float(v)for k,v in loads.items()},foodMade=float(outputs[2]),waterMargin=row["margins"]["water"].__float__())
test(crew==data['crew'],'crew / home mismatch')
stocks=close.copy()
for s,start,end,delta in reversed(allStocks):
    for k in K:
        test(stocks[k]==end[k],f'{s} reverse close {k}')
        stocks[k]-=delta[k]
        test(stocks[k]==start[k],f'{s} reverse open {k}')
test(stocks==init,'inverse stocks')
test((N,M,P,G,mature)==(112,56,9,11,11),'last day')
test(tables[718]['powerCap']==10800 and tables[717]['powerCap']==9600,'storage increase')
test(tables[728]['foodMade']==tables[727]['foodMade'] and tables[728]['mature']==8,'premature harvest')
b=close['energy']
for s in range(900,0,-1):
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
test(tables[762]['mature']==8 and tables[763]['mature']==tables[800]['mature']==9,'G09/G10 ages')
test(tables[764]['waterClose']==2800 and tables[765]['waterMade']==192 and tables[765]['waterClose']==2860.9,'I06 first day')
checkpoints=[tables[s] for s in (779,780,781)]
test([x['cargo']for x in checkpoints]==[0,5600,0] and [x['population']for x in checkpoints]==[84,96,96],'arrival')
test([x['waterNet']for x in checkpoints]==[131.1,147.9,147.9] and all(x['waterClose']==x['waterOpen']==3200 for x in checkpoints),'water quantity')
extra=12*33+12*per_ox*12+Q(168,10)*Q(22,10)
test(inverse[780][3]-inverse[779][3]==extra and inverse[781][3]==inverse[780][3],'energy change')
test(inverse[788][3]-inverse[787][3]==Q(1293,10),'G10 load')
checkcrew=[c for c in crew if c['event']=='E15']; homes=dict(Counter(c['home']for c in checkcrew))
test(homes=={'H07':4,'H08':8} and [c['id']for c in checkcrew]==['C%03d'%i for i in range(85,97)],'crew homes')
checks.update(arrivals=checkcrew,incrementKWh=float(extra),groundedE15=homes,checkpoints=[779,780,781])
test(tables[804]['beds']==112 and tables[805]['beds']==tables[900]['beds']==124,'H10')
test(tables[817]['powerCap']==tables[817]['close']==10800 and tables[818]['powerCap']==tables[818]['close']==12000,'P09 storage')
test(inverse[818][2]-inverse[817][2]==per_pv+per_base and inverse[818][3]-inverse[817][3]==6,'P09 generation')
test([tables[k]['mature']for k in (822,823,831,832,866,867,900)]==[9,10,10,10,10,11,11],'G10 G11 first harvest')
test(inverse[832][3]-inverse[831][3]==Q(1293,10),'G11 startup')
test(tables[845]['oxygenClose']==1160 and tables[846]['oxygenCapacity']==1340,'O06')
test([tables[k]['oxygenMade']==tables[k]['oxygenRate']for k in (845,846,847,848,849)]==[False,True,True,False,False],'O06 cap throttle')
test(tables[847]['oxygenClose']<1340 and tables[848]['oxygenClose']==1340 and tables[849]['oxygenMade']==tables[849]['oxygen'],'oxygen fills')
e16=[p for p in crew if p['event']=='E16'];homes=Counter(p['home'] for p in e16)
test(homes=={'H08':4,'H09':12} and [p['id'] for p in e16]==['C%03d'%k for k in range(97,113)],'C097-C112 homes')
test(all(len(row['crew'])<16 for index,row in tables.items() if index<872) and sum(row['people']==16 for row in data['events'])==1,'first full capacity')
test(tables[872]['crew']==[p['id'] for p in e16] and [tables[k]['cargo']for k in (871,872,873)]==[0,6100,0],'full manifest')
test([tables[k]['waterNet'] for k in (871,872,873)]==[150.9,173.3,173.3],'water net')
test(all(tables[k]['waterClose']==3200 and tables[k]['waterMade']==tables[k]['waterNet'] for k in range(801,901)),'water steady')
test(all(tables[k]['close']==tables[k]['powerCap'] for k in range(801,901)),'energy full')
e16Load=16*33+16*per_ox*12+Q(224,10)*Q(22,10)
test(inverse[872][3]-inverse[871][3]==e16Load and inverse[873][3]==inverse[872][3],'E16 added load')
test([s for s in range(801,901)if tables[s]['cargo']!=0]==[872],'supply once')
test(all(inverse[k][3]-inverse[k-1][3]==6 for k in (805,868,889)),'H10 B05 L06 idle')
checks.update(firstFull=872,assignedE16=e16,housesE16=dict(homes),residentsKWh=528,oxygenExtraKWh=float(16*per_ox*12),waterExtraKWh=49.28,loadIncreaseKWh=float(e16Load),lowestBeforeCargo=min(range(801,873),key=lambda k:tables[k]['food']),lowestPowerReserve=min(range(801,901),key=lambda k:tables[k]['delta']),highestWaterUse=max(tables[k]['waterMade']for k in range(801,901)))
for f,h in hashes.items():test(sha((root/f).read_bytes())==h,'input changed '+f)
print(json.dumps(dict(result='PASS',hashes=hashes,signed800=eight,csv800=csvOld,reverseCount=3600,method='integer fractions, exact inverse storage, JSON and CSV',days=900,compared=nchecks,maxErr=float(err),checks=checks,samples=tables),indent=2))
