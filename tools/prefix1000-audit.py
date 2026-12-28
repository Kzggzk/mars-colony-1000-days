"""Read-only Sol 1000. Rebuild four balances as fractions from the dated SPEC,
then verify raw storage in both directions. Never evaluate the production engine.
Usage: python3 -B prefix1000-audit.py <root> > prefix1000-audit.json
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
test((len(data['days']),data['seed'],data['recovery'])==(1000,240919,Q(93,100)),'exact Sol 1000 only')
# Pin reports prior to this run. They predate the thousand-sol files.
prior={100: ('evidence/02/prefix.json', '044ef765af021c566ecae2c6a8a84149da34ad45a4dd9fb99ec8eb557555f7f7', '7f872a61d90c45aff4f6788b9f873558291608a00ec0c7860dae16425125a889', {'ledger.csv': '5f6e13e2a7c6b3d93852d9602f747f8d84e36b8a525a8925e010a7b2f8b5b1fc', 'modules.csv': '52d839874a5a0222c812dab561e51dc922900f6e66a27443ad314ccfb2ba07aa', 'events.csv': 'd56e710d93ae9d5d5442183463a147063e18bda1f91a89a3ad61a04c0de0b8be', 'crew.csv': 'b0e7a7eec68d2b45c78509da321e0865504882d7c04ec66e00adcf4eba871eed'}), 200: ('evidence/milestones/0250/prefix.json', '117064aa700ffaad50091d0dc6f8e8c00129c5dd04cfe76ca900e504c79dc7d9', 'cd899a8094045624223baa4512550d836e906a9986acdbef87f40a702269bf85', {'ledger.csv': '8128b1fe9a0138cdac551a0b7f226547c37738f8430539b6775183bbd1a125d9', 'modules.csv': 'e0a9f2d3f9db358e489250ce1b8303ebdce36900ce3efb6a6efef4c90dda49f2', 'events.csv': '6ba0cbd192108b100921a2233b664fd828a3495e524035df8d92e5431767ea5a', 'crew.csv': 'aa6dce3e80f6c9a060c7b4df36cb1fe1a88b3883bd44e10d27cc2b0c292d89e9'}), 250: ('evidence/03/prefix.json', 'd71ffe42227d75337c6b7483f9eb4b233f551bc40f2f18fc2296fb6baa18e7b8', '59faa2a91be465469d38f80f68a7a92a00b62213a28ca8c12452c0923535aebf', {'ledger.csv': '483cba6e18f489ee98d0692dc2c6c17fdea7a01f6d4f6c9f135c01250f89e599', 'modules.csv': 'a5967f8f9590773f24bfc7abb19805f71b5461c3dc33e7b0da88039681f9f5af', 'events.csv': '036d3a71028df1c79bbe3c5d74b1ee4a5492413fd7d57917cdea4ea500f4bb76', 'crew.csv': 'aa6dce3e80f6c9a060c7b4df36cb1fe1a88b3883bd44e10d27cc2b0c292d89e9'}), 300: ('evidence/04/prefix.json', '8244d5c146bed9ee27989880ae038298340f47f8784fd95559d92e4518d83047', '2ce2897d403a89c5e03932d78625da553e699c44e877bad31ca9f9311594c093', {'ledger.csv': 'd09f9cbb765c4509554202a2b191de96493b2a20b4a85c25d65221686c825c12', 'modules.csv': '66a1226cdccfc837b3b9242d32e2189d89aef40459ba5a411823d6706ac334b4', 'events.csv': 'f8fefadc440abd36b0e21b3e6e28d49897660c8aae5fb43c830c7c41ec510472', 'crew.csv': '7eea7f9be1146013cdfc51eafb3850e9ef0ccd3066197126e8df0a53f6502090'}), 400: ('evidence/milestones/0500/prefix.json', 'e79d6112a42e420093f77fa8200a838ea80a3eeaa85965bf10ee4fa07979d9bb', '15b0d474afd2e46ed87013a027f0bdbb6ea703d4e02e947c3b6e8a19136ea831', {'ledger.csv': '6525636778f6ca6110a7cc89e6292c846ea753c49bfb88e14c496de5d0c9b437', 'modules.csv': 'a92f7e57cca19b1c52397ad785a18da21fb3c6fa835e2650ed4a4c90930b0e86', 'events.csv': 'dbe724dc157e9c146d7fd0cd4523168c20dc66a05aea4283417d34210ed8d9c3', 'crew.csv': 'be60da8ac1b6af77a4227b7845aac8e3c5ef9e45d08492452d2eb8ee0300adf0'}), 500: ('evidence/06/prefix.json', 'd3a85c132a3908d3a916840aacdce8cec0321be86e7c8fa883c7f51fe847d23c', 'efff2add7a0a41794a1ca73cd1d12c021774f4e3927ac61f1200742c395a1198', {'ledger.csv': '1447ecbb7a0108f0d40ab436a1b3bb3c79fa16fc1d182cb1faaa989aaecf0634', 'modules.csv': '5615aa6cc63ab56f1c691d11dc69d884457aa2c45bf63022ef63b62ca123b480', 'events.csv': '6fe0a602a390859047cfbefb52b10a9261435075053b01e289710b908b20f958', 'crew.csv': '96c5e3ec9ecf31bcfca5134f31f617d0a61716722c2cb131df19111dc5813fad'}), 600: ('evidence/07/prefix.json', '714a767bc5451e00408f212adf08152116e14927094953affe9db81f385ad9e3', '8ac377ce8e5d56af24476e1722fa3b0ed22ab744e38f7c5adaa5a33ac260ba67', {'ledger.csv': 'bb48bced7a6878c4fe91216c82b09f4201adab5af1624a1973bb9c628c3c669d', 'crew.csv': 'e315991b3872abedbd3712e439b60de0b01e134711be3bb97d90b52b5bb4e648', 'modules.csv': 'b737c1ee6d90e012693e0209ff844b5f1af51a18d518a78d583c159429a51db6', 'events.csv': '3b5807902a690fb06c344434186a15956b56cefb6bf15c2887b864ed41923f19'}), 700: ('evidence/milestones/0750/prefix.json', '509368fad31feb1e7034512fcc24e56938b3192a223ce95908443f90f870b9de', '21ece096170e09fd692e31d0ed828ecdbe5c5aeaafda5c1d4798127a137a2231', {'ledger.csv': '7e473404fc880044e55d46e9392b4adc9ea3eb3a7d0f403c038e2ae434868744', 'crew.csv': '7c5a2486a2580690d60128dbd36dc3e5445e465edbb6cf8b65dad84108a902a7', 'modules.csv': '66350071d557c0833cc656516045455cd82020706ef3b5b02c0873a918fce946', 'events.csv': '74dd7bfb971cd318f6c7dbaf5de984c1b0326beb7745af70ca388ff8902b2c5f'}), 750: ('evidence/08/prefix.json', 'e745de8e49dc389532e3cfc9c7711c23aa498d2d6bde53a679f32ff8caa0d1fa', '59b0f389621ba0a05ce7eb9f7f0ec4f8f5ccc735969ef620350d5610465c9b86', {'ledger.csv': 'ca4ab10fe505acdbec7302ee35a5ab984559f597a2b184ce85cde21327486e73', 'crew.csv': '7c5a2486a2580690d60128dbd36dc3e5445e465edbb6cf8b65dad84108a902a7', 'modules.csv': 'fde726fb89ca7566d000ec51fa8edcc3103a3108d172c195b41f2f7fdf2ccd65', 'events.csv': '74dd7bfb971cd318f6c7dbaf5de984c1b0326beb7745af70ca388ff8902b2c5f'}), 800: ('evidence/09/prefix.json', 'dbf4639c21e71c8edd885c3a9aa18cada0d3a5c3c6ad5f77708db8ccd3d531e3', '9ee25b7434db3f917031b07f7a8ea30dd2b99557c469beb906241249f4a32232', {'ledger.csv': '4d77ec8dacef7621e090771b90ed9a7dca928d7c1c88ed016d70f07f5c41e1c5', 'crew.csv': '640708ce1bc75972c5be68da795a2c98b5e64224df7924ea435bff082ca4cf1a', 'modules.csv': '0b759687d5a0a02b7488bf0ec853886390d2abad07b04ece07ef94b9140c8b35', 'events.csv': 'ffc0ff29d6ca5a89253c1b6de526aeeba529b8add23a7eded9eb7bb5b24ac00d'}), 900: ('evidence/09/prefix0900-audit.json', '8b146ff30e1bbf856a33ee06d21986630a587031e1029c95abc6f364f4918744', '29b595989e47076f18965ca44aa7b8885885f8337ac43edcb6b334a7c2048cfe', {'ledger.csv': '9e6a0b675e070d495060eae56ac7b8374a57d598dc5b9ed2ee146d0d49cca867', 'crew.csv': '35650325a80c8f2240f2ceff1849ff72aaddb2033c4786d48e1bfc041f02a8fb', 'modules.csv': '2a2f057f635a5396f4253cd599066580cc126cc2906b9efde768bf18b12a1d2d', 'events.csv': '31b6c37c7ecdedea8caee6c29e1142742b5a772607d69f2445a3a48ceec89994'})}
verified={}
for cutoff,(origin,pin,expected,cols) in prior.items():
    test(sha((root/origin).read_bytes())==pin,'earlier proof changed '+origin)
    earlier=[]
    for line in raw.splitlines():
        if line.startswith('    {'):
            item=json.loads(line.rstrip(', '))
            if item.get('sol',item.get('start',0))>cutoff: continue
        if line.startswith('  ],'):earlier[-1]=earlier[-1].rstrip(',')
        earlier.append(line)
    trunc=sha(('\n'.join(earlier)+'\n').encode())
    test(trunc==expected,'signed state prefix '+str(cutoff))
    archive={}
    for filename,stamp in cols.items():
        tag=filename.split('.')[0];key=tag if tag!='ledger' else 'days'
        rows=sum(1 for item in data[key] if item.get('sol',item.get('start',0))<=cutoff)
        blob=(root/'data'/filename).read_bytes()
        archive[filename]=sha(b''.join(blob.splitlines(True)[:rows+1]))
        test(archive[filename]==stamp,'signed '+filename+' at '+str(cutoff))
    verified[cutoff]=dict(state=trunc,tables=archive,origin=origin,originHash=pin)
test(len(verified)==11,'all earlier cutoffs')
for name in ('modules','crew','events'):
    table=(root/'data'/(name+'.csv')).read_bytes()
    if name!='ledger':
        lines=list(csv.DictReader(table.decode().splitlines()))
        test(len(lines)==len(data[name]),name+' size')
        for a,b in zip(lines,data[name]):
            for k,v in a.items():
                want=b.get(k,'')
                if k=='peakDust' and v!='':test(Q(v)==want,name+' peakDust');continue
                test(v==('|'.join(want) if isinstance(want,list) else str(want)),name+' '+k)
spec=(root/'SPEC.md').read_text()
calendar={int(s):id for line in spec.splitlines() if re.match(r'\|(?:0[1-9]|10)\|',line)
          for s,id in re.findall(r'(\d+) ([THGBLOIPD]\d\d)',line) if int(s)<=1000}
test(len(calendar)==62,'calendar count')
test([(m['sol'],m['id']) for m in data['modules']]==list(calendar.items()),'installation')
arrivals={1:('INITIAL',4,0),88:('E02',8,850),177:('E04',12,1450),264:('E06',12,2500),377:('E08',12,2700),466:('E10',12,3850),573:('E12',12,4300),670:('E14',12,5450),780:('E15',12,5600),872:('E16',16,6100),967:('E18',16,3000)}
off=['P04','P05','P06']
for eid,kind,day,last,targets,people,food in [('E13','fault',631,636,off,0,0),('E14','supply',670,670,['D02'],12,5450),('E15','supply',780,780,['D02'],12,5600),('E16','supply',872,872,['D02'],16,6100),('E18','supply',967,967,['D02'],16,3000)]:
    e=next(e for e in data['events'] if e['id']==eid)
    test([e[k] for k in ('kind','start','peak','end','targets','people','food')]==[kind,day,day,last,targets,people,food],eid)
storm=data['events'][16]
test([storm[k] for k in ('id','kind','start','peak','end','targets','people','food','peakDust')]==['E17','storm',928,936,945,['P10'],0,0,Q(24,25)],'E17 peak')
test([e['id']for e in data['events']]==['E%02d'%i for i in range(1,19)],'event sequence')
test(all(m['type']==m['id'][0] for m in data['modules']),'module classification')
names={m['type']:m['name'] for m in data['modules'] if m['sol']<=900}
test(all(names[m['type']]==m['name'] for m in data['modules']),'module name')
csvdata=list(csv.DictReader((root/'data/ledger.csv').read_text().splitlines()))
test(len(csvdata)==1000,'csv rows')
with (root/'data/crew.csv').open() as f:
    csvcrew=[dict(r,sol=int(r['sol'])) for r in csv.DictReader(f)]
test(csvcrew==data['crew'] and len(data['crew'])==128,'crew')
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
events=[(40,40),(88,88),(151,151),(177,177),(228,235),(264,264),(348,365),(377,377),(446,454),(466,466),(535,535),(573,573),(631,636),(670,670),(780,780),(872,872),(928,945),(967,967)]
test(len(data['events'])==18 and [(r['start'],r['end']) for r in data['events']]==events,'event interval list')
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
    dust=Q(9,10)*min(Q(s-347,8),Q(366-s,11)) if 348<=s<=365 else Q(24,25)*min(Q(s-927,9),Q(946-s,10)) if 928<=s<=945 else 0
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
    if 801<=s<=1000 or 630<=s<=639 or s in (617,625,642,653,669,670,671,684,700,701,705,706,707,717,718,719,727,728,729,741,742,743,750,751,762,763,764,765,766,778,779,780,781,782,787,788,789,800):
        tables[s]=dict(s=s,oxygenMade=float(outputs[0]),oxygenCapacity=float(cap[0]),oxygenRate=float(source*counts["O"]/3600),oxygenClose=float(close["oxygen"]),oxygenOpen=float(start["oxygen"]),foodDeficit=float(demand[2]-outputs[2]),beds=4+12*counts["H"],gen=P,powerCap=cap[3],pv=float(pv),base=float(base),draw=float(draw),delta=float(pv+base-draw),start=float(start['energy']),close=float(close['energy']),share=float(close['energy']/cap[3]),spill=float(spill),food=float(close['food']),cargo=grams,crew=new,installed=M,greenhouses=G,mature=mature,waterMade=float(outputs[1]),population=N,oxygen=float(demand[0]),usedFood=float(demand[2]),waterGross=float(demand[1]),waterRecovered=float(recyc),waterClose=float(close['water']),waterOpen=float(start['water']),waterNet=float(demand[1]-recyc),loadKWh={k:float(v)for k,v in loads.items()},foodMade=float(outputs[2]),waterMargin=row["margins"]["water"].__float__())
test(crew==data['crew'],'crew / home mismatch')
stocks=close.copy()
for s,start,end,delta in reversed(allStocks):
    for k in K:
        test(stocks[k]==end[k],f'{s} reverse close {k}')
        stocks[k]-=delta[k]
        test(stocks[k]==start[k],f'{s} reverse open {k}')
test(stocks==init,'inverse stocks')
test((N,M,P,G,mature)==(128,62,10,12,12),'last day')
test(tables[718]['powerCap']==10800 and tables[717]['powerCap']==9600,'storage increase')
test(tables[728]['foodMade']==tables[727]['foodMade'] and tables[728]['mature']==8,'premature harvest')
b=close['energy']
for s in range(1000,0,-1):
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
test(all(len(row['crew'])<16 for index,row in tables.items() if index<872) and sum(row['people']==16 for row in data['events'] if row['start']<=900)==1,'first full capacity')
test(tables[872]['crew']==[p['id'] for p in e16] and [tables[k]['cargo']for k in (871,872,873)]==[0,6100,0],'full manifest')
test([tables[k]['waterNet'] for k in (871,872,873)]==[150.9,173.3,173.3],'water net')
test(all(tables[k]['waterClose']==3200 and tables[k]['waterMade']==tables[k]['waterNet'] for k in range(801,901)),'water steady')
test(all(tables[k]['close']==tables[k]['powerCap'] for k in range(801,901)),'energy full')
e16Load=16*33+16*per_ox*12+Q(224,10)*Q(22,10)
test(inverse[872][3]-inverse[871][3]==e16Load and inverse[873][3]==inverse[872][3],'E16 added load')
test([s for s in range(801,901)if tables[s]['cargo']!=0]==[872],'supply once')
test(all(inverse[k][3]-inverse[k-1][3]==6 for k in (805,868,889)),'H10 B05 L06 idle')
checks.update(firstFull=872,assignedE16=e16,housesE16=dict(homes),residentsKWh=528,oxygenExtraKWh=float(16*per_ox*12),waterExtraKWh=49.28,loadIncreaseKWh=float(e16Load),lowestBeforeCargo=min(range(801,873),key=lambda k:tables[k]['food']),lowestPowerReserve=min(range(801,901),key=lambda k:tables[k]['delta']),highestWaterUse=max(tables[k]['waterMade']for k in range(801,901)))
test([tables[k]['beds']for k in (903,904,967,987,988,1000)]==[124,136,136,136,148,148],'housing')
test(inverse[916][2]-inverse[915][2]==per_pv+per_base and tables[916]['close']==13200,'P10 generation')
test([k for k in range(901,1001) if tables[k]['mature']==12]==list(range(959,1001)),'G12 first harvest')
test(inverse[924][3]-inverse[923][3]==Q(1293,10),'G12 startup')
test(all(tables[k]['close']==13200 and tables[k]['delta']>0 for k in range(916,1001)),'positive reserve')
test(min(range(928,946),key=lambda i:tables[i]['delta'])==936 and tables[936]['pv']==45.76,'storm peak')
test([i for i in range(901,1001)if tables[i]['cargo']>0]==[967],'single receipt')
test([tables[k]['waterNet']for k in (966,967,968)]==[174.8,197.2,197.2],'new water draw')
test([n for n in range(941,1001)if tables[n]['waterClose']<3600]==list(range(941,949)),'water refill I07')
test([n for n in range(955,1001)if tables[n]['oxygenClose']<1520]==[955,956],'oxygen refill O07')
test(inverse[967][3]-inverse[966][3]==e16Load and inverse[968][3]==inverse[967][3],'E18 demand')
endCrew=[c for c in crew if c['event']=='E18'];usage=dict(Counter(c['home']for c in endCrew))
test(usage=={'H10':12,'H11':4}and [c['id']for c in endCrew]==['C%03d'%j for j in range(113,129)],'E18 rooms')
test([x for x in events if x[0]>900]==[(928,945),(967,967)],'final events')
checks.update(E17=dict(sol=936,peakDust=.96,minMargin=tables[936]['delta'],heading='Energy only, no battery drain',solar=tables[936]['pv'],food=tables[936]['foodMade'],baselineFood=tables[927]['foodMade'],demand=tables[936]['draw']),E18=dict(homes=usage,arrivals=endCrew,addedKWh=float(e16Load),waitingBedsAt967=8,waitingBedsAt1000=20),finalComposition=dict(counts),lastHarvest=959,receipts=sum(i['food']for i in data['events']),allFoodSelfShare=str(Q(24,128)),foodCover=int(close['food']//(104*per_food)),foodCoverZero=int(close['food']//(128*per_food)))
for f,h in hashes.items():test(sha((root/f).read_bytes())==h,'input changed '+f)
print(json.dumps(dict(result='PASS',hashes=hashes,signed900=verified[900]["state"],csv900=verified[900]["tables"],prefixes=verified,reverseCount=4000,method='integer fractions, exact inverse storage, JSON and CSV',days=1000,compared=nchecks,maxErr=float(err),checks=checks,samples=tables),indent=2))
