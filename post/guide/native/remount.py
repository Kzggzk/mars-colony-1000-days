#!/usr/bin/env python3
"""Copy 48 native P07 samples into a *new* 4K SOL 1000 master, preserving all other samples.
The two exact source movies and two exact retakes are pinned. No decoder, network or third-party package.
This is a narrowly specified QuickTime assembly tool, not a general MOV editor.
"""
import argparse, bisect, hashlib, json, os, struct, sys, shutil
from pathlib import Path

START, END = 2252, 2300
CUTS = {
    'master': {
        'source': (12199141366,'b356b1cc3ec7cba49f93388850ce3e6a07d649b2fae4ef6f6d56f822b6c7953b'),
        'insert': ('Pickup-4K-Titles.mov',181270459,'7622c016d737d2daedb122581f02f2aac44896511c12a7d46a3cd3c05189e703'),
        'output': (12200236390,'d9ec23cf03131794de39e512d5d5fb640350119f1de05c70fc35396a314eb7ac'),
    },
    'clean': {
        'source': (12192311856,'3e1d091c66856a6d0318f876c22cdac893c152dd8f72cffabee0c50b8517b9b7'),
        'insert': ('Pickup-4K.mov',181593627,'ba092ac7f349f908e7dfd63f1c212761450d5999a69a15f5a300bb7728d4288a'),
        'output': (12188885968,'e6adb0f456e9e8f909a8fc514530ca15b49a92656f74a1f5193f1b7d5e6af7b7'),
    },
}
def require(flag, message):
    if not flag: raise ValueError(message)
def sha(file):
    h=hashlib.sha256()
    with file.open('rb')as f:
        for p in iter(lambda:f.read(4*1024*1024),b''):h.update(p)
    return h.hexdigest()
def identity(file,expected):
    require(file.is_file()and not file.is_symlink(), 'Expected a local file: '+file.name)
    require(file.stat().st_size==expected[0], 'Wrong length: '+file.name)
    require(sha(file)==expected[1], 'Wrong SHA-256: '+file.name)
def u(b,j,width=4):
    require(0<=j<=len(b)-width,'Truncated MOV field')
    return int.from_bytes(b[j:j+width],'big')
def write(b,j,v,width=4):
    require(0<=j<=len(b)-width,'Out-of-range table position')
    b[j:j+width]=v.to_bytes(width,'big')
def boxes(b,region):
    j,z=region
    while j<z:
        width=u(b,j)
        k=b[j+4:j+8].decode('ascii')
        prefix=16 if width==1 else 8
        if width==1:width=u(b,j+8,8)
        require(prefix<=width<=z-j,'Invalid MOV box')
        yield k,(j+prefix,j+width)
        j+=width
    require(j==z,'Invalid container length')
def one(b,scope,tag):
    a=[region for key,region in boxes(b,scope) if key==tag]
    require(len(a)==1,'Required one '+tag)
    return a[0]
def record(b,p,tag):
    a,z=one(b,p,tag)
    return b[a:z]
def inspect(p,insert):
    with p.open('rb')as f:
        raw=f.read(2**20)
    size=p.stat().st_size
    top=(0,size)
    head,tail=one(raw,top,'mdat')
    require(tail==size and head<=len(raw) and raw[8:12]==b'qt  ','Expected one terminal QuickTime mdat')
    require(u(raw,head-16)==1 if not insert else raw[head-4:head]==b'mdat','Unexpected mdat header')
    moov=one(raw,top,'moov')
    require(moov[1]<head,'Expected fast start')
    tracks=[]
    for k,trak in boxes(raw,moov):
        if k!='trak':continue
        md=one(raw,trak,'mdia')
        tbl=one(raw,one(raw,md,'minf'),'stbl')
        desc=record(raw,tbl,'stsd')
        kind=desc[12:16].decode('ascii')
        entries=[(key,pos) for key,pos in boxes(raw,tbl)if key in('stco','co64')]
        require(len(entries)==1,'Chunk table')
        t,(a,z)=entries[0]
        w=4 if t=='stco'else 8
        cnt=u(raw,a+4)
        require(a+8+cnt*w==z,'Chunk table length')
        oslots=list(range(a+8,z,w))
        offsets=[u(raw,q,w) for q in oslots]
        require(offsets==sorted(set(offsets))and head<=offsets[0]and offsets[-1]<tail,'Chunk order')
        sz,end=one(raw,tbl,'stsz')
        fixed,n=u(raw,sz+4),u(raw,sz+8)
        require(end==sz+12+(0 if fixed else n*4),'Sample sizes')
        if kind=='apch':
            stts=record(raw,tbl,'stts')
            sc=record(raw,tbl,'stsc')
            require(desc[40:44]==struct.pack('>HH',3840,2160) and b'colrnclc\x00\x01\x00\x01\x00\x01'in desc,'4K Rec.709')
            require(u(record(raw,md,'mdhd'),12)==48000 and stts==struct.pack('>IIII',0,1,n,2000),'24p track')
            require(sc==struct.pack('>IIIII',0,1,1,1,1) and n==cnt and not fixed,'One ProRes sample per chunk')
            require(n==(48 if insert else 3456),'Picture count')
        tracks.append(dict(kind=kind,width=w,slots=oslots,offsets=offsets,sizeSlot=sz+12,
                           sizes=[u(raw,t,4)for t in range(sz+12,end,4)],fixed=fixed,count=n))
    require([r['kind']for r in tracks]==(['apch','tmcd'] if insert else ['apch','in24','text']),'Track layout')
    if insert:
        tc=tracks[1]
        require(tc['count']==1 and tc['fixed']==4 and u(raw,tc['offsets'][0])==START,'Insert timecode')
    else:
        require(tracks[1]['fixed']==6 and tracks[1]['count']==6912000 and tracks[2]['count']==11,'Audio / chapters')
    video=tracks[0]
    chunks=sorted([off for t in tracks for off in t['offsets']]+[tail])
    require(len(chunks)==len(set(chunks)),'Duplicate chunk locations')
    for off,length in zip(video['offsets'],video['sizes']):
        require(off+length==chunks[bisect.bisect_right(chunks,off)],'Non-contiguous ProRes media')
    return bytearray(raw[:head]),tracks
