#!/usr/bin/env python3
"""Replay the stock laboratory receipts in a temporary copy. No network or pip packages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

LAB = 'analysis/scenario-lab.py'
SAMPLES = 'analysis/samples'
CLOCK = '.cache/conform'
FIVE = ('frames.csv', 'events.csv', 'bus.json', 'water-pair.json', 'read-zh-Hans.srt')
STOCK = 'c6690a387eb5fffa2331907a8873844efe8262790ef59018028726228abee207'
LAB_SHA = 'ab23538b9d1c26e455c9199aae48ebca02b17061d72f521feee6a3650e49440a'
BASE = ('SPEC.md', 'engine/index.js', 'engine/calendar.js', 'engine/water-boundary.js',
        'data/state.json', 'data/ledger.csv', 'data/crew.csv', 'data/modules.csv',
        'data/events.csv', 'analysis/intervals.py', 'analysis/power.py', 'analysis/cargo.py')
# Additional inputs to the project's own conform generator. Includes all static imports.
BUILD = (('tools/conform.mjs', 'package.json', 'film/voice.json', 'film/reading.json') +
         tuple('film/'+v+'.js' for v in
               'bus camera compressor contact finale identity lock permit portrait receipt survey terminal timeline water'.split()) +
         tuple('scene/'+v+'.js' for v in
               'bus cabin finale footing habitat helmet kit lab-water lab latch layout motion oxygen permit receipt restraints terminal'.split()))

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def source(root, rel):
    p = root / rel
    check(p.is_file() and not p.is_symlink() and root in p.resolve().parents,
          '缺少普通文件或输入超出范围 · '+rel)
    return p.read_bytes()

def main(args):
    root = args.project.resolve()
    sample = args.verify.resolve() if args.verify else (root/SAMPLES).resolve()
    if sample == (root/SAMPLES).resolve():
        check(root in sample.parents, '随包样例必须位于工程内')
    receipt = source(sample, 'receipt.json')
    published = sample == (root/SAMPLES).resolve()
    if published:
        check(digest(receipt) == STOCK,'随包样例回执已改变，不能用其他实验替换原回执')
    prior = json.loads(receipt)
    check(prior['schema']=='single-condition-lab-v1' and type(prior['filmChecked']) is bool,
          '回执类型不符')
    film = prior['filmChecked']
    check(film or not args.conform, '无片表回执不能强加片表，请移除 --conform')
    expected = prior['inputsSha256']
    clock = {CLOCK+'/'+f for f in FIVE} if film else set()
    check(set(expected) == set(BASE)|clock, '回执输入范围不完整，须保留原有片表范围')
    check(prior['scriptSha256']==LAB_SHA, '样例对应其他版本的实验脚本')
    tsv = [c['tsv']['file'] for c in prior['cases']]
    check(len(tsv) in (1,8) and len(set(tsv))==len(tsv) and
          all(re.fullmatch(r'[A-Za-z0-9.-]+[.]tsv',s) for s in tsv), '实验表清单异常')
    node = shutil.which('node')
    check(node is not None, '未找到 Node，请检查命令行环境')
    mode, existing = 'none', None
    if film:
        if args.conform:
            mode, existing = 'supplied', args.conform.resolve()
        elif (root/CLOCK).exists() or (root/CLOCK).is_symlink():
            mode, existing = 'existing', root/CLOCK
            check(not existing.is_symlink() and root in existing.resolve().parents,
                  '缓存必须位于工程内，外部片表请用 --conform')
        else:
            mode = 'generated'
        if existing:
            check(existing.is_dir(), '指定片表目录不可读取')
    parent = args.scratch.resolve() if args.scratch else root.parent
    check(parent.is_dir(), '工作区父目录必须是已有的可写目录')
    check(not any(p==parent or p in parent.parents for p in (root,sample,existing) if p),
          '请用 --scratch 指定工程、样例和片表以外的目录')
    with tempfile.TemporaryDirectory(prefix='mars-samples-', dir=parent) as tmp:
        temp = Path(tmp)
        mirror = temp/'project'
        env = {k:v for k,v in os.environ.items() if k in
               ('PATH','SystemRoot','SYSTEMROOT','WINDIR','SystemDrive','PATHEXT','LANG','LC_ALL','LC_CTYPE')}
        env.update({k:str(temp) for k in ('HOME','TMPDIR','TMP','TEMP','XDG_CACHE_HOME','USERPROFILE')})
        snapshots = []
        def stage(base, name, target, sha=None):
            b = source(base,name)
            actual = digest(b)
            check(not sha or actual==sha, '原始输入校验失败 · '+name)
            out = mirror/target
            out.parent.mkdir(parents=True,exist_ok=True)
            with out.open('xb') as f:
                f.write(b)
            snapshots.append((base,name,out,actual))
        stage(root,LAB,LAB,LAB_SHA)
        for name in BASE:
            stage(root,name,name,expected[name])
        for name in ['receipt.json','index.tsv']+tsv:
            stage(sample,name,SAMPLES+'/'+name,digest(receipt) if name=='receipt.json' else None)
        def run(cmd):
            return subprocess.run(cmd,cwd=mirror,env=env,stdin=subprocess.DEVNULL,
                                  capture_output=True,timeout=480)
        native = [sys.executable,'-IBS','-X','utf8',LAB,'--verify',SAMPLES]
        if mode=='generated':
            for name in BUILD:
                stage(root,name,name)
            check(run([node,'tools/conform.mjs',CLOCK]).returncode==0,
                  'tools/conform.mjs 未完成。请检查原版片表输入与 Node 版本，或用 --conform 指定同版目录')
        elif existing:
            for name in FIVE:
                stage(existing,name,CLOCK+'/'+name,expected[CLOCK+'/'+name])
        signed = {}
        if film:
            for name in FIVE:
                key = CLOCK+'/'+name
                signed[name] = digest(source(mirror,key))
                check(signed[name]==expected[key], '片表与原回执不一致 · '+name)
        # This call uses the unchanged verifier, its receipt schema and all original controls.
        result = run(native)
        if result.returncode:
            detail = result.stderr.decode('utf-8',errors='replace')
            reasons = ('逐日表已改变或缺失','索引已改变或缺失','复算结果与原件不同',
                       '核对失败','原回执的逐日文件名与实验不符','实验集合不匹配')
            why = next((m for m in reasons if m in detail),'请核对样例文件、输入版本及运行环境')
            raise ValueError('原 --verify 拒绝了本次复算 · '+why)
        tests=[]
        if args.probe:
            target = CLOCK+'/frames.csv' if film else SAMPLES+'/'+tsv[0]
            old = (mirror/target).read_bytes()
            (mirror/target).write_bytes(old+b' ')
            failed = run(native)
            check(failed.returncode==3 and Path(target).name.encode() in failed.stderr,
                  '注错未按预期拦截')
            (mirror/target).write_bytes(old)
            check(run(native).returncode==0,'还原后的复算未通过')
            tests.append(dict(file=Path(target).name, mutation='append one ASCII space to isolated copy',
                              original=digest(old),modified=digest(old+b' '),rejectedExit=3,restoredExit=0))
        for base,name,out,h in snapshots:
            check(digest(source(base,name))==h and digest(out.read_bytes())==h,
                  '原件或副本在复算期间有变化 · '+name)
        for name,h in signed.items():
            check(digest(source(mirror,CLOCK+'/'+name))==h, '片表在复算期间有变化 · '+name)
        record=dict(status='PASS',mode=mode,published=published,filmChecked=film,
                    python='.'.join(map(str,sys.version_info[:3])),node=run([node,'--version']).stdout.decode('ascii').strip(),
                    scriptSha256=LAB_SHA,receiptSha256=digest(receipt),signedClock=signed,
                    inputCount=len(expected),verifiedFiles=len(tsv)+2,originalVerifyExit=result.returncode,
                    cases=[dict(option=c['parameter']['option'],value=c['parameter']['value'],status=c['status'],
                                firstShortfall=(c['firstShortfall']or{}).get('sol'))for c in prior['cases']],
                    controls=prior['controls'],unchangedInputs=True,probes=tests)
        if mode=='generated':
            record['generatorSha256']=digest((mirror/'tools/conform.mjs').read_bytes())
            record['generatedFileCount']=len(list((mirror/CLOCK).iterdir()))
    if args.json:
        print(json.dumps(record,ensure_ascii=False,indent=2,sort_keys=True))
    else:
        print(('PASS · '+{'generated':'从源码重建并核对 5 份片表','supplied':'核对指定目录的 5 份片表',
                        'existing':'核对工程已有的 5 份片表','none':'按回执只核工程数值'}[mode]))
        print(result.stdout.decode('utf-8',errors='replace').strip())
        if args.probe:
            print('注错已拦截，退出码 3。还原后通过。')
    return 0

if __name__=='__main__':
    cli=argparse.ArgumentParser(description='在一次性目录中用原程序验证单因素实验样例')
    cli.add_argument('--project',type=Path,default=Path('.'),help='可信源码根目录，默认当前目录')
    cli.add_argument('--verify',type=Path,help='待核样例目录，默认工程内 analysis/samples')
    cli.add_argument('--conform',type=Path,help='同版完整片表目录，只读回执所需的 5 件')
    cli.add_argument('--scratch',type=Path,help='工程外已有的可写目录，默认工程的父目录')
    cli.add_argument('--probe',action='store_true',help='对临时副本注错后还原并重跑')
    cli.add_argument('--json',action='store_true',help='以可存档 JSON 代替文字摘要')
    try:
        sys.exit(main(cli.parse_args()))
    except (OSError,subprocess.SubprocessError):
        print('未通过。请检查读写权限、临时目录和运行环境。',file=sys.stderr)
    except (KeyError,AttributeError,TypeError,IndexError,json.JSONDecodeError,UnicodeError):
        print('未通过。回执或样例结构不完整。',file=sys.stderr)
    except ValueError as e:
        print('未通过。'+str(e),file=sys.stderr)
    sys.exit(3)
