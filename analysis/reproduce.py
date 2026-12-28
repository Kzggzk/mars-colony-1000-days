#!/usr/bin/env python3
"""Rebuild the sealed research products from their source inputs with no downloads.

From the project root:
    python3 -B analysis/reproduce.py --out /path/to/results
    python3 -B analysis/reproduce.py --check --out /path/to/results
    python3 -B analysis/reproduce.py --repair --out /path/to/results

Use --check without --out for a clean transient run. See REBUILD.md for scope.
"""
import argparse
import csv
import errno
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from contextlib import contextmanager
from fractions import Fraction as Q
from pathlib import Path

SELF = Path(__file__).resolve()
SCHEMA = 'sol1000-rebuild-v1'
TARGET = Path('evidence/milestones/1000')
PREFIX = Path('evidence/milestones/0900')
ODS = 'analysis/SOL-1000.ods'
READER = '赤昼-研究与反证.html'
LAB = '赤昼-补给推演.html'
ARCHIVE = '赤昼-干粮到货边界.zip'
MANIFEST = 'research-manifest.json'
SOURCE = [
    'SPEC.md', 'SOURCES.md', 'docs/DUST.md', 'package.json',
    *['data/'+name for name in ['state.json','modules.csv','ledger.csv','crew.csv','events.csv']],
    *['analysis/'+name+'.py' for name in [
        'build','verify','ods','model','intervals','summary','frontier','oxygen','cargo','coverage',
        'power','weather','crops','report','report-test','arrival-margin','arrival-lab']],
    'analysis/report-template.html','analysis/arrival-lab.html',
    *['engine/'+name+'.js' for name in ['index','calendar','water-boundary','format']],
    *['ui/'+name+'.js' for name in ['margin','grid-study','crops','delivery','stores','cargo-case']],
    'film/timeline.js','tools/frontier-compare.mjs',
    *['tests/'+name+'.test.mjs' for name in ['engine','grid-study','crops','delivery','stores','cargo-case']],
]
STUDY_INPUTS = tuple(SOURCE)
EXPECTED = dict(state='f444f61c50e3c664854eb6d0f98726dcc5186f02476b596f363f4862e1cf7330',
                spec='8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67')


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def near(x, y, why):
    require(math.isfinite(float(x)) and abs(float(x)-float(y)) < 1e-7, why)


def read(path):
    return json.loads(Path(path).read_bytes())


