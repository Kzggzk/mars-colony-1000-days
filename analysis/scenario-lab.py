#!/usr/bin/env python3
"""千日模拟 · 单条件实验室。Python 3.9+ 标准库和 Node ES modules，离线执行。
在工程根目录运行 python3 -IB analysis/scenario-lab.py --examples --out ../lab-examples
"""
import argparse
import copy
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
from fractions import Fraction as Q
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace

# 仅针对已核过的千日版本。命令行只能改一项实验参数，不能改这些输入。
ORIGINAL = {
    "SPEC.md": "8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67",
    "engine/index.js": "5b15e7da5ebcc43d66b474d35b4463842694b5b3bcdc86ea6a104577f17f4ad0",
    "engine/calendar.js": "0472a0b2fcd971458b45ecb88d6aec6f8319b05cb88563f850b1b5f61a7a506c",
    "engine/water-boundary.js": "d5f318d60d59ec090c10a1835ad8de2442879e864c4c98cd3733fcc0d112038d",
    "data/ledger.csv": "43f5c934d4c9d7a7df4b5574e28751ece9b6b03ccb3db739e5563abd4a9c7642",
    "data/events.csv": "71e1cd3b3fd74e0a2ad9fb543226352b8b03969d27cb32bbb5566740cc8769c1",
    "data/state.json": "f444f61c50e3c664854eb6d0f98726dcc5186f02476b596f363f4862e1cf7330",
    "data/crew.csv": "d1730156cd9990dd7572bc0eac9dffa86bb7749c1ee496f9c85fe82b2cb3bdba",
    "data/modules.csv": "7531b7d2bca013f73777f3c69e91ae541ddef90f83a11f99f0dbcfdb0a4c6db9",
    "analysis/intervals.py": "0dc28b14c5374b3040d464871fd8138245ecd0174841eeaec1f68e7b0cc22546",
    "analysis/power.py": "b0f9d9069f3d2eb47a535b13f231860303f8d42ebb80ae1051df1192ad0b5c35",
    "analysis/cargo.py": "5137075bf3b8527cd19d2a05c373ac0b47e01a3f592b91f2f51d8b3041f58d09",
}
PATH = '.cache/conform/'
FILM = [PATH+n for n in ('frames.csv','events.csv','bus.json','water-pair.json','read-zh-Hans.srt')]
LIMIT = 1000
NAMES = ('oxygen','water','food','energy')
INITIAL = dict(oxygen=180, water=450, food=650, energy=1200)
SCHEMA = 'single-condition-lab-v1'
DEMO = [('e13', '644'), ('e13', '645'), ('water', '91.013'), ('water', '91.012'),
        ('water', '90'), ('food', 'E16=476'), ('food', 'E16=475'), ('food', 'E16=0')]

def require(ok, text):
    if not ok:
        raise ValueError(text)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def as_json(data):
    def convert(v):
        if isinstance(v, Q):
            return int(v) if v.denominator == 1 else float(v)
        raise TypeError('无法序列化的实验字段')
    return (json.dumps(data, default=convert, ensure_ascii=False, indent=2,
                       allow_nan=False, sort_keys=True) + '\n').encode('utf-8')

def pins(payload):
    require(all(k in payload for k in ORIGINAL), '缺少必要的工程输入')
    for rel, expected in ORIGINAL.items():
        require(sha(payload[rel]) == expected, '核对失败，输入版本与已核千日稿不同 · '+rel)

def inputs(root, no_film):
    keys = list(ORIGINAL)
    if not no_film and (root/PATH).is_dir():
        keys += FILM
    for k in keys:
        require((root/k).is_file() and root in (root/k).resolve().parents, '缺少工程内输入 · '+k)
    src = {k:(root/k).read_bytes() for k in keys}
    pins(src)
    return src

def checked_module(src, key):
    # 按已核哈希加载内存中的同一份 Python 分析代码，不创建字节码文件。
    rel = 'analysis/'+key+'.py'
    require(sha(src[rel]) == ORIGINAL[rel], '分析程序指纹变化')
    values = dict(__name__='lab_'+key, __file__=rel)
    exec(compile(src[rel], rel, 'exec', optimize=0), values)
    return SimpleNamespace(**values)

def request(option, value, supplies):
    require(isinstance(value,str), '实验参数须为字符串')
    if option == 'e13':
        require(re.fullmatch('[1-9][0-9]{2,3}',value) and 632 <= int(value) <= LIMIT,
                '恢复日取整数 632 至 1000，631 是停发首日')
        return dict(option=option, value=value, label='E13 恢复日', unit='sol', old=637,
                    new=int(value), resource='energy', event='E13', key='restore-'+value)
    if option == 'water':
        require(re.fullmatch('(?:0|[1-9][0-9]?)(?:[.][0-9]{1,3})?',value),
                '回收率以百分数输入，取 0 至 99.999，最多 3 位小数，例如 91.013')
        return dict(option=option, value=value, label='居民用水回收率', unit='%', old=Q(93),
                    new=Q(value), resource='water', event=None, key='water-'+value)
    require(option == 'food' and re.fullmatch('E[0-9]{2}=(?:0|[1-9][0-9]{0,4})',value),
            '用 E16=475 一类格式指定单批到货干粮总质量，单位 kg')
    eid, kg = value.split('=')
    require(eid in supplies, '只能选择补给事件 · '+'、'.join(supplies))
    old = supplies[eid]['food']
    require(int(kg) <= old, '减载试验不能超过该批原装载量 '+str(old)+' kg')
    return dict(option=option, value=value, label=eid+' 干粮到货总量', unit='kg', old=old,
                new=int(kg), resource='food', event=eid, key='cargo-'+eid+'-'+kg)

