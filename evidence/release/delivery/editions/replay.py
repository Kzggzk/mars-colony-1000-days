"""Inspect the pinned supplementary kit and isolated history, then exercise the real rebuilding program.
python3 -IBS replay.py ARCHIVE KIT_ZIP LOCAL_REPO OLD_CHECKS_JSON > checks.json
"""
import sys, os, csv, io, re, html, hashlib, tempfile, json, subprocess, shutil
from pathlib import Path
from fractions import Fraction
from zipfile import ZipFile
if not __debug__:raise RuntimeError('Run without -O')
A,K,G,prior=map(lambda s:Path(s).resolve(),sys.argv[1:5])
here=Path(__file__).resolve().parent
Y='赤昼-研究与反证.html'; F='docs/DUST.md'; WEATHER='evidence/09/weather.json'; GUIDE='analysis/LAB-GUIDE.md'
kitbase='SOL1000-kit/';tree='mars-colony-1000-days/'
H=lambda b:hashlib.sha256(b).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for part in iter(lambda:f.read(1048576),b''):h.update(part)
    return h.hexdigest()
def manifest(b):
    entries=[s.split('  ',1)for s in b.decode().splitlines()]
    assert len(entries)==len({n for _,n in entries})
    return {n:h for h,n in entries}
def payload(b):return json.loads(re.search(rb'<script id="dataset" type="application/json">(.*?)</script>',b,re.S)[1])
def rows(raw):return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),delimiter='\t'))
env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','GIT_NO_LAZY_FETCH':'1','GIT_CONFIG_GLOBAL':os.devnull,'GIT_CONFIG_NOSYSTEM':'1','GIT_ALLOW_PROTOCOL':'file','TMPDIR':str(here)}
def git(*args):
    return subprocess.check_output(['git','--no-pager','-C',str(G),*args],env=env)
def blob(rev,key):return git('cat-file','blob',rev+':'+key)
refs=[git('rev-parse','--verify',r+'^{commit}').decode().strip()for r in ('a42304d','04ad971','613cb53')]
past,guide,source=refs
raw=(A/'SHA256SUMS').read_bytes()
index=manifest(raw);original=b''.join(raw.splitlines(keepends=True)[:599]);base=H(original)
assert len(index)==600 and list(index)[-1]=='接片与复算.zip'
assert base=='f915e44669ddcd7d2e6b25af0dcffbc8d572004df59938ea1b031eabfc7fa147'
pin='a39e3e09dbe934b75a89fdaca41dc0d1e033f7322d8252f2ea155e60114c30d6'
assert sha(prior)=='1ff64eff3cb65a4b2b3375c11601a9c1767ea366e3afc5fcfeb71a09f9d4dcdb'
oldChecks=json.loads(prior.read_bytes())
assert oldChecks['inventory']['kitSHA']=='c3f18f0183fcce61e97a290d5f673f902adaa37e6e3a37045fc4ddc244c0e512'
assert oldChecks['status']=='PASS' and oldChecks['inventory']['prior599SHA']==base
assert H(raw)=='b767c4dd7f9191fdd981ccb333e4e59c2cc50eaf9eb09e923b2dfbecc9d7f32f'
assert refs==oldChecks['git']
assert index['接片与复算.zip']==sha(K)==sha(A/'接片与复算.zip')==pin
checkNames=['red-day-source.zip','red-day-lab.zip',Y,'research/'+F,'research/'+WEATHER,'接片与复算.zip']
for k in checkNames:assert sha(A/k)==index[k]
report=dict(inventory=dict(prior599SHA=base,entries=len(index),kitSHA=pin,manifestSHA=H(raw),checkedOuter=checkNames.copy()),git=refs,python=sys.version.split()[0],negative=[])
old,new=blob(past,F),blob(source,F);assert new==blob(guide,F)==(A/'research'/F).read_bytes()
before,after=[re.search(rb'\]\(([^)]*weather\.json)\)',b)[1] for b in [old,new]]
assert old.count(before)==1 and old.replace(before,after)==new
assert before==b'sol-0900/weather.json' and after==b'../evidence/09/weather.json'
assert not git('ls-tree',past,'--','docs/'+before.decode())
assert all(blob(rev,WEATHER)==(A/'research'/WEATHER).read_bytes()for rev in refs)
assert [i for i,(x,y) in enumerate(zip(old.splitlines(),new.splitlines()),1) if x!=y]==[51]
report['history']=dict(changedLine=51,old=H(old),new=H(new),oldTargetExistedInGit=False,oldHref=before.decode(),newHref=after.decode(),table=WEATHER,tableSHA=H(blob(past,WEATHER)))
issued=(A/Y).read_bytes();D=payload(issued)
assert issued==blob(guide,'demo/'+Y)==blob(source,'demo/'+Y)
assert len(D['fingerprints'])==23 and D['fingerprints'][F]==H(old)
assert [k for k,v in D['fingerprints'].items() if H(blob(guide,k))!=v]==[F]
assert [k for k,v in D['fingerprints'].items() if H(blob(source,k))!=v]==[F]
entry=json.loads(re.search(r'const M=(.*);',(A/'index.html').read_text('utf8'))[1])
page=(A/'赤昼-一页查证.html').read_text('utf8')
for name in ['index.html','赤昼-一页查证.html','research/evidence/milestones/1000/brief.md']:
    assert sha(A/name)==index[name]
    report['inventory']['checkedOuter'].append(name)
