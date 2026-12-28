#!/usr/bin/env python3
"""Exact rational cross-check for the closed Sol 1–250 receipt. No extrapolation.

Run with python3 -B recheck.py. --project may point to another copy of the
locked 250-sol repository. The only outputs live beside this script.
"""
from argparse import ArgumentParser
from ast import FunctionDef, parse
from csv import DictReader
from fractions import Fraction as Q
from hashlib import sha256
from io import StringIO
from json import dumps, loads
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMIT = 250
TOL = Q('0.00001')
BASE = Q('0.93')
DAY = Q('88775.244') / 86400
IN = ('data/state.json','data/ledger.csv','data/crew.csv','data/modules.csv',
      'data/events.csv','analysis/summary.py','SPEC.md')
NAMES = ('open','delivered','produced','recycled','demand','used','loss','spill','close','shortfall')

def require(value, note):
    if not value: raise ValueError(note)

def csv_rows(b):
    return list(DictReader(StringIO(b.decode('utf-8-sig'),newline='')))

def layout(src):
    state = loads(src['data/state.json'], parse_float=Q)
    ledger,crew,modules,events = [csv_rows(src['data/'+n+'.csv']) for n in ('ledger','crew','modules','events')]
    require(len(state['days'])==len(ledger)==LIMIT,'Requires a sealed 250-sol snapshot')
    require(state['recovery']==BASE and state['seed']==240919,'Wrong baseline settings')
    require(all(int(m['sol'])<=LIMIT for m in modules+crew),'Future object in manifest')
    require(all(int(e['end'])<=LIMIT for e in events),'This receipt expects all five events closed')
    require([e['id'] for e in events]==['E01','E02','E03','E04','E05'],'Unexpected event set')
    impact = [e for e in events if e['kind']=='fault']
    require([(e['targets'],e['start'],e['end']) for e in impact]==[('I02','228','235')],'Unexpected fault window')
    require(all(e['kind']!='storm' for e in events),'Dust would require a separate food and PV calculation')
    inputs=[]
    for i,(day,row) in enumerate(zip(state['days'],ledger),1):
        require(i==int(row['sol'])==day['sol'] and Q(row['dust'])==0,'Day order or dust error')
        installed = {m['id']:m for m in modules if int(m['sol'])<=i}
        off = {k for e in impact if int(e['start'])<=i<=int(e['end']) for k in e['targets'].split('|')}
        active = [m for m in installed if m not in off]
        require(set(day['offline'])==off and set(day['active'])==set(installed),f'Sol {i} module mismatch')
        people=sum(int(c['sol'])<=i for c in crew)
        supplied=sum(int(e['people']) for e in events if int(e['start'])<=i)
        require(people==4+supplied==day['population']==int(row['population']),f'Sol {i} headcount mismatch')
        require(len(installed)==int(row['moduleCount']), 'Installed count mismatch')
        count=lambda k: sum(m.startswith(k) for m in active)
        mature=sum(m.startswith('G') and int(installed[m]['sol'])+35<=i for m in active)
        require(mature==int(row['mature']),f'Sol {i} crop maturity')
        incoming=sum(int(e['food']) for e in events if int(e['start'])==i)
        available=count('I')*32
        capacity=800+400*sum(k.startswith('I') for k in installed)
        require(available==Q(row['waterCapacity']) and capacity==Q(row['water_cap']),'Capacity mismatch')
        inputs.append(dict(day=day,csv=row,sol=i,population=people,count=len(installed),mature=mature,
                           ice=available,cap=capacity,g=count('G'),p=count('P'),o=count('O'),
                           R=20*people,G=Q(3,2)*count('G'),foodDelivery=incoming))
    return inputs

def verify_leg(x, resource, fields):
    """Compare exact independent reconstruction to both publicly saved projections."""
    diffs=[]
    for term,exact in zip(NAMES,fields):
        js=x['day']['ledger'][resource][term]
        csv=Q(x['csv'][resource+'_'+term])
        diffs.extend((abs(js-exact),abs(csv-exact)))
        require(max(diffs)<=TOL, f"Sol {x['sol']} {resource}.{term} disagrees with rational reconstruction")
    return max(diffs)

