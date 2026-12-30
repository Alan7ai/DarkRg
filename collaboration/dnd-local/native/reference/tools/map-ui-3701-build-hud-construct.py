"""Restore normal native map construction for the bound local tutorial round."""

from importlib import import_module
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
base = import_module('map-ui-3701-build')
root = base.ROOT
parent_dir = root / 'runtime/map-ui-3701-repeat-entry-trace-r1'
output = root / 'runtime/map-ui-3701-repeat-hud-construct-r2'
source = root / 'tools/map-ui-3701-hud-construct.cpp'
parent_sha = '9f7100a90a2f7d42c0311ada499498a2d4d43ed453fe75862e360231cef7ad7c'
calls = (
    (0x6B3F7D8, 'e8a3588aff', 'DndFixedMapConstructTutorial', '84c07415488b03'),
    (0x6829EC9, 'e8b2b1bbff', 'DndFixedMapActionTutorial', '84c00f8505010000'),
)


def main():
    parent_path = parent_dir / 'DungeonCrawler.exe'
    parent = parent_path.read_bytes()
    assert base.digest(parent) == parent_sha
    previous = json.loads((parent_dir / 'patch.json').read_bytes())
    for site, original, _, continuation in calls:
        size = len(bytes.fromhex(original + continuation))
        offset = base.offset(parent, site, size)
        assert parent[offset:offset+size].hex() == original + continuation
        assert site+5+struct.unpack_from('<i', parent, offset+1)[0] == 0x63E5080

    output.mkdir()
    compiler = import_module('ruins-3x3-build')
    compiler.SOURCE = source
    obj = compiler.compile_object(output)
    linker = import_module('build-ruins-sky-hr-client-3686')
    linker.CALLS = tuple(call[:3] for call in calls)
    reserve = import_module('ruins-2x2-build-3694').reserve_unwind_file_space
    prepared, growth = reserve(parent)
    image = bytearray(prepared)
    manifest = linker.link(image, obj)
    cursor = 0
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and image[cursor:start] == prepared[cursor:start]
        cursor = end
    assert cursor == len(image)
    inherited = {p['rva']: p for p in previous['inheritedMapSites']}
    inherited.update((p['rva'], p) for p in previous['patches'])
    assert len(inherited) == 16
    for patch in manifest['patches']:
        assert patch['rva'] not in inherited
        assert int(patch['rva'],16)+5+struct.unpack_from('<i',image,patch['fileOffset']+1)[0] == int(patch['entryRva'],16)
    for p in inherited.values():
        expected = bytes.fromhex(p['after'])
        at = base.offset(image, int(p['rva'],16), len(expected))
        assert image[at:at+len(expected)] == expected
    payload_fields = ('codeRva','codeBytes','codeSHA256')
    payloads = (previous['inheritedMapPayload'], {field: previous[field] for field in payload_fields})
    for p in payloads:
        at = base.offset(image, int(p['codeRva'],16), p['codeBytes'])
        assert base.digest(image[at:at+p['codeBytes']]) == p['codeSHA256']

    candidate = output / parent_path.name
    with candidate.open('xb') as file:
        file.write(image)
    linker.check_mapping(candidate)
    assert candidate.read_bytes() == image
    manifest.update(
        revision='3701-repeat-hud-construct-r2', parentSHA256=parent_sha, candidateSHA256=base.digest(image),
        inheritedSites=list(inherited.values()), inheritedPayloads=payloads,
        unwindFileBackingGrowth=growth, trace=previous['trace'],
        sourceSHA256={str(path.relative_to(root)): base.digest(path.read_bytes()) for path in
                      (source, Path(__file__).resolve())},
        nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed on candidate', gameLaunched=False,
        rollback='Select the unmodified 3701-repeat-entry-trace-r1 parent EXE.',
    )
    (output / 'patch.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(candidate, manifest['candidateSHA256'], manifest['codeSHA256'])


if __name__ == '__main__':
    main()
