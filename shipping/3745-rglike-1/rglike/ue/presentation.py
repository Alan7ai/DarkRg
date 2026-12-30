"""Closed set of room thumbnails and trait families for the authored UI.

The run slot supplies only the room identity. Texture references are all
compiled from the local, verified game catalog. Unknown identities are blank.
"""
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf8'))

def thumbnail_index():
    """Native single-room textures used for both previews and the live map."""
    rooms = read('rooms/rooms.json')['floors']
    cards = read('rooms/preview/room-previews.json')['rooms']
    textures = {}
    for floor, kinds in rooms.items():
        for kind in ('normal', 'boss'):
            for room in kinds[kind]:
                identifier = room['id']
                preview = cards[identifier]
                item = preview['thumbnail']
                package = room['mapImage']
                if (identifier in textures or room['size'] != [1, 1]
                        or preview['floor'] != floor or preview['kind'] != kind
                        or not package.startswith('/Game/DungeonCrawler/Data/Art/DungeonModuleMapImage/')
                        or item['class'] != 'Texture2D' or item['rotationDegrees'] != 0
                        or item['packagePath'] != package
                        or item['objectPath'] != package + '.' + package.rsplit('/', 1)[-1]):
                    raise ValueError('Unverified dungeon preview ' + identifier)
                textures[identifier] = item['objectPath']
    return textures

def build_index():
    catalog = read('traits/barbarian.json')
    groups = {build['id']: build['label'] for build in catalog['builds']}
    out = []
    for family, label in groups.items():
        ids = [item['id'] for item in catalog['traits'] if item['buildId'] == family]
        assert ids and label and family.replace('-', '').isalnum()
        out.append(('Build' + family.title().replace('-', ''), label, ids))
    return out

def bonus_steps():
    """UI deltas are integer points or percentage points of this boon alone."""
    result = {}
    for row in read('traits/barbarian.json')['traits']:
        suffix = '%' if row['description'].endswith('%') else ''
        amount = Decimal(str(row['effect']['delta'])) * (100 if suffix else 1)
        if (amount <= 0 or amount != int(amount) or
                not row['description'].endswith(' +' + str(int(amount)) + suffix)):
            raise ValueError('Map stat label and native magnitude disagree for ' + row['id'])
        if row['id'] in result:
            raise ValueError('Duplicate boon ' + row['id'])
        result[row['id']] = (int(amount), suffix, row['maxPicks'])
    return result