def food(inputs):
    # Two valid allocation orders bound the physical exterior-origin share while
    # respecting that a harvest cannot be eaten before it exists.
    ration=Q('0.62')*DAY
    stock=external=Q(650)
    eaten=generated=worst=0
    local_first=external_first=0
    edible_local=0
    available_external=stock
    for d in inputs:
        use,produce,delivery=d['population']*ration, 2*d['mature']*ration, d['foodDelivery']
        opening=stock
        stock += produce+delivery-use
        require(stock>=0,'Food depleted before close')
        worst=max(worst,verify_leg(d,'food',(opening,delivery,produce,0,use,use,0,0,stock,0)))
        edible_local += produce
        local_used=min(use,edible_local)
        edible_local -= local_used
        local_first += use-local_used
        available_external += delivery
        imported_used=min(use,available_external)
        available_external -= imported_used
        external_first += imported_used
        eaten+=use
        generated+=produce
        external+=delivery
    require(eaten-generated==external-stock==local_first,'External-origin lower bound not attained')
    require(external_first==min(external,eaten),'External-origin upper bound not attained')
    net=use-produce
    require(net>0,'No positive depletion at this snapshot')
    return dict(usedKg=eaten,producedKg=generated,openingPlusDeliveredKg=external,
                localCoverage=generated/eaten,externalDrawKg=local_first,
                minimumExternalShareOfUse=local_first/eaten,maximumExternalShareOfUse=external_first/eaten,
                externalShareOfAllInflows=external/(external+generated),
                snapshot=dict(stockKg=stock,consumptionKgPerSol=use,harvestKgPerSol=produce,
                              netDepletionKgPerSol=net,staticNetCoverSols=stock/net,
                              completeNetCoverSols=stock//net,stockOverGrossDemandSols=stock/use,
                              lastSolLocalShare=produce/use),maxAbsLedgerErrorKg=worst)

