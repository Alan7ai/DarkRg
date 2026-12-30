"""Build the six-class 3683 Footman visual overlay from the accepted NativeSword02."""
import hashlib
import json
import re
import runpy
import shutil
import struct
import subprocess
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent
ROOT = EVIDENCE.parents[2]
BRANCH = ROOT / 'research/deepseek-model-branch'
SOURCE = BRANCH / 'ArmFitFootmanOverlay-NativeSword02'
OUTPUT = BRANCH / 'ArmFitFootmanOverlay-AllVariants'
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
STEM = 'pakchunk3683-Windows_1_P'
STORE_OLD = '5e726d9a7200c6ef00000006'
STORE_NEW = '107fc5414337100a00000006'
SHADER_OLD = '2cce37edd05e721500000008'
SHADER_NEW = 'd10052b191430ae000000008'
MESH = '074f2417b0d5ef0900000001'
FAKE_COMMON = '959259bd0e369ec400000001'
STOCK_MESH = '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/Meshes/SK_SkeletonFootman'
SWORD = '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonWeapons/Materials/MI_SKeleton_Sword'
SWORD_HASH = 3007266497275683883
ROWS = {
    'BP_SkeletonFootman_Common': ('21930b61066af9fd00000001', 'd3720a774c864f66cb8a37e2f8d9527eee1d1b21619c2c668c7abafc3ba1a632', None),
    'BP_SkeletonFootman_Elite': ('e3c6c3846688122f00000001', 'ec2c5cfa57aa700bbcaaa9dcf3723ac4fac4177108093949e3d195063b97b742', (-72, -70, -71, 0, -71)),
    'BP_SkeletonFootman_Nightmare': ('b2435164b7a6233000000001', 'ca19706c43d55103f9c468cf104455361ee8a38e0914700cc2decbefb3dde97d', (-71, -69, -70)),
    'BP_SkeletonFootmanFromFakeDeath_Elite': ('0722c93b031a06f300000001', 'cbd9bbc008c8b6e46eede414f364ffa893fdf7a22a952ef17a1d84de715e528d', (-68, -66, -67, 0, -67)),
    'BP_SkeletonFootmanFromFakeDeath_Nightmare': ('c7573af17248de4400000001', '2daa6e552bdf7be23b8608035f5463aece40b964dedb8bdcf4eb8b0d46fe2dbe', (-67, -65, -66)),
}
zen = runpy.run_path(str(ROOT / 'tools/build-stables-sky-3635.py'))
decode, batch = zen['decode'], zen['batch']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def import_target(data, index):
    hashes, imports = struct.unpack_from('<2I', data, 24)
    value = struct.unpack_from('<Q', data, imports + index * 8)[0]
    assert value >> 62 == 2
    package_index, hash_index = (value >> 32) & 0x3fffffff, value & 0xffffffff
    packages, _, _ = decode(data, u32(data, 48))
    return package_index, packages[package_index], hashes + 8 * hash_index


def target(data, index):
    _, (path, _), offset = import_target(data, index)
    return path, struct.unpack_from('<Q', data, offset)[0]


def class_info(name):
    return json.loads((EVIDENCE / f'{name}.json').read_text())


def material_slots(mesh):
    # Proven NativeSword02 mesh layout, including the appended sword section.
    assert sha(mesh) == 'b2a9d30039aa52a0244ac16162ebd1d19bb5a7f9438ce152e31c733168641afb'
    assert u32(mesh, 10060) == 11
    materials = []
    for slot in range(11):
        reference = struct.unpack_from('<i', mesh, 10064 + 44 * slot)[0]
        materials.append(target(mesh, -reference - 1))
    assert materials[10] == (SWORD, SWORD_HASH)
    native = [(path, public_hash) for path, public_hash in (target(mesh, index) for index in (24, 26))]
    assert [path.rsplit('/', 1)[-1] for path, _ in native] == ['SK_SkeletonFootman_Physics', 'SK_SkeletonFootman_Skeleton']
    return materials, native


