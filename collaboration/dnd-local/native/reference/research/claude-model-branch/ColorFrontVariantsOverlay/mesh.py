"""Assemble fresh ColorFront body streams with the corresponding stock weapon sections."""
import math
import runpy
import struct as s
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLAUDE = runpy.run_path(str(ROOT / 'research/claude-model-branch/GameFacingMonsterOverlay/build_overlay.py'))
GPT = runpy.run_path(str(ROOT / 'research/gpt-model-branch/GameFacingMonsterOverlay/build_overlay.py'))
u32 = CLAUDE['number']
decode, batch = CLAUDE['decode'], CLAUDE['batch']
layout = GPT['layout']
sections = GPT['parse_sections']
buffers = GPT['buffers']

# Offsets verified against the new Zen outputs and the original pakchunk301 assets.
FORMATS = {
    'Claude': dict(body=(16882, 255047, 52065, 16719, 2, 1),
                   stock=(12376, 205409, 21826, 11925, 2, 3),
                   bones=(8633, 3945, 76, 75), weapon_slots=(0,), material_count=1, availability_flags=2,
                   weapon_shapes=[(0, 0, 1704, 0, 1138, (53,))]),
    'Gpt': dict(body=(17845, 672002, 67083, 17609, 4, 1),
                stock=(14705, 249228, 25958, 13851, 2, 2),
                bones=(8887, 5129, 82, 82), weapon_slots=(5, 6, 7), material_count=2, availability_flags=4,
                weapon_shapes=[(5, 108273, 2228, 24023, 1419, (26, 27, 25, 24)),
                               (6, 114957, 32, 25442, 64, (28,)),
                               (7, 115053, 732, 25506, 452, (28,))]),
}


def bone_table(data, offset, count, names):
    assert u32(data, offset - 4) == u32(data, offset + 12 * count) == count
    rows = list(s.iter_unpack('<iii', data[offset:offset + 12 * count]))
    assert all(number == 0 and -1 <= parent < i and 0 <= name < len(names)
               for i, (name, number, parent) in enumerate(rows))
    return rows, offset + 12 * count + 4


def render_data(source, native, config, graph):
    index, position, vertices, section_at, width, channels = config['body']
    si, sp, sv, ss, sw, sc = config['stock']
    count, starts, color_end, stream_end = buffers(source, index, position, vertices, width, channels)
    _, stock_starts, _, _ = buffers(native, si, sp, sv, sw, sc)
    native_sections, _ = sections(native, ss)
    weapons = [native_sections[slot] for slot in config['weapon_slots']]
    assert [part[:6] for part in weapons] == config['weapon_shapes']
    body, active = sections(source, section_at)
    assert [part[0] for part in body] == list(range(config['material_count']))
    assert sum(part[2] for part in body) * 3 == count
    assert sum(part[4] for part in body) == vertices
    active_count = u32(source, active)
    assert active + 4 + 2 * active_count == index - 10
    active_bones = set(s.unpack_from(f'<{active_count}H', source, active + 4))
    assert all(bone < len(graph) for bone in active_bones)

    p, t, uv, skin, color = starts
    # The new import already has the native component basis. Keep every body position and tangent.
    positions = bytearray(source[p:p + 12 * vertices])
    tangents = bytearray(source[t:t + 8 * vertices])
    # Keep UV0. Extra UVs match the layout of the stock weapon streams.
    uvs = bytearray(b''.join(source[i:i + 4] + bytes(4 * (sc - 1))
                             for i in range(uv, uv + 4 * vertices, 4)))
    weights = bytearray(source[skin:skin + 8 * vertices])
    colors = bytearray(source[color:color_end])
    indices = bytearray(source[index + 9:position - 16])
    render = bytearray(source[section_at + 4:active])
    new_vertices, new_count = vertices, count
    for new_slot, (_, ix, tris, v, size, bones, raw) in enumerate(weapons, len(body)):
        section = bytearray(raw)
        s.pack_into('<HI', section, 2, new_slot, new_count)
        s.pack_into('<I', section, 25, new_vertices)
        render.extend(section)
        original = s.unpack_from(f'<{3 * tris}H', native, si + 9 + 2 * ix)
        assert min(original) == v and max(original) == v + size - 1
        code = 'H' if width == 2 else 'I'
        indices.extend(s.pack(f'<{3 * tris}{code}', *(new_vertices + j - v for j in original)))
        for dest, base, stride in zip((positions, tangents, uvs, weights, colors), stock_starts,
                                      (12, 8, 4 * sc, 8, 4), strict=True):
            dest.extend(native[base + v * stride:base + (v + size) * stride])
        for bone in bones:
            while bone >= 0:
                active_bones.add(bone)
                bone = graph[bone][2]
        new_vertices += size
        new_count += 3 * tris

    assert list(map(len, (indices, positions, tangents, uvs, weights, colors))) == [
        width * new_count, 12 * new_vertices, 8 * new_vertices, 4 * sc * new_vertices,
        8 * new_vertices, 4 * new_vertices]
    stream = (s.pack('<2sBII', b'\x05\0', width, width, new_count) + indices
              + s.pack('<4I', 12, new_vertices, 12, new_vertices) + positions
              + s.pack('<2s6I', b'\x05\0', sc, new_vertices, 0, 0, 8, new_vertices) + tangents
              + s.pack('<2I', 4, sc * new_vertices) + uvs
              + s.pack('<2s8I', b'\x05\0', 0, 4, 4 * new_vertices, new_vertices, 0, 0, 1,
                       8 * new_vertices) + weights
              + s.pack('<2s3I2s4I', b'\x05\0', 0, 4, 0, b'\x05\0', 4, new_vertices, 4,
                       new_vertices) + colors + source[color_end:stream_end])
    tail = bytearray(source[stream_end:])
    assert tail[0] == config['availability_flags']
    assert s.unpack_from('<16I', tail, 1) == (count, 1, vertices, 0, 0, 12, vertices, 4, vertices,
                                             0, 4, 4 * vertices, vertices, 0, 0, 0)
    for at, value in ((1, new_count), (5, sc), (9, new_vertices), (25, new_vertices),
                      (33, new_vertices), (45, 4 * new_vertices), (49, new_vertices)):
        s.pack_into('<I', tail, at, value)
    active = s.pack(f'<I{len(active_bones)}H', len(active_bones), *sorted(active_bones))
    prefix = s.pack('<I', len(body) + len(weapons)) + render + active + s.pack('<II', len(stream), 0)
    points = list(s.iter_unpack('<3f', positions))
    axes = list(zip(*points))
    center = [(min(axis) + max(axis)) / 2 for axis in axes]
    extent = [(max(axis) - min(axis)) / 2 for axis in axes]
    bounds = center + extent + [max(math.dist(p, center) for p in points)]
    return prefix + stream + tail, len(prefix), len(stream), bounds, new_count, new_vertices


