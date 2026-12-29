"""Verify the fixed thousand-sol release from extracted sources. No network, npm or video files."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
ALT='evidence/release/restore/recovery-90.json'
NODE=r"""
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {simulate} from './engine/index.js'
import {artifacts} from './engine/format.js'
const base=simulate(1000),d=base.days
assert.deepEqual(d.map(t=>t.sol),Array.from({length:1000},(_,i)=>i+1))
const files=artifacts(base)
assert.deepEqual(Object.keys(files).sort(),['crew.csv','events.csv','ledger.csv','modules.csv','state.json'])
function same(file,expected){
 if(!fs.existsSync(file)){console.error('MISSING:'+file);process.exit(2)}
 const raw=fs.readFileSync(file),want=Buffer.from(expected)
 if(!raw.equals(want)){
    let k=0;while(k<raw.length&&k<want.length&&raw[k]===want[k])k++
    const line=1+want.subarray(0,k).toString('utf8').split('\n').length-1
    console.error('CHANGED:'+file+' @ byte '+(k+1)+' (line '+line+')')
    process.exit(2)
 }
}
for(const [n,s]of Object.entries(files))same('data/'+n,s)
const alt=simulate(1000,0.90)
same(process.argv[2],artifacts(alt)['state.json'])
const last=d.at(-1)
const facts=[d[0].population,last.population,last.beds,last.moduleCount,base.events.length]
assert.deepEqual(facts,[4,128,148,62,18])
console.log(JSON.stringify({dailyRows:d.length,registryAndAccountFiles:Object.keys(files),facts,
   closing:Object.fromEntries(Object.entries(last.ledger).map(([k,v])=>[k,v.close]))}))
"""
def need(ok,where):
    if not ok:raise ValueError(where)
def run(command,source=None):
    z=subprocess.run(command,cwd=ROOT,input=source,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if z.returncode:
        label=command[0]if source else next((x for x in command if x.endswith('.py')),command[0])
        for line in z.stderr.decode('utf-8',errors='replace').splitlines():
            if line.startswith(('CHANGED:','MISSING:')):raise ValueError(line)
        raise ValueError(label+' exit '+str(z.returncode))
    return z.stdout
def compare(file,args):
    row=json.loads(run([sys.executable,'-B','-X','utf8',*args]))
    expected=json.loads((ROOT/file).read_bytes())
    need(row==expected and row['result']=='PASS',file)
    return row
def seal(files):
    return {s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest()for s in files}
def verify():
    fixed=['data/'+n for n in ('state.json','ledger.csv','crew.csv','events.csv','modules.csv')]
    checks=['evidence/audit-1000.json','evidence/10/variant1000.json','evidence/mutations-1000.json']
    original=seal(fixed+[ALT]+checks)
    state=json.loads(run(['node','--input-type=module','-',ALT],NODE.encode('utf8')))
    q=compare(checks[0],['tools/audit.py','--end','1000','--variant',ALT,'--recovery','0.90'])
    need(q['base']['resourceFields']==44000 and not q['base']['firstShortfall'] and q['variant']['firstShortfall']=={'water':498},'balance')
    contrast=compare(checks[1],['tools/variant1000.py','.',ALT])
    need(contrast['checks']==64000,'paired day checks')
    tested=compare(checks[2],['tools/challenge-all.py','--root','.','--end','1000'])
    need(tested['caught']==255 and len(tested['coveredEvents'])==18,'mutations')
    cases=json.loads(run([sys.executable,'-IBS','-X','utf8','analysis/verify-samples.py','--probe','--json']))
    reference=json.loads((ROOT/'evidence/release/restore/verify-clean.json').read_bytes())
    for k in ['cases','controls','filmChecked','originalVerifyExit','receiptSha256','scriptSha256','probes','status']:
        need(cases[k]==reference[k],'analysis/samples/receipt.json · '+k)
    need(len(cases['cases'])==8 and cases['probes'][0]['rejectedExit']==3 and cases['probes'][0]['restoredExit']==0,'case probe')
    run([sys.executable,'-B','-X','utf8','tools/delivery-time.py','--verify','evidence/release/restore/measured.json'])
    need(seal(original)==original,'changed file during run')
    return dict(status='PASS',scope='Model, balances, 90% contrast, mutations, eight case receipts and command logs. No rendered images or sounds tested here.',
                engine=state,accountFields=q['base']['resourceFields'],contrastChecks=contrast['checks'],firstMiss=q['variant']['firstShortfall'],
                mutationCount=tested['caught'],events=tested['coveredEvents'],verifiedLabCases=8,verifiedMeasurementLog=True,hashes=original)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--json',action='store_true');o=p.parse_args()
    try:
        proof=verify()
        if o.json:print(json.dumps(proof,ensure_ascii=False,indent=2))
        else:
            print('PASS　1,000 日、4 环、44,000 个字段和 18 起事件。原案无欠供。')
            print('降至 90% 水回收率后首缺第 498 日。64,000 项对照、255 组注错和 8 组实验按预期复现。')
            print('已核对制作及复印计量。本命令不检查影像、声音、浏览器或网络发行状态。')
    except (OSError,KeyError,IndexError,TypeError,ValueError)as e:
        print('FAIL',str(e)if isinstance(e,ValueError)else type(e).__name__,file=sys.stderr)
        sys.exit(2)