def overlay(src, req, baseline):
    """产生一个纯内存日历副本。只变更一个原始数量，描述文字据此同步。"""
    basis = src['engine/calendar.js'].decode('utf-8')
    events = copy.deepcopy(baseline)
    eid = req['event']
    if eid is None:
        return basis,events
    e = next(q for q in events if q['id']==eid)
    if req['option']=='e13':
        old = 'fault(631, 636,'
        new = 'fault(631, '+str(req['new']-1)+','
        require(basis.count('Sol 637 恢复。')==1, 'E13 恢复日说明缺失')
        basis = basis.replace('Sol 637 恢复。','Sol '+str(req['new'])+' 恢复。')
        e['description'] = e['description'].replace('Sol 637 恢复。','Sol '+str(req['new'])+' 恢复。')
        e['end'] = req['new']-1
    else:
        def literal(v):
            return "supply({}, '{}', {}, {})".format(e['start'],e['targets'][0],e['people'],v)
        old,new = literal(e['food']),literal(req['new'])
        e['description'] = e['description'].replace(str(e['food'])+' kg',str(req['new'])+' kg')
        e['food'] = req['new']
    require(basis.count(old)==1, '未能唯一定位日历条件')
    return basis.replace(old,new),events

# 不改引擎代码或断言。只将静态导入重定向到内存中的三个固定源文件。
# 正常的失败分支由 simulate 自己抛错。第二次复现首个失败日并只返回之前的完整日账。
NODE = r"""
import {readFileSync} from 'node:fs';
import {isDeepStrictEqual as equal} from 'node:util';
const p=JSON.parse(readFileSync(0,'utf8'));
const asURL=s=>'data:text/javascript;base64,'+Buffer.from(s,'utf8').toString('base64');
const must=(q,msg)=>{if(!q)throw Error(msg)};
async function engine(calendar){
  let src=p.entry;
  for(const [from,to] of [['./calendar.js',calendar],['./water-boundary.js',p.boundary]]){
    const k="'"+from+"'";
    must(src.split(k).length===2,'module import');
    src=src.replace(k,"'"+asURL(to)+"'");
  }
  return (await import(asURL(src))).simulate;
}
const original=await engine(p.calendar);
const baseline=original(1000);
must(equal(baseline,p.state),'baseline replay');
const branch=await engine(p.newCalendar);
let state,stop=null;
try{state=branch(1000,p.rate)}catch(err){
  const m=/^Sol (\d+): baseline unmet demand (\{.*\})$/.exec(err.message);
  must(m&&p.rate===.93,'unexpected simulator failure');
  const sol=Number(m[1]);must(sol>=2&&sol<=1000,'failure sol range');
  stop={sol,reason:'baseline unmet demand',shortfalls:JSON.parse(m[2])};
  let repeated=false;
  try{branch(sol,p.rate)}catch(second){repeated=second.message===err.message}
  must(repeated,'first rejection not reproducible');
  state=branch(sol-1,p.rate);
}
const n=state.days.length;
must(equal(state.modules,baseline.modules.filter(d=>d.sol<=n)),'changed installations');
must(equal(state.crew,baseline.crew.filter(d=>d.sol<=n)),'changed crew');
must(equal(state.events,p.events.filter(e=>e.start<=n)),'unexpected event change');
must(equal(baseline,original(1000)),'baseline contaminated');
must(state.recovery===p.rate && state.seed===baseline.seed,'scenario scope');
const first=state.days.find(d=>!d.feasible);
process.stdout.write(JSON.stringify({days:state.days,stop,first:stop?.sol??first?.sol??null}));
"""

def engine(src, expected, calendar, rate):
    require(shutil.which('node'), '请在可运行 Node 的环境中执行')
    job=dict(entry=src['engine/index.js'].decode(),calendar=src['engine/calendar.js'].decode(),
             boundary=src['engine/water-boundary.js'].decode(),newCalendar=calendar,events=expected,
             state=json.loads(src['data/state.json']),rate=float(rate))
    env={k:v for k,v in os.environ.items() if not k.startswith('NODE_')}
    run=subprocess.run(['node','--input-type=module','-e',NODE],input=as_json(job),
                       capture_output=True,timeout=45,env=env)
    require(run.returncode==0,'引擎未完成基准或单条件核对，请检查 Node 与已核工程版本')
    return json.loads(run.stdout,parse_float=Q)


def near(v,w,reason):
    require(abs(v-w)<=Q('0.00001'),reason)

def check_account(row,name,sol):
    require(row['open']+row['produced']+row['delivered']+row['recycled']
            ==row['used']+row['loss']+row['spill']+row['close'],f'Sol {sol} {name} 守恒失败')
    require(row['demand']==row['used']+row['shortfall'] and
            all(x is None or x>=0 for x in row.values()),f'Sol {sol} {name} 供需核对失败')

