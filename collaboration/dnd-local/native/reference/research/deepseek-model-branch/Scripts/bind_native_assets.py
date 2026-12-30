import json
import runpy
import shutil
import struct
from pathlib import Path

branch = Path(__file__).resolve().parents[1]
project = branch.parents[1]
base = branch / 'IoStoreCandidate'
source = base / 'readback'
output = branch / 'NativeBindingCandidate'
raw = output / 'raw'
mesh_chunk = '05135ff531d8086c00000001'
store_chunk = '5054c93e9b85646400000006'
decode = runpy.run_path(str(project / 'tools/build-stables-sky-3635.py'))['decode']

mesh = bytearray((source / 'chunks' / mesh_chunk).read_bytes())
donor = (project / 'research/evidence/SK_SkeletonFootman-zen-header-study-20261028.bin').read_bytes()
header, = struct.unpack_from('<I', mesh, 4)
name_offset, = struct.unpack_from('<I', mesh, 48)
names, version, tail = decode(mesh, name_offset)
donor_names, donor_version, _ = decode(donor, struct.unpack_from('<I', donor, 48)[0])
assert version == donor_version
assert names[1][0].endswith('Combined_Skeleton') and names[2][0].endswith('Combined_PhysicsAsset')
names[1], names[2] = donor_names[4], donor_names[2]
for slot, old_hash, new_hash in [
    (11, 0xf4ede6c275a25d9f, 0x140a2b4147e68001),
    (10, 0x4e8ba7f3fdc393af, 0xfd55c1ae1d578cb3),
]:
    offset = 5608 + 8 * slot
    assert struct.unpack_from('<Q', mesh, offset)[0] == old_hash
    struct.pack_into('<Q', mesh, offset, new_hash)
encoded = [name.encode('ascii') for name, _ in names]
batch = struct.pack('<IIQ', len(names), sum(map(len, encoded)), version)
batch += b''.join(digest for _, digest in names)
batch += b''.join(struct.pack('>H', len(name)) for name in encoded)
batch += b''.join(encoded)
assert mesh[tail:header] == bytes(4 * len(names))
new_header = name_offset + len(batch) + header - tail
struct.pack_into('<I', mesh, 4, new_header)
new_mesh = mesh[:name_offset] + batch + mesh[tail:]
assert new_mesh[new_header:] == mesh[header:]

store = bytearray((source / 'chunks' / store_chunk).read_bytes())
count, = struct.unpack_from('<I', store, 16)
ids = struct.unpack_from(f'<{count}Q', store, 20)
mesh_id = int.from_bytes(bytes.fromhex(mesh_chunk[:16]), 'little')
row = 24 + 8 * count + 16 * ids.index(mesh_id)
dep_count, dep_offset = struct.unpack_from('<II', store, row)
assert dep_count == len(names)
offset = row + dep_offset + 8
assert struct.unpack_from('<QQ', store, offset) == (0x113011b201b60d26, 0x35b4866b024cd2ca)
native_ids = json.loads((base / 'native-package-ids.json').read_text(encoding='utf-8-sig'))
struct.pack_into('<QQ', store, offset, *native_ids)

shutil.copytree(source, raw)
(raw / 'chunks' / mesh_chunk).write_bytes(new_mesh)
(raw / 'chunks' / store_chunk).write_bytes(store)
print('Native skeleton and physics imports redirected; export payload preserved.')
