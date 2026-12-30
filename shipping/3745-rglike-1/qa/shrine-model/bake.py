"""Pose the supplied GPT mesh in memory and bake it into the original shrine's frame."""
import bpy,bmesh,json,sys
from pathlib import Path
import numpy as np
from mathutils import Vector
from math import radians,sin,cos
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from preview import preview
ref=json.loads((root/'../shrine-reference/shrine.json').read_text(encoding='utf-8-sig'))
body=bpy.data.objects['GPT_Body_Hair_Costume']
wings=[o for o in bpy.context.scene.objects if o.type=='MESH' and o!=body]
scale=1.878
def smooth(a,b,v):
 t=np.clip((v-a)/(b-a),0.,1.)
 return t*t*(3.-2.*t)
def meshobj(name,verts,faces):
 m=bpy.data.meshes.new(name)
 m.from_pydata(verts,[],faces)
 m.update()
 o=bpy.data.objects.new(name,m)
 bpy.context.collection.objects.link(o)
 return o
def imported(name,j):
 return meshobj(name,np.array(j['vertices'])*[.01,-.01,.01],np.array(j['faces'])[:,::-1].tolist())
def components(m):
 nb=[[] for v in m.vertices]
 for e in m.edges:
  i,j=e.vertices
  nb[i].append(j)
  nb[j].append(i)
 parts=[]
 seen=set()
 for v in range(len(nb)):
  if v in seen: continue
  seen.add(v)
  q=[v]
  for w in q:
   for i in nb[w]:
    if i not in seen:
     q.append(i)
     seen.add(i)
  parts.append(q)
 ids=np.zeros(len(nb),dtype=int)
 for i,q in enumerate(sorted(parts,key=len,reverse=True)): ids[q]=i
 return nb,ids
def basis(direction,thumb):
 a=Vector(direction).normalized()
 w=Vector(thumb)
 b=(w-a*a.dot(w)).normalized()
 return np.array([a,b,a.cross(b)])
def pose(o):
 m=o.data
 nb,k=components(m)
 f,x,z=np.array([o.matrix_world@v.co for v in m.vertices]).T.copy()
 x+=.013
 side=np.sign(x)
 h=abs(x)
 # Raise forearms from the elbows. Crawling the mesh below the sleeve
 # avoids picking up the folds, whose projected positions overlap.
 loose=np.isin(k,[4,17,21,64,69,82,94,100,105,106,108,123,125])
 arm=loose.copy()
 for sign in (-1,1):
  seed=np.argmin(abs(x-sign*.17)+abs(f-.11)+abs(z-.073)+(k!=1))
  arm[seed]=True
  q=[seed]
  for w in q:
   for v in nb[w]:
    if z[v]<.16 and not arm[v]:
     arm[v]=True
     q.append(v)
 assert 250<len(k[arm&~loose])<400
 # Nod from the neck, fading out through the long hair down the back.
 a=smooth(.255,.349,z)*radians(16)
 z1=.303+(z-.303)*np.cos(a)-(f-.11)*np.sin(a)
 f1=.11+(f-.11)*np.cos(a)+(z-.303)*np.sin(a)
 x1=x.copy()
 # Carry cuff and gathered sleeve forward together without stretching the fingers.
 fabric=smooth(.055,.101,h)*smooth(.27,.168,z)*smooth(-.115,.115,z)*smooth(.012,.09,f)
 fabric[k==0]=0
 fabric[np.isin(k,[13,14,7,9])]=smooth(.266,.147,z[np.isin(k,[13,14,7,9])])
 x1+=side*.009*fabric
 f1+=.069*fabric
 z1+=.032*fabric
 old=np.stack((h,f,z),axis=1)
 elbow=np.array([.118,.108,.137])
 rest=np.array([.184,.111,.054])
 target=np.array([.126,.177,.169])
 wrist=np.array([.09,.259,.195])
 src=basis(rest-elbow,(0,1,0))
 dst=basis(wrist-target,(.4,.15,.86))
 fore=(old-elbow)@src.T@dst+target
 hand=(old-rest)@src.T@basis((-.52,.65,.54),(.72,-.18,.75))+wrist
 # Draw the splayed fingers together and turn the palms towards the votive light.
 hand[:,1]-=.020*smooth(.05,-.025,z)
 hand[:,2]-=.009*smooth(.048,-.023,z)
 t=smooth(.082,.047,z)[:,None]
 raised=fore*(1-t)+hand*t
 blend=smooth(.163,.119,z)*arm
 for v,new in zip([x1,f1,z1],[raised[:,0]*side,raised[:,1],raised[:,2]]):
  v+=blend*(new-v)
 # Match the cuff to the mirrored open hand.
 x1[k==21]+=.005
 z1[k==21]+=.003
 # Slightly offset both hands to center the original asymmetrical effect.
 x1-=.020*blend*smooth(.14,.042,z)
 # Taper train and sweep the tail onto the plinth.
 taper=smooth(-.04,-.487,z)
 x1*=1-.57*taper
 f1-=.14
 f1+=taper*.059
 f1*=1-.61*taper-.21*(1-taper)*smooth(.02,-.23,f)
 tail=k==2
 x1[tail]*=(1-.38*smooth(-.18,-.435,z[tail]))
 z1-=(.013+.017*smooth(.04,-.14,f)*(k!=2))*taper
 z1[tail]-=.054*smooth(-.29,-.445,z[tail])
 p=np.stack([x1,-f1,z1+.5],axis=1)*scale+[0.,0.,.157]
 for v,co in zip(m.vertices,p): v.co=co
 return k,p