assert set(re.findall(r'/blob/([0-9a-f]{40})/',page))=={guide}
count=0
for claim in entry['claims']:
    path=claim['proof'];b=blob(guide,path)
    assert b==(A/'research'/path).read_bytes()==blob(source,path) and H(b)==claim['head']
    segment=re.search('<article id="'+claim['k']+'"[^>]*>(.*?)</article>',page,re.S)[1]
    links=[[int(n),html.unescape(v)] for n,v in re.findall('<p><b>L([0-9]+)</b>　(.*?)</p>',segment,re.S)]
    assert links==claim['evidence']
    for n,v in links:
        assert b.decode().splitlines()[n-1]==v
        count+=1
assert count==28
report['onePage']=dict(gitPin=guide,claims=len(entry['claims']),verifiedLines=count)
with tempfile.TemporaryDirectory(dir=here) as td,ZipFile(K) as kit,ZipFile(A/'red-day-source.zip') as src,ZipFile(A/'red-day-lab.zip') as lab:
    w=Path(td);basekit=w/'kit';targets=w/'readers';fake=w/'trial';fake.mkdir()
    assert src.comment.decode()==source
    assert len(set(kit.namelist()))==len(kit.namelist())==41
    inside=manifest(kit.read(kitbase+'SHA256SUMS'))
    assert set(kit.namelist())=={kitbase+n for n in [*inside,'SHA256SUMS']}
    for name in [*inside,'SHA256SUMS']:
        p=basekit/name
        assert p.resolve().is_relative_to(basekit)
        data=kit.read(kitbase+name)
        if name in inside:assert H(data)==inside[name]
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    report['inventory']['kitFilesChecked']=len(inside)
    def run(script,*args,why=None,match=None):
        task=subprocess.run([sys.executable,'-IBS',basekit/script,*args],cwd=w,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        if why:
            assert task.returncode!=0 and match in task.stderr,(why,task.returncode,task.stderr[-180:])
            report['negative'].append(dict(probe=why,exit=task.returncode,rejection=match))
        else:assert task.returncode==0,task.stderr
        return task.stdout
    run('check-kit.py');run('editions.py',A,'--out',targets)
    sample=json.loads(run('timing.py',basekit/'take/compare.mp4'))
    assert sample['sha256']==inside['take/compare.mp4']
    assert sample['movieTicks']==4*sample['timeScale']
    assert sample['tracks']['vide']['packets']==96
    assert sample['tracks']['vide']['framesPerSecond']==24
    assert all(sample['tracks'][track]['visibleTicks']==192000 for track in ('vide','soun'))
    report['previewTimingOnly']=sample
    report['inputKitResearch']={k:h for k,h in inside.items()if k.startswith('research/') or k=='editions.py'}
    assert len(inside)==40

    receipt=(targets/'checks.json').read_bytes()
    assert receipt==(basekit/'research/editions.json').read_bytes()
    checks=json.loads(receipt);assert checks['inventory']==base and checks['sourceCommit']==source and checks['originalDocumentCommit']==past
    versions=[targets/name for name in ('original','source')]
    originalDoc,currentDoc=[(v/Y).read_bytes()for v in versions]
    assert originalDoc==issued and issued.count(H(old).encode())==1 and issued.replace(H(old).encode(),H(new).encode())==currentDoc
    both=[payload(b) for b in (originalDoc,currentDoc)]
    for version,doc,href,pkg in zip(versions,[old,new],[before,after],both):
        assert (version/F).read_bytes()==doc
        local=[q for q in re.findall(r'\]\(([^)]+)\)',doc.decode())if not q.startswith(('http://','https://','#'))]
        for q in local:
            target=((version/F).parent/q).resolve()
            assert target.is_relative_to(version) and target.is_file(),q
        assert len(local)==4
        resolved=((version/F).parent/href.decode()).resolve()
        assert resolved.is_relative_to(version) and resolved.read_bytes()==blob(past,WEATHER)
        for k,v in pkg['fingerprints'].items():
            assert sha(version/k)==v
            if k!=F:assert (version/k).read_bytes()==src.read(tree+k)==blob(source,k)
        assert len(pkg['sources'])==51 and len(pkg['files'])==7
        assert all(H(v.encode())==pkg['fileHashes'][n] for n,v in pkg['files'].items())
    delta=[k for k in D if both[0][k]!=both[1][k]]
    assert delta==['fingerprints']
    report['readers']=dict(originalHTML=H(issued),currentHTML=H(currentDoc),onlyPayloadDifference=delta,receiptMatches=True,sources=51,csv=7,inputs=23,weatherRestoredInBoth=True,localDocumentLinksPerVersion=4)
    left=targets/'lab-folder';right=targets/'source'
    guides=[(v/GUIDE).read_bytes()for v in (left,right)]
    assert guides==[lab.read(GUIDE),blob(source,GUIDE)]
    diff=[i for i,(x,y) in enumerate(zip(*[b.splitlines()for b in guides]),1)if x!=y]
    assert diff==[96] and len(guides[0].splitlines())==len(guides[1].splitlines())
    for sub in ['index.tsv','receipt.json']:
        assert 'analysis/samples/'+sub not in lab.namelist()
        assert all(('](samples/'+sub+')').encode() in v for v in guides)
    examples=[n for n in lab.namelist()if n.startswith('examples/')]
    assert len(examples)==10
    for n in examples:
        path=n.replace('examples/','analysis/samples/')
        assert lab.read(n)==(left/path).read_bytes()==(right/path).read_bytes()==blob(source,path)
    report['lab']=dict(originalArchiveGuideBrokenLinks=2,linksRestoredPerCopy=2,differentGuideLines=diff,identicalExamples=len(examples))
    # Two old labels remain in the frozen base. Validate the clarifications against the packaged examples.
    simple=(A/'赤昼-一页查证.html').read_text('utf8')
    assert '91.012% 时缺水 2.2848 kg' in simple
    assert '[逐日曲线](cargo.csv)' in (A/'research/evidence/milestones/1000/brief.md').read_text('utf8')
    assert len(list(csv.DictReader(io.StringIO(D['files']['cargo.csv']))))==10
    hand=(basekit/'README.md').read_text('utf8');entry=(basekit/'index.html').read_text('utf8')
    for token in ('净补水缺口','25.4206 kg','2.2848 kg','analysis/samples/cargo-E16-0.tsv','cargo.csv'):
        assert token in hand and token in entry
    assert '10 批汇总' in hand and '按批汇总' in entry
    cargoRows=rows(lab.read('examples/cargo-E16-0.tsv'))
    assert len(cargoRows)==1000
    missed=[int(d['Sol']) for d in cargoRows if Fraction(d['当日毛欠供'])>0]
    assert missed==list(range(958,967))
    lost=sum(Fraction(d['当日毛欠供'])for d in cargoRows)
    assert lost==Fraction('475.707609051475')
    s=rows(lab.read('examples/water-91.012.tsv'))[-1];net=Fraction(s['净补水缺口_kg']);gross=net/(1-Fraction('0.91012'))
    assert net==Fraction('2.2848') and gross==Fraction(2720,107) and abs(gross-Fraction(s['当日毛欠供']))<Fraction('1e-10')
    report['labels']=dict(originalLabelsRetained=True,clarifiedIn=['README.md','index.html'],cargoBatchRows=10,dailyRows=len(cargoRows),actualMissDays=missed,foodKg=str(lost),waterGrossKg=str(gross),waterNetKg=str(net))
    # Negative controls. Mutate fresh regular copies only; no symlinks or hardlinks.
    def flip(file):
        with file.open('r+b') as f:
            bit=f.read(1);f.seek(0);f.write(bytes([bit[0]^1]))
    victim=basekit/'research/editions.json';flip(victim)
    run('check-kit.py',why='kit-receipt-byte',match='different file research/editions.json')
    flip(victim);run('check-kit.py')
    (fake/'SHA256SUMS').write_bytes(raw);flip(fake/'SHA256SUMS')
    run('editions.py',fake,why='base-row-invalid-character',match='invalid row')
    (fake/'SHA256SUMS').write_bytes(b'0'+raw[1:])
    run('editions.py',fake,why='base-manifest-byte',match='unrecognized base edition')
    (fake/'SHA256SUMS').write_bytes(raw);(fake/'接片与复算.zip').write_bytes(b'incomplete')
    run('editions.py',fake,why='kit-missing-tail',match='unverified addendum')
    (fake/'接片与复算.zip').unlink();(fake/'SHA256SUMS').write_bytes(original)
    for name in checkNames[:5]:
        item=fake/name;item.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(A/name,item);flip(item)
        run('editions.py',fake,why='component-byte '+name,match='different or missing component '+name)
        flip(item);assert sha(item)==index[name]
    run('editions.py',fake)
    report['validAgainAfterRepair']=True
sameKeys=['git','history','onePage','readers','lab','labels','negative','validAgainAfterRepair']
assert all(report[k]==oldChecks[k] for k in sameKeys)
assert len(report['negative'])==9 and all(t['exit']!=0 for t in report['negative'])
report['comparison']=dict(previousReceipt=sha(prior),previousKit=oldChecks['inventory']['kitSHA'],sameResultBlocks=sameKeys,
    priorInputsUnchanged=oldChecks['inventory']['prior599SHA']==base,rejected=len(report['negative']))
report['status']='PASS'
print(json.dumps(report,ensure_ascii=False,indent=2))
