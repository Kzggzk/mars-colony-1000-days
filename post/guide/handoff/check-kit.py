"""Check the expanded editor supplement before use. No network, no writes."""
from pathlib import Path
import hashlib,re
def verify(root):
    inventory=root/'SHA256SUMS'
    if not inventory.is_file() or inventory.is_symlink(): raise ValueError('missing SHA256SUMS')
    names=set()
    total=0
    for line in inventory.read_text(encoding='utf8').splitlines():
        digest,sep,n=line.partition('  ')
        if not sep or not re.fullmatch('[0-9a-f]{64}',digest) or not n or n in names: raise ValueError('invalid inventory row')
        names.add(n)
        p=root/n
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root): raise ValueError('unsafe or missing '+n)
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest: raise ValueError('different file '+n)
        total+=p.stat().st_size
    if not {'install.py','take/Pickup.mov','editions.py','index.html','take/take.mp4'}<=names: raise ValueError('incomplete kit')
    print('PASS',len(names),'files',total,'bytes')
if __name__=='__main__':verify(Path(__file__).resolve().parent)
