"""Read-only SHA-256 check of a SOL 1000 delivery, with no network access."""
import hashlib, sys, re, argparse, unicodedata
from pathlib import Path,PurePosixPath
def digest(f):
    h=hashlib.sha256()
    with f.open('rb') as s:
        for b in iter(lambda:s.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()
def canonical(s):return unicodedata.normalize('NFC',s).casefold()
def read(folder):
    f=folder/'SHA256SUMS'
    if not f.is_file() or f.is_symlink():raise ValueError('找不到 SHA256SUMS')
    seen=set()
    for row in f.read_text(encoding='utf-8').splitlines():
        h,sep,name=row.partition('  ')
        p=PurePosixPath(name)
        if not sep or not re.fullmatch('[0-9a-f]{64}',h) or not name or p.is_absolute() or '\\' in name or ':' in name or '..' in p.parts or name!=p.as_posix() or name=='.':raise ValueError('清单格式无效')
        if canonical(name) in seen:raise ValueError('文件名冲突 '+name)
        seen.add(canonical(name))
        actual=folder
        for part in p.parts:
            actual=actual/part
            if actual.is_symlink():raise ValueError('不接受符号链接 '+name)
        yield name,h,actual
    if not seen:raise ValueError('空清单')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--only',nargs='+',help='只核对指定相对路径，未列项目不作判断')
    ap.add_argument('--manifest-sha256',help='从独立渠道取得的清单 SHA-256')
    o=ap.parse_args()
    items=list(read(o.dir))
    checksum=digest(o.dir/'SHA256SUMS')
    if o.manifest_sha256 and o.manifest_sha256.lower()!=checksum:raise ValueError('清单摘要不符')
    print('SHA256SUMS',checksum,flush=True)
    if o.only:
        chosen=set(o.only)
        items=[i for i in items if i[0] in chosen]
        if len(items)!=len(chosen):raise ValueError('清单内没有此路径')
    failures=0;size=0
    for n,(name,h,f) in enumerate(items,1):
        if not f.is_file()or digest(f)!=h:
            print('缺失或损坏',name,flush=True);failures+=1
        else:size+=f.stat().st_size
        if n%100==0:print('已读',n,'/',len(items),flush=True)
    print('检查',len(items),'项，匹配字节',size,'，异常',failures,flush=True)
    if failures:sys.exit(1)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError) as e:
        print('未通过',str(e),file=sys.stderr);sys.exit(2)
