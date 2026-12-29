"""Assemble a local exchange folder. Uses only local assets and the standard library."""
from pathlib import Path
import hashlib,json,zipfile,sys,runpy,subprocess,os,tempfile
d=Path(__file__).resolve().parent.parent
read=lambda name:json.loads((d/'audit'/name).read_text(encoding='utf-8'))
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
meta=[('Sol-1000','62 座设施与 128 人','全站联调 · 回灯已亮'),('Sol-0001','第一顶帐篷与 4 人','原点 · 先遣区'),('E18','最后一船抵达','16 名乘员 · 3,000 kg 干粮'),('T01','先遣帐篷','气闸、联锁与系缆'),('G12','末座温室','植床、收获箱与出仓轨'),('D02','东侧着陆坪','引导灯与接驳柜')]
manifest={'version':1,'unit':'metre','glTF':'2.0 binary','blender':'5.2.1 LTS','mode':'Static editable snapshots','models':[]}
# Migrate previously rendered stills only after checking their original manifest hashes.
runpy.run_path(str(d/'tools/png-privacy.py'))['prepare'](d)
privacy=['node',str(d/'tools/private-paths.mjs'),str(d)]
subprocess.run(privacy,check=True)
assert read('three.json')['status']==read('path-scan.json')['status']=='PASS'
cards=[]
for k,title,desc in meta:
 exp=read(k+'-export.json');imp=read(k+'-blender.json');back=read(k+'-reopen.json')
 assert imp['status']==back['status']=='PASS'
 assert exp['drawnTriangles']==imp['nativeTriangles']==back['restoredTriangles']
 keys=['assetId','sol','frame','seconds','worldOrigin','activeModules','people','drawnTriangles','meshDefinitions','linkedMeshUses','bounds','sourceState']
 rec={i:exp[i]for i in keys};rec.update(files={},preparedObjects=imp['preparedObjects'])
 for ext in ['glb','blend','png']:
  path=('previews/' if ext=='png' else 'assets/')+k+'.'+ext;p=d/path
  rec['files'][ext]={'path':path,'bytes':p.stat().st_size,'sha256':digest(p)}
  assert rec['files'][ext]['sha256']==dict(glb=exp['sha256'],blend=imp['blendSHA256'],png=back['previewSHA256'])[ext]
 manifest['models'].append(rec)
 tag=''.join(f'<a href="{rec["files"][x]["path"]}" download>{label} <span>{rec["files"][x]["bytes"]/1e6:.1f} MB</span></a>'for x,label in [('blend','Blender'),('glb','GLB')])
 cards.append(f'<article><a href="previews/{k}.png"><img src="previews/{k}.png" alt="{title}" width="960" height="540"></a><div><aside>{k} &nbsp;·&nbsp; SOL {exp["sol"]:04d} &nbsp;·&nbsp; f{exp["frame"]}</aside><h2>{title}</h2><p>{desc}　{exp["drawnTriangles"]:,} 面</p><footer>{tag}</footer></div></article>')
(d/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>赤昼 · 火星模型交换包</title><style>
*{box-sizing:border-box}body{background:#161c1d;color:#f1e6cf;margin:0 auto;max-width:1240px;padding:4vw;font:16px/1.6 system-ui,sans-serif}header{padding:6px 0 24px;border-bottom:1px solid #5e6159;margin-bottom:30px}aside{font:600 13px/1.7 ui-monospace,monospace;letter-spacing:.1em;color:#ecab7e}h1{font-size:clamp(32px,5vw,64px);line-height:1.1;letter-spacing:-.045em;margin:.34em 0}h2{margin:5px 0;font-size:26px}p{margin:.2em 0 .9em;color:#c5c9c0}a{color:#83deca;text-decoration:none}a:focus-visible,a:hover{outline:2px solid #83deca}main{display:grid;gap:28px;grid-template-columns:repeat(2,minmax(0,1fr))}article{background:#222a2b}article>div{padding:22px}img{display:block;width:100%;height:auto}footer{display:flex;gap:12px;flex-wrap:wrap}footer a{border:1px solid #6d8783;padding:.45em .85em}footer span{font-size:.78em;color:#cee4da}section{margin-top:32px}nav{display:flex;gap:20px;flex-wrap:wrap}@media(max-width:760px){main{grid-template-columns:1fr}article>div{padding:16px}}</style>
<header><aside>ARCADIA　/　SOL 0001—1000</aside><h1>赤昼 · 模型交换包</h1><p>6 组可编辑静态模型。点击图片看 Blender 实际渲染，按下方格式取用本地文件。</p><nav><a href="README.md">中文使用说明</a><a href="manifest.json">模型清单</a><a href="SHA256SUMS">校验值</a></nav></header><main>"""+''.join(cards)+"""</main><section><h2>开始编辑</h2><p>解压整个目录，打开任意 .blend，在大纲视图选择 ARC • Controls。物体属性可调焦距、太阳方位和光强。全场模型另可调碎石密度和尺度。小键盘 0 返回编辑相机。建议使用 Blender 5.2。</p><p>所有模型按米计。GLB 采用 +Y 向上，Blender 采用 +Z 向上。独立件回放坐标见说明。两套全场 GLB 需要支持 EXT_mesh_gpu_instancing 的读取器。</p><p>文件保留独立模型、组件和材质。动态烟尘、实时镜面、时间轴、角色绑定、日账和声音留在原工程。</p></section></html>"""
(d/'index.html').write_text(html,encoding='utf-8')
files=[d/f for f in ['README.md','index.html','manifest.json']]
for sub in ('assets','previews','audit','tools'):
 files+=sorted(p for p in (d/sub).iterdir()if p.is_file()and not p.name.startswith('.')and p.suffix in {'.md','.mjs','.sh','.py','.json','.png','.blend','.glb'})
(d/'SHA256SUMS').write_text(''.join(digest(p)+'  '+p.relative_to(d).as_posix()+'\n'for p in files))
files.append(d/'SHA256SUMS')
zipname=d/'Mars-1000-Exchange.zip'
# Recheck generated documents and actual file list before publication.
subprocess.run([*privacy,'--check'],check=True)
with tempfile.NamedTemporaryFile(dir=d,prefix='.exchange-',delete=False) as node:
 stage=Path(node.name)
with zipfile.ZipFile(stage,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7,allowZip64=True)as archive:
 for p in files:
  if not p.is_file() or p.is_symlink():raise ValueError('Non-regular package member')
  info=zipfile.ZipInfo('Mars-1000-Exchange/'+p.relative_to(d).as_posix(),(2026,1,1,0,0,0))
  info.create_system=3;info.external_attr=0o100644<<16
  archive.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_STORED if p.suffix in ('.blend','.png')else zipfile.ZIP_DEFLATED,compresslevel=7)
with zipfile.ZipFile(stage)as z:
 assert not z.testzip()
 for p in files:assert hashlib.sha256(z.read('Mars-1000-Exchange/'+p.relative_to(d).as_posix())).hexdigest()==digest(p)
os.chmod(stage,0o644);os.replace(stage,zipname)
print(json.dumps(dict(file=zipname.name,files=len(files),bytes=zipname.stat().st_size,sha256=digest(zipname),unpackedBytes=sum(p.stat().st_size for p in files)),indent=2))
