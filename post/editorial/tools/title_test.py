"""Re-export the locked subtitles and exercise real speech-text replacement and plate variants."""
import sys
sys.dont_write_bytecode=True
import argparse,copy
import numpy as np
from model import *
from media_test import inspect_clock
from captions import update,write_cues
from titles import paint
def frames(path,points):
    pred='select='+"'"+'+'.join(f'eq(n,{f})'for f in points)+"'"+',crop=1920:180:0:900,format=rgba'
    buf=ff(['-threads','3','-i',path,'-map','0:v','-filter_threads','3','-vf',pred,'-fps_mode','passthrough','-f','rawvideo','-'])
    return np.frombuffer(buf,'u1').reshape(len(points),180,1920,4)
def checks(root,tmp,report):
    tmp.mkdir(parents=True,exist_ok=True)
    tm=extract(root)
    cues=tm['speech'];pts=[(q[0]+q[1])//2 for q in cues];gaps=[0,23,29,81,90,96,167,236,931,1762,3218,3455]
    gaps=[n for n in gaps if not any(a<=n<b for a,b,*rest in cues)]
    points=sorted([*pts,*gaps]);baseline=frames(root/HD,points)
    variants={}
    for lang in ('none','en'):
        file=tmp/(lang+'.mov');info=tmp/(lang+'.json')
        if not file.exists():paint(root,'hd',lang,0,FRAMES,file,info)
        meta=read(info)
        require(meta['sha256']==sha(file) and meta['frames']==FRAMES and meta['language']==lang,'Wrong language cache')
        clock=inspect_clock(file,tm,'title-hd');actual=frames(file,points)
        px=np.any(baseline!=actual,axis=-1).sum(axis=(1,2))
        delta=[int(px[i])for i,n in enumerate(points)if n in pts]
        require(min(delta)>250 and all(px[i]==0 for i,n in enumerate(points)if n in gaps),'Spoken cue change did not stay in bounds')
        if lang=='en':
            require(all(np.any(actual[i,...,3]==255)for i,n in enumerate(points)if n in pts),'Missing English text')
        variants[lang]=dict(renderedFrames=clock['packetCount'],sha256=sha(file),matchedOutsideSpeech=len(gaps),checkedSpokenCues=len(delta),
                minimumChangedPixelsInSpeechBand=min(delta),glyphCount=meta['glyphs'])
    exp=tmp/'reexport'
    if not exp.is_dir():write_cues(cues,exp)
    for name in ('zh-Hans.srt','en.vtt','en.srt','zh-Hans.vtt'):
        require((root/'subtitles'/name).read_bytes()==(exp/name).read_bytes(),'Sidecar export mismatch')
        lang=name.split('.')[0]
        require(update(copy.deepcopy(cues),exp/name,lang)==cues,'Subtitle read mismatch')
    # Intentional local rewrite of one cue. No change to dates, sound or unrelated captions.
    text=(exp/'zh-Hans.srt').read_text(encoding='utf8').replace(cues[0][4],'确认密封。')
    custom=tmp/'edit.srt';custom.write_text(text,encoding='utf8')
    adjusted=update(copy.deepcopy(cues),custom,'zh-Hans')
    require(adjusted!=cues and adjusted[1:]==cues[1:] and adjusted[0][:4]==cues[0][:4],'Unexpected cue mutation')
    alt=tmp/'new-reading.json';write(alt,adjusted)
    clip=tmp/'new-lines.mov'
    if not clip.exists():paint(root,'hd','zh-Hans',0,98,clip,reading=alt)
    pick=[29,30,55,80,81,97];extra=frames(clip,pick);orig=frames(root/HD,pick)
    changed=[n for n,q in zip(pick,(extra!=orig).any(axis=(1,2,3)))if q]
    require(changed==[30,55,80],'Edited timing did not line up')
    wrong=tmp/'late.srt';wrong.write_text(text.replace(ms(30),ms(31),1),encoding='utf8')
    try:update(copy.deepcopy(cues),wrong,'zh-Hans')
    except ValueError:pass
    else:raise ValueError('Timing mutation was accepted')
    write(report,dict(result='PASS',variants=variants,identicalSidecars=4,readbackSidecars=4,
                   changedCue=1,checkedFrames=pick,changedFramesAmongSample=changed,incorrectTimingRejected=True))
    print('Title source and subtitle variants PASS')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=BASE)
    p.add_argument('--scratch',type=Path,required=True);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();checks(a.root,a.scratch,a.report)
