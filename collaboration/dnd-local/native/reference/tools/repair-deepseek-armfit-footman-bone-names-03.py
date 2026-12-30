"""Restore native bone FNames in the ArmFit Footman candidate's cooked local name map."""
import hashlib
import json
import re
import runpy
import shutil
import struct
import subprocess
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BRANCH = PROJECT / 'research/deepseek-model-branch'
SOURCE = BRANCH / 'ArmFitFootmanOverlay'
OUTPUT = BRANCH / 'ArmFitFootmanOverlay-BoneNames03'
STEM = 'pakchunk3649-Windows_P'
MESH = '074f2417b0d5ef0900000001'
BASELINE = '909f88adc3cd6952462cd59fd46477d357a742fa76db5a947f2ed7a3f3fadbb2'
NATIVE = PROJECT / 'research/evidence/SK_SkeletonFootman-zen-header-study-20261028.bin'
RETOC = PROJECT / 'tools/retoc-v0.1.5/retoc.exe'
NAME_OFFSET = 300
EXPECTED_RENAMES = {'Root', 'head', 'hand_l', 'hand_r', 'foot_l', 'foot_r'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def skeleton(data, offset, count, names):
    assert struct.unpack_from('<I', data, offset - 4)[0] == count
    rows = [struct.unpack_from('<iii', data, offset + 12 * index) for index in range(count)]
    assert rows[0][2] == -1
    assert all(number == 0 and 0 <= name_index < len(names) for name_index, number, _ in rows)
    assert all(0 <= parent < index for index, (_, _, parent) in enumerate(rows[1:], 1))
    return {names[index]: names[rows[parent][0]] if parent >= 0 else None for index, _, parent in rows}


def build_mesh(mesh, native, decode):
    assert sha(mesh) == BASELINE
    names, version, name_end = decode(mesh, NAME_OFFSET)
    native_names, native_version, _ = decode(native, 60)
    assert version == native_version
    native_hashes = dict(native_names)
    native_graph = skeleton(native, 3899, 73, [name for name, _ in native_names])

    graph = skeleton(mesh, 10558, 78, [name for name, _ in names])
    replacements = {}
    updated_names = []
    for name, digest in names:
        match = re.fullmatch(r'(.*)_[0-9a-f]{32}', name)
        if match and match[1] in EXPECTED_RENAMES:
            replacements[name] = match[1]
            name = match[1]
            digest = native_hashes[name]
        updated_names.append((name, digest))
    assert set(replacements.values()) == EXPECTED_RENAMES
    assert set(replacements) <= graph.keys()
    assert not set(replacements.values()) & graph.keys()

    encoded = [name.encode('ascii') for name, _ in updated_names]
    batch = struct.pack('<IIQ', len(encoded), sum(map(len, encoded)), version)
    batch += b''.join(digest for _, digest in updated_names)
    batch += b''.join(struct.pack('>H', len(name)) for name in encoded)
    batch += b''.join(encoded)
    assert len(batch) - (name_end - NAME_OFFSET) == -198
    old_padding, = struct.unpack_from('<Q', mesh, name_end)
    assert old_padding == (-name_end) % 8 == 6
    old_bulk_start = name_end + 8 + old_padding
    assert mesh[name_end + 8:old_bulk_start] == bytes(old_padding)
    new_padding = (-(NAME_OFFSET + len(batch))) % 8
    assert new_padding == 4
    new_prefix = mesh[:NAME_OFFSET] + batch + struct.pack('<Q', new_padding) + bytes(new_padding)
    delta = len(new_prefix) - old_bulk_start
    assert delta == -200
    result = bytearray(new_prefix + mesh[old_bulk_start:])

    # HeaderSize, section offsets, and the two versioned cell offsets move together.
    # CookedHeaderSize and export-relative offsets describe the original virtual archive.
    offsets = (4, 24, 28, 32, 36, 40, 44, 48, 292, 296)
    expected = (7171, 5600, 5696, 5912, 5984, 6000, 6020, 6068, 5984, 5984)
    for offset, value in zip(offsets, expected, strict=True):
        assert struct.unpack_from('<I', mesh, offset)[0] == value
        struct.pack_into('<I', result, offset, value + delta)

    assert result[old_bulk_start + delta:] == mesh[old_bulk_start:]
    assert (old_bulk_start + delta) % 8 == 0
    assert (expected[1] + delta) % 8 == 0
    assert result[expected[0] + delta:] == mesh[expected[0]:]
    read_names, _, _ = decode(result, NAME_OFFSET)
    assert read_names == updated_names
    repaired_graph = skeleton(result, 10558 + delta, 78, [name for name, _ in read_names])
    assert all(repaired_graph[name] == parent for name, parent in native_graph.items())
    return bytes(result), replacements


def main():
    decode = runpy.run_path(str(PROJECT / 'tools/build-stables-sky-3635.py'))['decode']
    source_chunks = SOURCE / 'readback'
    old_mesh = (source_chunks / 'chunks' / MESH).read_bytes()
    mesh, replacements = build_mesh(old_mesh, NATIVE.read_bytes(), decode)
    OUTPUT.mkdir()
    raw = OUTPUT / 'raw'
    shutil.copytree(source_chunks, raw)
    (raw / 'chunks' / MESH).write_bytes(mesh)
    toc = OUTPUT / (STEM + '.utoc')
    readback = OUTPUT / 'readback'
    with (OUTPUT / 'build.log').open('w', encoding='utf8') as log:
        for command in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, readback)):
            subprocess.run([RETOC, *command], check=True, stdout=log, stderr=subprocess.STDOUT)
    source_ids = {path.name for path in (source_chunks / 'chunks').iterdir()}
    assert source_ids == {path.name for path in (readback / 'chunks').iterdir()}
    for chunk in source_ids:
        data = mesh if chunk == MESH else (source_chunks / 'chunks' / chunk).read_bytes()
        assert data == (readback / 'chunks' / chunk).read_bytes(), chunk
    source_index = json.loads((source_chunks / 'manifest.json').read_text())
    readback_index = json.loads((readback / 'manifest.json').read_text())
    assert source_index == readback_index
    shutil.copyfile(SOURCE / (STEM + '.pak'), OUTPUT / (STEM + '.pak'))
    hashes = [{'File': path.name, 'Hash': sha(path.read_bytes()).upper()}
              for path in sorted(OUTPUT.glob(STEM + '.*'))]
    (OUTPUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2))
    report = {'renames': replacements, 'sourceMeshSHA256': BASELINE, 'outputMeshSHA256': sha(mesh),
              'unchangedChunks': len(source_ids) - 1, 'sharedNativeParentGraphVerified': True}
    (OUTPUT / 'verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report))


if __name__ == '__main__':
    main()
