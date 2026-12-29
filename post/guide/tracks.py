"""Build a rights-labelled independent editorial audio / caption kit, stdlib only."""
from pathlib import Path
import argparse, hashlib, json, zipfile, struct, csv
ROOT = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--mix', required=True, type=Path)
ap.add_argument('--conform', required=True, type=Path)
ap.add_argument('--out', required=True, type=Path)
o=ap.parse_args()
def test(ok,key):
    if not ok: raise ValueError(key)
def sha(b):return hashlib.sha256(b).hexdigest()
def wav(b):
    test(b[:4]==b'RIFF' and b[8:12]==b'WAVE','RIFF')
    i=12
    chunks={}
    while i<len(b):
        label,n=struct.unpack_from('<4sI',b,i)
        chunks[label]=b[i+8:i+8+n]
        i+=8+n+(n%2)
    form=chunks[b'fmt ']
    tag,ch,hz,rate,align,bits=struct.unpack_from('<HHIIHH',form)
    test((ch,hz,rate,align,bits)==(2,48000,288000,6,24) and tag in (1,65534),'PCM format')
    if tag==65534:test(form[24:40]==bytes.fromhex('0100000000001000800000aa00389b71'),'integer PCM')
    test(len(chunks[b'data'])==6912000*6 and i==len(b),'PCM length')
entries={}
for group,names in ((o.mix,'ambience.wav dialogue.wav score.wav foley.wav mix.wav mix.json site.json sound-cues.json flight.json streams.json'),
                    (o.conform,'chapters.ffmeta chapters.txt frames.csv shots.csv portrait.csv sections.json read-en.vtt read-en.srt read-zh-Hans.vtt read-zh-Hans.srt'),
                    (ROOT,'LICENSE NOTICE.md SOURCES.md'),
                    (ROOT/'evidence/release/brief','frames.csv')):
    for f in names.split():
        file=group/f
        name='brief-to-source.csv' if group.name=='brief' else f
        test(name not in entries,'duplicate')
        b=file.read_bytes()
        if f.endswith('.wav'):wav(b)
        elif f.endswith(('.srt','.vtt')):test(b.count(b'-->')==30,'subtitle segments')
        elif f.endswith('.json'):json.loads(b)
        if f=='frames.csv':test(len(list(csv.DictReader(b.decode('utf-8-sig').splitlines())))==(720 if group.name=='brief' else 3456),'frames')
        entries[name]=file
entries['README.md']=Path(__file__).with_name('TRACKS.md')
tmp=o.out.with_suffix('.building')
test(not o.out.exists() and not tmp.exists(),'occupied path')
with zipfile.ZipFile(tmp,'x') as z:
    hashes=[]
    def add(k,data):
        info=zipfile.ZipInfo(k,(2026,12,28,21,32,50))
        info.external_attr=0o100644<<16
        z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
    for name,src in sorted(entries.items()):
        data=src.read_bytes()
        hashes.append(sha(data)+'  '+name+'\n')
        add(name,data)
    add('SHA256SUMS',''.join(hashes).encode())
with zipfile.ZipFile(tmp) as z:
    for line in z.read('SHA256SUMS').decode().splitlines():
        expect,name=line.split('  ',1)
        test(sha(z.read(name))==expect and sha(entries[name].read_bytes())==expect,name)
tmp.rename(o.out)
print('WAV x5, SRT/VTT x4, CSV time maps',len(entries),'OK',o.out.stat().st_size,sha(o.out.read_bytes()))
