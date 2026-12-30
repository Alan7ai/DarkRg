import json
import runpy
import shutil
import struct
from pathlib import Path

branch = Path(__file__).resolve().parents[1]
project = branch.parents[1]
candidate = branch / 'ArmFitNativeBinding'
source = candidate / 'raw'
output = branch / 'ArmFitFootmanOverlay' / 'raw'
mesh_chunk = '074f2417b0d5ef0900000001'
store_chunk = '5e726d9a7200c6ef00000006'
decode = runpy.run_path(str(project / 'tools/build-stables-sky-3635.py'))['decode']
redirect = runpy.run_path(str(project / 'tools/redirect-deepseek-footman-mesh.py'))['redirect']
mesh = (source / 'chunks' / mesh_chunk).read_bytes()
mesh_names, _, _ = decode(mesh, 300)
name, digest = mesh_names[200]
public_hash, = struct.unpack_from('<Q', mesh, struct.unpack_from("<I", mesh, 32)[0] + 56)
original = (project / 'research/evidence/BP_SkeletonFootmanFromFakeDeath_Common-zen-header-study-20261028.bin').read_bytes()
blueprint = redirect(original, name.encode('ascii'), digest, public_hash)
package_id, *dependencies = json.loads((branch / 'FixedNativeBinding' / 'footman-overlay-ids.json').read_text(encoding='utf-8-sig'))
dependencies[4] = int.from_bytes(bytes.fromhex(mesh_chunk[:16]), 'little')
package_path = json.loads((branch / 'FixedNativeBinding' / 'footman-overlay-names.json').read_text())[0]
chunk = struct.pack('<Q', package_id).hex() + '00000001'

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
manifest['chunk_paths'][chunk] = '../../../DungeonCrawler/Content/' + package_path.removeprefix('/Game/') + '.uasset'
(output / 'manifest.json').write_text(json.dumps(manifest, indent=2))
print('Ordinary Footman overlay added:', chunk)