def trajectory(iv,files,rate):
    """从 CSV 日历按分数重算。缺电时停在该日的需求核算，不能计作已产出的实物。"""
    stock=INITIAL.copy()
    trace=[]
    for s in range(1,LIMIT+1):
        x=iv.conditions(files,s)
        cal=x['calendar'];env=x['env'];people=cal['population']
        ox=people*Q('.83')*iv.DAYS
        make=min(env['oxygenCapacity'],x['oCap']-stock['oxygen']+ox)
        o=x['oxygen']=iv.account(stock['oxygen'],make,ox,x['oCap'])
        f=x['food']=iv.account(stock['food'],x['harvest'],people*iv.RATION,None,delivered=x['delivery'])
        need=(1-rate)*x['rDemand']+x['crop']
        ice=min(x['iceCap']-stock['water']+need,env['waterCapacity'])
        primary=stock['water']+ice
        crops=min(primary,x['crop'])
        person=min(x['rDemand'],(primary-crops)/(1-rate))
        w=iv.account(stock['water'],ice,x['rDemand']+x['crop'],x['iceCap'],
                     recycled=person*rate,used=crops+person)
        gap=need-crops-person*(1-rate)
        require(gap==max(0,need-primary),'居民总用水与净补水口径不符')
        load=(33+13*env['dust'])*people+6*cal['moduleCount']+120*x['greenhouse']+12*make+Q('2.2')*ice
        power=iv.account(stock['energy'],env['basePower']+env['solar'],load,x['eCap'])
        ledger=dict(oxygen=o,water=w,food=f,energy=power)
        for name,account in ledger.items():
            check_account(account,name,s)
            stock[name]=account['close']
        trace.append(dict(sol=s,x=x,ledger=ledger,netWaterGap=gap,netWaterNeed=need))
        if power['shortfall']>0:
            break
    return trace

def first(rows,predicate):
    return next((x['sol'] for x in rows if predicate(x)),None)

def display(v):
    if isinstance(v,(int,Q)):
        return str(int(v)) if v==int(v) else format(float(v),'.14g')
    return v

def make_tsv(base,trial,resource,allowed,stopped):
    unit='kWh' if resource=='energy' else 'kg'
    label={'water':'水','energy':'储电','food':'干粮'}[resource]
    stream=io.StringIO(newline='')
    out=csv.writer(stream,delimiter='\t',lineterminator='\n')
    out.writerow(['Sol','证据范围','保持满供至本日','资源','单位','原日末','实验日末','日末差额',
                  '实验日初','实验到货','实验生产','实验回收','实验需求','实验实供','实验损耗','实验弃置',
                  '当日毛欠供','累计毛欠供','净补水缺口_kg','累计净补水缺口_kg',
                  '原发电_kWh','实验发电_kWh','发电差额_kWh','原用电需求_kWh','实验用电需求_kWh',
                  '用电需求差额_kWh','原日末储电_kWh','实验日末储电_kWh','储电差额_kWh','实验停机设备'])
    gap=net=0
    for original,new in zip(base,trial):
        s=new['sol']
        oo=original['ledger'][resource];tt=new['ledger'][resource]
        e=original['ledger']['energy'];n=new['ledger']['energy']
        gap+=tt['shortfall'];net+=new['netWaterGap']
        if s<=allowed:
            scope='引擎与分数复算'
        elif stopped and s==stopped['sol']:
            scope='引擎拒绝当日·独立核算'
        elif stopped:
            scope='仅固定路径干粮算术'
        else:
            scope='引擎对照·已有欠供'
        row=[s,scope,'是' if s<=allowed else '否',label,unit,oo['close'],tt['close'],tt['close']-oo['close'],
             *[tt[k]for k in ('open','delivered','produced','recycled','demand','used','loss','spill')],
             tt['shortfall'],gap,new['netWaterGap'],net,
             e['produced'],n['produced'],n['produced']-e['produced'],e['demand'],n['demand'],
             n['demand']-e['demand'],e['close'],n['close'],n['close']-e['close'],
             '|'.join(new['x']['calendar']['offline'])]
        out.writerow([display(v)for v in row])
    raw=stream.getvalue().encode('utf-8-sig')
    reread=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),delimiter='\t'))
    require(len(reread)==len(trial)and all(len(x)==30 and None not in x and int(x['Sol'])==s
            for s,x in enumerate(reread,1)),'TSV 回读不通过')
    return raw