def assemble(source, native, name):
    cfg = FORMATS[name]
    h, hashes, imports, exports, bundles, dh, de, pn = layout(source)
    names, name_version, name_end = decode(source, 300)
    stock_names, stock_version, _ = decode(native, 60)
    packages, package_version, package_end = decode(source, pn)
    stock_packages, native_version, _ = decode(native, u32(native, 48))
    assert name_version == stock_version and package_version == native_version
    original_packages = list(packages)
    imported_hashes = bytearray(source[hashes:imports])
    imported_objects = bytearray(source[imports:exports])
    for suffix in ('_Skeleton', '_PhysicsAsset'):
        slot, = [i for i, (path, _) in enumerate(packages) if path.endswith(suffix)]
        donor, = [i for i, (path, _) in enumerate(stock_packages) if path.endswith(suffix)]
        packages[slot] = stock_packages[donor]
        _, ref = GPT['imported_ref'](source, None, slot)
        _, donor_ref = GPT['imported_ref'](native, None, donor)
        imported_hashes[ref - hashes:ref - hashes + 8] = native[donor_ref:donor_ref + 8]

    bone, stock_bone, count, stock_count = cfg['bones']
    graph, pose = bone_table(source, bone, count, names)
    stock_graph, stock_pose = bone_table(native, stock_bone, stock_count, stock_names)
    native_index = {stock_names[key][0].lower(): i for i, (key, _, _) in enumerate(stock_graph)}
    source_index = {names[key][0].lower(): i for i, (key, _, _) in enumerate(graph)}
    assert native_index.keys() <= source_index.keys()
    extra = [names[graph[source_index[key]][0]][0] for key in source_index.keys() - native_index.keys()]
    assert extra == (['Point002'] if name == 'Claude' else [])
    pose_data = bytearray(source[pose:pose + 80 * count])
    stock_pose_bytes = native[stock_pose:stock_pose + 80 * stock_count]
    for key, donor_index in native_index.items():
        i = source_index[key]
        local, _, parent = graph[i]
        donor, _, donor_parent = stock_graph[donor_index]
        if donor_parent < 0:
            assert parent == -1
        else:
            assert parent == source_index[stock_names[stock_graph[donor_parent][0]][0].lower()]
        names[local] = stock_names[donor]
        pose_data[80 * i:80 * (i + 1)] = stock_pose_bytes[80 * donor_index:80 * (donor_index + 1)]
    for shape in cfg['weapon_shapes']:
        assert all(source_index[stock_names[stock_graph[i][0]][0].lower()] == i for i in shape[5])
    if extra:
        extra_index = source_index[extra[0].lower()]
        assert all(parent != extra_index for _, _, parent in graph)
        assert all(extra_index not in part[5] for part in sections(source, cfg['body'][3])[0])

    body_count = cfg['material_count']
    stock_material_count = 3 if name == 'Claude' else 8
    slots_at, stock_slots_at = bone - 8 - 44 * body_count, stock_bone - 8 - 44 * stock_material_count
    assert u32(source, slots_at) == body_count and u32(native, stock_slots_at) == stock_material_count
    slots = bytearray(source[slots_at + 4:bone - 4])
    dep_entries = bytearray(source[de:pn])
    assert s.unpack_from('<5I', source, dh) == (0, 0, 0, len(original_packages) - 1, 1)
    weapon_materials = []
    for slot in cfg['weapon_slots']:
        at = stock_slots_at + 4 + 44 * slot
        ref, alias, number = s.unpack_from('<iII', native, at)
        assert ref < 0 and number == 0
        obj, = s.unpack_from('<Q', native, u32(native, 28) + 8 * (-ref - 1))
        assert obj >> 62 == 2
        stock_slot = (obj >> 32) & 0x3fffffff
        stock_material = stock_packages[stock_slot]
        assert stock_material not in packages and stock_names[alias] not in names
        _, donor_ref = GPT['imported_ref'](native, -ref - 1, stock_slot)
        new_ref = -1 - len(imported_objects) // 8
        imported_objects.extend(s.pack('<Q', (2 << 62) | (len(packages) << 32) | (len(imported_hashes) // 8)))
        imported_hashes.extend(native[donor_ref:donor_ref + 8])
        packages.append(stock_material)
        weapon_materials.append(stock_material[0])
        dep_entries[-4:-4] = s.pack('<i', new_ref)
        slots.extend(s.pack('<iI', new_ref, len(names)) + native[at + 8:at + 44])
        names.append(stock_names[alias])

    render, stream_offset, stream_size, bounds, final_indices, final_vertices = render_data(source, native, cfg, graph)
    prefix = bytearray(source[h:slots_at])
    s.pack_into('<7d', prefix, len(prefix) - 56, *bounds)
    payload_prefix = (prefix + s.pack('<I', body_count + len(weapon_materials)) + slots
                      + source[bone - 4:pose] + pose_data
                      + source[pose + len(pose_data):cfg['body'][3]])
    payload = payload_prefix + render
    assert payload[-4:] == source[-4:] == b'\xc1\x83\x2a\x9e'
    local = batch(names, name_version)
    padding = (-(300 + len(local))) % 8
    prefix = source[:300] + local + s.pack('<Q', padding) + bytes(padding)
    bulk_at = name_end + 8 + u32(source, name_end)
    bulk = bytearray(source[bulk_at:hashes])
    assert len(bulk) == 72 and u32(bulk, 0) == 64
    old_stream = cfg['body'][0] - 2 - h
    old_size = u32(source, cfg['body'][0] - 10)
    assert s.unpack_from('<qqqIB3s', bulk, 8) == (old_stream, -1, old_size, 0x48, 0, bytes(3))
    assert s.unpack_from('<qqqQ', bulk, 40) == (old_stream + old_size + 103, -1, 0, 0)
    new_stream = len(payload_prefix) + stream_offset
    s.pack_into('<q', bulk, 8, new_stream)
    s.pack_into('<q', bulk, 24, stream_size)
    s.pack_into('<q', bulk, 40, new_stream + stream_size + 103)
    assert payload[new_stream:new_stream + 2] == b'\x05\0'
    export_data = bytearray(source[exports:bundles])
    assert len(export_data) == 72 and s.unpack_from('<2Q', export_data) == (0, len(source) - h - 4)
    s.pack_into('<Q', export_data, 8, len(payload) - 4)
    dep_header = bytearray(source[dh:de])
    s.pack_into('<I', dep_header, 12, len(packages) - 1)
    assert source[package_end:h] == bytes(4 * len(original_packages))
    fields = (prefix + bulk, imported_hashes, imported_objects, export_data, source[bundles:dh],
              dep_header, dep_entries, batch(packages, package_version) + bytes(4 * len(packages)))
    header = bytearray(b''.join(fields))
    offsets, cursor = [], 0
    for field in fields:
        cursor += len(field)
        offsets.append(cursor)
    for at, value in zip((24, 28, 32, 36, 40, 44, 48, 4), offsets, strict=True):
        s.pack_into('<I', header, at, value)
    s.pack_into('<II', header, 292, offsets[3], offsets[3])
    result = bytes(header + payload)
    graph_check, pose_check = bone_table(result, len(header) + bone - h + 44 * len(weapon_materials), count, names)
    assert graph_check == graph and result[pose_check:pose_check + len(pose_data)] == pose_data
    path, = [path for path, _ in names if path.startswith('/Game/') and path.endswith('/' + name + 'ColorFront')]
    assert CLAUDE['export_hash'](result, name + 'ColorFront', 300)[0] == CLAUDE['export_hash'](source, name + 'ColorFront', 300)[0]
    return result, path, {
        'sourceDependencies': [n for n, _ in original_packages], 'dependencies': [n for n, _ in packages],
        'bodyGeometryTransform': 'identity', 'bodyVertices': cfg['body'][2], 'bodyMaterialSlots': body_count,
        'stockReferencePoseSHA256': CLAUDE['sha'](stock_pose_bytes), 'nativeBones': stock_count,
        'extraBones': extra,
        'nativeWeaponSlots': dict(zip(cfg['weapon_slots'], range(body_count, body_count + len(weapon_materials)))),
        'nativeWeaponMaterials': weapon_materials, 'finalIndices': final_indices, 'finalVertices': final_vertices,
        'bulkOffset': new_stream, 'bulkSize': stream_size,
    }
