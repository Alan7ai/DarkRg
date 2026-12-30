"""Configure the native blue-door ability to activate after its data is assigned."""
import importlib.util
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'research/evidence/GA_FloorPortalScroll_Activate1-zen-header-study-20261028.bin'
OUTPUT = ROOT / 'runtime/refectory-blue-activation-2925'
spec = importlib.util.spec_from_file_location('zen', ROOT / 'tools/build-tutorial-room-resource-2782.py')
zen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(zen)


def build_activation(original, expected_hash):
    if zen.digest(original) != expected_hash:
        raise ValueError('Native activation ability source changed')
    hashes = json.loads((ROOT / 'research/evidence/2925-blue-activation-namehash.json').read_text(encoding='utf-8-sig'))
    entries, version, end = zen.decode_batch(original, 60)
    matching = [index for index, (name, _) in enumerate(entries) if name == hashes['Before']]
    if len(matching) != 1:
        raise ValueError('Expected one existing activation trigger name')
    index = matching[0]
    if entries[index][1] != struct.pack('<Q', int(hashes['BeforeHashHex'], 16)):
        raise ValueError('Native trigger name hash differs')
    entries[index] = (hashes['After'], struct.pack('<Q', int(hashes['AfterHashHex'], 16)))
    strings = b''.join(name.encode('ascii') for name, _ in entries)
    batch = (struct.pack('<IIQ', len(entries), len(strings), version)
             + b''.join(digest for _, digest in entries)
             + b''.join(len(name).to_bytes(2, 'big') for name, _ in entries) + strings)
    old_padding = struct.unpack_from('<Q', original, end)[0]
    if old_padding != (-end) % 8:
        raise ValueError('Native name padding changed')
    tail = end + 8 + old_padding
    padding = (-(60 + len(batch))) % 8
    candidate = bytearray(original[:60] + batch + struct.pack('<Q', padding) + bytes(padding) + original[tail:])
    delta = len(candidate) - len(original)
    for field in (4, 24, 28, 32, 36, 40, 44, 48, 52, 56):
        value = struct.unpack_from('<I', original, field)[0]
        if not tail <= value <= len(original):
            raise ValueError('Unexpected header table boundary')
        struct.pack_into('<I', candidate, field, value + delta)
    if candidate[tail + delta:] != original[tail:]:
        raise ValueError('Activation ability exports or import tables changed')
    decoded, _, candidate_end = zen.decode_batch(candidate, 60)
    if decoded != entries or candidate_end + 8 + padding != tail + delta:
        raise ValueError('Name batch roundtrip failed')
    return candidate, {
        'sourceSHA256': zen.digest(original), 'candidateSHA256': zen.digest(candidate),
        'before': hashes['Before'], 'after': hashes['After'], 'headerDelta': delta,
        'allBytesAfterNameBatchPreserved': True, 'nativeAnimationAndEffectUnchanged': True,
        'runtimeActivationVerified': False,
    }


def main():
    candidate, report = build_activation(SOURCE.read_bytes(),
        'eb5161798d74b5e3857d8d42273fb6580a96d6eedc6f9bb1d5dd6628c1df7c92')
    OUTPUT.mkdir(exist_ok=False)
    (OUTPUT / 'GA_FloorPortalScroll_Activate1.uasset').write_bytes(candidate)
    (OUTPUT / 'resource-change.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(OUTPUT)


if __name__ == '__main__':
    main()
