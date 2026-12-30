import bpy, bmesh, numpy as np
o=bpy.data.objects['GPT_Body_Hair_Costume']
bm=bmesh.new()
bm.from_mesh(o.data)
components=[]
for v in bm.verts:
 if v.tag: continue
 v.tag=True
 q=[v]
 for w in q:
  for e in w.link_edges:
   z=e.other_vert(w)
   if not z.tag:
    z.tag=True
    q.append(z)
 components.append([w.index for w in q])
a=np.array([v.co for v in o.data.vertices])
for i,part in enumerate(sorted(components,key=len,reverse=True)):
 if len(part)<35: break
 p=a[part]
 print(i,len(p), np.round(p.min(axis=0),3), np.round(p.max(axis=0),3))
print('parts',len(components), [t.name for t in o.data.uv_layers])
np.save('body.npy',a)
parts=np.zeros(len(a),dtype=int)
for i,part in enumerate(sorted(components,key=len,reverse=True)): parts[part]=i
np.save('parts.npy',parts)
edges=np.asarray([e.vertices[:] for e in o.data.edges])
np.save('edges.npy',edges)
for i in range(5):
 print('part',i)
 for z in np.arange(.3,-.05,-.02):
  p=a[(parts==i)&(a[:,0]>.065)&(abs(a[:,1]+.013)>.1)&(abs(a[:,2]-z)<.011)]
  if len(p): print(i,round(z,3),len(p),np.round(p.min(axis=0)[:2],3),np.round(p.max(axis=0)[:2],3))
