#!/usr/bin/env python3
"""Offline SOL1000 archive auditor. Python 3.9+. No downloads or extraction.
Verifies the pinned 600-path archive, physical transport units and the
read-only list output of the separately distributed catalog helper.
"""
import argparse,collections,hashlib,io,json,os,re,subprocess,sys,unicodedata,zipfile
from pathlib import Path,PurePosixPath
from itertools import combinations
from contextlib import ExitStack
SHA='SHA256SUMS'
INDEX='red-day-archive-index.zip'
GROUPS=('start','movies','editing','research','source','master','clean','all')
SHARED=('母版分卷/join-masters.py','母版分卷/README.md','母版分卷/red-day-masters.json')
CAT='red-day-catalog.json'
RESUME='red-day-resume.zip'
HELPER='restore-release.py'
BLOCK=4*1024*1024
PIN={
 'archive.sha256':'b767c4dd7f9191fdd981ccb333e4e59c2cc50eaf9eb09e923b2dfbecc9d7f32f',
 'transfer.sha256':'0472e6ae2f47813482e9e3f97e8eafd69eff30f811ca3f8422b83d5184e3feb8',
 CAT:'026013fba52f685c57971e15cec182a9eb91c8738a66883f4e982aef47eadc3e',
 RESUME:'893ed4365546baa93f9b9309344c46af1bfad1040601907544763b5dc2d3b692',
 HELPER:'f03b281a33c0a7451e9ef9d9b0a7685e4eafee46769dae8206db800a094a5c8f',
 INDEX:'08b0b16ee5d2a2c33a1ab101a1dc62236e9275fc898308bb515a96034503c0bd'}
