"""Build the independent 3691 native navigation-volume host overlay."""
import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/ruins-sky-host-3680'
OUTPUT = ROOT / 'runtime/ruins-nav-bounds-host-3691'
CLIENT = ROOT / 'runtime/ruins-5x5-client-3690/DungeonCrawler.exe'
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
PACKAGE_CHUNK = 'e7f85a26470a8dd400000001'
OLD_STORE_CHUNK = '893bae5d40076fc400000006'
OLD_CONTAINER_ID = 0xC46F07405DAE3B89
NEW_CONTAINER_ID = 0x943DA7DDB1862B4F
NEW_STORE_CHUNK = struct.pack('<Q', NEW_CONTAINER_ID).hex() + '00000006'
OLD_STEM = 'pakchunk3680-Windows_2_P'
NEW_STEM = 'pakchunk3691-Windows_2_P'
CLIENT_SHA = 'e98dcc6982ab5a28b985f62eacad9b11fac09cbf39d2572cf4cb84805fde573b'
PACKAGE_SHA = '3ffd150b41123acddfa35413b93adce511f0c3b221eb42e50dfd7cf1ba691661'
STORE_SHA = '8c7144f06e58bd1ac392fc9c8c4183d49af699330ca035879d8deba2a9245b4e'
PAK_SHA = 'ef29eaf11272d9526b3975edb8492270079f641c8b9c254178350d2cdda987f7'
BODY_EVIDENCE = ROOT / 'research/evidence/host-navigation-config-20261108'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def export_row(data, index):
    offsets = struct.unpack_from('<15I', data)
    assert (offsets[9] - offsets[8]) % 72 == 0
    assert 0 <= index < (offsets[9] - offsets[8]) // 72
    start, size, _, _, outer = struct.unpack_from('<QQIIQ', data, offsets[8] + 72*index)
    return offsets[1]+start, size, outer


