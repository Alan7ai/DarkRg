"""Build the two ColorFront variant overlays from the named Windows SM6 Zen cook."""
import json
import math
import shutil
import struct as s
import subprocess
import sys

from mesh import CLAUDE, FORMATS, GPT, ROOT, assemble, decode, layout, u32

EVIDENCE = ROOT / 'research/evidence/colorfront-20261108'
NATIVE = EVIDENCE / 'native'
SHA = CLAUDE['sha']
RETOC = CLAUDE['RETOC']
TARGETS = {'Claude': (3681, 'SkeletonSwordman', 'SK_Skeletonswordman'),
           'Gpt': (3682, 'SkeletonArcher', 'SK_Skeleton_Archer')}
PAK = ROOT / 'research/deepseek-model-branch/ArmFitFootmanOverlay-NativeSword02/pakchunk3649-Windows_P.pak'


def chunk_id(key):
    return s.pack('<Q', key).hex() + '00000001'


def asset_key(chunk):
    return int.from_bytes(bytes.fromhex(chunk[:16]), 'little')


def external(data, ref):
    assert ref < 0
    hashes, imports, exports = layout(data)[1:4]
    at = imports + 8 * (-ref - 1)
    assert imports <= at < exports
    entry, = s.unpack_from('<Q', data, at)
    assert entry >> 62 == 2
    slot = (entry >> 32) & 0x3fffffff
    hash_at = hashes + 8 * (entry & 0xffffffff)
    assert hashes <= hash_at < imports
    return decode(data, u32(data, 48))[0][slot][0], s.unpack_from('<Q', data, hash_at)[0]


def export(data, label):
    names = decode(data, 60)[0]
    start, end = layout(data)[3:5]
    at, = [i for i in range(start, end, 72) if names[u32(data, i + 16)][0] == label]
    offset, size = s.unpack_from('<QQ', data, at)
    return at, u32(data, 4) + offset, size


def variant(data, label, family, body_slots, weapon_slots):
    parent = f'BP_{family}' + ('FromFakeDeath' if 'FromFakeDeath' in label else '') + '_Common'
    parent_source = (NATIVE / f'{parent}.bin').read_bytes()
    export_at = export(data, label + '_C')[0]
    superclass, = s.unpack_from('<Q', data, export_at + 40)
    assert superclass >> 62 == 2
    parent_slot = (superclass >> 32) & 0x3fffffff
    parent_name = decode(data, u32(data, 48))[0][parent_slot][0]
    assert parent_name.endswith('/' + parent)
    parent_hash, = s.unpack_from('<Q', data, u32(data, 24) + 8 * (superclass & 0xffffffff))
    assert parent_hash == CLAUDE['export_hash'](parent_source, parent + '_C', 60)[0]
    packages = [n for n, _ in decode(data, u32(data, 48))[0]]
    assert all('/Meshes/' not in path for path in packages)
    _, start, length = export(data, 'CharacterMesh0')
    payload = data[start:start + length]
    assert payload[:4] == bytes.fromhex('77027803')
    count = u32(payload, 4)
    assert count in (4, 8) and length == 8 + count * 4 + 12
    assert payload[-12:] == bytes.fromhex('060000000000000000000000')
    old = s.unpack_from(f'<{count}i', payload, 8)
    old_refs = [external(data, ref) for ref in old]
    assert all('/Materials/' in path for path, _ in old_refs)
    new = [0] * count
    kept = {}
    for slot, target in weapon_slots.items():
        if slot >= count:
            continue
        path, _ = old_refs[slot]
        assert path.endswith(('Zweihander', 'Elite_Bow', 'Elite_Fur', 'Elite_Arrow'))
        assert body_slots <= target < count
        new[target] = old[slot]
        kept[slot] = target
    for slot, (path, _) in enumerate(old_refs):
        assert slot in kept or path.endswith(('Head', 'Body', 'Armor', 'Chest', 'Hood'))
    new_bytes = s.pack(f'<{count}i', *new)
    updated = data[:start + 8] + new_bytes + data[start + 8 + len(new_bytes):]
    assert len(updated) == len(data) and updated != data
    info = lambda ref: dict(zip(('package', 'publicHash'), (external(data, ref)[0], hex(external(data, ref)[1])))) if ref else None
    return updated, {
        'parent': parent_name, 'parentPublicHash': hex(parent_hash), 'mesh': 'inherited',
        'characterMesh0ExportOffset': start, 'changedByteSpan': [start + 8, start + 8 + len(new_bytes)],
        'oldOverrideSlots': [info(ref) for ref in old], 'newOverrideSlots': [info(ref) for ref in new],
        'nativeWeaponOverrideSlotMap': kept,
        'nullOverrideUsesSkeletalMeshSlot': True,
    }


