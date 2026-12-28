"""Read only the delivered 4K pictures. Position and color measurements independent of typography source."""
from pilot import *
def region(name,frame,n,x,y,w,h):
    raw,_=q.ff(['-ss',format(frame/24,'.8f'),'-i',P/(name+'.mov'),'-map','0:v:0','-an','-vf',f'crop={w}:{h}:{x}:{y},format=rgb24','-frames:v',n,'-f','rawvideo','-'])
    return np.frombuffer(raw,np.uint8).reshape(n,h,w,3).astype(np.int16)
def luminance(px):
    x=px/255.
    return (np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)*np.array([.2126,.7152,.0722])).sum(axis=-1)
def main():
    day=region('latch-v2',0,44,376,120,184,86)
    light=region('latch-v2',44,19,1690,1910,390,100)
    state=region('latch-v2',18,9,1420,1640,650,250)
    badge=region('landing',74,8,2100,1200,672,340)
    def fractions(x):
        r,g,b=np.moveaxis(x,-1,0)
        amber=(r-g>28)&(r-b>64)&(r>130)
        mint=(g-r>30)&(b-r>26)&(g>130)
        return [[q.rr(a.mean()),q.rr(m.mean())] for a,m in zip(amber,mint)]
    ys=luminance(day)
    samples=[]
    for i,y in enumerate(ys):
        wh=y[y>.75]
        bg=y[(y>.12)&(y<.68)]
        samples.append(dict(f=i,stroke=q.rr(np.median(wh)),paper=q.rr(np.median(bg)),ratio=q.rr((np.median(wh)+.05)/(np.median(bg)+.05))))
    wr,wg,wb=np.moveaxis(light,-1,0)
    text=(wr>234)&(wg>228)&(wb>190)
    cyan=(wg-wr>15)&(wb-wr>13)&(wg>55)
    outlines=[]
    for i,z in enumerate(text):
        adj=np.zeros_like(z)
        for j in range(-5,6):
            for k in range(-5,6):adj|=np.roll(np.roll(z,j,axis=0),k,axis=1)
        outline=adj & ~z
        y=luminance(light[i])
        outlines.append(dict(f=44+i,tint_fraction=q.rr(cyan[i].mean()),stroke=q.rr(np.median(y[z])),inner_edge=q.rr(np.median(y[outline])),ratio=q.rr((np.median(y[z])+.05)/(np.median(y[outline])+.05))))
    result=dict(script=q.sha(__file__),pilot=q.sha(W/'pilot.json'),color='decoded BT709 video to RGB24, display-style relative luma, scene comparison only',
                day_crop=[376,120,184,86],day=samples,subtitle_crop=[1690,1910,390,100],subtitle=outlines,
                plate_A=dict(first=18,crop=[1420,1640,650,250],amber_mint=fractions(state)),
                plate_B=dict(first=3122,crop=[2100,1200,672,340],amber_mint=fractions(badge)))
    print(samples[0],samples[-1]);print([(z['f'],z['ratio'],z['tint_fraction']) for z in outlines]);print(result['plate_A'],result['plate_B'])
    (W/'surface.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n')
if __name__=='__main__':main()
