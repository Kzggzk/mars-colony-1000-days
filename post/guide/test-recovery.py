"""Offline tests of exact-range resume and reconstruction, including malformed samples.
Use a disposable directory. All connections are test doubles.
"""
from pathlib import Path
import io, json, hashlib, urllib.error,contextlib, runpy, tempfile, zipfile
if not __debug__:raise SystemExit('Keep assertions enabled')
root=Path(__file__).resolve().parents[2]
read=runpy.run_path(str(root/'tools/restore-release.py'))
def h(b):return hashlib.sha256(b).hexdigest()
def rec(name,b):return dict(name=name,bytes=len(b),sha256=h(b))
bad=[];ok=[]
def rejected(name,call):
    try:call()
    except (ValueError,OSError,zipfile.BadZipFile):bad.append(name);return
    raise ValueError('unexpected acceptance '+name)
class Response(io.BytesIO):
    def __init__(self,data,start=0,status=206,corrupt=False):
        super().__init__(data[start:])
        self.status=status
        self.headers={'Content-Range':'bytes %d-%d/%d'%((start+1 if corrupt else start),len(data)-1,len(data))}
class Server:
    def __init__(self,payload,expect,cb):
        self.data,self.expect,self.reply=payload,expect,cb
        self.calls=0
    def open(self,r,timeout=None):
        self.calls+=1
        assert r.full_url.startswith(read['BASE']+'v1.0.0/')and timeout==120
        assert r.get_header('Range')=='bytes=%d-'%self.expect
        assert r.get_header('Accept-encoding')=='identity'
        return self.reply(self.data,self.expect)
