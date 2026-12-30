"""Align ArmFit render geometry to the original Footman +Y mesh forward."""
import hashlib
import json
import math
import runpy
import shutil
import struct
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BRANCH = PROJECT / 'research/deepseek-model-branch'
SOURCE = BRANCH / 'ArmFitFootmanOverlay-NativeBind01'
OUTPUT = BRANCH / 'ArmFitFootmanOverlay-NativeFacing01'
STEM = 'pakchunk3649-Windows_P'
MESH = '074f2417b0d5ef0900000001'
VERTEX_COUNT = 63647
BOUNDS = 9854
POSITIONS = 573727
TANGENTS = 1337517


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rotate_render_buffers(old):
    assert sha(old) == 'e16c44aa9cb21ebda6adba55e14eb9eeef00bbe9d0798e5e34c9562a30a036fc'
    position_end = POSITIONS + 12 * VERTEX_COUNT
    tangent_end = TANGENTS + 8 * VERTEX_COUNT
    assert struct.unpack_from('<4I', old, POSITIONS - 16) == (12, VERTEX_COUNT, 12, VERTEX_COUNT)
    assert struct.unpack_from('<2s6I', old, position_end) == (
        b'\x05\0', 1, VERTEX_COUNT, 0, 0, 8, VERTEX_COUNT)
    assert struct.unpack_from('<2I', old, tangent_end) == (4, VERTEX_COUNT)

    new = bytearray(old)
    for offset in range(POSITIONS, position_end, 12):
        x, y, z = struct.unpack_from('<3f', old, offset)
        assert all(map(math.isfinite, (x, y, z)))
        struct.pack_into('<3f', new, offset, y, -x, z)
    # Two signed FPackedNormals per vertex, TangentX and TangentZ.
    # Preserve Z and W, including the tangent-space handedness bit.
    for offset in range(TANGENTS, tangent_end, 4):
        x, y = struct.unpack_from('<2b', old, offset)
        assert x != -128
        struct.pack_into('<2b', new, offset, y, -x)

    x, y, z, ex, ey, ez, radius = struct.unpack_from('<7d', old, BOUNDS)
    struct.pack_into('<7d', new, BOUNDS, y, -x, z, ey, ex, ez, radius)
    for data in (old, new):
        vertices = list(struct.iter_unpack('<3f', data[POSITIONS:position_end]))
        mins = [min(axis) for axis in zip(*vertices)]
        maxs = [max(axis) for axis in zip(*vertices)]
        center_extent = [(a+b)/2 for a, b in zip(mins, maxs)] + [(b-a)/2 for a, b in zip(mins, maxs)]
        assert tuple(center_extent) == struct.unpack_from('<6d', data, BOUNDS)
    assert new[:BOUNDS] == old[:BOUNDS]
    assert new[BOUNDS+56:POSITIONS] == old[BOUNDS+56:POSITIONS]
    assert new[position_end:TANGENTS] == old[position_end:TANGENTS]
    assert new[tangent_end:] == old[tangent_end:]
    return new


