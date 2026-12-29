"""Join the official SOL 1000 ProRes masters. Local verification is the default.
Python 3.9+. The optional fetch action uses only the public GitHub release.
"""
from pathlib import Path
from contextlib import contextmanager
import argparse,hashlib,json,os,sys,shutil,time,urllib.request,urllib.error
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parent
MANIFEST="red-day-masters.json"
LOCK="30968256c91b260221571f49ea4676b95ee2d62f627e6b20a8c17d9b80baeb6c"
URL="https://github.com/Kzggzk/mars-colony-1000-days/releases/download/masters-v1.0.0/"
BLOCK=4*1024*1024

def check(ok,message):
    if not ok:raise ValueError(message)
def digest(path):
    h=hashlib.sha256()
    with path.open("rb")as f:
        for b in iter(lambda:f.read(BLOCK),b""):h.update(b)
    return h.hexdigest()
def exact(path,d):
    return path.is_file() and not path.is_symlink() and path.stat().st_size==d["bytes"] and digest(path)==d["sha256"]
def inventory(path):
    check(path.is_file() and not path.is_symlink()and digest(path)==LOCK,"清单缺失或 SHA-256 不符")
    records=json.loads(path.read_bytes())['files']
    for k,r in records.items():
        offset=0
        for j,v in enumerate(r['parts'],1):
            check(v['name']==f'SOL1000-{k}.mov.{j:03}' and v['offset']==offset and v['bytes']>0,"卷序或偏移不符")
            offset+=v['bytes']
        check(offset==r['bytes'] and Path(r['file']).name==r['file'],"长度不符")
    return records

class SecureRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,message,headers,newurl):
        u=urlparse(newurl)
        check(u.scheme=="https" and (u.hostname=="github.com" or (u.hostname or "").endswith(".githubusercontent.com")),"下载跳转域名异常")
        return super().redirect_request(request,fp,code,message,headers,newurl)

def fetch(root,v):
    file=root/v['name']
    if exact(file,v):return
    check(not file.exists()and not file.is_symlink(),f"存在损坏文件。请移到别处再下载 {file.name}")
    tmp=root/(v['name']+'.part')
    check(not tmp.is_symlink(),"禁止符号链接缓存")
    dl=urllib.request.build_opener(SecureRedirect)
    for n in range(5):
        try:
            offset=tmp.stat().st_size if tmp.exists()else 0
            if offset>v['bytes']:raise ValueError('临时卷过长，请移开 '+tmp.name)
            if offset<v['bytes']:
                req=urllib.request.Request(URL+v['name'],headers={"User-Agent":"SOL1000/1.0","Range":f"bytes={offset}-","Accept-Encoding":"identity"})
                with dl.open(req,timeout=120)as response:
                    if response.status==206:
                        check(response.headers.get('Content-Range','').startswith('bytes '+str(offset)+'-'),'续传位置不符')
                    else:
                        check(response.status==200,'未获得文件')
                        offset=0
                    with tmp.open('ab' if offset else 'wb') as dest:
                        for chunk in iter(lambda:response.read(BLOCK),b''):
                            check(dest.tell()+len(chunk)<=v['bytes'],'响应过长')
                            dest.write(chunk)
            if tmp.stat().st_size<v['bytes']:raise IOError('incomplete')
            check(exact(tmp,v),'下载校验未过，请移开 '+tmp.name)
            check(not file.exists(),'同名文件已存在')
            tmp.rename(file)
            print('下载通过',file.name,flush=True)
            return
        except (OSError,urllib.error.URLError) as e:
            if n==4:raise OSError(f"下载未完成。已有正确分卷会保留。{file.name} {type(e).__name__}")from None
            time.sleep(2**n)

def verify(root,d):
    bad=[v['name']for v in d['parts']if not exact(root/v['name'],v)]
    check(not bad,'缺失或损坏的卷 '+', '.join(bad))
    print('分卷通过',d['file'],len(d['parts']),flush=True)

def join(root,out,d):
    out.mkdir(parents=True,exist_ok=True)
    dest=out/d['file']
    if exact(dest,d):
        print('已有完整成片',dest.name)
        return
    check(not dest.exists()and not dest.is_symlink(),'同名成片已存在且与原指纹不同，不覆盖。'+dest.name)
    tmp=out/(dest.name+'.joining')
    check(not tmp.is_symlink()and not tmp.exists(),'请先移开上次中断的合并文件 '+tmp.name)
    check(shutil.disk_usage(out).free>d['bytes'],'剩余空间不足。请使用支持大文件的卷。')
    h=hashlib.sha256()
    try:
        with tmp.open('xb')as f:
            for v in d['parts']:
                source=root/v['name']
                check(not source.is_symlink()and source.is_file(),'缺少分卷 '+v['name'])
                check(f.tell()==v['offset'],'拼接偏移错误')
                part=hashlib.sha256()
                with source.open('rb')as src:
                    for b in iter(lambda:src.read(BLOCK),b''):
                        f.write(b)
                        h.update(b)
                        part.update(b)
                check(f.tell()==v['offset']+v['bytes']and part.hexdigest()==v['sha256'],'分卷损坏 '+v['name'])
            f.flush()
            os.fsync(f.fileno())
        check(h.hexdigest()==d['sha256']and exact(tmp,d),'整片复读校验失败')
        check(not dest.exists()and not dest.is_symlink(),'同名成片已存在')
        tmp.rename(dest)
        print('合并通过',dest.name,d['bytes'],h.hexdigest(),flush=True)
    except BaseException:
        if tmp.is_file() and not tmp.is_symlink():tmp.unlink()
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['verify','fetch','join','list'],nargs='?',default='verify')
    p.add_argument('edition',choices=['master','clean','both'],nargs='?',default='both')
    p.add_argument('--dir',type=Path,default=ROOT,help='清单和分卷目录')
    p.add_argument('--out',type=Path,help='合并目的目录。默认放在分卷目录下的 movies')
    args=p.parse_args()
    src=args.dir.resolve()
    if args.action=='fetch':
        src.mkdir(exist_ok=True,parents=True)
        fetch(src,{'name':MANIFEST,'bytes':26977,'sha256':LOCK})
    info=inventory(src/MANIFEST)
    for key,rec in info.items():
        if args.edition not in ('both',key):continue
        if args.action=='list':
            print(key,rec['file'],len(rec['parts']),rec['bytes'],rec['sha256'])
        if args.action=='fetch':
            for r in rec['parts']:fetch(src,r)
        if args.action=='verify':verify(src,rec)
        if args.action=='join':join(src,args.out or src/'movies',rec)
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError)as err:
        print('未通过',str(err),file=sys.stderr)
        sys.exit(2)
