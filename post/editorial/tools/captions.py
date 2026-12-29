"""Export STT-independent sidecars, or apply edited single-line subtitle text at fixed cues."""
import sys
sys.dont_write_bytecode=True
import argparse
from model import *
from validate import captions
def update(cues,edit,language):
    # Lock spoken cue positions to their actual recorded starts/ends. Accept one plain-text line each.
    fmt=edit.suffix[1:].lower();vtt=fmt=='vtt'
    require(fmt in ('vtt','srt') and language in ('zh-Hans','en'),'Choose an SRT or WebVTT and a target language')
    blocks=edit.read_text(encoding='utf-8-sig').strip().split('\n\n')
    if vtt:require(blocks.pop(0)=='WEBVTT','Missing VTT header')
    require(len(blocks)==len(cues),'Keep all 30 cues')
    for j,(b,q) in enumerate(zip(blocks,cues)):
        lines=b.splitlines()
        require(len(lines)==3 and lines[:2]==[str(j+1),ms(q[0],vtt)+' --> '+ms(q[1],vtt)],'Timing or numbering changed at cue '+str(j+1))
        text=lines[2].strip();require(text and not set('<>')&set(text),'Use plain subtitle text')
        q[3 if language=='en' else 4]=text
    return cues
def write_cues(data,folder):
    files={}
    for lang in ('zh-Hans','en'):
        for ext in ('srt','vtt'):
            body=subtitling(data,lang,ext=='vtt')
            captions(dict(speech=data),lang,ext,body);files[lang+'.'+ext]=body
    require(not any((folder/q).exists()for q in [*files,'reading.json']),'Choose a new output directory')
    folder.mkdir(exist_ok=True,parents=True)
    for name,text in files.items():(folder/name).write_bytes(text.encode('utf8'))
    write(folder/'reading.json',data)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--reading',type=Path,default=BASE/'source/film/reading.json')
    p.add_argument('--out',type=Path,required=True);p.add_argument('--edit',type=Path);p.add_argument('--language',choices=('zh-Hans','en'))
    a=p.parse_args();data=read(a.reading)
    if a.edit:update(data,a.edit,a.language)
    write_cues(data,a.out);print('Wrote 4 timed sidecars and reading.json')
