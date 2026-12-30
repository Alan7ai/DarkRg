"""Separate the local factory's live class check from the legacy hit catalog."""
import ast
import json
import re


RESOURCE_CLASSES = 'framework/generation/actor-classes-3745.json'
RESOURCE_SHA256 = '52752C5CF6B173E878F8F4F6677FFD7EBE37626E27D1C5EF73702BDDFAC016BF'
LEGACY_CATALOG = 'runtime/TutorialMonsterCatalog3481.hpp'
LEGACY_SHA256 = 'E2086507C0F9F434649ECA928401A3C79EF57E51F63B26FE8BB31F6BF16D3251'
NPC_SOURCE = 'research/lower-floor-3724/build_npc_catalog.py'
NPC_SHA256 = 'D5FC2F3BF5D51CF6242FD74E3DB330EE0FD9E62A278B95FFA6B184F4F606D0E4'
CLASS_PATH = re.compile(r'/Game/DungeonCrawler/(?:Characters|Props)/.+/(BP_[A-Za-z0-9_]+)\.\1_C')
CATALOG_ROW = re.compile(r'^  "([A-Za-z0-9_]+)",?$', re.M)


def resolved_classes(read):
    result = {}
    for resource, path in json.loads(read(RESOURCE_CLASSES, RESOURCE_SHA256)).items():
        match = CLASS_PATH.fullmatch(path)
        if not match:
            raise ValueError(f'Invalid character class dependency for {resource}: {path}')
        result[resource] = match[1] + '_C'
    return result


def npc_classes(read):
    recipe = ast.parse(read(NPC_SOURCE, NPC_SHA256))
    assignment, = (
        node for node in recipe.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == 'native_npcs' for target in node.targets)
    )
    return ast.literal_eval(assignment.value)


def source(read):
    classes = set(resolved_classes(read).values())
    if not classes:
        raise ValueError('Missing configured character dependencies')
    baseline = read(LEGACY_CATALOG, LEGACY_SHA256)
    names = classes | set(CATALOG_ROW.findall(baseline)) | npc_classes(read)
    if any(not re.fullmatch(r'BP_[A-Za-z0-9_]+_C', name) or len(name) >= 64 for name in names):
        raise ValueError('Configured character name exceeds the existing catalog format')
    first, *rows = list(CATALOG_ROW.finditer(baseline))
    entries = ''.join(f'  "{name}",\n' for name in sorted(names))
    return baseline[:first.start()] + entries + baseline[rows[-1].end()+1:]


def configured_source(read, once):
    """One eligibility decision for initial selection and late resource arrival.

    Use the project's original object registry and canonical monster class.
    A class name can refine the diagnostic family but never gates selection.
    """
    snapshot = read('runtime/TutorialInventorySnapshot3031.hpp',
                    'ACB1C041D5C4598AFA5C251A9C2F56C015E98ABED883D9FA395F34B48376FDAE')
    live = snapshot[snapshot.index('static bool SnapshotLive3031('):snapshot.index('static bool SnapshotIsA3031')]
    check = read('runtime/TutorialConfiguredClassCheck.inl',
                 'E7A65109F9928BC958FE24EDD8C7148F28853990F3F99F4A2E6A9543393B3363')
    policy = read('runtime/ConfiguredSpawnFamily3727.hpp',
                  '9FB943DD65DCBD6F9F27659F2EC886DB756CB0ADBBB4460C3833FB22843E7852')
    family = read('runtime/TutorialMonsterClass3246.hpp',
                  'D8C2643D23CE7AAA5F125D1DC5B563D3F9290820CEA2FB387215C416F5D8DD5E')
    # The reference project already includes these three recognized families.
    # Keep its family numbers, including the four original trace counters.
    classify = family[family.index(' RoleU64 raw='):family.index('#ifdef DND_TUTORIAL_MONSTER_CATALOG',family.index(' RoleU64 raw='))]
    for flag in ('DND_TUTORIAL_MUMMY_VARIANTS','DND_TUTORIAL_NATIVE_BATH'):
        classify = once(classify, '#ifdef '+flag, '#if 1')
    classify = once(classify, '#ifdef DND_TUTORIAL_NATIVE_FOOTMAN_COMMON', '#if 0')
    classify = once(classify, '#elif defined(DND_TUTORIAL_NATIVE_COMPAT_BATCH)', '#else')
    getter = check[check.index(' using Class='):check.index(' if(!parent)')]
    check = once(check, getter, '''#ifdef DND_TEST_CLASS_3744
 RoleU64 parent=TestParent3744(base);
#else
''' + getter + '''#endif
''')
    check = once(check,' if(!parent)return false;', ''' if(!parent || parent==cls)return false;
 const auto classDepth=*reinterpret_cast<const int*>(cls+0x38);
 if(classDepth<1 || classDepth>128)return false;''')
    check = once(check,'depth>*reinterpret_cast<const int*>(cls+0x38)','depth>=classDepth')
    return '''
namespace configured_3744 {
using RoleU64=unsigned long long;
#ifdef DND_TEST_CLASS_3744
extern "C" bool TestLive3744(RoleU64, RoleU64);
extern "C" RoleU64 TestParent3744(RoleU64);
static bool SnapshotLive3031(RoleU64 base,RoleU64 cls){return TestLive3744(base,cls);}
#else
''' + live + '''
#endif
''' + policy.replace('#pragma once','') + '''
static bool classifyFamily(RoleU64 base, RoleU64 cls, unsigned* family){
''' + classify + '''
 return false;
}
extern "C" bool DndFixedConfiguredSpawnFamily3744(RoleU64 base,RoleU64 cls,unsigned* family){
 if(!base || !cls || !family)return false;
''' + check + '''
 const bool known=classifyFamily(base,cls,family);
 return ConfiguredSpawnFamily3727(known,true,*family);
}
}
'''


def client_source(read, once):
    return once(source(read), 'static bool TutorialCatalogClass3481',
                'extern "C" bool DndFixedResourceActorCatalog3744') + '\n' + configured_source(read, once)


def client_module():
    # Pinned local 3652 core relocations 22878, 23925 and 32533 respectively.
    # Other callers, including hit resolution, retain their original policy.
    return dict(source='reference/tools/actor-catalog-3744.cpp', hooks=[
        dict(rva='0x1500595d', expected='e82e460000', symbol='DndFixedResourceActorCatalog3744', opcode=232),
        dict(rva='0x15005d74', expected='e8a7efffff', symbol='DndFixedConfiguredSpawnFamily3744', opcode=232),
        dict(rva='0x15007f14', expected='e807ceffff', symbol='DndFixedConfiguredSpawnFamily3744', opcode=232),
    ])
