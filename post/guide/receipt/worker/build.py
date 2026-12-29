"""Repack the classic Worker from the pinned upstream distribution and local file adapter."""
from pathlib import Path
import argparse,base64,hashlib,json,re,tarfile

HERE=Path(__file__).resolve().parent
SRI='sha512-GrWl7wsV46fKIXQZB5ebskLZLAmKL6d9RS0fspCxDeQyjoNu1AfTJTMLPOJyfzaQm0ldFiwFN21/w+sE/kgEFQ=='
PIN={
 'LICENSE.txt':'c14dea172f72f2714284a0ac2ab1b00b5352a01409d58255a46227ffc541debd',
 'SHA256-C-LICENSE.txt':'a26eb88ba874fcfd93eaaeb7cf0ff7a2284f336f795de2fc57aa2880355e053a',
 'sha256.umd.min.js':'0ab0ba5a8242ca02d4403e08a60b9308cb7322a175c3a5c3071c595fad1e65de'}
def need(cond,note):
    if not cond:raise ValueError(note)
def sha(data):return hashlib.sha256(data).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tarball',type=Path,help='Optionally verify the official npm hash-wasm-4.13.0.tgz byte for byte')
    p.add_argument('--out',type=Path,help='Create a new file. Omit to compare with worker.js.')
    a=p.parse_args()
    files={n:(HERE/'vendor'/n).read_bytes() for n in PIN}
    need(all(sha(files[n])==digest for n,digest in PIN.items()),'Changed vendor input')
    if a.tarball:
        need('sha512-'+base64.b64encode(hashlib.sha512(a.tarball.read_bytes()).digest()).decode()==SRI,'Wrong npm tarball')
        with tarfile.open(a.tarball,'r:gz')as z:
            read=lambda name:z.extractfile('package/'+name).read()
            m=json.loads(read('package.json'))
            need(m['name']=='hash-wasm' and m['version']=='4.13.0' and m['license']=='MIT' and not m.get('dependencies'),'Package metadata')
            need(read('LICENSE')==files['LICENSE.txt'],'License')
            need(read('dist/sha256.umd.min.js')==files['sha256.umd.min.js'],'SHA-256 UMD')
            c=read('src/sha256.c')
            need(c.startswith(b'/*')and c[:c.index(b'*/')+2]+b'\n'==files['SHA256-C-LICENSE.txt'],'C license')
    top=b'/*! hash-wasm 4.13.0 | npm dist/sha256.umd.min.js | complete upstream license\n'
    body=(top+files['LICENSE.txt']+b'*/\n'+files['SHA256-C-LICENSE.txt']+files['sha256.umd.min.js']+
          b'\n;\n'+(HERE/'bridge.js').read_bytes())
    need(not re.search(rb'(?i:</script)|\b(?:eval|Function|fetch|importScripts|XMLHttpRequest|WebSocket|EventSource|sendBeacon|import)\s*\(',body),'Unsafe inline or external call')
    if a.out:
        with a.out.open('xb')as f:f.write(body)
    else:need((HERE/'worker.js').read_bytes()==body,'Rebuild differs')
    print(json.dumps(dict(status='PASS',workerSHA256=sha(body),bytes=len(body),npmArchiveChecked=bool(a.tarball))))
if __name__=='__main__':main()
