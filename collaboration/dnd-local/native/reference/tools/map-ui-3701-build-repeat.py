"""Build the repeat-round map adapter without changing the stable 3693 gameplay base."""
import importlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
base = importlib.import_module('map-ui-3701-build')
ROOT = base.ROOT
OUTPUT = ROOT / 'runtime/map-ui-3701-repeat-r2'
TOOLS = ROOT / 'tools'
CATALOG = ROOT / 'research/evidence/ruins-5x5-20261108/generator/catalog.json'

EXTRA_CALLS = (
    (0x63DA5CB, 'e84085600f', 'DndFixedPreTravel'),
    (0x3980E21, 'e8ba240612', 'DndFixedFirstFlush'),
    (0x3980EB8, 'e813290612', 'DndFixedSecondFlush'),
    (0x666EDA0, 'e81b5d370f', 'DndFixedPortalCopy'),
    (0x5976DDB, None, 'DndFixedNavTileBudget'),
    (0x3980EC7, 'e8d4bd0612', 'DndFixedCullAfterSecondFlush'),
)

ADOPT = '''    bool preparedThisTravel = false;
    if (portal_round::GameThread(image)) {
        auto& state = LayoutState(image);
        const auto getWorld = reinterpret_cast<Address (*)(Address)>(image + 0x63E1D70);
        const auto travelWorld = getWorld(context);
        const auto oldWorld = round.world;
        const bool untouched = round.stage == Untouched && !state.key.nonce;
        const bool completed = round.stage == ReadyForNativeSpawn && state.key.nonce &&
            !round.slots.data && !round.slots.count && !round.slots.capacity &&
            OldRoundExtracted(image, state.key, oldWorld);
        LayoutInput layout;
        if ((untouched || completed) && ReadLayout(image, layout) &&
            Live(image, travelWorld) && CanAdopt(layout.key, state.key, completed, oldWorld, travelWorld)) {
            auto clear = [](void* object, unsigned bytes) {
                auto target = static_cast<volatile unsigned char*>(object);
                for (unsigned i = 0; i < bytes; ++i) target[i] = 0;
            };
            clear(&round, sizeof(round));
            auto& assets = Assets(image);
            clear(&assets, sizeof(assets));
            StorePlan(state, layout, oldWorld, travelWorld);
            round.generation = static_cast<unsigned>(state.key.generation);
            round.stage = ResourceRejected;
            state.status = 1;
            round.manager = Manager(image, &round.preflightReason);
            if (round.manager) {
                round.expected[0] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_A");
                round.expected[1] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_D");
                round.expected[2] = portal_round::Intern(image, u"/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_S");
                round.preflightReason = SlotPreparationRejected;
                if (PrepareSlots(image, round)) {
                    round.preflightReason = PreflightAccepted;
                    round.stage = ResourcesPrepared;
                    state.status = 2;
                    preparedThisTravel = true;
                }
            }
        }
    }
    if (!preparedThisTravel) return;
'''


def replace(source, before, after, count=1):
    if source.count(before) != count:
        raise ValueError(f'Unexpected parent source count: {before[:80]!r}')
    return source.replace(before, after)


def catalog_header():
    catalog = json.loads(CATALOG.read_bytes())
    assert len(catalog['modules']) < 32 and catalog['moduleType'] == 5
    records, portal_cases = [], []
    for i, item in enumerate(catalog['modules']):
        width, height = item['size']
        assert set(map(tuple, item['footprint'])) == {(x, y) for y in range(height) for x in range(width)}
        assert len(item['moduleId']) < 96 and all(len(p) < 160 for p in item['layers'].values())
        paths = ', '.join(f'u"{item["layers"][layer]}"' for layer in ('A', 'D', 'S'))
        records.append(f'    {{u"{item["moduleId"]}", {{{paths}}}, 0, 0, 0, {width}, {height}, 0, 0}},')
        conditions = []
        for layer, name in enumerate(('A', 'D')):
            actors = sorted(set(item['portalActorNumbersByLayer'].get(name, [])))
            assert all(0 < actor < 65536 for actor in actors)
            if actors:
                terms = ' || '.join(f'number == {actor}' for actor in actors)
                conditions.append(f'(layer == {layer} && ({terms}))')
        assert conditions
        portal_cases.append(f'        case {i}: return ' + ' || '.join(conditions) + ';')
    return '\n'.join(['static constexpr ModuleSpec Catalog[] = {', *records, '};',
                      'static constexpr unsigned CatalogCount = sizeof(Catalog) / sizeof(Catalog[0]);',
                      'inline bool ValidPortal(unsigned module, unsigned layer, unsigned number) {',
                      '    switch (module) {', *portal_cases, '        default: return false;',
                      '    }', '}']) + '\n'


def source(name):
    return (TOOLS / name).read_text(encoding='utf-8-sig')


