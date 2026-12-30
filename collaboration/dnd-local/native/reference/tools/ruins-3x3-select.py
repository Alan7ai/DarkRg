"""Choose verified native slot inputs for one reproducible 3x3 test map."""
import hashlib
import math
import random
import re


BRIDGE = 'Id_DungeonModule_Ruins_TowerBridge_Destroyed'
CELLS = tuple((x, y) for y in range(3) for x in range(3))
CELL_SET = set(CELLS)
PITCH = 3200


def world(cell):
    # 3686 consumer 0x668C780: grid X -> world +Y, grid Y -> world -X.
    x, y = cell
    return (-PITCH * (y - 1), PITCH * (x - 1))


def rotate(point, rotation):
    # Native 0x652DF10 sends yaw 0/-90/180/+90 into the level transform.
    x, y = point
    return ((x, y), (y, -x), (-x, -y), (-y, x))[rotation]


def footprint(anchor, rotation, bridge):
    if not bridge:
        return (anchor,)
    # TowerBridge A spans two cells from its local origin toward local -X.
    x, y = anchor
    wx, wy = rotate((-PITCH, 0), rotation)
    return (anchor, (x + wy // PITCH, y - wx // PITCH))


def connectors(asset, anchor, rotation):
    ox, oy = world(anchor)
    return tuple((ox + x, oy + y, z)
                 for lx, ly, z in asset['connectors']
                 for x, y in (rotate((lx, ly), rotation),))


def matched_pairs(a, b, left, right):
    aw, bw = world(a), world(b)
    axis = int(aw[0] == bw[0])
    seam = (aw[axis] + bw[axis]) / 2
    side = 1 - axis
    return sum(
        abs((p[axis] + q[axis]) / 2 - seam) <= 100
        and abs((p[side] + q[side]) / 2 - aw[side]) <= PITCH / 2
        and math.dist(p, q) <= 100
        for p in left for q in right
    )


def eligible_at(asset, cell):
    edge_count = sum(v in (0, 2) for v in cell)
    return (not asset['cornerOnly'] or edge_count == 2) and (not asset['edgeOnly'] or edge_count > 0)


def adjacent(cell):
    x, y = cell
    return ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))


def verify_asset(asset):
    module = asset['moduleId']
    if not re.fullmatch(r'Id_DungeonModule_Ruins_[A-Za-z0-9_]+', module) or len(module) >= 96:
        raise ValueError(f'Invalid Ruins module ID {module}')
    if asset['size'] != ([1, 2] if module == BRIDGE else [1, 1]):
        raise ValueError(f'Unexpected native size for {module}')
    if any(type(asset[k]) is not bool for k in ('cornerOnly', 'edgeOnly')):
        raise ValueError(f'Unknown native placement restriction for {module}')
    layers = asset['layers']
    if set(layers) != {'A', 'D', 'S'} or len(set(layers.values())) != 3 or any(
        len(layer) >= 160 or not re.fullmatch(r'/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/[A-Za-z0-9_/]+', layer)
        for layer in layers.values()
    ):
        raise ValueError(f'Invalid A/D/S package set for {module}')
    if not asset['portalActorNumbers'] or any(
        type(n) is not int or not 0 < n < 0x100000000 for n in asset['portalActorNumbers']
    ):
        raise ValueError(f'No verified native portal spawner number for {module}')
    if not asset['connectors'] or any(
        len(point) != 3 or not all(math.isfinite(v) for v in point)
        for point in asset['connectors']
    ):
        raise ValueError(f'No verified connector geometry for {module}')


