"""Correct 2782's oversized Zen padding; relocate header tables as a real writer does."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('room2782', ROOT / 'tools/build-tutorial-room-resource-2782.py')
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)


def build():
    out = ROOT / 'runtime/tutorial-room-candidate-2794'
    assert not out.exists(), 'Immutable corrected candidate already exists'
    original = (old.INPUT / 'Tutorial_Sewers_1_P.umap').read_bytes()
    flawed = (old.OUTPUT / 'raw/chunks/e7f85a26470a8dd400000001').read_bytes()
    assert old.digest(original) == old.EXPECTED
    assert old.digest(flawed) == '815282291b3c95d3d6bf30b573c238ace929c22bf3ef07c7b8fb73eed6ae6394'
    entries, _, end = old.decode_batch(flawed, 60)
    _, _, source_end = old.decode_batch(original, 60)
    source_pad = struct.unpack_from('<Q', original, source_end)[0]
    assert source_pad < 8 and source_pad == (-source_end) % 8
    padding = (-end) % 8
    assert padding < 8
    tail = source_end + 8 + source_pad
    corrected = bytearray(original[:60] + flawed[60:end] + struct.pack('<Q', padding) + bytes(padding) + original[tail:])
    delta = len(corrected) - len(original)
    assert delta == -24
    offsets = []
    # HeaderSize + all header-relative table offsets including two empty cell maps.
    # CookedHeaderSize and payload-internal legacy/bulk offsets deliberately stay.
    for pos in [4, 24, 28, 32, 36, 40, 44, 48, 52, 56]:
        before = struct.unpack_from('<I', original, pos)[0]
        assert tail <= before <= len(original)
        struct.pack_into('<I', corrected, pos, before + delta)
        offsets.append({'fieldByteOffset': pos, 'before': before, 'after': before + delta})
    assert corrected[tail + delta:] == original[tail:]
    assert struct.unpack_from('<I', corrected, 20)[0] == struct.unpack_from('<I', original, 20)[0]
    actual, _, candidate_end = old.decode_batch(corrected, 60)
    assert actual == entries and candidate_end + 8 + padding == tail + delta
    shutil.copytree(old.TEMPLATE, out / 'raw')
    (out / 'raw/chunks/e7f85a26470a8dd400000001').write_bytes(corrected)
    result = {'version': 2794, 'supersedes': 2782, 'change': 'Zen bulk-map padding 27 -> 3; relocate header offsets -24',
              'sourceSHA256': old.digest(original), 'candidateSHA256': old.digest(corrected),
              'nameBatchPadding': padding, 'nativeAlignmentBoundAccepted': True, 'headerDelta': delta,
              'headerOffsets': offsets, 'bytesAfterNameBatchPaddingPreserved': True,
              'gameExecuted': False, 'deployed': False, 'characterInputChanged': False}
    (out / 'resource-change.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    build()
