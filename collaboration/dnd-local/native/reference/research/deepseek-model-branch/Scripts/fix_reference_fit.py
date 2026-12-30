import json, runpy, struct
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
deltas = []
for i, node in enumerate(joints):
    while node is not None and source['nodes'][node].get('name') not in mapping:
        node = parents.get(node)
    anchor = joint_indices[node] if node is not None else hip
    assert joint_map[anchor] == joint_map[i]
    deltas.append(tuple(b-a for a,b in zip(old[anchor], new[joint_map[i]])))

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
                fitted = tuple(point[k]+sum(deltas[i][k]*f for i,f in zip(ids,weights) if f)/total for k in range(3))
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
model['meshes'] = [{'name':'SK_DeepSeekFootmanFixed','primitives':primitives}]
model['nodes'].append({'name':'SK_DeepSeekFootmanFixed','mesh':0,'skin':0})
for scene in model['scenes']:
    scene['nodes']=[i for i in scene['nodes'] if i not in mesh_nodes]+[len(model['nodes'])-1]
encoded=json.dumps(model,separators=(',',':')).encode()
encoded+=b' '*(-len(encoded)%4)
result=struct.pack('<4s4I',b'glTF',2,28+len(encoded)+len(data),len(encoded),0x4e4f534a)
(branch/'Input/DeepSeekFootmanFixed.glb').write_bytes(result+encoded+struct.pack('<II',len(data),0x004e4942)+data)
print(f'{len(joints)} joint anchors checked, {len(primitives)} primitives exported')
