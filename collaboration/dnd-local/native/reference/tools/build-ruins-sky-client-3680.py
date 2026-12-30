"""Build the two environment-aware flush entry points from the exact 3661 name parent."""
import ast
import hashlib
import json
import os
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/tutorial-inventory-candidate-3661-selected-character-name/DungeonCrawler.exe'
OUT = ROOT / 'runtime/ruins-sky-client-3680'
SOURCE = ROOT / 'tools/two-module-fixed-integrated-3661.cpp'
LINKER = ROOT / 'tools/two-module-build-fixed-3661.py'
PARENT_SHA = '213df9b94fc5094175f2e1661711912b89ac813f20c514f524e0713be4dcace1'
SOURCE_SHA = '15e7d525b299dd9f226d274fa0a47c3efd31e77c7726d205d89b79c30f3dcaca'
LINKER_SHA = 'b08cf38eeda85f9873ba9042029bf36eb5b3699d94f02b6f28baad5cd4f13c72'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(text, old, new):
    assert text.count(old) == 1
    return text.replace(old, new)


def delete_range(text, first, next_):
    return text[:text.index(first)] + text[text.index(next_):]


def build_source(source):
    text = source.decode('utf-8').replace('\r\n', '\n')
    text = delete_range(text, 'extern "C" __attribute__((noinline)) void DndFixedPreTravel(',
                        'static bool Bounded(')
    text = delete_range(text, 'static bool ExactStatic(',
                        'extern "C" __attribute__((noinline)) void DndFixedFirstFlush(')
    text = delete_range(text, 'static bool OldStreamsGone(', 'static bool Ready(')
    text = text[:text.index('extern "C" __attribute__((noinline)) Address DndFixedPortalCopy(')]
    text = replace_once(text, 'unsigned nativeReady, localGeneration, startOwnerMask;',
                        'unsigned nativeReady, localGeneration, startOwnerMask;\n    Address environmentStream;')
    text = replace_once(text, 'static_assert(sizeof(Round) <= 0x100);',
                        'static_assert(sizeof(Round) <= 0x100);\n'
                        'static_assert(__builtin_offsetof(Round, environmentStream) == 0xA0);')
    key = 'extern "C" __attribute__((noinline)) void DndFixedFirstFlush('
    text = replace_once(text, key, '#include "ruins-sky-streaming-3680.hpp"\n\n' + key)
    text = replace_once(text, 'OldStreamsGone(world, round)', 'OldStreamsGone(image, world, round)')
    text = replace_once(text, 'if (matched != 63) round.readyRejectMask |= 128;',
                        'if (matched != 63) round.readyRejectMask |= 128;\n'
                        '    if (!EnvironmentReady(image, world, round)) round.readyRejectMask |= 2048;')
    return text


def existing_linker():
    raw = LINKER.read_bytes()
    assert digest(raw) == LINKER_SHA
    parsed = ast.parse(raw)
    helpers = {'align', 'u32', 'set32', 'rel32', 'load_coff'}
    selected = [node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name in helpers]
    assert len(selected) == len(helpers)
    namespace = {'struct': struct}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(LINKER), 'exec'), namespace)
    return namespace


def compile_object(source):
    plan = json.loads((ROOT / 'runtime/tutorial-inventory-candidate-3661-fixed-ruins-spawnfix/portal-plan.json').read_text())
    nonce, bath, stables = int(plan['nonce']), plan['bathActorNumber'], plan['stablesActorNumber']
    assert (nonce, bath, stables) == (3401592802398481741, 27, 22)
    compiler = ROOT / 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
    cache = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(ROOT / 'tools/zig-local-cache'),
                 ZIG_GLOBAL_CACHE_DIR=str(ROOT / 'tools/zig-global-cache'))
    obj = OUT / 'sky-streaming.obj'
    subprocess.run([compiler, 'c++', '-target', 'x86_64-windows-gnu', '-std=c++17', '-O2',
                    '-ffreestanding', '-fno-builtin', '-fno-exceptions', '-fno-rtti',
                    '-fno-stack-protector', '-mno-stack-arg-probe', f'-DDND_LAYOUT_NONCE={nonce}ULL',
                    f'-DDND_BATH_ACTOR={bath}', f'-DDND_STABLES_ACTOR={stables}', '-I', ROOT / 'tools',
                    '-c', source, '-o', obj], check=True, env=cache)
    return obj.read_bytes()


