#!/usr/bin/env python3
"""Worst SSIM frame per shot and selected full-colour playback-size witnesses."""
from signed import *
from PIL import Image, ImageDraw
from collections import defaultdict
def images(root,report,which,w,h):
    a=jsondata(root/report)
    p=Path('outputs')/a['movie']['name']
    must(proof(p)==a['movie'],'output changed')
    key='+'.join('eq(n\\,'+str(k)+')'for k in which)
    g='select='+key+',showinfo,scale='+str(w)+':'+str(h)+':flags=lanczos:in_color_matrix=bt709:in_range=limited,format=rgb24'
    data,log=ff(['-copyts','-threads','5','-i',p,'-an','-vf',g,'-fps_mode','passthrough','-f','rawvideo','-'])
    pts=re.findall(r'\] n:\s*\d+ pts:\s*(-?\d+) pts_time:',log);must([int(j)for j in pts]==[i*2000 for i in which],'wrong frame order')
    return [Image.fromarray(rgb)for rgb in np.frombuffer(data,'u1').reshape(len(which),h,w,3)]
def grid(a,key,size,per,frames,label):
    root=a.out.parent;report=key+'.json';r=jsondata(root/report);w,h=size;images0=images(root,report,frames,w,h)
    nrow,ncol=per;count=nrow*ncol
    grids=[]
    for u in range(0,len(frames),count):
        board=Image.new('RGB',((w+1)*ncol,(h+16)*nrow),'#181819');draw=ImageDraw.Draw(board)
        for k,(i,im)in enumerate(zip(frames[u:u+count],images0[u:u+count])):
            x=(k%ncol)*(w+1);y=(k//ncol)*(h+16)
            board.paste(im,(x,y+15));draw.text((x+2,y),f'f{i} {tc(i)[3:]}',fill='white')
        name=root/f'{label}-{key}-{u//count}.png';board.save(name);grids.append(proof(name))
    return dict(film=r['movie'],evidence=grids,frames=frames)
def run(a):
    clock=list(csv.DictReader((a.clock/'frames.csv').open()));shots=defaultdict(list);data={}
    for k,r in enumerate(clock):shots[r['shot']].append(k)
    for key,size,n in [('release-hd',(224,126),(8,6)),('early-phone',(126,224),(6,8))]:
        audit=jsondata(a.out.parent/(key+'.json'))
        idx=[min(q,key=lambda t:audit['frames'][t][9])for q in shots.values()]
        data[key]=grid(a,key,size,n,idx,'all')
    critical=[116,410,1346,1428,1634,1927,2137,2255,2497,2682,2702,2753,3130,3218,3310,3365]
    for key,size,n in [('release-720',(448,252),(4,4)),('early-phone',(270,480),(2,4))]:
        data['witness-'+key]=grid(a,key,size,n,critical,'detail')
    return dict(status='PASS',checker=proof(Path(__file__)),clock=proof(a.clock/'frames.csv'),count=len(shots),sheets=data)
if __name__=='__main__':
    a=arguments().parse_args();sys.exit(save(a.out,run(a)))