def prepare_sources(output):
    (output / 'round-catalog.generated.inc').write_text(catalog_header(), encoding='utf-8')

    assets = source('ruins-5x5-runtime-assets.hpp')
    assert assets.count('Plan[i]') == 2
    assets = assets.replace('Plan[i]', 'PlanFor(image)[i]')
    assets = replace(assets, 'packages[LayerCount]', 'packages[MaxLayers]')
    assets = replace(assets, 'portals[ModuleCount]', 'portals[MaxModules]')
    assets = replace(assets, 'i < ModuleCount', 'i < LayoutState(image).count')
    (output / 'round-assets.generated.inc').write_text(assets, encoding='utf-8')

    layout = source('ruins-5x5-runtime-layout.cpp')
    for include in ('two-module-fixed-resource-preflight-3658.hpp', 'two-module-portal-round.hpp',
                    'ruins-5x5-runtime-plan-contract.hpp'):
        layout = replace(layout, f'#include "{include}"\n', '')
    layout = replace(layout, '#include "ruins-5x5-runtime-assets.hpp"', '#include "round-assets.generated.inc"')
    layout = replace(layout, '#include "ruins-5x5-runtime-sky-streaming.hpp"',
                     f'#include "{(TOOLS / "ruins-5x5-runtime-sky-streaming.hpp").as_posix()}"')
    start = layout.index('    if (round.stage == Untouched && portal_round::GameThread(image)) {')
    end = layout.index('    reinterpret_cast<void (*)(Address, Address, unsigned char, Address)>', start)
    layout = layout[:start] + ADOPT + layout[end:]
    layout = replace(layout,
                     'if (round.stage == ResourcesPrepared && portal_round::GameThread(image) && TutorialGM(image, world)) {',
                     'const auto& input = LayoutState(image);\n'
                     '    if (round.stage == ResourcesPrepared && world != input.retiredWorld && world != input.travelWorld &&\n'
                     '        portal_round::GameThread(image) && TutorialGM(image, world)) {')
    layout = replace(layout, 'const bool assetsReady = RecheckAssets(image, round);',
                     'const bool assetsReady = SourceStillCurrent(image) && RecheckAssets(image, round);')
    layout = replace(layout, 'round.stage = ResourceRejected;\n        }\n    }\n    reinterpret_cast<Flush>',
                     'round.world = world;\n            round.stage = AbortLoad;\n        }\n    }\n    reinterpret_cast<Flush>')
    layout = replace(layout, 'reinterpret_cast<void*>(gs), 1, true, false};',
                     'reinterpret_cast<void*>(gs), round.generation, true, false};')
    layout = replace(layout, 'OldStreamsGone(image, world, round) && RecheckAssets(image, round) &&',
                     'SourceStillCurrent(image) && OldStreamsGone(image, world, round) && RecheckAssets(image, round) &&')
    layout = replace(layout, 'FixedRuinsTicket3659& ticket, NativeSlotArray595& prepared,',
                     'FixedRuinsTicket3659& ticket, NativeSlotArray595& prepared, const ModuleSpec* plan,')
    layout = replace(layout, 'CommitFixedRuins3659(ticket, round.slots,',
                     'CommitFixedRuins3659(ticket, round.slots, PlanFor(image),')
    for declaration in (
        'static bool RecheckAssets(Address image, Round& round) {',
        'static bool PrepareSlots(Address image, Round& round) {',
        'static bool Ready(Address image, Address world, Round& round, Address gm) {',
    ):
        layout = replace(layout, declaration,
                         declaration + '\n    const auto ModuleCount = static_cast<int>(LayoutState(image).count);')
    layout = replace(layout, 'volatile Address moduleLevels[LayerCount];',
                     'const unsigned LayerCount = 3 * ModuleCount;\n    volatile Address moduleLevels[MaxLayers];')
    layout = replace(layout, 'NativeLayoutSlot595 slots[ModuleCount];', 'NativeLayoutSlot595 slots[MaxModules];')
    layout = replace(layout, 'const ModuleSpec* plan,', 'const ModuleSpec* plan, int ModuleCount,')
    layout = replace(layout, 'round.slots, PlanFor(image),',
                     'round.slots, PlanFor(image), static_cast<int>(LayoutState(image).count),')
    start = layout.index('inline FixedRuinsCommit3659 CommitFixedRuins3659(')
    end = layout.index('extern "C" __attribute__((noinline)) void DndFixedSecondFlush', start)
    layout = (layout[:start].replace('Plan[i]', 'PlanFor(image)[i]') +
              replace(layout[start:end], 'Plan[i]', 'plan[i]') +
              layout[end:])
    assert 'Plan[i]' not in layout
    (output / 'round-layout.generated.inc').write_text(layout, encoding='utf-8')

    nav = source('ruins-5x5-navigation-capacity.cpp')
    nav = replace(nav, 'Read<unsigned>(gs, 0xB48) != 1',
                  '!Read<unsigned>(round, 4) || Read<unsigned>(gs, 0xB48) != Read<unsigned>(round, 4)')
    nav = replace(nav, 'Read<int>(gs, 0xBC0) != 24',
                  'Read<unsigned>(gs, 0xBC0) != dnd_round3701::LayoutState(image).count')
    (output / 'round-nav.generated.inc').write_text(nav, encoding='utf-8')

    cull = replace(source('ruins-5x5-cull-refresh-3693.cpp'), '#include "two-module-portal-round.hpp"\n', '')
    cull = replace(cull, 'generation != 1', '!generation')
    (output / 'round-cull.generated.inc').write_text(cull, encoding='utf-8')

    mini = replace(source('map-ui-3701.cpp'), '#include "two-module-portal-round.hpp"\n', '')
    mini = replace(mini, 'generation != 1 || (stage >= SlotsSubmitted && Read<unsigned>(round, 4) != generation) ||',
                   '!dnd_round3701::AcceptMapGeneration(stage, generation, Read<unsigned>(round, 4),\n'
                   '                                           Read<Address>(world, 0x1B0), state) ||')
    mini = replace(mini, 'RemovingStatic = 2, SlotsSubmitted = 3, ReadyForSpawn = 4',
                   'RemovingStatic = 2, ReadyForSpawn = 4')
    (output / 'map-ui.generated.inc').write_text(mini, encoding='utf-8')


