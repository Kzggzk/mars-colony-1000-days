#!/usr/bin/env python3
"""逐温室账，按封存账页复算。示例见 --help。Python 计算只用标准库。"""
import argparse
import csv
import hashlib
import io
import json
import subprocess
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SPEC = '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67'
RATION = Q(62,100)*Q('88775.244')/86400
POWER = Q(11,5)
FIELDS = ('foodKg','clearFoodKg','lossKg','waterKg','lightingKWh','standbyKWh','directKWh',
          'extraMiningKg','extraMiningKWh','stockDrawKg','residentNetDisplacedKg','totalKWh')
SINGLE = ('singleMiningDeltaKg','singleMiningDeltaKWh','singlePowerDeltaKWh')
META = ('id','commissionedSol','ageSols','online','mature','firstHarvestSol')
INPUTS = ('SPEC.md','data/state.json','data/modules.csv','data/events.csv',
          'data/crew.csv','data/ledger.csv')


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def tables(raw):
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def number(q):
    return int(q) if q.denominator == 1 else float(q)


def blank():
    return dict.fromkeys(FIELDS, Q(0))


def plus(a, b):
    return {k:a[k]+b[k] for k in FIELDS}


def project(s, modules, crew, events, ledger):
    """All balances from the CSV manifest, resident count and exact daily replay."""
    r = s['recovery']
    births = Counter(int(c['sol']) for c in crew)
    limits = {'maxAbsError':0, 'checkedFields':0}
    pop, water, food = 0, Q(450), Q(650)
    details, first, total, history = {}, {}, blank(), []
    for t, d in enumerate(s['days'], 1):
        def compare(label, actual, expected):
            err = abs(Q(actual)-expected)
            check(err<=Q(1,10**7),f'Sol {t} {label} mismatch')
            limits['maxAbsError'] = max(limits['maxAbsError'],err)
            limits['checkedFields'] += 1
        def verify(key, expected):
            if key.startswith(('water_','energy_','food_')):
                resource, field = key.split('_')
                actual = d['ledger'][resource][field]
            elif key.startswith('powerLoads_'):
                actual = d['powerLoads'][key.split('_')[1]]
            else:
                actual = d[key]
            compare(key,actual,expected)
            if ledger is not None:
                compare('CSV '+key,ledger[t-1][key],expected)
        pop += births[t]
        active = [m['id'] for m in modules if int(m['sol'])<=t]
        live = [e for e in events if int(e['start'])<=t<=int(e['end'])]
        off = [k for e in live if e['kind']=='fault' for k in e['targets'].split('|')]
        storms = [e for e in live if e['kind']=='storm']
        check(len(storms)<=1,f'Sol {t} overlapping dust response')
        dust = Q(0)
        if storms:
            event = storms[0]
            a,b,c = [int(event[k]) for k in ('start','peak','end')]
            dust = Q(event['peakDust'])*min(Q(t-a+1,b-a+1),Q(c-t+1,c-b+1))
        check(active==d['active'] and off==d['offline'],f'Sol {t} equipment differs')
        starts = {m['id']:int(m['sol']) for m in modules if m['type']=='G' and int(m['sol'])<=t}
        running = set(starts)-set(off)
        ripe = {k for k in running if starts[k]<=t-35}
        n = len(running)
        ice = [k for k in active if k.startswith('I')]
        cap = 800+400*len(ice)
        limit = 32*len(set(ice)-set(off))
        residential = 20*pop*(1-r)
        # Compare three dispatches with the very same opening. Carry only the
        # actual closing water forward. A constrained kg may displace net use.
        def dispatch(g):
            irrigation = Q(3,2)*g
            mined = min(limit,cap+residential+irrigation-water)
            balance = water+mined-irrigation
            check(balance>=0,f'Sol {t} top-up cannot be assigned by module')
            resident_use = min(residential,balance)
            return mined, balance-resident_use, resident_use
        mined,closing,served = dispatch(n)
        dry_mine,dry_stock,dry_served = dispatch(0)
        increment = mined-dry_mine
        one = mined-dispatch(n-1)[0] if n else Q(0)
        draw = dry_stock-closing
        displaced = dry_served-served
        check(min(draw,displaced,one,increment)>=0 and
              draw+increment+displaced==Q(3,2)*n,f'Sol {t} fixed opening identity failed')
        today, rows = blank(), []
        for key,start in starts.items():
            on, mature = key in running, key in ripe
            if mature and key not in first:
                first[key] = t
            clear = (2*RATION if mature else Q(0))
            harvested = clear*(1-Q(9,20)*dust)
            share = Q(1,n) if on else Q(0)
            light = 120*on
            direct = 6+light
            single = one if on else Q(0)
            unit = dict(foodKg=harvested,clearFoodKg=clear,lossKg=clear-harvested,
                        waterKg=Q(3,2)*on,lightingKWh=light,standbyKWh=6,directKWh=direct,
                        extraMiningKg=increment*share,extraMiningKWh=POWER*increment*share,
                        stockDrawKg=draw*share,residentNetDisplacedKg=displaced*share,
                        totalKWh=direct+POWER*increment*share,
                        singleMiningDeltaKg=single,singleMiningDeltaKWh=POWER*single,
                        singlePowerDeltaKWh=direct+POWER*single)
            details[key] = plus(details.get(key,blank()), unit)
            today = plus(today, unit)
            rows.append(dict(id=key,commissionedSol=start,ageSols=t-start,online=on,mature=mature,
                             firstHarvestSol=first.get(key),today=unit,cumulative=details[key]))
        total = plus(total, today)
        for k in FIELDS:
            check(sum(row[k] for row in details.values())==total[k],f'Sol {t} per-module sum {k}')
        check(today['foodKg']==2*RATION*len(ripe)*(1-Q(9,20)*dust),f'Sol {t} harvest mismatch')
        check(today['totalKWh']==120*n+6*len(starts)+POWER*increment,f'Sol {t} power split')
        check(total['clearFoodKg']==total['foodKg']+total['lossKg'],f'Sol {t} loss split')
        delivery = sum(int(e['food']) for e in live if e['kind']=='supply' and int(e['start'])==t)
        verify('food_open',food)
        verify('food_delivered',delivery)
        resident_gross = 20*pop if r==1 else served/(1-r)
        food += delivery + today['foodKg'] - pop*RATION
        check(food>=0,f'Sol {t} dry food supply insufficient')
        verify('sol',t)
        verify('population',pop)
        verify('mature',len(ripe))
        verify('dust',dust)
        verify('waterCapacity',limit)
        verify('water_open',water)
        verify('water_close',closing)
        verify('water_cap',cap)
        verify('water_produced',mined)
        verify('waterGreenhouseUsed',today['waterKg'])
        verify('waterResidentUsed',resident_gross)
        verify('water_recycled',r*resident_gross)
        verify('water_demand',20*pop+today['waterKg'])
        verify('water_shortfall',20*pop-resident_gross)
        verify('food_produced',today['foodKg'])
        verify('food_used',pop*RATION)
        verify('food_close',food)
        verify('energy_shortfall',0)
        verify('powerLoads_water',POWER*mined)
        verify('powerLoads_greenhouse',today['lightingKWh'])
        verify('powerLoads_standby',6*len(active))
        rest = pop*(33+13*dust)+6*(len(active)-len(starts))+12*d['ledger']['oxygen']['produced']
        verify('energy_demand',rest+POWER*dry_mine+today['totalKWh'])
        history.append(dict(sol=t,recovery=r,installed=len(starts),online=n,mature=len(ripe),
                            today=today,cumulative=total,rows=rows,
                            checks=dict(ok=True,daysChecked=t,ledgerFoodKg=today['foodKg'],
                                        ledgerWaterKg=today['waterKg'],ledgerLightingKWh=today['lightingKWh'],
                                        cumulativeFoodKg=total['foodKg'],cumulativeWaterKg=total['waterKg'],
                                        cumulativeDirectKWh=total['directKWh'],miningKg=mined,
                                        miningWithoutGreenhousesKg=dry_mine)))
        water = closing
    return history, limits


