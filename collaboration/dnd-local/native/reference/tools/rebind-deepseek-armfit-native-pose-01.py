"""Rebind BoneNames03 to the stock Footman mesh reference pose."""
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
SOURCE = BRANCH / 'ArmFitFootmanOverlay-BoneNames03'
OUTPUT = BRANCH / 'ArmFitFootmanOverlay-NativeBind01'
STEM = 'pakchunk3649-Windows_P'
MESH = '074f2417b0d5ef0900000001'
RETOC = PROJECT / 'tools/retoc-v0.1.5/retoc.exe'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def records(data, name_offset, bone_offset, count, decode, skeleton):
    names, _, _ = decode(data, name_offset)
    graph = skeleton(data, bone_offset, count, [name for name, _ in names])
    assert len(graph) == count
    start = bone_offset + 12 * count
    assert struct.unpack_from('<I', data, start)[0] == count
    return graph, {name: start + 4 + 80 * i for i, name in enumerate(graph)}


def bind_identity(data, graph, poses):
    matrix = runpy.run_path(str(PROJECT / 'tools/bind-deepseek-footman-glb.py'))
    world = {}
    worst = 0.0
    for name, parent in graph.items():
        values = struct.unpack_from('<10d', data, poses[name])
        assert all(map(math.isfinite, values))
        assert abs(math.hypot(*values[:4]) - 1) < 1e-5
        assert min(map(abs, values[7:])) > 1e-6
        local = matrix['local'](dict(rotation=values[:4], translation=values[4:7], scale=values[7:]))
        composed = matrix['mul'](world[parent], local) if parent else local
        world[name] = composed
        inverse = matrix['inverse'](composed)
        inverse_f32 = [struct.unpack('<4f', struct.pack('<4f', *row)) for row in inverse]
        product = matrix['mul'](composed, inverse_f32)
        worst = max(worst, *(abs(product[i][j] - (i == j)) for i in range(4) for j in range(4)))
    assert worst < 1e-4
    return worst


def main():
    decode = runpy.run_path(str(PROJECT / 'tools/build-stables-sky-3635.py'))['decode']
    skeleton = runpy.run_path(str(PROJECT / 'tools/repair-deepseek-armfit-footman-bone-names-03.py'))['skeleton']
    donor = (PROJECT / 'research/evidence/SK_SkeletonFootman-zen-header-study-20261028.bin').read_bytes()
    source_chunks = SOURCE / 'readback/chunks'
    old = (source_chunks / MESH).read_bytes()
    assert sha(donor) == 'c8cacb5a32ae97b1f7604b8b99c73b9a4deb2c5cfa47cac452f860eb9f7cf18d'
    assert sha(old) == '667c88165ff12656e181ceff096c9e6391b8b924c5f04f5210147bebaf18915d'
    stock_graph, stock_poses = records(donor, 60, 3899, 73, decode, skeleton)
    graph, poses = records(old, 300, 10358, 78, decode, skeleton)
    assert all(graph[name] == parent for name, parent in stock_graph.items())
    new = bytearray(old)
    allowed = set()
    for name, donor_offset in stock_poses.items():
        offset = poses[name]
        record = donor[donor_offset:donor_offset + 80]
        assert old[offset:offset + 80] != record
        new[offset:offset + 80] = record
        allowed.update(range(offset, offset + 80))
    assert len(new) == len(old)
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(old, new)))
    assert records(new, 300, 10358, 78, decode, skeleton) == (graph, poses)
    header_size, = struct.unpack_from('<I', old, 4)
    assert new[:header_size] == old[:header_size]
    identity_error = bind_identity(new, graph, poses)

    OUTPUT.mkdir()
    raw, readback = OUTPUT / 'raw', OUTPUT / 'readback'
    shutil.copytree(source_chunks.parent, raw)
    (raw / 'chunks' / MESH).write_bytes(new)
    toc = OUTPUT / (STEM + '.utoc')
    with (OUTPUT / 'build.log').open('w', encoding='utf8') as log:
        for command in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, readback)):
            subprocess.run([RETOC, *command], check=True, stdout=log, stderr=subprocess.STDOUT)
    chunks = {path.name for path in source_chunks.iterdir()}
    assert chunks == {path.name for path in (readback / 'chunks').iterdir()}
    for chunk in chunks:
        expected = new if chunk == MESH else (source_chunks / chunk).read_bytes()
        assert (readback / 'chunks' / chunk).read_bytes() == expected, chunk
    assert json.loads((readback / 'manifest.json').read_text()) == json.loads((raw / 'manifest.json').read_text())
    shutil.copyfile(SOURCE / (STEM + '.pak'), OUTPUT / (STEM + '.pak'))
    hashes = [{'File': path.name, 'Hash': sha(path.read_bytes()).upper()}
              for path in sorted(OUTPUT.glob(STEM + '.*'))]
    report = {'sourceMeshSHA256': sha(old), 'outputMeshSHA256': sha(new),
              'changedReferencePoseRecords': len(stock_poses), 'unchangedExtraBones': sorted(graph.keys() - stock_graph.keys()),
              'unchangedChunks': len(chunks) - 1, 'headerByteIdentical': True,
              'bindIdentityMaxResidualWithFloatInverse': identity_error}
    (OUTPUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2) + '\n')
    (OUTPUT / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
