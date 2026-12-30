import json,runpy,shutil,struct,subprocess
from pathlib import Path
root=Path.cwd()
decode=runpy.run_path('tools/build-stables-sky-3635.py')['decode']
for short,monster,bp,mesh_chunk,store_chunk,slot in [
    ('claude','SkeletonSwordman','BP_SkeletonSwordman_Common','72bceac01765853800000001','0a69999d4b98ae1300000006',5),
    ('gpt','SkeletonArcher','BP_SkeletonArcher_Common','13c74ed0cd74e27e00000001','fe6112610273200900000006',8)]:
    branch=root/f'research/{short}-model-branch'
    source=branch/'NativeBinding/raw'
    output=branch/'MonsterOverlay/raw'
    mesh=(source/'chunks'/mesh_chunk).read_bytes()
    mesh_names=decode(mesh,300)[0]
    (new_name,digest),=[x for x in mesh_names if '/SkeletalMeshes/' in x[0]]
    e,end=struct.unpack_from('<II',mesh,32)
    assert end-e==72
    public_hash,=struct.unpack_from('<Q',mesh,e+56)
    assert public_hash
    blueprint=bytearray((root/f'research/evidence/{bp}-zen-header-study-20261028.bin').read_bytes())
    a,i,e=struct.unpack_from('<3I',blueprint,24)
    off,=struct.unpack_from('<I',blueprint,48)
    names,version,tail=decode(blueprint,off)
    path=f'/Game/DungeonCrawler/Characters/Monster/Skeleton/{monster}/{bp}'
    imports=json.loads((root/f'research/claude-model-branch/{bp}.imports.json').read_text(encoding='utf-8-sig'))
    assert [n for n,_ in names]==imports
    h,=[r & 0xffffffff for r in struct.unpack_from(f'<{(e-i)//8}Q',blueprint,i) if r>>62==2 and (r>>32)&0x3fffffff==slot]
    assert '/Meshes/SK_' in names[slot][0]
    names[slot]=(new_name,digest)
    struct.pack_into('<Q',blueprint,a+8*h,public_hash)
    encoded=[n.encode('ascii') for n,_ in names]
    batch=struct.pack('<IIQ',len(names),sum(map(len,encoded)),version)+b''.join(v for _,v in names)+b''.join(struct.pack('>H',len(n)) for n in encoded)+b''.join(encoded)
    header,=struct.unpack_from('<I',blueprint,4)
    assert blueprint[tail:header]==bytes(4*len(names))
    struct.pack_into('<I',blueprint,4,header+len(batch)-(tail-off))
    blueprint=blueprint[:off]+batch+blueprint[tail:]
    imports[slot]=new_name
    request=branch/'overlay-package-names.json'
    request.write_text(json.dumps([path,*imports]))
    package_id,*dependencies=json.loads(subprocess.check_output([str(root/'tools/dotnet10/dotnet.exe'),str(root/'tools/DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll'),f'--package-id-list={request}']).splitlines()[-1])
    assert dependencies[slot]==int.from_bytes(bytes.fromhex(mesh_chunk[:16]),'little')
    chunk=struct.pack('<Q',package_id).hex()+'00000001'
    store = (source / 'chunks' / store_chunk).read_bytes()
    count, = struct.unpack_from('<I', store, 16)
    rows = 24 + 8 * count
    entry_size, = struct.unpack_from('<I', store, rows - 4)
    records = {}
    for index, key in enumerate(struct.unpack_from(f'<{count}Q', store, 20)):
        row = rows + 16 * index
        size, offset, extra, extra_offset = struct.unpack_from('<4I', store, row)
        shader_start = row + 8 + extra_offset
        records[key] = (struct.unpack_from(f'<{size}Q', store, row + offset), store[shader_start:shader_start + 20 * extra])
    assert package_id not in records
    records[package_id] = (dependencies, bytes())
    ids = sorted(records)
    entries = bytearray(16 * len(ids))
    for index, key in enumerate(ids):
        deps, shaders = records[key]
        struct.pack_into('<4I', entries, 16 * index, len(deps), len(entries) - 16 * index if deps else 0, len(shaders) // 20, len(entries) + 8 * len(deps) - 16 * index - 8 if shaders else 0)
        entries.extend(struct.pack(f'<{len(deps)}Q', *deps))
        entries.extend(shaders)
    header = store[:16] + struct.pack('<I', len(ids)) + struct.pack(f'<{len(ids)}Q', *ids)
    header += struct.pack('<I', len(entries)) + entries
    tail = bytearray(store[rows + entry_size:])
    assert len(tail) == 40
    struct.pack_into('<Q', tail, 20, len(header) + 36)
    
    shutil.copytree(source, output)
    (output / 'chunks' / chunk).write_bytes(blueprint)
    (output / 'chunks' / store_chunk).write_bytes(header + tail)
    manifest = json.loads((output / 'manifest.json').read_text())
    manifest['chunk_paths'][chunk] = '../../../DungeonCrawler/Content/' + path.removeprefix('/Game/') + '.uasset'
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    print('Ordinary Footman overlay added:', chunk)
    
    print(short, chunk)