def save(path, data):
    Path(path).write_bytes((json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def inventory(root):
    return {f.relative_to(root).as_posix():digest(f) for f in sorted(root.rglob('*'))
            if f.is_file() and f!=root/MANIFEST}


def clean_source(root, dst):
    """Copy an explicit source allowlist only. Never import a previous result."""
    values = {}
    for name in STUDY_INPUTS:
        source = root/name
        require(source.is_file() and not source.is_symlink(), 'Missing or linked source '+name)
        copy = dst/name
        copy.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,copy)
        values[name] = digest(copy)
    require(values['data/state.json']==EXPECTED['state'] and values['SPEC.md']==EXPECTED['spec'],
            'Not the sealed 1,000-sol dataset or specification')
    require(not (dst/'evidence').exists() and not (dst/ODS).exists(), 'Scratch is not clean')
    return values


def command(*args, emit=None, extra=None, quiet=False):
    argv = [str(x) for x in args]
    p = subprocess.run(argv,env={**os.environ,**(extra or {})},capture_output=True,timeout=1200)
    if p.returncode:
        message = (p.stderr or p.stdout).decode('utf8','replace')[-1700:]
        raise RuntimeError(' '.join(argv[:2])+' failed\n'+message)
    if emit:
        Path(emit).write_bytes(p.stdout)
    return p.stdout


def py(name,*args,**kwargs):
    return command(sys.executable,'-B','analysis/'+name+'.py',*args,**kwargs)


def node(source,*args):
    return command('node','--input-type=module','-e',source,*args)


@contextmanager
def inside(path):
    prior = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(prior)


def step(name):
    print('  '+name,file=sys.stderr,flush=True)


PREPARE = r"""
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {simulate} from './engine/index.js';
import {artifacts} from './engine/format.js';
const n=+process.argv[1],where=process.argv[2];
assert.ok([500,900,1000].includes(n));
const frozen=JSON.parse(readFileSync('data/state.json'));
const current=simulate(n);
assert.equal(frozen.days.length,1000);
assert.deepStrictEqual(current.days,frozen.days.slice(0,n));
for(const [key,bytes] of Object.entries(artifacts(current))){
  const file='data/'+key;
  const source=readFileSync(file,'utf8');
  if(n===1000)assert.equal(source,bytes);
  else{
    if(key.endsWith('.csv'))assert.ok(source.startsWith(bytes));
    writeFileSync(file,bytes);
  }
}
for(let i=n-9;i<=n;i++)assert.deepStrictEqual(simulate(i).days.at(-1),frozen.days[i-1]);
if(n!==500)writeFileSync(where+'/variant.json',artifacts(simulate(n,.90))['state.json']);
"""


def checkpoint(n):
    """Rebuild a numerical checkpoint, never the original release timestamp."""
    p = TARGET if n==1000 else PREFIX
    p.mkdir(parents=True)
    node(PREPARE,n,p)
    v = p/'variant.json'
    if n==1000:
        step('清空缓存复算 13 张工作表，检查 8 组参数与篡改副本')
        py('build')
        py('verify','--calc','--edges','--workdir',p,emit=p/'sheet-check.json')
    step(str(n)+' 日的独立日账、分数下界、39 档与反例复算')
    py('summary','--output',p/'research.json')
    py('intervals','--through',n,'--variant',v,'--research',p/'research.json','--out',p)
    py('weather','--through',n,'--output',p/'weather.json')
    py('frontier','--through',n,'--out',p)
    py('power','--through',n,'--variant',v,'--output',p/'power.json')
    py('crops','--through',n,'--variant',v,'--check-js','--output',p/'crops.json')
    py('coverage','--through',n,'--out',p)
    if n==1000:
        py('cargo','--through',n,'--out',p)
        command('node','tools/frontier-compare.mjs',p/'frontier.json',emit=p/'frontier-check.json')
    step(str(n)+' 日双回收率逐前缀与接驳面板交叉核验')
    node(GRID_REPLAY,n)
    delivery_evidence(n)


def make_zip(path):
    names=['arrival-margin.md','arrival-summary.csv','arrival-days.csv','arrival-bands.csv',
           'arrival-matrix.csv','arrival-proof.json']
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            info=zipfile.ZipInfo(name,date_time=(2026,12,28,0,0,0))
            archive.writestr(info,(Path('arrival')/name).read_bytes(),zipfile.ZIP_DEFLATED,compresslevel=8)
    with zipfile.ZipFile(path) as archive:
        require(archive.namelist()==names and archive.testzip() is None,'ZIP structure')
        for name in names:
            require(archive.read(name)==(Path('arrival')/name).read_bytes(),'ZIP readback '+name)


def verify_results():
    """Recompute constraints from the ledger. Never import the prior outputs."""
    days = read('data/state.json')['days']
    trial = read(TARGET/'variant.json')['days']
    require(len(days)==len(trial)==1000, 'Wrong observation period')
    baseline = read(TARGET/'research.json')
    wd = read(TARGET/'frontier.json')['rows']
    prior = None
    for n,d in enumerate(days,1):
        require(d['sol']==n and d['feasible'] and not any(d['cumulativeShortfall'].values()), 'Day order or supply')
        for k,v in d['ledger'].items():
            if prior:
                near(v['open'],prior['ledger'][k]['close'],'Carry at '+str(n))
            near(v['close'],v['open']+v['delivered']+v['produced']+v['recycled']-
                 v['used']-v['loss']-v['spill'],'Balance '+k)
            require(v['close']>=0 and v['shortfall']==0 and v['used']==v['demand'],'Missing demand')
        prior=d
    oxygenSpill={d['sol']:d['ledger']['oxygen']['spill'] for d in days if d['ledger']['oxygen']['spill']}
    require(len(oxygenSpill)==80 and min(oxygenSpill)==573 and
            all(v==2**-43 for v in oxygenSpill.values()), 'Unexpected stored oxygen spill')
    stock = {k:v['close'] for k,v in prior['ledger'].items()}
    for k,v in {'water':3600,'food':6371.702773748525,'oxygen':1520,'energy':13200}.items():
        near(stock[k],v,'Terminal '+k)
    require((prior['population'],prior['beds'],prior['moduleCount'])==(128,148,62),'Occupancy')
    require(sum(d['population'] for d in days)==58312,'Person-sols')
    short = [d for d in trial if d['ledger']['water']['shortfall']>0]
    require(short[0]['sol']==498,'First water deficit')
    gross = math.fsum(d['ledger']['water']['shortfall'] for d in short)
    near(gross,106535,'Gross shortage')
    require(len(wd)==1000 and all(r['provedForAllResources'] for r in wd),'Missing daily bound')
    # Independent exact comparison of all interval inequalities, in half kg.
    # Use installed I units and current outages, not stored threshold columns.
    for d in days:
        online=set(d['active'])-set(d['offline'])
        d['_mined2']=64*sum(v.startswith('I') for v in online)
        d['_farming2']=3*sum(v.startswith('G') for v in online)
    best_a,best_b,window = 0,1,None
    checked = 0
    for i in range(len(days)):
        prev = days[i-1] if i else None
        supply = 2*(800+400*sum(v.startswith('I') for v in prev['active'])) if prev else 900
        people = 0
        for j in range(i,len(days)):
            d=days[j]
            people+=40*d['population']
            supply+=d['_mined2']-d['_farming2']
            missing = people-supply
            if missing*best_b>best_a*people:
                best_a,best_b,window=missing,people,[i+1,j+1]
            checked+=1
    fraction=Q(best_a,best_b)
    require(str(fraction)==wd[-1]['criticalFraction']=='182243/200240' and window==[573,1000],
            'Independent limiting interval')
    f = wd[-1]
    near(f['gridBelow']['netGapKg'],2.2848,'91.012 percent')
    near(f['gridAtOrAbove']['waterKg'],5.7248,'91.013 percent')
    require(f['gridBelow']['firstWaterShortSol']==1000 and f['gridAtOrAbove']['fullySupplied'],
            'Neighbouring rates')
    near(days[935]['ledger']['energy']['spill'],110.2207208,'Peak-day energy margin')
    near(sum(d['ledger']['energy']['demand']-d['ledger']['energy']['produced'] for d in days[630:636]),
         4297.2445272,'E13 battery use')
    require(next(d['sol'] for d in days[871:] if d['ledger']['food']['close']<6100)==958,
            'Food logistics counterexample')
    near(6100-min(d['ledger']['food']['close'] for d in days[871:]),475.707609051475,'Missed meals')
    near(baseline['foodDependency']['maximumExternalShareOfUse'],.9751011731689385,'Chronological attribution')
    require(read(TARGET/'last-batch.json')['fullySuppliedSubsets']==[[],['E18']],'Cargo omission subsets')
    lab=read('arrival/arrival-proof.json')
    require(lab['passed'] and lab['matrix']['validCells']==13333526 and lab['matrix']['fullySupplied']==1962071,
            'Arrival matrix census')
    for name,digest0 in lab['outputs'].items():
        require(digest(Path('arrival')/name)==digest0,'Arrival output '+name)
    book=read(TARGET/'sheet-check.json')
    require(book['tabs']==13 and book['workbookSha256']==digest(ODS),'Workbook')
    cases=book['recalculated']['variants']
    require(len(cases)==8 and cases['baseline']['formulas']==112288 and cases['baseline']['maxAbsError']<=1e-5,
            'Calc cache-free replay')
    require(cases['tamperedReference']=={'anomalousDays':1,'firstSol':'异常'},'Injected reference')
    require(read(TARGET/'frontier-check.json')['engineTrials']==1694 and
            not read(TARGET/'anomalies.json')['unexplainedAnomalies'],'Engine cross-check')
    return dict(sols=1000,terminal=stock,resourcesFullyServed=True,personSols=58312,
        oxygenStudyThrough=500,oxygenSpill=dict(count=len(oxygenSpill),first=min(oxygenSpill),kgEach=2**-43),
        waterLowerBound=str(fraction),bindingWindow=window,intervals=checked,
        comparison90FirstMissingSol=short[0]['sol'],comparison90GrossShortKg=gross,
        comparison90NetShortKg=gross/10,fullSupplyCargoSubsets=2,arrival=lab['matrix'],
        independentSheetCases=len(cases),formulas=cases['baseline']['formulas'],
        calcMaxError=cases['baseline']['maxAbsError'],tamperedReference=cases['tamperedReference'])


# Companion evidence is produced from the just-built day files. These checks
# reconstruct the same numerical observations without invoking a release gate.
def delivery_evidence(n):
    import csv,json,hashlib,subprocess
    from fractions import Fraction as F
    from pathlib import Path
    from html.parser import HTMLParser

    p=Path(f'evidence/milestones/{n:04}')
    paths={k:Path(k) for k in ['data/state.json','ui/delivery.js','tests/delivery.test.mjs','engine/index.js',
     'SPEC.md','data/ledger.csv','data/modules.csv','data/crew.csv','data/events.csv']}
    paths['variant.json']=p/'variant.json'
    def sha(k):return hashlib.sha256(paths[k].read_bytes()).hexdigest()
    digests={k:sha(k) for k in paths}
    assert digests['SPEC.md']=='8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
    assert len(json.loads(paths['data/state.json'].read_bytes())['days'])==n
    js="""import {readFileSync} from 'node:fs';
    import {deliveryStudy,deliveryCard} from './ui/delivery.js';
    import assert from 'node:assert/strict';
    const load=p=>JSON.parse(readFileSync(p,'utf8')), state=load('data/state.json'), variant=load(process.argv[1]);
    const report=deliveryStudy(state);
    assert.deepEqual(deliveryStudy(variant),report);
    const output={report,cards:{},prefixes:0,visibleShipments:0,hiddenCards:0};
    for(let day=1;day<=state.days.length;day++){
     const doc={...state,days:state.days.slice(0,day),crew:state.crew.filter(c=>c.sol<=day),
               modules:state.modules.filter(m=>m.sol<=day),events:state.events.filter(e=>e.start<=day)};
     const record=deliveryStudy(doc,day), expected=report.rows.filter(x=>x.sol<=day);
     assert.equal(record.throughSol,day);assert.equal(record.rows.length,expected.length);
     for(const [i,item] of expected.entries()){
      const row=record.rows[i];
      if(item.sol<day)assert.deepEqual(row,item);
      else{
       assert.deepEqual(record.selected,row);
       for(const k of ['base93','comparison90']){
        assert.equal(row[k].next,null);assert.equal(row[k].nextDelta,null);
        assert.deepEqual(row[k],{...item[k],next:null,nextDelta:null});
       }
      }
      output.visibleShipments++;
     }
     const card=deliveryCard(doc,day);
     if(!expected.some(x=>x.sol===day)){
      assert.equal(record.selected,null);assert.equal(card,'');output.hiddenCards++;
     }else{
      assert.equal(card,deliveryCard(state,day));
      output.cards[day]=card;
     }
     output.prefixes++;
    }
    assert.deepEqual(load('data/state.json'),state);assert.deepEqual(load(process.argv[1]),variant);
    process.stdout.write(JSON.stringify(output));
    """
    proof=json.loads(subprocess.check_output(['node','--input-type=module','-e',js,str(p/'variant.json')]))
    report=proof.pop('report')
    assert report['throughSol']==proof['prefixes']==n
    def table(key):return list(csv.DictReader(paths['data/'+key+'.csv'].read_text().splitlines()))
    events,crew,mods,ledger=map(table,['events','crew','modules','ledger'])
    assert len(ledger)==n
    assert len([e for e in events if e['kind']=='supply'])==len(report['rows'])
    assert all(1<=int(m['sol'])<=n for m in mods+crew)
    assert all(1<=int(e['start'])<=n for e in events)
    def near(v,y):
        err=abs(F(str(v))-y)
        assert err<F(1,10**7),(v,y)
        return float(err)
    checked=html_count=delta_count=0
    maxerr=0
    hours=F('88775.244')/3600
    ration=F('.62')*hours/24
    def replay(rate):
        ox,w,b,f=map(F,(180,450,1200,650))
        gap=0; out={}
        for t in range(1,n+1):
            active=[m['id'] for m in mods if int(m['sol'])<=t]
            new=[m['id'] for m in mods if int(m['sol'])==t]
            live=[e for e in events if int(e['start'])<=t<=int(e['end'])]
            off=[k for e in live if e['kind']=='fault' for k in e['targets'].split('|')]
            people=sum(int(a['sol'])<=t for a in crew)
            beds=4+12*sum(i.startswith('H') for i in active)
            cargo=sum(int(e['food']) for e in live if e['kind']=='supply' and int(e['start'])==t)
            d=sum(F(e['peakDust'])*min(F(t-int(e['start'])+1,int(e['peak'])-int(e['start'])+1),
                   F(int(e['end'])-t+1,int(e['end'])-int(e['peak'])+1)) for e in live if e['kind']=='storm')
            live_count=lambda ty:sum(i[0]==ty and i not in off for i in active)
            installed=lambda ty:sum(i[0]==ty for i in active)
            mature=sum(m['type']=='G' and t-int(m['sol'])>=35 and m['id'] not in off for m in mods)
            op=people*F('.83')*hours/24
            o_cap=260+180*installed('O')
            oi=min(live_count('O')*hours,o_cap-ox+op)
            os=ox+oi-op
            own=20*people
            farms=F('1.5')*live_count('G')
            gross=own+farms
            net=own*(1-rate)+farms
            maxmine=32*live_count('I')
            w_cap=800+400*installed('I')
            mined=min(maxmine,net+w_cap-w)
            assert w+mined>=farms
            primary=min(w+mined,net)
            used=(primary-farms)/(1-rate)+farms
            recycled=(used-farms)*rate
            ws=w+mined-primary
            assert 0<=ws<=w_cap
            gap+=gross-used
            g=2*mature*ration*(1-F('.45')*d)
            f+=cargo+g-ration*people
            gen=live_count('P')*(F('34.4')*hours+F('114.4')*(1-d))
            loads=dict(residentsKWh=people*(33+13*d),oxygenKWh=12*oi,waterKWh=F('2.2')*mined,
                       greenhouseKWh=120*live_count('G'),standbyKWh=6*len(active))
            demand=sum(loads.values())
            energy=b+gen-demand
            b=min(1200*(1+installed('P')),energy)
            assert min(os,ws,f,b)>=0
            out[t]=dict(sol=t,population=people,beds=beds,freeBeds=beds-people,modules=len(active),
               commissioned=new,offline=off,mature=mature,dust=d,grossKg=gross,usedKg=used,recycledKg=recycled,
               greenhouseKg=farms,netDemandKg=net,minedKg=mined,capacityKg=maxmine,marginKg=maxmine-net,
               unusedCapacityKg=maxmine-mined,openingKg=w,closingKg=ws,tankKg=w_cap,storageChangeKg=ws-w,
               shortfallKg=gross-used,netShortfallKg=net-primary,cumulativeShortfallKg=gap,fullySupplied=gap==0,
               oxygenKg=oi,oxygenNeedKg=op,oxygenOpenKg=ox,oxygenCloseKg=os,oxygenCapKg=o_cap,
               foodKg=cargo,harvestKg=g,foodDemandKg=ration*people,foodClosingKg=f,**loads,
               demandKWh=demand,generatedKWh=gen,batteryKWh=b,unusedKWh=energy-b,powerShortfallKWh=0)
            ox,w=os,ws
        return out
    exact={'base93':replay(F('.93')),'comparison90':replay(F('.90'))}
    class Card(HTMLParser):
        def __init__(self):
            super().__init__()
            self.fields={}
            self.actions=set()
            self.root=None
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if a.get('id')=='deliveryCard': self.root=(a['data-delivery'],int(a['data-sol']))
            if tag=='button':
                self.actions.update((k,v) for k,v in a.items() if k.startswith('data-'))
            if 'data-field' in a:
                key=(a['data-source'],a['data-field'])
                assert key not in self.fields
                self.fields[key]=(a['data-value'],a['data-change'])
    cards=proof.pop('cards')
    manifest=[]
    for entry in report['rows']:
        t=entry['sol']; event=next(e for e in events if e['id']==entry['id'])
        assert t==int(event['start']) and entry['people']==int(event['people']) and entry['foodKg']==int(event['food'])
        assert entry['arrivals']==[a['id'] for a in crew if int(a['sol'])==t]
        parser=Card(); parser.feed(cards[str(t)]); parser.close()
        assert parser.root==(entry['id'],t)
        assert {('data-loop','water'),('data-loop','energy'),('data-id',entry['pad']),('data-reclaim','90')}<=parser.actions
        assert len(parser.fields)==31
        for (key,field),(v,change) in parser.fields.items():
            a=exact[key][t-1]; b=exact[key][t]
            maxerr=max(maxerr,near(v,b[field]),near(change,b[field]-a[field]))
            html_count+=2
        manifest.append(dict(sol=t,event=entry['id'],htmlSha256=hashlib.sha256(cards[str(t)].encode()).hexdigest(),
                             rawFields=len(parser.fields),actions=len(parser.actions)))
        for case,ref in exact.items():
            series=entry[case]
            for ix,key in [(-1,'before'),(0,'today'),(1,'next')]:
                if t+ix>n:
                    assert series[key] is None
                    continue
                doc=series[key]
                expect=ref[t+ix]
                assert set(doc)==set(expect)
                for field,v in expect.items():
                    if isinstance(v,(list,bool)):assert doc[field]==v
                    else:maxerr=max(maxerr,near(doc[field],v))
                    checked+=1
            for day,delta in [(t,'delta'),(t+1,'nextDelta')]:
                if day>n:
                    assert series[delta] is None
                    continue
                for field,v in series[delta].items():
                    maxerr=max(maxerr,near(v,ref[day][field]-ref[day-1][field]))
                    delta_count+=1
            a,b=ref[t-1],ref[t]
            Δ=lambda key:b[key]-a[key]
            source=dict(peopleKWh=33*Δ('population'),heatingKWh=13*(b['population']*b['dust']-a['population']*a['dust']),
                oxygenUseKWh=12*Δ('oxygenNeedKg'),oxygenDispatchKWh=12*(Δ('oxygenKg')-Δ('oxygenNeedKg')),
                waterNetNeedKWh=F('2.2')*Δ('netDemandKg'),waterStorageKWh=F('2.2')*Δ('storageChangeKg'),
                waterShortfallKWh=-F('2.2')*Δ('netShortfallKg'),standbyKWh=Δ('standbyKWh'),greenhouseKWh=Δ('greenhouseKWh'))
            assert sum(source.values())==Δ('demandKWh')
            for k,v in source.items():
                maxerr=max(maxerr,near(series['sources'][k],v))
                checked+=1
            flags=dict(commissioned=b['commissioned'],equipmentChanged=bool(b['commissioned']) or a['offline']!=b['offline'],
                 matureChanged=a['mature']!=b['mature'],dustChanged=a['dust']!=b['dust'],
                 tankUnfilled=any(min(x['openingKg'],x['closingKg'])<x['tankKg'] for x in [a,b]),
                 oxygenTankUnfilled=any(min(x['oxygenOpenKg'],x['oxygenCloseKg'])<x['oxygenCapKg'] for x in [a,b]),
                 mineAtLimit=b['capacityKg']==b['minedKg'],earlierWaterShortfall=a['cumulativeShortfallKg']>0,
                 waterShortfall=b['shortfallKg']>0,powerShortfall=b['powerShortfallKWh']>0)
            assert flags==series['flags']
            checked+=len(flags)
    if n>=780:
        # Recreate the E15 three-day reference from the two fresh ledgers.
        e15={}
        for label,path in [('base93',paths['data/state.json']),('comparison90',paths['variant.json'])]:
            rows=json.loads(path.read_bytes(),parse_float=F)['days'][778:781]
            assert [d['sol'] for d in rows]==[779,780,781]
            e15[label]={'days':[dict(waterGrossKg=d['ledger']['water']['demand'],
                 waterRecoveredKg=d['ledger']['water']['recycled'],waterOpenKg=d['ledger']['water']['open'],
                 waterCloseKg=d['ledger']['water']['close'],minedKg=d['ledger']['water']['produced'],
                 demandKWh=d['ledger']['energy']['demand']) for d in rows]}
        last=next(e for e in report['rows'] if e['id']=='E15')
        for k in exact:
            item=last[k]
            for j,row in enumerate(('before','today','next')):
                for field,orig in [('waterGrossKg','grossKg'),('waterRecoveredKg','recycledKg'),('waterOpenKg','openingKg'),
                                 ('waterCloseKg','closingKg'),('minedKg','minedKg'),('demandKWh','demandKWh')]:
                    maxerr=max(maxerr,near(item[row][orig],e15[k]['days'][j][field]))
                    checked+=1
    assert all(sha(k)==v for k,v in digests.items())
    proof.update(reconstructedFields=checked,adjacentDifferences=delta_count,htmlValuesAndChanges=html_count,
                 allInputBytesUnchanged=True,maxAbsError=maxerr,shipments=len(report['rows']))
    final=dict(schema='deliveryUI-1',inputSha256=digests,checks=proof,html=manifest,report=report,
               scope='各批均以真实前日开仓递推。日电量差分包含居民、热控、制氧、采水、待机、温室及库存调度变化。仅供相邻日对照。')
    (p/'deliveryUI.json').write_text(json.dumps(final,ensure_ascii=False,indent=2)+'\n')
    assert json.loads((p/'deliveryUI.json').read_bytes())==final
    print(proof)


def storm_evidence():
    from pathlib import Path
    from fractions import Fraction as Q
    import hashlib,json
    p=Path('evidence/milestones/1000')
    def read(j): return json.loads(j.read_bytes(),parse_float=Q)
    def link(j): return hashlib.sha256(j.read_bytes()).hexdigest()
    def near(a,b): assert abs(a-b)<Q(1,10**7),(a,b)
    s=read(Path('data/state.json')); weather=read(p/'weather.json')
    d={x['sol']:x for x in s['days']}
    assert len(d)==1000 and weather['throughSol']==1000
    e=s['events'][-2];assert (e['id'],e['start'],e['peak'],e['end'],e['targets'])==('E17',928,936,945,['P10'])
    H=Q('88775.244')/3600; N=112; D=H/24; R=D*Q('.62'); solar=1144; firm=10*H*Q('34.4')
    ref=weather['events'][-1]['totals']
    days=[]
    for t in range(927,951):
     x=d[t];l=x['ledger'];loads=x['powerLoads']
     assert x['population']==N and x['mature']==11 and not x['offline']
     assert len([m for m in x['active'] if m.startswith('P')])==10
     assert len([m for m in x['active'] if m.startswith('G')])==12
     assert x['commissioned']==(['I07'] if t==941 else [])
     assert x['feasible'] and l['energy']['open']==l['energy']['close']==13200
     a=Q(24,25)*max(0,min(Q(t-927,9),Q(946-t,10)))
     near(a,x['dust']); near(firm,x['basePower']); near(solar*(1-a),x['solar'])
     M=59+int(t>=941); mine=Q('174.8') if t<941 or t>=950 else 224 if t<949 else Q('181.2')
     oxygen=N*Q('.83')*D
     near(mine,l['water']['produced']); near(oxygen,l['oxygen']['produced'])
     assert x['moduleCount']==M and x['waterGreenhouseUsed']==18
     for k,v in dict(residents=N*(33+13*a),standby=M*6,greenhouse=12*120,oxygen=oxygen*12,water=mine*Q('2.2')).items(): near(v,loads[k])
     heat=13*N*a; sun=solar*a; cropLoss=22*R*Q('.45')*a
     base=N*33+M*6+12*120+oxygen*12+mine*Q('2.2')
     bg=6*int(t>=941)+Q('2.2')*(mine-Q('174.8'))
     obs=dict(generatedKWh=firm+solar-sun,demandKWh=base+heat,spillKWh=firm+solar-sun-base-heat,solarKWh=solar-sun,residentLoadKWh=N*33+heat,harvestKg=22*R-cropLoss)
     clear=dict(generatedKWh=firm+solar,demandKWh=base,spillKWh=firm+solar-base,solarKWh=solar,residentLoadKWh=N*33,harvestKg=22*R)
     for k,c in [('generatedKWh','produced'),('demandKWh','demand'),('spillKWh','spill')]:near(obs[k],l['energy'][c])
     near(obs['harvestKg'],l['food']['produced']); near(base-bg,d[927]['ledger']['energy']['demand'])
     assert obs['spillKWh']>0 and clear['spillKWh']>0
     eff=dict(solarReductionKWh=sun,addedThermalDemandKWh=heat,harvestReductionKg=cropLoss,netEnergyMarginReductionKWh=heat+sun,unusedElectricityReductionKWh=heat+sun)
     days.append(dict(sol=t,dust=a,thermalMeanKW=heat/H,miningKg=mine,standbyKWh=6*M,chargingWaterTankKg=mine-Q('174.8'),otherLoadChangeVs927KWh=bg,waterClosingKg=l['water']['close'],observed=obs,withoutDust=clear,effects=eff))
    storm=days[1:19]
    assert len(storm)==18 and storm[0]['sol']==928 and storm[-1]['sol']==945
    peak=min(storm,key=lambda r:r['observed']['spillKWh']);assert peak['sol']==936
    totals={k:{c:sum(r[k][c] for r in storm) for c in peak[k]} for k in ['observed','withoutDust','effects']}
    for k in totals:
     for c,v in totals[k].items(): near(v,ref[k][c])
    bg=sum(r['otherLoadChangeVs927KWh'] for r in storm);assert bg==Q('571.2')
    intensity=sum(r['dust'] for r in storm);assert intensity==Q('9.12')
    naive=totals['observed']['demandKWh']-len(storm)*days[0]['observed']['demandKWh']
    assert naive==bg+totals['effects']['addedThermalDemandKWh']
    near(d[355]['solar'],peak['observed']['solarKWh'])
    peakMinusAfter=peak['observed']['demandKWh']-days[19]['observed']['demandKWh']
    assert peakMinusAfter==Q('1283.52')
    sensitivity=peak['observed']['spillKWh']-Q('114.24')
    assert sensitivity==Q('-4.0192792')
    sources={str(k.name):link(k) for k in [Path('SPEC.md'),Path('data/state.json'),p/'weather.json']}
    res=dict(throughSol=1000,event='E17',sourceSha256=sources,units='电量 kWh、质量 kg。日量按火星日计，平均功率 kW 用 24.65979 h 折算。',scope='逐日固定原有设备、实产水氧、人数及成熟温室，仅移去 d 的三项直接作用。储电满、全额供电且仍有弃电，未代入其他剧情。',physics='d 为剧情强度。10 路基荷共 344 kW，光伏 1144(1−d) kWh/sol。居民额外热控 1456d kWh/sol，11 座成熟室干粮 22×0.637044575×(1−0.45d) kg/sol。',dustIntegralSol=intensity,weightedMeanDust=intensity/18,peak=peak,totals=totals,otherLoadChangeVs927KWh=bg,naiveExcessDemandOver18CopiesOf927KWh=naive,peakMinus946DemandKWh=peakMinusAfter,oneDayExtraLoadAtSameGenerationToExhaustSpillKWh=peak['observed']['spillKWh'],illustrativeMarginMinus114_24KWh=sensitivity,allServedBoth=True,batteryAtCapThroughout=True,comparisonTo355=dict(peakSol=355,units=4,dust=Q('.9'),solarKWh=Q('45.76')),dailyIncludingContext=days)
    (p/'storm-load.json').write_text(json.dumps(res,default=float,ensure_ascii=False,indent=2)+'\n')
    print(peak,naive)


def cargo_evidence():
    from pathlib import Path
    from fractions import Fraction as Q
    import hashlib,json,math,itertools,collections
    p=Path('evidence/milestones/1000')
    def read(j): return json.loads(j.read_bytes(),parse_float=Q)
    def link(j): return hashlib.sha256(j.read_bytes()).hexdigest()
    def near(a,b): assert abs(a-b)<Q(1,10**7),(a,b)
    s=read(Path('data/state.json')); alt=read(p/'variant.json'); cargo=read(p/'cargo.json'); interval=read(p/'interval.json')
    d={x['sol']:x for x in s['days']};v={x['sol']:x for x in alt['days']}
    assert len(d)==len(v)==1000 and cargo['throughSol']==1000
    H=Q('88775.244')/3600; D=H/24; R=D*Q('.62'); O=D*Q('.83')
    events=[x for x in s['events'] if x['kind']=='supply']; assert len(events)==10
    supply={e['start']:e for e in events}
    names=[e['id'] for e in events]
    def shade(t):
     return sum(e['peakDust']*min(Q(t-e['start']+1,e['peak']-e['start']+1),Q(e['end']-t+1,e['end']-e['peak']+1)) for e in s['events'] if e['kind']=='storm' and e['start']<=t<=e['end'])
    close=[Q(650)]; uses=[Q(0)]; imports=[650]; harvests=[Q(0)]
    for t in range(1,1001):
     n=4+sum(e['people'] for e in events if e['start']<=t)
     mature=sum(m['type']=='G' and t-m['sol']>=35 for m in s['modules']);dust=shade(t)
     new=supply.get(t,{}).get('food',0);use=R*n; harvest=2*mature*R*(1-dust*Q('.45'))
     l=d[t]['ledger']['food']
     assert n==d[t]['population'] and mature==d[t]['mature'] and new==l['delivered'] and l['cap'] is None
     near(l['used'],use); near(l['produced'],harvest)
     near(l['open'],close[-1]); close.append(close[-1]+new+harvest-use); near(l['close'],close[-1])
     uses.append(uses[-1]+use);imports.append(imports[-1]+new);harvests.append(harvests[-1]+harvest)
     assert close[-1]>=0 and not l['shortfall'] and not l['loss'] and not l['spill']
    assert imports[-1]==36450
    scale=math.lcm(*(q.denominator for q in close))
    def ticks(q):
     z=q*scale; assert z==int(z); return int(z)
    stock=[ticks(q) for q in close]; step=[0]+[b-a for a,b in zip(stock,stock[1:])]
    def remove(ids):
     off={e['start']:e['food']*scale for e in events if e['id'] in ids}
     first=None; firstAmount=0; cum=0; count=0; deficit=0; end=stock[0]; worst=0; limiting=None
     for t in range(1,1001):
      omitted=off.get(t,0);cum+=omitted; raw=stock[t]-cum
      end+=step[t]-omitted
      if end<0:
       if first is None: first=t;firstAmount=-end
       count+=1;deficit-=end;end=0
      if -raw>worst:worst=-raw;limiting=t
      assert deficit==worst and end==raw+worst
     return dict(removedIds=list(ids),removedKg=Q(cum,scale),firstMissSol=first,firstUnservedKg=Q(firstAmount,scale),daysWithUnservedDemand=count,peakCumulativeUnservedFirstSol=limiting,cumulativeUnservedKg=Q(deficit,scale),signedClosingIfAllDemandWereMetKg=Q(raw,scale),physicalClosingAfterRationingKg=Q(end,scale))
    counts=[]; safe=[];suffix=[];singles=[]; rows=[]
    for size in range(11):
     passed=failed=0; firsts=[]
     for ids in itertools.combinations(names,size):
      rec=remove(ids); rows.append(rec)
      if rec['firstMissSol'] is None: passed+=1;safe.append(list(ids))
      else: failed+=1;firsts.append(rec['firstMissSol'])
      if size==1:singles.append(rec)
      if size and list(ids)==names[-size:]: suffix.append(rec)
     counts.append(dict(omittedBatchCount=size,combinations=passed+failed,fullySupplied=passed,anyMiss=failed,earliestFirstMissSol=min(firsts,default=None),latestFirstMissSol=max(firsts,default=None)))
    assert len(rows)==1024 and safe==[[],['E18']]
    for row,c in zip(singles,cargo['rows']):
     assert row['removedIds']==[c['id']] and row['firstMissSol']==c['firstShortfallIfOmittedSol'] and row['daysWithUnservedDemand']==c['shortfallDaysIfOmitted']
     for k,cname in [('firstUnservedKg','firstShortfallIfOmittedKg'),('cumulativeUnservedKg','totalUnservedIfOmittedKg'),('physicalClosingAfterRationingKg','closingIfOmittedKg')]:near(row[k],c[cname] or 0)
    checks=[]
    for t in [966,967,968,987,988,1000]:
     x=d[t];lx=x['ledger'];lv=v[t]['ledger'];n=112 if t==966 else 128; m=61 if t<988 else 62
     assert x['population']==n and x['moduleCount']==m and x['mature']==12
     assert x['commissioned']==(['H12'] if t==988 else []) and x['eventIds']==(['E18'] if t==967 else [])
     gross=n*20; recycle=gross*Q('.93');mine=gross-recycle+18
     demand=33*n+6*m+1440+12*n*O+Q('2.2')*mine
     for a,b in [(gross+18,lx['water']['demand']),(mine,lx['water']['produced']),(recycle,lx['water']['recycled']),(O*n,lx['oxygen']['produced']),(demand,lx['energy']['demand']),(gross-2060,lv['water']['shortfall']),(224,lv['water']['produced']),(1854,lv['water']['recycled'])]:near(a,b)
     checks.append(dict(sol=t,people=n,modules=m,beds=x['beds'],deliveredKg=lx['food']['delivered'],foodOpeningKg=close[t-1],foodClosingKg=close[t],foodUseKg=n*R,harvestKg=24*R,oxygenKg=n*O,residentGrossWaterKg=gross,recycledKg=recycle,miningKg=mine,totalDemandKWh=demand,trial90GrossMissingKg=gross-2060,trial90NetMissingKg=Q(gross-2060,10)))
    ids=[x for x in s['crew'] if x['event']=='E18']
    assert ids==[dict(id='C'+str(i),home='H10' if i<=124 else 'H11',sol=967,event='E18') for i in range(113,129)]
    delta=dict(oxygenKg=16*O,residentGrossWaterKg=320,recycledKg=Q('297.6'),miningKg=Q('22.4'),foodUseKg=16*R,occupantKWh=16*33,oxygenKWh=16*O*12,miningKWh=Q('22.4')*Q('2.2'))
    delta['totalDemandKWh']=sum(delta[x] for x in ['occupantKWh','oxygenKWh','miningKWh'])
    for k in set(delta)&set(checks[0]):assert checks[1][k]-checks[0][k]==delta[k]
    for t in range(967,1001):
     assert close[t]==close[966]+3000-(t-966)*104*R
     near(d[t]['ledger']['energy']['demand']-d[966]['ledger']['energy']['demand'],delta['totalDemandKWh']+6*(t>=988))
    assert sum(s['days'][t-1]['ledger']['food']['delivered'] for t in range(967,1001))==3000
    local=max(x-y for x,y in zip(uses,imports));ext=max(x-y for x,y in zip(uses,harvests))
    assert local==Q('924.925267') and uses[966]-imports[966]==local
    near(1-local/uses[-1],interval['food']['maximumExternalShareOfUse']);near(ext/uses[-1],interval['food']['minimumExternalShareOfUse'])
    sources={str(k.name):link(k) for k in [Path('SPEC.md'),Path('data/state.json'),p/'variant.json',p/'cargo.json',p/'interval.json']}
    out=dict(throughSol=1000,sourceSha256=sources,event=events[-1],manifest=ids,readings=checks,incrementPerSol=delta,sol967to1000=dict(inclusiveCount=34,additionalCrewExposurePersonSols=544,incrementFor16Residents={k:34*v for k,v in delta.items()},separateH12StandbyKWh=13*6,demandAllKg=34*128*R,productionAllKg=34*24*R,netUsedAllKg=34*104*R,changeInFoodStoresKg=3000-34*104*R),method='仅逐笔删除干粮。原有人员、设施、天气、实收及需求均不变。允许当天入库先于进餐，仓容无限，无损。累计未供等于各日前缀中被撤粮量超出原日末库存的最大正差。与逐日先吃现有、欠供不递延的实仓复算逐日相等。缺粮后只做算术记账。',exactTickKg='1/'+str(scale),checks=dict(subsets=len(rows),daysPerSubset=1000,comparedPrefixAndPhysicalCount=len(rows)*1000,singlesMatchingIndependentCargo=10),omissionCounts=counts,fullySuppliedSubsets=safe,minimumOmittedSuffixCausingAnyMiss=next(r for r in suffix if r['firstMissSol']),minimumSingleOmissionNearEnd=singles[-2],trailingOmissions=suffix,singleOmissions=singles,chronology=dict(forcedLocalConsumptionKg=local,firstBindingSol=966,grossUsedThrough966Kg=uses[966],initialPlusDeliveredThrough966Kg=imports[966],minExternalKg=ext,maxExternalKg=uses[-1]-local,minExternalShare=ext/uses[-1],maxExternalShare=1-local/uses[-1]))
    (p/'last-batch.json').write_text(json.dumps(out,default=float,ensure_ascii=False,indent=2)+'\n')
    re=read(p/'last-batch.json')
    print(json.dumps({k:re[k] for k in ['incrementPerSol','sol967to1000']},default=float))
    print(json.dumps(re['trailingOmissions'][:3],default=float))


def reconcile():
    import csv, json, hashlib, subprocess
    from pathlib import Path
    from fractions import Fraction as F
    from analysis import intervals as iv, power
    n=1000
    here=Path(f'evidence/milestones/{n:04}')
    read=lambda k: json.loads((here/(k+'.json')).read_bytes())
    sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    prefix,replay,sheet,i,fr,research,weather,p,cargo,grid,variant=map(read,['prefix-reconstructed','replay','sheet-check','interval','frontier','research','weather','power','cargo','grid-study','variant'])
    previous=prefix['from']
    old=here.parent/f'{previous:04}'
    loadOld=lambda name: json.loads((old/(name+'.json')).read_bytes())
    src={k:Path(k).read_bytes() for k in ('SPEC.md','data/state.json','data/ledger.csv','data/modules.csv','data/events.csv','data/crew.csv')}
    src['variant.json']=(here/'variant.json').read_bytes()
    s=json.loads(src['data/state.json'])
    assert n==len(s['days'])==len(variant['days'])==replay['through']==sheet['through']==i['through']==fr['summary']['allResourceBoundsProved']
    assert prefix['newSha256']==sha('data/state.json')==replay['currentSha256']==sheet['sourceSha256']==research['source']['sha256']
    assert sha(here/'variant.json')==replay['currentVariantSha256']
    assert sha('analysis/SOL-1000.ods')==sheet['workbookSha256']
    for report in (i,fr,weather,p,cargo,grid):
        for file,h in (report.get('inputSha256') or report['sourceSha256']).items():
            path=Path(file) if '/' in file or file=='SPEC.md' else here/file
            assert sha(path)==h,file
    for file,expected in [('daily.csv',i['dailySha256']),('frontier.csv',fr['csvSha256']),('cargo.csv',cargo['csvSha256'])]:
        assert sha(here/file)==expected
    assert sheet['tabs']==13
    tests=sheet['recalculated']['variants']
    assert set(tests)=={'baseline','equal','zero','one','blank','invalid','missingBase','tamperedReference'}
    assert tests['tamperedReference']==dict(anomalousDays=1,firstSol='异常')
    assert tests['baseline']['maxAbsError']<=1e-5 and tests['baseline']['formulas']==sheet['saved']['formulas']
    assert loadOld('variant')['days']==variant['days'][:previous]
    assert loadOld('frontier')['rows']==fr['rows'][:previous]
    assert (here/'frontier.csv').read_bytes().startswith((old/'frontier.csv').read_bytes())
    assert weather['events'][:len(loadOld('weather')['events'])]==loadOld('weather')['events']
    daily=lambda folder: list(csv.DictReader((folder/'daily.csv').read_text().splitlines()))
    d0,d1=daily(old),daily(here)
    assert len(d0)==previous and len(d1)==n
    common=[k for k in d0[0] if 'Critical_' not in k]
    assert len(common)==48
    for a,b in zip(d0,d1):
        for k in common: assert a[k]==b[k],(a['sol'],k,a[k],b[k])
    for j,(r,c) in enumerate(zip(fr['rows'],d1)):
        assert j+1==r['sol']==int(c['sol']) and r['provedForAllResources'] and r['critical']['fullySupplied']
        assert F(c['criticalFraction'])==F(r['criticalFraction'])
        for label,st in [('base93',s),('comparison90',variant)]:
            d=st['days'][j]
            assert d['feasible']==r[label]['fullySupplied']
            for field,k in [('oxygenKg','oxygen'),('waterKg','water'),('foodKg','food'),('batteryKWh','energy')]:
                assert abs(r[label][field]-d['ledger'][k]['close'])<=1e-7
            assert abs(r[label]['grossGapKg']-d['cumulativeShortfall']['water'])<=1e-7
    assert fr['rows'][-1]['criticalFraction']==i['primaryWaterBound']['exactRate']
    crops=read('crops')
    assert crops['throughSol']==n and crops['inputSha256']['data/state.json']==sha('data/state.json')
    for filename,h in crops['inputSha256'].items():
        assert h==sha(here/filename if filename=='variant.json' else Path(filename))
    oldc=loadOld('crops')
    for label,v in crops['scenarios'].items():
        assert v['daily'][:previous]==oldc['scenarios'][label]['daily']
        assert v['verification']['javascript']['daysChecked']==n
        assert v['verification']['javascript']['maxAbsError']<=1e-7
    previousGrid=loadOld('grid-study')
    alternative=0
    for label,file in [('base93','data/state.json'),('comparison90','variant.json')]:
        chk=grid['checks'][label]
        assert chk['verifiedPrefixes']==n and chk['inputUnchanged'] and chk['maximumDifference']==0
        traj=grid['scenarios'][label]['daily']
        for d1a,d0a in zip(traj,previousGrid['scenarios'][label]['daily']):
            for k in ['sol','online','openingKWh','generatedKWh','demandKWh','closingKWh','netDrawKWh','capKWh','spillKWh']:
                assert d1a[k]==d0a[k]
        days,unit,_=power.reconstruct(json.loads(src[file],parse_float=F))
        def run(start,take=0,black=0):
            stock=days[start]['open']
            for j in range(start,n):
                z=days[j]
                generated=0 if j<start+black else z['generated']-(take*z['unit'] if j==start else 0)
                stock=min(z['cap'],stock+generated-z['load'])
                if stock<0: return False
            return True
        for j,r in enumerate(traj):
            a=r['extraUnitsOffWithoutLaterShortfall']
            assert run(j,take=a)
            alternative+=1
            if a<r['online']:
                assert not run(j,take=a+1)
                alternative+=1
            b=r['fullBlackoutVerifiedSols']
            assert run(j,black=b)
            alternative+=1
            if j+b<n:
                assert not run(j,black=b+1)
                alternative+=1
            else: assert r['fullBlackoutCensored'] and r['maxFullBlackoutSols'] is None
        assert p['scenarios'][label]['storage']['intervalsChecked']==n*(n+1)//2
    boundary=read('frontier-check')
    assert boundary['result']=='PASS' and boundary['exactBounds']==n and boundary['through']==n and boundary['maxError']<=1e-7
    cases=[
    (power,916,'ledger.energy.cap',12000,'energy_cap'),
    (power,936,'powerLoads.residents',3696,'powerLoads_residents'),
    (power,941,'powerLoads.water',384.56,'powerLoads_water'),
    (power,955,'powerLoads.oxygen',1146.1870392,'powerLoads_oxygen'),
    (iv,958,'mature',12,'mature mismatch'),
    (iv,967,'ledger.food.delivered',0,'food.delivered'),
    (iv,968,'ledger.food.delivered',3000,'food.delivered'),
    (iv,988,'beds',136,'beds mismatch'),
    (iv,967,'ledger.water.shortfall',180,'water.shortfall','variant.json')]
    neg=[]
    for mod,t,path,value,expect,*filename in cases:
        file=filename[0] if filename else 'data/state.json'
        fake=json.loads(src[file])
        node=fake['days'][t-1]; parts=path.split('.')
        for key in parts[:-1]: node=node[key]
        assert node[parts[-1]]!=value
        node[parts[-1]]=value
        try: mod.analyse({**src,file:json.dumps(fake).encode()},n)
        except ValueError as exc:
            assert expect in str(exc),str(exc)
            neg.append(dict(file=file,sol=t,path=path,rejected=str(exc)))
        else: raise ValueError('Missed negative control '+path)
    for k,v in src.items(): assert (here/k if k=='variant.json' else Path(k)).read_bytes()==v
    last=s['days'][-1]
    assert all(d['feasible'] for d in s['days'])
    prefixReport=dict(fromSol=previous,identicalDailyRows=previous,identicalDailyFields=len(common),weatherEventsUnchanged=False,earlierWeatherUnchanged=True,newWeatherEvents=["E17"],oldVariantUnchanged=True,frontierJsonRowsIdentical=previous,frontierCsvPrefixBytesIdentical=True,exactReplays=replay['exactPrefixes'],priorStepsChecked=len(replay['earlierReceipts']))
    base=dict(fullySupplied=last['feasible'],terminalStocks={k:v['close'] for k,v in last['ledger'].items()},residents=last['population'],beds=last['beds'],modules=last['moduleCount'],events=len(s['events']))
    snaps=[]
    for t in [900,904,916,924,927,928,935,936,937,940,941,945,946,948,949,950,955,956,957,958,959,966,967,968,988,1000]:
        d=s['days'][t-1]; l=d['ledger']; lv=variant['days'][t-1]['ledger']
        snaps.append(dict(sol=t,events=d['eventIds'],offline=d['offline'],commissioned=d['commissioned'],arrivals=d['arrivals'],people=d['population'],beds=d['beds'],count=d['moduleCount'],mature=d['mature'],foodKg=l['food']['close'],foodDeliveryKg=l['food']['delivered'],waterExtractionKg=l['water']['produced'],oxygenKg=l['oxygen']['close'],batteryKWh=l['energy']['close'],generationKWh=l['energy']['produced'],demandKWh=l['energy']['demand'],variantBatteryKWh=lv['energy']['close'],trial90WaterShortfallKg=lv['water']['shortfall']))
    alt=fr['rows'][-1]['comparison90']
    trial=dict(fullySupplied=alt['fullySupplied'],firstEmptySol=next(d['sol'] for d in variant['days'] if d['ledger']['water']['close']==0),firstShortfallSol=alt['firstWaterShortSol'],lastObservedSol=n,grossShortfallKg=alt['grossGapKg'],netMakeupShortfallKg=alt['netGapKg'],interpretation='90% 回收试验第 901–923 日居民日毛缺水 485 kg。G12 使第 924–940 日毛缺升至 500 kg。I07 第 941 日投入后降为 180 kg，E18 再使第 967–1,000 日毛缺升至 500 kg，净缺 50 kg。')
    controls=dict(gridTrials=boundary['engineTrials'],distinctPrefixes=n,adjacentBinary64Trials=3*sum(F(r['criticalFraction'])>0 for r in fr['rows']),maximumGridError=boundary['maxError'])
    energy=dict(allIntervalsPerScenario=n*(n+1)//2,base93=p['scenarios']['base93']['storage'],comparison90=p['scenarios']['comparison90']['storage'],alternativeDurationAndOverlayChecks=alternative,sourceSha256=sha(here/'power.json'),independentScriptSha256=sha('analysis/power.py'))
    result=dict(through=n,sourceSha256=sha('data/state.json'),unexplainedAnomalies=[],prefix=prefixReport,baseline=base,events=[e for e in s['events'] if e['start']>previous],snapshots=snaps,variant90=trial,exactlyCritical=i['primaryWaterBound'],boundaryChecks=controls,energy=energy,research=i['researchVerification'],cargo=cargo['summary'],formulaCount=sheet['saved']['formulas'],tamperedWorksheet=tests['tamperedReference'],unitNote='氧、水、粮以 kg 计，电量以 kWh 计。用电池补足的发电缺口不计欠供。居民毛用水未供量和净补水未供量分列。',negativeControlsInMemory=neg,sourceUnchanged=True)
    result['crops']={label:dict(exactPrefix=previous,**data['verification']) for label,data in crops['scenarios'].items()}
    delivery=read('deliveryUI')
    for filename,h in delivery['inputSha256'].items():
        assert h==sha(here/filename if filename=='variant.json' else Path(filename))
    assert delivery['checks']['prefixes']==n and delivery['checks']['maxAbsError']<1e-7
    priorDelivery=loadOld('deliveryUI')
    assert priorDelivery['report']['rows']==delivery['report']['rows'][:len(priorDelivery['report']['rows'])]
    assert all(x['sol']<=n for x in delivery['report']['rows'])
    result['deliveryUI']={**delivery['checks'],'earlierRowsIdentical':len(priorDelivery['report']['rows'])}
    coverage=read('coverage')
    assert weather['events'][-1]['id']=='E17'
    assert coverage['shipments'][:len(loadOld('coverage')['shipments'])]==loadOld('coverage')['shipments']
    for via in ['minimumExternalShareOfUse','maximumExternalShareOfUse']:
        assert abs(research['foodDependency'][via]-i['food'][via])<1e-14
    assert research['foodDependency']['minimumLocalBindingSol']==966
    result['externalFoodUse']={'chronologyChecked':True,'boundsFromExactAllocation':i['food'],'independentPrefixCheck':research['foodDependency']}
    result['coverage']=dict(earlierShipmentsIdentical=len(loadOld('coverage')['shipments']),**coverage['checks'])
    out=here/'anomalies.json'
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    assert read('anomalies')==result
    print(n,controls,alternative,len(neg),len(common),len(list(here.iterdir())))


GRID_REPLAY = r"""import {simulate} from './engine/index.js';
import {artifacts} from './engine/format.js';
import {gridStudy} from './ui/grid-study.js';
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {deepStrictEqual,equal,ok} from 'node:assert/strict';
const n=Number(process.argv[1]), path='evidence/milestones/'+String(n).padStart(4,'0')+'/';
const read=p=>JSON.parse(readFileSync(p));
const sha=b=>createHash('sha256').update(b).digest('hex');
const hashFile=p=>sha(readFileSync(p));
const names={'data/state.json':'data/state.json','variant.json':path+'variant.json','power.json':path+'power.json',
    'ui/grid-study.js':'ui/grid-study.js','tests/grid-study.test.mjs':'tests/grid-study.test.mjs'};
const inputSha256=Object.fromEntries(Object.entries(names).map(([k,p])=>[k,hashFile(p)]));
const reference=read(path+'power.json');
equal(reference.throughSol,n);
for(const k of ['data/state.json','variant.json'])equal(inputSha256[k],reference.inputSha256[k]);
const evidence={schema:'grid-study-crosscheck-1',throughSol:n,inputSha256,
  method:'直接读取两份已封存日账。用整数能量单位核算，逐字段与独立有理数程序的输出作严格等值比较。供电分析不调用实际引擎。',
  meaning:'durationLimits 替换原故障，daily 的全停试验叠加在原故障上。lastSafeSol 仅指该路径下最后一个可验证停机日，delayCensored 为真时无法给出上限。',
  checks:{},scenarios:{}};
const report={through:n,exactPrefixes:{},earlierReceipts:[]};
for(const [r,label,file] of [[.93,'base93','data/state.json'],[.9,'comparison90',path+'variant.json']]){
 const state=read(file), raw=JSON.stringify(state);
 equal(state.days.length,n);
 const grid=gridStudy(state);
 let tested=0,prefixes=0,records=0;
 function compare(x,y){
  if(y!==null&&typeof y==='object'){
   if(Array.isArray(y))equal(x.length,y.length);
   for(const k of Object.keys(y))compare(x[k],y[k]);
  }else{equal(x,y);tested++}
 }
 for(const k of ['daily','storage','faults','allResourcesSupplied','recovery'])compare(grid[k],reference.scenarios[label][k]);
 for(let i=1;i<=n;i++){
  const earlier={...state,days:state.days.slice(0,i)};
  for(const key of ['crew','events','modules'])earlier[key]=state[key].filter(rec=>(rec.sol??rec.start)<=i);
  const run=simulate(i,r);
  deepStrictEqual(run,earlier);
  records+=i;
  const partial=gridStudy(earlier);
  equal(partial.throughSol,i);equal(partial.daily.length,i);
  for(const k of ['sol','online','openingKWh','generatedKWh','demandKWh','closingKWh','netDrawKWh','capKWh','spillKWh'])
      equal(partial.daily.at(-1)[k],grid.daily[i-1][k]);
  equal(partial.faults.length,i<631?0:1);
  for(const outage of partial.faults){
    ok(outage.through<=i);
    for(const k of ['minimumSol','restoredSol','firstFullSol','firstReturnToPriorStockSol'])
      ok(outage[k]===null || outage[k]<=i);
    for(const trial of outage.durationLimits){
       ok(trial.lastSafeSol===null || trial.lastSafeSol<=i);
       ok(trial.firstFailureOneSolLonger===null || trial.firstFailureOneSolLonger.firstShortfallSol<=i);
       if(trial.delayCensored){equal(trial.maxDurationSols,null);equal(trial.firstFailureOneSolLonger,null);}
    }
  }
  prefixes++;
 }
 equal(JSON.stringify(state),raw);deepStrictEqual(gridStudy(state),grid);
 evidence.checks[label]={sharedFieldsExactlyEqual:tested,maximumDifference:0,verifiedPrefixes:prefixes,inputUnchanged:true};
 evidence.scenarios[label]=grid;
 report.exactPrefixes[r]={prefixCount:n,comparedRecords:records};
 equal(artifacts(simulate(n,r))['state.json'],readFileSync(file,'utf8'));
}
// The stages below are fresh numeric replays, without historic timestamps.
const sequence=[100,200,250,300,400,500,600,700,750,800,900,1000].filter(t=>t<=n);
const base=read('data/state.json');
for(let z=1;z<sequence.length;z++){
 const prior=sequence[z-1], now=sequence[z];
 const old=artifacts(simulate(prior)), current=artifacts(simulate(now));
 const expected={...base,days:base.days.slice(0,prior)};
 for(const key of ['events','crew','modules'])expected[key]=base[key].filter(v=>(v.start??v.sol)<=prior);
 deepStrictEqual(simulate(prior),expected);
 const hashes={};
 for(const [key,s] of Object.entries(old)) if(key.endsWith('.csv')){
   ok(current[key].startsWith(s)); ok(readFileSync('data/'+key,'utf8').startsWith(s));
   hashes[key]={bytes:Buffer.byteLength(s),sha256:sha(s)};
 }
 equal(Object.keys(hashes).length,4);
 const receipts={from:prior,through:now,hash:sha(old['state.json']),identicalCsvPrefixes:4};
 report.earlierReceipts.push(receipts);
 if(now===n)writeFileSync(path+'prefix-reconstructed.json',JSON.stringify({
    purpose:'Reconstructed numerical prefix only. No historical timestamp or signoff.',
    from:prior,through:now,oldSha256:receipts.hash,prefixRegeneratedSha256:receipts.hash,
    newSha256:sha(current['state.json']),reparsedPrefixIdentical:true,unchangedCsvPrefixes:hashes},null,2)+'\n');
}
report.currentSha256=hashFile('data/state.json');report.currentVariantSha256=hashFile(path+'variant.json');
for(const [key,s] of Object.entries(artifacts(simulate(n))))equal(s,readFileSync('data/'+key,'utf8'));
for(const [k,p] of Object.entries(names))equal(hashFile(p),inputSha256[k]);
for (const [name,data] of [['grid-study.json',evidence],['replay.json',report]]){
 writeFileSync(path+name,JSON.stringify(data,null,2)+'\n');deepStrictEqual(read(path+name),data);
}
console.log(evidence.checks,report.exactPrefixes,report.earlierReceipts.length)"""


def network_gate():
    """Use a process-local OS network restriction where one is available."""
    if sys.platform=='darwin' and shutil.which('sandbox-exec'):
        cmd=[shutil.which('sandbox-exec'),'-p',
             '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))(deny network-inbound (local ip "*:*"))']
        label='macOS sandbox-exec, deny inbound/outbound IP'
    elif sys.platform.startswith('linux') and shutil.which('unshare'):
        cmd=[shutil.which('unshare'),'--user','--map-root-user','--net','--']
        label='Linux private user/network namespace'
    else:
        return [],'external isolation needed'
    probe='import socket; s=socket.socket();print(s.connect_ex(("127.0.0.1",9)))'
    result=subprocess.run([*cmd,sys.executable,'-B','-c',probe],capture_output=True,timeout=20)
    try:
        code=int(result.stdout)
    except ValueError:
        code=None
    if result.returncode or code not in {errno.EPERM,errno.EACCES,errno.ENETUNREACH,errno.ENETDOWN}:
        return [],'OS network isolation unavailable'
    return cmd,label


def notebook_checks():
    reference={
        'GRID_STUDY_REFERENCE':'power.json','GRID_STUDY_VARIANT':'variant.json',
        'CROP_REFERENCE':'crops.json','CROP_VARIANT':'variant.json',
        'DELIVERY_REFERENCE':'deliveryUI.json','COVERAGE_REFERENCE':'coverage.json',
        'CARGO_CASE_REFERENCE':'last-batch.json','CARGO_CASE_VARIANT':'variant.json'}
    test_files=[k for k in SOURCE if k.startswith('tests/')]
    log=command('node','--test','--test-reporter=tap',*test_files,
                extra={k:str((TARGET/name).resolve()) for k,name in reference.items()})
    import re
    lines=log.decode('utf8')
    values={k:int(v) for k,v in re.findall(r'^# (tests|pass|fail|skipped|todo|cancelled) (\d+)',lines,re.M)}
    require(values['tests']>=64 and values['tests']==values['pass'] and
            all(values[k]==0 for k in ('fail','skipped','todo','cancelled')),'Unexpected test result')
    return values


def worker():
    root=Path.cwd()
    require((root/'.rebuild-session').read_text()=='clean-temp-only' and
            SELF.parent==root/'analysis','Internal command must run inside an isolated scratch copy')
    sys.path.insert(0,str(root))
    require(not (root/'evidence').exists() and not (root/ODS).exists(),'Old results found')
    saved={name:digest(name) for name in SOURCE}
    # oxygen.py explicitly forbids any nonzero spill. Its audited scope is
    # 500 Sols. At Sol 573 a stored 1.14e-13 kg spill first breaks this
    # precondition. Do not round or remove it to extend the historic study.
    step('重建 500 日制氧专题，保留其原验收范围')
    early=root/'early'
    clean_source(root,early)
    label=Path('evidence/milestones/0500')
    with inside(early):
        label.mkdir(parents=True)
        node(PREPARE,500,label)
        py('oxygen','--through',500,'--output',label/'oxygen.json')
    step('重建 900 日对照前缀，不读取以往验收件')
    old=root/'prior'
    clean_source(root,old)
    with inside(old):
        checkpoint(900)
    checkpoint(1000)
    shutil.move(str(old/PREFIX),str(root/PREFIX))
    step('重建风暴、整批撤货与交叉核对表')
    storm_evidence()
    cargo_evidence()
    reconcile()
    tests=notebook_checks()
    step('补给矩阵、离线交互实验、可复算研究手册')
    py('arrival-margin','--out','arrival')
    make_zip(ARCHIVE)
    py('arrival-lab','--evidence',ARCHIVE,'--output',LAB)
    py('report','--output',READER)
    py('report-test','--html',READER,'--qa','reader-qa')
    shutil.move('reader-qa',str(TARGET/'reader'))
    # Retrieve exported tables from the validated page and also provide them
    # as ordinary files, for readers without JavaScript or browser downloads.
    import re
    payload=json.loads(re.search(r'<script id="dataset" type="application/json">(.*?)</script>',
                       Path(READER).read_text(encoding='utf-8'),re.S).group(1))
    tables=TARGET/'reader'/'tables'
    tables.mkdir()
    for name,csv_string in payload['files'].items():
        require(Path(name).name==name and name.endswith('.csv'),'Unexpected export path')
        (tables/name).write_bytes(csv_string.encode('utf-8'))
        require(digest(tables/name)==payload['fileHashes'][name],'Embedded CSV '+name)
    key=verify_results()
    # A changed export must be detected. Regenerate through the source script,
    # never by copying the accepted original. Keep this experiment in scratch.
    step('临时损坏一份产物，检测并从输入重新生成')
    expected=digest(LAB)
    with Path(LAB).open('r+b') as fp:
        fp.seek(10)
        old_byte=fp.read(1)
        fp.seek(10)
        fp.write(bytes([old_byte[0]^1]))
    changed=digest(LAB)
    require(expected!=changed,'Fault failed to change bytes')
    py('arrival-lab','--evidence','arrival','--output',LAB)
    require(digest(LAB)==expected,'Rebuilding a corrupted page did not reproduce its original bytes')
    probe=dict(file=LAB,method='one bit at byte 10, rebuilt from uncompressed primary outputs',
               original=expected,damaged=changed,restored=digest(LAB),detected=True,restoredIdentically=True)
    for name,before in saved.items():
        require(digest(name)==before,'Scratch input changed '+name)
    result=root/'bundle'
    result.mkdir()
    for f in [Path(ODS),Path(READER),Path(LAB),Path(ARCHIVE),TARGET,Path('arrival')]:
        dst=result/f
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.move(str(f),str(dst))
    (result/label).mkdir(parents=True)
    shutil.move(str(early/label/'oxygen.json'),str(result/label/'oxygen.json'))
    receipt=dict(schema=SCHEMA,sourceFiles=saved,generated=inventory(result),facts=key,
                 javascriptTests=tests,isolatedCorruptionExperiment=probe,
                 scripts={'analysis/reproduce.py':digest(SELF)},
                 runtime=dict(node=command('node','--version').decode().strip(),
                             python=sys.version.split()[0],
                             calc=read(result/TARGET/'sheet-check.json')['recalculated']['engine']))
    save(result/MANIFEST,receipt)
    step('重建并核对完成')


def safe_paths(out, names):
    for rel in names:
        f=out/rel
        require(not Path(rel).is_absolute() and '..' not in Path(rel).parts,'Invalid manifest path')
        require(out.resolve() in f.resolve().parents and not f.is_symlink() and
                not any(p.is_symlink() for p in f.parents if p!=out and out in p.parents),
                'Linked path '+rel)
        if f.exists():
            require(f.is_file() and f.stat().st_nlink==1,'Refuse to modify linked or non-file output '+rel)


def compare_files(out,manifest):
    expected=manifest['generated']
    safe_paths(out,expected)
    return sorted(name for name,sha in expected.items()
                  if not (out/name).exists() or digest(out/name)!=sha)


def copy_checked(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent,prefix='sol-',delete=False) as tmp:
        provisional=Path(tmp.name)
        with src.open('rb') as handle:
            shutil.copyfileobj(handle,tmp)
    try:
        require(digest(provisional)==digest(src),'Copy failed '+dst.name)
        os.replace(provisional,dst)
    finally:
        if provisional.exists():
            provisional.unlink()


def compare_existing(source,bundle):
    """Optional *post-build* corroboration only. No reference is ever ingested by the worker."""
    kept,missing,changed=[],[],[]
    for k in sorted(inventory(bundle)):
        if k==ODS or k.startswith('evidence/milestones/'):
            if not (source/k).is_file():
                missing.append(k)
            elif digest(source/k)==digest(bundle/k):
                kept.append(k)
            else:
                changed.append(k)
    return dict(exact=kept,notArchived=missing,different=changed)


def cli():
    if not __debug__ or sys.version_info<(3,9):
        raise RuntimeError('Use Python 3.9+ with assertions enabled, without -O')
    if sys.argv[1:]==['--worker']:
        worker()
        return
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=SELF.parent.parent,
                        help='Project root. Defaults to the parent of analysis/.')
    parser.add_argument('--out',type=Path,help='New output directory or an existing managed report')
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--check',action='store_true',help='Do not publish. Rebuild independently and optionally verify --out.')
    action.add_argument('--repair',action='store_true',help='Regenerate damaged or missing managed files from source, no changes elsewhere.')
    parser.add_argument('--receipt',type=Path,help='Write one JSON receipt outside the managed output')
    parser.add_argument('--require-offline',action='store_true',help='Fail if a process-level OS network block cannot be verified')
    parser.add_argument('--compare-existing',action='store_true',help='After rebuilding, compare to local archive if present')
    parser.add_argument('--scratch',type=Path,help='Existing temporary work parent, otherwise the system temporary directory')
    args=parser.parse_args()
    root=args.source.expanduser().resolve()
    out=args.out.expanduser().resolve() if args.out else None
    require(out or args.check,'Supply --out or use --check for a transient run')
    if out:
        require(not args.out.expanduser().is_symlink() and root!=out and out not in root.parents,'Choose a separate output directory')
        require(not any((root/k) in (out,*out.parents) for k in ['data','analysis','engine','evidence','tests','ui','tools']),
                'Output must not overlap inputs or evidence')
    if args.receipt:
        receipt=args.receipt.expanduser().resolve()
        require(not args.receipt.expanduser().is_symlink() and receipt.suffix=='.json' and
                (not out or out not in receipt.parents) and
                (not receipt.exists() or (receipt.stat().st_nlink==1 and read(receipt).get('schema')==SCHEMA)),
                'Receipt path is not an independent JSON file')
    if args.scratch:
        require(args.scratch.is_dir() and (not out or out not in (args.scratch.resolve(),*args.scratch.resolve().parents)),
                'Choose an existing separate scratch parent')
    prior=None
    if out and (args.check or args.repair):
        require((out/MANIFEST).is_file() and not (out/MANIFEST).is_symlink(),'Existing managed output manifest missing')
        prior=read(out/MANIFEST)
        require(prior['schema']==SCHEMA,'Unrecognized manifest')
    if out and not (args.check or args.repair):
        require(not out.exists() or out.is_dir() and not any(out.iterdir()),
                'New output must be empty. Use --check or --repair with a managed bundle.')
    require(shutil.which('node') and (shutil.which('soffice') or shutil.which('libreoffice')),
            'Install Node.js 22+ and LibreOffice Calc on PATH before running offline')
    sandbox,mode=network_gate()
    if not sandbox and args.require_offline:
        raise RuntimeError(mode+'. Use an OS with supported process-level network isolation.')
    if not sandbox:
        step('未验证内核断网。当前仅使用本地输入，请自行在断网环境执行。')
    with tempfile.TemporaryDirectory(prefix='sol-verify-',dir=args.scratch) as work:
        temp=Path(work).resolve()
        hashes=clean_source(root,temp)
        shutil.copyfile(SELF,temp/'analysis/reproduce.py')
        (temp/'.rebuild-session').write_text('clean-temp-only')
        (temp/'tmp').mkdir()
        env={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_CTYPE','SystemRoot','WINDIR')}
        env.update(HOME=str(temp),TMPDIR=str(temp/'tmp'),TEMP=str(temp/'tmp'),TMP=str(temp/'tmp'),
                   XDG_CACHE_HOME=str(temp/'tmp'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
        check_node=subprocess.run([*sandbox,'node','--version'],cwd=temp,env=env,
                                  text=True,capture_output=True,check=True,timeout=30)
        require(int(check_node.stdout.strip().lstrip('v').split('.')[0])>=22,'Node.js 22+ required')
        run=subprocess.run([*sandbox,sys.executable,'-B','analysis/reproduce.py','--worker'],
                           cwd=temp,env=env,stdout=subprocess.PIPE,timeout=2400)
        require(run.returncode==0,'Clean-room worker failed. No output was installed.')
        bundle=temp/'bundle'
        fresh=read(bundle/MANIFEST)
        require(fresh['sourceFiles']==hashes and inventory(bundle)==fresh['generated'],'Generated inventory mismatch')
        require(all(digest(root/k)==value for k,value in hashes.items()),'Source changed during reproduction')
        rep=dict(schema=SCHEMA,mode='check' if args.check else 'repair' if args.repair else 'generate',
                 offline=dict(kernelVerified=bool(sandbox),method=mode,
                              localProbe='IP loopback connection blocked before worker' if sandbox else 'unverified'),
                 freshCopy=dict(inputsOnly=True,priorResultsReadByBuilder=False,refetchedWebSources=False),
                 **{k:v for k,v in fresh.items() if k!='schema'})
        if args.compare_existing:
            rep['independentArchiveComparison']=compare_existing(root,bundle)
        changed=[]
        if prior:
            require(prior['sourceFiles']==hashes and prior['generated']==fresh['generated'] and
                    prior['facts']==fresh['facts'] and prior['scripts']==fresh['scripts'] and
                    prior['isolatedCorruptionExperiment']==fresh['isolatedCorruptionExperiment'] and
                    prior['javascriptTests']==fresh['javascriptTests'],
                    'Prior bundle and clean build differ. Do not replace evidence. Rebuild into an empty directory and compare versions.')
            changed=compare_files(out,fresh)
        rep['detectedBeforeRepair']=changed
        rep['repaired']=[]
        if out and not args.check:
            install=changed if args.repair else sorted(fresh['generated'])
            out.mkdir(parents=True,exist_ok=True)
            safe_paths(out,install+[MANIFEST])
            for rel in install:
                copy_checked(bundle/rel,out/rel)
            if not args.repair:
                copy_checked(bundle/MANIFEST,out/MANIFEST)
            require(not compare_files(out,fresh),'Output readback failure')
            if args.repair:
                rep['repaired']=install
        rep['passed']=not (args.check and changed)
        rep['filesVerified']=len(fresh['generated'])
        if args.receipt:
            receipt.parent.mkdir(parents=True,exist_ok=True)
            save(receipt,rep)
        print(json.dumps({k:rep[k] for k in ['passed','mode','filesVerified','offline','detectedBeforeRepair','repaired']},
                         ensure_ascii=False))
        if not rep['passed']:
            raise SystemExit(2)


if __name__=='__main__':
    cli()
