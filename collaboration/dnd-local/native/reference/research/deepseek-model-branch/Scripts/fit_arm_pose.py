import json, math, runpy, struct
from pathlib import Path

branch = Path(__file__).resolve().parents[1]
root = branch.parents[1]
fit = runpy.run_path(str(root / 'tools/fit-deepseek-footman-glb.py'))
source, source_data = fit['read'](root / 'research/deepseek-chan-vrm/DeepSeek-chan.vrm')
model, data = fit['read'](root / 'runtime/deepseek-footman-intermediate/native-rig-bound.glb')
old = list(map(fit['turn'], fit['origins'](source, source_data)))
new = list(fit['origins'](model, data))
joints = source['skins'][0]['joints']
joint_indices = {node: i for i, node in enumerate(joints)}
parents = {child: i for i, node in enumerate(source['nodes']) for child in node.get('children', [])}
mapping = json.loads((root / 'research/evidence/deepseek-footman-humanoid-map.json').read_text())
joint_map = json.loads((root / 'runtime/deepseek-footman-intermediate/weights.json').read_text())['jointMap']
hip = next(i for i, node in enumerate(joints) if source['nodes'][node].get('name') == 'hips')
def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))

def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

def direction(a,b):
    v=sub(b,a)
    return tuple(x/math.hypot(*v) for x in v)

def rotate(v,q):
    axis,w=q
    t=tuple(2*x for x in cross(axis,v))
    return tuple(a+w*b+c for a,b,c in zip(v,t,cross(axis,t)))

by_name={source['nodes'][node].get('name'):i for i,node in enumerate(joints)}
rotations={}
for side in ('L','R'):
    for bone,child in [('upper_arm','lower_arm'),('lower_arm','hand'),('hand','middle_proximal')]:
        a,c=(by_name[f'{name}.{side}'] for name in (bone,child))
        u=direction(old[a],old[c])
        v=direction(new[joint_map[a]],new[joint_map[c]])
        axis=cross(u,v)
        w=1+sum(x*y for x,y in zip(u,v))
        length=math.hypot(*axis,w)
        rotations[a]=(tuple(x/length for x in axis),w/length)
        assert math.dist(rotate(u,rotations[a]),v)<1e-5
    hand=by_name[f'hand.{side}']
    for node in joints:
        parent=parents.get(node)
        while parent is not None:
            if parent==joints[hand]:
                index=joint_indices[node]
                if source['nodes'][node].get('name') in mapping:
                    rotations[index]=rotations[hand]
                break
            parent=parents.get(parent)

transforms=[]
for i,node in enumerate(joints):
    while node is not None and source['nodes'][node].get('name') not in mapping:
        node=parents.get(node)
    anchor=joint_indices[node] if node is not None else hip
    assert joint_map[anchor]==joint_map[i]
    transforms.append((old[anchor],new[joint_map[i]],rotations.get(anchor,((0,0,0),1))))

def transform(point,index):
    origin,target,rotation=transforms[index]
    return tuple(a+b for a,b in zip(target,rotate(sub(point,origin),rotation)))

primitives = []
seen = set()
normals = set()
for source_mesh, mesh in zip(source['meshes'], model['meshes'], strict=True):
    for original, primitive in zip(source_mesh['primitives'], mesh['primitives'], strict=True):
        a = original['attributes']
        t = primitive['attributes']
        index = t['POSITION']
        if index not in seen:
            points = []
            for p,j,w in zip(fit['stream'](model,index,'<3f'),fit['stream'](source,a['JOINTS_0'],'<4B'),fit['stream'](source,a['WEIGHTS_0'],'<4f'),strict=True):
                point = fit['turn'](struct.unpack_from('<3f',data,p))
                ids = struct.unpack_from('<4B',source_data,j)
                weights = struct.unpack_from('<4f',source_data,w)
                total = sum(weights)
                contributions = [(transform(point,i),f) for i,f in zip(ids,weights) if f]
                fitted = tuple(sum(v[k]*f for v,f in contributions)/total for k in range(3))
                struct.pack_into('<3f',data,p,*fitted)
                points.append(struct.unpack_from('<3f',data,p))
            for key, op in [('min',min),('max',max)]:
                model['accessors'][index][key] = [op(v[k] for v in points) for k in range(3)]
            seen.add(index)
        normals.add(t['NORMAL'])
        for key in ('COLOR_0','COLOR_1'):
            t.pop(key,None)
        primitive.pop('targets',None)
        primitives.append(primitive)
for index in normals:
    for offset in fit['stream'](model,index,'<3f'):
        struct.pack_into('<3f',data,offset,*fit['turn'](struct.unpack_from('<3f',data,offset)))
mesh_nodes = {i for i,n in enumerate(model['nodes']) if 'mesh' in n}
for i in mesh_nodes:
    node=model['nodes'][i]
    assert not set(node) & {'matrix','translation','rotation','scale','weights','children'}
    node.pop('mesh')
    node.pop('skin')
model['meshes'] = [{'name':'SK_DeepSeekFootmanArmFit','primitives':primitives}]
model['nodes'].append({'name':'SK_DeepSeekFootmanArmFit','mesh':0,'skin':0})
for scene in model['scenes']:
    scene['nodes']=[i for i in scene['nodes'] if i not in mesh_nodes]+[len(model['nodes'])-1]
encoded=json.dumps(model,separators=(',',':')).encode()
encoded+=b' '*(-len(encoded)%4)
result=struct.pack('<4s4I',b'glTF',2,28+len(encoded)+len(data),len(encoded),0x4e4f534a)
(branch/'Input/DeepSeekFootmanArmFit.glb').write_bytes(result+encoded+struct.pack('<II',len(data),0x004e4942)+data)
print(f'{len(joints)} joint anchors checked, {len(primitives)} primitives exported')