def moisture_bound(inputs):
    # At full supply W[t] = min(C[t], W[t-1]+A[t]-G[t]-(1-r)R[t]).
    # Its unrolled minimum is feasible iff *every* consecutive interval can
    # meet demand when starting with its preceding capacity (or 450 initially).
    residents=[0]
    mines=[0]
    plants=[0]
    caps=[450]
    for x in inputs:
        residents.append(residents[-1]+x['R'])
        mines.append(mines[-1]+x['ice'])
        plants.append(plants[-1]+x['G'])
        caps.append(x['cap'])
    best=Q(-999)
    count=0
    ties=0
    for end in range(1,len(inputs)+1):
        for j in range(end):
            R=residents[end]-residents[j]
            G=plants[end]-plants[j]
            A=mines[end]-mines[j]
            r=1-(caps[j]+A-G)/R
            count+=1
            if r>best:
                best=r
                ties=1
                window=dict(start=j+1,end=end,openingLimitKg=caps[j],availableMiningKg=A,
                            greenhouseKg=G,grossResidentialKg=R,
                            primaryWaterBalanceAt85Kg=caps[j]+A-G-Q('0.15')*R)
            elif r==best:
                ties+=1
    require(count==LIMIT*(LIMIT+1)//2,'Incomplete interval scan')
    return best,dict(numberOfIntervals=count,bindingWindows=ties,binding=window,
                     exactRate=str(best),requiredPercent=best*100)

def water_and_power(inputs, r):
    w,p,oxygen=Q(450),Q(1200),Q(180)
    total_extracted=total_net_short=total_gross_short=total_kwh=0
    peak_error=Q(0)
    first=None
    minimum_power=None
    recovered=None
    trajectory={}
    for x in inputs:
        i,R,G=x['sol'],x['R'],x['G']
        opening=w
        needed=R*(1-r)+G
        mine=min(x['ice'],x['cap']-opening+needed)
        net_available=opening+mine
        crop=min(net_available,G)
        resident=min(R,(net_available-crop)/(1-r))
        used=crop+resident
        returned=r*resident
        w=net_available-used+returned
        gross_missing=R+G-used
        net_missing=needed-(used-returned)
        require(gross_missing==R-resident+G-crop,'Gross allocation identity')
        require(net_missing==(R-resident)*(1-r)+G-crop,'Primary allocation identity')
        require(net_missing==max(0,needed-net_available),'Insufficient primary makeup accounting')
        require(0<=w<=x['cap'] and net_missing>=0 and gross_missing>=0,'Water closure violation')
        if r==BASE:
            peak_error=max(peak_error,verify_leg(x,'water',(opening,0,mine,returned,R+G,used,0,0,w,gross_missing)))
        if gross_missing>0 and first is None: first=i
        use_o=x['population']*Q('0.83')*DAY
        make_o=min(x['o']*24*DAY,260+180*x['o']-oxygen+use_o)
        oxygen+=make_o-use_o
        require(oxygen>=0,'Oxygen unavailable')
        gen=x['p']*(40*24*DAY*Q('.86')+200*Q('.22')*Q('2.6'))
        load=33*x['population']+6*x['count']+120*x['g']+12*make_o+Q('2.2')*mine
        p=min(1200+1200*x['p'],p+gen-load)
        require(p>=0, 'Trial demand not supported by power')
        minimum_power=p if minimum_power is None else min(minimum_power,p)
        total_extracted+=mine
        total_kwh+=load
        total_net_short+=net_missing
        total_gross_short+=gross_missing
        if i>235 and w==x['cap'] and recovered is None: recovered=i
        if i in (87,227,235,236,237,249,250): trajectory[i]=w
    require(total_net_short==sum(x['R']*(1-r)+x['G'] for x in inputs)-450-total_extracted+w,
            'Whole-prefix primary water discrepancy')
    return dict(percent=100*r,firstShortfallSol=first,totalGrossShortfallKg=total_gross_short,
                totalNetMakeupShortfallKg=total_net_short,extractedKg=total_extracted,
                electricityDemandKWh=total_kwh,minimumBatteryKWh=minimum_power,
                firstFullReservoirAfterOutageSol=recovered,closingWaterAtSelectedSols=trajectory,
                snapshot=dict(openKg=opening,extractedKg=mine,grossDemandKg=R+G,
                              cropTopUpKg=crop,residentSupplyKg=resident,recycledKg=returned,
                              usedKg=used,closingKg=w,netMakeupDemandKg=needed,
                              netMakeupServedKg=used-returned,grossShortfallKg=gross_missing,
                              netMakeupShortfallKg=net_missing),
                maxAbsLedgerErrorKg=peak_error if r==BASE else None)

def as_json(v):
    if isinstance(v,Q): return float(v)
    raise TypeError(type(v).__name__)

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,default=HERE.parents[3])
    project=parser.parse_args().project.resolve()
    src={k:(project/k).read_bytes() for k in IN}
    require('0.00001' in src['SPEC.md'].decode('utf-8'),'Unexpected specification')
    tree=parse(src['analysis/summary.py'].decode('utf-8'))
    refs={s.name:[s.lineno,s.end_lineno] for s in tree.body if isinstance(s,FunctionDef)
          and s.name in ('water_split','food_dependency','experiment')}
    require(len(refs)==3, 'Expected reference definitions missing')
    days=layout(src)
    q, bound=moisture_bound(days)
    survey={k:water_and_power(days,r) for k,r in [
        ('base93',BASE),('comparison90',Q('.90')),('test85',Q('.85')),
        ('test85_5',Q('.855')),('exactCritical',q),('belowCritical',q-Q(1,1000000))]}
    require(survey['exactCritical']['firstShortfallSol'] is None and
            survey['exactCritical']['snapshot']['closingKg']==0 and
            survey['belowCritical']['firstShortfallSol']==LIMIT,'Boundary failed exact replay')
    require(survey['test85']['snapshot']['grossShortfallKg']==10 and
            survey['test85']['snapshot']['netMakeupShortfallKg']==Q('1.5'),'85% boundary failed')
    require(survey['base93']['snapshot']['netMakeupDemandKg']==Q('38.1'),'93% demand discrepancy')
    result=dict(through=LIMIT,method='exact rational arithmetic, no date generated beyond the sealed prefix',
                inputSha256={k:sha256(v).hexdigest() for k,v in src.items()},referenceDefinitionLines=refs,
                food=food(days),primaryWaterBound=bound,water=survey)
    require(all((project/k).read_bytes()==v for k,v in src.items()),'Source drift during verification')
    payload=dumps(result,default=as_json,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    output=HERE/'result.json'
    require(not output.is_symlink() and (not output.exists() or output.stat().st_nlink==1),'Unsafe output')
    output.write_text(payload, encoding='utf-8')
    require(output.read_text(encoding='utf-8')==payload,'Readback mismatch')
    print(sha256(payload.encode()).hexdigest(),output.name)
    print(dumps({k:result[k] for k in ('through','food','primaryWaterBound')},default=as_json))
if __name__=='__main__':
    main()
