#!/usr/bin/env python3
"""独立核验赤昼实验台下载包。离线、Python 3.9+ 标准库、只读。
python3 -IB verify-decision.py [实验包.zip 或解压目录]
不传路径时读取与脚本同一目录的解压文件。"""
import csv
import hashlib
import io
import json
import math
import sys
import zipfile
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

PINS = {
    'SPEC.md':'8054a32bae0c32679a8d28aab535ef4a8933b8024926f7d4bdb8b5df2a261a67',
    'data/state.json':'f444f61c50e3c664854eb6d0f98726dcc5186f02476b596f363f4862e1cf7330',
    'data/ledger.csv':'43f5c934d4c9d7a7df4b5574e28751ece9b6b03ccb3db739e5563abd4a9c7642',
    'data/crew.csv':'d1730156cd9990dd7572bc0eac9dffa86bb7749c1ee496f9c85fe82b2cb3bdba',
    'data/events.csv':'71e1cd3b3fd74e0a2ad9fb543226352b8b03969d27cb32bbb5566740cc8769c1',
    'data/modules.csv':'7531b7d2bca013f73777f3c69e91ae541ddef90f83a11f99f0dbcfdb0a4c6db9'
}
SCHEMA='chizhou-decision-1'
KINDS=['oxygen','water','food','energy']
COLUMNS=['open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall','cap']
LABELS=['日初','送达','生产','回收','需求','实供','损耗','弃置','日末','未供','容量']
NAME=dict(oxygen='氧气',water='水',food='干粮',energy='电')
UNIT=dict(oxygen='kg',water='kg',food='kg',energy='kWh')
HEAD=['Sol','试验范围','主资源','单位','原版日末','试验日末','日末差额','当日未供','累计未供','净补水缺口_kg',
      '累计净补水缺口_kg','原版发电_kWh','原版用电需求_kWh','原版日末储电_kWh','试验停机设备']+[
      '试验'+NAME[k]+v+'_'+UNIT[k] for k in KINDS for v in LABELS]
SOL=F('88775.244')/86400
DAY=F('.62')*SOL
EPS=F('0.00000001')
H=1000

def check(flag,message):
    if not flag:raise ValueError(message)
def digest(data):return hashlib.sha256(data).hexdigest()
def parse(data):return json.loads(data,parse_float=F)
def records(data):return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
def model(blobs):
    for k,h in PINS.items():check(digest(blobs[k])==h,'原版指纹不符 '+k)
    modules,events,crew,ledger=[records(blobs['data/'+s+'.csv'])for s in ('modules','events','crew','ledger')]
    state=parse(blobs['data/state.json'])
    for m in modules+crew:m['sol']=int(m['sol'])
    for e in events:
        for k in ('start','end','peak','food','people'):e[k]=int(e[k])
        e['targets']=e['targets'].split('|')
        if e['peakDust']:e['peakDust']=F(e['peakDust'])
        else:del e['peakDust']
    check((modules,crew,events)==(state['modules'],state['crew'],state['events']),'日历或名单不一致')
    check(len(ledger)==len(state['days'])==H and state['recovery']==F('.93'),'原版范围')
    return dict(modules=modules,events=events,crew=crew,ledger=ledger,days=state['days'],
                loads={e['id']:e for e in events if e['kind']=='supply'})

def setting(m,kind,value):
    check(type(value)is int,'参数须为整数单位')
    if kind=='E13':
        check(632<=value<=1000,'恢复日超界')
        return 'energy',637
    if kind=='W':
        check(0<=value<=99999,'回收率超界')
        return 'water',93000
    check(kind in m['loads'] and 0<=value<=m['loads'][kind]['food'],'补给批次或重量无效')
    return 'food',m['loads'][kind]['food']

def account(stock,made,want,capacity,delivery=0,recycle=0,take=None):
    total=stock+made+delivery+recycle
    used=min(total,want)if take is None else take
    spill=max(0,total-used-capacity)if capacity is not None else 0
    balance=total-used-spill
    check(balance>=0 and 0<=used<=want and (capacity is None or balance<=capacity),'账户不平')
    return dict(zip(COLUMNS,[stock,delivery,made,recycle,want,used,0,spill,balance,want-used,capacity]))