def redirect_common(data, donor):
    index, _, public_offset = import_target(data, 109)
    _, donor_entry, donor_public_offset = import_target(donor, 114)
    assert target(data, 109) == (STOCK_MESH, 9037993499664229769)
    assert target(donor, 114) == ('/Game/DeepSeekArmFit/DeepSeekFootmanArmFit/SkeletalMeshes/DeepSeekFootmanArmFit', 14835954206781055986)
    batch_start = u32(data, 48)
    names, version, batch_end = decode(data, batch_start)
    old_header = u32(data, 4)
    assert data[batch_end:old_header] == bytes(4 * len(names))
    names[index] = donor_entry
    replaced = batch(names, version)
    patched = bytearray(data[:batch_start] + replaced + data[batch_end:])
    struct.pack_into('<I', patched, 4, old_header + len(replaced) - (batch_end - batch_start))
    patched[public_offset:public_offset + 8] = donor[donor_public_offset:donor_public_offset + 8]
    assert patched[u32(patched, 4):] == data[old_header:]
    assert target(patched, 109) == target(donor, 114)
    assert patched[8:public_offset] == data[8:public_offset]
    assert patched[public_offset + 8:batch_start] == data[public_offset + 8:batch_start]
    restored = bytearray(patched[:batch_start] + data[batch_start:batch_end] + patched[batch_start + len(replaced):])
    restored[4:8] = data[4:8]
    restored[public_offset:public_offset + 8] = data[public_offset:public_offset + 8]
    assert restored == data
    changes = [
        {'offset': 4, 'before': data[4:8].hex(), 'after': patched[4:8].hex()},
        {'offset': public_offset, 'before': data[public_offset:public_offset + 8].hex(), 'after': patched[public_offset:public_offset + 8].hex()},
        {'offset': batch_start, 'before': data[batch_start:batch_end].hex(), 'after': replaced.hex()},
    ]
    return bytes(patched), changes


def clear_overrides(data, component, expected, mesh_materials):
    start, size = component['offset'], component['size']
    array = data[start:start + size]
    assert array[:4] == bytes.fromhex('77027803') and u32(array, 4) == len(expected)
    assert struct.unpack_from(f'<{len(expected)}i', array, 8) == expected
    assert array[8 + 4 * len(expected):] == bytes.fromhex('060000000000000000000000')
    assert target(data, -expected[0] - 1) == mesh_materials[10] == (SWORD, SWORD_HASH)
    updated = bytearray(data)
    changes, mapping = [], []
    for slot, ref in enumerate(expected):
        old_path, old_hash = target(data, -ref - 1) if ref else (None, None)
        mapping.append({'slot': slot, 'beforeOverride': old_path, 'beforePublicHash': old_hash,
                        'afterOverride': None, 'effectiveMeshMaterial': mesh_materials[slot][0]})
        if ref:
            offset = start + 8 + slot * 4
            updated[offset:offset + 4] = bytes(4)
            changes.append({'offset': offset, 'before': data[offset:offset + 4].hex(), 'after': '00000000'})
    reversed_bytes = bytearray(updated)
    for change in changes:
        offset = change['offset']
        reversed_bytes[offset:offset + 4] = bytes.fromhex(change['before'])
    assert reversed_bytes == data
    return bytes(updated), changes, mapping


def native_store_rows():
    rows = {}
    for line in (EVIDENCE / 'native-301-patch-store.log').read_text(encoding='utf-8-sig').splitlines():
        match = re.search(r'([a-f0-9]{24}) ExportBundleData\s+(\S+/BP_SkeletonFootman[^/]+\.uasset).*imported_packages: \[(.*?)\], shader_map_hashes: \[\]', line)
        if match:
            chunk, path, dependencies = match.groups()
            rows[chunk] = (path, [int(value) for value in re.findall(r'FPackageId\((\d+)\)', dependencies)])
    assert rows.keys() == {FAKE_COMMON, *(value[0] for value in ROWS.values())}
    return rows


def package_id(chunk):
    return int.from_bytes(bytes.fromhex(chunk[:16]), 'little')