def film_snapshot(src,base):
    if PATH+'frames.csv' not in src:
        return None
    def rows(name):
        return list(csv.DictReader(io.StringIO(src[PATH+name].decode('utf-8-sig'))))
    frames=rows('frames.csv');bus=json.loads(src[PATH+'bus.json'])
    require(len(frames)==3456,'锁片参考帧数不匹配')
    index={}
    for i,row in enumerate(frames):
        s=int(row['sol'])
        require(int(row['frame'])==i and 1<=s<=LIMIT and (i==0 or s>=int(frames[i-1]['sol'])),
                '锁片漏帧或日期倒置')
        index.setdefault(s,i)
        day=base[s-1]
        require(row['event']=='|'.join(day['x']['calendar']['eventIds']),'旧片事件日不匹配')
        for kind in NAMES:
            value=Q(row[kind+('_kWh' if kind=='energy'else '_kg')])
            require(abs(value-day['ledger'][kind]['close'])<=Q('.000000501'),'旧片日账不匹配')
    require(len(index)==LIMIT and bus['first']==index[631] and bus['reset']==index[637]
            and bus['full']==index[638] and int(frames[bus['seats']]['sol'])==637,'供电镜头时钟不匹配')
    events={e['id']:e for e in rows('events.csv')}
    require(events['E13']['out_exclusive']=='00:01:34:00' and events['E13']['end_sol']=='636',
            'E13 剪辑出帧已变')
    pairs=json.loads(src[PATH+'water-pair.json'],parse_float=Q)
    require(len(pairs)==47,'水量画卡已变')
    for p in pairs:
        require(int(frames[p['frame']]['sol'])==p['sol'] and p['unit']=='kg' and
                [q['rate']for q in p['items']]==[Q('.93'),Q('.90')],'对照率或单位变化')
    caption=src[PATH+'read-zh-Hans.srt'].decode('utf8')
    require(all(v in caption for v in ('供电恢复了','基地正在用储备电','3 吨干粮')),'参考字幕已变化')
    return dict(index=index,bus=bus,pairs=pairs,events=events)

def media_impact(film,request,trace,first_diff,first_fail,refilled):
    if not film:
        return dict(checked=False,reason='未使用锁片快照。所有媒体沿用原版，不能认作实验片。')
    pos=film['index']
    same=request['new']==request['old']
    impact=dict(checked=True,framesChecked=3456,dayBalanceReadbacks=13824,
                exposure='只对齐基准剪辑帧，未改成片、未评估实际像素可读性。',
                differentFromBaseline=not same,firstChangedSol=first_diff,
                firstAffectedFrame=pos.get(first_diff),firstFailureFrame=pos.get(first_fail))
    if request['option']=='e13':
        bus=film['bus']
        impact.update(originalResetFrame=bus['reset'],mechanicalSourceFrame=bus['seats'],
                      originalFullFrame=bus['full'],proposedReturnOnOldClock=pos[request['new']],
                      recoveryReachedBeforeFirstShortfall=first_fail is None or request['new']<first_fail,
                      firstFullOnOldClock=pos.get(refilled),
                      statement='旧片按 Sol 637 恢复、638 回满。日期变更后，旧事件表、合闸声、字幕和日账必须分别重新对时。')
    elif request['option']=='food':
        event=film['events'][request['event']]
        impact.update(eventFrame=pos[int(event['start_sol'])],arrivalTimeUnchanged=True,
            statement='旧字幕中 3 吨对应 E18 原装载量。其他批次的减载不改变 E18 的原货单。若试验更早失败，旧片的后续运行不能沿用。')
    else:
        rate=request['new']/100
        checks=0
        for p in film['pairs']:
            q=next((t for t in p['items']if t['rate']==rate),None)
            if q is not None and p['sol']<=len(trace):
                row=trace[p['sol']-1]['ledger']['water']
                near(q['stored'],row['close'],'存水画卡')
                near(q['missing'],row['shortfall'],'欠供画卡')
                checks+=1
        impact.update(pairCount=len(film['pairs']),matchedExperimentCards=checks,
                      firstPairFrame=film['pairs'][0]['frame'],lastPairFrame=film['pairs'][-1]['frame'],
                      statement='原始画卡只比较 93% 与 90% 的同日存水。新回收率须重新计算和标注。')
    return impact


def at_boundary(rows,resource):
    return min(rows,key=lambda x:x['ledger'][resource]['close'])

def summarize(base,trace,resource):
    def leg(d):return d['ledger'][resource]
    def total(key):return sum(leg(d)[key] for d in trace)
    prefix=base[:len(trace)]
    last=leg(trace[-1]);orig=leg(prefix[-1]);worst=at_boundary(trace,resource)
    info=dict(throughSol=len(trace),unit='kWh'if resource=='energy'else 'kg',
        baselineAtHorizon=orig['close'],trialAtHorizon=last['close'],closingDelta=last['close']-orig['close'],
        minimumClosingSol=worst['sol'],minimumClosing=leg(worst)['close'],
        cumulativeGrossShort=total('shortfall'),shortDays=sum(leg(d)['shortfall']>0 for d in trace),
        deliveryDelta=total('delivered')-sum(leg(x)['delivered']for x in prefix),
        productionDelta=total('produced')-sum(leg(x)['produced']for x in prefix),
        demandDelta=total('demand')-sum(leg(x)['demand']for x in prefix),
        spillDelta=total('spill')-sum(leg(x)['spill']for x in prefix),
        usedDelta=total('used')-sum(leg(x)['used']for x in prefix),
        recycledDelta=total('recycled')-sum(leg(x)['recycled']for x in prefix))
    require(info['closingDelta']==info['deliveryDelta']+info['productionDelta']+info['recycledDelta']
            -info['usedDelta']-info['spillDelta'],'差额分解失败')
    return info

