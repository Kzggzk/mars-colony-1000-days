#!/usr/bin/env python3
"""Independent read-only checks for SOL 1000 1.0. Python 3.9+, standard library.

No imports from the production simulation. The constants below transcribe the
frozen SPEC. Rebuild expected stocks with 36-digit decimals, never the exported
opening balance. A shorter --end checks the prefix of an already longer export.
No production data or review results are modified by this command.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter
from decimal import Decimal as D, InvalidOperation, localcontext
from pathlib import Path

VERSION = '1.0'
LOCK = {
    'SPEC.md': '8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67',
    'PLAN.md': 'a4de9b389317570506a054e9d33869928dacb5712f89e8a929ff47eb01d72f32',
    'docs/INTERFACE.md': '1645a7b79ebfeeff961e2ec1340efc3c7a4d8a8011d7a88ebaf9905df53a1de0',
}
EPS = D('0.00001')
BASERATE = D('0.93')
UNITS = ('oxygen','water','food','energy')
COLUMNS = ('open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall','cap')
DAY = ('sol','population','beds','moduleCount','active','offline','eventIds','ls','temp','dust',
       'solar','basePower','mature','oxygenCapacity','waterCapacity')

# Commissioning dates, keyed by type and serial number rather than stage.
EXTRA = ('commissioned','arrivals','waterResidentUsed','waterGreenhouseUsed','feasible',
         'powerLoads','margins','cumulativeShortfall')
GROUPS = {'powerLoads':('residents','standby','greenhouse','oxygen','water'),
          'margins':('beds',*UNITS),'cumulativeShortfall':UNITS}
ON = {
    'T': (1,),
    'H': (24,106,207,307,406,504,581,606,706,805,904,988),
    'G': (40,132,236,332,392,432,526,625,728,788,832,924),
    'I': (8,163,341,483,642,765,941),
    'O': (13,171,279,440,653,846,955),
    'P': (4,118,218,316,416,518,617,718,818,916),
    'B': (151,255,458,684,868),
    'D': (59,535),
    'L': (72,248,373,552,742,889),
}
MODULES = {f'{key}{i:02}':s for key,dates in ON.items() for i,s in enumerate(dates,1)}
# Type, first, maximum, last, affected ID(s), arrivals, kg food, peak dust.
EVENTS = {
    'E01': ('expansion',40,40,40,'G01',0,0,'0'),
    'E02': ('supply',88,88,88,'D01',8,850,'0'),
    'E03': ('expansion',151,151,151,'B01',0,0,'0'),
    'E04': ('supply',177,177,177,'D01',12,1450,'0'),
    'E05': ('fault',228,228,235,'I02',0,0,'0'),
    'E06': ('supply',264,264,264,'D01',12,2500,'0'),
    'E07': ('storm',348,355,365,'P04',0,0,'0.90'),
    'E08': ('supply',377,377,377,'D01',12,2700,'0'),
    'E09': ('fault',446,446,454,'O02',0,0,'0'),
    'E10': ('supply',466,466,466,'D01',12,3850,'0'),
    'E11': ('expansion',535,535,535,'D02',0,0,'0'),
    'E12': ('supply',573,573,573,'D02',12,4300,'0'),
    'E13': ('fault',631,631,636,'P04 P05 P06',0,0,'0'),
    'E14': ('supply',670,670,670,'D02',12,5450,'0'),
    'E15': ('supply',780,780,780,'D02',12,5600,'0'),
    'E16': ('supply',872,872,872,'D02',16,6100,'0'),
    'E17': ('storm',928,936,945,'P10',0,0,'0.96'),
    'E18': ('supply',967,967,967,'D02',16,3000,'0'),
}
MARKS = {1:(4,1),100:(12,8),200:(24,14),250:(24,18),300:(36,20),
         400:(48,26),500:(60,32),600:(72,38),700:(84,44),750:(84,48),
         800:(96,50),900:(112,56),1000:(128,62)}


class AuditError(ValueError):
    pass


def check(ok, path, message):
    if not ok:
        raise AuditError(f'{path}: {message}')


def obj(pairs):
    out = {}
    for k,v in pairs:
        check(k not in out, k, 'duplicate JSON key')
        out[k] = v
    return out


def bad_constant(value):
    raise AuditError(f'non-finite JSON value {value}')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'), parse_float=D,
                      object_pairs_hook=obj, parse_constant=bad_constant)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def foundation(root):
    stored = read(root/'docs/FOUNDATION.json')
    for name,signature in LOCK.items():
        data = (root/name).read_bytes()
        if name == 'PLAN.md':
            data, count = re.subn(rb'\|(?:pending|doing|done)\|$', b'|pending|', data, flags=re.M)
            check(count == 10, name, 'expected ten stage statuses')
        check(stored.get(name) == signature == hashlib.sha256(data).hexdigest(),
              name, 'frozen signature mismatch')


def real(value, path):
    check(type(value) in (int,D),path,'expected a JSON number')
    v = D(value)
    check(v.is_finite(),path,'non-finite number')
    return v


def near(value, target, path):
    delta = abs(real(value,path) - target)
    check(delta <= EPS,path,f'got {value}, expected {target}, |error|={delta}')
    return delta


def eq(value, target, path):
    check(type(value) is type(target) and value == target,path,f'got {value!r}, expected {target!r}')


def members(record, required, path):
    check(type(record) is dict,path,'expected object')
    diff = set(required)-record.keys()
    check(not diff,path,'missing '+','.join(sorted(diff)))


def same_ids(value, target, path):
    check(type(value) is list and all(type(x) is str for x in value),path,'expected list of IDs')
    eq(sorted(value),sorted(target),path)


def string(v, path):
    check(type(v) is str and v.strip() and '\ufffd' not in v,path,'invalid text')


def prefix(state, end):
    members(state,('days','seed','recovery','modules','events','crew'),'state')
    eq(state['seed'],240919,'seed')
    for table in ('days','modules','events','crew'):
        check(type(state[table]) is list,table,'expected array')
    size = len(state['days'])
    check(1 <= size <= 1000,'days',f'invalid length {size}')
    if end is None:
        end = size
    check(1 <= end <= size,'end',f'requested {end}, export covers {size}')
    result = {'days':state['days'][:end]}
    for table in ('modules','events','crew'):
        key = 'start' if table == 'events' else 'sol'
        seq = state[table]
        for row in seq:
            members(row,(key,),table)
            day = row[key]
            check(type(day) is int and 1 <= day <= size,table,'row outside exported calendar')
        result[table] = [r for r in seq if r[key] <= end]
    return result


def registers(data):
    end = len(data['days'])
    ids = {k for k,s in MODULES.items() if s<=end}
    same_ids([m.get('id') for m in data['modules']],ids,'modules.id')
    for m in data['modules']:
        k = m['id']
        eq(m.get('sol'),MODULES[k],k+'.sol')
        eq(m.get('type'),k[0],k+'.type')
        string(m.get('name'),k+'.name')
        check(re.search(r'[\u3400-\u9fff]', m['name']),k+'.name','missing Chinese name')
    expected = [k for k,v in EVENTS.items() if v[1]<=end]
    same_ids([e.get('id') for e in data['events']],expected,'events.id')
    for e in data['events']:
        k = e['id']
        kind,first,peak,last,targets,n,food,_ = EVENTS[k]
        for key,val in zip(('kind','start','peak','end','people','food'),(kind,first,peak,last,n,food)):
            eq(e.get(key),val,k+'.'+key)
        same_ids(e.get('targets'),targets.split(),k+'.targets')
        for t in e['targets']:
            check(t in ids and MODULES[t]<=first,k,'unavailable target '+t)
            if kind == 'expansion':
                eq(MODULES[t],first,k+'.commissioning')
        if kind == 'storm':
            # An event must agree with the recorded peak day as well as
            # with the frozen independent calendar below.
            level=real(e.get('peakDust'),k+'.peakDust')
            check(0 < level <= 1 and first < peak < last,k+'.peakDust','outside storm envelope')
            if peak<=end:
                measured=real(data['days'][peak-1].get('dust'),f'sol {peak}.dust')
                check(level==measured,k+'.peakDust',f'contradicts sol {peak}.dust')
            check(real(e.get('peakDust'),k+'.peakDust') == D(EVENTS[k][-1]),k,'incorrect peak dust')
        else:
            eq(e.get('peakDust'),None,k+'.peakDust')
        for name in ('title','description'):
            string(e.get(name),k+'.'+name)
    manifest = [(1,'INITIAL')]*4
    for k in expected:
        event = EVENTS[k]
        manifest.extend([(event[1],k)]*event[5])
    eq(len(data['crew']),len(manifest),'crew.length')
    occupied = Counter()
    for i,(person,(day,event)) in enumerate(zip(data['crew'],manifest),1):
        k = f'C{i:03}'
        members(person,('id','sol','event','home'),k)
        eq(person['id'],k,k+'.id')
        eq(person['sol'],day,k+'.sol')
        eq(person['event'],event,k+'.event')
        h = person['home']
        check(type(h) is str and h in ids and h[0] in 'TH' and MODULES[h]<=day,k+'.home','missing bed')
        occupied[h] += 1
        check(occupied[h] <= (4 if h=='T01' else 12),k+'.home','overbooked '+h)
    return dict(Counter(p['home'] for p in data['crew']))


def brief(d):
    return float(round(d,7))


def verify_day_csv(row, source, where):
    for k,v in source.items():
        check(k in row,where,'missing column '+k)
        cell = row[k]
        path = where+'.'+k
        if v is None:
            eq(cell,'',path)
        elif type(v) is list:
            eq(cell,'|'.join(v),path)
        elif type(v) in (int,D):
            try:
                numeric = D(cell)
            except (InvalidOperation,TypeError):
                raise AuditError(f'{path}: bad numeric cell {cell!r}') from None
            check(numeric.is_finite() and numeric == D(v),path,f'CSV {cell!r} differs from JSON {v}')
        elif type(v) is str:
            eq(cell,v,path)
        elif type(v) is bool:
            eq(cell,'true' if v else 'false',path)
        else:
            raise AuditError(f'{path}: unrecognised CSV value type')


def verify_csv(data_dir, data, full):
    counts = {}
    for table in ('days','modules','events','crew'):
        filename = 'ledger.csv' if table == 'days' else table+'.csv'
        rows = data[table]
        with (data_dir/filename).open('r',encoding='utf-8-sig',newline='') as f:
            csv_reader = csv.DictReader(f,strict=True)
            fields = csv_reader.fieldnames
            check(fields and len(fields)==len(set(fields)) and all(fields),filename,'bad or duplicate header')
            mandatory = {
                'days':set(DAY) | {f'{r}_{key}' for key in COLUMNS for r in UNITS},
                'crew':{'id','sol','event','home'},
                'modules':{'id','sol','type','name'},
                'events':{'id','kind','start','peak','end','targets','title','description','people','food'}
            }[table]
            if table == 'days':
                mandatory.update(set(EXTRA)-GROUPS.keys())
                mandatory.update(f'{g}_{field}' for g,items in GROUPS.items() for field in items)
            if table == 'events':
                mandatory.add('peakDust')
            check(mandatory <= set(fields),filename,f'required columns absent {mandatory-set(fields)}')
            for i,source in enumerate(rows,2):
                path = f'{filename}:{i}'
                row = next(csv_reader,None)
                check(row is not None,path,'CSV ended early')
                check(None not in row and None not in row.values(),path,'invalid row length')
                flat = {k:v for k,v in source.items() if k in fields and type(v) is not dict}
                if table == 'days':
                    for resource in UNITS:
                        for key in COLUMNS:
                            flat[f'{resource}_{key}'] = source['ledger'][resource][key]
                    for group,items in GROUPS.items():
                        for key in items:
                            flat[f'{group}_{key}'] = source[group][key]
                if table == 'events':
                    flat['peakDust'] = source.get('peakDust')
                check(mandatory <= set(flat),path,'missing required cross-reference')
                verify_day_csv(row,flat,path)
            if full:
                check(next(csv_reader,None) is None,filename,'extra rows')
        counts[filename] = len(rows)
    return counts


def account(data, rate):
    seconds = D('88775.244')
    hours = seconds/3600
    ratio = seconds/86400
    close = dict(zip(UNITS, map(D,(180,450,650,1200))))
    previous = close.copy()
    minimum = {}
    most = D(0)
    visited = {}
    counts = Counter()
    snapshots = []
    summed = {unit:Counter() for unit in UNITS}
    first_shortage = {}
    crew = Counter(person['sol'] for person in data['crew'])
    arrivals = {}
    for person in data['crew']:
        arrivals.setdefault(person['sol'],[]).append(person['id'])
    people = 0
    for sol,r in enumerate(data['days'],1):
        path = f'sol {sol}'
        members(r,(*DAY,*EXTRA,'ledger'),path)
        active = {i for i,s in MODULES.items() if s<=sol}
        events = {k:e for k,e in EVENTS.items() if e[1]<=sol<=e[3]}
        failed = set()
        transfer = 0
        dust = D(0)
        for key,(kind,start,peak,last,targets,n,kg,level) in events.items():
            counts[key] += 1
            if kind == 'fault':
                failed.update(targets.split())
            if kind == 'supply':
                transfer += kg
            if kind == 'storm':
                dust = D(level)*min(D(sol-start+1)/(peak-start+1),D(last-sol+1)/(last-peak+1))
        installed = Counter(i[0] for i in active)
        online = Counter(i[0] for i in active-failed)
        ripe = sum(k[0]=='G' and sol>=MODULES[k]+35 for k in active-failed)
        people += crew[sol]
        m = len(active)
        beds = 4+12*installed['H']
        for k,v in {'sol':sol,'population':people,'moduleCount':m,'mature':ripe,'beds':beds}.items():
            eq(r[k],v,path+'.'+k)
        for k,v in {'active':active,'offline':failed,'eventIds':events}.items():
            same_ids(r[k],v,path+'.'+k)
        same_ids(r['arrivals'],arrivals.get(sol,[]),path+'.arrivals')
        same_ids(r['commissioned'],[i for i in active if MODULES[i]==sol],path+'.commissioned')
        check(people<=beds,path,'insufficient beds')
        if sol in MARKS:
            eq((people,m),MARKS[sol],path+' checkpoint')
            visited[sol] = [people,m]

        g = online['G']
        ox_cap = hours * online['O']
        ice_cap = 32 * online['I']
        pv = D('114.4')*(1-dust)*online['P']
        base = D('34.4')*hours*online['P']
        ls = (D(42) + D(360)*(sol-1)/D('668.5921'))%360
        temperature = D(-55) + D(17)*D(str(math.sin(math.radians(float(ls))))) - 6*dust
        for k,v in {'ls':ls,'temp':temperature,'dust':dust,'solar':pv,'basePower':base,
                    'oxygenCapacity':ox_cap,'waterCapacity':ice_cap}.items():
            most = max(most,near(r[k],v,path+'.'+k))
        check(0 <= r['dust'] <= 1 and 0 <= r['ls'] < 360,path,'invalid dust or Ls')
        limit = dict(oxygen=D(260+180*installed['O']),water=D(800+400*installed['I']),
                     food=None,energy=D(1200+1200*installed['P']))
        ox_demand = D('0.83')*people*ratio
        produce_oxygen = min(ox_cap,limit['oxygen']-close['oxygen']+ox_demand)
        residential = D(20*people)
        greenhouse = D('1.5')*g
        net = residential*(1-rate) + greenhouse
        produce_water = min(ice_cap,limit['water']-close['water']+net)
        incoming_water = close['water'] + produce_water
        irrigation = min(greenhouse,incoming_water)
        supplied = residential if rate == 1 else min(residential,(incoming_water-irrigation)/(1-rate))
        rec = supplied*rate
        food_demand = D('0.62')*people*ratio
        harvest = D('1.24')*ripe*ratio*(1-D('0.45')*dust)
        energy_demand = ((33+13*dust)*people + 6*m + 120*g +
                         12*produce_oxygen + D('2.2')*produce_water)
        # Columns are demand, produced, delivered, internally recycled and consumed.
        plans = {
            'oxygen': (ox_demand,produce_oxygen,D(0),D(0),min(ox_demand,close['oxygen']+produce_oxygen)),
            'water': (residential+greenhouse,produce_water,D(0),rec,supplied+irrigation),
            'food': (food_demand,harvest,D(transfer),D(0),min(food_demand,close['food']+harvest+transfer)),
            'energy': (energy_demand,pv+base,D(0),D(0),min(energy_demand,close['energy']+pv+base)),
        }
        for name,v in {'waterResidentUsed':supplied,'waterGreenhouseUsed':irrigation}.items():
            most = max(most,near(r[name],v,path+'.'+name))
        loads = dict(residents=(33+13*dust)*people,standby=6*m,greenhouse=120*g,
                     oxygen=12*produce_oxygen,water=D('2.2')*produce_water)
        margins = dict(beds=beds-people,oxygen=ox_cap-ox_demand,water=ice_cap-net,
                       food=harvest-food_demand,energy=pv+base-energy_demand)
        for group,expected_layout in GROUPS.items():
            members(r[group],expected_layout,path+'.'+group)
        for group,values in (('powerLoads',loads),('margins',margins)):
            for name,v in values.items():
                most = max(most,near(r[group][name],v,path+'.'+group+'.'+name))
        members(r['ledger'],UNITS,path+'.ledger')
        eq(sorted(r['ledger']),sorted(UNITS),path+'.ledger keys')
        for unit in UNITS:
            line = path+'.'+unit
            item = r['ledger'][unit]
            members(item,COLUMNS,line)
            demand,prod,deliv,recycled,used = plans[unit]
            begin = close[unit]
            gross = begin+deliv+prod+recycled-used
            spill = D(0) if limit[unit] is None else max(D(0),gross-limit[unit])
            end = gross-spill
            check(end >= D('-1e-28'),line,'negative reference stock')
            expected = dict(open=begin,delivered=deliv,produced=prod,recycled=recycled,
                            demand=demand,used=used,loss=D(0),spill=spill,close=end,
                            shortfall=demand-used,cap=limit[unit])
            for field,target in expected.items():
                v = item[field]
                tag = line+'.'+field
                if target is None:
                    eq(v,None,tag)
                    continue
                most = max(most,near(v,target,tag))
                check(v >= 0,tag,'negative')
                if field in ('delivered','loss','cap') or (target == 0 and field in ('produced','recycled')):
                    check(v == target,tag,'unexpected transfer, capacity or loss')
            check(item['open'] == previous[unit],line,'opening stock differs from prior closing stock')
            actual = {k:D(item[k]) for k in COLUMNS if item[k] is not None}
            total_in = sum(actual[k] for k in ('open','delivered','produced','recycled'))
            total_out = sum(actual[k] for k in ('used','loss','spill','close'))
            most = max(most,near(total_in,total_out,line+'.balance'))
            most = max(most,near(actual['shortfall'],actual['demand']-actual['used'],line+'.shortfallBalance'))
            if limit[unit] is not None:
                check(actual['close'] <= limit[unit]+EPS,line,'capacity exceeded')
            if rate == BASERATE:
                check(actual['shortfall']==0 and actual['used']==actual['demand'],line,'unserved base demand')
            if actual['shortfall'] > EPS:
                first_shortage.setdefault(unit,sol)
            for field in ('produced','delivered','recycled','demand','used','spill','loss','shortfall'):
                summed[unit][field] += actual[field]
            most = max(most,near(r['cumulativeShortfall'][unit],summed[unit]['shortfall'],
                                line+'.cumulativeShortfall'))
            previous[unit] = actual['close']
            close[unit] = end
            if unit not in minimum or actual['close']<minimum[unit][0]:
                minimum[unit] = actual['close'],sol
        eq(r['feasible'],not bool(first_shortage),path+'.feasible')
        if sol in (250,500,750,1000) or sol==len(data['days']):
            snapshots.append(dict(sol=sol,population=people,modules=m,beds=beds,offline=sorted(failed),
                                  close={k:brief(v) for k,v in previous.items()}))

    end = len(data['days'])
    for k,e in EVENTS.items():
        eq(counts[k],max(0,min(end,e[3])-e[1]+1),k+'.day_count')
    return dict(days=end,resourceRows=4*end,resourceFields=44*end,rate=float(rate),
                maxAbsError=str(most),firstShortfall=first_shortage,
                checks=visited,eventDurations=dict(counts),snapshots=snapshots,
                minimumClose={unit:dict(value=brief(v),sol=s) for unit,(v,s) in minimum.items()},
                totals={unit:{k:brief(v) for k,v in items.items()} for unit,items in summed.items()})


def audit(root,end=None,variant=None,recovery=None):
    foundation(root)
    source = root/'data/state.json'
    inputs = [source,*(root/'data'/f for f in ('ledger.csv','modules.csv','events.csv','crew.csv'))]
    digests = {p.name:sha(p) for p in inputs}
    state = read(source)
    data = prefix(state,end)
    check(real(state['recovery'],'recovery')==BASERATE,'recovery','expected .93')
    with localcontext() as context:
        context.prec = 36
        homes = registers(data)
        result = account(data,BASERATE)
        counts = verify_csv(root/'data',data,len(data['days'])==len(state['days']))
        report = dict(auditVersion=VERSION,scope='ledger, registry and CSV only',result='PASS',
                      inputSha256=digests,checkerSha256=sha(Path(__file__)),
                      csvRows=counts,housing=homes,base=result)
        if variant is not None:
            check(recovery is not None and recovery.is_finite() and 0<=recovery<=1 and recovery!=BASERATE,
                  'recovery','variant requires a distinct rate in [0,1]')
            other = read(variant)
            trial = prefix(other,len(data['days']))
            check(real(other['recovery'],'variant.recovery')==recovery,'variant.recovery','unexpected setting')
            for table in ('crew','modules','events'):
                check(data[table]==trial[table],'variant.'+table,'non-recovery input changed')
            registers(trial)
            report['variant'] = account(trial,recovery)
            report['variantSha256'] = sha(variant)
            report['variant']['feasiblePower'] = 'energy' not in report['variant']['firstShortfall']
    check(all(digests[p.name]==sha(p) for p in inputs),'data','input changed during audit')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--end',type=int,help='audit through this sol, inclusive')
    parser.add_argument('--variant',type=Path,help='optional second state JSON, read-only')
    parser.add_argument('--recovery',type=D,help='expected variant recovery fraction, e.g. 0.90')
    args = parser.parse_args()
    if (args.variant is None) != (args.recovery is None):
        parser.error('--variant and --recovery must be supplied together')
    try:
        print(json.dumps(audit(args.root,args.end,args.variant,args.recovery),
                         ensure_ascii=False,indent=2,allow_nan=False))
    except (ValueError,OSError,ArithmeticError,TypeError,KeyError,IndexError,csv.Error) as exc:
        print(json.dumps({'result':'FAIL','error':str(exc)},ensure_ascii=False),file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
