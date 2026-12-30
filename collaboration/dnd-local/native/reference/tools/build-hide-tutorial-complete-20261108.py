"""Pack the original completion widget with only its root opacity overridden."""
import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runtime/tutorial-complete-hidden-20261108'
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
BASELINE = ROOT / 'research/evidence/WB_TutorialComplete-zen-header-study-20261028.bin'
TEMPLATE = ROOT / 'runtime/refectory-portal-container-2981'
STEM = 'pakchunk3671-Windows_1_P'
PACKAGE_PATH = '../../../DungeonCrawler/Content/DungeonCrawler/Tutorial/UI/WB_TutorialComplete.uasset'
PACKAGE_ID = 8608868464312549321
CONTAINER_ID = 11259173743118727840
DEPENDENCIES = (
    651029439191618858, 737963752851597997, 3492023567412337288, 4358490165737074486,
    6815448950479680707, 7813391312076500790, 9192426494112187948, 9955839478149092743,
    10464151453817681410, 10996214465168165720, 13018914779179490897,
)
SOURCE_SHA = '3372137d69c6b15ebf1431f9035add4e4ec03f15e4e79fd4ec1d4f57f8334965'
ROOT_BODY = bytes.fromhex('00 03 02 00 00 00 03 00 00 00 04 00 00 00 00 00 00 00')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def edit_package(source):
    require(digest(source) == SOURCE_SHA, 'Unexpected native completion widget package')
    header_size = struct.unpack_from('<I', source, 4)[0]
    export_map, export_map_end = struct.unpack_from('<II', source, 32)
    row_size = 72
    count = (export_map_end - export_map) // row_size
    require((header_size, export_map, export_map_end, count) == (7916, 1048, 4720, 51), 'Unexpected Zen layout')
    # No bulk data in this widget. Preserve the complete package header except the adjusted export spans.
    require(source[528:536] == bytes(8), 'Unexpected bulk data map')
    root_row = export_map + row_size
    tree_row = export_map + 50 * row_size
    root_offset, root_size = struct.unpack_from('<QQ', source, root_row)
    tree_offset, tree_size = struct.unpack_from('<QQ', source, tree_row)
    require((root_offset, root_size) == (6, len(ROOT_BODY)), 'Unexpected CanvasPanel span')
    require(struct.unpack_from('<IIQ', source, root_row + 16) == (5, 1, 50), 'Unexpected CanvasPanel identity')
    require(source[header_size + tree_offset:header_size + tree_offset + tree_size] == bytes.fromhex('00 03 02 00 00 00 00 00 00 00'),
            'WidgetTree must still point at export 1')
    start = header_size + root_offset
    require(source[start:start + root_size] == ROOT_BODY, 'Unexpected root property stream')

    # Slots (index 0) retain both existing references. A second fragment skips
    # indices 1..20 to serialize the inherited UWidget.RenderOpacity (index 21).
    candidate_body = bytes.fromhex('00 02 14 03') + ROOT_BODY[2:14] + struct.pack('<f', 0.0) + ROOT_BODY[14:]
    delta = len(candidate_body) - root_size
    candidate = bytearray(source[:start] + candidate_body + source[start + root_size:])
    struct.pack_into('<Q', candidate, root_row + 8, len(candidate_body))
    changes = [{'offset': root_row + 8, 'before': source[root_row + 8:root_row + 16].hex(),
                'after': candidate[root_row + 8:root_row + 16].hex()}]
    next_offset = root_offset + root_size
    for index in range(2, count):
        row = export_map + index * row_size
        offset, size = struct.unpack_from('<QQ', source, row)
        require(offset == next_offset, 'Unexpected noncontiguous export data')
        next_offset += size
        struct.pack_into('<Q', candidate, row, offset + delta)
        changes.append({'offset': row, 'before': source[row:row + 8].hex(), 'after': candidate[row:row + 8].hex()})
    require(source[header_size + next_offset:] == bytes.fromhex('c1 83 2a 9e'), 'Unexpected package footer')
    require(candidate[start + len(candidate_body):] == source[start + root_size:], 'Other export data changed')
    changes.append({'offset': start, 'before': ROOT_BODY.hex(), 'after': candidate_body.hex()})

    restored = bytearray(candidate)
    for change in reversed(changes):
        offset = change['offset']
        before = bytes.fromhex(change['before'])
        after = bytes.fromhex(change['after'])
        require(restored[offset:offset + len(after)] == after, 'Reversal offset mismatch')
        restored[offset:offset + len(after)] = before
    require(restored == source, 'Package reversal did not reproduce original bytes')
    return bytes(candidate), changes


