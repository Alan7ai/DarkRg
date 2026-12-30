"""Append the local map material parameter update to the validated 3706 map parent."""

from importlib import import_module
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
base = import_module('map-ui-3701-build')
root = base.ROOT
parent_dir = root / 'runtime/map-ui-3701-repeat-hud-construct-r2'
output = root / 'runtime/map-ui-3701-repeat-material-parameters-r1'
source = root / 'tools/map-ui-3701-material-parameters.cpp'
parent_sha = '25764c1f7c770f6e66ad01b32e98a43c16ee7f5519cc81db6809556f63d952f0'
site = 0x6B4AB41
original = 'e88aa07eff'


def main():
    parent_path = parent_dir / 'DungeonCrawler.exe'
    parent = parent_path.read_bytes()
    assert base.digest(parent) == parent_sha
    previous = json.loads((parent_dir / 'patch.json').read_bytes())
    offset = base.offset(parent, site, 14)
    assert parent[offset:offset+14].hex() == original + '80bb3d05000000741d'
    assert site+5+struct.unpack_from('<i', parent, offset+1)[0] == 0x6334BD0

    output.mkdir()
    compiler = import_module('ruins-3x3-build')
    compiler.SOURCE = source
    obj = compiler.compile_object(output)
    linker = import_module('build-ruins-sky-hr-client-3686')
    linker.CALLS = ((site, original, 'DndFixedMapLayoutMaterialParameters'),)
    reserve = import_module('ruins-2x2-build-3694').reserve_unwind_file_space
    prepared, growth = reserve(parent)
    image = bytearray(prepared)
    manifest = linker.link(image, obj)
    cursor = 0
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and image[cursor:start] == prepared[cursor:start]
        cursor = end
    assert cursor == len(image)
    patch, = manifest['patches']
    assert site+5+struct.unpack_from('<i', image, patch['fileOffset']+1)[0] == int(patch['entryRva'], 16)
    inherited = previous['inheritedSites'] + previous['patches']
    assert len({p['rva'] for p in inherited}) == 18 and patch['rva'] not in {p['rva'] for p in inherited}
    for p in inherited:
        expected = bytes.fromhex(p['after'])
        at = base.offset(image, int(p['rva'], 16), len(expected))
        assert image[at:at+len(expected)] == expected
    fields = ('codeRva', 'codeBytes', 'codeSHA256')
    payloads = [*previous['inheritedPayloads'], {field: previous[field] for field in fields}]
    for p in payloads:
        at = base.offset(image, int(p['codeRva'], 16), p['codeBytes'])
        assert base.digest(image[at:at+p['codeBytes']]) == p['codeSHA256']

    candidate = output / parent_path.name
    with candidate.open('xb') as file:
        file.write(image)
    linker.check_mapping(candidate)
    assert candidate.read_bytes() == image
    manifest.update(
        revision='3701-repeat-material-parameters-r1', parentSHA256=parent_sha, candidateSHA256=base.digest(image),
        inheritedSites=inherited, inheritedPayloads=payloads, unwindFileBackingGrowth=growth, trace=previous['trace'],
        materialParameters={'miniZoom': 0.5, 'fullDimensions': 'native mini collection value if full value is zero'},
        sourceSHA256={str(path.relative_to(root)): base.digest(path.read_bytes()) for path in
                      (source, Path(__file__).resolve())},
        nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed on candidate', gameLaunched=False,
        rollback='Select the unmodified 3701-repeat-hud-construct-r2 parent EXE.',
    )
    (output / 'patch.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(candidate, manifest['candidateSHA256'], manifest['codeSHA256'])


if __name__ == '__main__':
    main()
