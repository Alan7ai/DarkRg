"""Build the seeded eight-module test EXE from the accepted 3686 parent."""
import argparse
import hashlib
import importlib.util
import json
import os
import secrets
import struct
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/ruins-sky-hr-client-3686/DungeonCrawler.exe'
PARENT_SHA = 'b29c061e88294bd764b1894f7bd475f90bfa55179bce23ccda7d507a757644be'
EVIDENCE = ROOT / 'research/evidence/ruins-3x3-20261108/assets/manifest.json'
SOURCE = ROOT / 'tools/ruins-3x3-native-layout.cpp'
CALLS = (
    (0x63DA5CB, 'e8702c600f', 'DndFixedPreTravel'),
    (0x3980E21, 'e82af10512', 'DndFixedFirstFlush'),
    (0x3980EB8, 'e8c3f70512', 'DndFixedSecondFlush'),
    (0x666EDA0, 'e8fbff360f', 'DndFixedPortalCopy'),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def module(name, script):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / script)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def verify_sidecar(parent):
    pe = struct.unpack_from('<I', parent, 60)[0]
    opt = pe + 24
    count = struct.unpack_from('<H', parent, pe + 6)[0]
    table = opt + struct.unpack_from('<H', parent, pe + 20)[0]
    for index in range(count):
        name, size, va, raw_size, _, _, _, _, _, flags = struct.unpack_from(
            '<8s6I2HI', parent, table + 40 * index)
        if name.rstrip(b'\0') == b'.dnin':
            assert flags & 0x80000000 and va + raw_size <= 0x14562300
            assert 0x14562800 <= va + size
            return
    raise ValueError('No preserved RW .dnin section')


def compile_object(output):
    compiler = ROOT / 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
    cache = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(output / 'zig-local-cache'),
                 ZIG_GLOBAL_CACHE_DIR=str(output / 'zig-global-cache'))
    obj = output / 'layout.obj'
    command = [compiler, 'c++', '-target', 'x86_64-windows-gnu', '-std=c++17', '-O2',
               '-ffreestanding', '-fno-builtin', '-fno-exceptions', '-fno-rtti',
               '-fno-stack-protector', '-mno-stack-arg-probe', '-I', output,
               '-c', SOURCE, '-o', obj]
    result = subprocess.run(command, env=cache, capture_output=True, text=True)
    (output / 'build-log.json').write_text(json.dumps({
        'command': [str(arg) for arg in command], 'exitCode': result.returncode,
        'stdout': result.stdout, 'stderr': result.stderr,
    }, indent=2), encoding='utf-8')
    result.check_returncode()
    return obj.read_bytes()


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--seed', type=int)
    args.add_argument('--revision', type=int, default=3687)
    config = args.parse_args()
    if not 3687 <= config.revision <= 9999:
        args.error('A new revision at or above 3687 is required')
    output = ROOT / f'runtime/ruins-3x3-client-{config.revision}'
    parent = PARENT.read_bytes()
    assert digest(parent) == PARENT_SHA
    verify_sidecar(parent)
    sys.dont_write_bytecode = True
    selector = module('ruins_3x3_selection', 'ruins-3x3-select.py')
    source_manifest = EVIDENCE.read_bytes()
    seed = config.seed if config.seed is not None else secrets.randbits(64)
    plan = selector.select(json.loads(source_manifest)['modules'], seed)
    plan['assetManifest'] = str(EVIDENCE.relative_to(ROOT))
    plan['assetManifestSHA256'] = digest(source_manifest)

    output.mkdir()
    (output / 'layout.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
    header = output / 'ruins-3x3-plan.hpp'
    header.write_text(selector.cpp_plan(plan), encoding='utf-8')
    obj = compile_object(output)

    # Preserve the exact 3686 PE. Its linker already handles loading COFF
    # and extending the final code section and sorted unwind table.
    linker = module('ruins_3x3_linker', 'build-ruins-sky-hr-client-3686.py')
    linker.CALLS = CALLS
    image = bytearray(parent)
    manifest = linker.link(image, obj)
    cursor = 0
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and image[cursor:start] == parent[cursor:start]
        cursor = end
    assert cursor == len(image)
    for entry in manifest['patches']:
        at = entry['fileOffset']
        assert parent[at:at + 5].hex() == entry['before'] and image[at:at + 5].hex() == entry['after']

    candidate = output / 'DungeonCrawler.exe'
    candidate.write_bytes(image)
    linker.check_mapping(PARENT)
    linker.check_mapping(candidate)
    manifest.update(
        parentSHA256=PARENT_SHA, candidateSHA256=digest(image),
        nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed for parent and candidate',
        layout='layout.json', layoutSHA256=digest((output / 'layout.json').read_bytes()),
        sourceSHA256={name: digest((ROOT / name).read_bytes()) for name in (
            'tools/ruins-3x3-native-layout.cpp', 'tools/ruins-3x3-native-assets.hpp',
            'tools/ruins-3x3-plan-contract.hpp', 'tools/ruins-3x3-select.py',
            'tools/two-module-portal-round.hpp', 'tools/ruins-sky-streaming-3680.hpp',
        )}, generatedPlanSHA256=digest(header.read_bytes()),
        preserved3686Runtime='Unmodified pre-existing code body, old fault jump and three monster grade hooks',
        records={'round': '0x14562300', 'layoutAssetsAndPortals': '0x14562400'},
        gameLaunched=False, runtimeValidated=False,
        rollback='Select exact 3686 DungeonCrawler.exe with the existing 3680 host and current model overlays.',
    )
    (output / 'patch.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(candidate, manifest['candidateSHA256'], 'seed', seed)


if __name__ == '__main__':
    main()
