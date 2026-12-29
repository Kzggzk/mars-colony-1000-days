"""SOL 1000 Release reader. Python 3.9+. Only 'fetch' contacts GitHub.
All operations are scoped to the supplied directory and a fixed public repository.
"""
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
import argparse,hashlib,http.client,json,os,re,sys,time,unicodedata,urllib.request,zipfile
ROOT=Path(__file__).resolve().parent
BASE='https://github.com/Kzggzk/mars-colony-1000-days/releases/download/'
TAG='v1.0.0'
INDEX='red-day-archive-index.zip'
PIN=''  # The distributed helper carries the digest of its companion catalog.
BLOCK=1024*1024
GROUPS=('start','movies','editing','research','source','master','clean','all')
def check(ok,msg):
    if not ok:raise ValueError(msg)
def key(s):
    return unicodedata.normalize('NFC',s).casefold()
def relative(s):
    check(isinstance(s,str) and s and len(s)<430 and not any(ord(c)<32 or c in '\\:*?"<>|' for c in s),'不合规的文件名')
    p=PurePosixPath(s)
    check(not p.is_absolute()and p.as_posix()==s and s!='.'and all(q not in {'.','..'}and q[-1]not in '. 'for q in p.parts),'非法相对路径')
    return p
def path(root,name):
    x=root
    check(not x.is_symlink(),'拒绝符号链接目录')
    for part in relative(name).parts:
        x=x/part
        check(not x.is_symlink(),'拒绝符号链接 '+name)
    return x
def sha(f):
    h=hashlib.sha256()
    with f.open('rb')as s:
        for b in iter(lambda:s.read(4*BLOCK),b''):h.update(b)
    return h.hexdigest()
def valid(f,r):
    return not f.is_symlink()and f.is_file() and f.stat().st_size==r['bytes'] and sha(f)==r['sha256']
def validate(r):
    check(type(r.get('bytes'))is int and 0<r['bytes']<2**31 and re.fullmatch('[a-f0-9]{64}',r.get('sha256','')),'错误的字节数或散列')
def read_catalog(f,pin):
    check(f.is_file()and not f.is_symlink()and f.stat().st_size<3000000,'缺少可信清单 '+f.name)
    actual=sha(f)
    if pin:check(pin.lower()==actual,'清单指纹不符')
    print('清单 SHA-256',actual,flush=True)
    d=json.loads(f.read_bytes())
    check(d.get('schema')=='sol1000/release-1'and d.get('tag')==TAG,'未知清单版本')
    check(re.fullmatch('[0-9a-f]{64}',d.get('checksum','')),'目录总表摘要格式不符')
    items=d['items'];names=set();assets=set()
    check(isinstance(items,list)and 1<=len(items)<=500,'清单长度')
    for r in items:
        validate(r)
        p=relative(r['path']);name=p.name
        check(key(r['path'])not in names,'重复目标');names.add(key(r['path']))
        check(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,166}',name),'不合法的发行名')
        if len(p.parts)==2 and p.parts[0]=='母版分卷':
            check(r['group']in ('clean','master','shared')and (re.fullmatch(r'SOL1000-(master|clean)\.mov\.0(?:0[1-9]|[1-5]\d|6[01])',name) or name in ('README.md','red-day-masters.json','join-masters.py')),'母版清单名称')
        else:
            check(len(p.parts)==1 and name.startswith('red-day-')and r['group']in GROUPS[:-1]+('index',),'文件名或用途')
        check((r['path']==INDEX)==(r['group']=='index'),'入口名与用途不匹配')
        if len(p.parts)==2:
            kind='master' if name.startswith('SOL1000-master.')else 'clean' if name.startswith('SOL1000-clean.')else 'shared'
            check(r['group']==kind,'母版分组不匹配')
        else:check(r['group']not in ('master','clean','shared'),'非母版文件分组不符')
        units=r.get('parts',[dict(name=name,bytes=r['bytes'],sha256=r['sha256'])])
        check(isinstance(units,list)and 0<len(units)<=999,'分片数')
        for i,t in enumerate(units,1):
            validate(t)
            wanted=name+('.part%03d'%i if 'parts'in r else '')
            check(t['name']==wanted and key(wanted)not in assets,'分片序号或名称冲突')
            assets.add(key(wanted))
        check(sum(t['bytes']for t in units)==r['bytes'],'分片长度不符')
    check(key(INDEX)in names,'缺少索引包')
    return d
