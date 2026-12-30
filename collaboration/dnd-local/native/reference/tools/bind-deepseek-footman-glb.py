"""Attach inverse bind matrices to the native-rig staging mesh."""
import json
import math
import struct
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'runtime/deepseek-footman-intermediate'


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def local(node):
    x, y, z, w = node['rotation']
    norm = math.sqrt(x*x+y*y+z*z+w*w)
    x,y,z,w = (v/norm for v in (x,y,z,w))
    r = ((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
         (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
         (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)))
    return [[r[i][j]*node['scale'][j] for j in range(3)]+[node['translation'][i]]
            for i in range(3)]+[[0,0,0,1]]


def inverse(matrix):
    work = [row[:] + [float(i==j) for j in range(4)] for i,row in enumerate(matrix)]
    for column in range(4):
        pivot = max(range(column,4), key=lambda row: abs(work[row][column]))
        work[column],work[pivot] = work[pivot],work[column]
        scale = work[column][column]
        assert abs(scale)>1e-10
        work[column] = [value/scale for value in work[column]]
        for row in range(4):
            if row != column:
                factor = work[row][column]
                work[row] = [a-factor*b for a,b in zip(work[row],work[column])]
    return [row[4:] for row in work]


def build():
    raw = (OUT/'native-rig-staging.glb').read_bytes()
    size = struct.unpack_from('<I',raw,12)[0]
    model = json.loads(raw[20:20+size])
    payload = bytearray(raw[28+size:])
    skin, = model['skins']
    nodes = model['nodes']
    joints = skin['joints']
    parents = {c:i for i in joints for c in nodes[i].get('children',[])}
    globals_, binds = {}, []
    max_error = 0.0
    for i in joints:
        matrix = local(nodes[i])
        if i in parents:
            matrix = mul(globals_[parents[i]],matrix)
        globals_[i] = matrix
        inv = inverse(matrix)
        data = struct.pack('<16f',*(inv[row][column] for column in range(4) for row in range(4)))
        decoded = struct.unpack('<16f',data)
        check = mul(matrix,[[decoded[4*j+i] for j in range(4)] for i in range(4)])
        max_error=max(max_error, max(abs(check[i][j]-(i==j)) for i in range(4) for j in range(4)))
        binds.append(data)
    assert max_error < 1e-5
    view = len(model['bufferViews'])
    model['bufferViews'].append(dict(buffer=0,byteOffset=len(payload),byteLength=64*len(joints)))
    payload.extend(b''.join(binds))
    skin['inverseBindMatrices'] = len(model['accessors'])
    model['accessors'].append(dict(bufferView=view,componentType=5126,count=len(joints),type='MAT4'))
    # Remove the original armature from scene roots. The new skin owns every active joint.
    old_roots={i for i,node in enumerate(nodes) if 'mesh' not in node and i not in joints}
    for scene in model['scenes']:
        scene['nodes']=[i for i in scene['nodes'] if i not in old_roots]
    model['buffers'][0]['byteLength']=len(payload)
    encoded=json.dumps(model,separators=(',',':')).encode()
    encoded+=b' '*(-len(encoded)%4)
    result=struct.pack('<4s4I',b'glTF',2,28+len(encoded)+len(payload),len(encoded),0x4e4f534a)
    result+=encoded+struct.pack('<II',len(payload),0x004e4942)+payload
    (OUT/'native-rig-bound.glb').write_bytes(result)
    print(f'{len(joints)} inverse binds, max float32 rest residual {max_error:.3g}')


if __name__=='__main__':
    build()
