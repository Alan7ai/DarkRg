import bpy
from mathutils import Vector
from pathlib import Path
def preview(views,center,span,pixels,samples=3):
 s=bpy.context.scene
 for o in s.objects:
  if o.type=='LIGHT':o.hide_render=True
 s.world=bpy.data.worlds.new('Slate')
 s.world.color=(.035,.044,.068)
 s.render.engine='CYCLES'
 s.cycles.samples=samples
 s.cycles.use_denoising=True
 s.cycles.max_bounces=3
 s.render.resolution_x,s.render.resolution_y=pixels
 s.render.resolution_percentage=100
 s.render.image_settings.file_format='PNG'
 s.render.use_compositing=False
 s.render.use_sequencer=False
 c=Vector(center)
 def place(o,pos):
  o.location=c+Vector(pos)*span
  o.rotation_euler=(c-o.location).to_track_quat('-Z','Y').to_euler()
 for pos,watts,color in [((-1,-1.1,1.6),65,(1,.884,.76)),((.94,-2,.4),38,(.8,.87,1)),((.6,.8,1),65,(.7,.78,1))]:
  bpy.ops.object.light_add(type='AREA')
  o=bpy.context.object
  place(o,pos)
  o.data.energy=watts*span**2
  o.data.size=span*.85
  o.data.color=color
 bpy.ops.object.camera_add()
 s.camera=bpy.context.object
 s.camera.data.type='ORTHO'
 s.camera.data.ortho_scale=span
 for name,pos in views.items():
  place(s.camera,pos)
  s.render.filepath=str(Path(name+'.png').resolve())
  bpy.ops.render.render(write_still=True)
if __name__=='__main__':
 for o in bpy.context.scene.objects:
  if o.type=='MESH':
   vs=[o.matrix_world@v.co for v in o.data.vertices]
   print(o.name,[(min(i),max(i)) for i in zip(*vs)],len(vs),o.matrix_world)
 print([i.name for i in bpy.data.images])
 preview({'source':(2,0,0),'profile':(0,2,0)}, (0,0,0),1.05,(620,940))
