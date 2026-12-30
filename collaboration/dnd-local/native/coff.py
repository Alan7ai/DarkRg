"""PE/COFF helpers extracted from the accepted native linker; no game startup."""
import struct

def align(value, alignment):
    return value + alignment - 1 & -alignment

def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def set32(data, offset, value):
    struct.pack_into('<I', data, offset, value)

def rel32(target, end):
    return struct.pack('<i', target - end)

def load_coff(data, start):
    machine, count, _, symtab, symbols, optional, _ = struct.unpack_from('<HHIIIHH', data)
    assert machine == 34404 and optional == 0
    strings = symtab + symbols * 18
    sections = {}
    placements = {}
    payload = bytearray()
    for number in range(1, count + 1):
        row = 20 + 40 * (number - 1)
        name, _, _, size, raw, reloc, _, count_reloc, _, flags = struct.unpack_from('<8sIIIIIIHHI', data, row)
        name = name.rstrip(bytes(1))
        if name.startswith(b'/'):
            offset = strings + int(name[1:])
            name = data[offset:data.index(0, offset)]
        category = name.split(b'$')[0]
        if category not in (b'.text', b'.rdata', b'.xdata', b'.pdata') or not size:
            continue
        body = bytearray(data[raw:raw + size])
        sections[number] = (category, body, reloc, count_reloc)
        if category != b'.pdata':
            alignment = max(1, 1 << (flags >> 20 & 15) - 1) if flags & 15728640 else 1
            at = align(len(payload), alignment)
            payload.extend(bytes(at - len(payload)))
            placements[number] = start + at
            payload.extend(body)

    def symbol(index):
        assert index < symbols
        at = symtab + 18 * index
        name, value, section = struct.unpack_from('<8sIh', data, at)
        if name[:4] == bytes(4):
            offset = strings + u32(name, 4)
            name = data[offset:data.index(0, offset)]
        return (name.rstrip(bytes(1)), value, section)
    unwind = []
    for section, (category, body, reloc, count_reloc) in sections.items():
        for i in range(count_reloc):
            at, index, kind = struct.unpack_from('<IIH', data, reloc + 10 * i)
            _, value, destination = symbol(index)
            assert destination in placements and at + 4 <= len(body)
            target = placements[destination] + value + struct.unpack_from('<i', body, at)[0]
            if category == b'.pdata':
                assert kind == 3
                set32(body, at, target)
            else:
                assert 4 <= kind <= 9
                ip = placements[section] + at
                payload[ip - start:ip - start + 4] = rel32(target, ip + 4 + kind - 4)
        if category == b'.pdata':
            unwind.extend(struct.iter_unpack('<III', body))
    exports = {}
    i = 0
    while i < symbols:
        name, value, section = symbol(i)
        if name.startswith(b'DndFixed'):
            assert section in placements
            exports[name.decode()] = placements[section] + value
        i += 1 + data[symtab + 18 * i + 17]
    assert all((start <= a < b <= start + len(payload) and start <= c < start + len(payload) for a, b, c in unwind))
    return (payload, exports, unwind)
