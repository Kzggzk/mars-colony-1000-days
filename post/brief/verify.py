"""Verify the offline package using only Python 3. No media is changed."""
import csv,hashlib,json,sys,wave
from pathlib import Path
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
def need(ok,msg):
    if not ok:raise SystemExit(msg)
def rd(name):return json.loads((root/name).read_text(encoding='utf8'))
def hash_file(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()
entries={}
for line in (root/'SHA256SUMS').read_text(encoding='utf8').splitlines():
    expected,name=line.split('  ',1);target=(root/name).resolve()
    need(root in target.parents and not Path(name).is_absolute() and name not in entries,'清单路径异常')
    need(target.is_file() and hash_file(target)==expected,'文件缺失或被修改  '+name)
    entries[name]=expected
for name in ['index.html','brief-30s.mp4','brief-clean.mp4','titles-alpha.mov','assembly.otio','edit/source.csv','edit/picture.edl','edit/audio.json','edit/dialogue.json','qa/accept.json','qa/ledger.json']:
    need(name in entries,'清单缺项  '+name)
proof=rd('qa/accept.json');need(proof['status']=='PASS'and proof['frames']==720,'验收摘要异常')
for n,v in rd('build.json')['files'].items():
    need(entries[n]==v['sha256'],'与出片记录不一致  '+n)
for n,v in rd('edit/audio.json')['tracks'].items():
    name='tracks/'+n+'.wav'
    need(entries[name]==v['sha256'],'与声音清单不一致  '+n)
    with wave.open(str(root/name),'rb')as f:
        need(f.getparams()[:4]==(2,3,48000,1440000),'音轨长度或格式错误  '+n)
mapping=list(csv.DictReader((root/'edit/source.csv').read_text(encoding='utf8').splitlines()))
need(len(mapping)==720 and all(int(row['outFrame'])==n for n,row in enumerate(mapping)),'短片时钟异常')
cards=rd('edit/index-cues.json')
need(cards['sha256']==entries['brief-30s.mp4'],'索引影片不匹配')
for c in cards['references']:
    r=mapping[c['frame']]
    need((int(r['sol']),int(r['srcFrame']),r['shot'])==(c['sol'],c['src'],c['shot']),'取证点时码错位')
report=rd('qa/ledger.json');d=report['sol1000']
need((d['people'],d['modules'])==(128,62)and abs(d['producedKg']/d['demandKg']-.1875)<1e-10,'末日读数不符')
if 'qa/index.json'in entries:need(rd('qa/index.json')['sha256']==entries['index.html'],'索引验收记录已过期')
if 'qa/reprint.json'in entries:need(rd('qa/reprint.json')['reprintSHA256']==entries['reprint.py'],'快速出片记录已过期')
print('校验通过，共',len(entries),'个文件。720 帧，5 条等长 WAV。')
