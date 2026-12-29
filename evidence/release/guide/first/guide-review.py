"""Read-only check of a trusted guide, the authoritative daily tables and a P05 conform.
Use Python 3.9+ and Node 26. No third-party packages. stdout is a redacted receipt."""
import argparse,ast,csv,hashlib,json,math,re,subprocess
from collections import Counter
from fractions import Fraction as F
from pathlib import Path as P
if not __debug__:raise SystemExit('Keep assertions enabled')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('project',type=P)
parser.add_argument('entry',type=P)
parser.add_argument('--conform',type=P)
args=parser.parse_args()
root=args.project.resolve();entry=args.entry.resolve();folder=entry.parent
conform=args.conform or root/'.cache/conform-p05'
here=P(__file__).resolve().parent
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
J=lambda p:json.loads(p.read_bytes())
def rows(path):
 with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def close(a,b,eps=1e-7):
 assert abs(float(a)-float(b))<=eps,(a,b)
def tc(f):return f'00:{f//1440:02d}:{f//24%60:02d}:{f%24:02d}'
def num(q):return round(float(q),12)
def jsonable(obj):return num(obj) if isinstance(obj,F) else str(obj)
inputs=['post/guide/build.py','post/guide/index.template.html','SOURCES.md','SPEC.md','data/ledger.csv','data/state.json','data/modules.csv','data/crew.csv','data/events.csv','evidence/release/print/release-hq.json','evidence/release/brief/frames.csv','evidence/release/experiments/decision-proof.json','evidence/10/gate.md']
confFiles=['frames.csv','shots.csv','finale.json','landings.json','last-permit.json','permit.json','bus.json','terminal.json','sections.json','water-pair.json','compressor.json','lock.json']
hashes={f:H(root/f)for f in inputs}
hashes.update({name:H(here/name) for name in ('guide-review.py','guide-routes.mjs')})
hashes.update({'conform/'+f:H(conform/f)for f in confFiles})
spec=(root/'SPEC.md').read_text()
for w in ('88775.244','0.83','0.62','1.5G','20N','每座 120','满 35','0.45d','0.86','2.6','33 + 13d','1 kg/h','32 kg/sol'):assert w in spec,w
hq=J(root/'evidence/release/print/release-hq.json')
for key,f in [('frames.csv','conform/frames.csv'),('state.json','data/state.json')]:assert hashes[f]==hq['source'][key]
assert hq['status']=='PASS' and hq['fps']==24
grid=rows(root/'data/ledger.csv');state=J(root/'data/state.json')
days=state['days'];frames=rows(conform/'frames.csv');shots=rows(conform/'shots.csv');brief=rows(root/'evidence/release/brief/frames.csv')
assert (len(days),len(grid),len(frames),len(brief),len(shots))==(1000,1000,3456,720,92)
modules=rows(root/'data/modules.csv');crew=rows(root/'data/crew.csv')
events={e['id']:e for e in rows(root/'data/events.csv')}
assert (len(events),len(crew),len(modules))==(18,128,62)
resources=('oxygen','water','food','energy')
keys='open delivered produced recycled demand used loss spill close shortfall cap'.split()
errors=[];nulls=0
for i,(day,row) in enumerate(zip(days,grid),1):
 assert i==day['sol']==int(row['sol']) and row['feasible']=='true'
 for r in resources:
  for k in keys:
   a=day['ledger'][r][k];b=row[r+'_'+k]
   if a is None:
    assert b=='' and r=='food' and k=='cap'
    nulls+=1
   else:errors.append(abs(float(a)-float(b)))
