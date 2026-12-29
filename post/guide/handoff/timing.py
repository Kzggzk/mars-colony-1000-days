"""Verify the complete coded and edited clock of the 4 s side-by-side MP4."""
import struct,hashlib,sys,json
from pathlib import Path
def need(condition,note):
    if not condition:raise ValueError(note)
def tables(data):
    i=0
    while i<len(data):
        size,kind=struct.unpack_from('>I4s',data,i)
        head=8
        if size==1: size=struct.unpack_from('>Q',data,i+8)[0];head=16
        if not size:size=len(data)-i
        need(head<=size<=len(data)-i,'invalid ISO box')
        yield kind,data[i+head:i+size]
        i+=size
    need(i==len(data),'trailing bytes')
def child(data,*keys):
    for key in keys:
        items=[part for kind,part in tables(data)if kind==key]
        need(len(items)==1,'missing box '+str(key))
        data=items[0]
    return data
def scale(box):
    return struct.unpack_from('>IQ' if box[0] else '>II',box,20 if box[0] else 12)
def verify(file):
    body=Path(file).read_bytes()
    moov=child(body,b'moov')
    hz,ticks=scale(child(moov,b'mvhd'))
    need(hz>0 and ticks==4*hz,'container duration')
    decisions={}
    for typ,track in tables(moov):
        if typ!=b'trak':continue
        mdia=child(track,b'mdia')
        kind=bytes(child(mdia,b'hdlr')[8:12]).decode('ascii')
        need(kind in ('soun','vide')and kind not in decisions,'stream count')
        rate,n=scale(child(mdia,b'mdhd'))
        need(rate==48000,'track time base')
        mp=child(track,b'edts',b'elst')
        need(struct.unpack_from('>I',mp,4)[0]==1,'edit count')
        span,start,integer,frac=struct.unpack_from('>QqHH' if mp[0] else '>IiHH',mp,8)
        need(span==ticks and (integer,frac)==(1,0),'wrong edit window '+kind)
        stbl=child(mdia,b'minf',b'stbl')
        stts=child(stbl,b'stts')
        t=list(struct.iter_unpack('>II',stts[8:]))
        need(len(t)==struct.unpack_from('>I',stts,4)[0] and all(c>0 and s>0 for c,s in t),'unknown or empty packet duration')
        need(sum(c*s for c,s in t)==n,'media duration')
        r=dict(clock=rate,mediaDuration=n,visibleTicks=span*rate//hz,start=start,packets=sum(q[0] for q in t),lastPacket=t[-1][1])
        if kind=='vide':
            need(n==192000 and t==[(96,2000)],'96 exact picture durations')
            ctts=child(stbl,b'ctts')
            offsets=[s for length,s in struct.iter_unpack('>Ii' if ctts[0] else '>II',ctts[8:]) for _ in range(length)]
            pts=sorted(i*2000+x-start for i,x in enumerate(offsets))
            need(pts==list(range(0,192000,2000)),'presentation stamps')
            r['first']=pts[0];r['last']=pts[-1];r['framesPerSecond']=24
        else:
            need(0<=start<=4096 and 192000<=n-start<193024,'AAC presentation window')
        decisions[kind]=r
    need(len(decisions)==2,'missing stream')
    return dict(sha256=hashlib.sha256(body).hexdigest(),timeScale=hz,movieTicks=ticks,tracks=decisions)
if __name__=='__main__':print(json.dumps(verify(sys.argv[1]),indent=2))
