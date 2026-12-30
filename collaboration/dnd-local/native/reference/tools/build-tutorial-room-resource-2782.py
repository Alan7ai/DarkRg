"""Build a fixed, undeployed tutorial streaming candidate from native name batches.

Only six name entries/hash values and the documented Zen name-batch padding
change. Export bytes, all header offsets, container store and other chunks stay
identical. Native target hashes come from the three actual Refectory packages.
"""
import hashlib
import json
import shutil
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'research/evidence/2780-tutorial-room-resource-inputs'
TEMPLATE = ROOT / 'research/evidence/2777-tutorial-container-template'
OUTPUT = ROOT / 'runtime/tutorial-room-candidate-2782'
EXPECTED = 'dda43e9b9dc552fdbdf8903e294d4ccbfe2a8dcd7125a21222457de967b1fae6'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode_batch(data, start):
    count, size, version = struct.unpack_from('<IIQ', data, start)
    if not 0 < count < 4096:
        raise ValueError('Name batch count')
    pos = start + 16 + count * 10
    entries = []
    for i in range(count):
        hi, lo = data[start + 16 + count * 8 + i * 2:][:2]
        if hi & 0x80:
            raise ValueError('Only captured ASCII batches supported')
        length = (hi << 8) | lo
        name = data[pos:pos + length].decode('ascii')
        pos += length
        entries.append((name, data[start + 16 + i * 8:start + 24 + i * 8]))
    if sum(len(n) for n, _ in entries) != size:
        raise ValueError('Name bytes size')
    return entries, version, pos


def build():
    if OUTPUT.exists():
        raise ValueError('Immutable candidate already exists')
    records = json.loads((INPUT / 'name-batches.json').read_text())
    source = records[0]
    original = (INPUT / source['filename']).read_bytes()
    if digest(original) != EXPECTED:
        raise ValueError('Pinned persistent package changed')
    start, end = source['nameBatchStart'], source['nameBatchEnd']
    entries, version, actual_end = decode_batch(original, start)
    if actual_end != end or start != 60 or version != 0xc1640000:
        raise ValueError('Captured name-batch contract changed')
    changed = []
    for suffix, donor in zip('ADS', records[1:]):
        raw = (INPUT / donor['filename']).read_bytes()
        if digest(raw).upper() != donor['sha256']:
            raise ValueError('Native donor changed')
        native, donor_version, donor_end = decode_batch(raw, donor['nameBatchStart'])
        if donor_version != version or donor_end != donor['nameBatchEnd']:
            raise ValueError('Native donor batch contract changed')
        native = dict(native)
        old_short = 'Tutorial_Sewers_1_' + suffix
        old_path = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/' + old_short
        new_short = 'Ruins_Refectory_' + suffix
        new_path = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Refectory/' + new_short
        for old, new in [(old_path, new_path), (old_short, new_short)]:
            indices = [i for i, (name, _) in enumerate(entries) if name == old]
            if len(indices) != 1 or new not in native:
                raise ValueError('Exact source/target name missing')
            index = indices[0]
            entries[index] = (new, native[new])
            changed.append({'index': index, 'before': old, 'after': new, 'nativeHashHex': native[new].hex()})
    strings = b''.join(name.encode('ascii') for name, _ in entries)
    headers = b''.join(len(name).to_bytes(2, 'big') for name, _ in entries)
    batch = struct.pack('<IIQ', len(entries), len(strings), version) + b''.join(h for _, h in entries) + headers + strings
    old_pad = struct.unpack_from('<Q', original, end)[0]
    new_pad = end - start + old_pad - len(batch)
    if not 0 <= old_pad <= 4096 or not 0 <= new_pad <= 4096:
        raise ValueError('Cannot preserve all offsets using native Zen padding')
    tail_start = end + 8 + old_pad
    candidate = original[:start] + batch + struct.pack('<Q', new_pad) + bytes(new_pad) + original[tail_start:]
    if len(candidate) != len(original) or candidate[tail_start:] != original[tail_start:]:
        raise ValueError('Bytes beyond name-batch/padding changed')
    decoded, _, candidate_end = decode_batch(candidate, start)
    if decoded != entries or candidate_end + 8 + new_pad != tail_start:
        raise ValueError('Roundtrip batch/boundary mismatch')
    # No client deployment, no source container edits, no character database writes.
    shutil.copytree(TEMPLATE, OUTPUT / 'raw')
    chunk = OUTPUT / 'raw/chunks/e7f85a26470a8dd400000001'
    if chunk.read_bytes() != original:
        raise ValueError('Template persistent package differs')
    chunk.write_bytes(candidate)
    result = {'version': 1, 'sourceSHA256': digest(original), 'candidateSHA256': digest(candidate),
              'changes': changed, 'oldNameBatchPadding': old_pad, 'newNameBatchPadding': new_pad,
              'allHeaderOffsetsPreserved': True, 'allExportPayloadsPreserved': True,
              'deployment': 'not deployed', 'gameExecuted': False,
              'navigationCoverageVerified': False, 'selectedCharacterNativeInputImplemented': False}
    (OUTPUT / 'resource-change.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    build()