assert max(errors)<1e-9
# Recompute baseline from occupancy, commission dates and events, in rationals.
hour=F('88775.244')/3600;ratio=hour/24
N=0; O,W,D,B=map(F,[180,450,650,1200])
pred=[];maxDiff=0
for sol,day in enumerate(days,1):
 active={v['id']:int(v['sol']) for v in modules if int(v['sol'])<=sol}
 current=[e for e in events.values()if int(e['start'])<=sol<=int(e['end'])]
 off=[u for e in current if e['kind']=='fault' for u in e['targets'].split('|')]
 count=Counter(i[0]for i in active);online=Counter(i[0]for i in active if i not in off)
 M=len(active);G=count['G'];N=sum(int(v['sol'])<=sol for v in crew)
 mature=sum(k.startswith('G') and sol-start>=35 for k,start in active.items())
 beds=4+12*count['H']
 assert [N,M,beds,mature]==[day[x]for x in ('population','moduleCount','beds','mature')]
 assert set(off)==set(day['offline']) and set(active)==set(day['active'])
 assert [e['id']for e in current]==day['eventIds']
 dust=F(0)
 for e in current:
  if e['kind']=='storm':
   a,p,z=[int(e[k]) for k in ('start','peak','end')]
   dust=F(e['peakDust'])*min(F(sol-a+1,p-a+1),F(z-sol+1,z-p+1))
 delivered=sum(int(e['food'])for e in current)
 oxygenUse=ratio*N*F('.83');oxygenMax=hour*online['O'];oxygenProd=min(oxygenMax,260+180*count['O']-O+oxygenUse)
 waterGross=N*20+G*F('1.5');rec=N*20*F('.93');waterMax=32*online['I'];waterCap=800+400*count['I'];ice=min(waterMax,waterCap-W+waterGross-rec)
 foodUse=ratio*N*F('.62');crop=ratio*F('.62')*2*mature*(1-F('.45')*dust)
 solar=online['P']*F('114.4')*(1-dust);nuclear=online['P']*40*hour*F('.86')
 eUse=(33+13*dust)*N+6*M+120*G+12*oxygenProd+F('2.2')*ice
 eCap=1200*(1+count['P']);spill=max(F(0),B+solar+nuclear-eUse-eCap)
 O+=oxygenProd-oxygenUse;W+=ice+rec-waterGross;D+=delivered+crop-foodUse;B+=solar+nuclear-eUse-spill
 assert min(O,W,D,B)>=0
 for r,closeVal,prod,need in [('oxygen',O,oxygenProd,oxygenUse),('water',W,ice,waterGross),('food',D,crop,foodUse),('energy',B,nuclear+solar,eUse)]:
  for k,q in [('close',closeVal),('produced',prod),('demand',need),('shortfall',0),('recycled',rec if r=='water' else 0),('delivered',delivered if r=='food'else 0),('spill',spill if r=='energy'else 0)]:
   maxDiff=max(maxDiff,abs(day['ledger'][r][k]-float(q)))
 for k,q in [('dust',dust),('solar',solar),('basePower',nuclear),('oxygenCapacity',oxygenMax),('waterCapacity',waterMax)]:close(day[k],q)
 pred.append(dict(sol=sol,N=N,M=M,beds=beds,G=G,mature=mature,staffed=online['P'],installed=count['P'],d=dust,solar=solar,nuclear=nuclear,use=eUse,cap=eCap,surplus=solar+nuclear-eUse,B=B,W=W,wcap=waterCap,wmax=waterMax,gross=waterGross,rec=rec,ice=ice,omax=oxygenMax,oused=oxygenUse,oprod=oxygenProd,crop=crop,need=foodUse,shipment=delivered,D=D))
assert maxDiff<1e-7
day=lambda s:pred[s-1]
def e13(restore):
 b=1200
 for q in pred:
  s=q['sol'];power=q['installed']-(3 if 631<=s<restore else 0)
  inc=power*(40*hour*F('.86')+F('114.4')*(1-q['d']))
  net=b+inc-q['use']
  if net<0:return dict(first=s,gap=-net,open=b)
  b=min(q['cap'],net)
 return dict(first=None,close=b)
def water(rate):
 b=450;energy=1200;first=None;short=F(0)
 for q in pred:
  need=q['N']*20*(1-rate)+q['G']*F('1.5')
  made=min(q['wmax'],q['wcap']-b+need);net=b+made-need
  # The lower trial first binds on the terminal day. Power remains sufficient then.
  energy=min(q['cap'],energy+q['surplus']-F('2.2')*(made-q['ice']))
  assert energy>=0
  if net<0:
   first=first or q['sol'];short-=net
   assert b+made>q['G']*F('1.5')
  b=max(0,net)
 return dict(first=first,netGap=short,grossGap=short/(1-rate),close=b)
def food(event,weight=0):
 b=650;first=None;gap=0;cum=0;last=None
 for q in pred:
  s=q['sol'];delivered=weight if s==int(events[event]['start'])else q['shipment']
  net=b+delivered+q['crop']-q['need']
  if net<0:
   if first is None:first=s;gap=-net
   cum-=net;last=s
  b=max(0,net)
 return dict(first=first,firstGap=gap,total=cum,last=last,close=b)
