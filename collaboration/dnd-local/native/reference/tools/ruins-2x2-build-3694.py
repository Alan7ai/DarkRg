"""Build the exact 2x2 scale comparison from the verified 3693 client."""
import importlib.util
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'runtime/ruins-5x5-client-3693/DungeonCrawler.exe'
OUTPUT = ROOT/'runtime/ruins-2x2-client-3694'
SOURCE = ROOT/'tools/ruins-2x2-layout-3694.cpp'
CATALOG = ROOT/'research/evidence/ruins-5x5-20261108/performance/3694-assets/catalog-corrected.json'
PLAN = ROOT/'research/evidence/ruins-5x5-20261108/performance/3694-assets/layout.json'
ALT = ROOT/'research/evidence/ruins-5x5-20261108/performance/3694-2x2'
PARENT_SHA = '754328d123b1edd7829f75e54ad0a1854e8b04f87725263fdbc1c723c14f47fe'
CALLS = (
    (0x63DA5CB,'e84085600f','DndFixedPreTravel'),
    (0x3980E21,'e8ba240612','DndFixedFirstFlush'),
    (0x3980EB8,'e813290612','DndFixedSecondFlush'),
    (0x666EDA0,'e81b5d370f','DndFixedPortalCopy'),
)
NAV_GUARDS = (
    (0x159ECAAD,'83b88409000005',2),
    (0x159ECABE,'83b88809000005',2),
    (0x159ECAE0,'83b8c00b000018',4),
)


def load(name, script):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/script)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_layout(layout, catalog, rotate):
    assert layout['grid'] == [2, 2] and layout['generation'] == 1
    assert catalog['moduleType'] == 5 and len(layout['blocks']) == 4
    previous = json.loads((ROOT/'runtime/ruins-5x5-client-3688/layout.json').read_bytes())
    accepted_layers = {block['moduleId']: block['layers'] for block in previous['blocks']}
    assets = {asset['moduleId']: asset for asset in catalog['modules']}
    cells = {}
    points = []
    layer_paths = set()
    starts = 0
    module_ids = set()
    for block in layout['blocks']:
        module = block['moduleId']
        assert module not in module_ids
        module_ids.add(module)
        asset = assets[module]
        assert block['size'] == asset['size'] == [1, 1] and asset['footprint'] == [[0, 0]]
        assert block['layers'] == asset['layers'] == accepted_layers[module]
        layer_paths.update(block['layers'].values())
        x, y = block['anchor']
        cell = x, y
        assert cell in {(0,0), (0,1), (1,0), (1,1)} and cell not in cells
        assert block['occupied'] == [[x, y]] and block.get('bExitDisabled', False) is False
        cells[cell] = module
        rot = block['rotation']
        assert type(rot) is int and 0 <= rot < 4
        assert block['portalLayer'] == 'A'
        portal = block['portalActorNumber']
        assert type(portal) is int and portal > 0
        assert any(point['layer'] == 'A' and point['actorNumber'] == portal and point['location'] is not None
                   for point in asset['portalPoints'])
        starts += sum(start['layer'] in ('A','D') for start in asset['nativePlayerStarts'])
        assert asset['connectors']
        center_x, center_y = (0.5-y)*3200, (x-0.5)*3200
        for a, b, z in asset['connectors']:
            px, py = rotate(a, b, rot)
            points.append((cell, (center_x+px, center_y+py, z)))

    links = set()
    for i, (cell, xyz) in enumerate(points):
        matched = [other for j, (other, point) in enumerate(points)
                   if j != i and other != cell and math.dist(xyz, point) <= 100]
        assert len(matched) <= 1
        if matched:
            other = matched[0]
            assert sum(abs(a-b) for a,b in zip(cell,other)) == 1
            links.add(frozenset((cell,other)))
    assert len(links) == 4 and len(layer_paths) == 12 and starts > 0
    return {'moduleCount':4, 'streamedLayerCount':12, 'gridCells':4, 'nativeAuthoredStarts':starts,
            'portalLayers':{'A':4, 'D':0}, 'connectorEdgesBetweenModules':len(links)}


def reserve_unwind_file_space(parent):
    # The parent's .dnim table has only 52 raw padding bytes left. Increase
    # file backing without moving any virtual address, then shift final .fixdn.
    image = bytearray(parent)
    pe, = struct.unpack_from('<I', image, 60)
    opt = pe + 24
    table = opt + struct.unpack_from('<H', image, pe + 20)[0]
    sections = {}
    for i in range(struct.unpack_from('<H', image, pe + 6)[0]):
        at = table + 40*i
        name, size, va, raw_size, raw = struct.unpack_from('<8s4I', image, at)
        sections[name.rstrip(b'\0')] = at, size, va, raw_size, raw
    meta, meta_size, meta_va, meta_raw_size, meta_raw = sections[b'.dnim']
    code, _, code_va, code_raw_size, code_raw = sections[b'.fixdn']
    extra, = struct.unpack_from('<I', image, opt+36)
    assert extra == 512 and meta_size <= meta_raw_size < meta_raw_size+extra <= code_va-meta_va
    assert meta_raw+meta_raw_size == code_raw and code_raw+code_raw_size == len(parent)
    assert sections[b'.fixdn'][4] == max(section[4] for section in sections.values())
    assert not any(image[meta_raw+meta_size:code_raw])
    image[code_raw:code_raw] = bytes(extra)
    initialized_size, = struct.unpack_from('<I', image, opt+8)
    updates = ((opt+8, initialized_size+extra), (meta+16, meta_raw_size+extra), (code+20, code_raw+extra))
    for at, value in updates:
        struct.pack_into('<I', image, at, value)
    # Removing the new pad and undoing the three metadata edits recovers
    # the exact original file, including all prior .fixdn bytes.
    restored = bytearray(image)
    del restored[code_raw:code_raw+extra]
    for at, _ in updates:
        restored[at:at+4] = parent[at:at+4]
    assert restored == parent
    return bytes(image), {'offset':code_raw, 'bytes':extra, 'headerFields':[at for at,_ in updates]}


