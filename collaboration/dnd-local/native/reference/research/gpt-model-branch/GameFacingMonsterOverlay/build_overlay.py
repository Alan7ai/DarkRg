"""Build the ordinary Archer overlay from the new GameFacing Zen readback."""
import hashlib
import json
import math
import runpy
import shutil
import struct as s
import subprocess
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent
ROOT = OUTPUT.parents[2]
SOURCE = OUTPUT / 'shader-named-zen/staged/readback'
STEM = 'pakchunk3673-Windows_1_P'
TOOLS = ROOT / 'tools'
EVIDENCE = ROOT / 'research/evidence'
RETOC = TOOLS / 'retoc-v0.1.5/retoc.exe'
ARCHER = '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonArcher'
BLUEPRINT = ARCHER + '/BP_SkeletonArcher_Common'
NATIVE_MESH = ARCHER + '/Meshes/SK_Skeleton_Archer'
zen = runpy.run_path(str(TOOLS / 'build-stables-sky-3635.py'))
decode, batch = zen['decode'], zen['batch']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def uint(data, at):
    return s.unpack_from('<I', data, at)[0]


def layout(data):
    return tuple(uint(data, offset) for offset in (4, 24, 28, 32, 36, 40, 44, 48))


def package_ids(names):
    request = OUTPUT / 'package-id-request.json'
    request.write_text(json.dumps(names), encoding='ascii')
    lines = subprocess.check_output([TOOLS / 'dotnet10/dotnet.exe',
                                     TOOLS / 'DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll',
                                     f'--package-id-list={request}']).splitlines()
    return tuple(json.loads(lines[-1]))


def imported_ref(data, at, slot):
    _, hashes, imports, exports, *_ = layout(data)
    matches = [(i, index & 0xffffffff) for i, (index,) in
               enumerate(s.iter_unpack('<Q', data[imports:exports]))
               if index >> 62 == 2 and (index >> 32) & 0x3fffffff == slot]
    index, hash_index = matches[0] if len(matches) == 1 else (-1, -1)
    assert index >= 0 and 8 * hash_index < imports - hashes
    if at is not None:
        assert index == at
    return index, hashes + 8 * hash_index


def parse_sections(data, offset):
    count = uint(data, offset)
    offset += 4
    sections = []
    for _ in range(count):
        flags, slot, index, tris, tangent, mask, shadow, ray, vertex, cloth = s.unpack_from(
            '<2sHIIIBIIII', data, offset)
        assert (flags, tangent, shadow, ray, cloth) == (b'\x05\x01', 0, 1, 1, 0)
        assert mask in (1, 3)
        n = uint(data, offset + 33)
        bones = s.unpack_from(f'<{n}H', data, offset + 37)
        tail = offset + 37 + 2*n
        vertices, influences, cloth_index, guid, cloth_lod, disabled = s.unpack_from(
            '<IIH16siI', data, tail)
        assert (cloth_index, guid, cloth_lod, disabled) == (65535, bytes(16), -1, 0)
        assert 1 <= influences <= 4
        end = tail + 34
        sections.append((slot, index, tris, vertex, vertices, bones, data[offset:end]))
        offset = end
    return sections, offset


def buffers(data, index, position, vertices, index_width, channels):
    index_count = uint(data, index + 5)
    assert s.unpack_from('<2sBII', data, index - 2) == (b'\x05\0', index_width, index_width, index_count)
    assert index + 9 + index_width * index_count == position - 16
    assert s.unpack_from('<4I', data, position - 16) == (12, vertices, 12, vertices)
    end = position + 12 * vertices
    assert s.unpack_from('<2s6I', data, end) == (b'\x05\0', channels, vertices, 0, 0, 8, vertices)
    tangent = end + 26
    end = tangent + 8 * vertices
    assert s.unpack_from('<2I', data, end) == (4, channels * vertices)
    uv = end + 8
    end = uv + 4 * channels * vertices
    assert s.unpack_from('<2s8I', data, end) == (
        b'\x05\0', 0, 4, 4 * vertices, vertices, 0, 0, 1, 8 * vertices)
    skin = end + 34
    end = skin + 8 * vertices
    assert s.unpack_from('<2s3I2s4I', data, end) == (
        b'\x05\0', 0, 4, 0, b'\x05\0', 4, vertices, 4, vertices)
    color = end + 32
    stream_end = index - 2 + uint(data, index - 10)
    color_end = color + 4 * vertices
    assert stream_end - color_end == 54
    return index_count, (position, tangent, uv, skin, color), color_end, stream_end


