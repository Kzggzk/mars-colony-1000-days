#!/usr/bin/env python3
"""Check saved formulas, cached values and an optional un-cached Calc replay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET

sys.dont_write_bytecode = True
from build import BASE, SOURCE, OUTPUT, generate, run, P
from ods import MIME, NS, col, of, write_ods

def key(prefix, local):
    return '{' + NS[prefix] + '}' + local

def read_rows(stream):
    """Read only real data rows. Do not expand Calc's padded blank ranges."""
    tbl, row, cell = [key('table', name) for name in ('table','table-row','table-cell')]
    for kind,x in ET.iterparse(stream, events=('start','end')):
        if kind == 'start' and x.tag == tbl:
            name = x.attrib[key('table','name')]
            number = 0
        if kind != 'end' or x.tag != row: continue
        number += 1
        cells = {}
        j = 0
        for c in x:
            if c.tag != cell: continue
            j += 1
            value = c.attrib.get(key('office','value'))
            f = c.attrib.get(key('table','formula'),'')
            typ = c.attrib.get(key('office','value-type'))
            if value is not None:
                value = float(value)
            elif typ == 'string' or f:
                value = c.attrib.get(key('office','string-value'),''.join(c.itertext()).strip())
            a = c.find('.//' + key('text','a'))
            href = '' if a is None else a.attrib.get(key('xlink','href'),'')
            copies = int(c.attrib.get(key('table','number-columns-repeated'),'1'))
            if f or value is not None:
                for k in range(min(100,copies)):
                    cells[j+k] = (value, f, href)
            j += copies-1
        if cells: yield name,number,cells
        number += int(x.attrib.get(key('table','number-rows-repeated'),'1'))-1
        x.clear()

def inspect(stream, expected, original=False, links=False):
    lookup = {s.name:s for s in expected}
    seen, samples = [], {}
    checked, largest, mismatches = 0, 0, []
    seen_cells = set()
    for name,i,cells in read_rows(stream):
        if name not in seen: seen.append(name)
        assert name in lookup and i <= len(lookup[name].rows), (name,i)
        exp = lookup[name].rows[i-1][0]
        for j,(actual,formula,link) in cells.items():
            addr = f'{name}!{col(j)}{i}'
            if j > len(exp) or not exp[j-1]:
                if actual: mismatches.append((addr,'unexpected',actual))
                continue
            entry = exp[j-1]
            if original and entry.expr:
                assert formula == of(entry.expr), (addr,formula,entry.expr)
            if links and entry.link: assert entry.link == link, (addr,link)
            if entry.expr and not formula: mismatches.append((addr,'lost formula',actual))
            if not entry.expr and not original: continue
            if entry.expr: checked += 1
            seen_cells.add((name,i,j))
            if isinstance(entry.value,(int,float)) and isinstance(actual,(int,float)):
                err = abs(actual-entry.value)
                largest = max(largest,err)
                if not err <= P[47]: mismatches.append((addr,actual,entry.value))
            elif actual != entry.value: mismatches.append((addr,actual,entry.value))
            if addr in ('简报!F20','简报!I20','简报!D20',f'差异!K{len(lookup["差异"].rows)}','简报!G20','简报!I6'):
                samples[addr] = actual
    assert seen == list(lookup), seen
    for sheet in expected:
        for i,(row,_) in enumerate(sheet.rows,1):
            for j,c in enumerate(row,1):
                if c and (c.expr or (original and c.value!='')) and (sheet.name,i,j) not in seen_cells:
                    mismatches.append((sheet.name + '!' + col(j) + str(i),'missing',c.value))
    if mismatches:
        raise ValueError(f'{len(mismatches)} cell mismatches. First 10: {mismatches[:10]}')
    return {'formulas':checked, 'maxAbsError':largest, 'summary':samples}

def manual_change(path, tables, value, label):
    knob = tables[2].rows[5][0][2]
    if label == 'missingBase': knob = tables[2].rows[6][0][2]
    if label == 'tamperedReference':
        knob = tables[-2].rows[5][0][13]  # First opening O2 value, original!N6
        value = knob.value + 1

    saved = knob.value
    knob.value = value
    write_ods(path,tables,True)
    knob.value = saved

