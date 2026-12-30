"""Package the four original Ruins NPC classes in the local project's fixed-size class catalog."""
import hashlib
import json
from pathlib import Path
import re


root = Path(__file__).resolve().parents[2]
parent_hash = 'ed05d8d33dde081a175dcaa581d76099e2098ca3cedbde806ae8a6e85689f000'
native_npcs = {
    'BP_Expressman_C', 'BP_ExpressmanOtto_C', 'BP_TrainingDummy_CharacterBase_C',
    'BP_GoblinSmuggler_C',
}
# The factory already accepts every class with one of these four prefixes before
# consulting the sorted catalog. Reclaim one duplicate row per prefix.
prefix_matches = {
    'BP_SkeletonGuardman': 'BP_SkeletonGuardman_Common_C',
    'BP_SkeletonSwordman_': 'BP_SkeletonSwordman_Common_C',
    'BP_LivingArmor_': 'BP_LivingArmor_Common_C',
    'BP_Mimic_': 'BP_Mimic_Large_Flat_Common_C',
}


def serialize(rows):
    return b''.join(name.encode('ascii').ljust(64, b'\0') for name in rows)


def main():
    original_source = (root / 'runtime/TutorialMonsterCatalog3481.hpp').read_text()
    old = re.findall(r'^\s*"([^"]+)",?\s*$', original_source, re.M)
    if len(old) != 372 or old != sorted(set(old)) or max(map(len, old)) >= 64:
        raise ValueError('Unexpected parent class catalog')
    first_pass = (root / 'runtime/TutorialMonsterClass3246.hpp').read_text()
    prefixes = ','.join(f'"{p}"' for p in prefix_matches)
    if ('const char* prefixes[]={' + prefixes) not in first_pass:
        raise ValueError('Expected first-pass class families are missing')
    redundant = set(prefix_matches.values())
    if not redundant <= set(old) or native_npcs.intersection(old):
        raise ValueError('Unexpected NPC catalog starting state')
    new = sorted(set(old).difference(redundant).union(native_npcs))
    for name in old:
        if name not in new and not any(name.startswith(p) for p in prefix_matches):
            raise ValueError(f'Lost existing class {name}')
    parent = (root / 'runtime/highroller-loot-3714/DungeonCrawler.exe').read_bytes()
    if hashlib.sha256(parent).hexdigest() != parent_hash:
        raise ValueError('Wrong 3714 parent')
    before, after = serialize(old), serialize(new)
    if len(after) != len(before) or parent.count(before) != 1:
        raise ValueError('Expected one complete matching compatibility catalog')
    packaged = parent.replace(before, after, 1)
    if packaged.count(after) != 1 or packaged.replace(after, before, 1) != parent:
        raise ValueError('Content outside the catalog changed')
    output = root / 'runtime/lower-floor-3724/npc'
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'DungeonCrawler.exe'
    temporary = target.with_suffix('.tmp')
    temporary.write_bytes(packaged)
    with temporary.open('rb') as file:
        digest = hashlib.file_digest(file, 'sha256').hexdigest()
    if digest != hashlib.sha256(packaged).hexdigest():
        raise ValueError('Packaged NPC catalog readback failed')
    temporary.replace(target)
    manifest = {
        'version': 3724,
        'client': {'path': target.relative_to(root).as_posix(), 'sha256': digest, 'parentSHA256': parent_hash},
        'originalNpcClasses': sorted(native_npcs), 'coveredByExistingPrefixes': prefix_matches,
        'records': len(new), 'bytesPerRecord': 64,
        'verified': 'All bytes outside the local gameplay catalog match 3714; all original class matches preserved.',
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(digest)


if __name__ == '__main__':
    main()
