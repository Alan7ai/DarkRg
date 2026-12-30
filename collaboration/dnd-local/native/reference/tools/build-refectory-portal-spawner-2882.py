"""Build two offline spawner resource variants from pinned native packages."""
import importlib.util
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'research/evidence'
OUT = ROOT / 'runtime/refectory-portal-spawner-2882'
SOURCE = 'Id_Spawner_New_Props_FloorPortal'
PROPS_PATH = '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/'
HASHES = {
    SOURCE: 'f67d1b54f396c7177bb75be7a8d6fed1f10d8945751d1a8b8ea7f625c3a29399',
    'Id_Props_FloorPortalScrollEscape': '9bf655606fc0da10939719ecb9b09ef95c397a57dee9e044ae204214111684f3',
    'Id_Props_FloorPortalScrollDown': 'a15c47a9ef6180bf4e7cb3a2f5d41915d889cc9ee750774c1c646f092e963de8',
    'Id_Props_PedestalPortalScrollEscape': '5eecf16e8b6891b3d7d5e1b5330f1040b230d0e399017802b7b8ab606e32792d',
}
spec = importlib.util.spec_from_file_location('room2782', ROOT / 'tools/build-tutorial-room-resource-2782.py')
zen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zen)


def read_package(name):
    package = (EVIDENCE / f'{name}-zen-header-study-20261028.bin').read_bytes()
    if zen.digest(package) != HASHES[name]:
        raise ValueError(f'Native source changed: {name}')
    return package


def build_variant(original, kind, target=None):
    target = target or 'Id_Props_FloorPortalScroll' + kind
    entries, version, end = zen.decode_batch(original, 60)
    donor, donor_version, _ = zen.decode_batch(read_package(target), 60)
    if version != donor_version:
        raise ValueError('Native name batch versions differ')
    native_hashes = dict(donor)
    for before, after in [('Id_Props_FloorPortal', target),
                          (PROPS_PATH + 'Id_Props_FloorPortal', PROPS_PATH + target)]:
        indices = [index for index, (name, _) in enumerate(entries) if name == before]
        if len(indices) != 1:
            raise ValueError(f'Ambiguous source name: {before}')
        entries[indices[0]] = (after, native_hashes[after])

    strings = b''.join(name.encode('ascii') for name, _ in entries)
    lengths = b''.join(len(name).to_bytes(2, 'big') for name, _ in entries)
    batch = (struct.pack('<IIQ', len(entries), len(strings), version)
             + b''.join(name_hash for _, name_hash in entries) + lengths + strings)
    old_padding = struct.unpack_from('<Q', original, end)[0]
    if old_padding != (-end) % 8:
        raise ValueError('Original package padding changed')
    tail = end + 8 + old_padding
    new_padding = (-(60 + len(batch))) % 8
    candidate = bytearray(original[:60] + batch + struct.pack('<Q', new_padding)
                          + bytes(new_padding) + original[tail:])
    delta = len(candidate) - len(original)
    for offset in (4, 24, 28, 32, 36, 40, 44, 48, 52, 56):
        value = struct.unpack_from('<I', original, offset)[0]
        if not tail <= value <= len(original):
            raise ValueError(f'Unexpected Zen table offset at {offset}')
        struct.pack_into('<I', candidate, offset, value + delta)
    decoded, _, decoded_end = zen.decode_batch(candidate, 60)
    if decoded != entries or decoded_end + 8 + new_padding != tail + delta:
        raise ValueError('Name batch readback differs')
    if candidate[tail + delta:] != original[tail:]:
        raise ValueError('Package tables or export payload changed')
    return candidate, {'kind': kind, 'props': target, 'headerDelta': delta,
                       'padding': new_padding, 'sha256': zen.digest(candidate)}


def main():
    original = read_package(SOURCE)
    variants = [build_variant(original, kind) for kind in ('Escape', 'Down')]
    OUT.mkdir(exist_ok=False)
    for package, record in variants:
        (OUT / f"{record['kind']}.uasset").write_bytes(package)
    report = {'sourceSHA256': HASHES[SOURCE], 'variants': [record for _, record in variants],
              'placementAssignmentImplemented': False, 'packed': False, 'deployed': False}
    (OUT / 'resource-change.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