# Integer half-kilogram accounting gives an exact rational interval bound.
minpair=None;minfrac=None;den=1;checked=0
for i in range(len(pred)):
 supply=2*(450 if i==0 else pred[i-1]['wcap']);gross=0
 for j in range(i,len(pred)):
  q=pred[j];supply+=2*q['wmax']-3*q['G'];gross+=40*q['N'];checked+=1
  if minfrac is None or supply*den<minfrac*gross:minpair=(i+1,j+1);minfrac=supply;den=gross
limit=1-F(minfrac,den)
assert checked==500500 and minpair==(573,1000) and limit==F(182243,200240)
trials=dict(restore644=e13(644),restore645=e13(645),rateLower=water(F('.91012')),rateUpper=water(F('.91013')),cancelE16=food('E16'),keep475=food('E16',475),keep476=food('E16',476),cancelE18=food('E18'))
assert trials['restore644']['first'] is None and trials['restore645']['first']==644
assert trials['restore645']['gap']==F('756.4238968')
assert trials['rateLower']['first']==1000 and trials['rateLower']['netGap']==F('2.2848') and trials['rateUpper']['close']==F('5.7248')
assert trials['cancelE16']['first']==958 and trials['cancelE16']['last']==966 and trials['cancelE16']['total']==F('475.707609051475')
assert trials['keep475']['first']==966 and trials['keep476']['first'] is None and trials['cancelE18']['first'] is None
# Use the shipped guide as the final authority, and verify build inputs separately.
html=entry.read_text()
M=json.loads(re.search(r'const M=(.*);',html)[1]);L=M['links'];claims=M['claims']
tree=ast.parse((root/'post/guide/build.py').read_text())
values={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)and getattr(n.targets[0],'id',None)in {'cues','extra'}}
assert values['extra']==dict(power='E13=645&sol=644',water='W=91.012&sol=1000',food='E16=0&sol=958',last='E18=0&sol=1000')
assert len(claims)==len(values['cues'])==13
for name in L['files']:
 f=folder/name['h'];assert f.is_file()and f.stat().st_size==name['b'],name['h']
assert len(M['days'])==1000
for row,x in zip(days,M['days']):
 assert x==[row['population'],row['beds'],row['moduleCount'],row['mature']]+[row['ledger'][k]['close']for k in resources]
slots=[];frameError=0
for n,x in enumerate(frames):
 s=int(x['sol']);d=days[s-1];key=[x['shot'],x['id'],x['rig']]
 if not slots or key!=slots[-1][1:]:slots.append([n]+key)
 assert int(x['frame'])==n and x['tc']==tc(n) and M['clock'][n]==s
 assert int(x['people'])==d['population'] and int(x['modules'])==d['moduleCount']
 for k in resources:
  q=float(x[k+('_kWh' if k=='energy'else '_kg')])
  frameError=max(frameError,abs(q-d['ledger'][k]['close']))
assert frameError<=5.0001e-7 and slots==M['slots'] and len(slots)==92
for i,(v,row)in enumerate(zip(slots,shots)):
 start,shot,target,rig=v
 stop=slots[i+1][0]if i<91 else 3456
 assert [tc(start),tc(stop),shot,target,rig]==[row[k] for k in ('in','out_exclusive','shot','subject','camera')]
assert set(M['clock'])==set(range(1,1001)) and len(M['clock'])==3456
for n,x in enumerate(brief):
 f=int(x['src']);assert n==int(x['frame']) and f==M['short'][n]and frames[f]['sol']==x['sol']
