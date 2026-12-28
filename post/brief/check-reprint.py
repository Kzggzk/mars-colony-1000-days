"""Exercise the portable package with no project data, both with and without an overlay."""
import sys
sys.dont_write_bytecode=True
from check import *
from tempfile import TemporaryDirectory
def verify(out):
    with TemporaryDirectory(dir=Path(__file__).resolve().parent/'.cache',prefix='print-check-')as tmp:
        temp=Path(tmp);composite=temp/'full.mp4';plain=temp/'no-score.mp4'
        def render(path,*opts):
            subprocess.run([sys.executable,'-B',str(out/'reprint.py'),'--out',str(path),*opts],check=True)
        render(composite)
        render(plain,'--no-titles','--omit','score','--dialogue-db','-1')
        return compare(out,composite,plain)
def compare(out,composite,plain):
    basic={'default':picture_pts(composite),'noTitlesNoScore':picture_pts(plain)}
    def packet_hash(p):
        return run(['-i',p,'-map','0:v:0','-c:v','copy','-f','hash','-hash','sha256','-']).decode().strip().split('=')[1]
    h=packet_hash(out/'brief-clean.mp4')
    need(h==packet_hash(plain),'Video elementary stream was changed')
    stats,frame=measures(proxy(out/'brief-30s.mp4'),proxy(composite))
    need(frame.max()<2,'Portable composite appearance')
    def sound(p,mix):
        y=np.frombuffer(run(['-i',p,'-map','0:a','-c:a','pcm_f32le','-f','f32le','-']),'<f4').reshape(-1,2)[:1440000].astype('f8')
        x=mix/(1<<23)
        per=(x*y).reshape(30,-1).sum(1)/np.sqrt((x*x).reshape(30,-1).sum(1)*(y*y).reshape(30,-1).sum(1))
        need(float(per.min())>.98,'Reprint audio reference')
        return round(float(per.min()),7)
    layers={k:pcm(out/'tracks'/(k+'.wav'))for k in LANES}
    mix=pcm(out/'tracks/mix.wav');alt=layers['dialogue']*10**(-1/20)+layers['foley']+layers['ambience']
    report=dict(result='PASS',reprintSHA256=digest(out/'reprint.py'),videoTracks=basic,defaultVsViewingCopy160x90=stats,
      cleanH264PacketsSHA256=h,defaultMinCorrelationPerSecond=sound(composite,mix),alternateMinCorrelationPerSecond=sound(plain,alt),
      alternateOptions=['--no-titles','--omit','score','--dialogue-db','-1'])
    write(out/'qa/reprint.json',report);print('PASS',stats,report['defaultMinCorrelationPerSecond'],report['alternateMinCorrelationPerSecond'])
    return report
if __name__=='__main__':
    src=Path(__file__).resolve().parent
    (src/'.cache').mkdir(exist_ok=True)
    dest=Path(sys.argv[1]).resolve()if len(sys.argv)>1 else src/'final'
    verify(dest);write_hashes(dest)
