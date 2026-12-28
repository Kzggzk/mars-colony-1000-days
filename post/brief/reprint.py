"""Reprint this 30 s edit directly from its portable offline package (Python 3 + FFmpeg)."""
import argparse, math, re, subprocess, sys, wave
from pathlib import Path

here=Path(__file__).resolve().parent
kinds=('dialogue','foley','ambience','score')
def insist(ok,msg):
    if not ok:raise SystemExit(msg)

def main():
    p=argparse.ArgumentParser(description='使用同目录净画面、字层和 4 条 WAV 重新输出 30 秒汇报片。')
    p.add_argument('--out',type=Path,default=Path('reprint.mp4'),help='新建 .mp4 文件，不覆盖已有文件')
    p.add_argument('--no-titles',action='store_true',help='直接复制无字画面')
    p.add_argument('--omit',action='append',choices=kinds,default=[],help='不混入指定音轨，可以重复')
    for key in kinds:p.add_argument('--'+key+'-db',type=float,default=0,metavar='DB',help=key+' 增益，默认 0 dB')
    p.add_argument('--root',type=Path,default=here,help='便携包所在的目录')
    a=p.parse_args();root=a.root;out=a.out
    insist(not out.exists() and out.suffix.lower()=='.mp4','请指定新的 .mp4 文件名。')
    inputs=[];terms=[];labels=''
    for k in kinds:
        if k in a.omit:continue
        src=root/'tracks'/(k+'.wav')
        with wave.open(str(src),'rb') as f:
            insist(f.getparams()[:4]==(2,3,48000,1440000),'需使用原长度的 48 kHz 双声道 24 位 WAV 音轨。')
        level=getattr(a,k+'_db')
        insist(math.isfinite(level)and -96<=level<=24,'请检查各轨增益。')
        n=len(terms);inputs+=['-i',str(src)]
        terms.append((k,level));labels+='[a%d]'%n
    insist(terms,'至少保留一条音轨。')
    def audio(off):
        chain=''.join('[%d:a:0]volume=%.12gdB:precision=double[a%d];'%(i+off,g,i)for i,(_,g)in enumerate(terms))
        return chain+labels+'amix=inputs=%d:duration=first:dropout_transition=0:normalize=0[mix]'%len(terms)
    # Check true peaks before writing. The original mix has ample headroom at unity.
    cmd=['ffmpeg','-hide_banner','-nostdin','-nostats','-xerror']
    check=subprocess.run([*cmd,*inputs,'-filter_complex',audio(0)+';[mix]ebur128=peak=true[print]',
                          '-map','[print]','-f','null','-'],check=True,capture_output=True,text=True)
    m=re.search(r'Peak:\s+([-\d.]+) dBFS',check.stderr.split('Summary:')[-1])
    insist(m and float(m[1])<=-1.0,'当前混音的真峰值过高，请降低有关音轨的增益。')
    cmd+=['-v','error','-n','-i',str(root/'brief-clean.mp4')]
    if a.no_titles:
        graph=audio(1)
        picture=['-map','0:v:0','-c:v','copy']
    else:
        cmd+=['-i',str(root/'titles-alpha.mov')]
        graph=('[0:v]scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int:in_range=limited:out_range=full:in_color_matrix=bt709,format=rgb24[v];'
               '[1:v]format=rgba[t];[v][t]overlay=format=rgb:alpha=straight:eof_action=endall,format=rgb24,'
               'scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int:in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p[picture];'+audio(2))
        picture=['-map','[picture]','-c:v','libx264','-profile:v','high','-level:v','4.1','-pix_fmt','yuv420p',
                 '-crf','15','-preset','medium','-g','48','-threads:v','6','-r','24','-fps_mode','cfr',
                 '-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709']
    cmd+=[*inputs,'-filter_complex_threads','4','-filter_complex',graph,*picture,'-map','[mix]','-map_metadata','0','-map_chapters','0',
          '-ar','48000','-ac','2','-c:a','aac','-b:a','320k','-movflags','+faststart',str(out)]
    subprocess.run(cmd,check=True)
    print('已输出',out.name,'　混音真峰值',m[1],'dBTP')
if __name__=='__main__':main()