class Lab:
    def __init__(self,src):
        self.src=src
        self.iv=iv=checked_module(src,'intervals')
        self.cargo=cargo=checked_module(src,'cargo')
        power=checked_module(src,'power')
        self.files,states=iv.load_inputs(src,LIMIT)
        self.state=json.loads(src['data/state.json'],parse_float=Q)
        self.supplies={e['id']:e for e in self.files['events']if e['kind']=='supply'}
        self.base=trajectory(iv,self.files,iv.BASE)
        require(len(self.base)==LIMIT,'原版路径不满千日')
        self.baseline_checks=self.compare(self.base,states['base93'],iv.BASE,self.files,True)
        self.film=film_snapshot(src,self.base)
        exact,ic=iv.intervals([row['x'] for row in self.base],[{}for _ in self.base])
        self.water_limit=dict(exact=str(exact),percent=100*exact,intervals=ic['numberOfIntervals'],
                              bindingWindow=ic['binding'])
        _,self.plan,self.scale,_=cargo.baseline(src,LIMIT)
        self.grid,self.kwh,_=power.reconstruct(self.state,self.files['ledger'])
        self.e13=next(e for e in self.files['events']if e['id']=='E13')
        bound=power.fault_limits(self.e13,self.grid,self.kwh)
        profile=next(p for p in bound['durationLimits']if p['targets']==self.e13['targets'])
        self.latest_return=self.e13['start']+profile['maxDurationSols']
        self.outage=dict(firstOffSol=self.e13['start'],targets=profile['targets'],maxOffDays=profile['maxDurationSols'],
                     latestPassingRestoreSol=self.latest_return,oneDayLonger=profile['firstFailureOneSolLonger'])
        require(str(exact)=='182243/200240' and self.latest_return==644,'工程边界与千日版不符')

    def compare(self,trace,refs,rate,files,base=False):
        iv=self.iv
        stop=len(refs)
        require(0<stop<=len(trace),'核对长度异常')
        daily=[{} for _ in refs]
        check=iv.trial('base93' if base else 'lab',rate,[x['x']for x in trace[:stop]],daily,refs,files,(),())
        for r,t,q in zip(trace,refs,daily):
            s=r['sol']
            for kind,acc in r['ledger'].items():
                js=t['ledger'][kind]
                require((js['shortfall']>0)==(acc['shortfall']>0),f'Sol {s} {kind} 是否欠供不一致')
                for k,w in acc.items():
                    if w is None:
                        require(js[k] is None,'无上限仓容发生变化')
                    else:
                        near(js[k],w,f'Sol {s} {kind} {k} 物理量偏差')
            require(q[('base93_'if base else 'lab_')+'primaryGapKg']==r['netWaterGap'],'净补水对账')
        return dict(comparedSols=stop,maxAbsError=check['comparisonMaxAbsError'],
                    csvChecked=base,checkedWith='analysis/intervals.py · trial')

    def powers(self,req,trace,failure):
        restore=req['new'];target=set(self.e13['targets'])
        unit=self.kwh;power=self.grid[0]['open'];first_loss=None;returned=None
        for x,y in zip(self.grid,trace):
            t=x['sol']
            expected=set(x['online'])
            if self.e13['start']<=t<restore:
                expected.difference_update(target)
            elif self.e13['start']<=t<=self.e13['end']:
                expected.update(target)
            gross=x['unit']*len(expected)
            after=power+gross-x['load']
            short=max(0,-after)
            # 能量不足时只结算实际能给的量，差额单列，禁止透支或继续记产。
            supplied=min(x['load'],power+gross)
            power=min(x['cap'],power+gross-supplied)
            leg=y['ledger']['energy']
            require(leg['produced']*unit==gross and leg['demand']*unit==x['load']
                and leg['close']*unit==power and leg['shortfall']*unit==short,'独立定标储能核算不符')
            if short:
                first_loss=t
                break
            if t>=restore and returned is None and power==x['cap']:
                returned=t
        require(first_loss==failure and (restore<=self.latest_return)==(failure is None),'储电可行边界不一致')
        period=[r for r in trace if self.e13['start']<=r['sol']<restore]
        low=at_boundary(period,'energy')
        return dict(**self.outage,proposedOutageDays=restore-self.e13['start'],lowestOutageSol=low['sol'],
            lowestOutageKWh=low['ledger']['energy']['close'],firstFullAfterRestoreSol=returned,
            crossCheck='analysis/power.py · reconstruct + fault_limits',
            limit='供能按每个火星日汇总。未检验瞬时功率、夜间放电倍率或设备耐久性。'),returned

    def food(self,req,trace,failure):
        e=self.supplies[req['event']]
        at=e['start'];u=self.scale
        audit=self.cargo.play(self.plan,u,at,e['food']*u,at,req['new']*u)
        floor=min(d['ledger']['food']['close']for d in self.base[at-1:])
        minimum=max(0,e['food']-floor)
        require(audit['first']==failure and (req['new']>=minimum)==(failure is None),'单批间隔下界不符')
        require(audit['close']==u*trace[-1]['ledger']['food']['close'] and
            audit['missed']==u*sum(x['ledger']['food']['shortfall']for x in trace),'干粮定点核算不符')
        return dict(arrivalSol=at,arrivals=e['people'],nominalKg=e['food'],minimumKg=minimum,
           leastWholeKg=math.ceil(minimum),closingArithmeticKg=Q(audit['close'],u),
           cumulativeUnservedKg=Q(audit['missed'],u),crossCheck='analysis/cargo.py · baseline + play',
           limit='人员、生产、其他到货和日期固定。欠供后的各行只做干粮加减，后续到货不追补旧缺。')

    def experiment(self,kind,value):
        req=request(kind,value,self.supplies)
        cal,events=overlay(self.src,req,self.files['events'])
        files={**self.files,'events':events}
        rate=req['new']/100 if kind=='water' else self.iv.BASE
        resource=req['resource']
        trace=trajectory(self.iv,files,rate)
        js=engine(self.src,events,cal,rate)
        bad=first(trace,lambda t:any(v['shortfall']>0 for v in t['ledger'].values()))
        require(bad==js['first'],'原引擎与分数复算的首次欠供日不同')
        allowed=LIMIT if bad is None else bad-1
        stop=js['stop'];first_bad=None
        require(bool(stop)==(bad is not None and rate==self.iv.BASE),'原始拒绝条件意外改变')
        require(len(js['days'])==(allowed if stop else LIMIT),'引擎返回的账长异常')
        if bad is not None:
            failed=trace[bad-1]
            missed=[name for name,v in failed['ledger'].items()if v['shortfall']>0]
            require(missed==[resource],'出现未预期的联合约束')
            balance=failed['ledger'][resource]
            first_bad=dict(sol=bad,resource=resource,unit='kWh'if resource=='energy'else'kg',**balance,
                       shortfallExact=str(balance['shortfall']),netWaterGapKg=failed['netWaterGap'])
            if stop:
                require(stop['sol']==bad and [k for k,v in stop['shortfalls'].items()if v>0]==missed,
                         '拒绝原因与缺口种类不符')
                near(stop['shortfalls'][resource],balance['shortfall'],'拒绝缺口与独立账不符')
        checks=self.compare(trace,js['days'],rate,files)
        if kind=='water':
            more=dict(**self.water_limit,cumulativeNetMakeupShortKg=sum(x['netWaterGap']for x in trace),
                limit='毛缺口按需求减实供，净缺口按缺少的可补充净水量。居民生活水按实供回收，温室净补水优先。',
                crossCheck='analysis/intervals.py · intervals + trial')
            require((rate>=Q(self.water_limit['exact']))==(bad is None),'解析下界与账户判定不同')
            refilled=None
        elif kind=='e13':
            more,refilled=self.powers(req,trace,bad)
        else:
            more=self.food(req,trace,bad)
            refilled=None
        diff=next((t['sol']for b,t in zip(self.base,trace)
                  if b['ledger']!=t['ledger']or b['x']['calendar']!=t['x']['calendar']),None)
        require((diff is None)==(req['old']==req['new']),'单项条件未生效')
        if bad and resource=='energy':
            require(len(trace)==bad,'供电不足后不得标称生产')
        tsv=make_tsv(self.base,trace,resource,allowed,stop)
        case=dict(parameter=req,delta=req['new']-req['old'],deltaUnit='百分点'if kind=='water'else req['unit'],
            status='PASS'if bad is None else 'FAIL',meetsDailyDemandThrough1000=bad is None,firstChangedSol=diff,
            fullSupplyThrough=allowed,firstShortfall=first_bad,engineHardStop=stop,
            counterfactualOnly=True,changedCalendarSha256=sha(cal.encode()),changedRecovery=rate,
            checks=checks,resourceSummary=summarize(self.base,trace,resource),
            energySummary=summarize(self.base,trace,'energy'),evidence=more,
            film=media_impact(self.film,req,trace,diff,bad,refilled),
            tsv=dict(file=req['key']+'.tsv',rows=len(trace),sha256=sha(tsv)),
            limit='供需均按日汇总。超出满供段的记录不能当作可持续运行证据，禁止当作官方状态或成片。')
        return case,tsv


