from pathlib import Path
import sys,subprocess,json,os
base=Path.cwd();folder=base/'opened/SOL1000-kit'
editorial=Path(os.environ['O'])/'赤昼-完整剪辑工程.zip'
steps=[['check-kit.py'],['install.py',str(editorial),'../P07-edit'],['install.py',str(editorial),'../P07-edit','--verify']]
rows=[]
for cmd in steps:
 q=subprocess.run([sys.executable,'-IBS',*cmd],cwd=folder,capture_output=True,text=True)
 if q.returncode:print(q.stderr[-400:]);sys.exit(1)
 print(q.stdout.strip());rows.append({'step':cmd[0] if len(cmd)<4 else '--verify','message':q.stdout.strip(),'exit':q.returncode})
target=folder.parent/'P07-edit'
assert all(f.is_file() and f.resolve().is_relative_to(target) for f in target.rglob('*') if not f.is_dir())
Path('install.json').write_text(json.dumps(dict(python=sys.version.split()[0],steps=rows,bytes=sum(f.stat().st_size for f in target.rglob('*') if f.is_file())),ensure_ascii=False,indent=2))
