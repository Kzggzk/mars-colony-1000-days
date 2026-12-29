"""Rebuild both editions of the SOL 1000 evidence reader without changing either edition.
Usage: python3 -IBS editions.py ARCHIVE [--out NEW_FOLDER]
"""
import argparse, json, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seal import baseline, component, digest, need, sha, BASE
DUST='docs/DUST.md'
PAGE='赤昼-研究与反证.html'
OLD='611ad7908067569084985c79bbd797b2dfc5b224e9261b6bb483b7dfd2df3d69'
NEW='6851f40719eb08dc6c2f2613fbedd4cc112a4e477b08205119a2084825f0cceb'
NOW='b480e05da699190c62e1c2fb472f09715b93c81c2c27e5a5f70352725c95a2ed'
PAST='a42304dc7ef3b34bcf09b38b0f87e84c270ee11d'
HEAD='613cb53c0512df04dd1ce16c2a92846f26d250fc'
PREFIX='mars-colony-1000-days/'
def parse(raw):
    rows=re.findall(rb'<script id="dataset" type="application/json">(.*?)</script>',raw,re.S)
    need(len(rows)==1,'report payload missing')
    return json.loads(rows[0])
def new_file(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f: f.write(data)
    need(p.read_bytes()==data,'readback failed '+p.name)
def run(archive,out):
    original=baseline(archive)
    source=component(archive,'red-day-source.zip',original)
    lab=component(archive,'red-day-lab.zip',original)
    published=component(archive,PAGE,original).read_bytes()
    report=parse(published)
    fingerprints=report['fingerprints']
    need(len(fingerprints)==23 and fingerprints[DUST]==OLD,'source record')
    def produce(root):
        dest=root/PAGE
        result=subprocess.run([sys.executable,'-IBS','analysis/report.py','--output',PAGE],
            cwd=root,check=True,capture_output=True)
        m=json.loads(result.stdout)
        need(m['sha256']==digest(dest) and m['fingerprints']==len(fingerprints),'producer receipt')
        return dest.read_bytes()
    past=out/'original'
    current=out/'source'
    with zipfile.ZipFile(source) as src,zipfile.ZipFile(lab) as mini:
        need(len(src.namelist())==len(set(src.namelist())) and len(mini.namelist())==len(set(mini.namelist()))==12,'repeated names')
        def get(k):return src.read(PREFIX+k)
        dust=get(DUST)
        need(dust==component(archive,'research/'+DUST,original).read_bytes() and sha(dust)==NEW,'current DUST source')
        target=b'](../evidence/09/weather.json)'
        oldtarget=b'](sol-0900/weather.json)'
        need(dust.count(target)==1,'DUST reference count')
        old=dust.replace(target,oldtarget)
        need(sha(old)==OLD and old.replace(oldtarget,target)==dust,'unexplained difference')
        weather=get('evidence/09/weather.json')
        need(weather==component(archive,'research/evidence/09/weather.json',original).read_bytes(),'weather table')
        new_file(past/'docs/sol-0900/weather.json',weather)
        new_file(current/'evidence/09/weather.json',weather)
        for k,h in fingerprints.items():
            raw=get(k)
            need(sha(raw)==(NEW if k==DUST else h),'component mismatch '+k)
            new_file(current/k,raw)
            new_file(past/k,old if k==DUST else raw)
        samples={}
        for k in mini.namelist():
            if k.startswith('examples/'):
                name='analysis/samples/'+Path(k).name
                exact=get(name)
                need(k=='examples/'+Path(k).name and exact==mini.read(k),'sample differs '+k)
                samples[name]=sha(exact)
                new_file(current/name,exact)
        need(len(samples)==10 and get('analysis/scenario-lab.py')==mini.read('analysis/scenario-lab.py'),'scenario program')
        guide='analysis/LAB-GUIDE.md'
        prev,nxt=[s.decode('utf8').splitlines() for s in (mini.read(guide),get(guide))]
        diff=[i+1 for i,(a,b) in enumerate(zip(prev,nxt))if a!=b]
        need(len(prev)==len(nxt) and diff==[96],'unexpected laboratory guide changes')
        new_file(current/guide,get(guide))
        new_file(out/'lab-folder/analysis/LAB-GUIDE.md',mini.read(guide))
        for k in samples: new_file(out/'lab-folder'/k,get(k))
        for base in (current,out/'lab-folder'):
            links=re.findall(r'\]\(([^)]+)\)',(base/guide).read_text(encoding='utf8'))
            need(links==['samples/index.tsv','samples/receipt.json'] and all((base/'analysis'/k).is_file() for k in links),'sample links')
    a=produce(past)
    b=produce(current)
    need(a==published and sha(b)==NOW and a.count(OLD.encode())==1 and a.replace(OLD.encode(),NEW.encode())==b,'additional HTML changes')
    alt=parse(b)
    need(len(report['sources'])==51 and alt['sources']==report['sources'],'source cards')
    need(len(report['files'])==7 and alt['files']==report['files'],'CSV mismatch')
    for name,data in alt['files'].items():
        need(sha(data.encode())==alt['fileHashes'][name],'CSV digest '+name)
    rec=dict(status='PASS',inventory=BASE,sourceCommit=HEAD,originalDocumentCommit=PAST,
             published=sha(a),rebuiltCurrent=sha(b),inputsChecked=len(fingerprints),
             singleDifference=dict(file=DUST,original=OLD,source=NEW,referenceBefore=oldtarget.decode()[2:-1],
                                   referenceAfter=target.decode()[2:-1],linkTargetSHA256=sha(weather)),
             identicalSourceCards=len(report['sources']),identicalTables=alt['fileHashes'],
             sampleCopies=samples,guideOnlyLine=diff,originalDocumentRestored=True)
    new_file(out/'checks.json',(json.dumps(rec,indent=2,ensure_ascii=False)+'\n').encode('utf-8'))
    print('PASS · 2 份研究页，23 项输入，51 条资料卡，7 张表，10 个同版样例文件。仅风尘引文的链接变更。')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive',type=Path)
    ap.add_argument('--out',type=Path,help='Save both readers and mapped tables in a new directory.')
    a=ap.parse_args()
    src=a.archive.resolve(strict=True)
    if a.out:
        target=a.out.resolve()
        need(not target.is_relative_to(src) and not a.out.is_symlink(),'use a new directory outside the archive')
        target.mkdir(parents=True,exist_ok=False)
        run(src,target)
    else:
        with tempfile.TemporaryDirectory() as td: run(src,Path(td))
if __name__=='__main__':main()
