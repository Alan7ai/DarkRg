"""Derive the pure-monster 3021 variant from the accepted 3680 client."""
import ctypes
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
from ctypes import wintypes
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/ruins-sky-client-3680/DungeonCrawler.exe'
PARENT_SHA = '65a08eaadad8fec4c3cc28a97a32bb0a8c86effeb1d854e3432d9abb57c6bc53'
OUT = ROOT / 'runtime/ruins-sky-hr-client-3686'
SOURCE = ROOT / 'tools/ruins-sky-hr-grade-3686.cpp'
CALLS = (
    (0x666F9CF, 'e81cf6360f', 'DndFixedHrGradeSet'),
    (0x666DF9D, 'e86e10370f', 'DndFixedHrGradeDirectA'),
    (0x6661073, 'e8b8df370f', 'DndFixedHrGradeDirectB'),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compile_object():
    compiler = ROOT / 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
    cache = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(ROOT / 'tools/zig-local-cache'),
                 ZIG_GLOBAL_CACHE_DIR=str(ROOT / 'tools/zig-global-cache'))
    obj = OUT / 'hr-grade.obj'
    subprocess.run([compiler, 'c++', '-target', 'x86_64-windows-gnu', '-std=c++17', '-O2',
                    '-ffreestanding', '-fno-builtin', '-fno-exceptions', '-fno-rtti',
                    '-fno-stack-protector', '-mno-stack-arg-probe', '-c', SOURCE, '-o', obj],
                   check=True, env=cache)
    return obj.read_bytes()


def link(image, obj):
    spec = importlib.util.spec_from_file_location('sky', ROOT / 'tools/build-ruins-sky-client-3680.py')
    sky = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sky)
    helper = sky.existing_linker()
    align, u32, set32, rel32 = (helper[name] for name in ('align', 'u32', 'set32', 'rel32'))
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
    assert code_raw + code_raw_size == len(image) and meta_raw + meta_raw_size == code_raw
    assert not any(image[code_raw + code_size:]) and not any(image[meta_raw + meta_size:code_raw])
    start = align(code_va + code_size, 16)
    payload, exports, unwind = helper['load_coff'](obj, start)
    assert set(exports) == {name for _, _, name in CALLS}
    exception, size = struct.unpack_from('<II', image, opt + 136)
    assert exception + size == meta_va + meta_size
    unwind.sort()
    old_last = struct.unpack_from('<III', image, map_rva(exception + size - 12, 12))
    assert old_last[1] <= unwind[0][0] and all(a[1] <= b[0] for a, b in zip(unwind, unwind[1:]))
    appended_unwind = b''.join(struct.pack('<III', *row) for row in unwind)
    assert meta_size + len(appended_unwind) <= meta_raw_size
    unwind_offset = meta_raw + meta_size
    image[unwind_offset:unwind_offset + len(appended_unwind)] = appended_unwind
    set32(image, meta_at + 8, meta_size + len(appended_unwind))
    set32(image, opt + 140, size + len(appended_unwind))

    patches = []
    for rva, original, name in CALLS:
        offset = map_rva(rva, 5)
        assert image[offset:offset + 5].hex() == original
        patched = b'\xe8' + rel32(exports[name], rva + 5)
        image[offset:offset + 5] = patched
        patches.append({'rva': hex(rva), 'fileOffset': offset, 'before': original, 'after': patched.hex(),
                        'entryRva': hex(exports[name])})

    prefix = bytes(start - code_va - code_size)
    new_size = code_size + len(prefix) + len(payload)
    new_raw = align(new_size, u32(image, opt + 36))
    image[code_raw + code_size:] = prefix + payload + bytes(new_raw - new_size)
    set32(image, code_at + 8, new_size)
    set32(image, code_at + 16, new_raw)
    set32(image, opt + 4, u32(image, opt + 4) + new_raw - code_raw_size)
    set32(image, opt + 56, align(code_va + new_size, u32(image, opt + 32)))
    changed = [(p['fileOffset'], p['fileOffset'] + 5) for p in patches]
    changed.extend((i, i + 4) for i in (meta_at + 8, opt + 140, code_at + 8, code_at + 16, opt + 4, opt + 56))
    changed.extend(((unwind_offset, unwind_offset + len(appended_unwind)),
                    (code_raw + code_size, code_raw + new_raw)))
    return {
        'patches': patches, 'codeRva': hex(start), 'codeBytes': len(payload), 'codeSHA256': digest(payload),
        'runtimeFunctions': unwind, 'changedFileRanges': sorted(changed),
        'originalCoreSHA256': digest(image[code_raw:code_raw + 11535]),
        'preserved3680FixdnSHA256': digest(image[code_raw:code_raw + code_size]),
    }


def check_mapping(path):
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    api.CreateFileW.restype = wintypes.HANDLE
    api.CreateFileMappingW.argtypes = (wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                      wintypes.DWORD, wintypes.LPCWSTR)
    api.CreateFileMappingW.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = (wintypes.HANDLE,)
    file = api.CreateFileW(str(path), 0x80000000, 1, None, 3, 0, None)
    if file == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        mapped = api.CreateFileMappingW(file, None, 0x11000002, 0, 0, None)
        if not mapped:
            raise ctypes.WinError(ctypes.get_last_error())
        api.CloseHandle(mapped)
    finally:
        api.CloseHandle(file)


def main():
    parent = PARENT.read_bytes()
    assert digest(parent) == PARENT_SHA
    OUT.mkdir()
    image = bytearray(parent)
    manifest = link(image, compile_object())
    cursor = 0
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and image[cursor:start] == parent[cursor:start]
        cursor = end
    assert cursor == len(image)
    candidate = OUT / 'DungeonCrawler.exe'
    candidate.write_bytes(image)
    check_mapping(PARENT)
    check_mapping(candidate)
    manifest.update(parentSHA256=PARENT_SHA, candidateSHA256=digest(image),
                    nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed for parent and candidate',
                    rollback='Select the accepted 3680 EXE. Reuse the existing 3680 host and model overlays.')
    (OUT / 'patch.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(candidate, manifest['candidateSHA256'])


if __name__ == '__main__':
    main()
