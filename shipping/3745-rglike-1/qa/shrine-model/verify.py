import bpy, numpy as np, sys, json, hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))

bpy.ops.wm.read_factory_settings(use_empty=True)
fbx=root/'GPTFortune.fbx'
bpy.ops.import_scene.fbx(filepath=str(fbx),colors_type='LINEAR')
main=bpy.data.objects['GPTFortune']
ucx=[o for o in bpy.context.scene.objects if o.name.startswith('UCX_')]
assert len(ucx)==9
for o in ucx:o.hide_render=True
m=main.data
p=np.array([main.matrix_world@v.co for v in m.vertices])*[100,-100,100]
exp=json.loads((root/'bounds.json').read_text())
assert np.max(abs(p.min(0)-exp['min']))<.0002 and np.max(abs(p.max(0)-exp['max']))<.0002
assert np.isfinite(p).all()
ref=json.loads((root/'../shrine-reference/shrine.json').read_text(encoding='utf-8-sig'))
pos=np.array(ref['niagara'])
for i,part in enumerate(ref['ucx']):
 o=bpy.data.objects['UCX_GPTFortune_%02d'%i]
 source=np.array(part['vertices'])
 dest=np.array([o.matrix_world@v.co for v in o.data.vertices])*[100,-100,100]
 assert np.allclose(np.sort(source,axis=0),np.sort(dest,axis=0),atol=.0001)
stats=dict(sha256=hashlib.sha256(fbx.read_bytes()).hexdigest(),vertices=len(p),triangles=len(m.polygons),ucx=len(ucx),slots=[mat.name for mat in m.materials],uv=[layer.name for layer in m.uv_layers],bounds=exp,colors=[a.name for a in m.color_attributes],niagara=pos.tolist())
assert len(stats['uv'])==2 and len(stats['colors'])==1 and len(stats['slots'])==4
# Check each uncut base vertex against both original UV channels.
from mathutils.kdtree import KDTree
coords=np.array(ref['vertices'])
tree=KDTree(len(coords))
for i,co in enumerate(coords):tree.insert(co,i)
tree.balance()
raw_uv=np.stack([ref['uv'],ref['uv1']],axis=1)
uv=np.stack([[e.uv[:] for e in layer.data] for layer in m.uv_layers],axis=1)
uv[:,:,1]=1.-uv[:,:,1]
base_points=set()
errors=[]
for poly in m.polygons:
 if poly.material_index: continue
 for j in poly.loop_indices:
  idx=m.loops[j].vertex_index
  if p[idx,2]>=16.659:continue
  base_points.add(idx)
  candidates=[i for co,i,d in tree.find_range(p[idx],.0003)]
  assert candidates
  err=np.max(abs(raw_uv[candidates]-uv[j]),axis=(1,2)).min()
  errors.append(float(err))
stats['baseUncut']={'vertices':len(base_points),'checkedCorners':len(errors),'maxUVError':max(errors),'mismatches':len([v for v in errors if v>.00005])}
for side in [-1,1]:
 ids=np.where(((p[:,0]-pos[0])*side>0)&(p[:,1]>20)&(p[:,2]>137)&(p[:,2]<169))[0]
 pt=p[ids]
 print('hands',side,len(ids),pt.min(0),pt.max(0))
 stats['hand'+str(side)]={'min':pt.min(0).tolist(),'max':pt.max(0).tolist(),'closest':float(np.linalg.norm(pt-pos,axis=1).min())}