def conf(name):return J(conform/(name+'.json'))
final=conf('finale');relay=[x['id']for x in final['relays']]
assert relay==['I07','B04','H08','T01','G08','P03','P06','P10']
def firstFlag(which,i):return next(x['f']for x in final['path']if x[which][i])
outbound=[firstFlag('signals',i)for i in range(8)];back=[firstFlag('returns',i)for i in range(8)]
assert outbound==sorted(outbound) and back==sorted(back,reverse=True)
pairs=conf('water-pair')
assert all([v['rate']for v in p['items']]==[.93,.9] for p in pairs)
assert [p['frame']for p in pairs]==list(range(2635,2682))
assert conf('compressor')['halt']==1624 and conf('bus')['generatorIds']==['P04','P05','P06']
assert any(x['frame']==741 and x['id']=='B01' for x in conf('sections'))
terminal=conf('terminal');assert terminal['sol']==535 and terminal['first']<=1875<=terminal['last']
landing=conf('landings');assert landing['E12']['id']=='D02' and landing['E18']['touch']==3080
permit=conf('last-permit');assert permit['crew'][-1]=='C128'
assert [permit[k]for k in ('ramp','stop','exit')]==[3088,3107,3125]
p0={x['f']:x for x in permit['path']}
assert not p0[3106]['parked'] and p0[3107]['parked']and not p0[3124]['permitted']and p0[3125]['permitted']
assert conf('permit')['exit']==2753
assert [q['sol']for q in pred if q['crop']][0]==75
assert day(150)['beds']==day(151)['beds']==28
assert day(227)['W']==1600 and day(235)['W']==F('1563.2') and all(day(i-1)['W']-day(i)['W']==F('4.6')for i in range(228,236))
assert day(355)['solar']==day(936)['solar']==F('45.76') and day(355)['staffed']==4 and day(936)['staffed']==10
assert day(446)['omax']==F('73.97937')and day(446)['oused']==day(446)['oprod']
assert day(573)['N']-day(572)['N']==12 and day(573)['shipment']==4300
assert day(1000)['crop']/day(1000)['need']==F(3,16)and day(1000)['beds']-day(1000)['N']==20
# Each tuple fixes a distinct claim, relevant proof excerpt markers, and the external source's limited role.
review=[
 ('setup',1,'T01','',('帐篷 4 床','初存氧 180'),'首日库存、4 床和预置船队是设计输入。'),
 ('grow',40,'G01','S19',('35 日','第 75 日','1.27408915'),'S19 是冠层面积和热量估算，干粮当量另用 S17。35 sol 为设定。'),
 ('cave',151,'B01','W04',('151 日','28 张常住床'),'W04 在 Pavonis Mons。阿卡迪亚拟址及附近的可用洞穴均属假设。'),
 ('mine',235,'I02','S13',('4.6 kg','36.8 kg','32 kg'),'浅冰遥感线索不能确认矿点储量或日产率。I02 停机期间 I01 仍采水。'),
 ('dust',355,'P04','S09',('457.60','45.76','713.250'),'InSight 个案是背景。90% 是同配置无尘光伏的情景降幅。'),
 ('gas',446,'O02','S15',('73.97937','40.93525'),'MOXIE 原型与三台设备的模型产能分列。当天实际生产等于需求。'),
 ('pad',535,'D02','',('第 535 日','第 573 日','D01'),'接驳来自近火轨道的预置船队，不解地火发射窗口。'),
 ('power',636,'P07','S12',('5,302.7555','756.4238968','644 日'),'40 kW 为设计目标。隔离时刻及设备可用性取决于剧本。第 644 日恢复可过。'),
 ('water',798,'I06','S18',('91.012%','91.013%','5.7248','2.2848'),'ISS 演示不能证明本站回收率。片中 93% 和 90%，临界值来自千日试验。'),
 ('food',872,'D02','S17',('475.708','476','27.228'),'S17 仅供定额。只撤 E16 干粮，乘员照常入住。首日仍能部分供应。'),
 ('lastdust',936,'P10','S08',('10 路','110.2207208','0.96'),'ESA 尘暴影像提供背景。96% 是同日光伏情景减幅。储电和供需余量分列。'),
 ('pov',967,'D02','',('f3080','f3088','f3107','f3124','f3125'),'日末人口 128 为结账值，接地与放行按独立剪辑时钟。'),
 ('last',1000,'T01','S17',('15.289','81.542','18.75%','128 / 148'),'18.75% 是末日干粮当量比。投运 62 个模块，参与联调 8 个节点。')]
sourceRows=(root/'SOURCES.md').read_text().splitlines()
context={};refs=set()
for i,row in enumerate(sourceRows,1):
 match=re.match(r'^\| ([SW]\d+) · \[([^\]]+)\]\((https://[^)]+)\)',row)
 if match:context[match[1]]=[i,match[2],match[3]]