def need(ok,message):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(q):return json.dumps(q,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode('utf8')
def norm(s):return unicodedata.normalize('NFC',s).casefold()
def relative(s):
    need(type(s)is str and 0<len(s)<430,'unsafe length')
    p=PurePosixPath(s)
    need(not p.is_absolute()and p.parts and s==p.as_posix()and all(v not in ('.','..')and v[-1]not in ' .'for v in p.parts)
         and not any(ord(c)<32 or c in '\\:*?"<>|'for c in s),'unsafe path '+s)
    return s
def unique(names,where):
    out={}
    for n in names:
        n=relative(n);k=norm(n)
        need(k not in out,'duplicate relative path in '+where+' '+n)
        out[k]=n
    return out
def as_dict(kv):
    d=dict(kv);need(len(d)==len(kv),'duplicate JSON key')
    return d
def loads(b):return json.loads(b,object_pairs_hook=as_dict)
def manifest(b,expected=None):
    out=[]
    for row in b.decode('utf8').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  (.+)',row);need(m,'manifest line')
        out.append((m[2],m[1]))
    names=unique([n for n,h in out],'manifest')
    need(norm(SHA) not in names and (expected is None or len(out)==expected),'manifest size or self-entry')
    return dict(out)
def one(root,name):
    p=root
    for s in PurePosixPath(relative(name)).parts:
        p=p/s;need(not p.is_symlink(),'symlink '+name)
    need(p.is_file(),'missing '+name);return p
def identity(f):
    t=f.stat();return (t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns)
def data(root,name,pin=None,limit=512*1024):
    f=one(root,name);need(f.stat().st_size<=limit,'excessive input '+name)
    b=f.read_bytes()
    if pin:need(sha(b)==pin,'input digest '+name)
    return b
def hashstream(f,n,*streams):
    h=hashlib.sha256();remain=n
    while remain:
        b=f.read(min(remain,BLOCK));need(b,'truncated byte range')
        h.update(b)
        for s in streams:s.update(b)
        remain-=len(b)
    return h.hexdigest()
def names_in_zip(z):
    entries=z.infolist();look=unique([v.filename for v in entries],'ZIP')
    need(all(not v.is_dir()and not v.flag_bits&1 and v.external_attr>>28 in (0,8)for v in entries),'unsupported ZIP members')
    return {v.filename:v for v in entries}
def inventory(i,external):
    seed={k:data(i,k,PIN[k])for k in (CAT,RESUME,'archive.sha256','transfer.sha256')}
    with zipfile.ZipFile(io.BytesIO(seed[RESUME]))as z:
        names=names_in_zip(z);prefix='SOL1000-restore/'
        need(set(names)=={prefix+s for s in (SHA,CAT,HELPER,'LICENSE','README.md')},'restore package members')
        maps=manifest(z.read(prefix+SHA),4)
        for n,h in maps.items():need(sha(z.read(prefix+n))==h,'restore member '+n)
        helper=z.read(prefix+HELPER)
        need(sha(helper)==PIN[HELPER] and seed[CAT]==z.read(prefix+CAT),'paired restore package')
    if external:
        need(external.name==HELPER and data(external.parent,HELPER,PIN[HELPER])==helper,'restore helper differs')
    cat=loads(seed[CAT]);archive=manifest(seed['archive.sha256'],600)
    need(cat['schema']=='sol1000/release-1'and cat['tag']=='v1.0.0'and cat['checksum']==PIN['archive.sha256'],'catalog version')
    items=cat['items'];unique([r['path']for r in items],'catalog')
    need(len(items)==147,'item count')
    direct={r['path']:r for r in items}
    need(direct[INDEX]['sha256']==PIN[INDEX] and direct[INDEX]['group']=='index','index item')
    need({r['path']for r in items if r['group']=='shared'}==set(SHARED),'shared identity')
    for name,r in direct.items():
        if name!=INDEX:need(archive.get(name)==r['sha256'],'catalog vs archive '+name)
    units=transport(items);unique((u['path']for u in units),'transport')
    need(len(units)==208 and sum('parts'in r for r in items)==2,'unit count')
    transfer=manifest(seed['transfer.sha256'],67)
    want={u['path'].split('/')[-1]:u['sha256']for u in units if u['path'].startswith('parts/')or u['path']==INDEX}
    want.update({k:PIN[k]for k in (CAT,HELPER,RESUME)})
    need(transfer==want,'transport side manifest')
    return helper,archive,direct,units
def transport(entries):
    out=[]
    for r in entries:
        n=r['path'];group=r['group']
        if 'parts'in r:
            offset=0
            for j,v in enumerate(r['parts'],1):
                need(v['name']==n+'.part%03d'%j and v['bytes']>0,'part order '+n)
                out.append(dict(group=group,path='parts/'+v['name'],bytes=v['bytes'],sha256=v['sha256'],item=n,offset=offset))
                offset+=v['bytes']
            need(offset==r['bytes'],'part sizes '+n)
        else:out.append(dict(group=group,path=n,bytes=r['bytes'],sha256=r['sha256'],item=n,offset=0))
    return out
def verify_index(index,other,direct,arch):
    ptr=direct[INDEX];n=ptr['bytes']
    with ExitStack()as stack:
        streams=[]
        for p in (index,other):
            if p is None:continue
            need(p.is_file()and not p.is_symlink()and p.stat().st_size==n,'index input')
            streams.append(stack.enter_context(p.open('rb')))
        h=hashlib.sha256()
        for b in iter(lambda:streams[0].read(BLOCK),b''):
            if len(streams)==2:need(streams[1].read(len(b))==b,'two index ZIP files differ')
            h.update(b)
        need(h.hexdigest()==ptr['sha256'],'index byte identity')
    with zipfile.ZipFile(index)as z:
        members=names_in_zip(z)
        expected=set(arch)-set(direct)|{SHA}
        need(set(members)==expected and len(members)==455,'index archive coverage')
        need(sha(z.read(SHA))==PIN['archive.sha256'],'index manifest')
        sizes={}
        for name,q in members.items():
            if name==SHA:continue
            with z.open(q)as f:
                need(hashstream(f,q.file_size)==arch[name]and f.read(1)==b'','index file digest '+name)
            sizes[name]=q.file_size
        return sizes,dict(indexSHA256=ptr['sha256'],zipBytes=n,copiesComparedBytewise=len(streams),
                          memberCount=len(members),archivePayloadCount=len(sizes),archivePayloadBytes=sum(sizes.values()),
                          addedManifestBytes=members[SHA].file_size)
def inspect_file_set(root,archive,units):
    need(root.is_dir()and not root.is_symlink(),'archive root')
    paths=[]
    for top,dirs,files in os.walk(root,followlinks=False):
        for n in dirs+files:
            p=Path(top)/n;need(not p.is_symlink(),'symlink '+p.name)
            if n in files:
                need(p.is_file(),'irregular archive member');paths.append(p.relative_to(root).as_posix())
    unique(paths,'physical directory')
    expected=set(archive)|{SHA}
    missing=sorted(expected-set(paths));extra=sorted(set(paths)-expected)
    need(not missing,'missing archive members '+str(missing[:4]))
    aux={u['path']:u for u in units if u['path'].startswith('parts/')or u['path']==INDEX}
    for n in extra:
        need(n in aux,'unlisted archive file '+n);u=aux[n]
        with one(root,n).open('rb')as stream:
            need(hashstream(stream,u['bytes'])==u['sha256']and not stream.read(1),'extra transfer file '+n)
    return extra
def check_physical(root,arch,direct,units,zsizes):
    extras=inspect_file_set(root,arch,units)
    sums=data(root,SHA,PIN['archive.sha256'])
    need(manifest(sums,600)==arch,'archive side manifest')
    native=loads(data(root,SHARED[-1],arch[SHARED[-1]]))['files']
    need(set(native)=={'master','clean'},'native groups')
    lookup={};logical={k:hashlib.sha256()for k in native}
    for kind,m in native.items():
        size=0;need(len(m['parts'])==61,'native part count')
        for j,p in enumerate(m['parts'],1):
            name='母版分卷/'+p['name'];lookup[name]=kind
            need(p['offset']==size and p['name']=='SOL1000-'+kind+'.mov.%03d'%j,'native sequence')
            need((p['sha256'],p['bytes'],kind)==(arch[name],direct[name]['bytes'],direct[name]['group']),'native manifest')
            size+=p['bytes']
        need(size==m['bytes'],'native sum')
    seen=set();out={};counter=collections.Counter()
    # Order the 61 volumes by stream offset even if inventory lines get sorted differently.
    ordered=[n for n in arch if n not in lookup]+sorted(lookup)
    for name in ordered:
        f=one(root,name);before=identity(f);size=before[2]
        r=direct.get(name);group=r['group']if r else 'index'
        need(size==int(r['bytes']if r else zsizes[name]),'physical size '+name)
        with f.open('rb')as stream:
            if r and 'parts' in r:
                combined=hashlib.sha256()
                for p in r['parts']:
                    need(hashstream(stream,p['bytes'],combined)==p['sha256'],'transport range '+p['name'])
                    counter['transportRanges']+=1
                digest=combined.hexdigest()
            elif name in lookup:digest=hashstream(stream,size,logical[lookup[name]])
            else:digest=hashstream(stream,size)
            need(not stream.read(1),'extra bytes '+name)
        need(digest==arch[name] and identity(f)==before,'physical content '+name)
        out[name]={'bytes':size,'sha256':digest,'group':group}
        seen.add(name)
    need(seen==set(arch),'incomplete scan')
    full={}
    for k,v in logical.items():
        m=native[k]
        need(v.hexdigest()==m['sha256'],'master stream '+k)
        full[k]={key:m[key]for key in ('file','bytes','sha256')}
    return [dict(line=j,path=n,**out[n]) for j,n in enumerate(arch,1)],dict(
        nativeConcatenations=full,transportRanges=counter['transportRanges'],otherVerifiedPaths=extras,
        manifestBytes=len(sums),payloadBytes=sum(d['bytes']for d in out.values()))

# Execute only the digest-pinned helper, exclusively with "list". The child
# receives no script path via its working directory and is forbidden to call
# the socket or filesystem-write APIs. It uses the inventory catalog explicitly.
LIST_CHILD=r"""
import hashlib,os,sys
def guard(event,args):
    if event.startswith(('socket.','subprocess.','urllib.','http.client.')):raise RuntimeError('network/process disabled')
    if event in ('os.remove','os.rename','os.mkdir','os.rmdir','os.system','os.symlink','os.link','os.chmod','os.truncate'):
        raise RuntimeError('write disabled')
    if event=='open' and (args[2] or 0)&(os.O_CREAT|os.O_WRONLY|os.O_RDWR|os.O_TRUNC|os.O_APPEND):raise RuntimeError('write disabled')
sys.addaudithook(guard)
name,digest,group,catalog=sys.argv[1:]
code=sys.stdin.buffer.read()
if hashlib.sha256(code).hexdigest()!=digest:raise RuntimeError('helper fingerprint')
sys.argv=[name,'list',group,'--catalog',catalog]
env={'__name__':'__main__','__file__':name}
exec(compile(code,name,'exec'),env)
"""
def list_helper(source,filename,cat,group):
    cmd=[sys.executable,'-IBS','-X','utf8','-c',LIST_CHILD,str(filename),PIN[HELPER],group,str(cat)]
    run=subprocess.run(cmd,input=source,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
    need(run.returncode==0 and not run.stderr,'pinned list process '+group+' exit '+str(run.returncode))
    lines=run.stdout.decode('utf8').splitlines()
    need(lines[0]=='清单 SHA-256 '+PIN[CAT],'helper catalog identity')
    m=re.fullmatch(r'成品 (\d+) 件，下载文件 (\d+) 个，合计 (\d+) 字节。',lines[1]);need(m,'list summary')
    divider=lines.index('分组 字节数 保存路径 SHA-256')
    rows=[]
    for line in lines[divider+1:]:
        g,n,path,digest=line.split(' ');rows.append((g,int(n),path,digest))
    joined=[]
    for line in lines[2:divider]:
        kind,g,n,path,digest=line.split(' ');need(kind=='合并为','merge notation')
        joined.append((g,int(n),path,digest))
    return tuple(map(int,m.groups())),joined,rows,sha(('\n'.join(lines)+'\n').encode())
def selections(direct):
    out={g:set()for g in GROUPS}
    for n,d in direct.items():
        if n==INDEX:pass
        elif n in SHARED:
            for k in ('clean','master'):out[k].add(n)
        elif n.startswith('母版分卷/'):
            m=re.fullmatch(r'母版分卷/SOL1000-(master|clean)\.mov\.(\d{3})',n)
            need(m and 1<=int(m[2])<=61,'unknown native volume')
            out[m[1]].add(n)
        else:
            need(d['group']in GROUPS[:5],'direct role')
            out[d['group']].add(n)
        out['all'].add(n)
    return out
def selected(want,direct,units):
    sets={n for n in want};parcel=[t for t in units if t['item']in sets]
    need(len(sets)>0 and len(parcel)==len({p['path']for p in parcel}),'empty or duplicated transport')
    result=dict(transportObjects=len(parcel),transportBytes=sum(u['bytes']for u in parcel),mergedItems=len(sets),
                mergedBytes=sum(direct[n]['bytes']for n in sets))
    need(result['transportBytes']==result['mergedBytes'],'merged byte conservation')
    return result
def compare_list(want,got,rows,allunits):
    hdr,joined,detail,_=got
    need(hdr==(want['mergedItems'],want['transportObjects'],want['transportBytes']),'list count mismatch')
    need(joined==[(r['group'],r['bytes'],r['path'],r['sha256'])for r in rows if 'parts'in r],'wrong list merge identity')
    need(detail==[(u['group'],u['bytes'],u['path'],u['sha256'])for u in allunits],'wrong list object identity')
def check_groups(source,filename,inventory_root,direct,units):
    groups=selections(direct);summary={};helperhash={}
    for name in GROUPS:
        ns=groups[name];summary[name]=selected(ns,direct,units)
        got=list_helper(source,filename,inventory_root/CAT,name)
        compare_list(summary[name],got,[d for n,d in direct.items()if n in ns],[u for u in units if u['item']in ns])
        helperhash[name]=got[-1]
    shared=groups['master']&groups['clean']
    need(shared==set(SHARED),'master/clean intersection')
    seven=set().union(*(groups[g]for g in GROUPS[:-1]))
    need(groups['all']-seven=={INDEX},'missing all-only item')
    seven_sum=sum(summary[x]['transportBytes']for x in GROUPS[:-1])
    both=groups['master']|groups['clean']
    union=dict(sharedOnly=selected(shared,direct,units),masterPlusClean=selected(both,direct,units),
               sevenWithoutIndex=selected(seven,direct,units),indexOnly=selected({INDEX},direct,units))
    need(seven_sum-union['sharedOnly']['mergedBytes']==union['sevenWithoutIndex']['mergedBytes'],'shared object accounting')
    # Check every possible nonempty combination. The second method starts at
    # the individual transports, not at catalog items.
    distinct=set();proof=[]
    for k in range(1,len(GROUPS)+1):
        for combo in combinations(GROUPS,k):
            names=set().union(*(groups[g]for g in combo))
            totals=selected(names,direct,units)
            wire=[v for v in units if 'all'in combo or v['group']in combo or
                  (v['group']=='shared'and set(combo)&{'master','clean'})]
            need({u['item']for u in wire}==names and len(wire)==totals['transportObjects'] and
                 sum(v['bytes']for v in wire)==totals['transportBytes'],'independent union '+','.join(combo))
            distinct.add(frozenset(names));proof.append([combo,totals])
    need((len(proof),len(distinct))==(255,128),'combination coverage')
    combos=dict(nonemptySelections=len(proof),differentUnions=len(distinct),proofSHA256=sha(encoded(proof)))
    return summary,helperhash,union,combos
def collisions(rows,direct,units):
    def by(key):
        groups=collections.defaultdict(list)
        for r in rows:groups[key(r)].append(r)
        return [v for v in groups.values()if len(v)>1]
    names=by(lambda r:norm(PurePosixPath(r['path']).name));dups=by(lambda r:r['sha256'])
    samebytes=sum((len(g)-1)*g[0]['bytes']for g in dups)
    detail=[dict(sha256=g[0]['sha256'],bytesEach=g[0]['bytes'],lines=[v['line']for v in g],paths=[v['path']for v in g])for g in dups]
    bare=[dict(name=PurePosixPath(g[0]['path']).name,lines=[r['line']for r in g],differentSHA256=len({r['sha256']for r in g}))for g in names]
    layers=collections.defaultdict(lambda:collections.defaultdict(set))
    for k,group in [('archive',rows),('items',list(direct.values())),('transport',units)]:
        for r in group:layers[r['sha256']][k].add(r['path'])
    joint=collections.Counter('+'.join(v) for v in layers.values())
    aliases=[dict(sha256=digest,layers={k:sorted(v)for k,v in links.items()})for digest,links in layers.items()
             if len(links)>1 and len(set().union(*links.values()))>1]
    same_tuple=by(lambda r:(norm(PurePosixPath(r['path']).name),r['bytes'],r['sha256']))
    same_name_size=by(lambda r:(norm(PurePosixPath(r['path']).name),r['bytes']))
    brief=dict(archivePaths=len(rows),uniqueDigests=len({r['sha256']for r in rows}),sameDigestGroups=len(dups),
               sameDigestPaths=sum(map(len,dups)),wronglyDroppedPaths=sum(len(g)-1 for g in dups),
               wronglyDroppedBytes=samebytes,basenameGroups=len(names),affectedByBasename=sum(map(len,names)),
               basenameMixedDigestGroups=sum(r['differentSHA256']>1 for r in bare),sameBasenameAndSizeGroups=len(same_name_size),
               identicalBasenameSizeDigestGroups=len(same_tuple),caseFoldFullPathConflicts=0)
    return dict(summary=brief,sameDigest=detail,repeatedBasename=bare,digestLayerCombinations=dict(joint),
                crossLayerDifferentPaths=aliases)
def strict_pair(expected,actual):
    # One physical file can satisfy exactly one required path. This remains
    # true for equal bytes, hashes and basenames at separate paths.
    unique([u['path']for u in actual],'physical input')
    a={r['path']:(r['bytes'],r['sha256'])for r in actual}
    e={r['path']:(r['bytes'],r['sha256'])for r in expected}
    need(len(a)==len(e) and set(a)==set(e),'missing or unexpected relative path')
    need(a==e,'wrong bytes at name')
def negative_checks(rows,direct,units,risks):
    faults=[]
    def reject(label,fn,rule):
        try:fn()
        except ValueError as e:
            need(rule in str(e),'wrong reason '+label)
            faults.append(label);return
        raise ValueError('accepted bad fixture '+label)
    def changed(j,**kw):
        tmp=rows.copy();tmp[j]=dict(tmp[j],**kw)
        return tmp
    strict_pair(rows,list(reversed(rows)))
    pair=risks['sameDigest'][0]['lines'];i,j=[n-1 for n in pair]
    reject('missing identical twin',lambda:strict_pair(rows,rows[:j]+rows[j+1:]),'missing')
    reject('use one twin twice',lambda:strict_pair(rows,changed(j,path=rows[i]['path'])),'duplicate relative')
    reject('same name wrong bytes',lambda:strict_pair(rows,changed(2,sha256='0'*64)),'wrong bytes')
    reject('same name wrong size',lambda:strict_pair(rows,changed(2,bytes=rows[2]['bytes']+1)),'wrong bytes')
    reject('case collision',lambda:strict_pair(rows,changed(j,path='license')),'duplicate relative')
    reject('unicode composition collision',lambda:unique(['a/é','a/e\u0301'],'paths'),'duplicate relative')
    reject('parent escape',lambda:strict_pair(rows,changed(0,path='../LICENSE')),'unsafe path')
    reject('absolute path',lambda:strict_pair(rows,changed(0,path='/LICENSE')),'unsafe path')
    a,b=[k-1 for k in next(v['lines']for v in risks['repeatedBasename']if v['differentSHA256']>1)[:2]]
    mixed=rows.copy();mixed[a]=dict(rows[a],path=rows[b]['path']);mixed[b]=dict(rows[b],path=rows[a]['path'])
    reject('swap same basenames between levels',lambda:strict_pair(rows,mixed),'wrong bytes')
    parts=next(d for d in direct.values()if 'parts'in d)
    reject('permuted transport',lambda:transport([dict(parts,parts=parts['parts'][::-1])]),'part order')
    reject('missing transport tail',lambda:transport([dict(parts,parts=parts['parts'][:-1])]),'part sizes')
    repeated=units+[next(v for v in units if v['group']=='shared')]
    reject('count shared helper twice',lambda:selected(direct,direct,repeated),'duplicated transport')
    return faults

def run(o):
    paths=[o.out/p for p in ('archive-600.json','matching-risks.json','group-check.json')]
    need(not o.out.exists()or (o.out.is_dir()and not o.out.is_symlink()),'result directory')
    need(all(not p.exists()and not p.is_symlink()for p in paths),'choose a new result directory')
    src,arch,direct,units=inventory(o.inventory,o.restore)
    summary,helper,union,combinations_=check_groups(src,o.restore or Path(HELPER),o.inventory,direct,units)
    sizes,idx=verify_index(o.index,o.compare_index,direct,arch)
    rows,scan=check_physical(o.archive,arch,direct,units,sizes)
    risk=collisions(rows,direct,units)
    negatives=negative_checks(rows,direct,units,risk)
    need(scan['payloadBytes']==summary['all']['mergedBytes']-idx['zipBytes']+idx['archivePayloadBytes'],'archive byte bridge')
    need(len(rows)==summary['all']['mergedItems']-1+idx['archivePayloadCount']==600,'archive count bridge')
    need(scan['transportRanges']==63,'transport range coverage')
    files=[encoded(rows),encoded(risk)]
    report=dict(schema='sol1000.parcel-audit.1',status='PASS',checkerSHA256=sha(Path(__file__).read_bytes()),
                inputs=PIN,files={p.name:dict(sha256=sha(b),bytes=len(b))for p,b in zip(paths,files)},
                archive=dict(items=len(rows),**scan),index=idx,groups=summary,unions=union,combinationChecks=combinations_,
                helperListSHA256=helper,transportManifest=dict(entries=67,parts=63,index=1,bootstrap=3),
                duplicateRisk=risk['summary'],rejected=negatives,
                scope='Fixed 600-path archive only. The catalog counts its unopened index ZIP once. Native 61-volume sets stay split in catalog item counts.')
    files.append((json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode())
    o.out.mkdir(parents=True,exist_ok=True)
    for p,b in zip(paths,files):
        with p.open('xb')as h:h.write(b)
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive',type=Path,required=True,help='expanded 600-entry archive including SHA256SUMS')
    ap.add_argument('--inventory',type=Path,default=Path(__file__).resolve().parent,help='inventory folder with pinned catalog and resume ZIP')
    ap.add_argument('--index',type=Path,required=True,help='original red-day-archive-index.zip, not an extracted directory')
    ap.add_argument('--compare-index',type=Path,help='optional second copy for byte-level comparison')
    ap.add_argument('--restore',type=Path,help='optional external restore-release.py, must match digest-pinned copy in resume ZIP')
    ap.add_argument('--out',type=Path,required=True,help='directory for three new evidence files')
    try:
        d=run(ap.parse_args())
        print('PASS',d['archive']['items'],d['archive']['payloadBytes'],'bytes')
        for k,v in d['groups'].items():print(k,v['transportObjects'],v['transportBytes'],v['mergedItems'],v['mergedBytes'])
    except (ValueError,KeyError,IndexError,TypeError,zipfile.BadZipFile,EOFError,OSError,subprocess.TimeoutExpired)as e:
        print('FAIL',str(e),file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