def replay(m,kind='E13',value=637,baseline=False):
    resource,_=setting(m,kind,value)
    rate=F(value,100000)if kind=='W'else F('.93')
    o,w,f,b=180,450,650,1200
    out=[]
    missing=netmiss=0
    first=None
    for s in range(1,H+1):
        live=[e for e in m['events'] if e['start']<=s<=(value-1 if e['id']==kind=='E13' else e['end'])]
        active=[q['id']for q in m['modules']if q['sol']<=s]
        off=[i for q in live if q['kind']=='fault'for i in q['targets']]
        installed=Counter(q[0]for q in active)
        free=Counter(q[0]for q in active if q not in off)
        storms=[q for q in live if q['kind']=='storm']
        dust=0
        if storms:
            e,=storms
            dust=e['peakDust']*min(F(s-e['start']+1,e['peak']-e['start']+1),F(e['end']-s+1,e['end']-e['peak']+1))
        adults=sum(person['sol']<=s for person in m['crew'])
        mature=sum(q['type']=='G' and s>=q['sol']+35 and q['id']not in off for q in m['modules'])
        ready=sum(value if kind==q['id']else q['food']for q in live if q['kind']=='supply')
        oc=260+180*installed['O']
        od=adults*F('.83')*SOL
        made=min(free['O']*24*SOL,oc+od-o)
        oxygen=account(o,made,od,oc)
        wc=800+400*installed['I']
        residents,garden=20*adults,F(3,2)*free['G']
        need=residents*(1-rate)+garden
        mining=min(free['I']*32,wc-w+need)
        available=w+mining
        g=min(garden,available)
        people=min(residents,(available-g)/(1-rate))
        water=account(w,mining,residents+garden,wc,recycle=people*rate,take=people+g)
        primary=need-g-people*(1-rate)
        check(primary==max(0,need-available),'净补水不平')
        food=account(f,mature*2*DAY*(1-F('.45')*dust),adults*DAY,None,delivery=ready)
        unit=40*24*SOL*F('.86')+200*F('.22')*F('2.6')*(1-dust)
        fixed=adults*(33+13*dust)+6*len(active)+120*free['G']+12*made
        power=account(b,free['P']*unit,fixed+F('2.2')*mining,1200*(1+installed['P']))
        accounts=dict(oxygen=oxygen,water=water,food=food,energy=power)
        o,w,f,b=[accounts[k]['close']for k in KINDS]
        if baseline:
            original=m['days'][s-1];row=m['ledger'][s-1]
            check((original['sol'],original['population'],original['offline'],original['mature'])==(s,adults,off,mature),'原版日期或设备失配')
            check(int(row['sol'])==s and not any(a['shortfall']for a in accounts.values()),'原版供需异常')
            for k,a in accounts.items():
                for name,exact in a.items():
                    expected=original['ledger'][k][name]
                    col=row[k+'_'+name]
                    if exact is None:check(expected is None and col=='','无上限仓容异常')
                    else:
                        check(abs(expected-exact)<=EPS and abs(F(col)-exact)<=EPS,f'原版 Sol {s} {k}.{name} 不符')
        gap=accounts[resource]['shortfall']
        check(all(k==resource or a['shortfall']==0 for k,a in accounts.items()),'其他约束先于目标失效')
        if gap and first is None:first=s
        missing+=gap;netmiss+=primary
        out.append(dict(s=s,a=accounts,off=off,people=adults,g=free['G'],dust=dust,installed=installed,
                        fixed=fixed,unit=unit,first=first,cum=missing,net=primary,cumNet=netmiss))
        if power['shortfall']>0:break
    return out

def columns(base,trial,kind,s):
    resource='energy'if kind=='E13'else 'water'if kind=='W'else 'food'
    old=base[s-1]['a'];ref=old[resource]['close']
    row=trial[s-1]if s<=len(trial)else None
    scope='仅原版'
    available=[]
    if row:
        if row['first']is None:scope='满供';available=KINDS
        elif kind=='W':scope='欠供对照';available=KINDS
        elif kind=='E13':scope='拒绝当日供电核算';available=['energy']
        else:scope='固定干粮收支';available=['food']
    current=row['a'][resource]if row else None
    out=[s,scope,NAME[resource],UNIT[resource],ref,current['close']if row else None,
         current['close']-ref if row else None,current['shortfall']if row else None,row['cum']if row else None,
         row['net']if row and 'water'in available else None,row['cumNet']if row and 'water'in available else None,
         old['energy']['produced'],old['energy']['demand'],old['energy']['close'],
         '|'.join(row['off'])if row and 'energy'in available else '']
    out.extend(row['a'][k][key]if k in available else None for k in KINDS for key in COLUMNS)
    return out

