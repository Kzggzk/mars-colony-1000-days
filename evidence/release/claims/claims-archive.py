#!/usr/bin/env python3
"""Build current claims, replay the historic subtitle clock and exercise probes in isolated copies."""
import argparse,csv,hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
def digest(b):return hashlib.sha256(b).hexdigest()
def need(ok,what):
    if not ok:raise ValueError(str(what))
def get(p):return json.loads(p.read_bytes())
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def run(root,out,*opts):
    subprocess.run([sys.executable,'-B',str(HERE/'claims-audit.py'),str(root),str(out),*opts],check=True)
    return get(out/'claims.json')
def changed(one,two):return sorted(k for k in set(one)|set(two) if one.get(k)!=two.get(k))
def main():
    args=argparse.ArgumentParser()
    args.add_argument('project',type=Path);args.add_argument('output',type=Path)
    p=args.parse_args();root=p.project.resolve();out=p.output.resolve()
    need(root not in (out,*out.parents),'Use output outside the project to isolate historical replay')
    current=run(root,out)
    label='film/reading.json';voice='film/voice.json'
    orig=get(root/'evidence/milestones/1000/integrity.json')['sourceSha256']
    latest=(root/label).read_bytes()
    need(latest.count(b'2205,2256')==1,'P02 reading start')
    previous=latest.replace(b'2205,2256',b'2211,2262')
    need(digest(previous)==orig[label] and current['sourceHashes'][voice]==orig[voice],'Historical input hash')
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        base=Path(scratch)
        files=set(current['sourceHashes'])
        for row in current['milestoneTables']['archiveDependencies']:
            files.update(f"evidence/milestones/{row['through']:04}/{file}"for file in row['links'])
        for f in sorted(files):
            need(not Path(f).is_absolute()and '..'not in Path(f).parts,'Unexpected input path')
            if not (root/f).is_file():continue
            (base/f).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(root/f,base/f)
        (base/label).write_bytes(previous)
        old_dir=out/'history-p01'
        old=run(base,old_dir)
        (old_dir/'reading.json').write_bytes(previous)
        need(changed(old['sourceHashes'],current['sourceHashes'])==[label] and changed(old['outputHashes'],current['outputHashes'])==['narration-scope.tsv'],'Changed dependencies')
        need(changed(old,current)==['film','outputHashes','sourceHashes']and changed(old['film'],current['film'])==['overlaps'],'Unexpected result drift')
        overlap=old['film']['overlaps']
        need(len(overlap)==1 and (overlap[0]['start'],overlap[0]['endInclusive'],overlap[0]['sol'])==(2256,2261,637)and not current['film']['overlaps'],'Overrun range')
        def captions(folder):
            with (folder/'narration-scope.tsv').open(encoding='utf-8-sig')as handle:
                return {int(r['字幕段']):r for r in csv.DictReader(handle,delimiter='\t')}
        need(changed(captions(out),captions(old_dir))==[21],'Only caption 21 may change')
        (base/label).write_bytes(latest)
        tests=[]
        for rate,count,factor in [('0.91012',24,'1'),('0.91013',128,'0')]:
            report=run(base,Path(scratch)/'probe','--trial-rate',rate,'--resident-count',str(count),'--harvest-factor',factor)
            need(changed(current,report)==['probe'],'Changing probes must preserve all reference results')
            tests.append(report['probe'])
        low,high=tests
        need(low['water']['firstShortfallSol']==1000 and abs(low['water']['netMakeupShortfallKg']-2.2848)<1e-8 and low['food']['fullDays'] is None,'Lower neighbor and zero net')
        need(high['water']['firstShortfallSol']is None and abs(high['water']['closeKg']-5.7248)<1e-8 and high['food']['fullDays']==78,'Upper neighbor and no harvest')
        # Exercise a change in exported day data. The direct CSV comparison must reject it.
        data=get(base/'data/state.json');data['days'][636]['ledger']['energy']['close']+=1
        (base/'data/state.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        bad=subprocess.run([sys.executable,'-B',str(HERE/'claims-audit.py'),str(base),str(base/'bad')],capture_output=True,text=True)
        error=bad.stderr.strip().splitlines()[-1] if bad.stderr else ''
        need(bad.returncode and 'energy'in error.lower() and '637'in error,'Incorrect failure '+error)
        summary=dict(schema='claims-clock-replay-v1',note='历史输入按唯一一处改动复原，并以原始千日验收哈希复核。历史报告为同算法重算，未冒充首轮报告。',source=label,
            beforeSha256=digest(previous),afterSha256=digest(latest),unchangedVoiceSha256=orig[voice],unchangedOtherInputs=len(files)-1,
            inputHashesCompared=len(current['sourceHashes']),onlyChangedSubtitle=21,before=overlap,after=current['film']['overlaps'],
            beforeReportSha256=digest((old_dir/'claims.json').read_bytes()),afterReportSha256=digest((out/'claims.json').read_bytes()),
            ratesAndFood=tests,negativeControl=dict(change='Sol 637 日末储电 +1 kWh，仅在副本修改 state.json',detected=True,error=error),
            scriptSha256=digest(Path(__file__).read_bytes()))
        save(out/'archive.json',summary)
if __name__=='__main__':main()
