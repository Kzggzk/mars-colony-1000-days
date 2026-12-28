"""Portable 24fps editorial timeline with relative paths and no private metadata."""
from pathlib import Path

def rt(frame):
    return {'OTIO_SCHEMA':'RationalTime.1','rate':24.0,'value':float(frame)}

def span(start,stop):
    return {'OTIO_SCHEMA':'TimeRange.1','start_time':rt(start),'duration':rt(stop-start)}

def item(classname,name,**details):
    return {'OTIO_SCHEMA':classname,'name':name,'metadata':{},'markers':[],'effects':[],
            'enabled':True,'source_range':None,**details}

def clip(name,url,start,end,metadata):
    ref={'OTIO_SCHEMA':'ExternalReference.1','target_url':url,'available_range':span(0,720),'metadata':{}}
    return item('Clip.2',name,source_range=span(start,end),metadata={'mars':metadata},
                media_references={'DEFAULT_MEDIA':ref},active_media_reference_key='DEFAULT_MEDIA')

def assembly(c):
    tracks=[]
    for kind,filename,label in [('Video','brief-clean.mp4','V1 · 净画面'),('Video','titles-alpha.mov','V2 · 字幕与读数')]:
        children=[]
        for s in c.shots:
            title="{} · {} · SOL {}".format(s['shot'],s['target'],s['solIn'])
            tag={**s,'reel':'MARS4K','sourceFPS':24,'includeEmbeddedAudio':False}
            if filename.endswith('.mov'): tag['alpha']='straight'
            children.append(clip(title,filename,s['dstIn'],s['dstOut'],tag))
        tracks.append(item('Track.1',label,kind=kind,children=children))
    for j,(kind,label) in enumerate([('dialogue','对白'),('foley','拟音'),('ambience','环境'),('score','音乐')]):
        name="A{} · {}".format(j+1,label)
        wav=clip(name,'tracks/'+kind+'.wav',0,720,dict(stereo=True,sampleRate=48000,trimDB=0))
        tracks.append(item('Track.1',name,kind='Audio',children=[wav]))
    return {'OTIO_SCHEMA':'Timeline.1','name':c.ed['title'],'global_start_time':rt(0),
            'metadata':{'mars':{'fps':24,'width':1920,'height':1080,'source':'edit/picture.edl','input':'edit/decision.json'}},
            'tracks':item('Stack.1','tracks',children=tracks)}
