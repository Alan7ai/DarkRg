"""Update the Zen bulk map for NativeSword01's resized inline LOD payload."""
import json
import runpy
import shutil
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BRANCH = ROOT / 'research/deepseek-model-branch'
SOURCE = BRANCH / 'ArmFitFootmanOverlay-NativeSword01'
OUTPUT = BRANCH / 'ArmFitFootmanOverlay-NativeSword02'
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'


def repair(data, baseline, decode, sha):
    assert sha(data) == 'afb861d96821c5c56c526e2662887f25de63947325599ff5ca838f922039aecb'
    assert sha(baseline) == '3cd269e141eb1e823dee44d81b81bdb52fde5e781b93a95af94e7da056a94dff'

    def layout(package, index_count, vertex_count):
        header = struct.unpack_from('<I', package, 4)[0]
        hashes = struct.unpack_from('<I', package, 24)[0]
        _, _, name_end = decode(package, 300)
        padding = struct.unpack_from('<Q', package, name_end)[0]
        bulk = name_end + 8 + padding
        assert bulk % 8 == 0 and hashes == bulk + 8 + 2 * 32
        assert struct.unpack_from('<Q', package, bulk)[0] == 64
        stream = package.index(struct.pack('<2sBII', b'\x05\0', 2, 2, index_count), header)
        size, bulk_index = struct.unpack_from('<II', package, stream - 8)
        assert bulk_index == 0
        availability = stream + size
        assert package[availability] == 2
        assert struct.unpack_from('<II', package, availability + 21) == (12, vertex_count)
        assert struct.unpack_from('<i', package, availability + 0x63)[0] == 1
        return bulk + 8, stream - header, size, availability + 0x67 - header, availability

    entry, offset, size, empty_offset, availability = layout(data, 278016, 63927)
    old_entry, old_offset, old_size, old_empty_offset, _ = layout(baseline, 277032, 63647)
    assert data[entry:entry + 64] == baseline[old_entry:old_entry + 64]
    assert struct.unpack_from('<qqqIB3s', data, entry) == (old_offset, -1, old_size, 0x48, 0, bytes(3))
    assert struct.unpack_from('<qqqIB3s', data, entry + 32) == (old_empty_offset, -1, 0, 0, 0, bytes(3))
    wrong_availability = availability - (size - old_size)
    assert data[wrong_availability:wrong_availability + 5] == b'\xff' * 5
    assert (offset, size, empty_offset) == (0x31F0, 0x2B9A71, 0x2BCCC8)

    result = bytearray(data)
    struct.pack_into('<q', result, entry, offset)
    struct.pack_into('<q', result, entry + 16, size)
    struct.pack_into('<q', result, entry + 32, empty_offset)
    permitted = {entry + field + byte for field in (0, 16, 32) for byte in range(8)}
    assert all(a == b or i in permitted for i, (a, b) in enumerate(zip(data, result, strict=True)))
    assert layout(result, 278016, 63927) == (entry, offset, size, empty_offset, availability)
    report = {
        'bulkMapEntryOffset': entry,
        'oldInlineBulk': {'offset': old_offset, 'size': old_size},
        'newInlineBulk': {'offset': offset, 'size': size},
        'oldEmptyBulkOffset': old_empty_offset,
        'newEmptyBulkOffset': empty_offset,
        'oldPrematureAvailabilityFileOffset': wrong_availability,
        'newAvailabilityFileOffset': availability,
        'unchangedExportPayload': True,
    }
    return bytes(result), report


def main():
    sword = runpy.run_path(str(ROOT / 'tools/restore-armfit-native-sword-01.py'))
    decode = runpy.run_path(str(ROOT / 'tools/build-stables-sky-3635.py'))['decode']
    mesh, stem, sha = sword['MESH'], sword['STEM'], sword['sha']
    source = SOURCE / 'readback'
    old = (source / 'chunks' / mesh).read_bytes()
    baseline = (sword['SOURCE'] / 'readback/chunks' / mesh).read_bytes()
    fixed, report = repair(old, baseline, decode, sha)
    OUTPUT.mkdir()
    raw, readback = OUTPUT / 'raw', OUTPUT / 'readback'
    shutil.copytree(source, raw)
    (raw / 'chunks' / mesh).write_bytes(fixed)
    toc = OUTPUT / (stem + '.utoc')
    with (OUTPUT / 'build.log').open('w', encoding='utf-8') as log:
        for args in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, readback)):
            subprocess.run([RETOC, *args], check=True, stdout=log, stderr=subprocess.STDOUT)
    chunks = {p.name for p in (source / 'chunks').iterdir()}
    assert chunks == {p.name for p in (readback / 'chunks').iterdir()}
    for name in chunks:
        expected = fixed if name == mesh else (source / 'chunks' / name).read_bytes()
        assert (readback / 'chunks' / name).read_bytes() == expected, name
    assert json.loads((source / 'manifest.json').read_text()) == json.loads((readback / 'manifest.json').read_text())
    shutil.copyfile(SOURCE / (stem + '.pak'), OUTPUT / (stem + '.pak'))
    hashes = [{'File': p.name, 'Hash': sha(p.read_bytes()).upper()} for p in sorted(OUTPUT.glob(stem + '.*'))]
    (OUTPUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2) + '\n')
    report.update(meshSHA256=sha(fixed), previousMeshSHA256=sha(old), unchangedChunks=len(chunks) - 1, deployed=False)
    (OUTPUT / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
