"""Fit source mesh positions to the native rig using weighted joint displacement."""
import importlib.util
import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runtime/deepseek-footman-intermediate'
spec = importlib.util.spec_from_file_location('bind', ROOT/'tools/bind-deepseek-footman-glb.py')
bind = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bind)


def read(path):
    data = path.read_bytes()
    size = struct.unpack_from('<I', data, 12)[0]
    return json.loads(data[20:20+size]), bytearray(data[28+size:])


def stream(model, index, fmt):
    a = model['accessors'][index]
    v = model['bufferViews'][a['bufferView']]
    assert 'sparse' not in a and v['buffer'] == 0
    step = v.get('byteStride', struct.calcsize(fmt))
    return range(v.get('byteOffset',0)+a.get('byteOffset',0),
                 v.get('byteOffset',0)+a.get('byteOffset',0)+step*a['count'], step)


def origins(model, data):
    index = model['skins'][0]['inverseBindMatrices']
    for offset in stream(model,index,'<16f'):
        v=struct.unpack_from('<16f',data,offset)
        matrix=bind.inverse([[v[4*j+i] for j in range(4)] for i in range(4)])
        yield tuple(matrix[i][3] for i in range(3))


def turn(v):
    return -v[2],v[1],v[0]


def build():
    source, src = read(ROOT/'research/deepseek-chan-vrm/DeepSeek-chan.vrm')
    model, data = read(OUT/'native-rig-bound.glb')
    old = list(map(turn,origins(source,src)))
    new = list(origins(model,data))
    joint_map = json.loads((OUT/'weights.json').read_text())['jointMap']
    displacement = [tuple(b-a for a,b in zip(old[i],new[j])) for i,j in enumerate(joint_map)]
    seen, directions = set(), set()
    vertex_count=0
    for sm, tm in zip(source['meshes'],model['meshes'],strict=True):
        for sp,tp in zip(sm['primitives'],tm['primitives'],strict=True):
            a=sp['attributes']
            position=tp['attributes']['POSITION']
            if position not in seen:
                seen.add(position)
                points=[]
                for p,j,w in zip(stream(model,position,'<3f'),stream(source,a['JOINTS_0'],'<4B'),
                                 stream(source,a['WEIGHTS_0'],'<4f'),strict=True):
                    old_position=turn(struct.unpack_from('<3f',data,p))
                    ids=struct.unpack_from('<4B',src,j)
                    weights=struct.unpack_from('<4f',src,w)
                    total=sum(weights)
                    fitted=tuple(old_position[k]+sum(displacement[i][k]*f for i,f in zip(ids,weights) if f)/total for k in range(3))
                    assert all(map(math.isfinite,fitted))
                    struct.pack_into('<3f',data,p,*fitted)
                    points.append(struct.unpack_from('<3f',data,p))
                model['accessors'][position]['min']=[min(v[k] for v in points) for k in range(3)]
                model['accessors'][position]['max']=[max(v[k] for v in points) for k in range(3)]
                vertex_count+=len(points)
            directions.update(tp['attributes'][k] for k in ('NORMAL',) if k in tp['attributes'])
            for target in tp.get('targets',[]):
                directions.update(target[k] for k in ('NORMAL','POSITION') if k in target)
    for index in directions:
        for offset in stream(model,index,'<3f'):
            struct.pack_into('<3f',data,offset,*turn(struct.unpack_from('<3f',data,offset)))
        a=model['accessors'][index]
        if 'min' in a and 'max' in a:
            low,high=a['min'],a['max']
            a['min']=[-high[2],low[1],low[0]]
            a['max']=[-low[2],high[1],high[0]]
    encoded=json.dumps(model,separators=(',',':')).encode()
    encoded+=b' '*(-len(encoded)%4)
    result=struct.pack('<4s4I',b'glTF',2,28+len(encoded)+len(data),len(encoded),0x4e4f534a)
    (OUT/'native-rig-fitted.glb').write_bytes(result+encoded+struct.pack('<II',len(data),0x004e4942)+data)
    print(f'Fitted {vertex_count} vertices; rotated {len(directions)} normal or morph streams')


if __name__=='__main__':
    build()