def index_tsv(cases):
    s=io.StringIO(newline='')
    w=csv.writer(s,delimiter='\t',lineterminator='\n')
    w.writerow(['项目','输入单位','原值','实验值','改变量','改变量单位','条件判断','首个变化日','连续满供至',
                '首次欠供日','首日毛缺口','库存单位','统计截止日','原日末','实验日末','日末差额',
                '累计毛缺口','累计净补水缺口_kg','旧片首个变化帧','旧片首个欠供帧','逐日文件'])
    for c in cases:
        req=c['parameter'];short=c['firstShortfall']or{};r=c['resourceSummary'];film=c['film']
        row=[req['label'],req['unit'],req['old'],req['new'],c['delta'],c['deltaUnit'],c['status'],
             c['firstChangedSol'],c['fullSupplyThrough'],short.get('sol'),short.get('shortfall',0),
             r['unit'],r['throughSol'],r['baselineAtHorizon'],r['trialAtHorizon'],r['closingDelta'],
             r['cumulativeGrossShort'],c['evidence'].get('cumulativeNetMakeupShortKg'),
             film.get('firstAffectedFrame'),film.get('firstFailureFrame'),c['tsv']['file']]
        w.writerow([display(v) for v in row])
    return s.getvalue().encode('utf-8-sig')

