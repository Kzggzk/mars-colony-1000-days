#!/usr/bin/env python3
"""Build one standalone, offline reader from the sealed 1,000-sol evidence.

python3 -B analysis/report.py --output /path/to/guide.html
Python 3.10+, standard library only. Never fetches web content or rewrites inputs.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import re
from fractions import Fraction as Q
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = 'evidence/milestones/1000/'
TEMPLATE = 'analysis/report-template.html'
N = 1000
RES = ('oxygen', 'water', 'food', 'energy')
LABELS = ('氧气', '水', '干粮', '电力')
FLOW = ('open', 'delivered', 'produced', 'recycled', 'demand', 'used',
        'loss', 'spill', 'close', 'shortfall', 'cap')


def need(condition, error):
    if not condition:
        raise ValueError(error)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def equal(a, b, name):
    need(math.isfinite(float(a)) and abs(float(a)-float(b)) < 1e-7, f'{name}: {a} != {b}')


def csv_text(rows):
    out = io.StringIO(newline='')
    csv.writer(out, lineterminator='\r\n').writerows(rows)
    return out.getvalue()


def parse_sources(table, dust):
    results = []
    link_pattern = re.compile(r'\[([^\]]+)\]\((https?://[^\s)]+)\)')
    for line in table.splitlines()+dust.splitlines():
        m = re.match(r'^\| ([SW]\d\d) · (.+?) \| (.+?) \| (.+?) \|\s*$', line)
        if m:
            code, title, scope, limits = m.groups()
            raw = title + '\n' + scope + '\n' + limits
            title = link_pattern.sub(r'\1', title).split('，')[0]
        elif m := re.match(r'^- (A\d\d)(?:｜| · )(.+)', line):
            code, raw = m.groups()
            title = {'A01':'太阳时与大气', 'A02':'火星声音', 'A03':'地火发射窗口',
                     'A04':'三维与浏览器工具', 'A05':'模拟工具比较', 'A06':'音视频编码',
                     'A20':'网页视频编码', 'A21':'视频封装', 'A22':'声画同步'}[code]
        elif m := re.match(r'^\*\*(D\d)　(.+?)。\*\* (.+)$', line):
            code, title, raw = m.groups()
        else:
            continue
        links = link_pattern.findall(raw)
        need(links and all(urlsplit(href).netloc for _, href in links), 'Source link '+code)
        if code.startswith(('S', 'W')):
            title = links[0][0]
        text = link_pattern.sub(r'\1', raw).replace('**', '').replace(chr(96), '')
        need('](' not in text, 'Incomplete link '+code)
        results.append(dict(id=code, title=title.strip('。 '), note=text, links=links))
    ids = {s['id'] for s in results}
    need(len(ids)==len(results) and all(f'S{i:02}' in ids for i in range(1,20))
         and all(f'W{i:02}' in ids for i in range(1,17))
         and all(f'D{i}' in ids for i in range(1,8)), 'Missing source group')
    return results


def ledger_checks(state, files):
    ledger = files['ledger.csv']
    rows = list(csv.DictReader(io.StringIO(ledger)))
    days = state['days']
    need(len(rows)==len(days)==N and state['recovery']==.93, 'Expected 1,000 baseline days')
    need('"' not in ledger and all(len(s.split(','))==len(rows[0]) for s in ledger.splitlines()),
         'The embedded ledger reader requires an unquoted rectangular CSV')
    for name, kind in [('events.csv','events'), ('modules.csv','modules'), ('crew.csv','crew')]:
        records = list(csv.DictReader(io.StringIO(files[name])))
        need(len(records)==len(state[kind]), name+' row count')
        for expected, actual in zip(state[kind], records):
            for key, v in actual.items():
                x = expected.get(key)
                if isinstance(x, list):
                    x = '|'.join(x)
                if isinstance(x, (int, float)):
                    equal(x, v, name+' '+key)
                else:
                    need(v==('' if x is None else str(x)), name+' '+key)
    need(len(state['modules'])==62 and len(state['crew'])==128 and len(state['events'])==18,
         'Manifest lengths')
    need({x['type'] for x in state['modules']}==set('THGIOPBDL'), 'Facility codes')
    minimum = []
    for t, (r, day) in enumerate(zip(rows, days), 1):
        need(day['sol']==t and day['feasible'] and day['moduleCount']==len(day['active']), 'Invalid day')
        for key, item in r.items():
            root, sep, field = key.partition('_')
            value = (day['ledger'][root][field] if root in RES else day[root][field]) if sep else day[key]
            if isinstance(value,list):
                value = '|'.join(value)
            if isinstance(value,bool):
                value = str(value).lower()
            if isinstance(value,(int,float)):
                equal(item,value,f'{t} {key}')
            else:
                need(('' if value is None else value)==item, f'{t} {key}')
        for key in RES:
            a = day['ledger'][key]
            need(a['shortfall']==0 and a['close']>=0 and a['used']==a['demand'], f'{t} demand {key}')
            equal(a['open']+a['delivered']+a['produced']+a['recycled']-a['used']-a['loss']-a['spill'],
                  a['close'], f'{t} balance {key}')
            if t>1:
                equal(a['open'], days[t-2]['ledger'][key]['close'],f'{t} carry {key}')
        expected = dict(oxygen=day['oxygenCapacity']-day['ledger']['oxygen']['demand'],
                        water=day['waterCapacity']-day['waterGreenhouseUsed']-.07*day['population']*20,
                        food=day['ledger']['food']['produced']-day['ledger']['food']['demand'],
                        energy=day['ledger']['energy']['produced']-day['ledger']['energy']['demand'])
        for key, x in expected.items():
            equal(day['margins'][key],x,f'{t} production headroom {key}')
    for label, key in zip(LABELS, RES):
        vals = [d['margins'][key] for d in days]
        low = min(vals)
        tied = [i for i,v in enumerate(vals,1) if abs(v-low)<1e-8]
        need(tied==list(range(tied[0],tied[-1]+1)), 'Noncontiguous minimum')
        stock = [d['ledger'][key]['close'] for d in days]
        minimum.append(dict(key=key,label=label,unit='kWh' if key=='energy' else 'kg',
                            stockDay=stock.index(min(stock))+1,stock=min(stock),
                            first=tied[0],last=tied[-1],margin=low,terminal=stock[-1]))
    return minimum


def cargo_cases(state, audit):
    """Reconstruct production from the calendar, then enumerate the exact integer ledger."""
    events = [e for e in state['events'] if e['kind']=='supply']
    storms = [e for e in state['events'] if e['kind']=='storm']
    green = [m['sol'] for m in state['modules'] if m['type']=='G']
    need(len(events)==10,'Expected ten deliveries')
    ration = Q('0.62')*Q('88775.244')/86400
    stock = [Q(650)]
    for d in state['days']:
        t = d['sol']
        dust = sum(Q(str(e['peakDust']))*min(Q(t-e['start']+1,e['peak']-e['start']+1),
                   Q(e['end']-t+1,e['end']-e['peak']+1)) for e in storms if e['start']<=t<=e['end'])
        people = 4+sum(e['people'] for e in events if e['start']<=t)
        mature = sum(a+35<=t for a in green)
        delivered = sum(e['food'] for e in events if e['start']==t)
        stock.append(stock[-1]+delivered+(2*mature*(1-Q('.45')*dust)-people)*ration)
        equal(stock[-1],d['ledger']['food']['close'],'Exact cargo reconstruction')
    scale = math.lcm(*(x.denominator for x in stock))
    ticks = [int(x*scale) for x in stock]
    need(Q(audit['exactTickKg'])==Q(1,scale),'Cargo unit')
    steps = [0]+[b-a for a,b in zip(ticks,ticks[1:])]
    results = []
    summary = []
    for bit in range(1<<len(events)):
        removed = [e for i,e in enumerate(events) if bit & (1<<i)]
        off = {e['start']:e['food']*scale for e in removed}
        mass = total = count = 0
        first = ''
        inventory = ticks[0]
        for t in range(1,N+1):
            missing = off.get(t,0)
            mass += missing
            inventory += steps[t]-missing
            if inventory<0:
                count += 1
                first = first or t
                total -= inventory
                inventory = 0
            signed = ticks[t]-mass
            need(inventory==signed+total and total>=-signed,'Inconsistent rationing ledger')
        codes = '|'.join(e['id'] for e in removed) or 'none'
        results.append([codes,len(removed),mass//scale,first,count,total,inventory,signed])
    for n in range(11):
        subset = [r for r in results if r[1]==n]
        full = sum(r[3]=='' for r in subset)
        ref = audit['omissionCounts'][n]
        need((len(subset),full)==(ref['combinations'],ref['fullySupplied']), 'Omission count')
        summary.append([n,len(subset),full])
    columns = ['removedIds','batchCount','removedKg','firstMissSol','unservedDays',
               'unservedKg','actualClosingKg','signedClosingKg','unservedTicks','actualClosingTicks','signedClosingTicks','ticksPerKg']
    rows = [columns]
    for row in results:
        rows.append(row[:5]+[format(float(Q(x,scale)),'.15g') for x in row[5:]]+row[5:]+[scale])
    compare = []
    for ids in ['none','E18','E16','E16|E18','E15|E16|E18']:
        row = next(r for r in results if r[0]==ids)
        compare.append(row[:5]+[v/scale for v in row[5:]])
    need([row[0] for row in results if row[3]=='']==['none','E18'], 'Safe omissions')
    need(compare[2][3:5]==[958,9], 'Unexpected gap')
    return csv_text(rows),compare,summary


def build():
    tracked = {}
    def read(name):
        raw = (ROOT/name).read_bytes()
        tracked[name] = sha(raw)
        return raw.decode('utf-8')
    template = read(TEMPLATE)
    read('analysis/report.py')
    state = json.loads(read('data/state.json'))
    files = {k+'.csv':read('data/'+k+'.csv') for k in ('ledger','events','modules','crew')}
    files['cargo.csv'] = read(EVIDENCE+'cargo.csv')
    sources = parse_sources(read('SOURCES.md'),read('docs/DUST.md'))
    spec = read('SPEC.md').splitlines()
    minimum = ledger_checks(state,files)
    names = ('research','interval','frontier','frontier-check','power','weather','storm-load',
             'cargo','last-batch','coverage','anomalies','sheet-check')
    reports = {name:json.loads(read(EVIDENCE+name+'.json')) for name in names}
    for report in reports.values():
        for k in ['sourceSha256','inputSha256','inputs']:
            h = report.get(k)
            if isinstance(h,dict):
                for key,digest in h.items():
                    ref = next((s for s in (key,'data/'+key,EVIDENCE+key) if s in tracked),None)
                    if ref:
                        need(digest==tracked[ref], 'Input SHA-256 mismatch '+ref)
    need(reports['research']['source']['sha256']==tracked['data/state.json']==reports['sheet-check']['sourceSha256']
         ==reports['anomalies']['sourceSha256'], 'Fingerprint mismatch')
    need(reports['cargo']['csvSha256']==tracked[EVIDENCE+'cargo.csv'],'Cargo CSV')
    files['whole-batches.csv'],compare,counts = cargo_cases(state,reports['last-batch'])
    frontier = reports['frontier']['rows']
    interval = reports['interval']
    bound = interval['primaryWaterBound']
    need(len(frontier)==N and reports['frontier-check']['result']=='PASS' and
         all(r['provedForAllResources'] and r['sol']==i for i,r in enumerate(frontier,1)),'Frontier')
    w = bound['binding']
    q = 1-Q(str(w['openingLimitKg']+w['availableMiningKg']-w['greenhouseKg']))/Q(str(w['grossResidentialKg']))
    need(str(q)==bound['exactRate']==frontier[-1]['criticalFraction']=='182243/200240','Critical window')
    for k, pct in [('gridBelow',91.012),('gridAtOrAbove',91.013)]:
        r = frontier[-1][k]
        available = float((Q(str(pct))/100-q)*Q(str(w['grossResidentialKg'])))
        equal(available,r['waterKg']-r['netGapKg'],'Neighbour check')
        equal(r['percent'],pct,'Neighbour grid')
    fields = ['sol','criticalFraction','criticalPercent','bindingStart','bindingEnd']
    extra = ['percent','fullySupplied','firstWaterShortSol','waterKg','grossGapKg','netGapKg']
    groups = ['gridBelow','gridAtOrAbove','comparison90']
    def compact(r):
        return [r[x] for x in fields]+[(r[g][k] if r[g] is not None else '') for g in groups for k in extra]
    files['water-bounds.csv'] = csv_text([fields+[g+'_'+k for g in groups for k in extra]]+
                                         [compact(r) for r in frontier])
    need('"' not in files['water-bounds.csv'],'Unexpected quoting')
    for row in compare[1:]:
        item = next(x for x in reports['last-batch']['singleOmissions']+reports['last-batch']['trailingOmissions']
                    if '|'.join(x['removedIds'])==row[0])
        equal(row[5],item['cumulativeUnservedKg'],'Cumulative unmet mass')
        equal(row[6],item['physicalClosingAfterRationingKg'],'Closing stock')
    weather = reports['weather']['events']
    need(len(weather)==2 and weather[-1]['peakSol']==936,'Storm chronology')
    hot = reports['storm-load']
    for key,value in hot['totals']['effects'].items():
        equal(weather[-1]['totals']['effects'][key],value,'Storm totals')
    food = reports['research']['foodDependency']
    for k in ('minimumExternalShareOfUse','maximumExternalShareOfUse'):
        equal(food[k],interval['food'][k],'Food supply chronology')
    checklist = [s[2:] for s in spec if s.startswith('- ') and s[2:].startswith(
        ('随机种子','采用平均太阳日','按阿卡迪亚','每环逐日','基准不允许','氧消耗','水需求','干粮消耗','一套 P','预置工程'))]
    need(len(checklist)==10,'Expected ten source assumptions')
    payload = dict(files=files, fileHashes={k:sha(v.encode()) for k,v in files.items()},
        sources=sources, assumptions=checklist, fingerprints=tracked,
        events=state['events'], modules=state['modules'], crew=state['crew'], minimum=minimum,
        opening=reports['research']['baseline'], population=reports['research']['population'],
        verification=reports['research']['crosscheck'], sheet=reports['sheet-check']['recalculated']['variants']['baseline'],
        food=food, storm=dict(peak=hot['peak'], totals=hot['totals'], other=hot['otherLoadChangeVs927KWh']),
        interval=bound, water={k:frontier[-1][k] for k in groups+['critical']},
        scan=interval['researchVerification'], assay=reports['frontier-check']['engineTrials'],
        grid=reports['power']['scenarios']['base93']['faults'][0],
        coverage=reports['coverage']['terminal'], cargo=compare, counts=counts,
        cargoFirst=reports['last-batch']['minimumSingleOmissionNearEnd'])
    safe = json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    safe = safe.replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    need(template.count('@@PAYLOAD@@')==1,'Expected one inert JSON island')
    for name,digest in tracked.items():
        need(sha((ROOT/name).read_bytes())==digest,'Inputs changed during build '+name)
    return template.replace('@@PAYLOAD@@',safe).encode(),payload


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',required=True,type=Path,help='A standalone .html file')
    args = cli.parse_args()
    output = args.output.expanduser()
    need(output.suffix.lower()=='.html' and not output.is_symlink(),'Specify a regular .html path')
    output = output.resolve()
    need(output!=ROOT/TEMPLATE and not any(d in output.parents for d in [ROOT/'data',ROOT/'evidence']),
         'Do not replace templates or sealed evidence')
    if output.exists():
        need(output.stat().st_nlink==1 and b'name="sol-reader"' in output.read_bytes()[:1024],
             'Refusing to replace an unrelated file')
    html,data = build()
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(html)
    need(output.read_bytes()==html,'Output readback')
    print(json.dumps({'file':str(output),'bytes':len(html),'sha256':sha(html),'sources':len(data['sources']),
        'csv':len(data['files']),'fingerprints':len(data['fingerprints'])},ensure_ascii=False))


if __name__=='__main__':
    main()
