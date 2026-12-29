"""Build an offline receipt from versioned evidence using Python 3.9+."""
import argparse,hashlib,json,re,zipfile
from pathlib import Path as P
SELF=P(__file__).resolve().parent
BASE=SELF.parents[2]
E=BASE/'evidence/release'
INV=E/'delivery/inventory'
READ=E/'receipt'
EXPECTED='b767c4dd7f9191fdd981ccb333e4e59c2cc50eaf9eb09e923b2dfbecc9d7f32f'
GROUPS=('start','movies','editing','research','source','master','clean','all')
def digest(b):return hashlib.sha256(b).hexdigest()
def row(name,b,g):return dict(p=name,b=len(b),h=digest(b),g=g)
def convert(x):return dict(p=x['path'],b=x['bytes'],h=x['sha256'],g=x['group'])
def read():
    assert __debug__
    cd=(INV/'red-day-catalog.json').read_bytes()
    d=json.loads(cd)
    manifest=(INV/'archive.sha256').read_bytes()
    assert d['tag']=='v1.0.0' and d['checksum']==digest(manifest)==EXPECTED
    assert digest(cd)=='026013fba52f685c57971e15cec182a9eb91c8738a66883f4e982aef47eadc3e'
    originals=json.loads((READ/'packing/archive-600.json').read_bytes())
    assert len(originals)==600 and [x['line']for x in originals]==list(range(1,601))
    archive=[convert(x)for x in originals]
    assert manifest==''.join(q['h']+'  '+q['p']+'\n'for q in archive).encode()
    assert sum(q['b']for q in archive)==29432023359
    lookup={x['p']:x for x in archive}
    assert len(lookup)==600
    groups={}
    for g in GROUPS:
        selected=[x for x in d['items'] if g=='all' or x['group']==g or (g in ('master','clean')and x['group']=='shared')]
        names=[x['path']for x in selected]
        groups[g]=dict(size=sum(x['bytes'] for x in selected),files=len(selected),parts=sum(len(x.get('parts',[x]))for x in selected))
        if g not in ('all','master','clean'):groups[g]['select']=names
    assets=[]
    for item in d['items']:
        q=convert(item)
        if q['g']!='index':
            assert q==lookup[q['p']]
        if 'parts' in item:
            assert sum(p['bytes']for p in item['parts'])==item['bytes']
            assets.extend(dict(p=p['name'],b=p['bytes'],h=p['sha256'],g=q['g'],to=q['p'])for p in item['parts'])
        else:assets.append(dict(q,p=P(q['p']).name))
    assert len(assets)==208 and len(d['items'])==147 and sum(x['b']for x in assets)==29391181789
    tool=(INV/'red-day-resume.zip').read_bytes()
    assert digest(tool)=='893ed4365546baa93f9b9309344c46af1bfad1040601907544763b5dc2d3b692'
    with zipfile.ZipFile(INV/'red-day-resume.zip')as z:
        restore=z.read('SOL1000-restore/restore-release.py')
        assert z.read('SOL1000-restore/red-day-catalog.json')==cd
    transfer=(INV/'transfer.sha256').read_bytes()
    assets.extend([row('red-day-resume.zip',tool,'tools'),row('red-day-catalog.json',cd,'tools'),row('restore-release.py',restore,'tools'),row('SHA256SUMS',transfer,'tools'),dict(lookup['接片与复算.zip'],p='red-day-kit.zip',g='extra')])
    assets.append(dict(p='red-day-start-r1.zip',g='old',b=210563017,h='07a16d74b38460435e49a825ca93df529a43c1f2270016a71838b3bfd6f82be4'))
    for k in json.loads((E/'native/tests/shipment.json').read_bytes())['assets']:
        assets.append(dict(p=k['name'],b=k['bytes'],h=k['sha256'],g='extra'))
    assert len(assets)==len({q['p']for q in assets})==216 and sum(q['b']for q in assets)==30037110914
    public={x['p']:x['h']for x in assets}
    assert all(public[r[66:]]==r[:64]for r in transfer.decode().splitlines())
    outer=json.loads((READ/'local.json').read_bytes())
    assert len(outer)==len({x['p']for x in outer})==45
    for x in outer:x['g']='desk'
    top={x['p']:x for x in outer}
    whole=[]
    for k,name,alt in [('master','赤昼-4K母版.mov','赤昼-4K换镜版.mov'),('clean','赤昼-4K剪辑底片.mov','赤昼-4K换镜底片.mov')]:
        proof=json.loads((E/('native/remount/'+k+'.json')).read_bytes())
        assert (top[name]['h'],top[alt]['h'],top[alt]['b'])==(proof['source'],proof['sha256'],proof['bytes'])
        whole.extend([dict(top[name],g='original'),dict(top[alt],g='remount')])
    for x in archive+outer+assets:
        assert re.fullmatch('[0-9a-f]{64}',x['h'])and type(x['b'])is int and x['b']>=0
        assert x['p']==P(x['p']).as_posix()and '..'not in P(x['p']).parts and not P(x['p']).is_absolute()and not set('\\:"<>?*|\0').intersection(x['p'])
    return dict(schema=1,archive=archive,seal=row('SHA256SUMS',manifest,'seal'),assets=assets,outer=outer,whole=whole,groups=groups)
def literal(s):
    return json.dumps(s,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
def assemble(mode):
    m=read()
    m['local']=mode=='local'
    if not m['local']:m['outer']=[]
    html=(SELF/'receipt.html.in').read_text(encoding='utf-8')
    for key,b in [('MODEL',literal(m)),('WORKER',literal((SELF/'worker/worker.js').read_text(encoding='utf-8'))),('JS',(SELF/'reader.js').read_text(encoding='utf-8'))]:
        token='@@'+key+'@@'
        assert html.count(token)==1 and '</script'not in b.lower()
        html=html.replace(token,b)
    assert html.count('</script>')==1 and '@@MODEL@@'not in html
    return html.encode()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['local','public'])
    p.add_argument('output',type=P)
    p.add_argument('--check',action='store_true')
    a=p.parse_args()
    b=assemble(a.mode)
    if a.check:
        if b!=a.output.read_bytes():raise SystemExit('receipt is not identical')
    else:
        with a.output.open('xb')as f:f.write(b)
    print(a.mode,len(b),digest(b))