def link(image, object_bytes):
    helper = existing_linker()
    align, u32, set32, rel32 = (helper[k] for k in ('align', 'u32', 'set32', 'rel32'))
    pe = u32(image, 60)
    opt = pe + 24
    count = struct.unpack_from('<H', image, pe + 6)[0]
    headers = opt + struct.unpack_from('<H', image, pe + 20)[0]
    sections = {}
    for i in range(count):
        at = headers + 40 * i
        name, size, va, raw_size, raw = struct.unpack_from('<8s4I', image, at)
        sections[name.rstrip(b'\0')] = (at, size, va, raw_size, raw)

    def map_rva(rva, length):
        _, _, va, _, raw = next(s for s in sections.values() if s[2] <= rva and rva + length <= s[2] + s[3])
        return raw + rva - va

    code_at, code_size, code_va, code_raw_size, code_raw = sections[b'.fixdn']
    meta_at, meta_size, meta_va, meta_raw_size, meta_raw = sections[b'.dnim']
    assert code_raw + code_raw_size == len(image)
    assert meta_raw + meta_raw_size == code_raw
    assert not any(image[code_raw + code_size:]) and not any(image[meta_raw + meta_size:code_raw])
    start = align(code_va + code_size, 16)
    code, exports, unwind = helper['load_coff'](object_bytes, start)
    assert set(exports) == {'DndFixedFirstFlush', 'DndFixedSecondFlush'}
    exception, size = struct.unpack_from('<II', image, opt + 136)
    assert exception + size == meta_va + meta_size
    old_last = struct.unpack_from('<III', image, map_rva(exception + size - 12, 12))
    unwind.sort()
    assert old_last[1] <= unwind[0][0]
    assert all(a[1] <= b[0] for a, b in zip(unwind, unwind[1:]))
    rows = b''.join(struct.pack('<III', *row) for row in unwind)
    assert meta_size + len(rows) <= meta_raw_size
    image[meta_raw + meta_size:meta_raw + meta_size + len(rows)] = rows
    set32(image, meta_at + 8, meta_size + len(rows))
    set32(image, opt + 140, size + len(rows))

    patches = []
    for site, target, name in ((0x3980E21, 0x159DD8F0, 'DndFixedFirstFlush'),
                               (0x3980EB8, 0x159DDE80, 'DndFixedSecondFlush')):
        offset = map_rva(site, 5)
        before = b'\xe8' + rel32(target, site + 5)
        after = b'\xe8' + rel32(exports[name], site + 5)
        assert image[offset:offset + 5] == before
        image[offset:offset + 5] = after
        patches.append({'rva': hex(site), 'fileOffset': offset, 'before': before.hex(), 'after': after.hex(),
                        'entryRva': hex(exports[name])})

    prefix = bytes(start - code_va - code_size)
    new_size = code_size + len(prefix) + len(code)
    new_raw = align(new_size, u32(image, opt + 36))
    image[code_raw + code_size:] = prefix + code + bytes(new_raw - new_size)
    set32(image, code_at + 8, new_size)
    set32(image, code_at + 16, new_raw)
    set32(image, opt + 4, u32(image, opt + 4) + new_raw - code_raw_size)
    set32(image, opt + 56, align(code_va + new_size, u32(image, opt + 32)))
    return {'patches': patches, 'appendedCodeRva': hex(start), 'appendedCodeBytes': len(code),
            'appendedCodeSHA256': digest(code), 'runtimeFunctions': unwind, 'environmentReadyRejectBit': 2048}


def main():
    image = bytearray(PARENT.read_bytes())
    source = SOURCE.read_bytes()
    assert digest(image) == PARENT_SHA and digest(source) == SOURCE_SHA
    OUT.mkdir()
    derived = OUT / 'sky-streaming.cpp'
    derived.write_text(build_source(source), encoding='utf-8')
    result = link(image, compile_object(derived))
    (OUT / 'DungeonCrawler.exe').write_bytes(image)
    result.update(parentSHA256=PARENT_SHA, candidateSHA256=digest(image),
                  rollback='Select the existing exact 3661 name parent and omit overlay 3680.')
    (OUT / 'patch.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(OUT, result['candidateSHA256'])


if __name__ == '__main__':
    main()
