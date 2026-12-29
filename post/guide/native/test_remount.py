#!/usr/bin/env python3
"""Interrupt the actual 4K conform at a cut. Verify resume and refuse mismatched inputs.
Reads only the supplied media. Needs room for one temporary copy of a 4K master.
"""
import argparse, hashlib, json, os, runpy, shutil, subprocess as sp, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TOOL=ROOT/'remount.py'
def must(ok,msg):
    if not ok:raise ValueError(msg)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb')as src:
        for buf in iter(lambda:src.read(4*1024*1024),b''):h.update(buf)
    return h.hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=['master','clean'])
    parser.add_argument('original',type=Path)
    parser.add_argument('--insert',type=Path)
    parser.add_argument('--scratch',type=Path,required=True)
    args=parser.parse_args()
    job=runpy.run_path(str(TOOL))
    k=args.kind; opposite='clean' if k=='master'else 'master'
    spec=job['CUTS'][k]
    shot=args.insert or ROOT/spec['insert'][0]
    require_free=spec['output'][0]+shot.stat().st_size+128*1024**2
    must(shutil.disk_usage(args.scratch).free>require_free,'Need 13 GB spare')
    result=dict(version=1,kind=k,source=spec['source'][1],insert=spec['insert'][2],tool=digest(TOOL),negative=[])
    _,tracks=job['inspect'](args.original,False)
    cut=tracks[0]['offsets'][job['START']+17]
    with tempfile.TemporaryDirectory(prefix='4k-cut-',dir=args.scratch)as folder:
        d=Path(folder); movie=d/'换镜 核验.mov'; part=movie.with_name(movie.name+'.part')
        def command(dest=movie,choose=k,insert=shot):
            return [sys.executable,'-IBS',str(TOOL),choose,str(args.original),str(dest),'--insert',str(insert)]
        def reject(label,cmd,needle):
            p=sp.run(cmd,capture_output=True,text=True)
            must(p.returncode!=0 and needle in p.stderr and not p.stdout,label+' rejected for a different reason')
            result['negative'].append(dict(test=label,exit=p.returncode,reason=needle))
        reject('permission to overwrite a source',command(args.original),'Output exists')
        reject('original from the other edition',command(choose=opposite),'Wrong length')
        refuse=d/'already.mov'
        refuse.write_bytes(b'owned')
        reject('existing destination',command(refuse),'Output exists')
        must(refuse.read_bytes()==b'owned','Destination changed')
        if hasattr(os,'symlink'):
            try:(d/'link.mov').symlink_to(refuse)
            except OSError:result['symlink']='not supported by this volume'
            else:reject('symlink',command(d/'link.mov'),'symbolic link')
        damaged=d/'bad-insert.mov'
        shutil.copyfile(shot,damaged)
        with damaged.open('r+b')as f:
            f.seek(damaged.stat().st_size//2);b=f.read(1);f.seek(-1,1);f.write(bytes([b[0]^1]))
        reject('same-length bad insert',command(insert=damaged),'Wrong SHA-256')
        must(not movie.exists()and not part.exists(),'Unexpected output')
        with sp.Popen(command(),stdout=sp.PIPE,stderr=sp.PIPE) as child:
            stop=time.monotonic()+1500
            while child.poll()is None and time.monotonic()<stop:
                if part.is_file()and part.stat().st_size>=cut: break
                time.sleep(.02)
            if child.poll()is None:child.terminate()
            code=child.wait(timeout=30)
        must(code!=0 and not movie.exists()and part.is_file(),'Process was not interrupted')
        length=part.stat().st_size
        must(cut<=length<spec['output'][0],'Interrupted outside the requested interval')
        result['interrupted']=dict(exit=code,afterBytes=length,partBefore=digest(part))
        with part.open('r+b')as f:
            where=cut-8192
            f.seek(where);b=f.read(1);f.seek(where);f.write(bytes([b[0]^1]))
        sig=digest(part)
        reject('one flipped bit before the restart',command(),'Different existing bytes')
        must(sha_ok(part,length,sig)and not movie.exists(),'Bad prefix was touched')
        with part.open('r+b')as f:f.seek(where);f.write(b)
        must(digest(part)==result['interrupted']['partBefore'],'Restored prefix')
        resumed=json.loads(sp.check_output(command()))
        must(resumed['checkedExistingBytes']==length and resumed['result']=='PASS'and not part.exists(),'No real resume')
        must(sha_ok(movie,*spec['output']),'Wrong recovered movie')
        result['resume']=resumed
        result['readback']=json.loads(sp.check_output(command()+['--verify']))
        must(result['readback']['checkedExistingBytes']==spec['output'][0],'Incomplete read')
        with movie.open('r+b') as f:
            f.seek(-1,2);v=f.read(1);f.seek(-1,2);f.write(bytes([v[0]^1]))
        reject('last byte of an assembled movie',command()+['--verify'],'Different existing bytes')
        with movie.open('r+b')as f:f.seek(-1,2);f.write(v)
        must(sha_ok(movie,*spec['output']),'Final recovery')
        result['status']='PASS'
    print(json.dumps(result,indent=2))
def sha_ok(p,n,h):
    return p.stat().st_size==n and digest(p)==h
if __name__=='__main__':main()
