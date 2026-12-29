"""Open the actual compressed deliverables with scripts disabled.
Check IDs, parameters, evaluated topology, embedded resources and render a still."""
import bpy,sys,hashlib,math,json,runpy
from pathlib import Path
clear_stamp=runpy.run_path(str(Path(__file__).resolve().with_name('png-privacy.py')))['clean_preview']
root=Path.cwd();assets=root/'assets';audit=root/'audit';stills=root/'previews'
stills.mkdir(exist_ok=True)
names=sys.argv[sys.argv.index('--')+1:]or['T01','G12','E18','D02','Sol-0001','Sol-1000']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def count(s):
 deps=bpy.context.evaluated_depsgraph_get();total=0
 for o in s.objects:
  if o.type=='MESH' and not o.hide_render:total+=len(o.evaluated_get(deps).data.polygons)
 return total
def assign(knob,values):
 for name,value in values.items():knob[name]=value
 knob.update_tag();bpy.context.view_layer.update()
def verify(name):
 record=json.loads((audit/(name+'-blender.json')).read_text())
 p=assets/(name+'.blend');assert sha(p)==record['blendSHA256']
 bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=True,use_scripts=False)
 s=bpy.context.scene;knob=next(o for o in s.objects if 'sun_energy'in o)
 assert not bpy.data.libraries and all(not t.filepath for t in bpy.data.texts)
 packed=[m for m in bpy.data.images if m.type=='IMAGE'and m.source=='FILE']
 assert all(m.packed_file and m.filepath_raw.startswith('//')for m in packed)
 files=[o.name for o in bpy.data.images if o.type=='IMAGE'and o.source=='FILE']
 sun=next(o for o in s.objects if o.type=='LIGHT'and o.data.type=='SUN')
 cam=s.camera;orig={k:knob[k]for k in knob.keys()};n=count(s)
 assert n==record['preparedTriangles'],(n,record['preparedTriangles'])
 assert sorted([o.get('crewId')for o in s.objects if o.get('crewId')])==record['crew']
 assert sorted([o.get('moduleId')for o in s.objects if o.get('moduleId')])==record['modules']
 control={'camera_mm':47.,'sun_energy':1.73,'sun_bearing':35.,'sun_elevation':63.,'sky_strength':.23}
 if 'rock_density'in orig:control.update(rock_density=.5,rock_size=.82)
 assign(knob,control);reduced=count(s)
 env=next(n for n in s.world.node_tree.nodes if n.type=='BACKGROUND')
 test=[cam.data.lens,sun.data.energy,math.degrees(sun.rotation_euler.z),90-math.degrees(sun.rotation_euler.x),env.inputs['Strength'].default_value]
 assert max(abs(a-b)for a,b in zip(test,list(control.values())[:5]))<.001,(name,test)
 if 'rock_density'in orig:assert 0<reduced<n
 assign(knob,orig);restored=count(s);assert restored==n
 check={'assetId':name,'blendSHA256':sha(p),'status':'PASS','originalTriangles':n,'modifiedTriangles':reduced,'restoredTriangles':restored,'testedValues':control,'measuredLensLightSky':test,'packed':files,'externalLibraries':0,'autostart':False}
 if '--no-render'not in sys.argv:
  s.render.resolution_x=960;s.render.resolution_y=540;s.render.resolution_percentage=100;s.cycles.samples=5;s.cycles.use_denoising=True
  s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.cycles.device='CPU'
  s.render.threads_mode='FIXED';s.render.threads=6
  s.render.use_stamp_filename=False
  still=stills/(name+'.png');s.render.filepath=str(still);bpy.ops.render.render(write_still=True)
  clear_stamp(still)
  check.update(preview=still.name,previewSHA256=sha(still))
 (audit/(name+'-reopen.json')).write_text(json.dumps(check,indent=2,ensure_ascii=False)+'\n')
 print('REOPEN',name,n,reduced,restored,flush=True)
for name in names:
 if not name.startswith('--'):verify(name)
