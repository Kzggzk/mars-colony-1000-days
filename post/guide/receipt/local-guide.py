"""Extend a local theatre entry. The two archived editions use their original bytes."""
import argparse,hashlib
from pathlib import Path
OLD='7556193ade440136167b1dbd85de1e198286a558acc0d12913809de0f25daa11'
BEFORE='<section id="archive">'
STYLES="""
.desk{border-top:1px solid #b4b0a6;padding:19px 0 22px}
.desk h2{font-size:clamp(19px,1.6vw,25px);line-height:1.45;margin:0 0 13px}
.desk nav{display:grid;gap:10px;grid-template-columns:repeat(4,minmax(0,1fr))}
.desk nav>a{display:block;background:#ece7dd;color:var(--ink);border:1px solid var(--line);padding:14px;border-radius:4px;white-space:normal;font-weight:630;font-size:16px;line-height:1.4}
.desk nav>a:last-child{color:#fff;background:var(--ice);border-color:var(--ice)}
.desk nav>a:hover,.desk nav>a:focus-visible{outline:2px solid var(--rust);outline-offset:2px;text-decoration:none}
.desk nav>a span{display:block;font-weight:430;font-size:13px;margin:7px 0 0;line-height:1.55;color:inherit}
@media(max-width:960px){.desk nav{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:520px){.desk nav{grid-template-columns:1fr}.desk nav>a{font-size:15px;padding:11px 13px}.desk nav>a span{margin-top:4px}}
"""
LINKS="""<section class="desk" aria-labelledby="cutTitle"><h2 id="cutTitle">换一个机位，再查同一次复电</h2><nav aria-label="剪辑与交接">
<a href="赤昼-剪辑对照.html" target="_blank" rel="noopener">先看 4 秒对照 ↗<span>同一时码并排看。中间 2 秒改从侧面拍摄。</span></a>
<a href="赤昼-4K接点核验.html" target="_blank" rel="noopener">放大原生 4K 帧 ↗<span>在 12 个时点查看电表、合闸动作和两端接点。</span></a>
<a href="赤昼-完整归档/index.html" target="_blank" rel="noopener">打开完整归档 ↗<span>带走整个目录，保留原始文件名和相对路径。</span></a>
<a href="赤昼-收件单.html" target="_blank" rel="noopener">查文件与核对收件 ↗<span>查 600 项档案、按用途下载，或在本机核对摘要。</span></a>
</nav></section>
"""
def extend(b):
    if hashlib.sha256(b).hexdigest()!=OLD:raise ValueError('需要未修改的首版本机放映页')
    t=b.decode()
    if t.count(BEFORE)!=1 or t.count('</style>')!=1:raise ValueError('版式不匹配')
    q=t.replace('</style>',STYLES+'</style>').replace(BEFORE,LINKS+BEFORE)
    assert q.replace(LINKS,'').replace(STYLES,'')==t
    return q.encode()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--undo',action='store_true')
    a=p.parse_args()
    b=a.original.read_bytes()
    if a.undo:
        o=b.decode().replace(LINKS,'').replace(STYLES,'').encode()
        if extend(o)!=b:raise ValueError('不能原样退回')
    else:o=extend(b)
    with a.out.open('xb')as f:f.write(o)
    print(len(o),hashlib.sha256(o).hexdigest())