def open_wing(o):
 m=o.data
 p=np.array([o.matrix_world@v.co for v in m.vertices])
 f,x,z=p.T.copy()
 x+=.013
 side=np.sign(x)
 a=radians(83)
 u=abs(x)-.058
 v=z-.23
 h=.058+1.2*(u*cos(a)-v*sin(a))+.36*u
 dz=.23+1.28*(u*sin(a)+v*cos(a))
 p=np.stack([h*side,.14-f,dz+.5],axis=1)*scale+[0,0,.157]
 o.parent=None
 o.matrix_world.identity()
 for vertex,co in zip(m.vertices,p): vertex.co=co
 print(o.name,p.min(0),p.max(0))
def base():
 o=imported('GPTFortune',ref)
 m=o.data
 for key in ('uv','uv1'):
  uv=m.uv_layers.new(name=key)
  for l in m.loops:
   u,v=ref[key][l.vertex_index]
   uv.data[l.index].uv=(u,1-v)
 bm=bmesh.new()
 bm.from_mesh(m)
 z=.1666
 bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=1e-6,plane_co=(0,0,z),plane_no=(0,0,1),clear_outer=True)
 # Weld only at the cut so native per-corner UV seams survive.
 cut=[v for v in bm.verts if abs(v.co.z-z)<1e-5]
 bmesh.ops.remove_doubles(bm,verts=cut,dist=.00001)
 rim=[e for e in bm.edges if e.is_boundary and all(abs(v.co.z-z)<1e-5 for v in e.verts)]
 caps=bmesh.ops.holes_fill(bm,edges=rim,sides=0)['faces']
 print('base',len(cut),len(rim),len(caps))
 for face in caps:
  face.normal_update()
  if face.normal.z<0:face.normal_flip()
  for layer in bm.loops.layers.uv.values():
   for l in face.loops:
    l[layer].uv=(.5+l.vert.co.x,.5+l.vert.co.y)
 bmesh.ops.triangulate(bm,faces=caps)
 bm.to_mesh(m)
 bm.free()
 return o
def hands(k):
 # Mirror the open hand over the closed one about the light's centerline.
 # Remove the two hanging strands that would point into the flame after rotation.
 bm=bmesh.new()
 bm.from_mesh(body.data)
 hand=[v for v in bm.verts if k[v.index]==4]
 drop=[v for v in bm.verts if k[v.index] in (17,64,69,82,94,100,105,106,108,123,125)]
 dup=bmesh.ops.duplicate(bm,geom=list(set(hand+[e for v in hand for e in v.link_edges]+[p for v in hand for p in v.link_faces])))['geom']
 for v in dup:
  if isinstance(v,bmesh.types.BMVert): v.co.x=-v.co.x-.076
  if isinstance(v,bmesh.types.BMFace): v.normal_flip()
 bmesh.ops.delete(bm,geom=drop,context='VERTS')
 bm.to_mesh(body.data)
 bm.free()
def relief():
 from mathutils.bvhtree import BVHTree
 tree=BVHTree.FromObject(body,bpy.context.evaluated_depsgraph_get())
 pts,faces=[],[]
 # Low relief along the source closed-lid / mouth contours.
 def line(ctrl,thick):
  prev=None
  for i in range(23):
   u=i/22
   x,z=ctrl(u)
   a=float(smooth(.255,.349,z))*radians(16)
   origin=(x,-(.11+.12*cos(a)+(z-.303)*sin(a)-.14),.303+(z-.303)*cos(a)-.12*sin(a)+.5)
   d=Vector((0,cos(a),sin(a)))
   pt=tree.ray_cast(Vector(origin)*scale+Vector((0,0,.157)),d)[0]
   assert pt
   r=(.05+.95*sin(u*3.14159)**.68)*thick
   b=len(pts)
   for j in range(8):
    t=j*3.14159265/4
    pts.append(pt+d*(cos(t)*r*.65-.0005)+Vector((0,-sin(a),cos(a)))*sin(t)*r)
   if prev is not None:
    for j in range(8):
     faces.append((prev+j,prev+(j+1)%8,b+(j+1)%8,b+j))
   prev=b
  faces.extend([tuple(range(b-22*8,b-21*8)),tuple(reversed(range(b,b+8)))])
 for side in [-1,1]:
  line(lambda u:(side*(.012+.025*u),.361+.003*u-.005*sin(u*3.14159)),.0026)
 line(lambda u:((u-.5)*.016,.3335-.0018*sin(u*3.14159)),.00135)
 o=meshobj('Votive',pts,faces)
 bm=bmesh.new()
 bm.from_mesh(o.data)
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
 bm.to_mesh(o.data)
 bm.free()
 return o
