"""Compile a fixture variant for the neutral editor journey, never for packaging.
The command, deck, combat, room, payout, archive and trait rules are untouched.
The native game's attribute class, effect classes and bare PlayerStart class
are unavailable in an editor-only project. Adapt only those data bindings.
"""
from pathlib import Path
import hashlib
import json
import sys
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
Q = HERE.parents[1]
D = Q.parent
sys.path[:0] = [str(HERE), str(Q), str(Q / 'ue'), str(D / 'framework/ue')]
from make_maps import check_project, WORK, QA
from ue_traits import traits_adapter
from assemble import compose, replace, NAME

INFO = WORK / 'fixture-adapter.json'
NAMES = ('Strength', 'SpellDamage', 'PhysicalDamage', 'CritChance', 'CritMultiplier',
         'ArmorDamageReduction', 'DodgeChance', 'LifeSteal', 'StackingAttribute1', 'StackingAttribute2')
EFFECTS = '/Game/RglQA/Effects/'
MARKER = '/Game/RglQA/BP_QAStart'
ASSET_ROOT = '/Game/RglQA/BP_QAJourney_'
INPUT = '/Game/DNDLocal/LowerFloor/BP_DNDRglPromptInput'


def recipes():
    items = []
    for original, name in zip(traits_adapter.load_recipes(), NAMES, strict=True):
        identifier, _, _, tag, step, limit = original
        package = EFFECTS + 'GE_Trial_' + name
        path = package + '.' + package.rsplit('/',1)[1] + '_C'
        items.append((identifier, name, path, tag, step, limit))
    return tuple(items)


def digest(content):
    return hashlib.sha256(content.encode('utf8')).hexdigest()


def variant():
    check_project()
    source = compose()
    original = source
    real = traits_adapter.graph_source()
    mapped = replace(real, repr(traits_adapter.load_recipes()), repr(recipes()))
    assert mapped.count('DCAttributeSet.') == 2
    mapped = mapped.replace('DCAttributeSet.', 'AbilitySystemTestAttributeSet.')
    source = replace(source, real, mapped)
    source = replace(source, 'B="DCAttributeSet.Health"', 'B="AbilitySystemTestAttributeSet.Health"')
    source = replace(source, 'rr_same_string(marker_short, "DCPlayerStart")',
                     'rr_same_string(marker_short, "BP_QAStart_C")')
    signature = hashlib.sha256(source.encode('utf8'))
    # Include variables used by the source generator as well as the graph text.
    paths = [Q / 'ue/author.py', Q / 'ue/presentation.py', Q / 'ue_input/author_input.py',
             Q / 'ue_input/modal.py', Q / 'ue_input/click_events.py', Q / 'ue_ui/author_ui.py',
             Q / 'rooms/preview/room-previews.json', Q / 'core/format.json', Q / 'core/traits.json',
             Path(__file__).resolve()]
    for path in paths:
        if path.is_file():
            signature.update(path.read_bytes())
    fixture = ASSET_ROOT + signature.hexdigest()[:16]
    source = replace(source, 'asset = "/Game/DNDLocal/LowerFloor/' + NAME + '"',
                     'asset = "' + fixture + '"')
    director = original[original.index('def build_rgl_director():'):original.index('\nbuild_rgl_director()')]
    assert director in source and 'RglMapSuspend3745' in director
    return source, {'asset': fixture, 'source_sha256': digest(original), 'fixture_sha256': digest(source),
                    'substitutions': ['alternate test asset name', 'AbilitySystemTestAttributeSet',
                                      '10 effect class bindings', 'BP_QAStart_C', 'test health attribute name']}


def adapter():
    source, report = variant()
    asset = report['asset']
    assert asset.startswith(ASSET_ROOT)
    if not u.EditorAssetLibrary.does_asset_exist(asset):
        origin = Q / 'ue/author.py'
        preamble = origin.read_text(encoding='utf8').split('source=compose(')[0]
        env = {'__file__':str(origin), '__name__':'qa_manager'}
        exec(compile(preamble, str(origin), 'exec'), env)
        env['WORK'] = WORK
        env['rgl_input_class'] = u.EditorAssetLibrary.load_blueprint_class(INPUT)
        assert env['rgl_input_class']
        local = WORK/'fixture-journey.py'
        assert local.resolve() == QA/'Saved/Package3744/fixture-journey.py'
        local.write_text(source, encoding='utf8')
        exec(compile(source, str(local), 'exec'), env)
        assert env['bp'].get_path_name().split('.')[0] == asset
    cls = u.EditorAssetLibrary.load_blueprint_class(asset)
    assert cls and cls.get_path_name().startswith(asset+'.')
    INFO.write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    adapter()