def render_data(old, native, graph):
    index, position, vertices, section_at = 17845, 672002, 67083, 17609
    native_index, native_position, native_vertices = 14705, 249228, 25958
    count, starts, color_end, end = buffers(old, index, position, vertices, 4, 1)
    _, native_starts, _, _ = buffers(native, native_index, native_position, native_vertices, 2, 2)
    source_sections, _ = parse_sections(native, 13851)
    bow_arrow = source_sections[5:8]
    assert [part[:6] for part in bow_arrow] == [
        (5, 108273, 2228, 24023, 1419, (26, 27, 25, 24)),
        (6, 114957, 32, 25442, 64, (28,)),
        (7, 115053, 732, 25506, 452, (28,))]
    sections, active = parse_sections(old, section_at)
    assert [section[0] for section in sections] == [0, 1]
    assert sum(p[2] for p in sections) * 3 == count
    assert sum(p[4] for p in sections) == vertices
    active_count = uint(old, active)
    assert active + 4 + 2*active_count == index - 10
    active_bones = set(s.unpack_from(f'<{active_count}H', old, active + 4))
    old_indices = old[index+9:position-16]
    p, t, uv, skin, color = starts
    positions = bytearray()
    tangents = bytearray()
    for x, y, z in s.iter_unpack('<3f', old[p:p+12*vertices]):
        assert all(map(math.isfinite, (x, y, z)))
        positions.extend(s.pack('<3f', y, -x, z))
    for x, y, z, w in s.iter_unpack('<4b', old[t:t+8*vertices]):
        assert x != -128
        tangents.extend(s.pack('<4b', y, -x, z, w))
    uvs = bytearray()
    for (uv_pair,) in s.iter_unpack('<4s', old[uv:uv+4*vertices]):
        uvs.extend(uv_pair * 2)
    weights = bytearray(old[skin:skin+8*vertices])
    colors = bytearray(old[color:color_end])
    render = bytearray(old[section_at+4:active])
    indices = bytearray(old_indices)
    nv, ni = vertices, count
    for slot, ix, tris, v, size, bones, raw in bow_arrow:
        section = bytearray(raw)
        s.pack_into('<HI', section, 2, slot-3, ni)
        s.pack_into('<I', section, 25, nv)
        render.extend(section)
        start = native_index + 9 + 2*ix
        original = s.unpack_from(f'<{3*tris}H', native, start)
        assert min(original) == v and max(original) == v+size-1
        indices.extend(s.pack(f'<{3*tris}I', *(nv+j-v for j in original)))
        for dst, base, width in zip((positions, tangents, uvs, weights, colors),
                                    native_starts, (12, 8, 8, 8, 4), strict=True):
            dst.extend(native[base+v*width:base+(v+size)*width])
        for bone in bones:
            while bone >= 0:
                active_bones.add(bone)
                bone = graph[bone][2]
        nv += size
        ni += 3 * tris
    assert [len(x) for x in (indices, positions, tangents, uvs, weights, colors)] == [
        4*ni, 12*nv, 8*nv, 8*nv, 8*nv, 4*nv]
    stream = (s.pack('<2sBII', b'\x05\0', 4, 4, ni) + indices
              + s.pack('<4I', 12, nv, 12, nv) + positions
              + s.pack('<2s6I', b'\x05\0', 2, nv, 0, 0, 8, nv) + tangents
              + s.pack('<2I', 4, 2*nv) + uvs
              + s.pack('<2s8I', b'\x05\0', 0, 4, 4*nv, nv, 0, 0, 1, 8*nv) + weights
              + s.pack('<2s3I2s4I', b'\x05\0', 0, 4, 0, b'\x05\0', 4, nv, 4, nv)
              + colors + old[color_end:end])
    tail = bytearray(old[end:])
    assert tail[0] == 4
    assert s.unpack_from('<16I', tail, 1) == (count, 1, vertices, 0, 0, 12, vertices, 4, vertices,
                                             0, 4, 4*vertices, vertices, 0, 0, 0)
    for offset, value in ((1, ni), (5, 2), (9, nv), (25, nv), (33, nv), (45, 4*nv), (49, nv)):
        s.pack_into('<I', tail, offset, value)
    active = s.pack(f'<I{len(active_bones)}H', len(active_bones), *sorted(active_bones))
    prefix = s.pack('<I', len(sections) + len(bow_arrow)) + render + active + s.pack('<II', len(stream), 0)
    return prefix + stream + tail, len(prefix), len(stream), positions, ni, nv