def facing(name, source):
    previous = ROOT / f'research/{name.lower()}-model-branch/GameFacingMonsterOverlay'
    old_paths = {'Claude': 'fresh-cook-zen/named/readback-named', 'Gpt': 'shader-named-zen/staged/readback'}
    readback = previous / old_paths[name]
    paths = json.loads((readback / 'manifest.json').read_text())['chunk_paths']
    old_id, = [key for key, path in paths.items() if path.endswith('/' + name + 'GameFacing.uasset')]
    old = (readback / 'chunks' / old_id).read_bytes()
    _, position, vertices, *_ = FORMATS[name]['body']
    before = s.iter_unpack('<3f', old[position:position + 12 * vertices])
    after = s.iter_unpack('<3f', source[position:position + 12 * vertices])
    distance = max(math.dist((y, -x, z), point) for (x, y, z), point in zip(before, after, strict=True))
    assert distance < 0.001
    return {'previousFreshCookMeshSHA256': SHA(old), 'allBodyVertexCount': vertices,
            'maxCmErrorAgainstPriorNativeBasisCorrection': distance,
            'additionalBodyRotationDegrees': 0, 'inGameMovementAndAttack': 'pending'}


def build(name, number, family, mesh):
    branch = ROOT / f'research/{name.lower()}-model-branch'
    output = branch / 'ColorFrontVariantsOverlay'
    evidence = EVIDENCE / name
    source = evidence / 'zen/readback'
    stem = f'pakchunk{number}-Windows_1_P'
    manifest = json.loads((source / 'manifest.json').read_text())
    paths = manifest['chunk_paths']
    chunks = {p.name: p.read_bytes() for p in (source / 'chunks').iterdir()}
    mesh_id, = [key for key, path in paths.items() if path.endswith(f'/SkeletalMeshes/{name}ColorFront.uasset')]
    shader_id, = [key for key, path in paths.items() if path.endswith(
        f'/ShaderArchive-DungeonCrawler_Chunk{number}-PCD3D_SM6-PCD3D_SM6.ushaderbytecode')]
    store_id, = [key for key in chunks if key.endswith('00000006')]
    store = chunks[store_id]
    records, prefix, suffix = CLAUDE['store_records'](store)
    assert int.from_bytes(prefix[8:16], 'little') == asset_key(store_id)
    stock = (NATIVE / (mesh + '.bin')).read_bytes()
    fresh = chunks[mesh_id]
    replacement, mesh_path, mesh_facts = assemble(fresh, stock, name)
    mesh_hash = CLAUDE['export_hash'](replacement, name + 'ColorFront', 300)[0]
    common_name = f'BP_{family}_Common'
    native_path = '/Game/DungeonCrawler/Characters/Monster/Skeleton/' + family
    common = (NATIVE / (common_name + '.bin')).read_bytes()
    patched_common = CLAUDE['patch_blueprint'](bytearray(common), stock, replacement, mesh_path, name + 'ColorFront') if name == 'Claude' else GPT['bind_blueprint'](common, next(e for e in decode(replacement, 300)[0] if e[0] == mesh_path), mesh_hash)[0]
    common_slot = native_path + '/Meshes/' + mesh
    before_pk = [n for n, _ in decode(common, u32(common, 48))[0]]
    after_pk = [n for n, _ in decode(patched_common, u32(patched_common, 48))[0]]
    assert [mesh_path if n == common_slot else n for n in before_pk] == after_pk
    assert common[u32(common, 4):] == patched_common[u32(patched_common, 4):]
    assert native_path + '/Animations/ABP_' + family in after_pk
    changed_bps = {common_name: patched_common}
    variants = {common_name: {'mesh': mesh_path, 'originalMesh': common_slot,
                              'exportPayloadSHA256': SHA(common[u32(common, 4):]),
                              'originalImports': before_pk, 'imports': after_pk}}
    families = [family] + ([family + 'FromFakeDeath'] if name == 'Claude' else [])
    for variant_family in families:
        for grade in ('Elite', 'Nightmare'):
            label = f'BP_{variant_family}_{grade}'
            raw = (NATIVE / (label + '.bin')).read_bytes()
            updated, variants[label] = variant(raw, label, family, mesh_facts['bodyMaterialSlots'],
                                               mesh_facts['nativeWeaponSlots'])
            changed_bps[label] = updated
            variants[label].update(sourceSHA256=SHA(raw), outputSHA256=SHA(updated))
    if name == 'Claude':
        label = 'BP_SkeletonSwordmanFromFakeDeath_Common'
        inherited = (NATIVE / (label + '.bin')).read_bytes()
        dep = [n for n, _ in decode(inherited, u32(inherited, 48))[0]]
        assert native_path + '/Animations/ABP_SkeletonSwordmanFromFakeDeath' in dep
        assert all('/Meshes/' not in p for p in dep)
        super_ref, = s.unpack_from('<Q', inherited, export(inherited, label + '_C')[0] + 40)
        assert super_ref >> 62 == 2 and dep[(super_ref >> 32) & 0x3fffffff] == native_path + '/' + common_name
        super_hash, = s.unpack_from('<Q', inherited, u32(inherited, 24) + 8 * (super_ref & 0xffffffff))
        assert super_hash == CLAUDE['export_hash'](common, common_name + '_C', 60)[0]
        variants[label] = {'mesh': 'inherited', 'parent': native_path + '/' + common_name,
                           'parentPublicHash': hex(super_hash), 'nativeImports': dep,
                           'sourceSHA256': SHA(inherited)}

    package_names = {label: [native_path + '/' + label, *(n for n, _ in decode(data, u32(data, 48))[0])]
                     for label, data in changed_bps.items()}
    needed = list(dict.fromkeys([mesh_path, *mesh_facts['sourceDependencies'], *mesh_facts['dependencies'],
                                 *(p for ns in package_names.values() for p in ns)]))
    request = evidence / 'package-id-request.json'
    request.write_text(json.dumps(needed, indent=2), encoding='utf-8')
    engine = ROOT / 'tools'
    lines = subprocess.check_output([engine / 'dotnet10/dotnet.exe',
                                     engine / 'DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll',
                                     f'--package-id-list={request}']).splitlines()
    ids = dict(zip(needed, json.loads(lines[-1]), strict=True))
    assert chunk_id(ids[mesh_path]) == mesh_id
    old_mesh_deps, mesh_shaders = records[ids[mesh_path]]
    assert old_mesh_deps == tuple(ids[p] for p in mesh_facts['sourceDependencies']) and not mesh_shaders
    records[ids[mesh_path]] = (tuple(ids[p] for p in mesh_facts['dependencies']), mesh_shaders)
    shader_info = evidence / f'cooked/Windows/{name}/Content/ShaderAssetInfo-{name}-PCD3D_SM6-PCD3D_SM6.assetinfo.json'
    asset_info = json.loads(shader_info.read_text())['ShaderCodeToAssets']
    shader_maps = {}
    for key, path in paths.items():
        if '/Materials/' not in path:
            continue
        package = '/Game/' + path.split('/Content/', 1)[1].removesuffix('.uasset')
        hashes = [row['ShaderMapHash'] for row in asset_info if package in row['Assets']]
        assert hashes and all(len(h) == 16 for h in hashes)
        cooked = b''.join(int(h, 16).to_bytes(8, 'little') for h in hashes)
        assert cooked == records[asset_key(key)][1]
        shader_maps[package] = hashes
    remove = {key for key, path in paths.items() if path.endswith(('_Skeleton.uasset', '_PhysicsAsset.uasset'))}
    assert len(remove) == 2
    for key in remove:
        del chunks[key], paths[key], records[asset_key(key)]
        assert asset_key(key) not in records[ids[mesh_path]][0]
    for label, data in changed_bps.items():
        path, *deps = package_names[label]
        key = ids[path]
        assert key not in records and chunk_id(key) not in chunks
        records[key] = (tuple(ids[p] for p in deps), b'')
        chunks[chunk_id(key)] = data
        paths[chunk_id(key)] = '../../../DungeonCrawler/Content/' + path.removeprefix('/Game/') + '.uasset'
        variants[label].update(chunkId=chunk_id(key), packageDependencies=deps)
    chunks[mesh_id] = replacement
    chunks[store_id] = CLAUDE['make_store'](records, prefix, suffix)
    assert CLAUDE['store_records'](chunks[store_id])[0] == records

    raw_dir = evidence / 'candidate-raw'
    readback = evidence / 'candidate-readback'
    (raw_dir / 'chunks').mkdir(parents=True)
    for key, data in chunks.items():
        (raw_dir / 'chunks' / key).write_bytes(data)
    (raw_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    toc = output / (stem + '.utoc')
    with (evidence / 'candidate-build.log').open('w', encoding='utf-8') as log:
        for command in (('pack-raw', raw_dir, toc), ('verify', toc), ('unpack-raw', toc, readback), ('info', toc)):
            subprocess.run([RETOC, *command], check=True, stdout=log, stderr=subprocess.STDOUT)
    assert json.loads((readback / 'manifest.json').read_text()) == manifest
    assert {p.name: p.read_bytes() for p in (readback / 'chunks').iterdir()} == chunks
    shutil.copyfile(PAK, output / (stem + '.pak'))
    checkpoint = [{'File': file.name, 'Hash': SHA(file.read_bytes()).upper()}
                  for file in (output / f'{stem}.{ext}' for ext in ('pak', 'utoc', 'ucas'))]
    report = {**mesh_facts, 'meshPath': mesh_path, 'meshChunk': mesh_id, 'meshPublicExportHash': hex(mesh_hash),
              'glbSHA256': SHA((branch / (name + 'ColorFront.glb')).read_bytes()), 'freshMeshSHA256': SHA(fresh),
              'facing': facing(name, fresh), 'variants': variants, 'shaderChunk': shader_id,
              'shaderMapHashes': shader_maps, 'containerHeaderChunk': store_id, 'packages': len(records),
              'chunkSHA256': {key: SHA(data) for key, data in sorted(chunks.items())},
              'files': checkpoint, 'clientAcceptance': 'pending'}
    (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    (output / 'checkpoint-hashes.json').write_text(json.dumps(checkpoint, indent=2) + '\n', encoding='utf-8')
    print(f'{name}: {len(records)} packages and {len(chunks)} chunks verified')


if __name__ == '__main__':
    for name in sys.argv[1:] or TARGETS:
        build(name, *TARGETS[name])