print(json.dumps(stats))
(root/'readback.json').write_text(json.dumps(stats,indent=2))
if 'votive' in sys.argv:
 s=bpy.context.scene
 s.world=bpy.data.worlds.new('Night')
 s.world.color=(.009,.012,.024)
 s.render.engine='CYCLES'
 s.cycles.samples=12
 s.cycles.max_bounces=4
 s.cycles.use_denoising=True
 s.render.resolution_x=1000
 s.render.resolution_y=1260
 s.render.resolution_percentage=100
 s.render.image_settings.file_format='PNG'
 s.view_settings.view_transform='AgX'
 s.view_settings.look='AgX - Medium High Contrast'
 for m,color in zip(main.data.materials,[(.17,.15,.13),(.7,.65,.53),(.43,.385,.31),(.115,.095,.09)]):
  m.use_nodes=True
  nt=m.node_tree
  bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
  bs.inputs['Roughness'].default_value=.65
  cc=nt.nodes.new('ShaderNodeVertexColor')
  cc.layer_name='Stone'
  mix=nt.nodes.new('ShaderNodeMixRGB')
  mix.blend_type='MULTIPLY'
  mix.inputs[0].default_value=1
  mix.inputs[1].default_value=(*color,1)
  nt.links.new(cc.outputs['Color'],mix.inputs[2])
  nt.links.new(mix.outputs['Color'],bs.inputs['Base Color'])
 from mathutils import Vector
 # A continuous studio sweep keeps the horizon away from the hands.
 from math import cos,sin,pi
 rows=[(-4,-.011),(1,-.011)]+[(1+1.6*sin(t),1.589-1.6*cos(t)) for t in np.linspace(0,pi*.5,32)[1:]]+[(2.6,8)]
 plane=bpy.data.meshes.new('Sweep')
 plane.from_pydata([(x,y,z) for y,z in rows for x in (-12,12)],[],[(i,i+1,i+3,i+2) for i in range(0,len(rows)*2-2,2)])
 ground=bpy.data.objects.new('Sweep',plane)
 s.collection.objects.link(ground)
 for p in plane.polygons:p.use_smooth=True
 groundmat=bpy.data.materials.new('Backdrop')
 groundmat.diffuse_color=(.017,.02,.035,1)
 ground.data.materials.append(groundmat)
 target=Vector((0,0,1.01))
 def aim(o):
  o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
 for loc,energy,size,color in [((-2.2,-2.4,4),155,2.5,(1,.84,.63)),((2.3,-2.2,2.7),90,2.7,(.68,.72,1)),((1.4,1.5,3.1),207,1.6,(.65,.71,1)),((-1,1.5,1.7),93,1.8,(.77,.55,1))]:
  bpy.ops.object.light_add(type='AREA',location=loc)
  obj=bpy.context.object
  obj.data.energy=energy
  obj.data.size=size
  obj.data.color=color
  aim(obj)
 # A light marker solely for checking the original Niagara origin after re-import.
 bpy.ops.mesh.primitive_uv_sphere_add(radius=.056,location=pos*[.01,-.01,.01])
 marker=bpy.context.object
 live=bpy.data.materials.new('Niagara position only')
 live.use_nodes=True
 em=live.node_tree.nodes.get('Principled BSDF')
 em.inputs['Emission Color'].default_value=(.6,.112,1,1)
 em.inputs['Emission Strength'].default_value=13
 marker.data.materials.append(live)
 bpy.ops.object.light_add(type='POINT',location=marker.location)
 bpy.context.object.data.energy=3
 bpy.context.object.data.color=(.57,.062,1)
 bpy.context.object.data.shadow_soft_size=.075
 marker.visible_shadow=False
 bpy.ops.object.camera_add(location=(1.25,-5.5,1.57))
 s.camera=bpy.context.object
 s.camera.data.lens=82
 aim(s.camera)
 s.use_nodes=True
 tree=s.node_tree
 tree.nodes.clear()
 fx=tree.nodes.new('CompositorNodeGlare')
 fx.glare_type='FOG_GLOW'
 fx.quality='HIGH'
 tree.links.new(tree.nodes.new('CompositorNodeRLayers').outputs['Image'],fx.inputs['Image'])
 tree.links.new(fx.outputs['Image'],tree.nodes.new('CompositorNodeComposite').inputs['Image'])
 s.render.filepath=str(root/'light-marker.png')
 bpy.ops.render.render(write_still=True)