class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlsplit(newurl)
        check(u.scheme=='https'and u.hostname in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com')and u.port in(None,443)and not u.username and not u.password,'下载跳转域名异常')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def write_checked(src,tmp,offset,n):
    with tmp.open('ab' if offset else 'wb')as target:
        check(target.tell()==offset,'续传偏移不正确')
        while True:
            buf=src.read(BLOCK)
            if not buf:break
            check(target.tell()+len(buf)<=n,'返回内容长于清单')
            target.write(buf)
        target.flush()
        os.fsync(target.fileno())
        if target.tell()!=n:raise IOError('not complete')
def remote(f,r,tag,attempts=5,opener=None):
    check(not f.is_symlink(),'拒绝重定向文件')
    if valid(f,r):return
    check(not f.exists(),'已有同名文件且校验不同，请先移开 '+f.name)
    f.parent.mkdir(parents=True,exist_ok=True)
    tmp=f.with_name(f.name+'.download')
    check(not tmp.is_symlink()and(not tmp.exists()or tmp.is_file()),'临时文件异常')
    client=opener or urllib.request.build_opener(Redirect)
    for i in range(attempts):
        try:
            start=tmp.stat().st_size if tmp.exists()else 0
            check(start<=r['bytes'],'临时文件过长，请另存 '+tmp.name)
            if start<r['bytes']:
                url=BASE+tag+'/'+f.name
                req=urllib.request.Request(url,headers={'User-Agent':'SOL1000-verify/1','Range':'bytes=%d-'%start,'Accept-Encoding':'identity'})
                with client.open(req,timeout=120)as answer:
                    if answer.status==206:
                        expected='bytes %d-%d/%d'%(start,r['bytes']-1,r['bytes'])
                        check(answer.headers.get('Content-Range','').strip()==expected,'服务器的续传范围不符')
                    else:
                        check(answer.status==200,'没有取得发行文件');start=0
                    write_checked(answer,tmp,start,r['bytes'])
            check(valid(tmp,r),'临时件指纹不符，请先移开 '+tmp.name)
            check(not f.exists()and not f.is_symlink(),'目标在下载时发生变更')
            tmp.rename(f)
            return
        except (OSError,EOFError,http.client.HTTPException)as e:
            print('中断',f.name,'第',i+1,'次',type(e).__name__,flush=True)
            if i+1==attempts:raise ValueError('保留断点。请重新执行同一命令 '+f.name) from None
            time.sleep(min(20,2**i))
def recover(root,r,net):
    f=path(root,r['path'])
    if valid(f,r):return '已有'
    check(not f.exists(),'存在不同文件，请先移开 '+r['path'])
    tag='masters-'+TAG if '/'in r['path']else TAG
    if 'parts'not in r:
        check(net,'缺件 '+r['path']);remote(f,r,tag);return '下载'
    pieces=[]
    for v in r['parts']:
        item=path(root,'parts/'+v['name'])
        if net:remote(item,v,tag)
        check(valid(item,v),'分片不符 '+item.name)
        pieces.append(item)
    f.parent.mkdir(parents=True,exist_ok=True)
    tmp=f.with_name(f.name+'.assembling')
    check(not tmp.exists()and not tmp.is_symlink(),'请先移开 '+tmp.name)
    with tmp.open('xb')as out:
        for segment in pieces:
            with segment.open('rb')as src:
                for b in iter(lambda:src.read(BLOCK),b''):out.write(b)
        out.flush();os.fsync(out.fileno())
    check(valid(tmp,r)and not f.exists()and not f.is_symlink(),'合并校验未通过')
    tmp.rename(f)
    return '合并'
def inside(root,index,create,catalog):
    # Only the small navigation package is extracted. No ZIP-provided file is executed.
    f=path(root,index['path'])
    check(valid(f,index),'请先取得已核验的入口包')
    with zipfile.ZipFile(f)as z:
        check(len(z.infolist())<=3000 and sum(x.file_size for x in z.infolist())<650*1024**2,'索引包尺寸')
        seen=set();pairs={}
        for q in z.infolist():
            relative(q.filename)
            check(not q.is_dir()and not q.flag_bits&1 and q.external_attr>>28 in (0,8) and key(q.filename)not in seen,'索引包含重复或异常文件')
            check(not q.filename.startswith(('red-day-','母版分卷/','parts/')),'索引与媒体目录重叠')
            seen.add(key(q.filename));pairs[q.filename]=q
        check({'index.html','SHA256SUMS','check-delivery.py'}<=set(pairs),'入口包不完整')
        raw=z.read('SHA256SUMS')
        check(hashlib.sha256(raw).hexdigest()==catalog['checksum'],'目录总表摘要不符')
        h={};folded=set()
        for line in raw.decode('utf-8').splitlines():
            digest,_,n=line.partition('  ');relative(n)
            check(re.fullmatch('[0-9a-f]{64}',digest)and n not in h,'损坏的目录散列')
            check(key(n) not in folded and key(n)!=key('SHA256SUMS'),'目录总表重名或自引用')
            folded.add(key(n));h[n]=digest
        published={r['path']:r['sha256']for r in catalog['items']if r['path']!=INDEX}
        check(set(h)==(set(pairs)-{'SHA256SUMS'})|set(published),'目录总表、索引及清单的文件集合不一致')
        check(all(h[k]==v for k,v in published.items()),'目录总表与发行指纹不一致')
        for name,info in pairs.items():
            target=path(root,name)
            b=z.read(info)
            digest=hashlib.sha256(b).hexdigest()
            if name!='SHA256SUMS':check(h.get(name)==digest,'入口文件不符 '+name)
            if target.exists():check(target.is_file()and sha(target)==digest,'已有不同文件 '+name)
            elif create:
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb')as stream:stream.write(b)
            else:raise ValueError('未组装本地入口 '+name)
        for filename,digest in h.items():
            obj=path(root,filename)
            check(obj.is_file()and sha(obj)==digest,'完整归档校验失败 '+filename)
    print('完整核对',len(h),'项。打开 index.html 即可放映。',flush=True)
def select(items,group):
    q=[r for r in items if group=='all'or r['group']==group or (group in ('master','clean')and r['group']=='shared')]
    check(q,'无此组');return q
def selection(items,group,only=None):
    entries=select(items,group)
    if not only:return entries
    check(group in ('start','movies','editing','research','source'),'单件限用于非母版的具体分组。all 始终校验整套。')
    found=[r for r in entries if r['path'] in only]
    check(len(found)==len(only)and len(set(only))==len(only),'指定名称重复或不存在于本组。用 list 查看准确文件名。')
    return found
def transport(entries):
    for r in entries:
        if 'parts' in r:
            for p in r['parts']:yield r['group'],'parts/'+p['name'],p
        else:yield r['group'],r['path'],r
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['list','verify','join','fetch'],default='list',nargs='?')
    p.add_argument('group',choices=GROUPS,default='all',nargs='?')
    p.add_argument('--dir',type=Path,default=Path('SOL1000-delivery'))
    p.add_argument('--catalog',type=Path,default=ROOT/'red-day-catalog.json')
    p.add_argument('--sha256',default='')
    p.add_argument('--only',action='append',metavar='FILE',help='只取所选非母版组中的指定整件，可重复。all 始终核验整套。')
    o=p.parse_args()
    if PIN and o.sha256:check(PIN==o.sha256.lower(),'清单与工具版本不符')
    d=read_catalog(o.catalog,PIN or o.sha256)
    items=selection(d['items'],o.group,o.only)
    files=list(transport(items))
    size=sum(r['bytes']for r in items)
    check(size==sum(r['bytes']for _,_,r in files),'传输长度与输出不符')
    print('成品',len(items),'件，下载文件',len(files),'个，合计',size,'字节。')
    if o.action=='list':
        for r in items:
            if 'parts'in r:print('合并为',r['group'],r['bytes'],r['path'],r['sha256'])
        print('分组 字节数 保存路径 SHA-256')
        for g,n,r in files:print(g,r['bytes'],n,r['sha256'])
        return
    if o.action=='fetch':check(bool(PIN or o.sha256),'源码版联网前须传入可信清单 --sha256')
    if o.action in ('fetch','join'):o.dir.mkdir(parents=True,exist_ok=True)
    for n,r in enumerate(items,1):
        if o.action=='verify':
            check(valid(path(o.dir,r['path']),r),'缺失或损坏 '+r['path']);act='复核'
        else:act=recover(o.dir,r,o.action=='fetch')
        print('%d/%d'%(n,len(items)),act,r['path'],flush=True)
    if o.group=='all':inside(o.dir,next(r for r in items if r['path']==INDEX),o.action!='verify',d)
    if o.only:print('PASS 单件',*o.only)
    else:print('PASS',o.group)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile,EOFError)as e:
        print('未通过',str(e)if isinstance(e,ValueError)else type(e).__name__,file=sys.stderr)
        sys.exit(2)
