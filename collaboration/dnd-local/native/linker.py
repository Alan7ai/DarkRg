import ctypes, hashlib, struct
from ctypes import wintypes
import coff

def digest(data):
    return hashlib.sha256(data).hexdigest()

CALLS=()

def link(image, obj):
    helper = vars(coff)
    align, u32, set32, rel32 = (helper[name] for name in ('align', 'u32', 'set32', 'rel32'))
    pe = u32(image, 60)
    opt = pe + 24
    count = struct.unpack_from('<H', image, pe + 6)[0]
    headers = opt + struct.unpack_from('<H', image, pe + 20)[0]
    sections = {}
    for i in range(count):
        at = headers + 40 * i
        name, size, va, raw_size, raw = struct.unpack_from('<8s4I', image, at)
        sections[name.rstrip(b'\x00')] = (at, size, va, raw_size, raw)

    def map_rva(rva, length):
        _, _, va, _, raw = next((s for s in sections.values() if s[2] <= rva and rva + length <= s[2] + s[3]))
        return raw + rva - va
    code_at, code_size, code_va, code_raw_size, code_raw = sections[b'.fixdn']
    meta_at, meta_size, meta_va, meta_raw_size, meta_raw = sections[b'.dnim']
    assert code_raw + code_raw_size == len(image) and meta_raw + meta_raw_size == code_raw
    assert not any(image[code_raw + code_size:]) and (not any(image[meta_raw + meta_size:code_raw]))
    start = align(code_va + code_size, 16)
    payload, exports, unwind = helper['load_coff'](obj, start)
    assert set(exports) == {name for _, _, name in CALLS}
    exception, size = struct.unpack_from('<II', image, opt + 136)
    assert exception + size == meta_va + meta_size
    unwind.sort()
    old_last = struct.unpack_from('<III', image, map_rva(exception + size - 12, 12))
    assert old_last[1] <= unwind[0][0] and all((a[1] <= b[0] for a, b in zip(unwind, unwind[1:])))
    appended_unwind = b''.join((struct.pack('<III', *row) for row in unwind))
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
        patches.append({'rva': hex(rva), 'fileOffset': offset, 'before': original, 'after': patched.hex(), 'entryRva': hex(exports[name])})
    prefix = bytes(start - code_va - code_size)
    new_size = code_size + len(prefix) + len(payload)
    new_raw = align(new_size, u32(image, opt + 36))
    image[code_raw + code_size:] = prefix + payload + bytes(new_raw - new_size)
    set32(image, code_at + 8, new_size)
    set32(image, code_at + 16, new_raw)
    set32(image, opt + 4, u32(image, opt + 4) + new_raw - code_raw_size)
    set32(image, opt + 56, align(code_va + new_size, u32(image, opt + 32)))
    changed = [(p['fileOffset'], p['fileOffset'] + 5) for p in patches]
    changed.extend(((i, i + 4) for i in (meta_at + 8, opt + 140, code_at + 8, code_at + 16, opt + 4, opt + 56)))
    changed.extend(((unwind_offset, unwind_offset + len(appended_unwind)), (code_raw + code_size, code_raw + new_raw)))
    return {'patches': patches, 'codeRva': hex(start), 'codeBytes': len(payload), 'codeSHA256': digest(payload), 'runtimeFunctions': unwind, 'changedFileRanges': sorted(changed), 'originalCoreSHA256': digest(image[code_raw:code_raw + 11535]), 'preserved3680FixdnSHA256': digest(image[code_raw:code_raw + code_size])}

def check_mapping(path):
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    api.CreateFileW.restype = wintypes.HANDLE
    api.CreateFileMappingW.argtypes = (wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPCWSTR)
    api.CreateFileMappingW.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = (wintypes.HANDLE,)
    file = api.CreateFileW(str(path), 2147483648, 1, None, 3, 0, None)
    if file == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        mapped = api.CreateFileMappingW(file, None, 285212674, 0, 0, None)
        if not mapped:
            raise ctypes.WinError(ctypes.get_last_error())
        api.CloseHandle(mapped)
    finally:
        api.CloseHandle(file)
