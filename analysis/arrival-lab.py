#!/usr/bin/env python3
"""Build a self-contained food-arrival lab from a verified local report.

python3 -B analysis/arrival-lab.py --evidence /path/arrival-margin.zip --output /path/lab.html
--evidence accepts the same files unpacked in a directory. Python 3.9+ and
the project's cargo.py only. The resulting HTML has no runtime dependencies.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from contextlib import contextmanager
from fractions import Fraction as Q
from pathlib import Path

import cargo

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT/'analysis/arrival-lab.html'
SPEC = ROOT/'SPEC.md'
END = 1000


def check(ok, text):
    if not ok:
        raise ValueError(text)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@contextmanager
def evidence(path):
    if path.is_dir():
        yield lambda k:(path/k).open('rb')
    else:
        with zipfile.ZipFile(path) as archive:
            check(len(archive.namelist())==len(set(archive.namelist())),'Duplicate report entry')
            yield lambda k:archive.open(k,'r')


def build(open_file):
    def read(key):
        with open_file(key) as file:
            return file.read()

    original = read('arrival-proof.json')
    proof = json.loads(original)
    check(proof['schema']=='arrival-margin-1' and proof['throughSol']==END and proof['passed'],
          'Unverified report')
    matrix_name = 'arrival-matrix.csv'
    fixed = {k:(ROOT/k).read_bytes() for k in (*cargo.INPUTS, 'analysis/cargo.py',
              'analysis/arrival-margin.py','data/crew.csv','data/events.csv','data/modules.csv')}
    hashes = {k:sha(raw) for k,raw in fixed.items()}
    check(hashes==proof['inputs'],'Input manifest or source fingerprint mismatch')
    contents = {}
    for key in ('arrival-days.csv','arrival-summary.csv','arrival-bands.csv','arrival-margin.md'):
        raw = read(key)
        check(sha(raw)==proof['outputs'][key], 'Unverified '+key)
        if key.endswith('.csv'):
            contents[key] = list(csv.DictReader(io.StringIO(raw.decode('utf8'))))
    events,plan,unit,baseline_error = cargo.baseline(fixed, END)
    check(len(events)==10 and proof['scaleTicksPerKg']==unit,'Baseline scale')
    # LCM permits decimal replacement quantities through twelve fractional digits.
    scale = math.lcm(unit,10**12)
    multiplier = scale//unit
    base = [650*unit]+[r[3] for r in plan]
    matrix_hash = hashlib.sha256()
    maximum = max(e['food'] for e in events)
    cases = []
    day_records = iter(contents['arrival-days.csv'])
    checked = safe = row_count = band_count = 0
    with open_file(matrix_name) as matrix:
        def row():
            raw = matrix.readline()
            matrix_hash.update(raw)
            return raw.rstrip(b'\r\n')
        headings = ['batch','plannedSol','deliverySol','delaySols','originalKg']
        check(row()==','.join(headings+['kg_'+str(j) for j in range(maximum+1)]).encode(),
              'Unknown matrix header')
        for e,summary in zip(events,contents['arrival-summary.csv']):
            start,quantity,key = e['start'],e['food'],e['id']
            payload = quantity*unit
            breakpoints = []
            needed = 0
            first_missing = [0]*(quantity+1)
            for t in range(start,END+1):
                deficit = payload-base[t]
                if deficit<=needed:
                    continue
                for kg in range(-(-needed//unit),-(-deficit//unit)):
                    first_missing[kg]=t
                breakpoints.append([needed,deficit,t])
                needed=deficit
            first = first_missing[0]
            last = first or END
            ceil = -(-needed//unit)
            check(summary['batch']==key and int(summary['latestVerifiedArrivalSol'])==last and
                  Q(summary['minimumKgExact'])==Q(needed,unit) and int(summary['minimumWholeKg'])==ceil
                  and (summary['delayRightCensored']=='True')==(first==0),
                  'Quantity or closing date differs '+key)
            intervals = [r for r in contents['arrival-bands.csv'] if r['batch']==key]
            expected = [(start,last,lo,hi,t) for lo,hi,t in breakpoints]+[(start,last,needed,None,0)]
            if last<END:
                expected.append((last+1,END,0,None,first))
            actual = [(int(r['firstArrivalSol']),int(r['lastArrivalSol']),int(r['minTicksInclusive']),
                       int(r['maxTicksExclusive']) if r['maxTicksExclusive'] else None,
                       int(r['firstMissSol'] or 0)) for r in intervals]
            check(actual==expected and all(int(x['ticksPerKg'])==unit for x in intervals),
                  'Continuous threshold mismatch '+key)
            band_count += len(actual)
            ontime = ','.join(map(str,first_missing))+','*(maximum-quantity)
            late = ','.join([str(first)]*(quantity+1))+','*(maximum-quantity)
            short_before = 0
            for u in range(start,END+1):
                record = next(day_records)
                prefix = f'{key},{start},{u},{u-start},{quantity},'
                check(record['batch']==key and int(record['deliverySol'])==u and
                      int(record['missedBeforeArrivalTicks'])==short_before,
                      'Date evidence mismatch '+prefix)
                check(row()==(prefix+(ontime if u<=last else late)).encode(),'Grid differs '+prefix)
                checked += quantity+1
                safe += (quantity-ceil+1 if u<=last else 0)
                short_before = max(short_before,payload-base[u])
                row_count += 1
            cases.append(dict(id=key,start=start,people=e['people'],pad=e['targets'][0],
               nominal=quantity,last=last,censored=not first,requiredTicks=str(needed*multiplier),
               whole=ceil,minimumAt=breakpoints[-1][2] if breakpoints else None,
               steps=[[str(hi*multiplier),t] for _,hi,t in breakpoints]))
        check(not matrix.read(1) and next(day_records,None) is None,'Extra rows')
    digest = matrix_hash.hexdigest()
    check(digest==proof['outputs'][matrix_name] and checked==proof['matrix']['validCells']==13333526 and
          safe==proof['matrix']['fullySupplied']==1962071 and len(cases)==10 and
          row_count==proof['dates']==4776 and band_count==proof['bands']['bands']==293,
          'Matrix census or hash mismatch')
    # Store numbers as decimal integers, never as JS binary64 input.
    payload = dict(schema='arrival-lab-1',through=END,unit=str(scale),rows=row_count,
        valid=checked,safe=safe,bands=band_count,cases=cases,
        baselineTicks=[str(v*multiplier) for v in base],
        harvestTicks=[str(v[1]*multiplier) for v in plan],
        demandTicks=[str(v[2]*multiplier) for v in plan],
        source=dict(state=hashes['data/state.json'],ledger=hashes['data/ledger.csv'],
                    spec=hashes['SPEC.md'],matrix=digest,proof=sha(original),
                    bands=proof['outputs']['arrival-bands.csv']),
        baselineError=float(baseline_error))
    template = TEMPLATE.read_text(encoding='utf8')
    check(template.count('@@EVIDENCE@@')==1,'Invalid template')
    text = json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    text = text.replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    page = template.replace('@@EVIDENCE@@',text).encode('utf8')
    for key,original_hash in hashes.items():
        check(sha((ROOT/key).read_bytes())==original_hash,'Source changed '+key)
    return page,payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    path = args.output.expanduser()
    check(path.suffix.lower()=='.html' and not path.is_symlink(),'Expected a regular .html file')
    path = path.resolve()
    check(not any((ROOT/k) in path.parents for k in ('analysis','data','evidence','engine','ui')),
          'Choose a dedicated output path')
    if path.exists():
        check(path.stat().st_nlink==1 and b'name="sol-arrival-lab"' in path.read_bytes()[:1024],
              'Refusing to replace an unrelated file')
    with evidence(args.evidence.expanduser().resolve()) as reader:
        page,data=build(reader)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(page)
    check(path.read_bytes()==page,'Output readback')
    print(json.dumps(dict(file=str(path),bytes=len(page),sha256=sha(page),matrixCells=data['valid'],
                          exactIntervals=data['bands'],stateSha256=data['source']['state']),ensure_ascii=False))


if __name__=='__main__':
    main()
