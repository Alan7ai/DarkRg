"""Build the opt-in native map adapter on the pinned, entered 3693 baseline."""
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

PARENT = ROOT / 'runtime/ruins-5x5-client-3693/DungeonCrawler.exe'
PARENT_SHA = '754328d123b1edd7829f75e54ad0a1854e8b04f87725263fdbc1c723c14f47fe'
OUTPUT = ROOT / 'runtime/map-ui-3701-ready'
SOURCE = ROOT / 'tools/map-ui-3701.cpp'
CALLS = (
    (0x6B559B4, 'e82725b3ff', 'DndFixedMapInitialSource'),
    (0x6B4A365, 'e876dbb3ff', 'DndFixedMapRetrySource'),
    (0x6B55ABA, 'e881989dff', 'DndFixedMapWaitForLayout'),
    (0x6B4AAD0, 'e86b489eff', 'DndFixedMapUseRandomLayout'),
    (0x6B4AB0E, 'e89d3962ff', 'DndFixedMapCopyInit'),
    (0x6B4A250, 'e85b4262ff', 'DndFixedMapCopyUpdated'),
)
TESTS = (0x6B559BC, 0x6B4A36A)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def offset(image, rva, size):
    pe = struct.unpack_from('<I', image, 60)[0]
    table = pe + 24 + struct.unpack_from('<H', image, pe + 20)[0]
    for index in range(struct.unpack_from('<H', image, pe + 6)[0]):
        _, _, va, raw_size, raw = struct.unpack_from('<8s4I', image, table + 40 * index)
        if va <= rva and rva + size <= va + raw_size:
            return raw + rva - va
    raise ValueError(f'Unmapped file-backed range {rva:#x}+{size}')


def main():
    from importlib import import_module

    parent = PARENT.read_bytes()
    if digest(parent) != PARENT_SHA:
        raise ValueError('Unexpected 3693 parent')
    compiler = import_module('ruins-3x3-build')
    linker = import_module('build-ruins-sky-hr-client-3686')
    OUTPUT.mkdir(exist_ok=True)
    candidate = OUTPUT / 'DungeonCrawler.exe'
    if candidate.exists(): raise FileExistsError(candidate)
    compiler.SOURCE = SOURCE
    obj = compiler.compile_object(OUTPUT)
    linker.CALLS = CALLS
    reserve = import_module('ruins-2x2-build-3694').reserve_unwind_file_space
    prepared, unwind_growth = reserve(parent)
    image = bytearray(prepared)
    report = linker.link(image, obj)
    before = bytes.fromhex('4883784000')
    after = bytes.fromhex('84c00f1f00')
    for rva in TESTS:
        at = offset(parent, rva, len(before))
        assert parent[at:at + 5] == before and image[at:at + 5] == before
        assert parent[at + 5:at + 7] in (bytes.fromhex('0f85'), bytes.fromhex('745d'),
                                            bytes.fromhex('740d'))
        image[at:at + 5] = after
        report['patches'].append({
            'rva': hex(rva), 'fileOffset': at, 'before': before.hex(), 'after': after.hex(),
        })
        report['changedFileRanges'].append((at, at + 5))
    for call in report['patches']:
        at = call['fileOffset']
        before = bytes.fromhex(call['before'])
        after = bytes.fromhex(call['after'])
        assert parent[at:at + len(before)] == before and image[at:at + len(after)] == after
        if 'entryRva' in call:
            assert int(call['rva'], 16) + 5 + struct.unpack_from('<i', after, 1)[0] == int(call['entryRva'], 16)
    cursor = 0
    report['changedFileRanges'].sort()
    for start, end in report['changedFileRanges']:
        assert cursor <= start and prepared[cursor:start] == image[cursor:start]
        cursor = end
    assert cursor == len(image)
    candidate.write_bytes(image)
    linker.check_mapping(PARENT)
    linker.check_mapping(candidate)
    assert digest(candidate.read_bytes()) == digest(image)
    report.update(
        revision=3701, scope='native mini/full map branch predicates and widget-private slot copy',
        parent=str(PARENT.relative_to(ROOT)), parentSHA256=PARENT_SHA,
        candidateSHA256=digest(image), sourceSHA256=digest(SOURCE.read_bytes()),
        originalLayoutSlotSource='current GS + 0xBB8; validated row-major view then native copy to GameMiniMapWidget + 0x408',
        originalLayoutSizeSource='current GS + 0x984; native copy to widget + 0x3FC',
        nativeMapTextureSoftPathLoad='0x1894EF0, missing loaded art only, native widget init only',
        originalReadyAndUpdateCallbacks=['GS + 0x998', 'GS + 0xB88'],
        unwindFileBackingGrowth=unwind_growth, gameLaunched=False, runtimeValidated=False,
        rollback='Select the pinned original 3693 EXE with the same existing overlays.',
    )
    (OUTPUT / 'patch.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('parentSHA256', 'candidateSHA256', 'codeSHA256')}))


if __name__ == '__main__':
    main()