def example_checks(lab,cases):
    p,fail,hi,low,standard,c476,c475,none=cases
    require([x['fullSupplyThrough']for x in cases]==[1000,643,1000,999,497,1000,965,957],
            '全供前缀与预期不一致')
    require(p['evidence']['firstFullAfterRestoreSol']==648 and
            p['evidence']['lowestOutageKWh']==Q('69.6235244') and
            fail['firstShortfall']['shortfall']==Q('756.4238968'),'E13 边界样例异常')
    require(hi['resourceSummary']['trialAtHorizon']==Q('5.7248') and
            low['firstShortfall']['netWaterGapKg']==Q('2.2848') and
            standard['resourceSummary']['cumulativeGrossShort']==106535 and
            standard['evidence']['cumulativeNetMakeupShortKg']==Q('10653.5'),'水量边界样例异常')
    require(c476['evidence']['leastWholeKg']==476 and
            c475['resourceSummary']['cumulativeGrossShort']==Q('.707609051475') and
            none['resourceSummary']['cumulativeGrossShort']==Q('475.707609051475') and
            c475['resourceSummary']['trialAtHorizon']==none['resourceSummary']['trialAtHorizon'],
            '干粮边界样例异常')
    # All corruptions below are temporary copies in memory. Do not touch the project.
    damaged={**lab.src,'data/state.json':lab.src['data/state.json']+b' '}
    try:
        pins(damaged)
    except ValueError as error:
        require('data/state.json'in str(error),'指纹拒绝原因不明')
    else:
        raise ValueError('未拦截改动后的输入')
    invalid=[('food','E13=0'),('food','E16=6101'),('food','E16=-1'),
             ('water','100'),('water','91.0123'),('e13','631'),('e13','1001')]
    for item in invalid:
        try:
            request(*item,lab.supplies)
        except ValueError:
            continue
        raise ValueError('未拦截不支持的输入')
    return dict(outcomesMatched=8,badArgumentsRejected=len(invalid),
                tamper='内存副本的 state.json 尾部增加一个空格，输入 SHA-256 校验已拒绝。',
                caughtEngineStops=sum(c['engineHardStop']is not None for c in cases))

class Arguments(argparse.ArgumentParser):
    def error(self,message):
        raise ValueError('命令格式有误。请运行 --help 并仅选一项试验。')

def commands():
    a=Arguments(description='按原版千日输入做一次离线单变量复算。不会写工程或代替原验收。')
    a.add_argument('--project',type=Path,default=Path('.'),help='工程根目录，默认当前目录')
    a.add_argument('--out',type=Path,help='工程外的新目录，已存在时拒绝覆盖')
    a.add_argument('--no-film',action='store_true',help='即使有 锁片 缓存也只核工程数值')
    modes=a.add_mutually_exclusive_group(required=True)
    modes.add_argument('--e13-return',metavar='SOL',help='P04、P05、P06 恢复发电的首日，632 至 1000')
    modes.add_argument('--water-percent',metavar='PERCENT',help='回收百分数，如 91.013，不加百分号')
    modes.add_argument('--food-kg',metavar='ID=KG',help='指定一批抵达时的干粮总质量，如 E16=476')
    modes.add_argument('--list',action='store_true',help='列出 10 批干粮上限和原值')
    modes.add_argument('--examples',action='store_true',help='核对 8 个成败样例和负对照')
    modes.add_argument('--verify',type=Path,metavar='DIR',help='对既有输出核哈希并重跑，不写文件')
    return a.parse_args()

def output_paths(root,directory):
    folder=directory.resolve()
    require(root not in (folder,*folder.parents),'请输出到工程目录之外，例如 ../lab-644')
    require(not folder.exists() and not directory.is_symlink(),'输出目录已存在。请换新目录或用 --verify 复核。')
    return folder

def print_summary(cases):
    for c in cases:
        p=c['parameter'];b=c['firstShortfall'];r=c['resourceSummary']
        print('{}  {}  {} → {} {}  连续满供至 Sol {}'.format(
              c['status'],p['label'],display(p['old']),display(p['new']),p['unit'],c['fullSupplyThrough']))
        if b:
            print('  Sol {} 首次欠供 {} {}。{}'.format(b['sol'],display(b['shortfall']),b['unit'],
                '原引擎在这里拒绝运行。'if c['engineHardStop']else '原引擎返回对照账并标记欠供。'))
            if b['netWaterGapKg']:
                print('  当日净补水缺口 {} kg。'.format(display(b['netWaterGapKg'])))
        else:
            print('  Sol {} 日末 {} {}，较原版差 {} {}。'.format(
                  r['throughSol'],display(r['trialAtHorizon']),r['unit'],display(r['closingDelta']),r['unit']))
        if p['option']=='e13':
            print('  三路最迟 Sol {} 恢复才全程满供。'.format(c['evidence']['latestPassingRestoreSol']))
            print('  停发期间最低储电出现在 Sol {}，日末 {} kWh。'.format(
                  c['evidence']['lowestOutageSol'],display(c['evidence']['lowestOutageKWh'])))
            if c['evidence']['firstFullAfterRestoreSol'] is not None:
                print('  故障后首次回满是 Sol {}。'.format(c['evidence']['firstFullAfterRestoreSol']))
        if p['option']=='food':
            print('  以整千克装载，本批至少需 {} kg。'.format(c['evidence']['leastWholeKg']))
            if b:
                print('  固定收支下累计缺 {} kg。日末余粮不补旧缺。'.format(display(r['cumulativeGrossShort'])))
        if p['option']=='water':
            print('  解析满供界约 {}%。'.format(display(c['evidence']['percent'])))
        if c['film']['checked'] and c['film'].get('firstAffectedFrame') is not None:
            print('  旧片从 f{} 对应的日账开始变化。'.format(c['film']['firstAffectedFrame']))