# Verify the numerical statements against full-precision values before display rounding.
t=trials
markersByKey={
 'setup':[f"{day(1)['beds']} 个床位","4 名成员","预置库存"],
 'grow':['35 日','75 日',f"{float(day(75)['crop']):.3f} kg"],
 'cave':[f"{day(151)['beds']} 个常住床位","假设"],
 'mine':['I02','8 日','4.6 kg','36.8 kg',f"{float(day(235)['W']):,.1f} kg"],
 'dust':['90%',f"{float(day(355)['solar']):.2f} kWh",f"{float(day(355)['surplus']):.2f} kWh"],
 'gas':['48 人',f"{float(day(446)['omax']):.3f} kg",f"{float(day(446)['oused']):.3f} kg"],
 'pad':['535 日','573 日','12 人','D01','D02'],
 'power':['637 日','644 日',f"{float(t['restore645']['gap']):.3f} kWh",f"{float(day(636)['B']):,.3f} kWh"],
 'water':['0.001 个百分点','93%','90%','91.012%','91.013%',f"{float(limit)*100:.6f}%",f"{float(t['rateLower']['netGap']):.4f} kg",f"{float(t['rateUpper']['close']):.4f} kg"],
 'food':['6,100 kg','第 958','966 日',f"{float(t['cancelE16']['total']):.3f} kg",f"{math.ceil(t['cancelE16']['total'])} kg"],
 'lastdust':['96%','10 路',f"{float(day(936)['surplus']):.3f} kWh"],
 'pov':['C128','f3088','f3107','f3124','128 人'],
 'last':['20 张空床','62 个模块','8 个节点','8 盏灯','18.75%',f"{float(day(1000)['crop']):.3f} kg",f"{float(day(1000)['need']):.3f} kg"]}
qrows=[]
for c,src,reviewed in zip(claims,values['cues'],review):
 k,sol,target,ref,markers,note=reviewed
 frame,ds,title,eye,finding,scope,proof,key,r=src
 assert (k,sol,ref)==(key,ds,r)and frames[frame]['id']==target and frames[frame]['sol']==str(sol)
 assert c==dict(f=frame,sol=sol,title=title,eye=eye,finding=finding,scope=scope,proof=proof,k=k,trial=values['extra'].get(k),ref=context[ref][1:]if ref else None),k
 for text in markersByKey[k]:assert text in (title+eye+finding+scope),(k,text)
 if ref:refs.add(ref)
 f=root/proof;hashes[proof]=H(f)
 assert H(folder/L['root']/proof)==hashes[proof]
 lines=f.read_text().splitlines()
 locations={}
 for token in markers:
  line=next((i for i,line in enumerate(lines,1) if token in line),None)
  assert line,(proof,token)
  locations[token]=line
 qrows.append(dict(key=k,frame=frame,sol=sol,tc=tc(frame),shot=frames[frame]['shot'],target=target,rig=frames[frame]['rig'],proof=proof,proofMarkers=locations,checkedText=markersByKey[k],ref=ref or None,sourceLine=context[ref][0] if ref else None,role=note))
assert '8 个节点' in claims[-1]['eye'] and '90%' in claims[8]['eye']
node=json.loads(subprocess.check_output(['node',str(here/'guide-routes.mjs'),str(entry),str(root)]))
assert not node['mismatches'] and node['mapcheck']==4176 and node['htmlSHA256']==H(entry)
release=J(root/'evidence/release/experiments/decision-proof.json')
assert release['sha256']==node['pageSha256'][1]
for t in node['routes']:
 if t['key'] not in values['extra']:continue
 a=t['action'];b=trials[dict(power='restore645',water='rateLower',food='cancelE16',last='cancelE18')[t['key']]]
 assert a['first']==b['first']
 for key,value in b.items():
  if key not in ('first','last','open'):close(a[{'gap':'firstGap','grossGap':'firstGap','netGap':'net','total':'cum'}.get(key,key)],value)
result=dict(status='PASS',scope='Daily model, source mapping, P05 film and short-edit clocks, delivered HTML logic. No public URL fetch, GPU or live player playback.',
 guideSHA256=H(entry),inputs=hashes,localCatalog=len(L['files']),clock=dict(main=len(frames),short=len(brief),shots=len(slots),fps=24,frameMaxError=frameError),
 daily=dict(ledgerFields=len(errors)+nulls,numericFields=len(errors),nullFoodCaps=nulls,stateCSVMaxError=max(errors),rationalRecomputeMaxError=maxDiff,fullSupplyDays=1000),
 sourceReferences={k:context[k]for k in sorted(refs)},claims=qrows,
 cueData={str(s):day(s)for s in sorted({c['sol']for c in claims}|{75,227,228,236,573,637,958,966})},
 actionClocks=dict(relays=relay,signalFrames=outbound,returnFramesByNode=back,filmWaterComparison=[2635,2681],filmRates=[.93,.90],terminal={x['name']:x['frame']for x in terminal['transitions']},E16Release=2753,E18Touch=3080,E18Ramp=3088,E18Stop=3107,E18Release=3125),
 interval=dict(tested=checked,binding=minpair,waterFraction=str(limit),waterPercent=float(limit*100)),trials=trials,offlineRouteChecks=node)
print(json.dumps(result,ensure_ascii=False,indent=2,default=jsonable))
