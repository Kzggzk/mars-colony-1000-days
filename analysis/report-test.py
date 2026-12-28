#!/usr/bin/env python3
"""Offline verification for the reader. Python 3.10+, no packages.

python3 -B analysis/report-test.py --html /path/reader.html --qa /path/qa [--browser]

The optional browser test uses the project's playwright-core, a local Chromium
(set CHROME_PATH if necessary) and its isolated headless clipboard.
"""
import argparse
import csv
import io
import json
import re
import subprocess
from fractions import Fraction
from pathlib import Path

import report

ROOT = report.ROOT
need = report.need
sha = report.sha


def read_csv(s):
    return list(csv.DictReader(io.StringIO(s)))


def validate_cargo(cases, state):
    # Independent check from the whole ledger: each interval between successive
    # inbound cargo events has a fixed cumulative mass removed. Directly compare
    # every day's signed position to its prior record low.
    items = {e['id']:e for e in state['events'] if e['kind']=='supply'}
    stock = [d['ledger']['food']['close'] for d in state['days']]
    need(len(cases)==1024, 'Incomplete omissions')
    visited = set()
    error = 0
    for result in cases:
        ids = tuple(result['removedIds'].split('|')) if result['removedIds']!='none' else ()
        unique = frozenset(ids)
        need(unique<=items.keys() and len(ids)==len(unique) and unique not in visited,'Invalid subset')
        visited.add(unique)
        cuts = {items[k]['start']:items[k]['food'] for k in ids}
        removed = short = missing_days = 0
        first = ''
        for t,v in enumerate(stock,1):
            removed += cuts.get(t,0)
            if removed-v>short:
                first = first or str(t)
                missing_days += 1
                short = removed-v
        need(result['firstMissSol']==first and int(result['unservedDays'])==missing_days,'Shortage dates')
        need(removed==int(result['removedKg']),'Removed cargo')
        for label,amount in [('unserved',short),('signedClosing',stock[-1]-removed),
                             ('actualClosing',stock[-1]-removed+short)]:
            integer_value = int(result[label+'Ticks'])/int(result['ticksPerKg'])
            error = max(error,abs(float(result[label+'Kg'])-amount),abs(amount-integer_value))
    need(error<1e-7,'Unexpected cargo rounding deviation')
    return dict(combinations=len(visited),daysPerCombination=len(stock),maxKgError=error)


def validate_water(boundaries):
    ref = json.loads((ROOT/report.EVIDENCE/'frontier.json').read_bytes())['rows']
    need(len(boundaries)==len(ref)==1000, 'Boundaries length')
    for row,oracle in zip(boundaries,ref):
        need(int(row['sol'])==oracle['sol'],'Boundaries chronology')
        q = Fraction(row['criticalFraction'])
        need(q==Fraction(oracle['criticalFraction']),'Changed fraction')
        hi = int(-(-q*100000//1))
        for z,idx in [('gridBelow',hi-1), ('gridAtOrAbove',hi), ('comparison90',90000)]:
            if idx<0:
                need(not row[z+'_percent'] and oracle[z] is None,'Out-of-domain lower grid')
                continue
            need(Fraction(row[z+'_percent'])==Fraction(idx,1000),'Percentage point conversion')
            need((row[z+'_fullySupplied']=='True')==(idx>=q*100000),'Threshold verdict')
            for key in ('waterKg','grossGapKg','netGapKg'):
                report.equal(row[z+'_'+key],oracle[z][key],key)
            if oracle[z]['firstWaterShortSol'] is None:
                need(not row[z+'_firstWaterShortSol'],'Unexpected deficit')
            else:
                need(int(row[z+'_firstWaterShortSol'])==oracle[z]['firstWaterShortSol'],'Deficit date')
    return dict(prefixes=len(boundaries),adjacentAnd90Verdicts=sum(
        (2 if Fraction(x['criticalFraction'])==0 else 3) for x in boundaries))


def negatives(payload, state):
    rejected = []
    for name, target, old, wrong in [('ledger.csv',936,'energy_close','15'),
        ('events.csv',18,'food','0'),('crew.csv',128,'home','H01'),('modules.csv',62,'sol','990')]:
        clone = payload['files'].copy()
        rows = list(csv.reader(io.StringIO(clone[name])))
        col = rows[0].index(old)
        need(rows[target][col]!=wrong,'Negative control did not change')
        rows[target][col] = wrong
        clone[name] = report.csv_text(rows)
        try:
            report.ledger_checks(state,clone)
        except ValueError as exc:
            rejected.append(dict(filename=name,row=target,field=old,message=str(exc)))
        else:
            raise AssertionError('Negative control not detected '+name)
    return rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--html',required=True,type=Path)
    parser.add_argument('--qa',required=True,type=Path)
    parser.add_argument('--browser',action='store_true')
    args = parser.parse_args()
    out = args.qa.resolve()
    need(out!=ROOT and not any(d==out or d in out.parents for d in (ROOT/'data',ROOT/'evidence')),
         'Choose a dedicated scratch directory')
    out.mkdir(parents=True,exist_ok=True)
    html = args.html.read_bytes()
    fresh,source = report.build()
    need(html==fresh,'Report differs from deterministic rebuild')
    raw = html.decode()
    island = re.findall(r'<script id="dataset" type="application/json">(.*?)</script>',raw,re.S)
    need(len(island)==1 and '<' not in island[0],'Missing or unsafe JSON')
    data = json.loads(island[0])
    need(data['files']==source['files'],'Payload mismatch')
    need(not re.search(r'<(?:script|img|audio|link|iframe|video|object)\b[^>]*\b(?:href|src)\s*=',raw,re.I),
         'External resource declaration')
    need(not re.search(r'(?i)(?:[\\/](?:Users|home|private[\\/]var[\\/]folders)[\\/]|file:[\\/]{2})',raw),'Local path included in deliverable')
    need('connect-src \'none\'' in raw,'Network policy')
    need(len(data['sources'])==51 and sum(len(d['links']) for d in data['sources'])==75,'Sources roster')
    checks = dict(sha256=sha(html),bytes=len(html),deterministic=True,sources=len(data['sources']),
                  inputFiles=len(data['fingerprints']),csvByteMatches={})
    for filename in ['ledger.csv','modules.csv','crew.csv','events.csv','cargo.csv']:
        original = ROOT/(report.EVIDENCE if filename=='cargo.csv' else 'data')/filename
        need(original.read_bytes()==data['files'][filename].encode(),'Embedded raw bytes '+filename)
        checks['csvByteMatches'][filename]=sha(original.read_bytes())
    for name,raw_csv in data['files'].items():
        need(sha(raw_csv.encode())==data['fileHashes'][name],name)
    state = json.loads((ROOT/'data/state.json').read_bytes())
    checks['cargo']=validate_cargo(read_csv(data['files']['whole-batches.csv']),state)
    checks['water']=validate_water(read_csv(data['files']['water-bounds.csv']))
    checks['rejectedInMemoryChanges']=negatives(data,state)
    if args.browser:
        subprocess.run(['node',str(ROOT/'analysis/report-browser.mjs'),str(args.html.resolve()),str(out)],check=True)
        browser = json.loads((out/'browser-qa.json').read_bytes())
        need(browser['passed'] and browser['sha256']==checks['sha256'],'Browser run for another artifact')
        checks['browserEvidence']='browser-qa.json'
    checks['passed']=True
    result=out/'report-check.json'
    result.write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:checks[k] for k in ['passed','bytes','sha256','cargo','water']}))


if __name__=='__main__':
    main()
