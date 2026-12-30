"""Append the exact 3690 ground navigation pool correction to 3689."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/ruins-5x5-client-3689/DungeonCrawler.exe'
OUTPUT = ROOT / 'runtime/ruins-5x5-client-3690'
SOURCE = ROOT / 'tools/ruins-5x5-navigation-capacity.cpp'
PARENT_SHA = 'bb324761862a379b790144c4eba47f2f1320ef63ef2e7e96872e9c294ad5e33f'
CALL = (0x5976DDB, 'e860e6ffff', 'DndFixedNavTileBudget')


def load(name, script):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / script)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    sys.dont_write_bytecode = True
    previous = load('compile3687', 'ruins-3x3-build.py')
    pe = load('pe3687', 'ruins-3x3-verify.py')
    capacity = load('capacity3689', 'ruins-5x5-monster-capacity-build.py')
    parent = PARENT.read_bytes()
    assert sha(parent) == PARENT_SHA
    _, sections = pe.pe(parent)
    data_size, data_va, data_raw_size, _, data_flags = sections[b'.dnin']
    assert data_flags & 0x80000000 and not data_flags & 0x20000000
    assert data_va + data_raw_size <= 0x14570000 < 0x14570030 <= data_va + data_size
    assert not capacity.find_operands(parent, sections, 0x14570000, 0x14570030)
    OUTPUT.mkdir()
    previous.SOURCE = SOURCE
    obj = previous.compile_object(OUTPUT)

    linker = load('link3686', 'build-ruins-sky-hr-client-3686.py')
    linker.CALLS = (CALL,)
    image = bytearray(parent)
    manifest = linker.link(image, obj)
    cursor = 0
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and parent[cursor:start] == image[cursor:start]
        cursor = end
    assert cursor == len(image)

    for site, expected in ((0x5980058, 'e8e353ffff'), (0x598025E, 'e8dd51ffff')):
        at = pe.file_offset(sections, site, 5)
        assert parent[at:at+5] == image[at:at+5] == bytes.fromhex(expected)
    candidate = OUTPUT / 'DungeonCrawler.exe'
    candidate.write_bytes(image)
    linker.check_mapping(PARENT)
    linker.check_mapping(candidate)
    manifest.update(
        parentSHA256=PARENT_SHA, candidateSHA256=sha(image), sourceSHA256=sha(SOURCE.read_bytes()),
        nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed for parent and candidate',
        records={'navReceipt': '0x14570000', 'size': 48, 'world': 0, 'recast': 8,
                 'matchingCalls': 0x10, 'appliedCalls': 0x14, 'status': 0x18,
                 'nativeTiles': 0x1c, 'requestedTiles': 0x20, 'maxPolys': 0x24,
                 'boundCount': 0x28, 'hardLimit': 0x2c},
        nativePublishedPool={'readPath': 'Recast+0x750 -> FPImplRecastNavMesh+0x8 -> dtNavMesh+0x88',
                             'readType': 'int32', 'mustVerifySameLiveRecastAndWorld': True},
        engineFailureLog='FRecastNavMeshGenerator::AddGeneratedTileLayer / tile limit reached',
        untouchedSerializers=['0x5980058', '0x598025e'],
        gameLaunched=False, runtimeValidated=False,
        rollback='Select exact 3689 EXE with the same 5x5 layout and overlays.',
    )
    (OUTPUT / 'patch.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(candidate, manifest['candidateSHA256'], manifest['codeSHA256'])


if __name__ == '__main__':
    main()
