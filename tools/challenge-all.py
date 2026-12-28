#!/usr/bin/env python3
"""Read-only prefix mutation suite. Run from anywhere with --root and optional --end.

Uses only the already exported baseline. Files, production engine, future days,
and frozen checkers are never changed. Fail closed unless a clean control passes
and every adverse example fails at the intended day or field. Python 3.9+.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from copy import deepcopy
from decimal import Decimal, localcontext
from pathlib import Path
from unittest.mock import patch

import audit
import challenge

LIMITS = (100,200,250,300,400,500,600,700,750,800,900,1000)
FROZEN = {
    'audit.py':'91af08be29e2ba1a9ca8150af96a0fedad455ad6280581c6064dc3fbc5de0b00',
    'challenge.py':'079cbd6798e43b2795953f2ab7c17359084d05ccc3a6ac2a771f3366411e83ed'
}


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()



# D27. Freeze the former checker byte-for-byte, plus the stricter one.
# Both signatures are required. Removing, adding or editing a line fails.
PEAK_GUARD=b"            # An event must agree with the recorded peak day as well as\n            # with the frozen independent calendar below.\n            level=real(e.get('peakDust'),k+'.peakDust')\n            check(0 < level <= 1 and first < peak < last,k+'.peakDust','outside storm envelope')\n            if peak<=end:\n                measured=real(data['days'][peak-1].get('dust'),f'sol {peak}.dust')\n                check(level==measured,k+'.peakDust',f'contradicts sol {peak}.dust')\n"
STRICT={**FROZEN,'audit.py':'455d219540c10f3d36b654b16217a4e52f9ee9239c7fd292796bcca0f267a5da'}

def run(root, end=None):
    for module in (audit,challenge):
        source = Path(module.__file__).resolve()
        require(sha(source)==STRICT[source.name],f'changed control {source.name}')
        legacy=source.read_bytes()
        if source.name=='audit.py':
            require(legacy.count(PEAK_GUARD)==1,'peak guard absent or duplicated')
            legacy=legacy.replace(PEAK_GUARD,b'')
        require(hashlib.sha256(legacy).hexdigest()==FROZEN[source.name],f'changed original control {source.name}')
    statefile = root/'data/state.json'
    digest = sha(statefile)
    state = audit.read(statefile)
    exported = len(state['days'])
    if end is None:
        end = exported
    require(end in LIMITS and end<=exported,
            f'choose a released cutoff in {LIMITS}, current export has {exported} sols')
    base = audit.audit(root,end)
    require(base['inputSha256']['state.json']==digest,'state changed during audit')
    data = audit.prefix(state,end)
    original = challenge.run(root)
    require(original['base']=='PASS' and original['result']=='PASS' and
            len(original['rejected'])==original['caught']==25,'original 25 tests failed')
    results = {}
    group_counts = Counter()
    records = {}
    def must_reject(group, label, marker, call):
        key = group+'/'+label
        require(key not in results,'duplicate case '+key)
        try:
            call()
        except audit.AuditError as exc:
            reason = str(exc)
            require(marker in reason,f'{key}: unexpected cause {reason!r}, expected {marker!r}')
            results[key] = reason
            group_counts[group] += 1
            return
        raise RuntimeError('corruption survived '+key)

    # Copy only the one row being mutated. No mutation ever touches another test.
    def change(group,label,table,index,mutate,marker):
        rows = data[table]
        replacement = deepcopy(rows[index])
        mutate(replacement)
        require(repr(replacement)!=repr(rows[index]),'no-op mutation '+label)
        trial = {**data,table:rows[:index]+[replacement]+rows[index+1:]}
        if table=='days':
            def probe():
                with localcontext() as ctx:
                    ctx.prec = 36
                    audit.account(trial,audit.BASERATE)
        else:
            def probe():
                audit.registers(trial)
        must_reject(group,label,marker,probe)

    def day(group,label,sol,mutate,field):
        require(1<=sol<=end,'mutation outside declared interval')
        change(group,label,'days',sol-1,mutate,f'sol {sol}.'+field)

    # Foundation mutations use in-memory bytes. Status transitions remain permitted.
    real_read = Path.read_bytes
    for name in ('SPEC.md','PLAN.md','docs/INTERFACE.md'):
        target = root/name
        def altered(p):
            return real_read(p) + (b'\nChanged acceptance criterion\n' if p==target else b'')
        with patch.object(Path,'read_bytes',altered):
            must_reject('lock',name,name+': frozen signature mismatch',lambda:audit.foundation(root))

    # Every observed milestone is itself checked as a prefix, without future
    # contributions to beds, active modules, arrival flights or running totals.
    for stop in LIMITS:
        if stop>end:
            break
        if stop==end:
            report=base
        else:
            report=audit.audit(root,stop)
        require(report['inputSha256']==base['inputSha256'],'changing evidence during review')
        snap=report['base']['snapshots'][-1]
        require(snap['sol']==stop and (snap['population'],snap['modules'])==audit.MARKS[stop],
                f'missed checkpoint {stop}')
        records[stop] = dict(people=snap['population'],modules=snap['modules'],
                             rows=report['base']['resourceRows'],maxAbsError=report['base']['maxAbsError'])
        day('milestone',f'{stop}-false-active-count',stop,
            lambda r:r.update(moduleCount=r['moduleCount']+1),'moduleCount')
        day('milestone',f'{stop}-missing-occupant',stop,
            lambda r:r.update(population=r['population']-1),'population')
        day('milestone',f'{stop}-unearned-energy',stop,
            lambda r:r['ledger']['energy'].update(close=r['ledger']['energy']['close']+1),'energy.close')
        day('milestone',f'{stop}-bad-cumulative-water',stop,
            lambda r:r['cumulativeShortfall'].update(water=1),'water.cumulativeShortfall')

    # The conservation equations still close in these forgeries. A balance-only
    # checker would incorrectly accept identical fabricated production and spill.
    for unit in audit.UNITS:
        def invent(r):
            q = r['ledger'][unit]
            q['produced'] += Decimal('0.125')
            q['spill'] += Decimal('0.125')
        day('balanced',unit+'-create-and-dump',end,invent,unit+'.produced')
        def borrow(r):
            q = r['ledger'][unit]
            q['open'] += Decimal('1e-8')
            q['close'] += Decimal('1e-8')
        day('continuity',unit+'-hidden-opening-offset',end,borrow,unit+': opening stock')
        def remove_cap(r):
            del r['ledger'][unit]['cap']
        day('schema',unit+'-missing-explicit-cap',end,remove_cap,unit+': missing cap')
    day('schema','truthy-feasible',end,lambda r:r.update(feasible=1),'feasible')
    day('schema','false-day-end-inventory',end,lambda r:r.update(feasible=False),'feasible')
    day('schema','weather-zero-shift',end,lambda r:r.update(ls=r['ls']+1),'ls')
    day('schema','false-resident-supply',end,
        lambda r:r.update(waterResidentUsed=r['waterResidentUsed']+1),'waterResidentUsed')
    day('schema','ghost-recycled-water',end,lambda r:
        r['ledger']['water'].update(recycled=r['ledger']['water']['recycled']+1),'water.recycled')

    modules = {m['id']:i for i,m in enumerate(data['modules'])}
    for i,e in enumerate(data['events']):
        k = e['id']
        kind,start,peak,last,targets,n,kg,level = audit.EVENTS[k]
        group = kind
        require(start<=last<=end,'cutoff intersects unresolved event '+k)
        change(group,k+'-wrong-date','events',i,lambda a:a.update(start=start-1),k+'.start')
        change(group,k+'-wrong-target','events',i,lambda a:a.update(targets=['T01']),k+'.targets')
        day(group,k+'-omit-trigger',start,lambda r:r.update(eventIds=[]),'eventIds')
        if kind == 'expansion':
            idx = modules[targets]
            change(group,k+'-misdated-unit','modules',idx,lambda a:a.update(sol=start-1),targets+'.sol')
            day(group,k+'-unrecorded-unit',start,lambda r:r.update(commissioned=[]),'commissioned')
            if targets=='B01':
                day(group,k+'-shelter-double-beds',start,lambda r:r.update(beds=r['beds']+12),'beds')
        elif kind == 'supply':
            change(group,k+'-manifest-off-by-one','events',i,lambda a:a.update(people=n-1),k+'.people')
            change(group,k+'-delivery-rounding','events',i,lambda a:a.update(food=kg-1),k+'.food')
            idx = next(j for j,r in enumerate(data['crew']) if r['event']==k)
            person = data['crew'][idx]['id']
            change(group,k+'-wrong-landing-crew','crew',idx,lambda a:a.update(event='INITIAL'),person+'.event')
            day(group,k+'-missing-crew-member',start,lambda r:r['arrivals'].pop(),'arrivals')
            if last<end:
                day(group,k+'-delivery-twice',last+1,
                    lambda r:r['ledger']['food'].update(delivered=kg),'food.delivered')
        elif kind == 'fault':
            day(group,k+'-still-running',start,lambda r:r.update(offline=[]),'offline')
            day(group,k+'-premature-repair',last,lambda r:r.update(offline=[]),'offline')
            if last<end:
                day(group,k+'-repair-never-happened',last+1,
                    lambda r:r.update(offline=targets.split()),'offline')
            field = {'I':'waterCapacity','O':'oxygenCapacity','P':'basePower'}[targets[0]]
            day(group,k+'-ghost-capacity',start,lambda r:r.update({field:r[field]+1}),field)
            if len(targets.split())>1:
                day(group,k+'-one-branch-still-live',start,lambda r:r['offline'].pop(),'offline')
        elif kind == 'storm':
            change(group,k+'-wrong-peak','events',i,lambda a:a.update(peakDust=Decimal(level)/2),k+'.peakDust')
            change(group,k+'-above-unity','events',i,lambda a:a.update(peakDust=Decimal('1.01')),k+'.peakDust')
            change(group,k+'-zero-peak','events',i,lambda a:a.update(peakDust=Decimal('0')),k+'.peakDust')
            event_edit=deepcopy(data['events'][i]);day_edit=deepcopy(data['days'][peak-1])
            event_edit['peakDust']=day_edit['dust']=Decimal(level)/2
            double={**data,'events':data['events'][:i]+[event_edit]+data['events'][i+1:],
                    'days':data['days'][:peak-1]+[day_edit]+data['days'][peak:]}
            must_reject(group,k+'-coordinated-false-peak',k+': incorrect peak dust',lambda:audit.registers(double))
            for s,label in ((start,'onset'),(peak,'maximum'),(last,'tail')):
                day(group,k+'-clear-'+label,s,lambda r:r.update(dust=0),'dust')
            day(group,k+'-false-photovoltaic',peak,lambda r:r.update(solar=r['solar']+1),'solar')
            day(group,k+'-no-crop-response',peak,
                lambda r:r['ledger']['food'].update(produced=r['ledger']['food']['produced']+1),'food.produced')
            day(group,k+'-thermal-load-error',peak,
                lambda r:r['powerLoads'].update(residents=r['powerLoads']['residents']-1),'powerLoads.residents')
            if last<end:
                day(group,k+'-storm-persists',last+1,lambda r:r.update(dust=Decimal(level)),'dust')
        else:
            raise RuntimeError('unexpected event kind '+kind)

    # Construct in-memory CSV streams trimmed to the exact prefix. This allows
    # EOF and duplicate-tail failures to be exercised even on later exports.
    routes = {'ledger':'days','events':'events','crew':'crew','modules':'modules'}
    files = {}
    for name,table in routes.items():
        path = root/f'data/{name}.csv'
        with path.open('r',encoding='utf-8-sig',newline='') as f:
            reader = csv.reader(f,strict=True)
            files[path] = [next(reader) for _ in range(len(data[table])+1)]
    def csv_probe(tables):
        buf = {}
        for path,rows in tables.items():
            stream = io.StringIO()
            csv.writer(stream).writerows(rows)
            buf[path] = stream.getvalue()
        def virtual(p,*args,**kwargs):
            return io.StringIO(buf[p])
        with patch.object(Path,'open',virtual):
            return audit.verify_csv(root/'data',data,True)
    require(csv_probe(files)==base['csvRows'],'CSV prefix control not accepted')
    for path,rows in files.items():
        name = path.name
        corruptions = {
            'missing-last-row':(rows[:-1],'CSV ended early'),
            'extra-last-row':(rows+[rows[-1]],'extra rows'),
            'duplicate-header':([rows[0]+[rows[0][0]]]+rows[1:],'duplicate header'),
            'short-last-row':(rows[:-1]+[rows[-1][:-1]],'invalid row length'),
        }
        for code,(changed,marker) in corruptions.items():
            must_reject('csv',name+'-'+code,marker,
                        lambda:csv_probe({**files,path:changed}))
    for name,d in base['inputSha256'].items():
        require(sha(root/'data'/name)==d,'input changed during tests '+name)
    return dict(result='PASS',scope='frozen input, ledger, registries and CSV',throughSol=end,
                original25=original['rejected'],additionalByClass=dict(group_counts),
                caught=len(results)+25,coveredEvents=[e['id'] for e in data['events']],
                prefixes=records,rejected=results,inputSha256=base['inputSha256'],
                frozenBeforePeakGuard=FROZEN, codeSha256={**STRICT,'challenge-all.py':sha(Path(__file__))})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--end',type=int,choices=LIMITS,help='upper bound, defaults to exported days')
    args=parser.parse_args()
    try:
        print(json.dumps(run(args.root,args.end),indent=2,ensure_ascii=False))
    except (RuntimeError,ValueError,KeyError,IndexError,ArithmeticError,OSError,csv.Error) as exc:
        print(json.dumps({'result':'FAIL','error':str(exc)},ensure_ascii=False),file=sys.stderr)
        sys.exit(1)