def exercise(d):
    blob=bytes(range(256))*10333
    name='red-day-fixture.zip';r=rec(name,blob);target=d/name
    tmp=target.with_name(name+'.download')
    fn=lambda mock:read['remote'](target,r,read['TAG'],attempts=1,opener=mock)
    broken=Server(blob,0,lambda b,n:Response(b[:127],0,200))
    rejected('short response',lambda:fn(broken))
    assert tmp.read_bytes()==blob[:127]and not target.exists()
    wrong=Server(blob,127,lambda b,n:Response(b,n,206,True))
    rejected('wrong Content-Range',lambda:fn(wrong))
    assert tmp.read_bytes()==blob[:127]
    good=Server(blob,127,Response)
    fn(good);fn(good)
    assert good.calls==1 and target.read_bytes()==blob and not tmp.exists()
    ok.extend(['resume 206 from persisted offset 127','reuse existing good copy without contacting server'])
    target.rename(d/'verified-206')
    tmp.write_bytes(blob[:500])
    fn(Server(blob,500,lambda data,n:Response(data,0,200)))
    assert target.read_bytes()==blob
    ok.append('200 replaces a partial download without duplicating the prefix')
    target.write_bytes(b'keep')
    rejected('protect different completed target',lambda:fn(good))
    assert target.read_bytes()==b'keep'
    target.rename(d/'foreign')
    rejected('changed body',lambda:fn(Server(blob,0,lambda b,n:Response(b[:-1]+b'X'))))
    assert not target.exists()
    tmp.rename(d/'corrupt')
    rejected('longer body than recorded',lambda:fn(Server(blob,0,lambda b,n:Response(b+b'x',0,200))))
    tmp.rename(d/'oversized')
    tmp.write_bytes(blob)
    fn(good);assert good.calls==1 and target.read_bytes()==blob
    ok.append('finished temporary file is re-read and promoted without a new download')
    for name in ('../other','/root','C:/data','folder\\file','a//b','.','unsafe.','./unknown','a\nb'):
        rejected('invalid path '+repr(name),lambda:read['relative'](name))
    (d/'link').symlink_to(d/'foreign')
    rejected('symlink file',lambda:read['path'](d,'link'))
    (d/'redirect').symlink_to(d,target_is_directory=True)
    rejected('symlink ancestor',lambda:read['path'](d,'redirect/readme'))
    for url in ('http://github.com/','https://github.com.example.invalid/','https://github.com:8080/'):
        rejected('invalid host or scheme '+url,lambda:read['Redirect']().redirect_request(None,None,302,'',{},url))
    partdir=d/'parts';partdir.mkdir()
    blocks=[blob[:11],blob[11:9999],blob[9999:]]
    entry=rec('red-day-packed.zip',blob)
    entry['path']=entry.pop('name');entry['group']='start'
    entry['parts']=[rec(entry['path']+'.part%03d'%(i+1),b)for i,b in enumerate(blocks)]
    layout=list(read['transport']([entry]))
    assert [n for _,n,_ in layout]==['parts/red-day-packed.zip.part%03d'%k for k in (1,2,3)]
    assert [r['bytes'] for _,_,r in layout]==list(map(len,blocks))
    assert sum(r['bytes'] for _,_,r in layout)==entry['bytes']
    ok.append('manual transport lists all 3 raw pieces, lengths and relative paths')
    only=lambda tag,names:read['selection']([entry],tag,names)
    assert only('start',[entry['path']])==[entry]
    ok.append('individual complete file selection')
    rejected('cannot restrict verification of all',lambda:only('all',[entry['path']]))
    rejected('unknown file name',lambda:only('start',['mistake.zip']))
    rejected('duplicate selection',lambda:only('start',[entry['path']]*2))
    for t,b in zip(entry['parts'],blocks):(partdir/t['name']).write_bytes(b)
    (partdir/entry['parts'][1]['name']).write_bytes(b'broken')
    rejected('changed volume',lambda:read['recover'](d,entry,False))
    assert not (d/entry['path']).exists()
    (partdir/entry['parts'][1]['name']).write_bytes(blocks[1])
    assert read['recover'](d,entry,False)=='合并'and(d/entry['path']).read_bytes()==blob
    ok.append('correct reassembly of 3 uneven parts')
    index=d/read['INDEX'];meta={'index.html':b'checked html','check-delivery.py':b'# no execution','readme':b'abc'}
    meta['SHA256SUMS']=''.join(h(b)+'  '+x+'\n'for x,b in meta.items()).encode()
    meta['SHA256SUMS']+=(entry['sha256']+'  '+entry['path']+'\n').encode()
    control=dict(schema='sol1000/release-1',tag=read['TAG'],items=[entry],checksum=h(meta['SHA256SUMS']))
    def build(extra=None):
        with zipfile.ZipFile(index,'w')as z:
            for k,v in meta.items():z.writestr(k,v)
            if extra:z.writestr(extra,b'invalid')
        return dict(path=index.name,group='index',bytes=index.stat().st_size,sha256=read['sha'](index))
    for name in ('../bil','readME','red-day-shadow.zip','parts/f','母版分卷/a'):
        rejected('unsafe package name '+name,lambda:read['inside'](d,build(name),True,control))
    x=build();cat=d/'red-day-catalog.json'
    def put(x):
        cat.write_text(json.dumps(dict(control,items=x)),encoding='utf-8')
        return read['sha'](cat)
    control['items'].append(x)
    malformed=dict(control,checksum='not-a-digest')
    cat.write_text(json.dumps(malformed),encoding='utf-8')
    rejected('malformed archive checksum',lambda:read['read_catalog'](cat,read['sha'](cat)))
    pin=put([entry,x]);read['read_catalog'](cat,pin)
    rejected('wrong group for archive index',lambda:read['read_catalog'](cat,put([entry,dict(x,group='editing')])))
    rejected('wrong master group',lambda:read['read_catalog'](cat,put([x,dict(x,path='母版分卷/SOL1000-master.mov.028',group='clean')])))
    rejected('bare object masquerades as a master',lambda:read['read_catalog'](cat,put([dict(entry,group='clean'),x])))
    rejected('unexpected catalog digest',lambda:read['read_catalog'](cat,'0'*64))
    rejected('duplicate destination',lambda:read['read_catalog'](cat,put([entry,entry,x])))
    entry['parts'].reverse()
    rejected('altered volume sequence',lambda:read['read_catalog'](cat,put([entry,x])))
    entry['parts'].reverse()
    cat.write_text(json.dumps(dict(control,checksum='0'*64)),encoding='utf-8')
    tampered=read['read_catalog'](cat,read['sha'](cat))
    rejected('repinned catalog with false manifest digest',lambda:read['inside'](d,x,True,tampered))
    rejected('catalog dropped a delivered object',lambda:read['inside'](d,x,True,dict(control,items=[x])))
    rejected('archive and catalog disagree about media hash',lambda:read['inside'](d,x,True,dict(control,items=[dict(entry,sha256='0'*64),x])))
    assert not (d/'index.html').exists()
    read['inside'](d,x,True,control);read['inside'](d,x,False,control)
    ok.append('read-back of complete offline navigation package')
    (d/'index.html').write_bytes(b'edited')
    rejected('user edit cannot be replaced',lambda:read['inside'](d,x,True,control))
    assert(d/'index.html').read_bytes()==b'edited'
with contextlib.redirect_stdout(io.StringIO()),tempfile.TemporaryDirectory(prefix='sol1000-restore-')as wd:exercise(Path(wd))
print(json.dumps(dict(status='PASS',helperSHA256=read['sha'](root/'tools/restore-release.py'),scope='local fixture and simulated HTTP statuses, no network',positive=ok,negative=bad,accepted=len(ok),rejected=len(bad)),indent=2,ensure_ascii=False))
