import json
import runpy
import shutil
import struct
from pathlib import Path

branch = Path(__file__).resolve().parents[1]
project = branch.parents[1]
base = branch / 'FixedIoStoreCandidate'
source = base / 'readback'
output = branch / 'FixedNativeBinding'
raw = output / 'raw'
mesh_chunk = 'bf54d57a8720b74b00000001'
store_chunk = '5e726d9a7200c6ef00000006'
decode = runpy.run_path(str(project / 'tools/build-stables-sky-3635.py'))['decode']

mesh = bytearray((source / 'chunks' / mesh_chunk).read_bytes())
donor = (project / 'research/evidence/SK_SkeletonFootman-zen-header-study-20261028.bin').read_bytes()
header, = struct.unpack_from('<I', mesh, 4)
name_offset, = struct.unpack_from('<I', mesh, 48)
names, version, tail = decode(mesh, name_offset)
donor_names, donor_version, _ = decode(donor, struct.unpack_from('<I', donor, 48)[0])
assert version == donor_version
assert names[11][0].endswith('Fixed_Skeleton') and names[5][0].endswith('Fixed_PhysicsAsset')
names[11], names[5] = donor_names[4], donor_names[2]
for slot, old_hash, new_hash in [
    (11, 0x4ad63483c64d75e4, 0x140a2b4147e68001),
    (10, 0x1d1bc0392351b4f9, 0xfd55c1ae1d578cb3),
]:
    offset = 5592 + 8 * slot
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
native_ids = json.loads((base / 'native-package-ids.json').read_text(encoding='utf-8-sig'))
for slot, native_id in zip((11, 5), native_ids, strict=True):
    struct.pack_into('<Q', store, row + dep_offset + 8 * slot, native_id)

shutil.copytree(source, raw)
(raw / 'chunks' / mesh_chunk).write_bytes(new_mesh)
(raw / 'chunks' / store_chunk).write_bytes(store)
print('Native skeleton and physics imports redirected; export payload preserved.')


