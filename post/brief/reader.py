"""Generate the offline evidence reader. It uses exactly the same video and EDL as the print."""
import sys
sys.dont_write_bytecode=True
import json
from pathlib import Path
from brief import Cut,arguments,read,write,tc,digest,need

def build(c):
    root=c.out
    ledger=read(root/'qa/ledger.json');E13=ledger['E13'];E18=ledger['E18'];s=ledger['sol1000']
    a=read(root/'qa/accept.json');q=a['timing'];p=q['battery'];r=q['response']
    byday={x['sol']:x for x in E13['days']};b=byday
    timing='edit/audio.json';bank='qa/ledger.json';edl='edit/source.csv'
    cueList={q['name']:q for q in read(root/'edit/audio.json')['cues']}
    def entry(start,frame,title,caption,detail,file,field,links):
        d=c.rows[frame]
        return dict(start=start,frame=frame,title=title,caption=caption,description=detail,file=file,field=field,
                    sol=d['sol'],src=d['srcFrame'],shot=d['shot'],tc=tc(frame),links=links)
    cards=[
      entry(0,101,'从 4 人起步','1 顶帐篷',
            '第 1 日只有 T01。先听锁扣，再看帐篷门前的 4 人。旁白报告的是这批人抵达时的规模。',
            bank,'first · population / active',[[q['lockFirstExposure'],'锁扣就位'],[101,'4 人同框']]),
      entry(168,198,'3 路供电中断','P04 · P05 · P06',
            '第 631 日，P07 汇流柜的中间 3 路脱开。两边仍保持接通，基地由其余馈线和电池共同供电。',
            bank,'E13 · event.targets / days',[[180,'断开前'],[p['open'],'首次分离'],[198,'止挡'],[228,'全柜']]),
      entry(208,302,'电池支撑 6 天',f"{b[636]['close']:,.1f} kWh",
            f"第 631 至 636 日，每日净支出 {-b[631]['netChange']:,.1f} kWh。储电从 {b[631]['open']:,.0f} 降至 {b[636]['close']:,.1f} kWh，6 日的用电缺口都为 0。",
            bank,'E13 · days[1…6].close / unmet',[[228,'发电与负载'],[277,'第 635 日'],[302,'第 636 日']]),
      entry(308,330,'复供后再充满','第 637 至 638 日',
            f"第 637 日接点重新闭合，日末储电 {b[637]['close']:,.1f} kWh。第 638 日才回到 {b[638]['close']:,.1f} kWh。",
            bank,'E13 · days[7…8].close',[[p['seated'],'合闸'],[330,'回充'],[p['full'],'满电']]),
      entry(357,434,'最后一批抵达','16 人 · 3 吨干粮',
            f"第 967 日，D02 迎来 {E18['event']['people']} 人。货签的 {E18['dryKg']:,} kg 是本批总量。车辆停稳后才放行，人口由 {E18['openingPeople']} 增至 {E18['closingPeople']}。",
            bank,'E18 · event / dryKg',[[372,'下降'],[q['landing']['touch'],'触地'],[420,'等待'],[q['landing']['release'],'放行']]),
      entry(453,465,'温室与住处','12 座成熟温室',
            '先看温室，再看 H12 的 12 张床。温室数是全站的成熟设施数，床位数只对应这座住舱。',
            edl,'40B · G12  /  40C · H12',[[465,'温室'],[510,'住舱剖视']]),
      entry(528,557,f"{s['people']} 人，{s['modules']} 个模块",f"自产口粮 {s['localShare']:.2%}",
            f"第 1,000 日，自产口粮约 {s['producedKg']:.2f} kg，需求约 {s['demandKg']:.2f} kg。按日账原值计算，当日自给率为 {s['localShare']:.2%}，余量由库存补足。",
            bank,'sol1000 · producedKg / demandKg',[[541,'全站'],[557,'供粮占比']]),
      entry(591,r['answer'],'最后一次应答','P10 → T01',
            '前 8 盏灯依序点亮，远端 P10 回应。随后在 T01 的弧面反射里看回传，外锁再次扣合。气闸始终封闭。',
            timing,'cues · firstExposure',[[r['answer'],'远端回应'],[660,'镜面回传'],[r['finalLock'],'复扣'],[719,'末帧']])
    ]
    d0,d1=c.days[986:988]
    need(d1['commissioned']==['H12'] and d1['beds']-d0['beds']==12,'H12 bed change')
    solar=c.days[982];need(solar['mature']==12,'Supply context')
    need(ledger['housing']['increasedBeds']==12 and ledger['housing']['confirmedMatureOn983']==12,'Housing proof')
    cards[5].update(file=bank,field='housing · confirmedMatureOn983 / increasedBeds')
    def receipt(title,source,rows,units=''):
        return dict(title=title,source=source,rows=rows,units=units)
    intro=ledger['first']
    bar=E13['event']
    f=lambda n:format(n,',.4f').rstrip('0').rstrip('.')
    details=[
      receipt('起点日账','data/state.json · days[0]',[
       ['火星日',str(intro['sol'])],['常住人口',str(intro['population'])+' 人'],['已投运设施','、'.join(intro['active'])],['外锁接触首帧','短片 f'+str(q['lockFirstExposure'])]]),
      receipt('馈线隔离','data/state.json · events / E13',[
       ['事件覆盖',f"第 {bar['start']} 至 {bar['end']} 日"],['隔离设备','、'.join(bar['targets'])],['汇流柜','P07'],
       ['第 631 日发电',f(b[631]['generated'])],['第 631 日负载',f(b[631]['load'])],['首次脱开',f"短片 f{p['open']}"]],'电量按每个火星日统计，单位为 kWh。'),
      receipt('电池日末余量','data/state.json · days[630…635].ledger.energy',[
       ['第 631 日开账',f(b[631]['open'])],*[[f"第 {i} 日",f(b[i]['close'])]for i in range(631,637)],['6 日未供电量',f(sum(b[i]['unmet']for i in range(631,637)))]],'单位为 kWh，界面保留至多 4 位小数。'),
      receipt('复供与回充','data/state.json · days[636…637].ledger.energy',[
       ['第 637 日首次接通',f"短片 f{p['seated']}"],['第 637 日日末',f(b[637]['close'])],['第 638 日日末',f(b[638]['close'])],
       ['满电首帧',f"短片 f{p['full']}"]],'电池余量单位为 kWh。接点闭合时刻和每日结算分开核对。'),
      receipt('末批补给','data/state.json · events / E18',[
       ['降落点','D02'],['到达日','第 967 日'],['原有人口',str(E18['openingPeople'])+' 人'],['抵达人数',str(E18['event']['people'])+' 人'],
       ['日末人口',str(E18['closingPeople'])+' 人'],['整批干粮',f"{E18['dryKg']:,} kg"],['许可开通','短片 f'+str(q['landing']['release'])]]),
      receipt('设施口径','data/state.json · days[982, 986, 987]',[
       ['第 983 日成熟温室',str(solar['mature'])+' 座'],['第 987 日全站床位',str(d0['beds'])+' 张'],['第 988 日新增设施',d1['commissioned'][0]],
       ['第 988 日全站床位',str(d1['beds'])+' 张'],['H12 床位增量',str(d1['beds']-d0['beds'])+' 张']]),
      receipt('第 1,000 日结账','data/state.json · days[999].ledger.food',[
       ['常住人口',str(s['people'])+' 人'],['投入运行',str(s['modules'])+' 个模块'],['自产口粮',str(s['producedKg'])+' kg'],
       ['当日需求',str(s['demandKg'])+' kg'],['自产量 ÷ 需求量',format(s['localShare'],'.2%')],['未满足需求',str(s['shortfallKg'])+' kg']],
       '占比按当日未舍入的原始值计算。库存补足缺口，不推算长期供给上限。'),
      receipt('远端回传与复扣','conform-p05/finale.json · cues',[
       ['P10 首次回应','f'+str(r['answer'])],['镜面回灯','、'.join(str(cueList[k+' repeat']['firstExposure'])for k in ('P10','P06','P03','G08','T01','H08','B04','I07'))],
       ['最后一盏回灯','f'+str(r['repeatLast'])],['T01 外锁再次扣合','f'+str(r['finalLock'])],['复扣回稳','f'+str(r['settle'])]],'帧号均从 0 起算，采用镜头中首次可见帧。声源发声样点另列在音效清单。')
    ]
    for card,detail in zip(cards,details):card['proof']=detail
    keys=['frame','srcFrame','sol','shot','id','part']
    table=[[row[k] for k in keys[1:]] for row in c.rows]
    for i,x in enumerate(cards):
        need(x['start']<=x['frame']<720 and x['file']in [timing,bank,edl] and (root/x['file']).exists(),'Index source')
        need(all(0<=f<720 for f,label in x['links']),'Index links')
    write(root/'edit/index-cues.json',dict(type='simulated',sha256=digest(root/'brief-30s.mp4'),references=cards))
    data=json.dumps({'frames':table,'cards':cards},ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    template=Path(__file__).with_name('index.template.html').read_text(encoding='utf8')
    (root/'index.html').write_text(template.replace('__BRIEF__',data),encoding='utf8')
    print('Evidence reader:',len(cards),'claims,',sum(len(v['links'])for v in cards),'marks')
if __name__=='__main__':
    from check import write_hashes
    c=Cut(arguments(True));build(c);write_hashes(c.out)