def calc_replay(state,tables,directory,edges=False):
    exe = shutil.which('soffice') or shutil.which('libreoffice')
    if not exe: raise RuntimeError('LibreOffice (soffice) must be on PATH for --calc')
    with tempfile.TemporaryDirectory(prefix='sheet-replay-',dir=directory) as tmp:
        work = Path(tmp).resolve()
        which = {'baseline':P[6]}
        if edges:
            which.update({'equal':P[7],'zero':0,'one':1,'blank':'','invalid':1.01,'missingBase':'','tamperedReference':0})
        for label,r in which.items():
            manual_change(work / (label+'.ods'), tables, r, label)
        env = {**os.environ, 'HOME':str(work), 'TMPDIR':str(work), 'XDG_CACHE_HOME':str(work)}
        cmd = [exe, '-env:UserInstallation=' + (work/'profile').as_uri(), '--headless']
        info = subprocess.run(cmd+['--version'], env=env, text=True, capture_output=True, check=True, timeout=90)
        proc = subprocess.run(cmd+['--convert-to', 'fods', '--outdir', str(work)]
                              + [str(work / (label+'.ods')) for label in which],
                              env=env, text=True, capture_output=True, timeout=600)
        if proc.returncode:
            raise RuntimeError(proc.stderr[-650:])
        result = {'engine':info.stdout.strip(), 'variants':{}}
        for label,r in which.items():
            file = work / (label+'.fods')
            if not file.is_file():
                raise RuntimeError(f'No calculated {label} sheet. {proc.stderr[-600:]}')
            with file.open('rb') as stream:
                if label == 'baseline':
                    metrics = inspect(stream,tables)
                elif label == 'tamperedReference':
                    checked = [(i,cells[10][0],cells[11][0]) for name,i,cells in read_rows(stream)
                               if name=='差异' and i >= 6]
                    assert len(checked) == len(state['days'])
                    assert checked[0] == (6,'异常',1), checked[0]
                    assert all(s=='一致' and c==1 for _,s,c in checked[1:]), checked[-3:]
                    metrics = {'anomalousDays':checked[-1][2], 'firstSol':checked[0][1]}
                else:
                    cells = next(cells for name,i,cells in read_rows(stream) if name=='简报' and i==20)
                    values = {col(k):v[0] for k,v in cells.items() if k >= 3}
                    if label in ('blank','invalid','missingBase'):
                        assert set(values.values()) == {'缺参数'}, (label,values)
                    else:
                        check = run(state,rate=r)
                        trial = check[-1]
                        first = next((d['sol'] for d in check if max(d['cumulative'].values())>P[47]),'无')
                        target = {'C':r,'D':sum(d['ledger']['water']['produced'] for d in check),
                                  'E':min(d['ledger']['water']['close'] for d in check),
                                  'F':trial['cumulative']['water'],
                                  'G':sum(d['ledger']['energy']['demand'] for d in check),
                                  'H':trial['cumulative']['energy'],'I':first,'J':trial['ledger']['water']['close']}
                        for k,v in target.items():
                            if isinstance(v,str): assert v == values[k], (label,k,v,values[k])
                            else: assert abs(v-values[k]) <= P[47], (label,k,v,values[k])
                    metrics = {'briefingRow20':values}
            result['variants'][label] = metrics
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--calc',action='store_true',help='Force an independent LibreOffice recalculation with no caches.')
    p.add_argument('--edges',action='store_true',help='Also check bounds, missing values and an intentionally modified JS reference.')
    p.add_argument('--workdir',type=Path,default=BASE,help='Temporary directory parent for isolated Calc profiles.')
    args=p.parse_args()
    data=SOURCE.read_bytes()
    state=json.loads(data)
    tables=generate(state)
    with zipfile.ZipFile(OUTPUT) as book:
        assert book.namelist()[0]=='mimetype' and book.read('mimetype')==MIME.encode() and book.testzip() is None
        with book.open('content.xml') as stream:
            report={'through':len(state['days']), 'tabs':len(tables),
                    'sourceSha256':hashlib.sha256(data).hexdigest(),
                    'workbookSha256':hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
                    'saved':inspect(stream,tables,original=True,links=True)}
    if args.calc or args.edges:
        report['recalculated']=calc_replay(state,tables,args.workdir,args.edges)
    print(json.dumps(report,ensure_ascii=False, indent=2))

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Do not disable checks with python -O.')
    main()
