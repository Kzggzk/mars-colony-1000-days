"""Non-destructive negative tests and an intentional three-part edit in a new copy."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vse_test import readback
from vse import *
def edit(root,src,dst,out):
    require(src!=dst and not dst.exists(),'Choose a new destination for the edit test')
    B.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    s=B.context.scene;doc=readback(s,root);require(doc['mode']=='stems','Test the four-stem timeline')
    rows=[]
    def test(name,expected,action,restore):
        action()
        try:
            readback(s,root)
        except ValueError as e:
            require(expected in str(e),'Wrong failing condition '+name+' '+str(e))
            rows.append(dict(test=name,rejected=True,reason=str(e)))
        else:raise ValueError('Undetected Blender mutation '+name)
        finally:restore()
    def change(name,item,attr,new,why):
        old=getattr(item,attr)
        test(name,why,lambda:setattr(item,attr,new),lambda:setattr(item,attr,old))
    def find(k,shot=None):
        return next(x for x in strips(s) if x['mars_layer']==k and(not shot or x['mars_shot']==shot))
    v=find('main','28A');mask=find('ink','40B');fx=find('foley')
    l,r,f=handles(v);lane=v.channel
    def slip(n):
        # Narrow the working gap first. Blender auto-shuffles overlapping strips to free channels.
        v.left_handle=l+6;v.right_handle=r-6
        v.content_start=n
        v.left_handle=l;v.right_handle=r
        if v.channel!=lane:v.channel=lane
        require(handles(v)==(l,r,n),'Relative trim failed')
    test('28A 画面滑动 4 帧','Clip timing',lambda:slip(-4),lambda:slip(f))
    change('25p 时间基',s.render,'fps',25,'Frame clock')
    change('末帧多 1 帧',s,'frame_end',FRAMES,'Frame clock')
    change('章点晚 1 帧',s.timeline_markers[0],'frame',s.timeline_markers[0].frame+1,'Chapter markers')
    change('40B 字幕片段被禁用',mask,'mute',True,'Muted strip')
    change('透明通道错误',mask,'alpha_mode','PREMUL','Wrong alpha mode')
    change('拟音 gain = 0.5',fx,'volume',.5,'Mix gain')
    change('拟音少 1 帧',fx,'right_handle',FRAMES-1,'Audio shift')
    change('对白整轨静音',s.sequence_editor.channels[find('dialogue').channel],'mute',True,'Muted channel')
    seq=s.sequence_editor.strips
    def duplicate():
        x=seq.new_sound('Test mix',B.path.relpath(str(root/wavefile('mix'))),10,0)
        x['mars_layer']='mix'
    test('误将总混也放入分轨版','Duplicate or unexpected audio',duplicate,lambda:seq.remove(find('mix')))
    require(doc==readback(s,root),'Fault test did not restore baseline')
    slip(-4);mask.mute=True;fx.volume=.5
    altered=readback(s,root,except_test=True)
    require(doc['trimDigest']!=altered['trimDigest'],'Source trim unchanged')
    dst.parent.mkdir(parents=True,exist_ok=True)
    sanitize(s)
    B.ops.wm.save_as_mainfile(filepath=str(dst),check_existing=False,compress=False,relative_remap=True)
    result=dict(status='PASS',blender=doc['blender'],checks=rows,originalTrimHash=doc['trimDigest'],changedTrimHash=altered['trimDigest'],
       edit={'main28A':dict(timeline=[l,r],source=[l+4,r+4]),'ink40B':dict(muted=True,range=list(handles(mask)[:2])),'foleyGain':fx.volume})
    write(out,result)
    print('TESTS',len(rows),'saved',dst.name,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=BASE);p.add_argument('--input',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--record',type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    edit(a.root.resolve(),a.input.resolve(),a.out.resolve(),a.record.resolve())