def select(assets, seed):
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError('Seed must be an unsigned 64-bit integer')
    ordered = sorted(assets, key=lambda asset: asset['moduleId'])
    for asset in ordered:
        verify_asset(asset)
    ids = {asset['moduleId'] for asset in ordered}
    packages = {path for asset in ordered for path in asset['layers'].values()}
    if BRIDGE not in ids or len(ids) != len(ordered) or len(ids) < 8 or len(packages) != 3 * len(ids):
        raise ValueError('Need unique native IDs and A/D/S packages for a tower bridge and at least seven 1x1 modules')
    rng = random.Random(seed)
    bridge = next(asset for asset in ordered if asset['moduleId'] == BRIDGE)
    modules = [asset for asset in ordered if asset is not bridge]
    board = {}
    placements = []
    used = set()
    # Precompute exact connector positions once for each legal native slot.
    options = {cell: [] for cell in CELLS}
    for cell in CELLS:
        for asset in modules:
            if eligible_at(asset, cell):
                for rotation in range(4):
                    options[cell].append((asset, cell, rotation, (cell,), connectors(asset, cell, rotation)))
        rng.shuffle(options[cell])
    bridge_options = []
    for cell in CELLS:
        for rotation in range(4):
            occupied = footprint(cell, rotation, True)
            if set(occupied) <= CELL_SET and all(eligible_at(bridge, p) for p in occupied):
                bridge_options.append((bridge, cell, rotation, occupied, connectors(bridge, cell, rotation)))
    rng.shuffle(bridge_options)

    def place(option):
        asset, _, _, occupied, points = option
        module = asset['moduleId']
        if module in used or any(cell in board for cell in occupied):
            return False
        for cell in occupied:
            for other in adjacent(cell):
                if other in board and not matched_pairs(cell, other, points, board[other][4]):
                    return False
        used.add(module)
        placements.append(option)
        for cell in occupied:
            board[cell] = option
        return True

    def undo(option):
        asset, _, _, occupied, _ = option
        placements.pop()
        used.remove(asset['moduleId'])
        for cell in occupied:
            del board[cell]

    def fill():
        if len(board) == 9:
            return any(option[2] for option in placements)
        free = (cell for cell in CELLS if cell not in board)
        # Constrain the cells touching placed neighbors first.
        cell = min(free, key=lambda p: (-sum(q in board for q in adjacent(p)), len(options[p])))
        for option in options[cell]:
            if place(option):
                if fill():
                    return True
                undo(option)
        return False

    for option in bridge_options:
        if place(option):
            if fill():
                break
            undo(option)
    else:
        raise ValueError('No complete 3x3 placement with this measured native connector pool')

    blocks = [{
        'moduleId': asset['moduleId'], 'size': asset['size'], 'layers': asset['layers'],
        'anchor': list(cell), 'rotation': rotation, 'occupied': [list(p) for p in occupied],
        'portalActorNumber': rng.choice(sorted(set(asset['portalActorNumbers']))),
    } for asset, cell, rotation, occupied, _ in placements]
    seams = [{'cells': [list(a), list(b)], 'matchedPairs': matched_pairs(a, b, board[a][4], board[b][4])}
             for a in CELLS for b in adjacent(a)
             if b in board and a < b and board[a] is not board[b]]
    assert len(blocks) == 8 and len(seams) == 11 and all(s['matchedPairs'] for s in seams)
    return {'seed': str(seed), 'grid': [3, 3], 'generation': 1,
            'selection': 'Seeded local slot selection from verified native assets',
            'rotationRva': '0x652df10', 'nativeLayoutConsumerRva': '0x668c780',
            'blocks': blocks, 'seams': seams}


def cpp_plan(plan):
    rows = []
    for block in plan['blocks']:
        paths = ', '.join(f'u"{block["layers"][layer]}"' for layer in ('A', 'D', 'S'))
        x, y = block['anchor']
        width, height = block['size']
        rows.append(f'    {{u"{block["moduleId"]}", {{{paths}}}, '
                    f'{x}, {y}, {block["rotation"]}, {width}, {height}, {block["portalActorNumber"]}}},')
    return 'static constexpr ModuleSpec Plan[] = {\n' + '\n'.join(rows) + (
        '\n};\nstatic_assert(sizeof(Plan) / sizeof(Plan[0]) == ModuleCount);\n'
    )