def crosscheck(history, state_bytes):
    # The browser routine receives the original ledger only, never Python's values.
    runner = """import {readFileSync} from 'node:fs';
import {cropSeries} from './ui/crops.js';
process.stdout.write(JSON.stringify(cropSeries(JSON.parse(readFileSync(0,'utf8')))));"""
    actual = json.loads(subprocess.check_output(['node','--input-type=module','-e',runner],
                                               cwd=ROOT,input=state_bytes))
    checked, worst = 0, 0
    def visit(a,b):
        nonlocal checked, worst
        if isinstance(a, dict):
            for k,v in a.items():
                visit(v,b[k])
        elif isinstance(a,list):
            check(len(a)==len(b),'JS array length')
            for x,y in zip(a,b):
                visit(x,y)
        elif isinstance(a,Q):
            err = abs(float(a)-b)
            check(err<=1e-7,'JS field differs')
            checked += 1
            worst = max(worst,err)
        else:
            check(a==b and type(a) is type(b),'JS non-fraction field differs')
            checked += 1
    visit(history,actual)
    return dict(sharedFieldsChecked=checked,maxAbsError=worst,daysChecked=len(actual),
                moduleDaysChecked=sum(len(r['rows']) for r in history))


def pack(history):
    """Metric columns and module-day arrays keep the evidence small and addressable."""
    daily = []
    for h in history:
        units = [[*[row[k] for k in META],*[row['today'][k] for k in FIELDS+SINGLE],
                  *[row['cumulative'][k] for k in FIELDS]] for row in h['rows']]
        daily.append(dict(sol=h['sol'],online=h['online'],mature=h['mature'],rows=units,
                          today=list(h['today'].values()),cumulative=list(h['cumulative'].values()),
                          miningKg=h['checks']['miningKg'],
                          miningWithoutGreenhousesKg=h['checks']['miningWithoutGreenhousesKg']))
    return daily


