import struct

def offset(image, rva, size):
    pe = struct.unpack_from('<I', image, 60)[0]
    table = pe + 24 + struct.unpack_from('<H', image, pe + 20)[0]
    for index in range(struct.unpack_from('<H', image, pe + 6)[0]):
        _, _, va, raw_size, raw = struct.unpack_from('<8s4I', image, table + 40 * index)
        if va <= rva and rva + size <= va + raw_size:
            return raw + rva - va
    raise ValueError(f'Unmapped file-backed range {rva:#x}+{size}')

def reserve_unwind_file_space(parent):
    image = bytearray(parent)
    pe, = struct.unpack_from('<I', image, 60)
    opt = pe + 24
    table = opt + struct.unpack_from('<H', image, pe + 20)[0]
    sections = {}
    for i in range(struct.unpack_from('<H', image, pe + 6)[0]):
        at = table + 40 * i
        name, size, va, raw_size, raw = struct.unpack_from('<8s4I', image, at)
        sections[name.rstrip(b'\x00')] = (at, size, va, raw_size, raw)
    meta, meta_size, meta_va, meta_raw_size, meta_raw = sections[b'.dnim']
    code, _, code_va, code_raw_size, code_raw = sections[b'.fixdn']
    extra, = struct.unpack_from('<I', image, opt + 36)
    assert extra == 512 and meta_size <= meta_raw_size < meta_raw_size + extra <= code_va - meta_va
    assert meta_raw + meta_raw_size == code_raw and code_raw + code_raw_size == len(parent)
    assert sections[b'.fixdn'][4] == max((section[4] for section in sections.values()))
    assert not any(image[meta_raw + meta_size:code_raw])
    image[code_raw:code_raw] = bytes(extra)
    initialized_size, = struct.unpack_from('<I', image, opt + 8)
    updates = ((opt + 8, initialized_size + extra), (meta + 16, meta_raw_size + extra), (code + 20, code_raw + extra))
    for at, value in updates:
        struct.pack_into('<I', image, at, value)
    restored = bytearray(image)
    del restored[code_raw:code_raw + extra]
    for at, _ in updates:
        restored[at:at + 4] = parent[at:at + 4]
    assert restored == parent
    return (bytes(image), {'offset': code_raw, 'bytes': extra, 'headerFields': [at for at, _ in updates]})
