"""Build collidable but otherwise empty test counterparts for all 40 plans.
Names and verified poses are from the branch data. Unknown poses are marked
synthetic and confined to QA. Never treat this as evidence of native geometry.
"""
from pathlib import Path
import json
import sys
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_maps import WORK, save, check_project, ensure_class

Q = HERE.parents[1]
REPORT = WORK / 'fixture-catalog.json'


def entries():
    start_rows = json.loads((Q / 'rooms/native-starts.json').read_text(encoding='utf8'))
    table = {(row['room'],row['layer'],row['objectName']): row for row in start_rows}
    catalog = json.loads((Q / 'rooms/rooms.json').read_text(encoding='utf8'))
    for floor in catalog['floors'].values():
        for room in floor['normal'] + floor['boss']:
            known, markers, floor_z = [], [], None
            for spawn in room['spawnCandidates']:
                if spawn['kind'] == 'observedFloor':
                    assert not markers
                    floor_z = spawn['location'][2]
                    continue
                assert spawn['kind'] == 'playerStart'
                key = (room['id'], spawn['layer'], spawn['objectName'])
                original = table.get(key)
                pose = original['location'] if original else [200, -180, 91]
                if not markers:
                    floor_z = pose[2] - 91
                if original:
                    assert original['sha256'] == room['layerSha256'][spawn['layer']]
                    known.append(spawn['objectName'])
                yaw = (original.get('rotation') or [0,0,0])[1] if original else 0
                markers.append(dict(layer=spawn['layer'], objectName=spawn['objectName'], location=pose,
                                    yaw=yaw, synthetic=not bool(original)))
            assert floor_z is not None
            assert set(room['layers']) == set('ADS')
            yield dict(id=room['id'], layers=room['layers'], markers=markers, known=known, floor_z=floor_z)


def catalog():
    check_project()
    ensure_class('/Game/RglQA/BP_QAStart', u.Actor)
    items = list(entries())
    assert len(items) == 40
    assert sum(len(r['known']) for r in items) == 31
    assert sum(sum(m['synthetic'] for m in r['markers']) for r in items) == 9
    packages = set()
    for row in items:
        for layer, name in row['layers'].items():
            assert name.startswith('/Game/DungeonCrawler/Maps/Dungeon/Modules/') and name not in packages
            packages.add(name)
            save(name, row['floor_z'] if layer == 'A' else None, [m for m in row['markers'] if m['layer'] == layer])
    assert len(packages) == 120
    REPORT.write_text(json.dumps(items, indent=2), encoding='utf8')
    u.log('QA-only catalog generated; no original scenery or actor code used.')


if __name__ == '__main__':
    catalog()
