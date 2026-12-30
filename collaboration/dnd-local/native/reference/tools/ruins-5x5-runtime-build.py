"""Build one seeded Ruins 5x5 client from the accepted 3686 binary."""
import argparse
import hashlib
import importlib.util
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'research/evidence/ruins-5x5-20261108/generator/catalog.json'
SOURCE = ROOT / 'tools/ruins-5x5-runtime-layout.cpp'
LAYERS = ('A', 'D', 'S')
PITCH = 3200


def load(name, script):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / script)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def sha(data):
    return hashlib.sha256(data).hexdigest()


def point(value):
    if len(value) != 2 or any(type(coordinate) is not int for coordinate in value):
        raise ValueError(f'Expected integer grid coordinates, got {value}')
    return tuple(value)


def rotate(x, y, rotation):
    # Native enum 0/1/2/3: yaw 0/-90/180/+90; grid basis also preserves orientation.
    return ((x, y), (y, -x), (-x, -y), (-y, x))[rotation]


def verify(layout, catalog):
    if layout['grid'] != [5, 5] or type(layout['generation']) is not int or layout['generation'] != 1:
        raise ValueError('Expected a first-generation 5x5 layout')
    if not isinstance(layout['seed'], str) or not re.fullmatch(r'[0-9]{1,20}', layout['seed']) or int(layout['seed']) >= 2**64:
        raise ValueError('Expected the selector unsigned 64-bit seed as a decimal string')
    if catalog['moduleType'] != 5 or not 1 <= len(layout['blocks']) <= 25:
        raise ValueError('Expected 1..25 native Ruins instances')
    by_id = {asset['moduleId']: asset for asset in catalog['modules']}
    if len(by_id) != len(catalog['modules']):
        raise ValueError('Duplicate module IDs in native asset catalog')

    modules = set()
    packages = set()
    board = {}
    ports = []
    start_count = 0
    door_layers = {'A': 0, 'D': 0}
    for i, block in enumerate(layout['blocks']):
        module = block['moduleId']
        asset = by_id[module]
        if module in modules or len(module) >= 96 or not re.fullmatch(r'Id_DungeonModule_Ruins_[A-Za-z0-9_]+', module):
            raise ValueError(f'Unexpected or duplicate Ruins asset ID: {module}')
        modules.add(module)
        if block['layers'] != asset['layers'] or set(block['layers']) != set(LAYERS):
            raise ValueError(f'Cooked A/D/S mismatch for {module}')
        for path in block['layers'].values():
            if path in packages or len(path) >= 160 or not re.fullmatch(r'/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/[A-Za-z0-9_/]+', path):
                raise ValueError(f'Invalid or duplicate native layer path: {path}')
            packages.add(path)

        size = point(asset['size'])
        if point(block['size']) != size or size not in ((1, 1), (1, 2), (2, 1), (2, 2)):
            raise ValueError(f'Unsupported native size for {module}')
        footprint = set(map(point, asset['footprint']))
        if (0, 0) not in footprint or len(footprint) != size[0] * size[1]:
            raise ValueError(f'Incomplete authored footprint for {module}')
        if any(max(p[axis] for p in footprint) - min(p[axis] for p in footprint) + 1 != size[axis]
               for axis in range(2)):
            raise ValueError(f'Authored footprint disagrees with native size for {module}')
        x, y = point(block['anchor'])
        rotation = block['rotation']
        if type(rotation) is not int or not 0 <= rotation < 4 or block.get('bExitDisabled', False) is not False:
            raise ValueError(f'Invalid native rotation or exit flags for {module}')
        occupied = {(x + dx, y + dy) for u, v in footprint for dx, dy in (rotate(u, v, rotation),)}
        stated = list(map(point, block['occupied']))
        if set(stated) != occupied or len(stated) != len(occupied):
            raise ValueError(f'Rotated footprint mismatch for {module}')
        for cell in occupied:
            if cell in board or not all(0 <= coordinate < 5 for coordinate in cell):
                raise ValueError(f'Overlapping or out-of-grid placement {cell}')
            edges = sum(value in (0, 4) for value in cell)
            if (asset['cornerOnly'] and edges != 2) or (asset['edgeOnly'] and edges == 0):
                raise ValueError(f'Placement disagrees with native edge/corner flag for {module}')
            board[cell] = i

        layer = block['portalLayer']
        actor = block['portalActorNumber']
        if (layer not in door_layers or type(actor) is not int or not 0 < actor < 2**32 or
                actor not in asset['portalActorNumbersByLayer'][layer]):
            raise ValueError(f'No verified native FloorPortal point for {module} {layer}')
        door_layers[layer] += 1
        start_count += sum(start['layer'] in ('A', 'D') for start in asset['nativePlayerStarts'])
        world_x, world_y = -PITCH * (y - 2), PITCH * (x - 2)
        ports.append([(world_x + px, world_y + py, pz) for lx, ly, pz in asset['connectors']
                      for px, py in (rotate(lx, ly, rotation),)])

    if len(board) != 25 or not start_count:
        raise ValueError('Plan must fill 25 cells and include native player starts')
    # Native 0x652BDB0 pairs positions within 100 units and consumes both
    # connectors. A unique neighbor per measured point makes the resulting
    # pairs independent of native enumeration order.
    neighbor_pairs = set()
    for (x, y), left in board.items():
        for right_cell in ((x+1, y), (x, y+1)):
            right = board.get(right_cell)
            if right is not None and right != left:
                neighbor_pairs.add(tuple(sorted((left, right))))
    points = [(module, xyz) for module, connectors in enumerate(ports) for xyz in connectors]
    links = set()
    for left_index, (left, a) in enumerate(points):
        matches = [(right_index, right) for right_index, (right, b) in enumerate(points)
                   if left_index != right_index and math.dist(a, b) <= 100]
        if len(matches) > 1:
            raise ValueError(f'Ambiguous native connector pairing at {a}')
        if matches:
            _, right = matches[0]
            edge = tuple(sorted((left, right)))
            if edge not in neighbor_pairs:
                raise ValueError(f'Connector pair has no shared occupied-grid boundary at {a}')
            links.add(edge)
    reached = {0}
    while True:
        expanded = reached | {r for l, r in links if l in reached} | {l for l, r in links if r in reached}
        if reached == expanded:
            break
        reached = expanded
    if len(reached) != len(layout['blocks']):
        raise ValueError('Verified native connector positions do not connect every module')
    return {'moduleCount': len(modules), 'streamedLayerCount': len(packages), 'gridCells': len(board),
            'portalLayers': door_layers, 'nativeAuthoredStarts': start_count,
            'connectorEdgesBetweenModules': len(links)}