def run(*args):
    return subprocess.check_output([RETOC, *args], stderr=subprocess.STDOUT, text=True)


def read_chunk(toc, chunk):
    return subprocess.check_output([RETOC, 'get', toc, chunk])


def main():
    OUT.mkdir()
    raw = OUT / 'raw'
    chunks = raw / 'chunks'
    chunks.mkdir(parents=True)
    package_chunk = struct.pack('<Q', PACKAGE_ID).hex() + '00000001'
    store_chunk = struct.pack('<Q', CONTAINER_ID).hex() + '00000006'
    original = OUT / 'WB_TutorialComplete.original.uasset'
    source = BASELINE.read_bytes()
    candidate, changes = edit_package(source)
    original.write_bytes(source)
    (chunks / package_chunk).write_bytes(candidate)

    deps = struct.pack(f'<{len(DEPENDENCIES)}Q', *DEPENDENCIES)
    entries = struct.pack('<4I', len(DEPENDENCIES), 16, 0, 0) + deps
    header = struct.pack('<IIQIQI', 0x496F436E, 5, CONTAINER_ID, 1, PACKAGE_ID, len(entries)) + entries
    tail = bytearray((TEMPLATE / 'raw/chunks/57031a5ffe8df72c00000006').read_bytes()[-40:])
    require(struct.unpack_from('<Q', tail, 28)[0] == 4, 'Unexpected soft-reference tail template')
    struct.pack_into('<Q', tail, 20, len(header) + 36)
    (chunks / store_chunk).write_bytes(header + tail)
    manifest = {'chunk_paths': {package_chunk: PACKAGE_PATH}, 'version': 'ReplaceIoChunkHashWithIoHash', 'mount_point': '../../../'}
    (raw / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')

    toc = OUT / f'{STEM}.utoc'
    shutil.copyfile(TEMPLATE / 'pakchunk2893-Windows_0_P.pak', OUT / f'{STEM}.pak')
    logs = run('pack-raw', raw, toc) + run('verify', toc) + run('info', toc)
    require(f'container_id: FIoContainerId({CONTAINER_ID:x})' in logs and 'packages: 1' in logs,
            'Unexpected overlay container or package count')
    readback = OUT / 'WB_TutorialComplete.readback.uasset'
    packed_bytes = read_chunk(toc, package_chunk)
    require(packed_bytes == candidate, 'Packed widget does not match the candidate')
    readback.write_bytes(packed_bytes)
    (OUT / 'pack-verification.log').write_text(logs, encoding='utf-8')
    files = [{'File': f'{STEM}.{ext}', 'Hash': digest((OUT / f'{STEM}.{ext}').read_bytes()).upper()}
             for ext in ('ucas', 'pak', 'utoc')]
    (OUT / 'checkpoint-hashes.json').write_text(json.dumps(files, indent=2) + '\n', encoding='utf-8')
    result = {
        'originalSHA256': SOURCE_SHA, 'candidateSHA256': digest(candidate), 'packageId': PACKAGE_ID,
        'rootExport': 1, 'rootProperty': 'UWidget.RenderOpacity', 'serializedIndex': 21, 'opacity': 0.0,
        'changes': changes, 'rollback': 'Omit -HideTutorialComplete. Offline, reverse changes and verify originalSHA256.',
    }
    (OUT / 'patch.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(OUT, result['candidateSHA256'])


if __name__ == '__main__':
    main()
