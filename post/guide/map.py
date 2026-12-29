"""Generate the single-sheet viewer from a verified local or archive guide and sealed stills."""
from pathlib import Path
import argparse,base64,hashlib,html,json,re
ROOT=Path(__file__).resolve().parents[2]
BASE='https://github.com/Kzggzk/mars-colony-1000-days'
PIN='04ad97102b649e15205d05616a515cbe72f98ed9'
# One claim per cut. Drop headings and line breaks from the longer viewing notes.
NOTES={
 'setup':('T01','首批 4 人住进 1 顶帐篷','从锁扣到确认灯。预置的氧、水和电支撑起步。',14),
 'grow':('G01','通电后，还要等 35 日','第 40 日接电，第 75 日首次收获 1.274 kg 干粮。',6),
 'cave':('B01','地下避难站不增加常住床位','投用后仍有 28 床。选址附近有可用熔岩管属于假设。',5),
 'mine':('I02','一口井停采 8 日，水罐少了 36.8 kg','第 228 至 235 日，库存每天补足 4.6 kg 的净水差额。',7),
 'dust':('E07','光伏少了 90%，当天发电仍够用','第 355 日光伏发电 45.76 kWh，全站发电高于需求 713.25 kWh。',56),
 'gas':('O02','一台制氧机停转，其他设备还能供足','其余设备上限合计 73.979 kg，当日 48 人需要 40.935 kg。',12),
 'pad':('D02','新发射坪接电，旧坪继续保留','第 535 日投运，第 573 日首次接入 12 人。两坪共用一本日账。',15),
 'power':('P07','三路断电，最晚哪天恢复？','原案第 637 日恢复。若拖到第 645 日，第 644 日就会缺 756.424 kWh。',3),
 'water':('I06','回收率差 0.001 个百分点，结果相反','第 1,000 日，91.012% 时缺水 2.2848 kg，91.013% 时余水 5.7248 kg。',20),
 'food':('E16','少送这一船粮，第 958 日首次欠供','假设其余条件不动，这批装 475 kg 仍有缺口，装 476 kg 即可满足全期。',21),
 'lastdust':('E17','尘暴里，当日发电仅比需求多 110.221 kWh','光伏衰减 96%。余量成立的条件是 10 路基荷电源都在线。',3),
 'pov':('C128','接地、停稳、放行，分开看','f3088 坡板接通，f3107 首车停稳，f3124 尚未许可。128 人为日末数。',15),
 'last':('H01','千日结账，还有 20 张空床','第 1,000 日，128 人需干粮 81.542 kg。12 座温室只供 15.289 kg，占 18.75%。',3)
}
def check(b,s):
    if not b:raise ValueError(s)
def digest(b):return hashlib.sha256(b).hexdigest()
esc=html.escape
def build(guide,out,paper=False):
    data=guide.read_text(encoding='utf8')
    m=json.JSONDecoder().raw_decode(data.split('const M=',1)[1])[0]
    key=m['links']['root']
    check((guide.name,key)in [('先看这里.html','mars-colony-1000-days/'),('index.html','research/')],'unsupported folder')
    d=ROOT/'docs/stills'
    index=json.loads((d/'frames.json').read_bytes())
    check(index['sha256']==json.loads((ROOT/'evidence/release/print/release-hd.json').read_bytes())['sha256'],'source')
    rows=[]
    check([q['k']for q in m['claims']]==list(NOTES)and len(index['frames'])==13,'cuts')
    for i,(q,pic) in enumerate(zip(m['claims'],index['frames']),1):
        f=q['f'];sol=q['sol'];k=q['k']
        check((pic['frame'],pic['sol'])==(f,sol)and m['clock'][f]==sol,'day')
        b=(d/pic['file']).read_bytes()
        check(digest(b)==pic['sha256']and pic['file']=='f%04d.jpg'%f,'stills')
        sub,title,note,n=NOTES[k]
        src=(guide.parent/key/q['proof']).read_bytes()
        check(digest(src)==q['head']and dict(q['evidence'])[n]==src.decode().splitlines()[n-1],'proof')
        time='%02d:%02d:%02d'%(f//1440,f//24%60,f%24)
        remote=BASE+'/blob/'+PIN+'/'+q['proof']+'?plain=1#L'+str(n)
        online=BASE+'/blob/main/docs/stills/'+pic['file']
        frame=online if paper else guide.name+'#cue='+k
        href=remote if paper else key+q['proof']
        excerpt=''.join('<p><b>L%d</b>　%s</p>'%(no,esc(line)) for no,line in q['evidence'])
        detail='' if paper else f'''<template><div class="pop"><h2>{title}</h2><p>{esc(q['scope'])}</p>
            <code>{esc(q['proof'])}</code>{excerpt}<small>SHA-256　{q['head']}</small>
            <nav><a href="{frame}">看原镜头 ↗</a><a href="{href}">本地原文 ↗</a><a href="{remote}">GitHub 行号 ↗</a></nav></div></template>'''
        rows.append(f'''<article id="{k}"><a class="scene" href="{frame}" aria-label="{title}，{time}">
        <img alt="{sub}" src="data:image/jpeg;base64,{base64.b64encode(b).decode()}">
        <div class="clock"><strong>{time}</strong><span>f{f:04}　{sub}</span></div>
        <div class="day">{sol:04}</div><div class="note"><strong>{title}</strong><span>{note}</span></div></a>
        <a class="proof" href="{href}" aria-label="{sub} 原文第 {n} 行">L{n:02} ↗</a>{detail}</article>''')
    logo=re.search(r'<svg viewBox="0 0 40 40".*?</svg>',data)[0]
    hdr=BASE+'/releases/download/v1.0.0/red-day-start.zip'if paper else guide.name
    top='下载放映包' if paper else '回到放映页'
    hint='点画面看原帧，点行号查依据' if paper else '点画面看影片，点行号查依据'
    bottom='打开离线包，在放映页按时码查 3D 和收支。在线链接需联网。' if paper else '放映页可切换到 3D 现场，查看当日收支和单项试验。'
    values={'ROWS':'\n'.join(rows),'HEAD':hdr,'TOP':top,'HINT':hint,'FOOT':bottom,'LOGO':logo,
      'LINK':(BASE+'/blob/'+PIN+'/analysis/arrival-margin.md?plain=1#L21' if paper else guide.name+'#cue=food'),
      'LAST':(BASE+'/blob/'+PIN+'/evidence/milestones/1000/brief.md?plain=1#L19' if paper else guide.name+'#cue=last')}
    s=Path(__file__).with_name('map.template.html').read_text(encoding='utf8')
    for k,v in values.items():s=s.replace('@@'+k+'@@',v)
    check('@@'not in s,'unresolved token')
    if paper:s=s.split('<dialog',1)[0]+'</body></html>\n'
    out.write_bytes(s.encode('utf8'))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('guide',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--paper',action='store_true',help='use public links for PDF export')
    o=p.parse_args()
    build(o.guide,o.output,o.paper)