def layout(original,insert):
    header,tracks=inspect(original,False)
    _,extra=inspect(insert,True)
    a,b=tracks[0],extra[0]
    positions=a['offsets'][START:END]
    sizes=a['sizes'][START:END]
    running=[0]
    for j,(old,new) in enumerate(zip(sizes,b['sizes'])):
        write(header,a['sizeSlot']+4*(START+j),new)
        running.append(running[-1]+new-old)
    # stco/co64 are absolute file offsets. A chunk moves by all size changes
    # strictly preceding it, including audio chunks between the retaken frames.
    for track in tracks:
        for i,pos in zip(track['slots'],track['offsets']):
            write(header,i,pos+running[bisect.bisect_left(positions,pos)],track['width'])
    write(header,len(header)-8,u(header,len(header)-8,8)+running[-1],8)
    pieces=[]
    where=len(header)
    for j,(orig,new)in enumerate(zip(positions,b['offsets'])):
        pieces.extend([(0,where,orig-where),(1,new,b['sizes'][j])])
        where=orig+sizes[j]
    pieces.append((0,where,original.stat().st_size-where))
    return header,pieces,running[-1]
def stream(header,pieces,src,shot):
    yield header
    with src.open('rb')as f,shot.open('rb')as g:
        for index,pos,left in pieces:
            reader=(f,g)[index]
            reader.seek(pos)
            while left:
                chunk=reader.read(min(4194304,left))
                require(chunk,'Truncated input at byte '+str(reader.tell()))
                yield chunk
                left-=len(chunk)
def assemble(tags,source,insert,out,verify):
    require(out.parent.is_dir(),'Create the destination directory first')
    require(out.suffix.lower()=='.mov','Choose a new .mov output')
    dest=out if verify else out.with_name(out.name+'.part')
    require(not dest.is_symlink() and not out.is_symlink(),'Destination is a symbolic link')
    if verify:require(dest.is_file(),'Output is missing')
    else:require(not out.exists(),'Output exists. Use --verify or choose a new name')
    require(not dest.exists() or dest.is_file()and (verify or dest.stat().st_nlink==1),'Unsafe partial output')
    for path in [source,insert]:
        require(path.resolve()not in (dest.resolve(),out.resolve()),'Inputs are read-only')
    spec=CUTS[tags]
    identity(source,spec['source']);identity(insert,spec['insert'][1:])
    header,pieces,change=layout(source,insert)
    target,seal=spec['output']
    require(len(header)+sum(n for _,_,n in pieces)==target==source.stat().st_size+change,'Assembled length')
    done=dest.stat().st_size if dest.exists()else 0
    require(done<=target and (not verify or done==target),'Unexpected existing length')
    if not verify:require(shutil.disk_usage(out.parent).free>=target-done,'Insufficient space for the new copy')
    h=hashlib.sha256()
    first=0
    with dest.open('rb'if verify else ('r+b'if dest.exists()else'xb'))as fh:
        for part in stream(header,pieces,source,insert):
            keep=max(0,min(len(part),done-first))
            require(not keep or fh.read(keep)==part[:keep],f'Different existing bytes in the block starting at {first}. Keep the file for inspection and choose a different destination.')
            if keep<len(part):
                require(not verify and first+keep>=done,'Unexpected end')
                require(fh.write(part[keep:])==len(part)-keep,'Short write')
            h.update(part)
            first+=len(part)
        if not verify:fh.flush();os.fsync(fh.fileno())
    require(first==target and h.hexdigest()==seal,'Wrong assembled SHA-256')
    if not verify:
        require(sha(dest)==h.hexdigest(),'Readback mismatch')
        require(not out.exists()and not out.is_symlink(),'Destination changed')
        # An exclusive hard link prevents replacing a user file in a late race.
        try:os.link(dest,out)
        except OSError as e:raise OSError('The completed .part was preserved. Use a file system supporting hard links or rename the completed .part manually after checking its hash.')from e
        dest.unlink()
    return dict(result='PASS',kind=tags,action='verify'if verify else'assemble',range=[START,END],
                source=spec['source'][1],insert=spec['insert'][2],preservedFrames=3456-(END-START),
                checkedExistingBytes=done,byteChange=change,bytes=first,sha256=h.hexdigest())
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=CUTS)
    p.add_argument('original',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--insert',type=Path,help='Default: matching 48-frame movie beside this program')
    p.add_argument('--verify',action='store_true',help='Read-only comparison with every expected byte')
    o=p.parse_args()
    base=Path(__file__).resolve().parent
    print(json.dumps(assemble(o.kind,o.original,o.insert or base/CUTS[o.kind]['insert'][0],o.output,o.verify),indent=2))
if __name__=='__main__':
    try:main()
    except (OSError,ValueError)as e:sys.exit('Stopped: '+str(e))
