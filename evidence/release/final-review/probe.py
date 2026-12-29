from pathlib import Path
import sys,tempfile
import timed as t
w=Path(__file__).parent
t.N=15;a=t.arguments().parse_args(['--out',str(w)]);m=t.jsondata(w/'receipt-audio.json');master=a.media/m['films']['master-hq']['movie']['name']
for key in ['final-phone','master-hq','final-uhd','final-1080','final-720']:
 p=a.media/m['films'][key]['movie']['name']
 with tempfile.TemporaryDirectory(dir=w)as folder:
  d=t.comparator(key,a,p,master,folder)
 print(key,d['frames'][1][16:])
