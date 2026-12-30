import json
import struct
from pathlib import Path

root = Path(__file__).resolve().parents[1]
raw = (root / 'Input/DeepSeekFootman.glb').read_bytes()
length, kind = struct.unpack_from('<II', raw, 12)
assert kind == 0x4e4f534a
model = json.loads(raw[20:20 + length])
binary_chunk = raw[20 + length:]
mesh_nodes = [index for index, node in enumerate(model['nodes']) if 'mesh' in node]
primitives = []
for index in mesh_nodes:
    node = model['nodes'][index]
    assert node['skin'] == 0
    assert not set(node) & {'matrix', 'translation', 'rotation', 'scale', 'weights', 'children'}
    mesh = model['meshes'][node.pop('mesh')]
    node.pop('skin')
    assert not any(mesh.get('weights', []))
    for primitive in mesh['primitives']:
        primitive.pop('targets', None)
        primitives.append(primitive)
model['meshes'] = [{'name': 'SK_DeepSeekFootman', 'primitives': primitives}]
model['nodes'].append({'name': 'SK_DeepSeekFootman', 'mesh': 0, 'skin': 0})
for scene in model['scenes']:
    scene['nodes'] = [index for index in scene['nodes'] if index not in mesh_nodes]
    scene['nodes'].append(len(model['nodes']) - 1)
encoded = json.dumps(model, separators=(',', ':')).encode()
encoded += b' ' * (-len(encoded) % 4)
header = struct.pack('<4s4I', b'glTF', 2, 20 + len(encoded) + len(binary_chunk), len(encoded), kind)
(root / 'Input/DeepSeekFootmanCombined.glb').write_bytes(header + encoded + binary_chunk)
print(f'Combined {len(mesh_nodes)} parts into one skinned mesh with {len(primitives)} primitives')