palette={'MI_Statue01_Var1':(.172,.15,.13),'Ivory':(.7,.65,.53),'Limestone':(.43,.385,.31),'Basalt':(.115,.095,.09)}
materials=[]
for name,color in palette.items():
 mat=bpy.data.materials.new(name)
 materials.append(mat)
 mat.diffuse_color=(*color,1)
 mat.use_nodes=True
 nt=mat.node_tree
 bs=nt.nodes.get('Principled BSDF')
 bs.inputs['Roughness'].default_value=.62
 cc=nt.nodes.new('ShaderNodeVertexColor')
 cc.layer_name='Stone'
 mix=nt.nodes.new('ShaderNodeMixRGB')
 mix.blend_type='MULTIPLY'
 mix.inputs[0].default_value=1
 mix.inputs[1].default_value=(*color,1)
 nt.links.new(cc.outputs['Color'],mix.inputs[2])
 nt.links.new(mix.outputs['Color'],bs.inputs['Base Color'])
img=bpy.data.images['tripo_image_a1fc0bdd_0']
w,h=img.size
print('texture',w,h)
texture=np.empty(h*w*4,dtype=np.float32)
img.pixels.foreach_get(texture)
texture=texture.reshape(h,w,4)
def color_mesh(o,part=None):
 m=o.data
 m.materials.clear()
 for mat in materials:m.materials.append(mat)
 while len(m.color_attributes):m.color_attributes.remove(m.color_attributes[0])
 attr=m.color_attributes.new(name='Stone',type='BYTE_COLOR',domain='CORNER')
 uv=m.uv_layers.active
 if uv: uv.name='uv'
 for poly in m.polygons:
  poly.use_smooth=True
  slot=0
  if o==body:
   slot=2 if part[poly.vertices[0]] in [2,5,6,7,8,9,10,11,12,13,14,15,16,18,19,20,22,26] else 1
  elif o in wings: slot=2
  levels=[]
  for j in poly.loop_indices:
   lum=1
   if o==body:
    if uv:
     u,v=uv.data[j].uv
     lum=float(texture[int(h*v)%h,int(w*u)%w,:3].mean())
   levels.append(lum)
   value=min(1.,.13+lum*1.01)
   attr.data[j].color=(value,value,value,1)
  if o==body and part[poly.vertices[0]]==0 and np.mean(levels)<.39 and poly.center.z>1.57:
   slot=3
  if o==detail:slot=3
  poly.material_index=slot
 if o in wings:
  m.set_sharp_from_angle(angle=radians(72))
 if m.has_custom_normals:
  bpy.context.view_layer.objects.active=o
  bpy.ops.mesh.customdata_custom_splitnormals_clear()
base_obj=base()
part,p=pose(body)
body.data.update()
bpy.context.view_layer.update()
detail=relief()
for o in wings:open_wing(o)
for o in [base_obj,body,detail,*wings]:
 color_mesh(o,part)
 print('slots',o.name,np.bincount([p.material_index for p in o.data.polygons]))
bpy.ops.object.select_all(action='DESELECT')
hands(part)
for o in [base_obj,body,detail,*wings]:
 o.select_set(True)
bpy.context.view_layer.objects.active=base_obj
bpy.ops.object.join()
m=base_obj.data
m.update()
assert len(m.color_attributes)==1
c=m.color_attributes['Stone']
for poly in m.polygons:
 for i in poly.loop_indices:
  if c.data[i].color[0]<.14:c.data[i].color=(.64,.64,.64,1)
for j in range(2):
 uv=m.uv_layers[j]
 for loop in m.loops:
  if uv.data[loop.index].uv.length<1e-7:
   v=m.vertices[loop.vertex_index].co
   uv.data[loop.index].uv=(.5+.36*v.x,.1+.39*v.z)
p=np.array([v.co for v in m.vertices])*[100,-100,100]
bounds=dict(min=p.min(0).tolist(),max=p.max(0).tolist())
print('bounds',bounds,len(m.vertices),len(m.polygons))
if 'export' in sys.argv:
 for i,ucx in enumerate(ref['ucx']):
  o=imported('UCX_GPTFortune_%02d'%i,ucx)
  o.select_set(True)
  o.hide_render=True
 bpy.ops.export_scene.fbx(filepath=str(root/'GPTFortune.fbx'),use_selection=True,object_types={'MESH'},axis_forward='-Z',axis_up='Y',bake_anim=False,colors_type='LINEAR',use_triangles=True)
 (root/'bounds.json').write_text(json.dumps(bounds,indent=2))
if 'study' in sys.argv:
 preview({'detail':(0,-2,.04),'angle':(1,-1.6,.2)},(0,-.13,1.67),.82,(800,800),4)
if 'preview' in sys.argv:
 preview({'front':(0,-2,.07),'side':(2,-.1,.06),'back':(.37,2,.1)},(0,0,1.03),2.2,(900,1000))
