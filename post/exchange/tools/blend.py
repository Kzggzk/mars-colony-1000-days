"""Offline Blender 5.2 import, verification and editable model preparation.
sh tools/blender.sh tools/blend.py [asset IDs] from an exchange folder.
"""
import bpy,bmesh,math,json,struct,sys,os,hashlib,time
from mathutils import Vector,Matrix,Quaternion,kdtree
from pathlib import Path
import numpy as np
root=Path.cwd();assets=root/'assets';audit=root/'audit'
args=sys.argv[sys.argv.index('--')+1:]
names=args or ['T01','G12','D02','E18','Sol-0001','Sol-1000']
hashfile=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
def glass(data,ident):
 length=struct.unpack_from('<I',data,12)[0]
 doc=json.loads(data[20:20+length])
 assert doc['asset']['extras']['assetId']==ident
 return doc,memoryview(data)[28+length:]
def attr(doc,raw,index):
 a=doc['accessors'][index];b=doc['bufferViews'][a['bufferView']];n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
 dt={5126:'<f4',5123:'<u2',5121:'u1',5125:'<u4'}[a['componentType']]
 d=np.frombuffer(raw,dtype=dt,count=n*a['count'],offset=b.get('byteOffset',0)+a.get('byteOffset',0)).reshape((-1,n))
 if a.get('normalized'):return d.astype('float32')/np.iinfo(dt).max
 return d
def trans(points):return np.column_stack([points[:,0],-points[:,2],points[:,1]])
def newcol(parent,title):
 c=bpy.data.collections.new(title);parent.children.link(c);return c
def move(o,dst):
 for c in list(o.users_collection):c.objects.unlink(o)
 dst.objects.link(o)
def obj(node,t,x,y,title=''):
 o=node.nodes.new(t);o.location=(x,y);o.label=title;return o
def prop(o,key,value,low,high,txt):
 o[key]=float(value);o.id_properties_ui(key).update(min=low,max=high,soft_min=low,soft_max=high,description=txt)
def driver(target,key,source,name,expression='v',axis=-1):
 curve=target.driver_add(key,axis) if axis!=-1 else target.driver_add(key)
 d=curve.driver;d.type='SCRIPTED';v=d.variables.new();v.name='v';v.type='SINGLE_PROP';v.targets[0].id=source;v.targets[0].data_path='["'+name+'"]';d.expression=expression
def scatter(points,proto,knob):
 nt=bpy.data.node_groups.new('Arcadia • '+points.name,'GeometryNodeTree');w=nt.links.new
 nt.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
 nt.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
 for label,initial,upper in [('Density',1.,1.),('Size',1.,2.)]:
  q=nt.interface.new_socket(name=label,in_out='INPUT',socket_type='NodeSocketFloat');q.min_value=0;q.max_value=upper;q.default_value=initial
 ip=obj(nt,'NodeGroupInput',-840,270);op=obj(nt,'NodeGroupOutput',720,220)
 inst=obj(nt,'GeometryNodeInstanceOnPoints',250,220,'按实测姿态实例化');real=obj(nt,'GeometryNodeRealizeInstances',489,220,'传递各岩块颜色')
 ref=obj(nt,'GeometryNodeObjectInfo',-420,530,'共享碎石原型');ref.transform_space='ORIGINAL';ref.inputs['Object'].default_value=proto
 w(ip.outputs['Geometry'],inst.inputs['Points']);w(ref.outputs['Geometry'],inst.inputs['Instance'])
 def field(name,t,y):
  f=obj(nt,'GeometryNodeInputNamedAttribute',-830,y,name);f.data_type=t;f.inputs['Name'].default_value=name;return f.outputs['Attribute']
 rate=field('arc_rank','FLOAT',0)
 cond=obj(nt,'FunctionNodeCompare',-420,85,'固定顺序筛选');cond.data_type='FLOAT';cond.operation='LESS_EQUAL'
 def local(name,x,y):
  z=obj(nt,'ShaderNodeValue',x,y,'ARC • '+name);z.outputs[0].default_value=1.
  driver(z.outputs[0],'default_value',knob,'rock_'+name.lower())
  mix=obj(nt,'ShaderNodeMath',x+188,y+100,'Local × global');mix.operation='MULTIPLY'
  w(ip.outputs[name],mix.inputs[0]);w(z.outputs[0],mix.inputs[1]);return mix.outputs[0]
 w(rate,cond.inputs[0]);w(local('Density',-1290,50),cond.inputs[1]);w(cond.outputs['Result'],inst.inputs['Selection'])
 scale=field('arc_size','FLOAT_VECTOR',-215)
 s=obj(nt,'ShaderNodeVectorMath',-384,-245,'不改变点位');s.operation='SCALE'
 w(scale,s.inputs[0]);w(local('Size',-1290,-270),s.inputs['Scale']);w(s.outputs[0],inst.inputs['Scale'])
 spin=field('arc_spin','FLOAT_VECTOR',-445)
 rot=obj(nt,'FunctionNodeEulerToRotation',-380,-500,'XYZ 弧度');w(spin,rot.inputs[0]);w(rot.outputs[0],inst.inputs['Rotation'])
 w(inst.outputs['Instances'],real.inputs['Geometry']);w(real.outputs['Geometry'],op.inputs['Geometry'])
 mod=points.modifiers.new('岩屑 • 可编辑点场','NODES');mod.node_group=nt
