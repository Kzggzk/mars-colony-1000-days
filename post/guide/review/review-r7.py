"""Independent R7 timing and wording check. Trusted local pages only.
python3 -IBS review-r7.py ROOT LOCAL POCKET [--conform PATH] [--media media.json]
"""
import argparse,csv,sys,json,re,hashlib,subprocess
from pathlib import Path
if not __debug__:raise RuntimeError('Run without -O')
p=argparse.ArgumentParser(description=__doc__)
for n in ('root','local','pocket'):p.add_argument(n,type=Path)
p.add_argument('--conform',type=Path);p.add_argument('--media',type=Path)
a=p.parse_args()
h=Path(__file__).resolve().parent
r=a.root.resolve();c=a.conform or r/'.cache/conform-p05'
def j(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def checkeq(x,y):assert abs(x-y)<1e-8,(x,y)
def tab(p):
    with open(p,encoding='utf8') as f:return list(csv.DictReader(f))
def run(*cmd):return json.loads(subprocess.check_output(list(map(str,cmd))))
def conf(k):return j(c/(k+'.json'))
state=j(r/'data/state.json');days=[None,*state['days']]
frames=tab(c/'frames.csv')
short=tab(r/'evidence/release/brief/frames.csv')
def sol(f):return int(frames[f]['sol'])
def first(s):return next(i for i,f in enumerate(frames) if int(f['sol'])==s)
def ledger(day,name):return days[day]['ledger'][name]
assert len(frames)==3456 and len(short)==720
out={'clock':'P05 | 24 fps | frame numbers from zero | out exclusive | daily post-close snapshots','entries':{},'inputs':{}}
for k in ['film/voice.json','film/reading.json','post/brief/edit.json','data/state.json','data/ledger.csv','scene/ice.js','film/timeline.js','SPEC.md','evidence/release/audio/sound-cues.json','evidence/release/brief/accept.json','evidence/release/brief/frames.csv']:
    out['inputs'][k]=sha(r/k)
for k in ['frames.csv','shots.csv','bus.json','landings.json','permit.json','last-permit.json','compressor.json','water-pair.json','finale.json']:
    out['inputs']['conform/'+k]=sha(c/k)
for kind,page in [('local',a.local),('pocket',a.pocket)]:
    old=run(sys.executable,'-IBS',r/'post/guide/guide-review.py',r,page,'--kind',kind,'--conform',c)
    clock=run('node',h/'clock-r7.mjs',page,r,c)
    assert old['status']==clock['status']=='PASS'
    assert old['guideSHA256']==clock['hash']==sha(page)
    assert old['dialogValidation']['total']==572 and old['daily']['ledgerFields']==44000
    out['entries'][kind]={'sha256':sha(page),'catalog':old['localCatalog'],'priorChecks':{k:old[k] for k in ['dialogValidation','daily','clock','interval','trials']}}
    if kind=='local':out['clockChecks']={k:v for k,v in clock.items() if k!='hash'}
    else:assert out['clockChecks']=={k:v for k,v in clock.items() if k!='hash'}
if a.media:
    media=j(a.media);assert media['status']=='PASS'
    assert media['pageSHA256']==[sha(a.local),sha(a.pocket)]
    for k,pg,version in [('local',a.local,'wide'),('pocket',a.pocket,'wide'),('brief',a.local,'short'),('brief',a.pocket,'short')]:
        m=json.loads(re.search(r'const M=(.*);',pg.read_text('utf8'))[1])
        z=media['films'][k];assert z['sha256']==sha(pg.parent/m['links'][version])
        assert z['decodedFrames']==(720 if k=='brief' else 3456)
        assert len(z['voice'])==(9 if k=='brief' else 30)
        assert all(lag==0 and corr>.8 for _,_,_,corr,lag in z['voice'])
    out['mediaSHA256']=sha(a.media)
# All 13 claims use captions anchored to the shot or the source phase. Bed count is daily.
for day in range(1,1001):
    d=days[day];hs=sum(q.startswith('H') for q in d['active'])
    assert d['beds']==4+12*hs and len(d['active'])==d['moduleCount']
    assert ('H12' in d['active'])==(day>=988)
    assert ('I02' in d['offline'])==(228<=day<=235)
    assert ('O02' in d['offline'])==(446<=day<=454)
    assert bool(set(d['offline'])&{'P04','P05','P06'})==(631<=day<=636)
    if day>=967:assert d['population']==128 and d['beds']==(136 if day<988 else 148)
assert days[988]['commissioned']==['H12'] and first(988)==3219 and first(1000)==3264
assert days[1000]['moduleCount']==62 and days[1000]['beds']-days[1000]['population']==20
checkeq(ledger(1000,'food')['produced']/ledger(1000,'food')['demand'],.1875)
assert all(days[i]['population']==4 for i in range(1,88))
assert days[1]['active']==['T01'] and days[40]['commissioned']==['G01']
assert all(not ledger(i,'food')['produced'] for i in range(1,75))
assert all(days[i]['powerLoads']['greenhouse']==120 for i in range(40,75))
checkeq(ledger(75,'food')['produced'],1.27408915)
assert days[151]['commissioned']==['B01'] and days[151]['beds']==days[150]['beds']==28
checkeq(ledger(227,'water')['close']-ledger(235,'water')['close'],36.8)
for i in range(228,236):
    w=ledger(i,'water');checkeq(w['open']-w['close'],4.6);assert w['shortfall']==0 and w['produced']==32
checkeq(days[451]['oxygenCapacity'],73.97937);checkeq(ledger(451,'oxygen')['produced'],40.9352514)
assert all(ledger(i,'oxygen')['produced']==ledger(i,'oxygen')['demand'] for i in range(446,456))
for n,dust in [(355,.9),(936,.96)]:
    d=days[n];N=d['population'];P=sum(q[0]=='P' for q in d['active'])
    checkeq(d['solar'],P*114.4*(1-dust));checkeq(d['basePower'],P*40*88775.244/3600*.86)
    checkeq(d['powerLoads']['residents'],N*(33+13*dust))
    checkeq(ledger(n,'food')['produced'],d['mature']*2*.62*88775.244/86400*(1-.45*dust))
checkeq(days[936]['margins']['energy'],110.2207208)
# Fixed per-frame actions vs daily postings.
bus=conf('bus')['samples'];m={q['f']:q for q in bus}
assert list(m)==list(range(2135,2290))
for f,q in m.items():
    d=days[sol(f)];b=d['ledger']['energy']
    assert q['sol']==d['sol'] and q['closed']==(f<=2136 or f>=2266)
    assert q['online']==[('P%02d'%i) not in d['offline'] for i in range(1,8)]
    for k in ('produced','demand','close','cap'):checkeq(q[k],b[k])
    checkeq(q['delta'],b['close']-b['open'])
assert m[2136]['gap']==0 and m[2146]['gap']==m[2256]['gap']==.48 and m[2266]['gap']==0
checkeq(m[2137]['gap'],.01344)
assert next(f for f,q in m.items() if f>2136 and q['close']==q['cap'])==first(638)==2288
assert m[2288]['close']==9600
checkeq(m[2252]['close'],5302.7554728)
out['bus']=[{k:m[f][k] for k in ('f','sol','gap','closed','close','delta')} for f in (2136,2137,2146,2252,2256,2265,2266,2288)]
comp={q['f']:q for q in conf('compressor')['samples']}
assert all(q['online']==('O02' not in days[sol(f)]['offline']) for f,q in comp.items())
assert next(f for f,q in comp.items() if q['speed']==0)==1624
assert comp[1680]['speed']==0 and comp[1680]['gap']==.39
assert next(f for f,q in comp.items() if f>=1680 and q['closed'])==1685
assert next(f for f,q in comp.items() if f>=1680 and q['speed']==1)==1695
landing=conf('landings')
assert len(landing)==10 and max(len(days[q['sol']]['arrivals']) for q in landing.values())==16
for key,n,people,kg in [('E02',88,8,850),('E12',573,12,4300),('E16',872,16,6100),('E18',967,16,3000)]:
    assert landing[key]['sol']==n and len(days[n]['arrivals'])==people and ledger(n,'food')['delivered']==kg
assert first(573)==1968 and landing['E12']['touch']==1996>first(573)
assert first(872)==2682 and landing['E16']['touch']==2710 and landing['E18']['touch']==3080
for name,n,t in [('permit',872,[2718,2735,2753]),('last-permit',967,[3088,3107,3125])]:
    q=conf(name);assert [q[k] for k in ('ramp','stop','exit')]==t and q['crew']==days[n]['arrivals']
    assert all(p['permitted']==(p['f']>=t[2]) for p in q['path'])
    assert next(p['f'] for p in q['path'] if p['permitted'])==t[2]
    assert any(p['f']==t[2]-1 and p['gap']>0 for p in q['path'])
q=conf('finale')['path']
assert next(p['f'] for p in q if any(p['returns']))==3373
assert next(p['f'] for p in q if all(p['returns']))==3414
q=next(p for p in q if p['f']==3366);assert sum(q['signals'])==8 and sum(q['returns'])==0
# Recompute the two water paths to the end of the card, in 0.1 kg integer units.
pairs=conf('water-pair');assert [z['frame'] for z in pairs]==list(range(2635,2682))
for x,z in enumerate(pairs,825):assert z['sol']==x==sol(z['frame']) and z['label']=='日末存水' and z['unit']=='kg'
for index,loss in [(0,7),(1,10)]:
    store=4500
    for n in range(1,872):
        d=days[n];I=sum(m[0]=='I' for m in d['active']);active=sum(m[0]=='I' and m not in d['offline'] for m in d['active'])
        net=2*loss*d['population']+15*sum(m[0]=='G' for m in d['active'])
        ice=min(320*active,net+8000+4000*I-store)
        available=store+ice
        assert available>=15*sum(m[0]=='G' for m in d['active'])
        missing=max(0,net-available)*100/loss
        store=max(0,available-net)
        if n<825:continue
        item=pairs[n-825]['items'][index]
        # Card net subtracts actual recovered water. Full-supply makeup plus missing recycling.
        net+=missing*(1-loss/100)
        for k,y in dict(rate=1-loss/100,stored=store/10,missing=missing/10,net=net/10,ice=ice/10,energy=ice*.22).items():checkeq(item[k],y)
out['snapshots']=[dict(sol=n,beds=days[n]['beds'],population=days[n]['population'],modules=days[n]['moduleCount'],new=days[n]['commissioned'],food=ledger(n,'food')['produced']) for n in (967,968,980,987,988,1000)]
# Bilingual original record and display SRT/VTT; preserve text and time boundaries.
voice=j(r/'film/voice.json');read=j(r/'film/reading.json')
sound=[q for q in j(r/'evidence/release/audio/sound-cues.json') if re.fullmatch('VO[0-9]{2}',q['name'])]
assert len(voice)==len(sound)==17 and len(read)==30
for idx,(s,t,u,en,zh) in enumerate(voice,1):
    assert ' '.join(x[3] for x in read if x[2]==idx)==en
    assert sound[idx-1]==dict(name='VO%02d'%idx,t=u,words=en)
def stamp(s):
    ms=int(s*1000+.5);return '00:%02d:%02d,%03d'%(ms//60000,ms//1000%60,ms%1000)
for file,text in [('en',3),('zh-Hans',4)]:
    for prefix,items in [('',voice),('read-',read)]:
        body=[]
        for idx,x in enumerate(items,1):
            start,end=(x[0]/24,x[1]/24) if prefix else (x[2]-.06,min(144,x[2]+x[1]-x[0]+.18))
            body.append('%d\n%s --> %s\n%s'%(idx,stamp(start),stamp(end),x[text]))
        s='\n\n'.join(body)+'\n'
        assert (c/(prefix+file+'.srt')).read_text('utf8')==s
        assert (c/(prefix+file+'.vtt')).read_text('utf8')=='WEBVTT\n\n'+re.sub(r'(\d\d:\d\d:\d\d),',r'\1.',s)
edit=j(r/'post/brief/edit.json');entries=j(r/'evidence/release/brief/accept.json')['stems']['dialogue']['speech']
assert [z['reading'] for z in entries]==[1,2,20,21,22,27,28,29,30]
assert [(x['in'],x['out']) for x in edit['cuts']]==[(0,168),(2116,2305),(3048,3144),(3189,3456)]
assert [x.get('dialogueShiftFrames',0) for x in edit['cuts']]==[0,0,6,0]
for f,q in enumerate(short):
    src=f+(0 if f<168 else 1948 if f<357 else 2691 if f<453 else 2736)
    assert (int(q['frame']),int(q['src']),int(q['sol']))==(f,src,sol(src))
out['readings']=[]
for idx,(start,stop,v,en,zh) in enumerate(read,1):
    assert start<stop and (idx==1 or start>=read[idx-2][1])
    row=dict(line=idx,voice=v,long=[start,stop],sol=[sol(start),sol(stop-1)],en=en,zh=zh)
    if b:=next((z for z in entries if z['reading']==idx),None):
        offset=0 if idx<=2 else 1948 if idx<27 else 2685 if idx<=28 else 2736
        assert (b['en'],b['zh'],b['voice'])==(en,zh,v)
        assert b['caption']==[start-offset,(3373 if idx==30 else stop)-offset]
        assert b['caption'][0]*2000<=b['voicedSamples'][0]<b['voicedSamples'][1]<b['caption'][1]*2000
        row['brief']=b['caption']
    out['readings'].append(row)
out['status']='PASS'
print(json.dumps(out,ensure_ascii=False,indent=2))