def build_mesh(old, native):
    assert sha(old) == '7eb6ecba5938a02e1c8e73231ae72fdf0ebb8540f524b487e250580746211951'
    assert sha(native) == 'e1b54ee0a35a72670e82b66f3c9f2551b3c4245d78fc9e10822006754f620c43'
    hdr, hashes, imports, exports, bundles, dh, de, pn = layout(old)
    assert (hdr, hashes, imports, exports, bundles, dh, de, pn) == (5852, 5248, 5280, 5368, 5440, 5456, 5476, 5492)
    names, version, name_end = decode(old, 300)
    stock_names, stock_version, _ = decode(native, 60)
    assert version == stock_version
    packages, package_version, package_end = decode(old, pn)
    stock_packages, native_pv, _ = decode(native, uint(native, 48))
    assert package_version == native_pv
    before_packages = [name for name, _ in packages]
    imported_hashes = bytearray(old[hashes:imports])
    imported_objects = bytearray(old[imports:exports])
    for name_suffix in ('_Skeleton', '_PhysicsAsset'):
        slot, = [i for i, (name, _) in enumerate(packages) if name.endswith(name_suffix)]
        native_slot, = [i for i, (name, _) in enumerate(stock_packages) if name.endswith(name_suffix)]
        packages[slot] = stock_packages[native_slot]
        _, h = imported_ref(old, None, slot)
        _, nh = imported_ref(native, None, native_slot)
        imported_hashes[h-hashes:h-hashes+8] = native[nh:nh+8]
    n_bones = 82
    old_bone, native_bone = 8887, 5129
    assert uint(old, old_bone-4) == uint(native, native_bone-4) == n_bones
    graph = list(s.iter_unpack('<iii', old[old_bone:old_bone+12*n_bones]))
    stock_graph = list(s.iter_unpack('<iii', native[native_bone:native_bone+12*n_bones]))
    renamed = {}
    for (name, number, parent), (native_name, native_number, native_parent) in zip(graph, stock_graph, strict=True):
        assert number == native_number == 0 and parent == native_parent
        assert names[name][0].lower() == stock_names[native_name][0].lower()
        if names[name] != stock_names[native_name]:
            renamed[names[name][0]] = stock_names[native_name][0]
            names[name] = stock_names[native_name]
    old_pose, native_pose = old_bone+12*n_bones+4, native_bone+12*n_bones+4
    assert uint(old, old_pose-4) == uint(native, native_pose-4) == n_bones
    stock_pose = native[native_pose:native_pose+80*n_bones]
    source_pose = old[old_pose:old_pose+80*n_bones]
    error = 0.0
    rotation_error = 0.0
    for g, n in zip(s.iter_unpack('<10d', source_pose), s.iter_unpack('<10d', stock_pose), strict=True):
        expected = (-n[5], n[4], n[6])
        error = max(error, *(abs(a-b) for a,b in zip(g[4:7], expected)))
        expected_q = (-n[1], n[0], n[2], n[3])
        rotation_error = max(rotation_error, min(max(abs(a-b) for a,b in zip(g[:4], expected_q)),
                                                max(abs(a+b) for a,b in zip(g[:4], expected_q))))
    assert error < 0.001 and rotation_error < 1e-5, (error, rotation_error)

    old_slots, stock_slots = old_bone-8-2*44, native_bone-8-8*44
    assert uint(old, old_slots) == 2 and uint(native, stock_slots) == 8
    slots = bytearray(old[old_slots+4:old_bone-4])
    dep_entries = bytearray(old[de:pn])
    assert s.unpack_from('<i4I', old, dh) == (0, 0, 0, 3, 1)
    for material in (5, 6, 7):
        at = stock_slots+4+44*material
        ref, alias, number = s.unpack_from('<iII', native, at)
        assert ref < 0 and number == 0
        native_import = -ref-1
        native_imports = uint(native, 28)
        obj, = s.unpack_from('<Q', native, native_imports+8*native_import)
        slot = (obj >> 32) & 0x3fffffff
        stock_material = stock_packages[slot]
        assert stock_material[0].endswith(('Archer_Bow', 'Archer_Arrow', 'Archer_Fur')), stock_material
        if stock_material in packages:
            new_slot = packages.index(stock_material)
            new_ref, = [-1-i for i,(o,) in enumerate(s.iter_unpack('<Q', imported_objects))
                        if o >> 62 == 2 and (o >> 32) & 0x3fffffff == new_slot]
        else:
            _, h = imported_ref(native, native_import, slot)
            new_ref = -1-len(imported_objects)//8
            imported_objects.extend(s.pack('<Q', (2<<62) | (len(packages)<<32) | (len(imported_hashes)//8)))
            imported_hashes.extend(native[h:h+8])
            packages.append(stock_material)
            dep_entries[-4:-4] = s.pack('<i', new_ref)
        alias_entry = stock_names[alias]
        assert alias_entry not in names
        slots.extend(s.pack('<iI', new_ref, len(names)) + native[at+8:at+44])
        names.append(alias_entry)

    render, stream_at, stream_size, positions, indices, vertices = render_data(old, native, graph)
    before = bytearray(old[hdr:old_slots])
    points = tuple(s.iter_unpack('<3f', positions))
    mins = [min(axis) for axis in zip(*points)]
    maxs = [max(axis) for axis in zip(*points)]
    center = [(a+b)/2 for a,b in zip(mins,maxs)]
    extent = [(b-a)/2 for a,b in zip(mins,maxs)]
    s.pack_into('<7d', before, len(before)-56, *center, *extent, max(math.dist(p,center) for p in points))
    payload_prefix = (before + s.pack('<I', 5) + slots + old[old_bone-4:old_pose] + stock_pose
                      + old[old_pose+len(stock_pose):17609])
    payload = payload_prefix + render
    assert payload[-4:] == old[-4:] == b'\xc1\x83\x2a\x9e'

    name_data = batch(names, version)
    padding = (-(300+len(name_data))) % 8
    prefix = old[:300] + name_data + s.pack('<Q', padding) + bytes(padding)
    bulk_at = name_end + 8 + uint(old, name_end)
    bulk = bytearray(old[bulk_at:hashes])
    assert uint(bulk, 0) == 64
    old_stream = 17843-hdr
    old_size = uint(old, 17835)
    assert s.unpack_from('<qqqIB3s', bulk, 8) == (old_stream, -1, old_size, 0x48, 0, bytes(3))
    old_empty = s.unpack_from('<q', bulk, 40)[0]
    assert old_empty == old_stream+old_size+103
    new_stream = len(payload_prefix)+stream_at
    s.pack_into('<q', bulk, 8, new_stream)
    s.pack_into('<q', bulk, 24, stream_size)
    s.pack_into('<q', bulk, 40, new_stream+stream_size+103)
    export_data = bytearray(old[exports:dh])
    assert s.unpack_from('<2Q', export_data) == (0, len(old)-hdr-4)
    s.pack_into('<Q', export_data, 8, len(payload)-4)
    dep_header = bytearray(old[dh:de])
    s.pack_into('<I', dep_header, 12, 3+len(packages)-len(before_packages))
    sections = (prefix+bulk, imported_hashes, imported_objects, export_data[:72], export_data[72:],
                dep_header, dep_entries, batch(packages, package_version)+old[package_end:hdr]+bytes(4*(len(packages)-len(before_packages))))
    cursor = 0
    offsets = []
    for section in sections:
        cursor += len(section)
        offsets.append(cursor)
    header = bytearray(b''.join(sections))
    for where, value in zip((24,28,32,36,40,44,48,4), offsets, strict=True):
        s.pack_into('<I', header, where, value)
    s.pack_into('<II', header, 292, offsets[3], offsets[3])
    assert decode(header, offsets[6])[0] == packages
    assert s.unpack_from('<Q', header, offsets[2]+56)[0] == s.unpack_from('<Q', old, exports+56)[0]
    report = {'meshBoneCount': n_bones, 'boneNameCorrections': renamed,
              'stockReferencePoseSHA256': sha(stock_pose), 'translationBasisMaxCmError': error,
              'rotationBasisMaxError': rotation_error, 'geometryTransform': '(x,y,z) -> (y,-x,z)',
              'nativeWeaponSections': [5, 6, 7], 'finalIndexCount': indices, 'finalVertexCount': vertices,
              'bulk': {'inlineOffset': new_stream, 'inlineSize': stream_size,
                       'emptyOffset': new_stream+stream_size+103},
              'priorDependencies': before_packages, 'meshDependencies': [name for name,_ in packages]}
    return bytes(header+payload), report


def bind_blueprint(bp, mesh_name, mesh_hash):
    assert sha(bp) == '1e75bdfcf5d2a3c044b9aa0cc0741bed0b0fad875f96995bb7f44a7f23031878'
    hdr, _, _, _, _, _, _, pn = layout(bp)
    packages, version, end = decode(bp, pn)
    slot, = [i for i,(name,_) in enumerate(packages) if name == NATIVE_MESH]
    _, h = imported_ref(bp, None, slot)
    packages[slot] = mesh_name
    prefix = bytearray(bp[:pn])
    s.pack_into('<Q', prefix, h, mesh_hash)
    package_data = batch(packages, version) + bp[end:hdr]
    s.pack_into('<I', prefix, 4, pn+len(package_data))
    out = bytes(prefix)+package_data+bp[hdr:]
    assert out[uint(out,4):] == bp[hdr:]
    return out, [name for name,_ in packages]


def read_store(store):
    signature, version, container, n = s.unpack_from('<IIQI', store)
    assert (signature, version) == (0x496f436e, 5)
    start = 24+8*n
    tail_at = start+uint(store, start-4)
    tail = store[tail_at:]
    assert len(tail) == 40
    assert s.unpack_from('<2Q', tail, 20) == (tail_at+36, 4)
    records = {}
    for i, key in enumerate(s.unpack_from(f'<{n}Q', store, 20)):
        row = start+16*i
        size, off, shaders, shader_off = s.unpack_from('<4I', store, row)
        shader_at = row+8+shader_off
        assert not size or (row+off) % 8 == 0
        assert not shaders or shader_at % 8 == 0
        records[key] = (s.unpack_from(f'<{size}Q', store, row+off),
                        store[shader_at:shader_at+8*shaders])
    return container, records, tail


def write_store(source, records, tail):
    ids = sorted(records)
    entries = bytearray(16*len(ids))
    for i,key in enumerate(ids):
        deps, shaders = records[key]
        s.pack_into('<4I', entries, 16*i, len(deps), len(entries)-16*i if deps else 0,
                    len(shaders)//8, len(entries)+8*len(deps)-16*i-8 if shaders else 0)
        entries.extend(s.pack(f'<{len(deps)}Q', *deps))
        entries.extend(shaders)
    prefix = source[:16]+s.pack(f'<I{len(ids)}QI', len(ids), *ids, len(entries))+entries
    tail = bytearray(tail)
    s.pack_into('<Q', tail, 20, len(prefix)+36)
    result = prefix+tail
    assert read_store(result)[1] == records
    return result


def main():
    original = json.loads((SOURCE/'manifest.json').read_text())
    paths = original['chunk_paths']
    mesh_chunk, = [key for key,path in paths.items() if path.endswith('/SkeletalMeshes/GptGameFacing.uasset')]
    shader_chunk, = [key for key,path in paths.items() if path.endswith('/ShaderArchive-DungeonCrawler_Chunk3673-PCD3D_SM6-PCD3D_SM6.ushaderbytecode')]
    assert shader_chunk == '1c5f81f0075ccbdc00000008'
    mesh = (SOURCE/'chunks'/mesh_chunk).read_bytes()
    names = decode(mesh, 300)[0]
    mesh_name, = [entry for entry in names if entry[0].startswith('/Game/') and entry[0].endswith('/GptGameFacing')]
    public_hash, = s.unpack_from('<Q', mesh, uint(mesh,32)+56)
    assert public_hash and uint(mesh,36)-uint(mesh,32)==72
    donor = (EVIDENCE/'SK_Skeleton_Archer-zen-header-study-20261028.bin').read_bytes()
    bp = (EVIDENCE/'BP_SkeletonArcher_Common-zen-header-study-20261028.bin').read_bytes()
    result, report = build_mesh(mesh, donor)
    new_bp, bp_names = bind_blueprint(bp, mesh_name, public_hash)
    native_id, bp_id, mesh_id, *deps = package_ids([
        NATIVE_MESH, BLUEPRINT, mesh_name[0], *report['meshDependencies'], *bp_names])
    assert s.pack('<Q',mesh_id).hex()+'00000001' == mesh_chunk
    assert native_id not in deps[len(report['meshDependencies']):]
    bp_chunk = s.pack('<Q',bp_id).hex()+'00000001'
    store_file, = (SOURCE/'chunks').glob('*00000006')
    store = store_file.read_bytes()
    container, records, tail = read_store(store)
    assert s.pack('<Q',container).hex()+'00000006' == store_file.name
    n = len(report['meshDependencies'])
    assert bp_id not in records and not records[mesh_id][1]
    assert records[mesh_id][0] == package_ids(report['priorDependencies'])
    records[mesh_id] = (tuple(deps[:n]), b'')
    records[bp_id] = (tuple(deps[n:]), b'')
    report['bpDependencies'] = bp_names
    report['shaderMapHashesByMaterial'] = {
        path: records[int.from_bytes(bytes.fromhex(key[:16]),'little')][1].hex()
        for key,path in paths.items() if '/Materials/' in path}
    asset_info = json.loads((OUTPUT.parent/'Saved/CookedGameFacing/Windows/Gpt/Content/'
                             'ShaderAssetInfo-Gpt-PCD3D_SM6-PCD3D_SM6.assetinfo.json').read_text())
    asset_shaders = {asset: int(row['ShaderMapHash'], 16).to_bytes(8, 'little').hex()
                     for row in asset_info['ShaderCodeToAssets'] for asset in row['Assets']}
    for path, shader_hash in report['shaderMapHashesByMaterial'].items():
        package = path.replace('../../../DungeonCrawler/Content/', '/Game/').removesuffix('.uasset')
        assert shader_hash == asset_shaders[package]
    for key,path in list(paths.items()):
        if path.endswith(('/GptGameFacing_PhysicsAsset.uasset','/GptGameFacing_Skeleton.uasset')):
            del paths[key]
            del records[int.from_bytes(bytes.fromhex(key[:16]),'little')]
    assert all('/GptGameFacing_' not in path for path in report['meshDependencies'])
    paths[bp_chunk] = '../../../DungeonCrawler/Content/'+BLUEPRINT.removeprefix('/Game/')+'.uasset'
    changes = {mesh_chunk: result, bp_chunk: new_bp, store_file.name: write_store(store, records, tail)}
    raw, readback = OUTPUT/'raw', OUTPUT/'readback'
    shutil.copytree(SOURCE, raw)
    for chunk in (SOURCE/'chunks').iterdir():
        if chunk.name.endswith('00000001') and chunk.name not in paths:
            (raw/'chunks'/chunk.name).unlink()
    for chunk,data in changes.items():
        (raw/'chunks'/chunk).write_bytes(data)
    (raw/'manifest.json').write_text(json.dumps(original, indent=2), encoding='ascii')
    toc = OUTPUT/(STEM+'.utoc')
    with (OUTPUT/'build.log').open('w', encoding='ascii') as log:
        for command in (('pack-raw',raw,toc),('verify',toc),('unpack-raw',toc,readback)):
            subprocess.run([RETOC,*command],check=True,stdout=log,stderr=subprocess.STDOUT)
    raw_chunks = {path.name for path in (raw/'chunks').iterdir()}
    assert raw_chunks == {path.name for path in (readback/'chunks').iterdir()}
    assert json.loads((readback/'manifest.json').read_text()) == original
    chunk_hashes = {}
    for chunk in sorted(raw_chunks):
        data = (readback/'chunks'/chunk).read_bytes()
        assert data == (raw/'chunks'/chunk).read_bytes(), chunk
        chunk_hashes[chunk] = sha(data)
    assert read_store((readback/'chunks'/store_file.name).read_bytes())[1] == records
    packed_bp = (readback/'chunks'/bp_chunk).read_bytes()
    assert packed_bp[uint(packed_bp,4):] == bp[uint(bp,4):]
    shutil.copyfile(OUTPUT.parent/'MonsterOverlay/pakchunk3651-Windows_P.pak', OUTPUT/(STEM+'.pak'))
    hashes = [{'File': f.name, 'Hash': sha(f.read_bytes()).upper()} for f in sorted(OUTPUT.glob(STEM+'.*'))]
    report.update(meshPackage=mesh_name[0], sourceMeshSHA256=sha(mesh), publicMeshExportHash=f'{public_hash:016x}',
                  bpChunk=bp_chunk, blueprint=BLUEPRINT, blueprintExportPayloadIdentical=True,
                  chunkHashes=chunk_hashes, shaderLibraryChunk=shader_chunk, clientAcceptance='pending')
    (OUTPUT/'verification.json').write_text(json.dumps(report, indent=2), encoding='ascii')
    (OUTPUT/'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2), encoding='ascii')
    print(json.dumps(hashes))


if __name__ == '__main__':
    main()
