"""Copy this standalone pipeline and its reading notes beside the review print."""
import sys
sys.dont_write_bytecode=True
import os,shutil,subprocess
from brief import HERE,Cut,arguments,need,digest,read
from check import write_hashes
from reader import build
def copy(name,dest):
    source=HERE/name;target=dest/name
    if source.resolve()!=target.resolve():shutil.copyfile(source,target)
def prepare(c):
    dest=c.out;need(dest!=HERE,'Use a separate output folder')
    build(c)
    for name in ['reprint.py','verify.py','使用说明.md']:copy(name,dest)
    source=dest/'rebuild';source.mkdir(exist_ok=True)
    for name in ['README.md','使用说明.md','run.sh','brief.py','assembly.py','edit.json','observations.json','reader.py','index.template.html',
                 'check.py','check-reprint.py','reprint.py','package.py','verify.py','test-index.mjs']:
        if name=='edit.json':shutil.copyfile(dest/'edit/decision.json',source/'edit.json')
        else:copy(name,source)
    if os.environ.get('BRIEF_WEB')=='1':
        subprocess.run(['node',str(HERE/'test-index.mjs'),str(dest),str(c.a.project)],check=True)
    if os.environ.get('BRIEF_REPRINT')=='1':
        subprocess.run([sys.executable,'-B',str(HERE/'check-reprint.py'),str(dest)],check=True)
    for audit,key,which in [('index.json','sha256','index.html'),('reprint.json','reprintSHA256','reprint.py')]:
        entry=dest/'qa'/audit
        if entry.exists():need(read(entry)[key]==digest(dest/which),'Stale review proof. Run BRIEF_WEB=1 BRIEF_REPRINT=1 for this output.')
    write_hashes(dest)
    subprocess.run([sys.executable,'-B',str(dest/'verify.py')],check=True)
if __name__=='__main__':prepare(Cut(arguments(True)))
