"""Pack only the data-init activation ability from the successful 2981 chain."""
import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'runtime/refectory-portal-container-2981'
OUTPUT = ROOT / 'runtime/two-module-portal-activation-only-20261107'
BASE = 'pakchunk2893-Windows_0_P'
CONTAINER_ID = 0x2CF78DFE5F1A0357
ABILITY_ID = 5344133598845722574
ABILITY_IMPORT = 16251651809679426827
ABILITY_SHA = '1c37f84c0037ef48e5eac2d3a89294fc4851e00ef99165af2e04c2c3245c95e7'


def main():
    chunk = struct.pack('<Q', ABILITY_ID).hex() + '00000001'
    store_chunk = struct.pack('<Q', CONTAINER_ID).hex() + '00000006'
    source = SOURCE / 'raw/chunks'
    ability = (source / chunk).read_bytes()
    if hashlib.sha256(ability).hexdigest() != ABILITY_SHA:
        raise ValueError('Unexpected original activation overlay bytes')
    previous = (source / store_chunk).read_bytes()
    if struct.unpack_from('<IIQ', previous) != (0x496F436E, 5, CONTAINER_ID):
        raise ValueError('Unexpected source container header')
    manifest = json.loads((SOURCE / 'raw/manifest.json').read_text())
    manifest['chunk_paths'] = {chunk: manifest['chunk_paths'][chunk]}
    package_store = struct.pack('<IIIIQ', 1, 16, 0, 0, ABILITY_IMPORT)
    header = struct.pack('<IIQIQI', 0x496F436E, 5, CONTAINER_ID, 1, ABILITY_ID, len(package_store))
    header += package_store
    tail = bytearray(previous[-40:])
    struct.pack_into('<Q', tail, 20, len(header) + 36)
    chunks = OUTPUT / 'raw/chunks'
    OUTPUT.mkdir()
    chunks.mkdir(parents=True)
    (chunks / chunk).write_bytes(ability)
    (chunks / store_chunk).write_bytes(header + tail)
    (OUTPUT / 'raw/manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    shutil.copyfile(SOURCE / f'{BASE}.pak', OUTPUT / f'{BASE}.pak')
    retoc = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
    target = OUTPUT / f'{BASE}.utoc'
    subprocess.run([retoc, 'pack-raw', OUTPUT / 'raw', target], check=True)
    subprocess.run([retoc, 'verify', target], check=True)
    report = {
        'packageIds': [ABILITY_ID],
        'sourceAbilitySHA256': ABILITY_SHA,
        'files': {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in OUTPUT.glob(f'{BASE}.*')},
        'deployed': False,
        'runtimeValidated': False,
    }
    (OUTPUT / 'manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