def header(layout):
    rows = ['static constexpr unsigned GridWidth = 5, GridHeight = 5;',
            'static constexpr ModuleSpec Plan[] = {']
    for block in layout['blocks']:
        paths = ', '.join(f'u"{block["layers"][layer]}"' for layer in LAYERS)
        x, y = block['anchor']
        width, height = block['size']
        rows.append(f'    {{u"{block["moduleId"]}", {{{paths}}}, '
                    f'{x}, {y}, {block["rotation"]}, {width}, {height}, '
                    f'{LAYERS.index(block["portalLayer"])}, {block["portalActorNumber"]}}},')
    rows.append('};')
    return '\n'.join(rows) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('layout', type=Path, help='Layout JSON produced by the local selector')
    parser.add_argument('--revision', type=int, default=3688)
    args = parser.parse_args()
    if not 3688 <= args.revision <= 9999:
        parser.error('A new revision at or above 3688 is required')
    sys.dont_write_bytecode = True
    output = ROOT / f'runtime/ruins-5x5-client-{args.revision}'
    layout_raw = args.layout.read_bytes()
    layout = json.loads(layout_raw)
    catalog_raw = CATALOG.read_bytes()
    metrics = verify(layout, json.loads(catalog_raw))

    previous = load('build3687', 'ruins-3x3-build.py')
    pe = load('pe3687', 'ruins-3x3-verify.py')
    parent = previous.PARENT.read_bytes()
    assert sha(parent) == previous.PARENT_SHA
    _, sections = pe.pe(parent)
    vs, va, raw_size, _, flags = sections[b'.dnin']
    assert flags & 0x80000000 and va + raw_size <= 0x14562300 and 0x14563000 <= va + vs
    output.mkdir()
    (output / 'layout.json').write_bytes(layout_raw)
    plan_header = output / 'ruins-5x5-runtime-plan.hpp'
    plan_header.write_text(header(layout), encoding='utf-8')

    previous.SOURCE = SOURCE
    obj = previous.compile_object(output)
    linker = load('link3686', 'build-ruins-sky-hr-client-3686.py')
    linker.CALLS = previous.CALLS
    image = bytearray(parent)
    manifest = linker.link(image, obj)
    cursor = 0
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and image[cursor:start] == parent[cursor:start]
        cursor = end
    assert cursor == len(image)
    for row in manifest['patches']:
        at = row['fileOffset']
        assert parent[at:at+5].hex() == row['before'] and image[at:at+5].hex() == row['after']

    candidate = output / 'DungeonCrawler.exe'
    candidate.write_bytes(image)
    linker.check_mapping(previous.PARENT)
    linker.check_mapping(candidate)
    source_paths = [SOURCE] + sorted(SOURCE.parent.glob('ruins-5x5-runtime-*.hpp'))
    manifest.update(
        parentSHA256=previous.PARENT_SHA, candidateSHA256=sha(image),
        nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed for parent and candidate',
        layout='layout.json', layoutSHA256=sha(layout_raw), seed=layout['seed'],
        catalog=str(CATALOG.relative_to(ROOT)), catalogSHA256=sha(catalog_raw),
        verifiedLayout=metrics, generatedPlanSHA256=sha(plan_header.read_bytes()),
        sourceSHA256={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in source_paths},
        records={'round': '0x14562300', 'layoutAssetsAndPortals': '0x14562400',
                 'matchedWords': '0x14562400', 'visibleWords': '0x1456240c',
                 'matchedCount': '0x14562418', 'visibleCount': '0x1456241c'},
        gameLaunched=False, runtimeValidated=False,
        rollback='Select exact 3686 DungeonCrawler.exe with the existing 3680 host and current model overlays.',
    )
    (output / 'patch.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(candidate, manifest['candidateSHA256'], 'seed', layout['seed'], metrics)


if __name__ == '__main__':
    main()
