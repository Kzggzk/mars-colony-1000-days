#!/usr/bin/env python3
"""Offline read-only exact Sol 1..1000 check from the distributed directory, Python 3.9+.
No archive code is executed and no files are extracted.
python3 -IBS archive-replay.py ARCHIVE > checks.json
"""
import argparse, csv, hashlib, html, io, itertools, json, math, re, sys, zipfile
from fractions import Fraction as F
from decimal import Decimal, localcontext
from pathlib import Path
from collections import Counter
from contextlib import ExitStack

if not __debug__:
    raise RuntimeError('Do not disable assertions')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('archive',type=Path)
a=parser.parse_args().archive
assert (a/'index.html').is_file(), 'Specify the unpacked directory containing index.html'
R=a/'research';N=1000
root='mars-colony-1000-days/'
def H(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for piece in iter(lambda:f.read(1048576),b''):h.update(piece)
        return h.hexdigest()
def text(p):return p.read_text(encoding='utf8')
def lines(p):return text(p).splitlines()
def table(s,delim=','):return list(csv.DictReader(io.StringIO(s.lstrip('\ufeff')),delimiter=delim))
def embed(name):return json.loads(re.search('<script[^>]+application/json[^>]+>(.*?)</script>',text(a/name),re.S)[1])
def dec(v):
    if v is None:return None
    v=F(v)
    with localcontext() as ctx:
        ctx.prec=26
        return format((Decimal(v.numerator)/Decimal(v.denominator)).normalize(),'f')
def close(x,y,eps=1e-8):
    assert abs(float(x)-float(y))<=eps,(x,y)
def exact(x,factor):
    result=F(x)*factor
    assert result.denominator==1
    return result.numerator
def counts(sets,prefix):return sum(m.startswith(prefix) for m in sets)
def parse_list(t):return [] if not t else t.split('|')
def fields(t):return dict(zip(KEY,t))
def delta(x,y):
    if x is None:assert y in (None,'','自带库容');return 0
    return abs(float(x)-float(y))
def sols(lo=1):return range(lo,1001)
KEY='open delivered produced recycled demand used loss spill close shortfall cap'.split()
LOOPS='oxygen water food energy'.split()
assert (a/'SOURCES.md').read_bytes()==(R/'SOURCES.md').read_bytes()
manifest={name:h for h,name in [l.split('  ',1) for l in lines(a/'SHA256SUMS')]}
assert len(manifest)==len(lines(a/'SHA256SUMS'))
folderpaths=[k for k in manifest if k.startswith('research/') or k in ['README.md','SOURCES.md','red-day-source.zip','red-day-food.zip','red-day-lab.zip','red-day-start.zip','red-day-interactive.zip'] or k.endswith('.html')]
for k in folderpaths:
    assert not Path(k).is_absolute() and '..' not in Path(k).parts
    assert digest(a/k)==manifest[k],k
links={k:v for k,v in manifest.items() if k in folderpaths and (k.endswith(('.html','.zip')) or k.startswith('research/data/') or k in ('SOURCES.md','research/SPEC.md','research/docs/DUST.md','research/analysis/SOL-1000.ods'))}
out={'scope':'Archive-only, offline. No program inside the archive executed. No claim on media, web availability, a real browser or live spacecraft.','inputs':links,'manifestEntriesChecked':len(folderpaths),'warnings':[]}
def issue(key,detail):out['warnings'].append(dict(code=key,detail=detail))
M=json.loads(re.search('const M=(.*);',text(a/'index.html'))[1]);C={q['k']:q for q in M['claims']}
RP=embed('赤昼-研究与反证.html');DP=embed('赤昼-决策实验台.html');AP=embed('赤昼-补给推演.html')
one=text(a/'赤昼-一页查证.html')
L=M['links'];assert L['root']=='research/' and len(C)==13
for f in L['files']:assert (a/f['h']).stat().st_size==f['b']>0,f['h']
assert L['pages'][1:] == ['赤昼-决策实验台.html','赤昼-研究与反证.html','赤昼-补给推演.html']
zips=ExitStack()
def readzip(name):return zips.enter_context(zipfile.ZipFile(a/('red-day-'+name+'.zip')))
src,lab,food,start,it=(readzip(k) for k in ['source','lab','food','start','interactive'])
def sroot(name):return src.read(root+name)
def ztext(z,k):return z.read(k).decode('utf-8-sig')
out['sourceSnapshot']=src.comment.decode('ascii')
srcdiff=[];subcount=0
for p in sorted(R.rglob('*')):
    if not p.is_file():continue
    subcount+=1
    key=str(p.relative_to(R).as_posix())
    if root+key not in src.namelist() or H(sroot(key))!=digest(p):srcdiff.append(key)
    assert H(start.read('SOL1000/research/'+key))==digest(p)
for p in L['pages']:
    assert H(it.read(p))==H(start.read('SOL1000/'+p))==H(sroot('demo/'+p))==digest(a/p),p
assert H(it.read('SOL-1000.ods'))==digest(R/'analysis/SOL-1000.ods')
if srcdiff:
    assert set(srcdiff)<={'progress.md','evidence/release/source.json'},srcdiff
    original=json.loads(sroot('evidence/release/source.json'))['sourceSha256']
    subset=json.loads(text(R/'evidence/release/source.json'))['sourceSha256']
    assert all(original[k]==v for k,v in subset.items())
    assert sroot('progress.md').startswith((R/'progress.md').read_bytes())
    for current,saved in [('progress.md','progress.txt'),('SCORE.md','score.txt'),('evidence/release/source.json','source.json')]:
        assert (R/current).read_bytes()==sroot('post/guide/snapshot/'+saved)
    assert 'snapshot' in sroot('post/guide/README.md').decode()
    out['snapshot']=dict(differentFromLiveSource=srcdiff,exactFrozenCopy=True,source='post/guide/README.md L39',earlierList=len(subset),sourceList=len(original),commonInputsIdentical=True)
out['researchMirrors']={'filesComparedToZip':subcount,'sameInStart':subcount,'sameHTMLinBothExtraZips':4}
for f,v in RP['files'].items():
    assert H(v.encode())==RP['fileHashes'][f]
    if f in ['crew.csv','events.csv','modules.csv','ledger.csv']:assert v.encode()==(R/'data'/f).read_bytes()
for path,h in RP['fingerprints'].items():
    if H(sroot(path))!=h:
        assert path=='docs/DUST.md'
        issue('reportDigest',dict(file=path,published=h,archive=digest(R/path),source=H(sroot(path))))
for path,b in DP['raw'].items():
    assert H(b.encode())==DP['hashes'][path]
    if path=='verify-decision.py':assert sroot('analysis/decision/'+path)==b.encode()
    elif path!='说明.md':assert sroot(path)==b.encode()
assert DP['guideHash']==digest(R/'analysis/scenario-lab.py')==H(lab.read('analysis/scenario-lab.py'))
for tag,m in [('spec','SPEC.md'),('state','data/state.json'),('ledger','data/ledger.csv')]:
    assert AP['source'][tag]==H(sroot(m))
for tag,m in [('matrix','arrival-matrix.csv'),('bands','arrival-bands.csv'),('proof','arrival-proof.json')]:
    assert AP['source'][tag]==H(food.read(m))
assert food.read('arrival-margin.md')==(R/'analysis/arrival-margin.md').read_bytes()
if lab.read('analysis/LAB-GUIDE.md')!=(R/'analysis/LAB-GUIDE.md').read_bytes():
    v=ztext(lab,'analysis/LAB-GUIDE.md').splitlines()
    w=lines(R/'analysis/LAB-GUIDE.md')
    changed=[i for i,(t,p) in enumerate(itertools.zip_longest(v,w),1) if t!=p]
    lost=[k for k in re.findall(r'\]\((samples/[^)]+)\)','\n'.join(v)) if 'analysis/'+k not in lab.namelist()]
    issue('smallLabGuide',dict(lines=changed,missingRelativeLinks=lost,correctFolder='examples/',substituteAvailable=all(x.replace('samples/','examples/') in lab.namelist() for x in lost)))
for name in lab.namelist():
    if name.startswith('examples/'):assert lab.read(name)==sroot(name.replace('examples/','analysis/samples/'))
# Compare all citations independently, including physical lines and the copied public excerpts.
refs={}
for name in ('SOURCES.md','docs/DUST.md'):
    for no,line in enumerate(lines(R/name),1):
        m=re.match(r'^\| ([SW]\d\d) · (.+?) \| (.+?) \| (.+?) \|\s*$',line)
        if m:key=m[1];raw='\n'.join(m.groups()[1:])
        elif m:=re.match(r'^- (A\d\d)(?:｜| · )(.+)',line):key,raw=m.groups()
        elif m:=re.match(r'^\*\*(D\d)　(.+?)。\*\* (.+)$',line):key,title,raw=m.groups()
        else:continue
        urls=re.findall(r'\[([^\]]+)\]\((https?://[^\s)]+)\)',raw)
        assert key not in refs
        for label,url in urls:raw=raw.replace('['+label+']('+url+')',label)
        refs[key]=dict(file=name,line=no,urls=urls,note=raw.replace('**','').replace(chr(96),''))
assert len(refs)==len(RP['sources'])==51
for item in RP['sources']:
    title=item['id'];r=refs[title]
    assert r['note']==item['note'] and [list(q)for q in r['urls']]==item['links'],title
    if title.startswith('D'):assert item['title'] in lines(R/r['file'])[r['line']-1]
trials={'food':('E16=0&sol=958',872,'food','S17'),'water':('W=91.012&sol=1000',798,'water','S18'),'power':('E13=645&sol=644',636,'energy','S12'),'last':('E18=0&sol=1000',1000,'food','S17')}
for k,(anchor,n,loop,ref) in trials.items():
    assert [C[k]['trial'],C[k]['sol'],C[k]['loop']]==[anchor,n,loop]
    assert tuple(C[k]['ref']) in refs[ref]['urls']
proofCount=0;oneCount=0
for k,c in C.items():
    p=R/c['proof']
    assert digest(p)==c['head'] and M['clock'][c['f']]==c['sol']
    if c['ref']:assert any(tuple(c['ref']) in b['urls']for b in refs.values())
    for n,t in c['evidence']:
        assert lines(p)[n-1]==t
        proofCount+=1
    part=re.search('<article id="'+k+'"[^>]*>(.*?)</article>',one,re.S)[1]
    assert 'index.html#cue='+k in part and 'research/'+c['proof'] in part and c['head'] in part
    shown=[[int(n),html.unescape(t)] for n,t in re.findall('<p><b>L([0-9]+)</b>　(.*?)</p>',part,re.S)]
    assert shown==c['evidence'],(k,shown,c['evidence'])
    oneCount+=len(shown)
pins=sorted(set(re.findall(r'/blob/([0-9a-f]{40})/',one)))
assert len(pins)==1 and pins[0][:7] in sroot('post/guide/README.md').decode()
out['onePageReference']=dict(sourceZip=out['sourceSnapshot'],onlinePins=pins,offlineLinesMatch=oneCount,versionRule='post/guide/README.md L53')
localLinks=0
for name in {q['proof'] for q in C.values()}|{'evidence/milestones/1000/last-batch.md'}:
    for target in re.findall(r'\]\(([^)]+)\)',text(R/name)):
        if not target.startswith(('https://','http://','#')):
            assert ((R/name).parent/target.split('#')[0]).exists(),(name,target)
            localLinks+=1
out['localEvidenceLinks']=localLinks
br=R/'evidence/milestones/1000/brief.md'
if '[逐日曲线](cargo.csv)' in text(br):
    issue('batchLabel','brief.md L19 links to 10 batch rows, not daily curves. Daily E16 omissions: red-day-lab.zip/examples/cargo-E16-0.tsv.')
for s in ['氧、水和粮以 kg 计，电以 kWh 计','日末 = 日初 + 到货 + 生产 + 回收 − 实供 − 损失 − 溢出','产能、预置船队和补给时刻均含设计假设']:
    assert s in text(a/'index.html')
for expected in ['20N + 1.5G','0.62 × 88775.244/86400','40 × 88775.244/3600','设计假设','E16|872','+16 人、+6100 kg']:
    assert expected in text(R/'SPEC.md')
assert '第 958 日' in C['food']['title'] and '475.708 kg' in C['food']['finding']
assert '756.424 kWh' in C['power']['title']
assert '净水缺 2.2848 kg' in C['water']['finding'] and '5.7248 kg' in C['water']['finding']
assert '净补水 2.2848 kg' in text(a/'赤昼-决策实验台.html')
assert '25.42 kg' in text(a/'赤昼-决策实验台.html')
if '91.012% 时缺水 2.2848 kg' in one:issue('waterLabel','Single-page shorthand omits net qualifier for 2.2848 kg. Gross demand unserved is 2720/107 kg.')
out['citations']=dict(sourceCards=len(refs),urls=sum(len(q['urls'])for q in refs.values()),cuts=len(C),indexLines=proofCount,onePageLines=oneCount,docs={k:[v['file'],v['line']]for k,v in refs.items()})
print('sources matched',proofCount,oneCount,len(refs),file=sys.stderr)
# Reconstruct the engineering schedule directly from the four archived CSVs. The
# energy and water trials never read their own expected answer as an input.
ledger,mods,crew,events=[table(text(R/'data'/(k+'.csv')))for k in ('ledger','modules','crew','events')]
assert list(map(len,(ledger,mods,crew,events)))==[1000,62,128,18]
Msol={m['id']:int(m['sol']) for m in mods}
supply={e['id']:(int(e['start']),int(e['food']),int(e['people']))for e in events if e['kind']=='supply'}
assert len(supply)==10 and supply['E16']==(872,6100,16) and supply['E18']==(967,3000,16)
con=F('88775.244')/86400;sf=F('.62')*con;so=F('.83')*con
uop=24*con;unitCore=40*uop*F('.86');unitPV=200*F('.22')*F('2.6')
we=DP['waterScale'];en=DP['energyScale'];fo=int(DP['foodScale']);ap=int(AP['unit'])
assert (we,en,fo,ap)==(100000,165000000,8800000000000,44000000000000)
book=[None];D=[None]
def balance(opening,add,make,recovered,need,capacity=None):
    available=opening+add+make+recovered
    supplied=min(need,available);absent=need-supplied
    assert available>=0
    spill=0 if capacity is None else max(0,available-supplied-capacity)
    return fields([opening,add,make,recovered,need,supplied,0,spill,available-supplied-spill,absent,capacity])
def waterbound(d,opening,rate):
    resident=20*d['n'];plants=d['plants']
    net=resident*(1-rate)+plants
    ice=min(d['mine'],net+d['watercap']-opening)
    assert 0<=ice<=d['mine']
    possible=opening+ice
    assert possible>=plants
    residentUsed=min(resident,(possible-plants)/(1-rate))
    gap=max(0,net-possible)
    w=balance(opening,0,ice,residentUsed*rate,resident+plants,d['watercap'])
    assert w['shortfall']==resident-residentUsed and w['shortfall']*(1-rate)==gap
    return w,gap
def powerbound(d,opening,prod,restored=637):
    offline=3 if 631<=d['nSol']<restored else 0
    return balance(opening,0,(d['p']-offline)*d['unit'],0,d['fixed']+F('2.2')*prod,1200*(1+d['p']))
maxerr=[0,None]
prev=dict(oxygen=180,water=450,food=650,energy=1200)
for n,row in enumerate(ledger,1):
    active=[k for k,v in Msol.items() if v<=n]
    ncrew=sum(int(c['sol'])<=n for c in crew)
    live=[e for e in events if int(e['start'])<=n<=int(e['end'])]
    off=[k for e in live if e['kind']=='fault'for k in parse_list(e['targets'])]
    incoming=sum(int(e['food']) for e in live)
    assert parse_list(row['active'])==active and parse_list(row['offline'])==off
    assert parse_list(row['arrivals'])==[c['id'] for c in crew if int(c['sol'])==n]
    assert parse_list(row['eventIds'])==[e['id'] for e in live]
    assert len(parse_list(row['arrivals']))==(4 if n==1 else sum(int(e['people']) for e in live))
    assert set(off)&{'P04','P05','P06'}==({'P04','P05','P06'} if 631<=n<=636 else set())
    d=F(0)
    for e in live:
        if e['kind']=='storm':
            s,p,t=map(int,(e['start'],e['peak'],e['end']))
            d=F(e['peakDust'])*min(F(n-s+1,p-s+1),F(t-n+1,t-p+1))
    close(d,row['dust'])
    ni,no,np,ng,nh=[counts(active,j)for j in 'IOPGH']
    mi=ni-counts(off,'I');mo=no-counts(off,'O')
    ripe=sum(m.startswith('G') and n>=s+35 for m,s in Msol.items())
    assert list(map(int,[row['sol'],row['population'],row['moduleCount'],row['mature'],row['beds']]))==[n,ncrew,len(active),ripe,4+12*nh]
    oxyneed=ncrew*so;ocap=260+180*no
    oxygen=balance(prev['oxygen'],0,min(mo*uop,ocap-prev['oxygen']+oxyneed),0,oxyneed,ocap)
    foodq=balance(prev['food'],incoming,ripe*2*sf*(1-F('.45')*d),0,ncrew*sf)
    fixed=(33+13*d)*ncrew+6*len(active)+120*ng+12*oxygen['produced']
    day=dict(n=ncrew,nSol=n,plants=F(3,2)*ng,mine=32*mi,watercap=800+400*ni,p=np,unit=unitCore+unitPV*(1-d),fixed=fixed)
    D.append(day)
    water,net=waterbound(day,prev['water'],F('.93'))
    energy=powerbound(day,prev['energy'],water['produced'])
    b=dict(zip(LOOPS,[oxygen,water,foodq,energy]))
    for loop in LOOPS:
        assert b[loop]['shortfall']==0
        for key in KEY:
            val=b[loop][key];field=loop+'_'+key
            err=delta(val,row[field])
            if err>maxerr[0]:maxerr=[err,[n,field]]
            assert err<1e-8,(n,field,err)
    assert M['days'][n-1][:4]==[ncrew,4+12*nh,len(active),ripe]
    for key,val in zip(LOOPS,M['days'][n-1][4:]):close(b[key]['close'],val)
    assert DP['rows'][n-1]==[ncrew,ng,800+400*ni,mi,np,exact(fixed,en),exact(day['unit'],en),str(exact(foodq['produced'],fo)),str(exact(foodq['demand'],fo)),incoming,'|'.join(j for j in off if j[0]!='P'),no,mo],n
    assert int(AP['baselineTicks'][n])==exact(foodq['close'],ap)
    assert int(AP['harvestTicks'][n-1])==exact(foodq['produced'],ap)
    assert int(AP['demandTicks'][n-1])==exact(foodq['demand'],ap)
    book.append(b);prev={k:v['close'] for k,v in b.items()}
assert int(AP['baselineTicks'][0])==650*ap
for k,q in C.items():
    assert len(q['values'])==11
    for key,vals in zip(KEY,q['values']):
        assert len(vals)==4
        for loop,v in zip(LOOPS,vals):assert delta(book[q['sol']][loop][key],v)<1e-8
out['baseline']={'exactModelVsLedgerFields':44000,'maxAbsError':maxerr[0],'field':maxerr[1],'dayStocks':4000,'dialogCells':572,'foodConversionKgPerPersonSol':dec(sf),'rawSolLengthSeconds':dec(con*86400),'finalStock':{k:dec(v) for k,v in prev.items()}}
# The ODS cached output is checked without executing external software.
ods=zipfile.ZipFile(R/'analysis/SOL-1000.ods').read('content.xml').decode()
sheet={'氧气':'oxygen','供电':'energy','用水':'water','干粮':'food'}
sheetsSeen=set();sworst=0
for tab in re.finditer(r'<table:table table:name="([^"]+)"(.*?)</table:table>',ods,re.S):
    if tab[1] not in sheet:continue
    sheetsSeen.add(tab[1])
    rows=re.findall(r'<table:table-row\b[^>]*>(.*?)</table:table-row>',tab[2],re.S)
    assert len(rows)==1005
    for day,s in enumerate(rows[5:],1):
        vals=re.findall(r'<text:p>([^<>]*)</text:p>',s)
        assert len(vals)>=12 and int(vals[0])==day and s.count('table:formula=')>=11
        for key,x in zip(KEY,vals[1:12]):
            e=delta(book[day][sheet[tab[1]]][key],x)
            sworst=max(sworst,e);assert e<1e-8
assert sheetsSeen==set(sheet)
out['ods']={'cachedFieldsCompared':44000,'sheetsChecked':sorted(sheetsSeen),'formulaCount':ods.count('table:formula='),'maxAbsError':sworst,'liveRecalculation':False}
print('ledger and ODS',maxerr,sworst,file=sys.stderr)
# Food. Work at exact scale from the reconstructed production and demand, never
# from a rounded closing stock. In the physical recurrence, missed portions stay missed.
inventory=[650*fo]+[exact(b['food']['close'],fo)for b in book[1:]]
shipment=[0]+[exact(b['food']['delivered'],fo)for b in book[1:]]
foodnet=[0]+[exact(b['food']['produced']-b['food']['demand'],fo)for b in book[1:]]
missed,okall={},[]
whole=table(RP['files']['whole-batches.csv']);assert len(whole)==1024
masks=set()
for line in whole:
    labels=() if line['removedIds']=='none' else tuple(line['removedIds'].split('|'))
    mask=sum(1<<list(supply).index(q)for q in labels);assert mask<1024 and mask not in masks
    masks.add(mask)
    removed={supply[k][0]:supply[k][1]*fo for k in labels}
    left=650*fo;cum=rawGap=num=gone=0;first=None;keep=[]
    for n in sols():
        skip=removed.get(n,0);gone+=skip
        potential=left+shipment[n]-skip+foodnet[n]
        gap=max(0,-potential);left=potential+gap;cum+=gap
        if gap:
            num+=1
            if first is None:first=n
        signed=inventory[n]-gone
        rawGap=max(rawGap,-signed)
        assert (cum,left)==(rawGap,signed+rawGap)
        if labels==('E16',) and (n in (871,872,957,967,1000) or gap):
            keep.append(dict(sol=n,actualCloseKg=dec(F(left,fo)),signedCloseKg=dec(F(signed,fo)),unservedKg=dec(F(gap,fo)),cumulativeKg=dec(F(cum,fo))))
    expected=[len(labels),gone//fo,first or 0,num,cum,left,signed,fo]
    assert expected==[int(line[k] or 0)for k in 'batchCount removedKg firstMissSol unservedDays unservedTicks actualClosingTicks signedClosingTicks ticksPerKg'.split()]
    if not first:okall.append(list(labels))
    if labels==('E16',):missed=keep
assert okall==[[],['E18']]
assert [q['sol'] for q in missed if q['unservedKg']!='0']==list(range(958,967))
# For fixed shipment mass the first impossible day equals the earliest day on
# which the baseline stock fails to absorb the missing portion. Generate each
# complete integer row once; delaying past the first failure fixes it forever.
daysTbl=table(ztext(food,'arrival-days.csv'))
summaryTbl=table(ztext(food,'arrival-summary.csv'))
with food.open('arrival-matrix.csv') as stream:
    mat=io.TextIOWrapper(stream,encoding='utf-8-sig',newline='')
    head=mat.readline().rstrip('\r\n').split(',')
    assert head[5:]==['kg_'+str(i) for i in range(6101)]
    Q=valid=good=0;decisions={}
    for key,(scheduled,total,people) in supply.items():
        minsol=min(sols(scheduled),key=lambda t:inventory[t])
        req=max(0,total*fo-inventory[minsol]);minimum=F(req,fo)
        wholekg=math.ceil(minimum)
        steps=[];prevShort=0;firsts=[]
        for n in sols(scheduled):
            uns=max(0,total*fo-inventory[n])
            if uns>prevShort:
                steps.append([str(exact(F(uns,fo),ap)),n])
                firsts.extend([str(n)]*(math.ceil(F(uns,fo))-len(firsts)))
                prevShort=uns
        firsts+=['0']*(total+1-len(firsts))
        noship=int(firsts[0]) or None;latest=noship or 1000
        assert len(firsts)==total+1
        q=next(x for x in AP['cases'] if x['id']==key)
        assert [q[k] for k in ['start','people','nominal','last','censored','whole','minimumAt','steps']]==[scheduled,people,total,latest,noship is None,wholekg,minsol if req else None,steps]
        assert F(int(q['requiredTicks']),ap)==minimum
        decision=DP['batches'][key]
        assert [decision[k] for k in ['sol','nominal','count','floor','zeroFirst','binding']]==[scheduled,total,people,wholekg,noship,minsol]
        assert F(decision['exact'])==minimum
        su=next(t for t in summaryTbl if t['batch']==key)
        assert F(su['minimumKgExact'])==minimum and int(su['minimumWholeKg'])==wholekg
        cargo=next(v for v in table(RP['files']['cargo.csv'])if v['id']==key)
        assert F(json.loads(cargo['exact'])['minimumRequiredKg'])==minimum
        assert int(cargo['latestVerifiedArrivalSol'])==latest
        before=','.join(firsts)+','*(6100-total)
        after=','.join([str(noship)]*(total+1))+','*(6100-total)
        previousMissing=0
        for t in sols(scheduled):
            item=daysTbl[Q];Q+=1
            expected=','.join(map(str,[key,scheduled,t,t-scheduled,total]))+','+(before if t<=latest else after)
            assert mat.readline().rstrip('\r\n')==expected,(key,t)
            valid+=total+1
            goodToday=total-wholekg+1 if t<=latest else 0;good+=goodToday
            assert (item['batch'],int(item['deliverySol']),int(item['fullySuppliedGridCount']))==(key,t,goodToday)
            assert int(item['missedBeforeArrivalTicks'])==previousMissing
            close(item['closingAtOriginalKg'],F(inventory[1000]+previousMissing,fo))
            previousMissing=max(previousMissing,total*fo-inventory[t])
        decisions[key]=dict(sol=scheduled,nominalKg=total,firstMissIfNone=noship,latestThrough1000=latest,rightCensored=noship is None,minimumKg=dec(minimum),integerKg=wholekg,binding=minsol if req else None)
    assert not mat.readline()
assert [Q,valid,good]==[AP['rows'],AP['valid'],AP['safe']]==[4776,13333526,1962071]
target=F(decisions['E16']['minimumKg'])
assert target==F('475.707609051475')
def cargotest(mass,delivery,which='E16'):
    n0,total,_=supply[which]
    b=650;g=0;first=None
    for n in sols():
        available=b+F(shipment[n]+foodnet[n],fo)-(total if n==n0 else 0)+(mass if n==delivery else 0)
        gap=max(0,-available)
        if gap and first is None:first=n
        g+=gap;b=available+gap
    return [first,dec(g),dec(b)]
for volume,when,failure in [(target,872,None),(target-F(1,fo),872,966),(475,872,966),(476,872,None),(6100,958,None),(6100,959,958)]:
    assert cargotest(volume,when)[0]==failure
assert cargotest(0,967,'E18')[0] is None
out['food']={'sol872ArrivingPeopleKept':16,'allOrNoneTested':len(whole),'allOrNonePass':okall,'independentCumulativeChecks':len(whole)*1000,'dailyWithoutE16':missed,'massAtE16':decisions['E16'],'massAtE18':decisions['E18'],'delayMatrixRows':Q,'integerCases':valid,'fullSupplyCases':good,'adjacentColumns':['firstMiss','unservedKg','actualClosureKg'],'adjacent':{'E16@475':cargotest(475,872),'E16@476':cargotest(476,872),'E16@958Full':cargotest(6100,958),'E16@959Full':cargotest(6100,959),'E18@0':cargotest(0,967,'E18')}}
print('food',decisions['E16'],good,file=sys.stderr)
# Water. Express full-supply storage constraints in half kg. The first
# interval opens on the actual 450 kg. Others open at most at the previous
# day's installed cap. Check all windows, not just the entire horizon.
rprefix=[0];sprefix=[0];cap2=[900]
for d in D[1:]:
    rprefix.append(rprefix[-1]+40*d['n'])
    sprefix.append(sprefix[-1]+exact(d['mine']-d['plants'],2));cap2.append(2*d['watercap'])
nint=0;bestNum=0;bestDen=1;winStart=winEnd=1;constr=0
bounds=table(RP['files']['water-bounds.csv']);assert len(bounds)==1000
for n in sols():
    for j in range(n):
        nint+=1;den=rprefix[n]-rprefix[j];num=den-(sprefix[n]-sprefix[j]+cap2[j])
        if num*bestDen>den*bestNum:
            bestNum,bestDen,winStart,winEnd,constr=num,den,j+1,n,1
        elif num*bestDen==den*bestNum:constr+=1
    rate=F(bestNum,bestDen)
    b=bounds[n-1];assert int(b['sol'])==n and F(b['criticalFraction'])==rate,(n,b['criticalFraction'],rate)
    if rate>0:assert (int(b['bindingStart']),int(b['bindingEnd']))==(winStart,winEnd)
assert nint==500500 and rate==F(182243,200240) and (winStart,winEnd,constr)==(573,1000,1)
assert DP['water']['exact']==str(rate)==RP['interval']['exactRate']
assert [DP['water'][k]for k in ('start','end','intervals','residentGross','netSupply')]==[winStart,winEnd,nint,bestDen//2,(bestDen-bestNum)//2]
opening=cap2[winStart-1]//2
mining=sum(d['mine'] for d in D[winStart:])
plants=sum(d['plants'] for d in D[winStart:])
assert opening+mining-plants==71988
def watercheck(test):
    w,e=450,1200;first=None;cum=net=0;count=0
    for d in D[1:]:
        acc,t=waterbound(d,w,test)
        flow=powerbound(d,e,acc['produced'])
        assert not flow['shortfall']
        if t:
            count+=1
            if first is None:first=d['nSol']
        cum+=acc['shortfall'];net+=t
        w=acc['close'];e=flow['close']
    return dict(rate=str(test),first=first,missDays=count,closingKg=dec(w),grossGapKg=dec(cum),grossFraction=str(cum),netGapKg=dec(net),energyFull=True)
dry={'atLimit':watercheck(rate),'onePartPerMillionLower':watercheck(rate-F(1,10**6)),'91.012%':watercheck(F('0.91012')),'91.013%':watercheck(F('0.91013')),'90%':watercheck(F('0.9'))}
assert [v['first']for v in dry.values()]==[None,1000,1000,None,498]
assert dry['91.012%']['grossFraction']=='2720/107' and dry['91.012%']['netGapKg']=='2.2848'
assert dry['91.013%']['closingKg']=='5.7248'
assert dry['90%']['missDays']==444 and dry['90%']['grossGapKg']=='106535'
out['water']={'continuousWindows':nint,'bindingUnique':[winStart,winEnd],'openingLimitKg':opening,'iceAtCapacityKg':mining,'greenhouseNetKg':dec(plants),'netAvailableKg':(bestDen-bestNum)//2,'residentGrossKg':bestDen//2,'exactRate':str(rate),'requiredPercent':dec(100*rate),'replay':dry}
# Power. Distinguish the return day from the last disconnected sol. No
# post-failure claims. Stop at the first unmet daily load.
passes=[];fails=[];critical=[]
for restored in range(632,1001):
    stock=book[630]['energy']['close']
    for n in sols(631):
        p=powerbound(D[n],stock,book[n]['water']['produced'],restored)
        if restored in (644,645) and n in (641,642,643,644):
            critical.append(dict(restored=restored,sol=n,**{k:dec(p[k])for k in ['open','produced','demand','shortfall','close']}))
        if p['shortfall']:
            assert n==644 and p['shortfall']==F('756.4238968') and p['open']==F('69.6235244')
            fails.append(restored);break
        stock=p['close']
    else:passes.append(restored)
assert passes==list(range(632,645)) and fails==list(range(645,1001))
assert [DP['power'][k]for k in ('first','last','tested','latest','passCount','failCount')]==[632,1000,369,644,13,356]
out['power']={'unit':'kWh per balance day','restoresTested':len(passes)+len(fails),'firstAndLastFull':[min(passes),max(passes)],'failCount':len(fails),'criticalRows':critical}
# Independently compare all rows of the 8 packaged trials and the ten
# reference presets of the decision desk.
examples=table(ztext(lab,'examples/index.tsv'),'\t')
assert len(examples)==8 and len(DP['baseProbe'])==10
runs=[];checked=0
for reference in DP['baseProbe']:
    kind=reference['kind'];value=reference['value']
    loop,unit=('energy','kWh') if kind=='E13' else ('water','kg') if kind=='W' else ('food','kg')
    marker=('restore-'+str(value) if kind=='E13' else 'water-'+dec(F(value,1000)) if kind=='W' else 'cargo-'+kind+'-'+str(value))+'.tsv'
    use=next((q for q in examples if q['逐日文件']==marker),None)
    if use:
        rows=table(ztext(lab,'examples/'+marker),'\t')
        assert len(rows)==int(use['统计截止日']) and use['库存单位']==unit
    closeFood=650;w=450;el=1200;cum=net=0;first=None
    for n in sols():
        data=D[n]
        tw,ngap=waterbound(data,w,F(value,100000) if kind=='W' else F(93,100))
        te=powerbound(data,el,tw['produced'],value if kind=='E13' else 637)
        f=book[n]['food']
        delivered=value if kind in supply and n==supply[kind][0]else f['delivered']
        tf=balance(closeFood,delivered,f['produced'],0,f['demand'])
        closeFood,w,el=tf['close'],tw['close'],te['close']
        t={'energy':te,'water':tw,'food':tf}[loop]
        if t['shortfall'] and first is None:first=n
        cum+=t['shortfall'];net+=ngap
        if use:
            row=rows[n-1];assert int(row['Sol'])==n and row['单位']==unit
            for k,nm in zip(KEY,['实验日初','实验到货','实验生产','实验回收','实验需求','实验实供','实验损耗','实验弃置','实验日末','当日毛欠供']):
                close(t[k],row[nm])
            for name,amt in [('原日末',book[n][loop]['close']),('累计毛欠供',cum),('净补水缺口_kg',ngap),('累计净补水缺口_kg',net),('实验发电_kWh',te['produced']),('实验用电需求_kWh',te['demand']),('实验日末储电_kWh',el)]:
                close(amt,row[name])
            checked+=1
        if te['shortfall']:break
    assert n==reference['through'] and first==reference['first'] and reference['daysPassed']==(first-1 if first else 1000)
    for k,amt in [('close',t['close']),('gap',cum),('net',net)]:close(reference[k],amt)
    if use:
        assert len(rows)==n and int(use['首次欠供日']or 0)==(first or 0)
        assert use['条件判断']==('FAIL'if first else 'PASS')
        close(use['累计毛缺口'],cum)
        assert abs(float(use['累计净补水缺口_kg']or 0)-float(net))<1e-8
    runs.append(dict(kind=kind,value=value,units=unit,checkedTSV=marker if use else None,through=n,first=first,unserved=dec(cum),net=dec(net),close=dec(t['close'])))
assert checked==7644
out['samples']={'rows':checked,'overlapFieldsPerRow':17,'cases':runs}
print('water, power, examples:',str(rate),len(passes),checked,file=sys.stderr)
zips.close()
out['status']='NUMERIC_PASS_WITH_VERSION_NOTES' if out['warnings']else 'PASS'
print(json.dumps(out,ensure_ascii=False,indent=2))