def main():
    parent = base.PARENT.read_bytes()
    assert base.digest(parent) == base.PARENT_SHA
    pe = importlib.import_module('ruins-3x3-verify')
    _, sections = pe.pe(parent)
    check_operands = importlib.import_module('ruins-5x5-monster-capacity-build').find_operands
    assert not check_operands(parent, sections, 0x14571000, 0x14579000)
    vs, va, raw, _, flags = sections[b'.dnin']
    assert flags & 0x80000000 and va + raw <= 0x14571000 < 0x14579000 <= va + vs

    OUTPUT.mkdir(exist_ok=True)
    candidate = OUTPUT / 'DungeonCrawler.exe'
    if candidate.exists():
        raise FileExistsError(candidate)
    prepare_sources(OUTPUT)
    compiler = importlib.import_module('ruins-3x3-build')
    compiler.SOURCE = TOOLS / 'map-ui-3701-repeat.cpp'
    obj = compiler.compile_object(OUTPUT)
    linker = importlib.import_module('build-ruins-sky-hr-client-3686')
    patches = []
    for rva, expected, name in (*base.CALLS, *EXTRA_CALLS):
        at = base.offset(parent, rva, 5)
        original = parent[at:at+5]
        if expected is None:
            nav = json.loads((ROOT / 'runtime/ruins-5x5-client-3690/patch.json').read_bytes())
            expected = next(p['after'] for p in nav['patches'] if int(p['rva'], 16) == rva)
        assert original.hex() == expected and original[0] == 0xE8
        patches.append((rva, expected, name))
    linker.CALLS = tuple(patches)
    reserve = importlib.import_module('ruins-2x2-build-3694').reserve_unwind_file_space
    prepared, growth = reserve(parent)
    image = bytearray(prepared)
    manifest = linker.link(image, obj)
    for rva in base.TESTS:
        at = base.offset(parent, rva, 5)
        old = bytes.fromhex('4883784000')
        new = bytes.fromhex('84c00f1f00')
        assert parent[at:at+5] == image[at:at+5] == old
        image[at:at+5] = new
        manifest['changedFileRanges'].append((at, at+5))
        manifest['patches'].append(dict(rva=hex(rva), fileOffset=at, before=old.hex(), after=new.hex()))
    cursor = 0
    manifest['changedFileRanges'].sort()
    for start, end in manifest['changedFileRanges']:
        assert cursor <= start and prepared[cursor:start] == image[cursor:start]
        cursor = end
    assert cursor == len(image)
    for patch in manifest['patches']:
        at = patch['fileOffset']
        assert parent[at:at+5].hex() == patch['before'] and image[at:at+5].hex() == patch['after']
        if 'entryRva' in patch:
            assert int(patch['rva'], 16) + 5 + struct.unpack_from('<i', image, at+1)[0] == int(patch['entryRva'], 16)
    with candidate.open('xb') as out:
        out.write(image)
    linker.check_mapping(base.PARENT)
    linker.check_mapping(candidate)
    assert candidate.read_bytes() == image
    sources = [TOOLS / n for n in ('map-ui-3701-repeat.cpp', 'map-ui-3701-round.hpp', 'map-ui-3701.cpp',
                                  'map-ui-3701-publish-layout.cjs')]
    sources += sorted(OUTPUT.glob('*.generated.inc'))
    manifest.update(revision='3701-repeat', parentSHA256=base.PARENT_SHA, candidateSHA256=base.digest(image),
                    sourcesSHA256={str(p.relative_to(ROOT)): base.digest(p.read_bytes()) for p in sources},
                    catalogSHA256=base.digest(CATALOG.read_bytes()), unwindFileBackingGrowth=growth,
                    nativeImageMapping='SEC_IMAGE_NO_EXECUTE passed on parent and candidate',
                    controllerOption='layoutInputEnabled', roundOffset='0x14562300', layoutStateOffset='0x14571000',
                    gameLaunched=False, runtimeValidated=False,
                    rollback='Select the original 3693 EXE and its unchanged overlays.')
    (OUTPUT / 'patch.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(manifest['candidateSHA256'], manifest['codeSHA256'])


if __name__ == '__main__':
    main()