def main():
    args=commands();root=args.project.resolve();prior=None
    if args.list:
        require(not args.out,'--list 不需要 --out')
        src=inputs(root,True)
        for e in json.loads(src['data/state.json'])['events']:
            if e['kind']=='supply':
                print('{}  Sol {:3}  {:2} 人  0 至 {} kg'.format(e['id'],e['start'],e['people'],e['food']))
        return 0
    if args.verify:
        require(not args.no_film and not args.out,'--verify 必须沿用原记录路径和媒体范围')
        folder=args.verify.resolve()
        require((folder/'receipt.json').is_file(),'找不到待核回执')
        prior=json.loads((folder/'receipt.json').read_bytes())
        require(isinstance(prior,dict),'回执结构不符')
        require(prior.get('schema')==SCHEMA and prior['scriptSha256']==sha(Path(__file__).read_bytes()),
                '记录与脚本版本不同，请使用对应版本复算')
        examples=prior['examples']
        require(type(examples)is bool,'示例标记非法')
        tasks=[(q['parameter']['option'],q['parameter']['value']) for q in prior['cases']]
        require((examples and tasks==DEMO) or (not examples and len(tasks)==1),'实验集合不匹配')
        no_film=not prior['filmChecked']
    else:
        require(args.out,'运行实验须指定 --out 和工程外的新目录')
        folder=output_paths(root,args.out)
        examples=args.examples;no_film=args.no_film
        if examples:
            tasks=DEMO
        else:
            tasks=[next((k,v)for k,v in [('water',args.water_percent),('food',args.food_kg),
                                          ('e13',args.e13_return)]if v is not None)]
    src=inputs(root,no_film)
    fingerprints={k:sha(v)for k,v in src.items()}
    if prior:
        drift=[k for k in sorted(set(fingerprints)|set(prior['inputsSha256']))
               if fingerprints.get(k)!=prior['inputsSha256'].get(k)]
        require(not drift,'复算输入已改变或缺失 · '+'、'.join(drift))
        for record,(kind,value) in zip(prior['cases'],tasks):
            p=request(kind,value,{e['id']:e for e in json.loads(src['data/state.json'])['events']if e['kind']=='supply'})
            expected=p['key']+'.tsv'
            require(record['tsv']['file']==expected,'原回执的逐日文件名与实验不符')
            path=folder/expected
            require(path.is_file() and not path.is_symlink()and sha(path.read_bytes())==record['tsv']['sha256'],
                    '逐日表已改变或缺失 · '+expected)
        idx=folder/'index.tsv'
        require(idx.is_file()and not idx.is_symlink()and sha(idx.read_bytes())==prior['indexSha256'],
                '索引已改变或缺失 · index.tsv')
    lab=Lab(src)
    files={};cases=[]
    for item in tasks:
        q,tsv=lab.experiment(*item)
        cases.append(q);files[q['tsv']['file']]=tsv
    controls=example_checks(lab,cases) if examples else None
    files['index.tsv']=index_tsv(cases)
    require(all(sha((root/k).read_bytes())==v for k,v in fingerprints.items()),'输入在计算中发生变化')
    result=dict(schema=SCHEMA,examples=examples,scriptSha256=sha(Path(__file__).read_bytes()),
         inputsSha256=fingerprints,modelHashesRechecked=True,filmChecked=bool(lab.film),
         baseline=lab.baseline_checks,controls=controls,cases=cases,
         indexSha256=sha(files['index.tsv']),
         branch='只在内存变更一个数量。原始引擎同时在试验前后重放并逐字段匹配封存状态，未修改原验收。',
         reading='PASS 仅指固定路径千日内四环每日满供。首个欠供日计入缺口。受供电约束的试验止于首个缺口。',
         sourceScope='同一版 SPEC、引擎、数据和分析。锁片 快照可选。未引用外部模型、未写原版状态、未外发。')
    files['receipt.json']=as_json(result)
    if prior:
        for name,b in files.items():
            path=folder/name
            require(path.is_file() and not path.is_symlink() and path.read_bytes()==b,'复算结果与原件不同 · '+name)
        print('复算一致。{} 个输出文件逐字节匹配，原来失败的试验仍按原条件失败。'.format(len(files)))
    else:
        folder.mkdir(parents=True,exist_ok=False)
        for name,b in files.items():
            with (folder/name).open('xb')as f:
                f.write(b)
            require((folder/name).read_bytes()==b,'输出回读不一致 · '+name)
        print('已写入 index.tsv、逐日 TSV 及 receipt.json。原始输入哈希未变。')
    print_summary(cases)
    if not lab.film:
        print('未复核 锁片 缓存。现有影片只对应原版。')
    return 0 if examples or prior or cases[0]['status']=='PASS' else 2

if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,KeyError,AssertionError,OSError,RuntimeError,TypeError,IndexError,AttributeError,ArithmeticError,subprocess.SubprocessError) as exc:
        if isinstance(exc, (OSError,subprocess.SubprocessError)):
            message='检查输入文件、输出目录权限和 Node 可用性。'
        elif isinstance(exc, (KeyError,TypeError,IndexError,AttributeError,ArithmeticError)):
            message='输入或回执结构不完整。'
        else:
            message=str(exc)
        print('实验未获核验 · '+message,file=sys.stderr)
        sys.exit(3)
