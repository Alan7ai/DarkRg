import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess

EVIDENCE = Path(__file__).resolve().parent
ROOT = EVIDENCE.parents[2]
OUT = ROOT / 'runtime/pedestal-direct-material-overlay-20261108'
PACKAGE = '/Game/DungeonCrawler/Props/Common/PedestalPortal/BP_PedestalPortalScrollBase'
BASE = 'pakchunk2895-Windows_1_P'
ACTIVATION = ROOT / 'runtime/two-module-portal-activation-only-20261107'
OFFSET = 8344


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    source = (EVIDENCE/'BP_PedestalPortalScrollBase.bin').read_bytes()
    if digest(source) != '2420981adf9170b30ba22bd90eb1d6150a1af2eeb0534223e2acd8d08b075bb0':
        raise ValueError('Unexpected original Blueprint package')
    if source[OFFSET-12:OFFSET+4] != bytes.fromhex('9effffff9effffff01000000bcffffff'):
        raise ValueError('Unexpected mesh and material template fields')
    candidate = source[:OFFSET] + b'\xbb' + source[OFFSET+1:]
    output = (EVIDENCE/'object-refs.log').read_text(encoding='utf-8')
    section = output.split('ASSET PedestalPortal/BP_PedestalPortalScrollBase\n',1)[1]
    dependencies = section.splitlines()[0].removeprefix('IMPORTS ').split(' | ')
    if len(dependencies) != 7:
        raise ValueError('Unexpected native Blueprint imports')

    OUT.mkdir()
    raw = OUT/'raw'
    (raw/'chunks').mkdir(parents=True)
    names = OUT/'package-names.json'
    names.write_text(json.dumps([PACKAGE,*dependencies]))
    ids = subprocess.check_output([ROOT/'tools/dotnet10/dotnet.exe',
                                   ROOT/'tools/DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll',
                                   f'--package-id-list={names}'])
    package_id, *import_ids = json.loads(ids.splitlines()[-1])
    chunk = struct.pack('<Q',package_id).hex()+'00000001'
    (raw/'chunks'/chunk).write_bytes(candidate)
    cid = 0xDFFF6CE6EF31BCF0
    store_chunk = struct.pack('<Q',cid).hex()+'00000006'
    store = struct.pack('<IIII',len(import_ids),16,0,0) + struct.pack(f'<{len(import_ids)}Q',*import_ids)
    header = struct.pack('<IIQIQI',0x496f436e,5,cid,1,package_id,len(store))+store
    previous = (ACTIVATION/'raw/chunks/57031a5ffe8df72c00000006').read_bytes()
    tail = bytearray(previous[-40:])
    struct.pack_into('<Q',tail,20,len(header)+36)
    (raw/'chunks'/store_chunk).write_bytes(header+tail)
    package_path = '../../../DungeonCrawler/Content/' + PACKAGE.removeprefix('/Game/') + '.uasset'
    (raw/'manifest.json').write_text(json.dumps(dict(chunk_paths={chunk:package_path},
                                                  version='ReplaceIoChunkHashWithIoHash',
                                                  mount_point='../../../')))
    shutil.copyfile(ACTIVATION/'pakchunk2893-Windows_0_P.pak',OUT/(BASE+'.pak'))
    retoc = ROOT/'tools/retoc-v0.1.5/retoc.exe'
    utoc = OUT/(BASE+'.utoc')
    subprocess.run([retoc,'pack-raw',raw,utoc],check=True)
    subprocess.run([retoc,'verify',utoc],check=True)
    if struct.unpack_from('<Q',utoc.read_bytes(),56)[0] != cid:
        raise ValueError('Container ID mismatch')
    manifest = dict(SourceSHA256=digest(source), PackageSHA256=digest(candidate),
                    Package=PACKAGE, Export='DCSkeletalMesh_GEN_VARIABLE', Offset=OFFSET,
                    Before='bcffffff', After='bbffffff',
                    BeforeMaterial='MI_FloorPortal', AfterMaterial='MI_FloorPortal_Glow_Blue',
                    PackageId=package_id, ImportedPackageIds=import_ids,
                    Files=[dict(Name=p.name, Length=p.stat().st_size, SHA256=digest(p.read_bytes()))
                           for p in sorted(OUT.glob(BASE+'.*'))],
                    Restore='Remove only the three newly staged exact-hash overlay files',
                    Deployed=False, RuntimeValidated=False)
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(OUT)


if __name__ == '__main__':
    main()

