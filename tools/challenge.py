#!/usr/bin/env python3
"""Mutation tests on in-memory copies of the first 100 sols. Never writes data."""
import argparse
import csv
import io
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import audit


def run(root):
    base = audit.audit(root,100)
    data = audit.prefix(audit.read(root/'data/state.json'),100)
    failures = {}
    def reject(label,call):
        try:
            call()
        except audit.AuditError as ex:
            failures[label]=str(ex)
        else:
            raise RuntimeError(f'Checker accepted corrupt data {label}')
    cases = {
        'duplicate sol':lambda s:s['days'][29].update(sol=29),
        'skipped day':lambda s:s['days'].pop(37),
        'event wrong landing pad':lambda s:s['events'][1].update(targets=['T01']),
        'event wrong mass':lambda s:s['events'][1].update(food=849),
        'event replayed':lambda s:s['days'][88].update(eventIds=['E02']),
        'initial stock forged':lambda s:s['days'][0]['ledger']['oxygen'].update(open=181),
        'negative inventory':lambda s:s['days'][6]['ledger']['water'].update(close=-1),
        'negative amount below tolerance':lambda s:s['days'][6]['ledger']['water'].update(loss=audit.D('-1e-9')),
        'invented shipment':lambda s:s['days'][86]['ledger']['food'].update(delivered=850),
        'unrecorded shortfall':lambda s:s['days'][87]['ledger']['water'].update(used=239),
        'wrong power split':lambda s:s['days'][39]['powerLoads'].update(greenhouse=0),
        'premature harvest':lambda s:s['days'][73].update(mature=1),
        'missing first harvest':lambda s:s['days'][74]['ledger']['food'].update(produced=0),
        'module online early':lambda s:s['days'][38]['active'].append('G01'),
        'duplicate module':lambda s:s['modules'].append(s['modules'][0]),
        'double bed':lambda s:s['crew'][4].update(home='T01'),
        'wrong event crew count':lambda s:s['crew'][4].update(event='E01'),
        'missing arrival':lambda s:s['days'][87]['arrivals'].pop(),
        'NaN':lambda s:s['days'][87].update(temp=audit.D('NaN')),
        'boolean as integer':lambda s:s['days'][0].update(sol=True),
    }
    for name,mutate in cases.items():
        broken = deepcopy(data)
        mutate(broken)
        reject(name, lambda:(audit.registers(broken),audit.account(broken,audit.BASERATE)))
    reader = Path.open
    for table,field in [('ledger','water_demand'),('ledger','margins_energy'),
                        ('crew','home'),('modules','type'),('events','description')]:
        path = root/f'data/{table}.csv'
        rows = list(csv.reader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
        rows[1][rows[0].index(field)]='-2'
        buf = io.StringIO()
        csv.writer(buf).writerows(rows)
        def replace(p,*args,**kwargs):
            if p==path:
                return io.StringIO(buf.getvalue())
            return reader(p,*args,**kwargs)
        with patch.object(Path,'open',replace):
            reject(f'{table}.csv/{field}',lambda:audit.verify_csv(root/'data',data,False))
    return dict(days=100,result='PASS',base=base['result'],checkerSha256=base['checkerSha256'],
                caught=len(failures),rejected=failures)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent.parent)
    print(json.dumps(run(parser.parse_args().root),ensure_ascii=False,indent=2))