def build(ident):
 started=time.monotonic();data=(assets/(ident+'.glb')).read_bytes();doc,raw=glass(data,ident)
 expected=json.loads((audit/(ident+'-export.json')).read_text());assert expected['sha256']==hashlib.sha256(data).hexdigest()
 bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
 p=assets/(ident+'.glb')
 accepted=bpy.ops.import_scene.gltf(filepath=str(p),import_pack_images=True,merge_vertices=False,import_shading='NORMALS',import_merge_material_slots=False)
 assert 'FINISHED' in accepted
 all_objects=list(bpy.data.objects);meshes=list(bpy.data.meshes)
 evidence={'assetId':ident,'source':p.name,'sourceSha256':hashfile(p),'blender':bpy.app.version_string,'nativeObjects':len(all_objects),'nativeMeshes':len(meshes),'nativeMaterials':len(bpy.data.materials),'sets':[]}
 def nativecount():
  refs={m.as_pointer():len(m.polygons) for m in meshes}
  return sum(refs[o.data.as_pointer()] for o in all_objects if o.type=='MESH')
 evidence['nativeTriangles']=nativecount()
 assert evidence['nativeTriangles']==expected['drawnTriangles'],(ident,evidence['nativeTriangles'],expected['drawnTriangles'])
 mods=sorted([o['moduleId']for o in all_objects if 'moduleId'in o]);crew=sorted([o['crewId']for o in all_objects if 'crewId'in o])
 assert mods==sorted(expected['modules']) and crew==sorted(expected['crew'])
 evidence['modules']=mods;evidence['crew']=crew
 # Compare each physical glTF node's world placement in the imported Blender coordinate system.
 nodes=doc['nodes'];parents={c:p for p,n in enumerate(nodes)for c in n.get('children',[])}
 def transform(i):
  n=nodes[i];r=n.get('rotation',[0,0,0,1]);q=Quaternion((r[3],r[0],r[1],r[2]))
  m=Matrix.LocRotScale(Vector(n.get('translation',[0,0,0])),q,Vector(n.get('scale',[1,1,1])))
  return transform(parents[i])@m if i in parents else m
 lookup={o.get('sourcePath'):o for o in all_objects if o.get('sourcePath') is not None}
 check=0;err=0.;endErr=0.;vCount=0
 conv=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
 unique=set()
 for i,n in enumerate(nodes):
  path=n.get('extras',{}).get('sourcePath')
  if path is None:continue
  o=lookup[path];t=conv@transform(i)@conv.transposed()
  err=max(err,max(abs(t[j][k]-o.matrix_world[j][k])for j in range(4)for k in range(4)));check+=1
  if o.type=='MESH' and n['mesh']not in unique:
   unique.add(n['mesh']);pidx=doc['meshes'][n['mesh']]['primitives'][0]['attributes']['POSITION'];original=trans(attr(doc,raw,pidx))
   buff=np.empty(len(o.data.vertices)*3,np.float32);o.data.vertices.foreach_get('co',buff);actual=buff.reshape(-1,3)
   endErr=max(endErr,float(np.max(np.abs(np.max(actual,axis=0)-np.max(original,axis=0)))),float(np.max(np.abs(np.min(actual,axis=0)-np.min(original,axis=0)))))
   vCount+=len(actual)
 evidence.update(nativeNodesChecked=check,maxWorldCoefficientError=err,uniqueVerticesChecked=vCount,meshLocalBoundsError=endErr)
 assert err<.0002 and endErr<.001,(err,endErr)
 s.unit_settings.system='METRIC';s.unit_settings.scale_length=1;s.unit_settings.length_unit='METERS';s.name='Arcadia • '+ident
 s['snapshot_sol']=expected['sol'];s['frame_in_film']=expected['frame'];s['origin_gltf_m']=expected['worldOrigin'];s['sourceGLB']=ident+'.glb'
 rootcol=s.collection;controls=newcol(rootcol,'00 • Studio / 摄影与参数');src=newcol(rootcol,'90 • Sources / 实例原型')
 groupmap={};area={}
 labels={'T':'01 • Origin / 原点','H':'02 • Habitats / 居住','G':'03 • Greenhouses / 温室','L':'04 • Laboratories / 实验','I':'05 • Ice / 采水','O':'06 • Oxygen / 制氧','P':'07 • Power / 电力','D':'08 • Landing / 着陆','B':'09 • Shelters / 避难','C':'10 • Crew / 人员','S':'11 • Terrain / 地貌'}
 def collection(k):
  if k not in area:area[k]=newcol(rootcol,labels[k])
  return area[k]
 selector=bpy.data.objects.new('ARC • Controls  /  可调参数',None);controls.objects.link(selector)
 selector.empty_display_size=1.13;selector.empty_display_type='ARROWS'
 selector.show_name=False
 prop(selector,'sun_energy',3.4,0,10,'Sunlight, W/m²');prop(selector,'sun_elevation',28.,3.,82.,'Solar altitude in degrees');prop(selector,'sun_bearing',-106.,-180.,180.,'Azimuth in degrees')
 prop(selector,'sky_strength',.50,0,2,'Studio ambient intensity');prop(selector,'camera_mm',expected['studioCamera']['mm'],16,120,'Full-frame lens, mm')
 if expected['instances']:
  prop(selector,'rock_density',1.,0.,1.,'Visible fraction of surveyed stone placements');prop(selector,'rock_size',1.,.05,2.,'Relative size at each locked site')
 sets=[o for o in all_objects if o.get('instanceSet')];killed=[];prototypes={}
 for num,holder in enumerate(sets):
  spec=next(n for n in nodes if n['name']==holder['instanceSet'])
  records=spec['extensions']['EXT_mesh_gpu_instancing']['attributes']
  coords=trans(attr(doc,raw,records['TRANSLATION']));angles=attr(doc,raw,records['ROTATION']);size=attr(doc,raw,records['SCALE'])[:,[0,2,1]];tint=attr(doc,raw,records['_COLOR_0'])
  mat=doc['meshes'][spec['mesh']]['primitives'][0]['material']
  tint=tint*np.array(doc['materials'][mat]['pbrMetallicRoughness']['baseColorFactor'][:3],np.float32)
  children=list(holder.children);assert len(children)==len(coords)
  tree=kdtree.KDTree(len(coords))
  for i,pt in enumerate(coords):tree.insert(pt,i)
  tree.balance();worst=0.;wc=0.;seen=set()
  for o in children:
   _,index,distance=tree.find(o.location);seen.add(index);worst=max(worst,distance)
   x,y,z,w=angles[index];basis=Matrix.LocRotScale(Vector(coords[index]),Quaternion((w,x,-z,y)),Vector(size[index]))
   wc=max(wc,max(abs(basis[j][k]-o.matrix_local[j][k])for j in range(3)for k in range(4)))
  assert worst<.001 and wc<.001,(holder.name,worst,wc)
  detail={'name':holder.name,'placements':len(coords),'uniqueMatches':len(seen),'maxNativePositionError':worst,'maxNativeMatrixError':wc}
  mesh=children[0].data;assert all(o.data==mesh for o in children)
  proto=prototypes.get(mesh)
  if proto is None:
   proto=bpy.data.objects.new('SRC • '+str(len(prototypes)+1).zfill(2)+' • Basalt',mesh);src.objects.link(proto);proto.hide_render=True;proto.hide_set(True);proto.hide_select=True
   prototypes[mesh]=proto
  pts=bpy.data.meshes.new('Points • '+holder.name);pts.from_pydata(coords.tolist(),[],[])
  weights=[((j*1103515245+12345)&0x7fffffff)/2147483648 for j in range(len(coords))]
  rot=[tuple(Quaternion((w,x,-z,y)).to_euler('XYZ')) for x,y,z,w in angles]
  def field(name,tp,attribute,values):
   item=pts.attributes.new(name,tp,'POINT');item.data.foreach_set(attribute,np.ascontiguousarray(values,dtype=np.float32).reshape(-1))
  field('arc_size','FLOAT_VECTOR','vector',size);field('arc_spin','FLOAT_VECTOR','vector',rot)
  field('arc_tint','FLOAT_COLOR','color',np.column_stack((tint,np.ones(len(coords)))));field('arc_rank','FLOAT','value',weights)
  objPts=bpy.data.objects.new('FIELD • '+holder.name,pts);collection('S').objects.link(objPts);objPts.parent=holder;objPts['arc_instances']=len(coords)
  scatter(objPts,proto,selector);killed+=children;evidence['sets'].append(detail)
 if killed:bpy.data.batch_remove(killed)
 for m in bpy.data.materials:
  if m.name.startswith('Clasts'):
   n=m.node_tree;bs=next(p for p in n.nodes if p.type=='BSDF_PRINCIPLED')
   col=obj(n,'ShaderNodeAttribute',bs.location.x-290,bs.location.y,'Original per-rock tint');col.attribute_name='arc_tint';n.links.new(col.outputs['Color'],bs.inputs['Base Color'])
 cams=[]
 for o in list(bpy.data.objects):
  if o==selector or o in prototypes.values() or o.get('arc_instances'):continue
  if o.type=='CAMERA':move(o,controls);cams.append(o);continue
  owner=o.get('owner','SITE')
  if owner=='SITE':move(o,collection('S'));continue
  k=owner[0];label=owner if k!='C'else ('C • '+str((int(owner[1:])-1)//16*16+1).zfill(3)+' +')
  if label not in groupmap:groupmap[label]=newcol(collection(k),label+' / '+('Crew' if k=='C' else 'Assembly'))
  move(o,groupmap[label])
  if o.type=='EMPTY':o.empty_display_size=.21 if o.get('moduleId') else .052
 for c in list(bpy.data.collections):
  if not c.children and not c.objects:bpy.data.collections.remove(c)
 assert len(cams)==1
 cam=cams[0];s.camera=cam;cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36;cam.data.lens=expected['studioCamera']['mm'];cam.data.display_size=.6
 driver(cam.data,'lens',selector,'camera_mm');s.render.resolution_x=1920;s.render.resolution_y=1080;s.render.resolution_percentage=100
 light=bpy.data.lights.new('SOL • Sun','SUN');light.energy=3.4;light.angle=.014
 sun=bpy.data.objects.new('SUN • Key',light);controls.objects.link(sun);sun.location=(0,0,9)
 driver(light,'energy',selector,'sun_energy');driver(sun,'rotation_euler',selector,'sun_elevation','(90-v)*0.01745329252',0);driver(sun,'rotation_euler',selector,'sun_bearing','v*0.01745329252',2)
 env=bpy.data.worlds.new('Studio • Martian amber');env.use_nodes=True;s.world=env;bg=next(o for o in env.node_tree.nodes if o.type=='BACKGROUND')
 bg.inputs[0].default_value=(.648,.454,.332,1.);bg.inputs[1].default_value=.50
 driver(bg.inputs[1],'default_value',selector,'sky_strength')
 s.render.engine='CYCLES';s.cycles.samples=40;s.cycles.use_denoising=True;s.render.film_transparent=False;s.render.image_settings.file_format='PNG';s.render.filepath='//renders/'+ident+'-'
 for im in bpy.data.images:
  if im.type=='IMAGE' and im.source=='FILE':
   if not im.packed_file:im.pack()
   im.filepath_raw='//embedded/'+im.name.replace('/','_')+'.png'
 for img in bpy.data.images:
  if img.source=='FILE' and img.type=='IMAGE':assert img.packed_file
 for screen in bpy.data.screens:
  for a in screen.areas:
   # Do not embed the operator's home directory in a saved file browser.
   for space in a.spaces:
    if space.type=='FILE_BROWSER' and space.params is not None:
     space.params.directory=b'_'*256
     space.params.directory=b'//'
   if a.type=='VIEW_3D':
    space=a.spaces.active;space.overlay.show_overlays=False;space.clip_start=.015;space.clip_end=5000
    space.shading.type='SOLID';space.shading.color_type='VERTEX';space.region_3d.view_perspective='CAMERA';space.region_3d.view_camera_zoom=11.
    space.region_3d.view_distance=24 if ident in ['T01','G12'] else 45 if ident in ['E18','D02','Sol-0001'] else 320
    aim=expected['studioCamera']['at'];space.region_3d.view_location=(aim[0],-aim[2],aim[1])
   elif a.type=='PROPERTIES':a.spaces.active.context='OBJECT'
 bpy.ops.object.select_all(action='DESELECT');selector.select_set(True);bpy.context.view_layer.objects.active=selector
 memo=bpy.data.texts.new('开始 / START HERE')
 memo.write('Arcadia   |   '+ident+'   ·   Sol '+str(expected['sol'])+'   ·   f'+str(expected['frame'])+'\n\n')
 memo.write('本文件为静态交接模型。以米为单位。Blender 中 +Z 朝上，+X 向东，−Y 向南。\n')
 memo.write('选中 ARC • Controls 后，在物体属性的自定义属性里调光源、方位、焦距。全场模型可另调岩块密度和大小。\n')
 memo.write('小键盘 0 切换相机。使用材质预览或渲染查看基色。物件按系统与编号分组。编辑共享网格前可在对象数据处设为单用户。\n')
 memo.write('静态几何不含原场景的动态尘雾、时间轴、程序化磨损与镜面探针。实物编号与着陆货物见源 GLB。\n')
 memo.write('Source GLB: '+p.name+'\nFrame origin in glTF XYZ: '+str(expected['worldOrigin'])+'\n')
 # The scene is self-contained. Simple drivers need no Python autorun.
 bpy.context.view_layer.update()
 deps=bpy.context.evaluated_depsgraph_get();actual=0
 for o in s.objects:
  if o.type!='MESH' or o.hide_render:continue
  ev=o.evaluated_get(deps);actual+=len(ev.data.polygons)
  if o.get('arc_instances'):
   rec=next(i for i in evidence['sets']if i['name']==o.parent.name)
   rec['evaluatedTriangles']=len(ev.data.polygons);rec['tintPresent']='arc_tint'in ev.data.attributes
   assert rec['tintPresent']
 evidence['preparedTriangles']=actual
 assert actual==expected['drawnTriangles'],(actual,expected['drawnTriangles'])
 evidence['preparedObjects']=len(s.objects);evidence['sourcePrototypes']=len(prototypes)
 evidence['controls']=list(selector.keys());evidence['embeddedImages']=len([x for x in bpy.data.images if x.packed_file]);evidence['collections']=len(bpy.data.collections)
 bpy.context.preferences.filepaths.save_version=0
 output=assets/(ident+'.blend')
 bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True,relative_remap=False,check_existing=False)
 evidence.update(blend=output.name,blendBytes=output.stat().st_size,blendSHA256=hashfile(output),status='PASS')
 (audit/(ident+'-blender.json')).write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+'\n')
 print('BLENDER',ident,evidence['nativeObjects'],evidence['preparedObjects'],evidence['preparedTriangles'],evidence['blendBytes'],round(time.monotonic()-started,2),flush=True)
for ident in names:build(ident)
