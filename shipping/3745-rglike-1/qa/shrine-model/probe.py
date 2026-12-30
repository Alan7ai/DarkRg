import bpy
s=bpy.context.scene
for o in s.objects:
 print(o.type,o.name,o.hide_get(),o.hide_viewport,o.hide_render, tuple(round(x,3) for x in o.dimensions))
 if o.type=='MESH':
  print('MESH DATA',len(o.data.polygons), [m.name for m in o.data.materials if m],[(m.type,m.show_viewport) for m in o.modifiers])
  if o.data.shape_keys: print('KEYS',[(k.name,k.value) for k in o.data.shape_keys.key_blocks])
 if o.type=='ARMATURE':
  print('MATRIX',o.matrix_world)
  for b in o.pose.bones:
   print('BONE', b.name,b.parent.name if b.parent else '-', *(tuple(round(x,3) for x in o.matrix_world@v) for v in [b.head,b.tail]))
