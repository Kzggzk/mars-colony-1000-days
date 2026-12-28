"""Cross-check the signed material BEFORE advancing any 250-sol boundary."""
from pathlib import Path
from datetime import datetime,timezone
from gate import gate,load,need,sha
import sys

def milestone(day):
    need(day in (250,500,750,1000),'not a milestone')
    root=Path(f'evidence/milestones/{day:04}')
    def get(name):return load(root/(name+'.json'))
    status=gate(day)
    state=load('data/state.json')
    final=state['days'][-1]
    sig=sha('data/state.json')
    review=get('integrity')
    need(review['end']==day and review['result']=='PASS' and not review['errors'] and not review['notChecked'],'partial asset review')
    need(not review['git']['untrackedInputs'],'untracked assets')
    for k,v in review['sourceSha256'].items():need(sha(k)==v,'stale source '+k)
    for k,v in review['receiptSha256'].items():need(sha(f'evidence/{k}-{day:04}.json')==v,'receipt changed '+k)
    need(review['checkerSha256']==sha('tools/integrity.py'),'stale checker')
    prefix=get('prefix')
    need(prefix['through']==day and prefix['reparsedPrefixIdentical'] and prefix['newSha256']==sig and prefix['oldSha256']==prefix['prefixRegeneratedSha256'],'prior prefix')
    checks=get('sheet-check')
    need(checks['through']==day and checks['sourceSha256']==sig and sha('analysis/SOL-1000.ods')==checks['workbookSha256'],'workbook mismatch')
    need({'zero','one','baseline','equal','blank','invalid','missingBase','tamperedReference'}<=set(checks['recalculated']['variants']),'Calc test coverage')
    audit=load(f'evidence/audit-{day:04}.json')
    need(audit['variant']['rate']==.9 and audit['variant']['days']==day and audit['variant']['resourceFields']==day*44,'paired audit')
    research=get('research')
    need(research['source']['sha256']==sig and research['throughSol']==day and research['crosscheck']['checked']>=day*55,'independent model')
    need(research['scan']['count']==39 and research['scan']['stepPercentagePoints']==.5,'sensitivity sweep')
    need(research['scan']['rows'][26]['isBaseline'] and research['scan']['rows'][26]['fullySupplied'],'baseline must work')
    for k,row in research['baseline'].items():
        need(max(abs(row['residual']),abs(row['largestDailyAbsResidual']),abs(row['largestCarryDifference']))<1e-5 and row['shortfall']==0 and row['minimum']['value']>=0,k+' balance')
    web=get('browser')
    need(web['through']==day and web['result']=='PASS' and web['network']==[] and web['browserErrors']==[] and len(web['layouts'])>=10,'offline browser')
    need(all(any(k.endswith(ext) for k in web['downloads']) for ext in ('.mp4','.png','.json','.csv')),'missing output test')
    eventProof={}
    for event in state['events']:
        eid=event['id']
        folder=root if (root/(eid+'.json')).exists() else Path('evidence')/f"{(event['start']+99)//100:02}"
        proof=load(folder/(eid+'.json'))
        need(proof['event']==event and len(proof['records'])==proof['frames'],'event proof '+eid)
        need(eid in (folder/'critique.md').read_text(),'independent review '+eid)
        for f in proof['records']:
            r=state['days'][f[2]-1]
            need([r['population'],r['moduleCount'],'|'.join(r['offline']),'|'.join(r['eventIds'])]==f[5:9],eid+' frame mismatch')
        eventProof[eid]=proof['sha256']
    shots=get('shots')
    for n in (1,day):
        v=next(x for x in shots if x['report']['sol']==n)
        need((root/v['name']).stat().st_size>8000 and v['report']['width']>=1920 and v['report']['height']>=1080,'milestone render')
        need(v['report']['visible']==state['days'][n-1]['active'],'milestone objects')
    status.update(completedAt=datetime.now(timezone.utc).isoformat(),beds=final['beds'],eventProof=eventProof,clockFrames=review['clock']['frames'],trackedSources=review['sourceCount'],assetReceipt=sha(root/'integrity.json'),browserTest=sha(root/'browser.json'),odsFormulas=checks['saved']['formulas'],recoveryTrials=39,independentComparisons=research['crosscheck']['checked'])
    return status

if __name__=='__main__':
    import json
    print(json.dumps(milestone(int(sys.argv[1])),ensure_ascii=False,indent=2))
