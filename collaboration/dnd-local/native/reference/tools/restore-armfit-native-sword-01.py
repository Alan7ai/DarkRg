"""Append the original Footman sword section to the verified NativeFacing01 mesh."""
import hashlib
import json
import math
import runpy
import shutil
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BRANCH = ROOT / 'research/deepseek-model-branch'
SOURCE = BRANCH / 'ArmFitFootmanOverlay-NativeFacing01'
OUTPUT = BRANCH / 'ArmFitFootmanOverlay-NativeSword01'
DONOR = ROOT / 'research/evidence/SK_SkeletonFootman-zen-header-study-20261028.bin'
STEM = 'pakchunk3649-Windows_P'
MESH = '074f2417b0d5ef0900000001'
STORE = '5e726d9a7200c6ef00000006'
SWORD_ID = 4442790714840288169
SWORD_HASH = 3007266497275683883
SWORD_VERTICES = 280
SWORD_TRIANGLES = 328


def sha(data):
    return hashlib.sha256(data).hexdigest()


def number(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def name_batch(entries, version):
    strings = [name.encode('ascii') for name, _ in entries]
    return (struct.pack('<IIQ', len(entries), sum(map(len, strings)), version)
            + b''.join(digest for _, digest in entries)
            + b''.join(struct.pack('>H', len(name)) for name in strings)
            + b''.join(strings))


def fields(data, index, position, vertices):
    """Return the five array payloads and vertex-buffer boundaries for these two cooks."""
    index_count = number(data, index + 5)
    assert data[index - 2:index + 5] == b'\x05\0\x02\x02\0\0\0'
    assert index + 9 + 2 * index_count == position - 16
    assert struct.unpack_from('<4I', data, position - 16) == (12, vertices, 12, vertices)
    position_end = position + 12 * vertices
    tangent = position_end + 26
    assert struct.unpack_from('<2s6I', data, position_end) == (b'\x05\0', 1, vertices, 0, 0, 8, vertices)
    tangent_end = tangent + 8 * vertices
    assert struct.unpack_from('<2I', data, tangent_end) == (4, vertices)
    uv = tangent_end + 8
    skin_header = uv + 4 * vertices
    assert struct.unpack_from('<2s8I', data, skin_header) == (
        b'\x05\0', 0, 4, 4 * vertices, vertices, 0, 0, 1, 8 * vertices)
    skin = skin_header + 34
    skin_end = skin + 8 * vertices
    assert struct.unpack_from('<2s3I', data, skin_end) == (b'\x05\0', 0, 4, 0)
    color_header = skin_end + 14
    assert struct.unpack_from('<2s4I', data, color_header) == (b'\x05\0', 4, vertices, 4, vertices)
    color = color_header + 18
    color_end = color + 4 * vertices
    streamed_end = index - 2 + number(data, index - 10)
    assert streamed_end - color_end == 54
    return (index_count, (position, tangent, uv, skin, color), color_end, streamed_end)


def read_sections(data, count_offset):
    offset = count_offset + 4
    sections = []
    for _ in range(number(data, count_offset)):
        flags, material, index, triangles, tangent, mask, shadow, ray, vertex, cloth = struct.unpack_from(
            '<2sHIIIBIIII', data, offset)
        assert (flags, tangent, mask, shadow, ray, cloth) == (b'\x05\x01', 0, 3, 1, 1, 0)
        bone_count = number(data, offset + 33)
        bones = struct.unpack_from(f'<{bone_count}H', data, offset + 37)
        end = offset + 37 + 2 * bone_count
        vertices, influences, cloth_index, guid, cloth_lod, disabled = struct.unpack_from('<IIH16siI', data, end)
        assert (cloth_index, guid, cloth_lod, disabled) == (65535, bytes(16), -1, 0)
        assert 1 <= influences <= 4
        end += 34
        sections.append((material, index, triangles, vertex, vertices, bones, data[offset:end]))
        offset = end
    return sections, offset


def render_data(old, stock, bone):
    index, position, vertices = 19638, 573727, 63647
    stock_index, stock_position, stock_vertices = 12116, 196893, 21014
    old_count, old_starts, old_color_end, streamed_end = fields(old, index, position, vertices)
    _, stock_starts, _, _ = fields(stock, stock_index, stock_position, stock_vertices)
    stock_sections, _ = read_sections(stock, 11667)
    sword = stock_sections[0]
    assert sword[:6] == (0, 0, SWORD_TRIANGLES, 0, SWORD_VERTICES, (55,))
    sections, active = read_sections(old, 18656)
    assert len(sections) == 10 and [s[0] for s in sections] == list(range(10))
    assert sum(s[2] for s in sections) * 3 == old_count
    assert sum(s[4] for s in sections) == vertices
    section = bytearray(sword[6])
    struct.pack_into('<HI', section, 2, len(sections), old_count)
    struct.pack_into('<I', section, 25, vertices)
    struct.pack_into('<H', section, 37, bone)
    active_count = number(old, active)
    assert active + 4 + 2 * active_count == index - 10
    active_bones = set(struct.unpack_from(f'<{active_count}H', old, active + 4))
    required = 18496
    assert number(old, required) == 78 and struct.unpack_from('<78H', old, required + 4) == tuple(range(78))
    ancestors = set()
    while bone >= 0:
        ancestors.add(bone)
        bone = struct.unpack_from('<i', old, 10358 + 12 * bone + 8)[0]
    active_bones |= ancestors
    active_data = struct.pack(f'<I{len(active_bones)}H', len(active_bones), *sorted(active_bones))

    # Each of the original 280 sword vertices has exactly one full influence on r_fk.
    weight_offset = stock_starts[3]
    assert stock[weight_offset:weight_offset + 8 * SWORD_VERTICES] == bytes.fromhex('00000000ff000000') * SWORD_VERTICES
    sword_index_count = 3 * SWORD_TRIANGLES
    sword_indices = struct.unpack_from(f'<{sword_index_count}H', stock, stock_index + 9)
    assert set(sword_indices) == set(range(SWORD_VERTICES))
    new_vertices = vertices + SWORD_VERTICES
    new_count = old_count + sword_index_count
    assert new_vertices <= 65535
    buffers = bytearray(old[index - 2:index + 5] + struct.pack('<I', new_count)
                        + old[index + 9:position - 16]
                        + struct.pack(f'<{sword_index_count}H', *(vertices + i for i in sword_indices)))
    headers = (
        struct.pack('<4I', 12, new_vertices, 12, new_vertices),
        struct.pack('<2s6I', b'\x05\0', 1, new_vertices, 0, 0, 8, new_vertices),
        struct.pack('<2I', 4, new_vertices),
        struct.pack('<2s8I', b'\x05\0', 0, 4, 4 * new_vertices, new_vertices, 0, 0, 1, 8 * new_vertices),
        struct.pack('<2s3I2s4I', b'\x05\0', 0, 4, 0, b'\x05\0', 4, new_vertices, 4, new_vertices),
    )
    widths = (12, 8, 4, 8, 4)
    for header, width, start, donor in zip(headers, widths, old_starts, stock_starts, strict=True):
        buffers.extend(header)
        buffers.extend(old[start:start + width * vertices])
        buffers.extend(stock[donor:donor + width * SWORD_VERTICES])
    buffers.extend(old[old_color_end:streamed_end])
    assert len(buffers) == number(old, index - 10) + 2 * sword_index_count + sum(widths) * SWORD_VERTICES
    tail = bytearray(old[streamed_end:])
    assert tail[0] == 2
    assert struct.unpack_from('<16I', tail, 1) == (old_count, 1, vertices, 0, 0, 12, vertices, 4, vertices,
                                                   0, 4, 4 * vertices, vertices, 0, 0, 0)
    for offset, value in ((1, new_count), (9, new_vertices), (25, new_vertices), (33, new_vertices),
                          (45, 4 * new_vertices), (49, new_vertices)):
        struct.pack_into('<I', tail, offset, value)
    return (struct.pack('<I', len(sections) + 1) + old[18660:active] + section + active_data
            + struct.pack('<I', len(buffers)) + old[index - 6:index - 2] + buffers + tail)


def mesh_package(old, stock, decode):
    assert sha(old) == '3cd269e141eb1e823dee44d81b81bdb52fde5e781b93a95af94e7da056a94dff'
    assert sha(stock) == 'c8cacb5a32ae97b1f7604b8b99c73b9a4deb2c5cfa47cac452f860eb9f7cf18d'
    old_names, version, name_end = decode(old, 300)
    stock_names, stock_version, _ = decode(stock, 60)
    assert version == stock_version and stock_names[34][0] == 'MI_Skeleton_Sword'
    for data, names, start, count, blade, hand in ((stock, stock_names, 3899, 73, 55, 39),
                                                  (old, old_names, 10358, 78, 57, 41)):
        index, suffix, parent = struct.unpack_from('<III', data, start + 12 * blade)
        assert (names[index][0], suffix, parent) == ('r_fk', 0, hand)
        index, suffix, _ = struct.unpack_from('<III', data, start + 12 * hand)
        assert (names[index][0], suffix) == ('hand_r', 0)
    stock_poses = 3899 + 12 * 73 + 4
    old_poses = 10358 + 12 * 78 + 4
    for old_index, stock_index in ((57, 55), (41, 39)):
        assert old[old_poses + 80 * old_index:old_poses + 80 * (old_index + 1)] == (
            stock[stock_poses + 80 * stock_index:stock_poses + 80 * (stock_index + 1)])

    hdr, hashes, imports, exports, bundles, dep_headers, dep_entries, package_names = (
        number(old, field) for field in (4, 24, 28, 32, 36, 40, 44, 48))
    assert (hdr, hashes, imports, exports, bundles, dep_headers, dep_entries, package_names) == (
        6971, 5400, 5496, 5712, 5784, 5800, 5820, 5868)
    assert struct.unpack_from('<Q', stock, 1936 + 5 * 8)[0] == 0x8000000100000002
    assert struct.unpack_from('<Q', stock, 1896 + 2 * 8)[0] == SWORD_HASH
    packages, package_version, package_end = decode(old, package_names)
    stock_packages, donor_package_version, _ = decode(stock, number(stock, 48))
    assert package_version == donor_package_version and hdr - package_end == 12 * 4
    sword_package = stock_packages[1]
    assert sword_package[0].endswith('/SkeletonWeapons/Materials/MI_SKeleton_Sword')
    sword_import_index = (exports - imports) // 8
    sword_import = (2 << 62) | (len(packages) << 32) | ((imports - hashes) // 8)
    sword_ref = -sword_import_index - 1
    dependencies = bytearray(old[dep_headers:package_names])
    assert struct.unpack_from('<i4I', dependencies) == (0, 0, 0, 11, 1)
    struct.pack_into('<I', dependencies, 12, 12)
    dependencies[-4:-4] = struct.pack('<i', sword_ref)

    # Add one native slot, preserving all ten existing material records.
    assert number(old, 9910) == 10 and number(stock, 3759) == 3
    assert struct.unpack_from('<iII', stock, 3763) == (-6, 34, 0)
    slot = struct.pack('<iI', sword_ref, len(old_names)) + stock[3771:3807]
    assert len(slot) == 44
    payload = (bytearray(old[hdr:9910]) + struct.pack('<I', 11) + old[9914:10354] + slot
               + old[10354:18656] + render_data(old, stock, 57))
    # The sword extends the +Y edge of the original DS bounds.
    points = list(struct.iter_unpack('<3f', old[573727:573727 + 63647 * 12]))
    points.extend(struct.iter_unpack('<3f', stock[196893:196893 + SWORD_VERTICES * 12]))
    mins, maxs = [min(axis) for axis in zip(*points)], [max(axis) for axis in zip(*points)]
    center = [(a + b) / 2 for a, b in zip(mins, maxs)]
    extent = [(b - a) / 2 for a, b in zip(mins, maxs)]
    radius = max(math.dist(point, center) for point in points)
    struct.pack_into('<7d', payload, 9854 - hdr, *center, *extent, radius)

    local_names = name_batch(old_names + [stock_names[34]], version)
    local_end = 300 + len(local_names)
    padding = (-local_end) % 8
    base = old[:300] + local_names + struct.pack('<Q', padding) + bytes(padding)
    old_bulk_start = name_end + 8 + ((-name_end) % 8)
    delta = len(base) - old_bulk_start
    export_data = bytearray(old[exports:dep_headers])
    assert struct.unpack_from('<2Q', export_data) == (0, len(old) - hdr - 4)
    assert payload[-4:] == old[-4:] == b'\xc1\x83\x2a\x9e'
    struct.pack_into('<Q', export_data, 8, len(payload) - 4)
    new_header = bytearray(base + old[old_bulk_start:imports] + struct.pack('<Q', SWORD_HASH)
                           + old[imports:exports] + struct.pack('<Q', sword_import)
                           + export_data + dependencies + name_batch(packages + [sword_package], package_version)
                           + old[package_end:hdr] + bytes(4))
    offsets = {4: len(new_header), 24: hashes + delta, 28: imports + delta + 8,
               32: exports + delta + 16, 36: bundles + delta + 16, 40: dep_headers + delta + 16,
               44: dep_entries + delta + 16, 48: package_names + delta + 20,
               292: bundles + delta + 16, 296: bundles + delta + 16}
    for field, value in offsets.items():
        struct.pack_into('<I', new_header, field, value)
    assert (offsets[36] - offsets[32], offsets[40] - offsets[36], offsets[44] - offsets[40]) == (72, 16, 20)
    assert offsets[28] % 8 == offsets[32] % 8 == 0
    assert decode(new_header, 300)[0] == old_names + [stock_names[34]]
    assert decode(new_header, offsets[48])[0] == packages + [sword_package]
    return bytes(new_header + payload)


def container_store(old):
    signature, version, _, count = struct.unpack_from('<IIQI', old)
    assert (signature, version, count) == (0x496F436E, 5, 24)
    ids_end = 20 + 8 * count
    ids = struct.unpack_from(f'<{count}Q', old, 20)
    start = ids_end + 4
    end = start + number(old, ids_end)
    rows = [start + 16 * i for i in range(count)]
    mesh_row = rows[ids.index(int.from_bytes(bytes.fromhex(MESH[:16]), 'little'))]
    import_count, import_offset = struct.unpack_from('<2I', old, mesh_row)
    assert import_count == 12 and old[end + 36:] == bytes(4)
    append_at = mesh_row + import_offset + 8 * import_count
    assert SWORD_ID not in struct.unpack_from(f'<{import_count}Q', old, mesh_row + import_offset)
    patched = bytearray(old)
    for row in rows:
        for view in (row, row + 8):
            n, offset = struct.unpack_from('<2I', old, view)
            if n and view + offset >= append_at:
                struct.pack_into('<I', patched, view + 4, offset + 8)
    struct.pack_into('<I', patched, mesh_row, import_count + 1)
    struct.pack_into('<I', patched, ids_end, end - start + 8)
    assert struct.unpack_from('<2Q', old, end + 20) == (end + 36, 4)
    struct.pack_into('<Q', patched, end + 20, end + 44)
    return bytes(patched[:append_at] + struct.pack('<Q', SWORD_ID) + patched[append_at:])


def main():
    decode = runpy.run_path(str(ROOT / 'tools/build-stables-sky-3635.py'))['decode']
    source = SOURCE / 'readback'
    old_mesh = (source / 'chunks' / MESH).read_bytes()
    donor = DONOR.read_bytes()
    changes = {MESH: mesh_package(old_mesh, donor, decode),
               STORE: container_store((source / 'chunks' / STORE).read_bytes())}
    OUTPUT.mkdir()
    raw, readback = OUTPUT / 'raw', OUTPUT / 'readback'
    shutil.copytree(source, raw)
    for name, data in changes.items():
        (raw / 'chunks' / name).write_bytes(data)
    retoc = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
    toc = OUTPUT / (STEM + '.utoc')
    with (OUTPUT / 'build.log').open('w', encoding='utf-8') as log:
        for cmd in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, readback)):
            subprocess.run([retoc, *cmd], check=True, stdout=log, stderr=subprocess.STDOUT)
    chunks = {p.name for p in (source / 'chunks').iterdir()}
    assert chunks == {p.name for p in (readback / 'chunks').iterdir()}
    for name in chunks:
        expected = changes.get(name, (source / 'chunks' / name).read_bytes())
        assert (readback / 'chunks' / name).read_bytes() == expected, name
    assert json.loads((source / 'manifest.json').read_text()) == json.loads((readback / 'manifest.json').read_text())
    shutil.copyfile(SOURCE / (STEM + '.pak'), OUTPUT / (STEM + '.pak'))
    hashes = [{'File': path.name, 'Hash': sha(path.read_bytes()).upper()} for path in sorted(OUTPUT.glob(STEM + '.*'))]
    (OUTPUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2) + '\n')
    report = {'donorMeshSHA256': sha(donor), 'baselineMeshSHA256': sha(old_mesh),
              'changedChunks': {name: sha(data) for name, data in changes.items()},
              'unchangedChunks': len(chunks) - len(changes), 'swordMaterialPackageId': SWORD_ID,
              'sourceSection': 0, 'destinationSection': 10, 'swordVertices': SWORD_VERTICES,
              'swordTriangles': SWORD_TRIANGLES, 'swordBone': 'r_fk', 'deployed': False}
    (OUTPUT / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
