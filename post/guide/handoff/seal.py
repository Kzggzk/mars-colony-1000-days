"""SOL 1000. Preserve the exact original inventory. Only the signed addendum may be present."""
import hashlib,re
BASE='f915e44669ddcd7d2e6b25af0dcffbc8d572004df59938ea1b031eabfc7fa147'
EXTRA='接片与复算.zip'
def need(ok,message):
    if not ok: raise ValueError(message)
def sha(data): return hashlib.sha256(data).hexdigest()
def digest(f):
    h=hashlib.sha256()
    with f.open('rb') as stream:
        for block in iter(lambda: stream.read(4*1024*1024), b''): h.update(block)
    return h.hexdigest()
def baseline(folder):
    p=folder/'SHA256SUMS'
    need(p.is_file() and not p.is_symlink(),'missing or redirected SHA256SUMS')
    raw=p.read_bytes()
    original=[]
    added=[]
    for row in raw.splitlines(keepends=True):
        need(re.fullmatch(rb'[0-9a-f]{64}  [^\r\n]+\n',row),'invalid row')
        name=row[66:-1].decode('utf-8')
        if name==EXTRA: added.append(row[:64].decode())
        else: original.append(row)
    need(len(original)==599 and sha(b''.join(original))==BASE,'unrecognized base edition')
    if added:
        piece=folder/EXTRA
        need(len(added)==1 and piece.is_file() and not piece.is_symlink() and digest(piece)==added[0],
             'unverified addendum')
    else:
        need(not (folder/EXTRA).exists(),'unexpected addendum')
    return {v[66:-1].decode('utf-8'):v[:64].decode() for v in original}
def component(folder,name,entries):
    p=folder/name
    need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(folder.resolve())
         and digest(p)==entries[name],'different or missing component '+name)
    return p