def store_parts(old):
    signature, version, identifier, count = struct.unpack_from('<IIQI', old)
    assert (signature, version) == (0x496F436E, 5)
    ids_end = 20 + 8 * count
    ids = struct.unpack_from(f'<{count}Q', old, 20)
    start = ids_end + 4
    end = start + u32(old, ids_end)
    table = old[start:start + count * 16]
    payload = old[start + count * 16:end]
    tail = old[end:]
    assert len(tail) == 40 and struct.unpack_from('<2Q', tail, 20) == (end + 36, 4)
    return identifier, ids, table, payload, tail


def rebuild_store(old, dependencies):
    old_id, ids, old_table, old_payload, old_tail = store_parts(old)
    assert old_id == package_id(STORE_OLD) and len(ids) == 24
    assert not set(ids).intersection(dependencies)
    extra_table_size = 16 * len(dependencies)
    table = bytearray(old_table)
    for row in range(0, len(old_table), 8):
        count, offset = struct.unpack_from('<II', table, row)
        if count:
            assert len(old_table) <= row + offset < len(old_table) + len(old_payload)
            struct.pack_into('<I', table, row + 4, offset + extra_table_size)
    payload = bytearray(old_payload)
    for imports in dependencies.values():
        offset = len(old_table) + extra_table_size + len(payload) - len(table)
        table.extend(struct.pack('<4I', len(imports), offset, 0, 0))
        payload.extend(struct.pack(f'<{len(imports)}Q', *imports))
    all_ids = ids + tuple(dependencies)
    body = table + payload
    header = struct.pack('<IIQI', 0x496F436E, 5, package_id(STORE_NEW), len(all_ids))
    header += struct.pack(f'<{len(all_ids)}Q', *all_ids) + struct.pack('<I', len(body)) + body
    tail = bytearray(old_tail)
    struct.pack_into('<Q', tail, 20, len(header) + 36)
    result = header + tail
    _, verified_ids, verified_table, verified_payload, _ = store_parts(result)
    assert verified_ids == all_ids and verified_payload.startswith(old_payload)
    for index, imports in enumerate(dependencies.values(), len(ids)):
        row = 16 * index
        count, offset, shader_count, _ = struct.unpack_from('<4I', verified_table, row)
        start = row + offset - len(verified_table)
        assert shader_count == 0 and count == len(imports)
        assert struct.unpack_from(f'<{count}Q', verified_payload, start) == tuple(imports)
    return result


