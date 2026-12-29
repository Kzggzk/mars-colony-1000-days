"""Check two source ledger rows, the on-screen evidence, and the delivered image receipts."""
import csv,hashlib,json,sys
from decimal import Decimal as D
from pathlib import Path
root,evidence=Path(sys.argv[1]),Path(sys.argv[2] if len(sys.argv)>2 else '.')
def fingerprint(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def record(k):
    return json.loads((evidence/(k+'.json')).read_text(encoding='utf8'))
def require(condition,label):
    if not condition:raise ValueError(label)
def image(row):
    if 'capture' not in row:return 0
    name=row['capture']
    require(name==Path(name).name and name.endswith('.jpg') and fingerprint(evidence/name)==row['imageSHA256'],name)
    return 1
portal=fingerprint(root/'index.html')
require(portal==record('extraction')['entryPage'],'input mismatch')
rows=[];images=0
for name,day,field,expected in [('desktop',636,'energy','5302.7555'),('phone',872,'food','11061.0143')]:
    rec=record(name)
    require(rec['portalSHA256']==portal and rec['completed'] and rec['offline'] and not rec['httpRequests'] and not rec['errors'],name)
    for obj in rec['resources'].values():
        rel=Path(obj['rel'])
        require(not rel.is_absolute() and '..' not in rel.parts and fingerprint(root/rel)==obj['sha256'],obj['rel'])
    for shot in rec['evidence']:images+=image(shot)
    with (root/rec['resources']['csv']['rel']).open(encoding='utf-8-sig',newline='') as file:
        row,=[q for q in csv.DictReader(file) if int(q['sol'])==day]
    subset={k:row[field+'_'+k] for k in 'open delivered produced recycled used loss spill close'.split()}
    amount=sum(D(subset[x]) for x in ('open','delivered','produced','recycled'))-sum(D(subset[x]) for x in ('used','loss','spill'))
    close=D(subset['close']);require(abs(amount-close)<D('0.00000001') and format(close,'.4f')==expected,'source day '+str(day))
    shown=next(r for r in rec['evidence'] if r['key']=='ledger')['visibleSignals']
    require(format(close,',.4f') in shown,'ledger screen')
    rows.append(dict(sol=day,ledger=field,raw=subset,fromFlows=str(amount),asDisplayed=format(close,',.4f')))
narrow=record('narrow')
require(narrow['portalSHA256']==portal and not narrow['httpRequests'],'narrow provenance')
for row in narrow.values():
    if isinstance(row,dict):images+=image(row)
print(json.dumps(dict(verifiedCaptures=images,checkedActualDays=rows),indent=2,ensure_ascii=False))
