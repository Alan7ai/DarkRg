"""Build the Stables A Zen package with a native Ruins sky placement."""
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'research/evidence'


def load_helper(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


zen = load_helper('zen', 'build-tutorial-room-resource-2782.py')
sky = load_helper('sky', 'stables-sky-level.py')


def batch(entries, version):
    strings = [(name.encode('ascii'), len(name)) if name.isascii() else (name.encode('utf-16le'), 0x8000 | (len(name.encode('utf-16le')) // 2)) for name, _ in entries]
    return (struct.pack('<IIQ', len(entries), sum(len(raw) for raw, _ in strings), version)
            + b''.join(h for _, h in entries)
            + b''.join(size.to_bytes(2, 'big') for _, size in strings) + b''.join(raw for raw, _ in strings))


def decode(data, offset):
    count, size, version = struct.unpack_from('<IIQ', data, offset)
    lengths = offset + 16 + count*8
    pos = lengths + count*2
    end = pos + size
    entries = []
    for index in range(count):
        word = int.from_bytes(data[lengths+2*index:lengths+2*index+2], 'big')
        wide = bool(word & 0x8000)
        length = (word & 0x7fff) * (2 if wide else 1)
        name = data[pos:pos+length].decode('utf-16le' if wide else 'ascii')
        entries.append((name, data[offset+16+8*index:offset+24+8*index]))
        pos += length
    assert pos == end
    return entries, version, end

def build(register_actor=True):
    target = (EVIDENCE / 'Ruins_Stables_02_A-zen-header-study-20261028.bin').read_bytes()
    donor = (EVIDENCE / 'IceCavern_5x5_R_P-zen-header-study-20261028.bin').read_bytes()
    layout = struct.unpack_from('<15I', target)
    assert layout == (0,262844,202,0,2148147712,281691,11264,13544,17888,154328,184648,222548,245028,154328,154328)
    _, header, _, _, _, _, hashes_at, imports_at, exports_at, bundles_at, dep_headers_at, dep_entries_at, packages_at, _, _ = layout
    names, version, end = decode(target, 60)
    native_names, _, _ = decode(donor, 60)
    for index in (37, 61, 64):
        entry = native_names[index]
        if entry not in names:
            names.append(entry)
    name_indices = {name: i for i, (name, _) in enumerate(names)}
    names_bytes = batch(names, version)
    padding = (-(60 + len(names_bytes))) % 8
    old_padding = struct.unpack_from('<Q', target, end)[0]
    assert old_padding == (-end) % 8
    bulk_map = target[end + 8 + old_padding:hashes_at]

    packages, pv, end = decode(target, packages_at)
    material = '/Game/DungeonCrawler/Environment/Dungeon/Crypt/Asset/Materials/MI_RuinsSky'
    blueprint = '/Game/DungeonCrawler/Environment/Common/BP/BP_SkySphereStatic'
    material_bytes = (EVIDENCE / 'MI_RuinsSky-zen-header-study-20261028.bin').read_bytes()
    donor_packages, _, _ = decode(donor, 9804)
    material_names, _, _ = decode(material_bytes, 60)
    by_name = dict(material_names)
    assert donor_packages[8][0] == blueprint
    assert all(name not in dict(packages) for name in (blueprint, material))
    package_numbers = target[end:header]
    assert len(package_numbers) == 4 * len(packages)
    package_data = batch(packages + [donor_packages[8], (material, by_name[material])], pv)
    package_data += package_numbers + bytes(8)

    hashes = bytearray(target[hashes_at:imports_at])
    imports = bytearray(target[imports_at:exports_at])
    remapped_imports = {}
    for old_index in (4, 15, 99, 107, 69):
        ref = struct.unpack_from('<Q', donor, 2784 + 8 * old_index)[0]
        old_hash = ref & 0xffffffff
        new_hash = len(hashes) // 8
        public_hash = struct.unpack_from('<Q', donor, 2464 + 8 * old_hash)[0]
        package_index = len(packages)
        if old_index == 69:
            assert public_hash == 10949372951305974521
            public_hash = 11123782930899874418
            package_index += 1
        new_import = len(imports) // 8
        remapped_imports[-1 - old_index] = -1 - new_import
        hashes.extend(struct.pack('<Q', public_hash))
        imports.extend(struct.pack('<Q', (2 << 62) | (package_index << 32) | new_hash))

    exports = bytearray(target[exports_at:bundles_at])
    count = len(exports) // 72
    assert target[-4:] == bytes.fromhex('c1832a9e')
    body = target[header:-4]
    level = 227
    level_start, level_size = struct.unpack_from('<QQ', exports, 72 * level)
    children = {i + 1 for i in range(count) if struct.unpack_from('<Q', exports, 72*i+24)[0] == level
                and names[struct.unpack_from('<I', exports, 72*i+16)[0]][0] != 'Model'}
    original_level = body[level_start:level_start + level_size]
    level_body = sky.register_stables_sky(original_level, children, count) if register_actor else original_level
    level_delta = len(level_body) - len(original_level)
    body = body[:level_start] + level_body + body[level_start + level_size:]
    for i in range(count):
        offset, size = struct.unpack_from('<QQ', exports, 72*i)
        if offset > level_start:
            struct.pack_into('<Q', exports, 72*i, offset + level_delta)
        elif i == level:
            struct.pack_into('<Q', exports, 72*i+8, len(level_body))

    payloads = sky.remap_sky_payloads(donor, count, -1 - remapped_imports[-70])
    remapped_exports = {9: count, 42: count+1, 46: count+2, 26: level}
    for donor_index, payload in zip((9,42,46), payloads):
        row = bytearray(donor[3680+72*donor_index:3680+72*(donor_index+1)])
        name = native_names[struct.unpack_from('<I', row, 16)[0]][0]
        struct.pack_into('<QQI', row, 0, len(body), len(payload), name_indices[name])
        for pos in (24,32,40,48):
            value = struct.unpack_from('<Q', row, pos)[0]
            if value in remapped_exports:
                struct.pack_into('<Q', row, pos, remapped_exports[value])
            elif value >> 62 == 2:
                index = struct.unpack_from('<Q', donor, 2784 + 8 * 4)[0]
                imports_by_value = {struct.unpack_from('<Q', donor, 2784 + 8*(-1-key))[0]: -1-value
                                    for key,value in remapped_imports.items()}
                struct.pack_into('<Q', row, pos, struct.unpack_from('<Q', imports, 8*imports_by_value[value])[0])
        exports.extend(row)
        body += payload

    bundles = list(struct.iter_unpack('<II', target[bundles_at:dep_headers_at]))
    level_command = bundles.index((level, 1))
    bundles[level_command:level_command] = [(count+i, 0) for i in range(3)] + [(count, 1)]
    bundles.extend((count+i, 1) for i in (1, 2))
    bundle_data = b''.join(struct.pack('<II', *row) for row in bundles)
    dependency_headers = bytearray(target[dep_headers_at:dep_entries_at])
    dependency_entries = bytearray(target[dep_entries_at:packages_at])
    first, *counts = struct.unpack_from('<i4I', dependency_headers, 20*level)
    insertion = first + sum(counts)
    if register_actor:
        dependency_entries[4*insertion:4*insertion] = struct.pack('<i', count+1)
        struct.pack_into('<I', dependency_headers, 20*level+12, counts[2]+1)
        for i in range(count):
            start = struct.unpack_from('<i', dependency_headers, 20*i)[0]
            if start >= insertion:
                struct.pack_into('<i', dependency_headers, 20*i, start+1)
    for donor_index in (9,42,46):
        start, *counts = struct.unpack_from('<i4I', donor, 8168+20*donor_index)
        refs = struct.unpack_from(f'<{sum(counts)}i', donor, 9188+4*start)
        refs = [remapped_exports[ref-1]+1 if ref>0 else remapped_imports[ref] for ref in refs]
        dependency_headers.extend(struct.pack('<i4I',len(dependency_entries)//4,*counts))
        dependency_entries.extend(struct.pack(f'<{len(refs)}i',*refs))

    output = bytearray(target[:60] + names_bytes + struct.pack('<Q', padding) + bytes(padding) + bulk_map)
    for offset, segment in zip((24,28,32,36,40,44,48),
            (hashes,imports,exports,bundle_data,dependency_headers,dependency_entries,package_data)):
        struct.pack_into('<I',output,offset,len(output))
        if offset == 36:
            struct.pack_into('<II',output,52,len(output),len(output))
        output.extend(segment)
    struct.pack_into('<I',output,4,len(output))
    output.extend(body + target[-4:])
    destination = ROOT / ('runtime/stables-sky-3637' if register_actor else 'runtime/stables-sky-3640')
    destination.mkdir(exist_ok=True)
    (destination / 'Ruins_Stables_02_A.umap').write_bytes(output)
    print(hashlib.sha256(output).hexdigest())


if __name__ == '__main__':
    build(register_actor='--without-level-registration' not in sys.argv)




