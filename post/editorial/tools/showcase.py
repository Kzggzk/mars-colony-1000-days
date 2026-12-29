"""Extract small viewing copies from actual 4K VSE test renders. Never enters the edit."""
import sys
sys.dont_write_bytecode=True
import argparse
from model import *
def render(master,changed,live,folder):
    folder.mkdir(parents=True,exist_ok=True)
    files={
        '2136-a':master/'2136.png','2136-b':changed/'2136.png',
        '3218-a':master/'3218.png','3218-b':changed/'3218.png',
        '0055-a':live/'zh-Hans-uhd/0055.png','0055-b':live/'zh-Hans-uhd/changed/0055.png',
        '0461-a':live/'zh-Hans-uhd/0461.png','0461-b':live/'en-uhd/0461.png'}
    results=[]
    for name,path in files.items():
        dest=folder/(name+'.jpg')
        ff(['-n','-i',path,'-vf','scale=960:540:flags=lanczos','-frames:v','1','-pix_fmt','yuvj444p','-q:v','2','-update','1',dest])
        results.append(dict(view=dest.name,sourceRender=path.name,sourceSHA256=sha(path),jpegSHA256=sha(dest)))
    write(folder/'frames.json',dict(origin='4K Blender VSE test PNG',dimensions=[960,540],entries=results))
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--scratch',type=Path,required=True);cli.add_argument('--out',type=Path,required=True)
    a=cli.parse_args();render(a.scratch/'uhd',a.scratch/'change/uhd',a.scratch/'live',a.out)