def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    source = SOURCE / 'readback'
    source_files = {p.name: p for p in (source / 'chunks').iterdir()}
    base_hashes = json.loads((SOURCE / 'checkpoint-hashes.json').read_text(encoding='utf-8-sig'))
    for checkpoint in base_hashes:
        assert sha((SOURCE / checkpoint['File']).read_bytes()).upper() == checkpoint['Hash']
    mesh = source_files[MESH].read_bytes()
    mesh_materials, native_mesh_references = material_slots(mesh)
    old_manifest = json.loads((source / 'manifest.json').read_text())
    native_rows = native_store_rows()
    stock_id = package_id('403a8c67a8d2144b')
    donor_id = package_id(MESH)
    new_packages, dependencies, changes = {}, {}, {}
    for name, (chunk, expected_sha, overrides) in ROWS.items():
        path, imports = native_rows[chunk]
        data = (EVIDENCE / f'{name}.bin').read_bytes()
        assert sha(data) == expected_sha
        info = class_info(name)
        assert info['source'] == 'pakchunk301-Windows_0_P.utoc'
        component, = [item for item in info['exports'] if item['class'] == 'SkeletalMeshComponent']
        assert component['name'] == component['template'] == 'CharacterMesh0'
        blueprint_class, = [item for item in info['exports'] if item['class'] == 'BlueprintGeneratedClass']
        anim_ref = None
        mapping = []
        if overrides is None:
            anim_ref, first_mesh, second_mesh = struct.unpack_from('<3i', data, component['offset'] + 10)
            assert (anim_ref, first_mesh, second_mesh) == (-10, -110, -110)
            anim_ref = target(data, -anim_ref - 1)[0]
            patched, delta = redirect_common(data, source_files[FAKE_COMMON].read_bytes())
            assert imports.count(stock_id) == 1 and donor_id not in imports
            imports[imports.index(stock_id)] = donor_id
        else:
            patched, delta, mapping = clear_overrides(data, component, overrides, mesh_materials)
        new_packages[chunk] = patched
        dependencies[package_id(chunk)] = imports
        old_manifest['chunk_paths'][chunk] = path
        changes[name] = {'chunk': chunk, 'originalSHA256': expected_sha, 'candidateSHA256': sha(patched),
                         'nativeParent': blueprint_class['super'], 'animBlueprintPackage': anim_ref,
                         'componentExport': component['index'], 'materialOverrides': mapping, 'byteEdits': delta}
    old_shader_path = old_manifest['chunk_paths'].pop(SHADER_OLD)
    assert 'Chunk3649-' in old_shader_path
    old_manifest['chunk_paths'][SHADER_NEW] = old_shader_path.replace('Chunk3649-', 'Chunk3683-')
    old_store = source_files[STORE_OLD].read_bytes()
    new_store = rebuild_store(old_store, dependencies)

    OUTPUT.mkdir()
    raw, readback = OUTPUT / 'raw', OUTPUT / 'readback'
    shutil.copytree(source, raw)
    raw_chunks = raw / 'chunks'
    (raw_chunks / STORE_OLD).unlink()
    (raw_chunks / STORE_NEW).write_bytes(new_store)
    (raw_chunks / SHADER_OLD).rename(raw_chunks / SHADER_NEW)
    for chunk, data in new_packages.items():
        (raw_chunks / chunk).write_bytes(data)
    (raw / 'manifest.json').write_text(json.dumps(old_manifest, indent=2) + '\n')
    toc = OUTPUT / (STEM + '.utoc')
    with (OUTPUT / 'build.log').open('w', encoding='utf-8') as log:
        for command in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, readback), ('info', toc)):
            subprocess.run([RETOC, *command], check=True, stdout=log, stderr=subprocess.STDOUT)
    expected_chunks = (source_files.keys() - {STORE_OLD, SHADER_OLD}) | new_packages.keys() | {STORE_NEW, SHADER_NEW}
    assert expected_chunks == {p.name for p in (readback / 'chunks').iterdir()}
    assert json.loads((readback / 'manifest.json').read_text()) == old_manifest
    for chunk in expected_chunks:
        if chunk == STORE_NEW:
            expected = new_store
        elif chunk in new_packages:
            expected = new_packages[chunk]
        else:
            expected = source_files[SHADER_OLD if chunk == SHADER_NEW else chunk].read_bytes()
        assert (readback / 'chunks' / chunk).read_bytes() == expected, chunk

    shutil.copyfile(SOURCE / 'pakchunk3649-Windows_P.pak', OUTPUT / (STEM + '.pak'))
    hashes = [{'File': path.name, 'Hash': sha(path.read_bytes()).upper()} for path in sorted(OUTPUT.glob(STEM + '.*'))]
    assert len(hashes) == 3
    (OUTPUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2) + '\n')
    result = {'chunkCount': len(expected_chunks), 'packageCount': 24 + len(new_packages),
              'unchangedOriginalChunksAtSameId': len(source_files) - 2,
              'shaderArchive': {'beforeChunk': SHADER_OLD, 'afterChunk': SHADER_NEW,
                                'sameBytesSHA256': sha(source_files[SHADER_OLD].read_bytes())},
              'unchangedFakeDeathCommonSHA256': sha(source_files[FAKE_COMMON].read_bytes()),
              'unchangedMeshSHA256': sha(mesh), 'nativeMeshReferences': native_mesh_references,
              'meshMaterialSlots': mesh_materials, 'blueprints': changes,
              'deployed': False, 'gameExecuted': False}
    (OUTPUT / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'Verified {len(expected_chunks)} chunks and {len(hashes)} file hashes at {OUTPUT}')


if __name__ == '__main__':
    main()

