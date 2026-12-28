"""Verify every published relative path and SHA-256 without a network connection."""
from pathlib import Path
import hashlib
root=Path(__file__).resolve().parent.parent
rows=(root/'SHA256SUMS').read_text(encoding='utf-8').splitlines()
for record in rows:
 expected,name=record.split('  ',1)
 p=(root/name).resolve()
 if root not in p.parents or not p.is_file(): raise SystemExit('Missing or invalid: '+name)
 if hashlib.sha256(p.read_bytes()).hexdigest()!=expected:raise SystemExit('Changed: '+name)
print('PASS',len(rows),'files')