def main():
    raw_parent = PARENT / 'raw'
    package = (raw_parent / 'chunks' / PACKAGE_CHUNK).read_bytes()
    original_store = (raw_parent / 'chunks' / OLD_STORE_CHUNK).read_bytes()
    pak = PARENT / f'{OLD_STEM}.pak'
    assert sha(package) == PACKAGE_SHA and sha(original_store) == STORE_SHA and sha(pak.read_bytes()) == PAK_SHA
    assert sha(CLIENT.read_bytes()) == CLIENT_SHA

    tutorial = json.loads((BODY_EVIDENCE / 'Tutorial_Sewers_1_P.json').read_bytes())
    ruins = json.loads((BODY_EVIDENCE / 'Ruins_5x5_R_P.json').read_bytes())
    for index, expected_outer in ((5, 36), (33, 36), (36, 28), (38, 28)):
        at, size, outer = export_row(package, index)
        source = next(row for row in tutorial['Exports'] if row['Index'] == index)
        assert outer == expected_outer and package[at:at+size] == bytes.fromhex(source['Body'])
    brush_at, brush_size, _ = export_row(package, 5)
    assert brush_size == 47
    volume_at, _, _ = export_row(package, 36)
    # The NavMeshBoundsVolume's RootComponent and BrushComponent refs are
    # both signed package export index 6, the one-based counterpart of row 5.
    assert struct.unpack_from('<i', package, volume_at+13)[0] == 6
    assert struct.unpack_from('<i', package, volume_at+18)[0] == 6
    model_at, _, _ = export_row(package, 33)
    tutorial_extent = struct.unpack_from('<3d', package, model_at+32)
    ruins_model = next(row for row in ruins['Exports']
                       if row['Name'] == 'Model' and row['Outer'].startswith('NavMeshBoundsVolume'))
    ruins_extent = struct.unpack_from('<3d', bytes.fromhex(ruins_model['Body']), 32)
    assert tutorial_extent == (100.,100.,100.) and ruins_extent == (10000.,10000.,2500.)
    scale_at = brush_at+15
    original_scale = struct.unpack_from('<3d', package, scale_at)
    assert original_scale == (32.,32.,32.)
    new_scale = (ruins_extent[0]/tutorial_extent[0], ruins_extent[1]/tutorial_extent[1], original_scale[2])
    edited = bytearray(package)
    struct.pack_into('<2d', edited, scale_at, *new_scale[:2])
    assert len(edited) == len(package) and edited[:scale_at] == package[:scale_at]
    assert edited[scale_at+16:] == package[scale_at+16:]
    assert struct.unpack_from('<3d', edited, scale_at) == new_scale == (100.,100.,32.)

    store = bytearray(original_store)
    assert struct.unpack_from('<IIQ', store, 0) == (0x496F436E,5,OLD_CONTAINER_ID)
    struct.pack_into('<Q', store, 8, NEW_CONTAINER_ID)
    assert store[:8] == original_store[:8] and store[16:] == original_store[16:]
    raw = OUTPUT / 'raw'
    chunks = raw / 'chunks'
    chunks.mkdir(parents=True)
    (chunks / PACKAGE_CHUNK).write_bytes(edited)
    (chunks / NEW_STORE_CHUNK).write_bytes(store)
    shutil.copyfile(raw_parent / 'manifest.json', raw / 'manifest.json')
    shutil.copyfile(pak, OUTPUT / f'{NEW_STEM}.pak')
    toc = OUTPUT / f'{NEW_STEM}.utoc'
    log = ''
    for args in (('pack-raw', raw, toc), ('verify', toc), ('info', toc)):
        log += subprocess.check_output([RETOC,*args], text=True, stderr=subprocess.STDOUT)
    assert 'packages: 1' in log and f'FIoContainerId({NEW_CONTAINER_ID:x})' in log
    for chunk, expected in ((PACKAGE_CHUNK,edited),(NEW_STORE_CHUNK,store)):
        assert subprocess.check_output([RETOC,'get',toc,chunk]) == expected
    (OUTPUT / 'pack-verification.log').write_text(log, encoding='utf-8')
    hashes = [{'File':f'{NEW_STEM}.{ext}','Hash':sha((OUTPUT / f'{NEW_STEM}.{ext}').read_bytes()).upper()}
              for ext in ('ucas','pak','utoc')]
    (OUTPUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes,indent=2)+'\n',encoding='utf-8')
    manifest = {
        'revision':3691,'parentRawSHA256':PACKAGE_SHA,'candidateRawSHA256':sha(edited),
        'compatibleClientSHA256':CLIENT_SHA,'packageChunk':PACKAGE_CHUNK,'containerId':hex(NEW_CONTAINER_ID),
        'packagePath':json.loads((raw/'manifest.json').read_bytes())['chunk_paths'][PACKAGE_CHUNK],
        'nativeObject':{'persistentLevelExport':28,'boundsVolumeExport':36,'brushExport':5,'modelExport':33},
        'patch':{'absoluteByteOffset':scale_at,'byteCount':16,
                 'before':package[scale_at:scale_at+16].hex(),'after':edited[scale_at:scale_at+16].hex()},
        'scaleBefore':original_scale,'scaleAfter':new_scale,
        'nominalHorizontalHalfExtent':ruins_extent[:2],
        'nativeProfile':'NoCollision from ANavMeshBoundsVolume constructor 0x593883E; E27C978 initialized at 0x10C03A0',
        'unchangedCookedPackageOutsideScaleWindow':True,
        'storeDifferences':'Container ID only, imports and dependency rows exact',
        'packFiles':hashes,'gameLaunched':False,'runtimeValidated':False,
        'rollback':'Use the original 3680 sky overlay instead of 3691. Keep exact 3690 EXE.',
    }
    (OUTPUT / 'patch.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(OUTPUT,manifest['candidateRawSHA256'],hashes)


if __name__ == '__main__':
    main()