def main():
    sys.dont_write_bytecode=True
    base=load('basebuild','ruins-3x3-build.py')
    old=load('layoutbuild','ruins-5x5-runtime-build.py')
    pe=load('pe','ruins-3x3-verify.py')
    link=load('link','build-ruins-sky-hr-client-3686.py')
    plan_path, catalog_path = ((PLAN, CATALOG) if PLAN.is_file() and CATALOG.is_file()
                               else (ALT/'layout.json', ALT/'catalog.json'))
    plan_raw = plan_path.read_bytes()
    catalog_raw = catalog_path.read_bytes()
    layout = json.loads(plan_raw)
    metrics = verify_layout(layout, json.loads(catalog_raw), old.rotate)
    header=old.header(layout).replace('GridWidth = 5, GridHeight = 5','GridWidth = 2, GridHeight = 2')
    parent=PARENT.read_bytes()
    assert old.sha(parent)==PARENT_SHA
    prepared, growth=reserve_unwind_file_space(parent)
    _,sections=pe.pe(prepared)
    OUTPUT.mkdir()
    (OUTPUT/'layout.json').write_bytes(plan_raw)
    (OUTPUT/'catalog-corrected.json').write_bytes(catalog_raw)
    (OUTPUT/'ruins-2x2-plan-3694.hpp').write_text(header,encoding='utf-8')
    base.SOURCE=SOURCE
    obj=base.compile_object(OUTPUT)
    link.CALLS=CALLS
    image=bytearray(prepared)
    manifest=link.link(image,obj)
    cursor=0
    for start,end in manifest['changedFileRanges']:
        assert cursor<=start and prepared[cursor:start]==image[cursor:start]
        cursor=end
    assert cursor==len(image)
    nav_changes=[]
    for rva,before,value in NAV_GUARDS:
        at=pe.file_offset(sections,rva,7)
        assert prepared[at:at+7].hex()==before and image[at:at+7].hex()==before
        image[at+6]=value
        nav_changes.append({'rva':hex(rva),'before':before,'after':image[at:at+7].hex()})
        manifest['changedFileRanges'].append((at+6,at+7))
    manifest['changedFileRanges'].sort()
    cursor=0
    for start,end in manifest['changedFileRanges']:
        assert cursor<=start and prepared[cursor:start]==image[cursor:start]
        cursor=end
    assert cursor==len(image)
    # The existing refresh entry, return site, native call, nav pool algorithm,
    # base monster registry and all unrelated core logic are retained.
    refresh=pe.file_offset(sections,0x159ECCA0,1744)
    assert prepared[refresh:refresh+1744]==image[refresh:refresh+1744]
    refresh_call=pe.file_offset(sections,0x3980EC7,5)
    assert prepared[refresh_call:refresh_call+5]==image[refresh_call:refresh_call+5]
    nav_at=pe.file_offset(sections,0x159EC8F0,940)
    nav_code=bytes(image[nav_at:nav_at+940])
    assert sum(a!=b for a,b in zip(prepared[nav_at:nav_at+940],nav_code))==3
    candidate=OUTPUT/'DungeonCrawler.exe'
    candidate.write_bytes(image)
    link.check_mapping(PARENT)
    link.check_mapping(candidate)
    manifest.update(
        revision=3694,parentSHA256=PARENT_SHA,candidateSHA256=old.sha(image),
        layoutSHA256=old.sha(plan_raw),catalogSHA256=old.sha(catalog_raw),verifiedLayout=metrics,
        generatedPlanSHA256=old.sha(header.encode()),sourceSHA256=old.sha(SOURCE.read_bytes()),
        unwindFileBackingGrowth=growth,navigationGuardPatches=nav_changes,navigationPayload={'rva':'0x159ec8f0','bytes':940,'sha256':old.sha(nav_code)},
        unchangedRefresh={'rva':'0x159ecca0','bytes':1744,'sha256':old.sha(image[refresh:refresh+1744])},
        records={'round':'0x14562300','matchedWords':'0x14562400','visibleWords':'0x1456240c',
                 'matchedCount':'0x14562418','visibleCount':'0x1456241c',
                 'portalWorld':'0x145624a8','qualifiedCopies':'0x145624b0','portals':'0x145624b8',
                 'portalStride':40,'navigationReceipt':'0x14570000','cullReceipt':'0x14570040'},
        hostRevision=3692,hostFiles=json.loads((ROOT/'runtime/ruins-cull-distance-host-3692/checkpoint-hashes.json').read_bytes()),
        comparison={'grid':[2,2],'modules':4,'moduleLayers':12,'environmentLayers':1,
                    'hostNavigationHorizontalHalfExtent':10000,'cullDistancePairs':[[150,3200],[151,6400],[600,6400],[601,7500]],
                    'nativeWorldCenters':[[1600,-1600],[1600,1600],[-1600,-1600],[-1600,1600]]},
        nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed for parent and candidate',
        gameLaunched=False,runtimeValidated=False,
        rollback='Use exact 3693 EXE and identical 3692 host/model overlays.',
    )
    (OUTPUT/'patch.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(candidate,manifest['candidateSHA256'],manifest['codeSHA256'],metrics)


if __name__=='__main__':
    main()

