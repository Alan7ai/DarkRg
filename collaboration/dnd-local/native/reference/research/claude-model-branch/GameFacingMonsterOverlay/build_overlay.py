"""Create the Claude GameFacing Swordman overlay from the new SM6 Zen readback."""
import hashlib
import json
import math
import runpy
import shutil
import struct as s
import subprocess
from pathlib import Path


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
EVIDENCE = ROOT / 'research/evidence'
SOURCE = OUT / 'fresh-cook-zen/named/readback-named'
STEM = 'pakchunk3672-Windows_1_P'
BRANCH = OUT.parent
NATIVE = '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSwordman'
COMMON = NATIVE + '/BP_SkeletonSwordman_Common'
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
SHADER_HASH_SIZE = 8  # UE 5.8 FShaderHash contains one uint64.
ZEN = runpy.run_path(str(ROOT / 'tools/build-stables-sky-3635.py'))
WEAPON = runpy.run_path(str(ROOT / 'tools/restore-armfit-native-sword-01.py'))
BIND = runpy.run_path(str(ROOT / 'tools/rebind-deepseek-armfit-native-pose-01.py'))
SKELETON = runpy.run_path(str(ROOT / 'tools/repair-deepseek-armfit-footman-bone-names-03.py'))['skeleton']
decode, batch = ZEN['decode'], ZEN['batch']


def number(data, offset):
    return s.unpack_from('<I', data, offset)[0]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_native(name):
    return (EVIDENCE / f'{name}-zen-header-study-20261028.bin').read_bytes()


def imported_package(data, slot):
    h, i, e = s.unpack_from('<3I', data, 24)
    ref, = {ref & 0xffffffff for ref in s.unpack_from(f'<{(e - i) // 8}Q', data, i)
            if ref >> 62 == 2 and (ref >> 32) & 0x3fffffff == slot}
    return h + 8 * ref


def package_names(data):
    return decode(data, number(data, 48))


def replace_package(data, packages, suffix, entry, donor, donor_slot):
    slot, = [i for i, (name, _) in enumerate(packages) if name.endswith(suffix)]
    packages[slot] = entry
    offset = imported_package(data, slot)
    data[offset:offset + 8] = donor[donor_slot:donor_slot + 8]


def export_hash(data, name, local_offset):
    entries, _, _ = decode(data, local_offset)
    start, end = s.unpack_from('<2I', data, 32)
    offset, = [i for i in range(start, end, 72)
               if entries[number(data, i + 16)][0] == name]
    value, = s.unpack_from('<Q', data, offset + 56)
    assert value
    return value, offset


