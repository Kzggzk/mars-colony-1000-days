#!/usr/bin/env python3
"""Resolve singled-out compressed-frame candidates by one-to-one assignment.
A single blurry output can be closer to a neighboring plate. A true swap
wins against *both* correctly mapped frames when total distortion is used.
"""
from signed import *
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from collections import defaultdict
def optimum(cost):
    n=len(cost)
    def assign(q):
        i,j=linear_sum_assignment(q);return j,q[i,j].sum()
    perm,win=assign(cost)
    choices=[]
    for j,k in enumerate(perm):
        q=cost.copy();q[j,k]=np.inf
        alt,v=assign(q);choices.append((v,alt.tolist()))
    loss,alt=min(choices,key=lambda p:p[0])
    return perm.tolist(),float(win),float(loss-win),alt
def decode(src,a,b,w,hg,mode):
    n=b+1-a
    if mode=='phone':
        boot=['-framerate','24','-start_number',a,'-i',src/'%05d.png']
        filt=f'format=rgb24,scale={w}:{hg}:flags=lanczos+accurate_rnd+full_chroma_int:in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p,crop=1080:700:0:610'
    else:
        boot=['-copyts','-ss',str((a-.1)/24),'-i',src]
        filt='showinfo,'
        if mode=='reference':filt+=f'scale={w}:{hg}:flags=lanczos+accurate_rnd+full_chroma_int:in_range=limited:out_range=limited:in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p'
        else:filt+='format=yuv420p'+(',crop=1080:700:0:610'if hg>w else '')
    out,log=ff(['-threads','4',*boot,'-an','-sn','-frames:v',n,'-vf',filt+',extractplanes=y,format=gray','-fps_mode','passthrough','-f','rawvideo','-'])
    if mode!='phone':
        pts=re.findall(r'\] n:\s*\d+ pts:\s*(-?\d+) pts_time:',log)
        must([int(z)for z in pts[:n]]==list(range(a*2000,(b+1)*2000,2000)),f'unexpected pts {a} {pts[:3]}')
    return np.frombuffer(out,'u1').reshape(n,w*(700 if hg>w else hg))
def resolve(args):
    checks=[]
    for p in args.audit:
        report=jsondata(p);movie=report['movie'];keys=[e[0]for e in report['single_nearer_other']]
        if not keys:continue
        src=args.media/movie['name'];must(proof(src)==movie,'changed output')
        w,hg=report['tested_frame_xywh'][2:];phone=hg>w
        base=args.upright if phone else args.media/report['printed_reference']['name']
        if not phone:must(proof(base)==report['printed_reference'],'changed source')
        runs=[]
        for f in keys:
            if not runs or f>runs[-1][1]+3:runs.append([f-2,f+2])
            else:runs[-1][1]=f+2
        evidence=[]
        for a,b in runs:
            y=decode(src,a,b,w,hg,'movie');u=decode(base,a,b,w,hg,'phone'if phone else'reference')
            d=cdist(y,u,'sqeuclidean')/u.shape[1]
            diff=max(abs(d[i,j]-report['frames'][a+i][16 if j==i else 17 if j<i else 18])for i in range(len(d))for j in range(len(d))if abs(i-j)<=1)
            must(diff<0.0005,f'not same reference {a}, diff {diff}')
            order,score,margin,alt=optimum(d)
            frames=list(range(a,b+1));perm=[a+i for i in order];runner=[a+i for i in alt]
            k=next(f-a for f in keys if a<f<b)
            negative=d.copy();negative[[k,k+1]]=negative[[k+1,k]]
            negorder,negscore,negmargin,_=optimum(negative)
            truth=list(range(len(d)));truth[k],truth[k+1]=truth[k+1],truth[k]
            ok=frames==perm and margin>0 and truth==negorder and abs(negmargin-margin)<1e-5
            print(p.name,a,b,perm,rd(margin),ok,flush=True)
            evidence.append(dict(first=a,last=b,win=perm,runner_up=runner,margin_sum_y_mse=rd(margin),score=rd(score),raw_y_mse=d.tolist(),max_diagonal_discrepancy=diff,negative_transposed_frames=[a+k,a+k+1],negative_order=[a+i for i in negorder],passed=ok))
        checks.append(dict(audit=proof(p),movie=movie,source=proof(base)if not phone else proof(base/args.record),frames=keys,windows=evidence))
    verdict=bool(checks)and all(v['passed']for e in checks for v in e['windows'])
    return dict(status='PASS'if verdict else 'REVIEW',checker=proof(Path(__file__)),test='Unique minimum-cost bijection with 2-frame handles on either side; costs for diagonal and immediate neighbors cross-checked by separate decoder. Each window replayed with an injected transposition. Does not establish arbitrary non-local order.',checks=checks)
if __name__=='__main__':
    p=arguments();p.add_argument('--record',default='delivery.json');p.add_argument('audit',nargs='+',type=Path);args=p.parse_args()
    sys.exit(save(args.out,resolve(args)))
