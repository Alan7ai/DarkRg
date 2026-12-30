"""Call the original world cull refresh after the existing successful 5x5 flush."""
import importlib.util
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/ruins-5x5-client-3690/DungeonCrawler.exe'
HOST = ROOT / 'runtime/ruins-cull-distance-host-3692'
OUTPUT = ROOT / 'runtime/ruins-5x5-client-3693'
SOURCE = ROOT / 'tools/ruins-5x5-cull-refresh-3693.cpp'
PARENT_SHA = 'e98dcc6982ab5a28b985f62eacad9b11fac09cbf39d2572cf4cb84805fde573b'
CALL = (0x3980EC7, 'e8d4d213ff', 'DndFixedCullAfterSecondFlush')
RECEIPT, RECEIPT_SIZE = 0x14570040, 48


def load(name, script):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / script)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    sys.dont_write_bytecode = True
    navigation = load('nav3690', 'ruins-5x5-navigation-capacity-build.py')
    previous = load('compile3687', 'ruins-3x3-build.py')
    pe = load('pe3687', 'ruins-3x3-verify.py')
    capacity = load('capacity3689', 'ruins-5x5-monster-capacity-build.py')
    sha = navigation.sha
    parent = PARENT.read_bytes()
    assert sha(parent) == PARENT_SHA
    packages = json.loads((HOST/'checkpoint-hashes.json').read_bytes())
    assert {p['File'].rsplit('.',1)[1] for p in packages} == {'ucas','pak','utoc'}
    assert all(sha((HOST/p['File']).read_bytes()).upper() == p['Hash'] for p in packages)
    _, sections = pe.pe(parent)
    data_size, data_va, data_raw_size, _, data_flags = sections[b'.dnin']
    assert data_flags & 0x80000000 and not data_flags & 0x20000000
    assert data_va + data_raw_size <= RECEIPT < RECEIPT+RECEIPT_SIZE <= data_va + data_size
    assert not capacity.find_operands(parent, sections, RECEIPT, RECEIPT+RECEIPT_SIZE)
    assert RECEIPT >= 0x14570000+48 and RECEIPT+RECEIPT_SIZE < 0x14580000
    OUTPUT.mkdir()
    previous.SOURCE = SOURCE
    obj = previous.compile_object(OUTPUT)

    linker = load('link3686', 'build-ruins-sky-hr-client-3686.py')
    linker.CALLS = (CALL,)
    image = bytearray(parent)
    manifest = linker.link(image, obj)
    cursor = 0
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and parent[cursor:start] == image[cursor:start]
        cursor = end
    assert cursor == len(image)

    # Both the original second-flush CALL and its immediate failure diversion
    # remain byte-identical. The old body derives its image from that return.
    old_site = pe.file_offset(sections, 0x3980EB8, 12)
    assert parent[old_site:old_site+12] == image[old_site:old_site+12] == bytes.fromhex('e813290612e9eeed05129090')
    old_body = pe.file_offset(sections, 0x159E28D0, 40984)
    assert image[old_body:old_body+40984] == parent[old_body:old_body+40984]
    assert struct.unpack_from('<i',parent,pe.file_offset(sections,CALL[0],5)+1)[0] + CALL[0]+5 == 0x2ABE1A0
    assert [entry['rva'] for entry in manifest['patches']] == ['0x3980ec7']
    candidate = OUTPUT / 'DungeonCrawler.exe'
    candidate.write_bytes(image)
    linker.check_mapping(PARENT)
    linker.check_mapping(candidate)
    manifest.update(
        revision=3693, parentSHA256=PARENT_SHA, candidateSHA256=sha(image), sourceSHA256=sha(SOURCE.read_bytes()),
        hostRevision=3692, hostFiles=packages, nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed for parent and candidate',
        originalSecondFlush={'callRVA':'0x3980eb8','entryRVA':'0x159e37d0','returnRVA':'0x3980ebd','preserved':True},
        originalContinuationCopy={'entryRVA':'0x2abe1a0','restoredResult':True},
        nativeRefresh={'rva':'0x38d3d20','arguments':['World',None,None]},
        receipt={'rva':hex(RECEIPT),'size':RECEIPT_SIZE,'world':0,'persistent':8,'persistentKey':16,'volume':24,
                 'generation':32,'status':36,'calls':40,'nativeReturn':44,
                 'statuses':{'Unobserved':0,'VolumeUnavailable':1,'Dispatching':2,'ReturnedFalse':3,'ReturnedTrue':4}},
        gate='Exact post-flush success continuation, current ready World, generation 1, game thread, registered stock volume and curve',
        gameLaunched=False, runtimeValidated=False,
        rollback='Select exact 3690 EXE with the same 3692 host and all existing overlays.',
    )
    (OUTPUT/'patch.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(candidate,manifest['candidateSHA256'],manifest['codeSHA256'])


if __name__ == '__main__':
    main()