def add_sword_render_data(mesh, native, extra_bone_index):
    old_vertices, stock_vertices = 52065, 21826
    old_index, old_position = 16882, 255047
    stock_index, stock_position = 12376, 205409
    old_count, old_starts, color_end, stream_end = WEAPON['fields'](
        mesh, old_index, old_position, old_vertices)
    stock_position_end = stock_position + 12 * stock_vertices
    assert s.unpack_from('<4I', native, stock_position - 16) == (
        12, stock_vertices, 12, stock_vertices)
    assert s.unpack_from('<2s6I', native, stock_position_end) == (
        b'\x05\0', 3, stock_vertices, 0, 0, 8, stock_vertices)
    stock_tangents = stock_position_end + 26
    stock_uv_header = stock_tangents + 8 * stock_vertices
    assert s.unpack_from('<2I', native, stock_uv_header) == (4, 3 * stock_vertices)
    stock_uv = stock_uv_header + 8
    stock_skin_header = stock_uv + 12 * stock_vertices
    assert s.unpack_from('<2s8I', native, stock_skin_header) == (
        b'\x05\0', 0, 4, 4 * stock_vertices, stock_vertices, 0, 0, 1, 8 * stock_vertices)
    stock_skin = stock_skin_header + 34
    stock_sections, _ = WEAPON['read_sections'](native, 11925)
    sword = stock_sections[0]
    assert sword[:6] == (0, 0, 1704, 0, 1138, (53,))
    vertices, triangles = sword[4], sword[2]
    assert native[stock_skin:stock_skin + 8 * vertices] == bytes.fromhex('00000000ff000000') * vertices
    sword_indices = s.unpack_from(f'<{triangles * 3}H', native, stock_index + 9)
    assert set(sword_indices) == set(range(vertices))

    sections_at = 16719
    sections, active_at = WEAPON['read_sections'](mesh, sections_at)
    assert len(sections) == 1 and sections[0][:5] == (0, 0, old_count // 3, 0, old_vertices)
    assert extra_bone_index not in sections[0][5]
    active_count = number(mesh, active_at)
    assert active_at + 4 + 2 * active_count == old_index - 10
    active = set(s.unpack_from(f'<{active_count}H', mesh, active_at + 4))
    bone = 53
    while bone >= 0:
        active.add(bone)
        bone, = s.unpack_from('<i', mesh, 8633 + 12 * bone + 8)
    active_data = s.pack(f'<I{len(active)}H', len(active), *sorted(active))
    section = bytearray(sword[6])
    s.pack_into('<HI', section, 2, 1, old_count)
    s.pack_into('<I', section, 25, old_vertices)
    new_count, new_vertices = old_count + len(sword_indices), old_vertices + vertices
    assert new_vertices <= 65535

    # The body reads UV0. Keep every original weapon UV and pad the body's two extra channels.
    body_uv = mesh[old_starts[2]:old_starts[2] + 4 * old_vertices]
    uv = b''.join(body_uv[i:i + 4] + bytes(8) for i in range(0, len(body_uv), 4))
    # The fresh Claude body's toes point toward -X. The native Swordman points
    # toward +Y, and the stock sword is already in that component space.
    source_positions = mesh[old_starts[0]:old_starts[0] + 12 * old_vertices]
    body_positions = b''.join(s.pack('<3f', y, -x, z)
                              for x, y, z in s.iter_unpack('<3f', source_positions))
    positions = body_positions + native[stock_position:stock_position + 12 * vertices]
    body_tangents = bytearray(mesh[old_starts[1]:old_starts[1] + 8 * old_vertices])
    for offset in range(0, len(body_tangents), 4):
        x, y = s.unpack_from('<2b', body_tangents, offset)
        assert x != -128
        s.pack_into('<2b', body_tangents, offset, y, -x)
    tangents = body_tangents + native[stock_tangents:stock_tangents + 8 * vertices]
    weights = (mesh[old_starts[3]:old_starts[3] + 8 * old_vertices]
               + native[stock_skin:stock_skin + 8 * vertices])
    stock_colors_header = stock_skin + 8 * stock_vertices + 14
    assert s.unpack_from('<2s4I', native, stock_colors_header) == (
        b'\x05\0', 4, stock_vertices, 4, stock_vertices)
    stock_colors = stock_colors_header + 18
    colors = mesh[old_starts[4]:color_end] + native[stock_colors:stock_colors + 4 * vertices]
    stream = b''.join((
        mesh[old_index - 2:old_index + 5], s.pack('<I', new_count),
        mesh[old_index + 9:old_position - 16],
        s.pack(f'<{len(sword_indices)}H', *(old_vertices + i for i in sword_indices)),
        s.pack('<4I', 12, new_vertices, 12, new_vertices), positions,
        s.pack('<2s6I', b'\x05\0', 3, new_vertices, 0, 0, 8, new_vertices), tangents,
        s.pack('<2I', 4, 3 * new_vertices), uv, native[stock_uv:stock_uv + 12 * vertices],
        s.pack('<2s8I', b'\x05\0', 0, 4, 4 * new_vertices, new_vertices, 0, 0, 1, 8 * new_vertices),
        weights, s.pack('<2s3I2s4I', b'\x05\0', 0, 4, 0, b'\x05\0', 4, new_vertices, 4, new_vertices),
        colors, mesh[color_end:stream_end],
    ))
    tail = bytearray(mesh[stream_end:])
    assert tail[0] == 2
    assert s.unpack_from('<16I', tail, 1) == (old_count, 1, old_vertices, 0, 0, 12, old_vertices,
                                             4, old_vertices, 0, 4, 4 * old_vertices, old_vertices, 0, 0, 0)
    for offset, value in ((1, new_count), (5, 3), (9, new_vertices), (25, new_vertices),
                          (33, new_vertices), (45, 4 * new_vertices), (49, new_vertices)):
        s.pack_into('<I', tail, offset, value)
    prefix = (s.pack('<I', len(sections) + 1) + mesh[sections_at + 4:active_at]
              + section + active_data)
    stream_record = s.pack('<I', len(stream)) + mesh[old_index - 6:old_index - 2]
    combined = prefix + stream_record + stream + tail
    points = list(s.iter_unpack('<3f', positions))
    minimum, maximum = [list(fn(axis) for axis in zip(*points)) for fn in (min, max)]
    center = [(a + b) / 2 for a, b in zip(minimum, maximum)]
    extent = [(b - a) / 2 for a, b in zip(minimum, maximum)]
    radius = max(math.dist(point, center) for point in points)
    return combined, 16719, len(prefix) + len(stream_record), len(stream), (center + extent + [radius])


def patch_mesh(source, native, mesh_name):
    mesh = bytearray(source)
    hdr, hashes, imports, exports, bundles, dep_headers, dep_entries, pkg_at = (
        number(mesh, field) for field in (4, 24, 28, 32, 36, 40, 44, 48))
    local, name_version, name_end = decode(mesh, 300)
    stock_local, stock_name_version, _ = decode(native, 60)
    packages, package_version, package_end = package_names(mesh)
    stock_packages, stock_package_version, _ = package_names(native)
    assert name_version == stock_name_version and package_version == stock_package_version
    for suffix in ('_Skeleton', '_PhysicsAsset'):
        stock_slot, = [i for i, (name, _) in enumerate(stock_packages) if name.endswith(suffix)]
        replace_package(mesh, packages, suffix, stock_packages[stock_slot], native,
                        imported_package(native, stock_slot))
    sword_slot, = [i for i, (name, _) in enumerate(stock_packages) if name.endswith('/MI_SKeleton_Zweihander')]
    material_hash_offset = imported_package(native, sword_slot)
    material_hash, = s.unpack_from('<Q', native, material_hash_offset)
    sword_ref = -((exports - imports) // 8) - 1
    sword_import = (2 << 62) | (len(packages) << 32) | ((imports - hashes) // 8)
    packages.append(stock_packages[sword_slot])

    graph, poses = BIND['records'](mesh, 300, 8633, 76, decode, SKELETON)
    stock_graph, stock_poses = BIND['records'](native, 60, 3945, 75, decode, SKELETON)
    assert set(graph) - set(stock_graph) == {'Point002'}
    assert all(graph[k] == p for k, p in stock_graph.items())
    assert graph['weapon_r001'] == 'hand_r'
    assert 'Point002' not in set(stock_graph.values())
    extra_bone_index = list(graph).index('Point002')
    for name, offset in stock_poses.items():
        mesh[poses[name]:poses[name] + 80] = native[offset:offset + 80]
    residual = BIND['bind_identity'](mesh, graph, poses)

    native_slot_offset = 3809
    material_ref, slot_name, suffix = s.unpack_from('<iII', native, native_slot_offset)
    assert (slot_name, suffix) == (36, 0)
    assert stock_local[slot_name][0] == 'MI_Skeleton_Zweihander'
    native_import = number(native, 28) + 8 * (-material_ref - 1)
    assert s.unpack_from('<Q', native, native_import)[0] == (
        (2 << 62) | (sword_slot << 32) | ((material_hash_offset - number(native, 24)) // 8))
    slot = s.pack('<iI', sword_ref, len(local)) + native[native_slot_offset + 8:native_slot_offset + 44]
    local.append(stock_local[slot_name])
    assert number(mesh, 8581) == 1
    render, section_at, prefix_size, stream_size, bounds = add_sword_render_data(mesh, native, extra_bone_index)
    new_body = bytearray(mesh[hdr:8581] + s.pack('<I', 2) + mesh[8585:8629] + slot
                         + mesh[8629:section_at] + render)
    s.pack_into('<7d', new_body, 8525 - hdr, *bounds)

    new_local = batch(local, name_version)
    padding = (-(300 + len(new_local))) % 8
    base = mesh[:300] + new_local + s.pack('<Q', padding) + bytes(padding)
    bulk_start = name_end + 8 + ((-name_end) % 8)
    bulk = bytearray(mesh[bulk_start:hashes])
    assert len(bulk) == 72 and s.unpack_from('<Q', bulk)[0] == 64
    first, second = 8, 40
    old_stream = 16882 - 2 - hdr
    old_stream_size = number(source, 16882 - 10)
    assert s.unpack_from('<4Q', bulk, first) == (old_stream, 2**64 - 1, old_stream_size, 72)
    old_empty, sentinel, empty_size, flags = s.unpack_from('<4Q', bulk, second)
    empty_gap = old_empty - old_stream - old_stream_size
    assert (sentinel, empty_size, flags) == (2**64 - 1, 0, 0) and empty_gap == 103
    new_stream = section_at - hdr + len(slot) + prefix_size
    s.pack_into('<Q', bulk, first, new_stream)
    s.pack_into('<Q', bulk, first + 16, stream_size)
    s.pack_into('<Q', bulk, second, new_stream + stream_size + empty_gap)
    assert new_body[new_stream:new_stream + 2] == b'\x05\0'

    delta = len(base) - bulk_start
    export_data = bytearray(mesh[exports:dep_headers])
    assert s.unpack_from('<2Q', export_data) == (0, len(mesh) - hdr - 4)
    assert new_body[-4:] == mesh[-4:]
    s.pack_into('<Q', export_data, 8, len(new_body) - 4)
    dep_data = bytearray(mesh[dep_headers:pkg_at])
    assert s.unpack_from('<5I', dep_data) == (0, 0, 0, 2, 1)
    s.pack_into('<I', dep_data, 12, 3)
    dep_data[-4:-4] = s.pack('<i', sword_ref)
    package_suffix = mesh[package_end:hdr]
    assert package_suffix == bytes(12)
    new_hdr = bytearray(base + bulk + mesh[hashes:imports] + s.pack('<Q', material_hash)
                        + mesh[imports:exports] + s.pack('<Q', sword_import)
                        + export_data + dep_data + batch(packages, package_version)
                        + package_suffix + bytes(4))
    for at, offset in {4: len(new_hdr), 24: hashes + delta, 28: imports + delta + 8,
                       32: exports + delta + 16, 36: bundles + delta + 16,
                       40: dep_headers + delta + 16, 44: dep_entries + delta + 16,
                       48: pkg_at + delta + 20, 292: bundles + delta + 16,
                       296: bundles + delta + 16}.items():
        s.pack_into('<I', new_hdr, at, offset)
    result = bytes(new_hdr + new_body)
    assert package_names(result)[0] == packages
    assert export_hash(result, mesh_name, 300)[0] == export_hash(source, mesh_name, 300)[0]
    check_graph, check_poses = BIND['records'](
        result, 300, len(new_hdr) + 8633 - hdr + len(slot), 76, decode, SKELETON)
    assert check_graph == graph
    assert all(result[check_poses[k]:check_poses[k] + 80] == native[p:p + 80] for k, p in stock_poses.items())
    return result, {'refposeMaxInverseResidual': residual, 'nativeCommonBones': 75,
                    'extraBone': 'Point002', 'swordVertices': 1138, 'swordTriangles': 1704,
                    'swordBone': 'weapon_r001', 'swordMaterialPublicHash': hex(material_hash),
                    'bodyGeometryTransform': '(x, y, z) -> (y, -x, z)',
                    'bulkOffset': new_stream, 'bulkSize': stream_size}


def patch_blueprint(bp, native, mesh, mesh_path, mesh_name):
    before = bytes(bp)
    packages, version, end = package_names(bp)
    pkg_at, hdr = number(bp, 48), number(bp, 4)
    assert bp[end:hdr] == bytes(4 * len(packages))
    stock_slot, = [i for i, (name, _) in enumerate(packages) if name.endswith('/Meshes/SK_Skeletonswordman')]
    mesh_names, _, _ = decode(mesh, 300)
    entry, = [value for value in mesh_names if value[0] == mesh_path]
    stock_ref = imported_package(bp, stock_slot)
    assert s.unpack_from('<Q', bp, stock_ref)[0] == export_hash(native, 'SK_Skeletonswordman', 60)[0]
    public_hash, _ = export_hash(mesh, mesh_name, 300)
    s.pack_into('<Q', bp, stock_ref, public_hash)
    packages[stock_slot] = entry
    names = batch(packages, version)
    s.pack_into('<I', bp, 4, pkg_at + len(names) + 4 * len(packages))
    output = bytes(bp[:pkg_at] + names + bp[end:])
    assert output[number(output, 4):] == before[hdr:]
    assert output[number(output, 28):pkg_at] == before[number(before, 28):pkg_at]
    return output


def store_records(store):
    sig, version, _, count = s.unpack_from('<IIQI', store)
    assert sig == 0x496f436e and version == 5
    start = 24 + 8 * count
    end = start + number(store, start - 4)
    records = {}
    for index, key in enumerate(s.unpack_from(f'<{count}Q', store, 20)):
        row = start + 16 * index
        size, off, extra, extra_off = s.unpack_from('<4I', store, row)
        dep_start = row + off
        extra_start = row + 8 + extra_off
        first_data = start + 16 * count
        assert not size or (dep_start % 8 == 0 and first_data <= dep_start <= end - 8 * size)
        assert not extra or (
            extra_start % 8 == 0 and first_data <= extra_start <= end - SHADER_HASH_SIZE * extra)
        records[key] = (s.unpack_from(f'<{size}Q', store, dep_start),
                        store[extra_start:extra_start + SHADER_HASH_SIZE * extra])
    assert len(store[end:]) == 40
    assert s.unpack_from('<2Q', store, end + 20) == (end + 36, 4)
    return records, store[:16], store[end:]


def make_store(records, prefix, suffix):
    keys = sorted(records)
    entries = bytearray(16 * len(keys))
    for index, key in enumerate(keys):
        row = index * 16
        deps, shaders = records[key]
        assert len(shaders) % SHADER_HASH_SIZE == 0
        s.pack_into('<4I', entries, row, len(deps), len(entries) - row if deps else 0,
                    len(shaders) // SHADER_HASH_SIZE,
                    len(entries) + 8 * len(deps) - row - 8 if shaders else 0)
        entries.extend(s.pack(f'<{len(deps)}Q', *deps))
        entries.extend(shaders)
    base = prefix + s.pack(f'<I{len(keys)}QI', len(keys), *keys, len(entries)) + entries
    end = bytearray(suffix)
    s.pack_into('<Q', end, 20, len(base) + 36)
    return bytes(base + end)


def ids(names, filename):
    request = OUT / filename
    request.write_text(json.dumps(names, indent=2), encoding='utf-8')
    process = subprocess.check_output([
        ROOT / 'tools/dotnet10/dotnet.exe',
        ROOT / 'tools/DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll',
        f'--package-id-list={request}',
    ])
    return json.loads(process.splitlines()[-1])


def main():
    raw = OUT / 'raw'
    readback = OUT / 'readback'
    manifest = json.loads((SOURCE / 'manifest.json').read_text())
    paths = manifest['chunk_paths']
    mesh_id, = [key for key, path in paths.items() if path.endswith('/SkeletalMeshes/ClaudeGameFacing.uasset')]
    shader_id, = [key for key, path in paths.items() if path.endswith(
        '/ShaderArchive-DungeonCrawler_Chunk3672-PCD3D_SM6-PCD3D_SM6.ushaderbytecode')]
    assert shader_id == '094e739056ca0fcb00000008'
    store_id, = [f.name for f in (SOURCE / 'chunks').glob('*00000006')]
    mesh_path = '/Game/' + paths[mesh_id].split('/Content/', 1)[1].removesuffix('.uasset')
    mesh_name = mesh_path.rsplit('/', 1)[1]
    mesh_source = (SOURCE / 'chunks' / mesh_id).read_bytes()
    native = load_native('SK_Skeletonswordman')
    mesh, facts = patch_mesh(mesh_source, native, mesh_name)
    bp_source = load_native('BP_SkeletonSwordman_Common')
    bp = patch_blueprint(bytearray(bp_source), native, mesh, mesh_path, mesh_name)
    bp_package, *bp_deps = ids([COMMON, *(n for n, _ in package_names(bp)[0])], 'blueprint-package-names.json')
    mesh_package, *mesh_deps = ids([mesh_path, *(n for n, _ in package_names(mesh)[0])], 'mesh-package-names.json')
    assert s.pack('<Q', mesh_package).hex() + '00000001' == mesh_id
    bp_id = s.pack('<Q', bp_package).hex() + '00000001'
    fake = load_native('BP_SkeletonSwordmanFromFakeDeath_Common')
    fake_packages = [n for n, _ in package_names(fake)[0]]
    fake_parent_slot = fake_packages.index(COMMON)
    _, subclass_export = export_hash(fake, 'BP_SkeletonSwordmanFromFakeDeath_Common_C', 60)
    fake_super, = s.unpack_from('<Q', fake, subclass_export + 40)
    assert fake_super >> 62 == 2 and (fake_super >> 32) & 0x3fffffff == fake_parent_slot
    fake_parent_hash, = s.unpack_from('<Q', fake, number(fake, 24) + 8 * (fake_super & 0xffffffff))
    assert fake_parent_hash == export_hash(bp, 'BP_SkeletonSwordman_Common_C', 60)[0]
    assert NATIVE + '/Animations/ABP_SkeletonSwordmanFromFakeDeath' in fake_packages
    assert all('/Meshes/' not in name for name in fake_packages)
    native_abp = NATIVE + '/Animations/ABP_SkeletonSwordman'
    assert native_abp in [n for n, _ in package_names(bp)[0]]
    store_source = (SOURCE / 'chunks' / store_id).read_bytes()
    records, prefix, suffix = store_records(store_source)
    assert len(records) == 5 and bp_package not in records
    assert not records[mesh_package][1]
    material_id, material_path = next((key, path) for key, path in paths.items() if '/Materials/' in path)
    material_key = int.from_bytes(bytes.fromhex(material_id[:16]), 'little')
    material_package = '/Game/' + material_path.split('/Content/', 1)[1].removesuffix('.uasset')
    asset_info = BRANCH / ('Saved/CookedGameFacing/Windows/Claude/Content/'
                          'ShaderAssetInfo-Claude-PCD3D_SM6-PCD3D_SM6.assetinfo.json')
    material_hashes = b''.join(int(row['ShaderMapHash'], 16).to_bytes(SHADER_HASH_SIZE, 'little')
                               for row in json.loads(asset_info.read_text())['ShaderCodeToAssets']
                               if material_package in row['Assets'])
    assert len(material_hashes) == SHADER_HASH_SIZE
    assert records[material_key][1] == material_hashes
    records[mesh_package] = (tuple(mesh_deps), records[mesh_package][1])
    records[bp_package] = (tuple(bp_deps), b'')
    remove = {key for key, path in paths.items() if path.endswith(('_Skeleton.uasset', '_PhysicsAsset.uasset'))}
    assert len(remove) == 2
    for key in remove:
        del paths[key]
        del records[int.from_bytes(bytes.fromhex(key[:16]), 'little')]
    assert all(int.from_bytes(bytes.fromhex(key[:16]), 'little') not in mesh_deps for key in remove)
    paths[bp_id] = '../../../DungeonCrawler/Content/' + COMMON.removeprefix('/Game/') + '.uasset'
    updated_store = make_store(records, prefix, suffix)
    assert store_records(updated_store)[0] == records
    raw.mkdir()
    (raw / 'chunks').mkdir()
    for source in (SOURCE / 'chunks').iterdir():
        if source.name not in remove | {mesh_id, store_id}:
            shutil.copyfile(source, raw / 'chunks' / source.name)
    for key, data in ((bp_id, bp), (mesh_id, mesh), (store_id, updated_store)):
        (raw / 'chunks' / key).write_bytes(data)
    (raw / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    toc = OUT / (STEM + '.utoc')
    with (OUT / 'build.log').open('w', encoding='utf-8') as log:
        for cmd in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, readback),
                    ('info', toc)):
            subprocess.run([RETOC, *cmd], check=True, stdout=log, stderr=subprocess.STDOUT)
    assert json.loads((readback / 'manifest.json').read_text()) == manifest
    chunks = {f.name: sha(f.read_bytes()) for f in (readback / 'chunks').iterdir()}
    assert chunks == {f.name: sha(f.read_bytes()) for f in (raw / 'chunks').iterdir()}
    assert all(chunks[f.name] == sha(f.read_bytes()) for f in (SOURCE / 'chunks').iterdir()
               if f.name not in remove | {mesh_id, store_id})
    pak = OUT / (STEM + '.pak')
    shutil.copyfile(ROOT / 'research/deepseek-model-branch/ArmFitFootmanOverlay-NativeSword02/pakchunk3649-Windows_P.pak', pak)
    files = [OUT / f'{STEM}.{ext}' for ext in ('pak', 'utoc', 'ucas')]
    (OUT / 'checkpoint-hashes.json').write_text(json.dumps([
        {'File': f.name, 'Hash': sha(f.read_bytes()).upper()} for f in files
    ], indent=2), encoding='utf-8')
    report = {
        **facts, 'sourceGlbSha256': sha((BRANCH / 'ClaudeGameFacing.glb').read_bytes()),
        'meshPath': mesh_path, 'meshId': mesh_id, 'sourceMeshSha256': sha(mesh_source),
        'meshPublicHash': hex(export_hash(mesh, mesh_name, 300)[0]), 'meshSha256': chunks[mesh_id],
        'meshImports': [n for n, _ in package_names(mesh)[0]], 'meshImportIds': mesh_deps,
        'targetBlueprint': COMMON, 'blueprintId': bp_id, 'blueprintSha256': chunks[bp_id],
        'blueprintExportSha256BeforeAndAfter': sha(bp[number(bp, 4):]),
        'blueprintImports': [n for n, _ in package_names(bp)[0]], 'blueprintImportIds': bp_deps,
        'fakeDeathSuperclassHash': hex(fake_parent_hash), 'fakeDeathImports': fake_packages,
        'shaderLibraryId': shader_id, 'shaderLibrarySha256': chunks[shader_id],
        'shaderMapHashesByMaterial': {material_package: material_hashes.hex()},
        'storeChunkId': store_id, 'packageCount': len(records), 'chunkCount': len(chunks),
        'readbackSha256ByChunk': chunks,
    }
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