def verify(blobs):
    doc=parse(blobs['decision.json'])
    check(doc['schema']==SCHEMA,'不支持的回执版本')
    required=set(PINS)|{'daily.tsv','结论.txt','verify-decision.py','说明.md'}
    check(set(doc['sha256'])==required and set(blobs)==required|{'decision.json'},'文件清单不全或多出文件')
    for k,h in doc['sha256'].items():
        check(digest(blobs[k])==h,'文件指纹改变 '+k)
    m=model(blobs);kind=doc['kind'];value=doc['value']
    primary,_=setting(m,kind,value)
    b=replay(m,baseline=True);t=replay(m,kind,value)
    need=t[-1]['first'];last=t[-1]
    check(doc['first']==need and type(doc['passed'])is bool and doc['passed']==(need is None) and doc['through']==len(t),'结论与分数复算不一致')
    check(doc['first'] is None or type(doc['first'])is int,'首次不足日类型非法')
    check(abs(doc['shortTotal']-last['cum'])<=EPS and abs(doc['netTotal']-last['cumNet'])<=EPS,'累计欠供不符')
    check(type(doc['sol'])is int and 1<=doc['sol']<=H and doc['primary']==primary,'选日或账户不符')
    printed=str(value) if kind!='W'else (str(value//1000)+'.'+str(value%1000).zfill(3)).rstrip('0').rstrip('.')
    prefix=f"{kind}={printed}&sol={doc['sol']}&span="
    check(doc['anchor'] in (prefix+'focus',prefix+'all'),'分享定位与试验输入不符')
    words=blobs['结论.txt'].decode('utf8')
    check('复查参数 #'+doc['anchor']in words and '第 '+str(doc['sol'])+' 日末'in words and
          PINS['data/ledger.csv'] in words,'复制文本缺核验位置')
    check(('出现欠供。第 '+str(need)+' 日首次缺 'in words) if need is not None else ('可满供 1,000 日'in words),'结论文本不符')
    data=list(csv.reader(io.StringIO(blobs['daily.tsv'].decode('utf-8-sig')),delimiter='\t'))
    check(data[0]==HEAD and len(data)==H+1,'逐日文件维度不符')
    for s,row in enumerate(data[1:],1):
        check(len(row)==len(HEAD),'列数不符')
        for name,printed,want in zip(HEAD,row,columns(b,t,kind,s)):
            msg=f'Sol {s} · {name} 不符'
            if want is None:check(printed=='',msg)
            elif isinstance(want,str):check(printed==want,msg)
            else:
                got=F(printed)
                check(abs(got-want)<=EPS and ((got>0)==(want>0)) and ((got<0)==(want<0)),msg)
    return dict(kind=kind,value=value,first=need,through=len(t),passed=need is None,
                shortfallExact=str(last['cum']),shortfall=float(last['cum']),netWaterGap=float(last['cumNet']),
                baseCells=H*len(KINDS)*len(COLUMNS),tsvCells=H*len(HEAD))

def contents(path):
    if path.is_file():
        with zipfile.ZipFile(path)as z:
            check(len(z.namelist())==len(set(z.namelist())) and len(z.namelist())==11,'重复条目或数量不符')
            check(sum(f.file_size for f in z.infolist())<12000000,'超出实验包范围')
            return {n:z.read(n)for n in z.namelist()}
    return {n:(path/n).read_bytes()for n in [*PINS,'daily.tsv','结论.txt','verify-decision.py','说明.md','decision.json']}

def main():
    path=Path(sys.argv[1])if len(sys.argv)>1 else Path(__file__).resolve().parent
    result=verify(contents(path))
    print(json.dumps(result,ensure_ascii=False,sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('独立核验未通过 · '+('检查实验包或解压目录是否完整' if isinstance(e,OSError)else str(e)),file=sys.stderr)
        sys.exit(2)
