#!/usr/bin/env python3
"""Package one verified native cut, a 4K contact viewer and offline editing and recovery tools."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import argparse,hashlib,json,runpy,re
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
EVIDENCE=ROOT/'evidence/release/native'
WEB='https://github.com/Kzggzk/mars-colony-1000-days'
def sha(b):return hashlib.sha256(b).hexdigest()
def check(it,message):
    if not it:raise ValueError(message)
def package(kind,insert,viewer,zipname):
    jobs=runpy.run_path(str(HERE/'remount.py'))
    spec=jobs['CUTS'][kind]
    jobs['identity'](insert,spec['insert'][1:])
    edition='有字'if kind=='master'else'无字'
    original='赤昼-4K母版.mov' if kind=='master'else'赤昼-4K剪辑底片.mov'
    target='赤昼-4K换镜版.mov' if kind=='master'else'赤昼-4K换镜底片.mov'
    prefix='SOL1000-P07-'+kind+'/'
    content={}
    def include(name,item):
        check(name not in content and '..'not in name and not name.startswith('/'),name)
        if isinstance(item,Path):
            check(item.is_file()and not item.is_symlink(),name)
            content[name]=item.read_bytes()
        else:content[name]=item.encode('utf8')
    include('index.html',viewer)
    d=json.loads(content['index.html'].split(b'<script id="record" type="application/json">')[1].split(b'</script>')[0])
    check(not d['local']and d['edition']==kind and d['result']==spec['output'][1],'Viewer edition')
    check(d['insert']==spec['insert'][2] and d['original']==spec['source'][1],'Viewer sources')
    check(sha(content['index.html'])==json.loads((EVIDENCE/'browser'/(kind+'-index.json')).read_bytes())['source'],'Unreviewed viewer')
    for key,path in d['images'].items():
        check(re.fullmatch('[a-f0-9]{64}',key)and path=='frames/'+key+'.jpg','Expected loose JPEG')
        include(path,viewer.parent/path)
        check(sha(content[path])==key,'JPEG digest')
    include(spec['insert'][0],insert)
    for n in ('VSE.md','vse.py','remount.py','test_remount.py'):
        include(n,HERE/n)
    include('check-delivery.py',ROOT/'tools/check-delivery.py')
    include('master-audit.py',EVIDENCE/'audio/master-audit.py')
    include('母版下载.md',ROOT/'post/guide/MASTERS.md')
    include('take.camera.json',HERE.parent/'handoff/take/take.camera.json')
    include('reading.json',ROOT/'film/reading.json')
    for n in ('README.md','audit.py','faults.py','run.py','render.mjs','print_insert.py','inspect4k.py','inspect4k.html.in','test-viewer.mjs'):
        include('native/'+n,HERE/n)
    include('native/VSE.md',HERE/'VSE.md')
    for n in ('remount.py','vse.py','test_remount.py'):
        include('native/'+n,HERE/n)
    for n in ('audit.json','ledger.csv','reference.json'):
        include('proof/'+kind+'-'+n,EVIDENCE/'audio'/(kind+'-'+n))
    for path in ('blender/'+kind+'.json','browser/'+kind+'-extract.json','browser/'+kind+'-index.json',
                 'remount/'+kind+'.json','remount/verify-'+kind+'.json','retake/frames.json',
                 'retake/'+('titles.json' if kind=='master'else'receipt.json'),'picture/'+kind+'-conform.json',
                 'picture/reference-v2/'+kind+'-v2.json','picture/reference-v2/reference-projection.json'):
        include('proof/'+path,EVIDENCE/path)
    for n in ('LICENSE','NOTICE.md','film/type/type.json','film/type/OFL.txt','docs/earcut-LICENSE.txt','requirements.txt','package-lock.json'):
        include(n,ROOT/n)
    for file in sorted((ROOT/'docs/licenses').glob('*.txt')):include('docs/licenses/'+file.name,file)
    include('SOURCES.md',f'# 考据与证据\n\n[原始资料、口径和出处]({WEB}/blob/613cb53c0512df04dd1ce16c2a92846f26d250fc/SOURCES.md) · [完整源码]({WEB}) · [原生 4K 换镜核验]({WEB}/tree/main/evidence/release/native)\n\n本包中的画面是按原始项目重新绘制的模拟重建，片中数值是模型结果。片中的设备、灯色和操作由工程作者设定。完整资料表也随主工程源码提供。\n')
    include('说明.md',f'''# 赤昼 · P07 复电现场，4K {edition}版

双击 `index.html`。第 637 日的日末电量是 7,474.6 kWh。选择“三路复电”，切换前后 2 帧，P04、P05、P06 的实际触点在 f2266 才扣合。横向或纵向两幅图分别来自原镜头和换镜版。图像为模拟重建，数值是日级模型结果。网页可离线使用。移动时一并保留同层的 `frames` 文件夹。

## 已拿到的内容

- `{insert.name}` 是 3,840 × 2,160、24 fps、48 帧的原生 ProRes 422 HQ 插片。无音轨，自带 00:01:33:20 起始时码。{('原字幕已合成。' if kind=='master' else '无叠加字层，机身读数保留。')}
- `take.camera.json` 是浏览器导出的真实机位。`proof/{kind}-ledger.csv` 可按帧核对新旧图像来源、音频样本位置和摘要。
- 所有命令均从本文件所在目录运行。先执行 `python3 -IBS check-delivery.py` 检查解压内容。Windows 可把 `python3` 换成 `py -3`。
- 如需 144 秒长片，须另备原始 **{original}**。母版下载及合并见[母版说明](母版下载.md)。请把原片放到本目录的上一层。原片、压缩较小的 HEVC 和换镜后长片文件不同。

## 只生成换镜长片

只需要 Python 3.9+ 和原片。为新文件另留至少 13 GB，输出磁盘须支持超过 4 GB 的文件和硬链接。中断后重跑第 1 条命令。脚本先重查已写部分，拒绝覆盖旧成片或续写有差异的部分。第 2 条只读核对。

```sh
python3 -IBS remount.py {kind} "../{original}" "../{target}"
python3 -IBS remount.py {kind} "../{original}" "../{target}" --verify
```

插片从 f2252 放到 f2299，f2300 立即接回。原始 3,408 帧、11 章以及双声道 48 kHz / 24 位 PCM 全部保留。听点沿用原片，未将声音改到新机位。程序只接受本版原片和插片。校验值如下。

|文件|字节|SHA-256|
|---|---:|---|
|原片|{spec['source'][0]:,}|`{spec['source'][1]}`|
|插片|{spec['insert'][1]:,}|`{spec['insert'][2]}`|
|换镜后全片|{spec['output'][0]:,}|`{spec['output'][1]}`|

## 需要在剪辑台上改

用原片和插片直接创建[Blender 工程](VSE.md)，无需先拼一份新长片。所需 Blender 版本和媒体路径见说明。

```sh
python3 -IBS vse.py --kind {kind} --original "../{original}" --out "../P07-{edition}.blend"
```

需要改机位时，把本包 `native` 文件夹复制进发行源码 `post/guide/` 下，按[原生重绘步骤](native/README.md)操作。路径参数 `--camera` 可直接指向本包的 `take.camera.json`。将新结果接入自己的工程，另做字幕、遮挡和听点审核。随片附的固定摘要用于复印本例。

## 需要独立逐帧审查

以下命令另需 FFmpeg 和 ffprobe。提供原片、插片和换镜后长片，读回视频数据包、切口附近原生像素、全片 PCM 与章节。需采用与本例相同的解码约定。两份输出报告请放在尚未使用的路径。

```sh
python3 -IBS master-audit.py --edition {kind} --negative-tests "../{original}" "{insert.name}" "../{target}" --reading reading.json --json "../{kind}-review.json" --csv "../{kind}-review.csv"
```

[许可与来源](NOTICE.md) · [换镜核验记录]({WEB}/tree/main/evidence/release/native) · [完整工程]({WEB})
''')
    for name,b in content.items():
        if not name.endswith('.md'):continue
        for href in re.findall(r'\]\(([^\s()]+)\)',b.decode('utf8')):
            if not href.startswith(('https://','http://','#')):
                check(str(Path(name).parent/href)in content,'Broken in-package target '+href)
    sums=''.join(sha(data)+'  '+n+'\n'for n,data in sorted(content.items()))
    include('SHA256SUMS',sums)
    with ZipFile(zipname,'x')as z:
        for n,raw in sorted(content.items()):
            zi=ZipInfo(prefix+n,(2026,12,29,0,0,0))
            zi.create_system=3;zi.external_attr=0o100644<<16
            z.writestr(zi,raw,compress_type=ZIP_DEFLATED,compresslevel=6)
    with ZipFile(zipname)as z:
        check([prefix+n for n in sorted(content)]==z.namelist(),'Member list')
        for n,raw in content.items():check(z.read(prefix+n)==raw,'Readback '+n)
    return dict(status='PASS',edition=kind,files=len(content),manifest=sha(sums.encode()),expanded=sum(map(len,content.values())),bytes=zipname.stat().st_size,sha256=jobs['sha'](zipname))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('edition',choices=['master','clean'])
    ap.add_argument('--insert',type=Path,required=True)
    ap.add_argument('--viewer',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    o=ap.parse_args()
    print(json.dumps(package(o.edition,o.insert,o.viewer,o.output),indent=2))
if __name__=='__main__':main()