def preview(old):
    fit = runpy.run_path(str(PROJECT / 'tools/fit-deepseek-footman-glb.py'))
    decode = runpy.run_path(str(PROJECT / 'tools/build-stables-sky-3635.py'))['decode']
    bone_names = runpy.run_path(str(PROJECT / 'tools/repair-deepseek-armfit-footman-bone-names-03.py'))
    native = runpy.run_path(str(PROJECT / 'tools/rebind-deepseek-armfit-native-pose-01.py'))
    matrix = fit['bind']
    graph, records = native['records'](old, 300, 10358, 78, decode, bone_names['skeleton'])
    model, data = fit['read'](BRANCH / 'Input/DeepSeekFootmanArmFit.glb')

    rotated = set()
    for mesh in model['meshes']:
        for part in mesh['primitives']:
            assert not part.get('targets')
            for field in ('POSITION', 'NORMAL', 'TANGENT'):
                index = part['attributes'].get(field)
                if index is None or index in rotated:
                    continue
                rotated.add(index)
                accessor = model['accessors'][index]
                fmt = '<4f' if field == 'TANGENT' else '<3f'
                for offset in fit['stream'](model, index, fmt):
                    x, y, z = struct.unpack_from('<3f', data, offset)
                    struct.pack_into('<3f', data, offset, z, y, -x)
                if 'min' in accessor:
                    a, b = accessor['min'], accessor['max']
                    accessor['min'] = [a[2], a[1], -b[0], *a[3:]]
                    accessor['max'] = [b[2], b[1], -a[0], *b[3:]]

    skin, = model['skins']
    joints = [model['nodes'][index] for index in skin['joints']]
    by_name = {node['name']: node for node in joints}
    assert by_name.keys() == graph.keys()
    world = {}
    for name, parent in graph.items():
        node = by_name[name]
        x, y, z, w, tx, ty, tz, sx, sy, sz = struct.unpack_from('<10d', old, records[name])
        # Invert the installed Interchange glTF basis conversion.
        node.update(rotation=[-x, -z, -y, w], translation=[tx/100, tz/100, ty/100],
                    scale=[sx, sz, sy])
        local = matrix.local(node)
        world[name] = matrix.mul(world[parent], local) if parent else local
    for node, offset in zip(joints, fit['stream'](model, skin['inverseBindMatrices'], '<16f'), strict=True):
        forward = world[node['name']]
        inv = matrix.inverse(forward)
        struct.pack_into('<16f', data, offset, *(inv[i][j] for j in range(4) for i in range(4)))
        stored = struct.unpack_from('<16f', data, offset)
        product = matrix.mul(forward, [[stored[4*j+i] for j in range(4)] for i in range(4)])
        assert max(abs(product[i][j] - (i == j)) for i in range(4) for j in range(4)) < 1e-5
    encoded = json.dumps(model, separators=(',', ':')).encode()
    encoded += b' ' * (-len(encoded) % 4)
    return (struct.pack('<4s4I', b'glTF', 2, 28+len(encoded)+len(data), len(encoded), 0x4E4F534A)
            + encoded + struct.pack('<II', len(data), 0x004E4942) + data)


def main():
    original = SOURCE / 'readback'
    old = (original / 'chunks' / MESH).read_bytes()
    new = rotate_render_buffers(old)
    glb = preview(old)
    OUTPUT.mkdir()
    raw, readback = OUTPUT / 'raw', OUTPUT / 'readback'
    shutil.copytree(original, raw)
    (raw / 'chunks' / MESH).write_bytes(new)
    (OUTPUT / 'DeepSeekFootmanNativeFacing01.glb').write_bytes(glb)
    toc = OUTPUT / (STEM + '.utoc')
    retoc = PROJECT / 'tools/retoc-v0.1.5/retoc.exe'
    with (OUTPUT / 'build.log').open('w', encoding='utf8') as log:
        for command in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, readback)):
            subprocess.run([retoc, *command], check=True, stdout=log, stderr=subprocess.STDOUT)
    chunks = {p.name for p in (original / 'chunks').iterdir()}
    assert chunks == {p.name for p in (readback / 'chunks').iterdir()}
    for name in chunks:
        expected = new if name == MESH else (original / 'chunks' / name).read_bytes()
        assert (readback / 'chunks' / name).read_bytes() == expected
    assert json.loads((original / 'manifest.json').read_text()) == json.loads((readback / 'manifest.json').read_text())
    shutil.copyfile(SOURCE / (STEM + '.pak'), OUTPUT / (STEM + '.pak'))
    hashes = [{'File': p.name, 'Hash': sha(p.read_bytes()).upper()} for p in sorted(OUTPUT.glob(STEM + '.*'))]
    (OUTPUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2) + '\n')
    report = {'oldMeshSHA256': sha(old), 'newMeshSHA256': sha(new), 'previewGLBSHA256': sha(glb),
              'positionCount': VERTEX_COUNT, 'packedTangentCount': 2 * VERTEX_COUNT,
              'unchangedChunks': len(chunks)-1, 'rotation': '(x,y,z) -> (y,-x,z)'}
    (OUTPUT / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