def analyse(src,through,js=False):
    check(digest(src['SPEC.md'])==SPEC,'Unreviewed SPEC')
    modules,crew,events,ledger = (tables(src['data/'+k+'.csv']) for k in ('modules','crew','events','ledger'))
    n = len(ledger)
    check(1<=n<=1000 and through in (None,n),'Wrong sealed length')
    check(all(1<=int(row['sol'])<=n for row in modules+crew) and
          all(1<=int(e['start'])<=n for e in events),'Future row in manifest')
    scenarios = {}
    for label,file,rate in [('base93','data/state.json',Q(93,100)),('comparison90','variant.json',Q(9,10))]:
        if file not in src:
            continue
        s = json.loads(src[file],parse_float=Q)
        check(len(s['days'])==n and s['seed']==240919 and s['recovery']==rate,'Wrong comparison')
        check([(m['id'],m['type'],m['sol']) for m in s['modules']]==
              [(m['id'],m['type'],int(m['sol'])) for m in modules], 'Module manifest differs')
        history, verification = project(s,modules,crew,events,ledger if label=='base93' else None)
        if js:
            verification['javascript'] = crosscheck(history,src[file])
        last = history[-1]
        scenarios[label] = dict(recovery=rate,verification=verification,terminal=last,
                                exactTotals={k:str(v) for k,v in last['cumulative'].items()},
                                daily=pack(history))
    if 'comparison90' in scenarios:
        for a,b in zip(scenarios['base93']['daily'],scenarios['comparison90']['daily']):
            check(a['today'][:7]==b['today'][:7], 'Output altered by recovery setting')
    return dict(schema='greenhouses-1',throughSol=n,
                inputSha256={name:digest(value) for name,value in src.items()},
                method=['每座投运当天龄为 0。满 35 sol 且在线后才有首收。35 sol 是情景假设。',
                        '每座成熟温室晴日产粮 2 × 0.62 × 88775.244 / 86400 kg。仅成熟在线时记尘损。',
                        '在线每日 1.5 kg 净补水，120 kWh 补光、热控与循环，已装模块另计 6 kWh 待机。',
                        '同日开仓、仓容、人需和矿机不变，分别代入全部、少一座、无温室的取水调度。',
                        '净补水 = 额外采水 + 相对无温室少存的水 + 挤占居民的净水，三项按在线座数均摊。',
                        'single 字段表示只撤一座的当日差额，包含该座待机。逐座边际不相加。',
                        '累计采水差额仅加总当日局部效应，不延续虚拟库存，不代表全期撤除温室可节约量。',
                        '有电力或温室补水欠供时停止归因。居民欠水时的对照仅供算术敏感性分析。'],
                columns=dict(today=FIELDS,cumulative=FIELDS,
                             rows=META+tuple('today.'+k for k in FIELDS+SINGLE)+
                             tuple('cumulative.'+k for k in FIELDS)),scenarios=scenarios)


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__,epilog='python3 -B analysis/crops.py --through N '
                                 '--variant path/to/variant.json --check-js --output path/to/crops.json')
    ap.add_argument('--through',type=int)
    ap.add_argument('--variant',type=Path)
    ap.add_argument('--output',required=True,type=Path)
    ap.add_argument('--check-js',action='store_true',help='另用 Node 调用浏览器模块交叉比对每个字段')
    args = ap.parse_args()
    paths = {k:ROOT/k for k in INPUTS}
    if args.variant:
        paths['variant.json'] = args.variant
    paths['analysis/crops.py'] = Path(__file__)
    if args.check_js:
        paths['ui/crops.js'] = ROOT/'ui/crops.js'
    out = args.output.resolve()
    check(out.suffix=='.json' and out not in [p.resolve() for p in paths.values()] and
          (ROOT/'data') not in out.parents,'Output must be a separate JSON outside data/')
    raw = {k:v.read_bytes() for k,v in paths.items()}
    report = analyse(raw,args.through,args.check_js)
    check(all(raw[k]==v.read_bytes() for k,v in paths.items()),'Inputs changed while reading')
    payload = (json.dumps(report,ensure_ascii=False,allow_nan=False,default=number,separators=(',',':'))+'\n').encode()
    out.write_bytes(payload)
    check(out.read_bytes()==payload,'Readback mismatch')
    for label, result in report['scenarios'].items():
        print(label,report['throughSol'],result['verification'],result['terminal']['cumulative'])
