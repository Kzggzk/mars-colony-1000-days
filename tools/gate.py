"""Read-only cross-check between a live prefix, its audit outputs and dailies.
The signed-off commentary and visual judgment remain independent checks."""
import json,hashlib,sys,re
from pathlib import Path as P
def load(name):
    return json.loads(P(name).read_text())
def sha(p):
    return hashlib.sha256(P(p).read_bytes()).hexdigest()
def need(x,label):
    if not x: raise ValueError(label)
def gate(n):
    state=load('data/state.json')
    d=state['days'][-1]
    need(d['sol']==n==len(state['days']),'not the current prefix')
    check=load(f'evidence/audit-{n:04}.json')
    mesh=load(f'evidence/world-{n:04}.json')
    need(check['result']==mesh['result']=='PASS','independent sweeps')
    need(mesh['days']==n==check['base']['days'] and mesh['sweeps']>=2,'prefix mismatch')
    need(check['base']['resourceFields']==44*n,'resource count')
    need(not check['base']['firstShortfall'] and d['feasible'],'unmet demand')
    for k,v in check['inputSha256'].items():need(v==sha('data/'+k),'stale state '+k)
    for k,v in mesh['inputSha256'].items():need(v==sha(k),'stale world '+k)
    mutations=load(f'evidence/mutations-{n:04}.json')
    need(mutations['result']=='PASS' and mutations['caught']>=25 and mutations['throughSol']==n,'mutations')
    if n%250==0:
        c={250:(24,18),500:(60,32),750:(84,48),1000:(128,62)}
        need(c[n]==(d['population'],d['moduleCount']),'milestone mismatch')
        need(P(f'evidence/milestones/{n:04}/brief.md').exists(),'milestone review')
    if n%100==0:
        prefix=f'{n//100:02}'
        line=next(s for s in P('PLAN.md').read_text().splitlines() if s.startswith('|'+prefix+'|'))
        r=line.split('|')
        need(r[2]==f'{n-99}–{n}' and int(r[3])==d['population'] and int(r[4])==d['moduleCount'],'frozen target')
        directory=P('evidence')/prefix
        files=load(directory/'shots.json')
        for sol in (n-99,n):
            items=[f for f in files if f['report']['sol']==sol]
            need(len(items)>0,'no endpoint')
            for f in items:
                need((directory/f['name']).stat().st_size>8000 and f['report']['width']>=1920,'invalid image')
                need(sorted(f['report']['visible'])==sorted(state['days'][sol-1]['active']),'visible scene')
                need(len(f['report']['crew'])==state['days'][sol-1]['population'],'people')
        critique=(directory/'critique.md').read_text()
        need(len(critique)>160 and (directory/'gate.md').stat().st_size>400,'review missing')
        need('销项' in critique or '通过' in critique,'missing independent disposition')
        for ev in state['events']:
            if ev['start']<=n-100:continue
            e=ev['id']
            need(e in critique,'event signoff absent '+e)
            proof=load(directory/(e+'.json'))
            need(proof['event']==ev and len(proof['records'])==proof['frames'],'event footage '+e)
            for j,row in enumerate(proof['records']):
                sol=row[2]
                base=state['days'][sol-1]
                need((row[0],row[5],row[6],row[7],row[8])==(proof['first']+j,base['population'],base['moduleCount'],'|'.join(base['offline']),'|'.join(base['eventIds'])),'event timeline '+e)
    return {'result':'PASS','sol':n,'people':d['population'],'installed':d['moduleCount'],'fields':44*n,'caught':mutations['caught'],'stateSha256':sha('data/state.json'),'worldSha256':sha(f'evidence/world-{n:04}.json')}
if __name__=='__main__':
    print(json.dumps(gate(int(sys.argv[1])),indent=2))
