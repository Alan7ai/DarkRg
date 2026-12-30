"""Use an unsaved effect and the engine's built-in test attribute set.

This runs in the branch editor project only. No game runtime or player data.
"""
from pathlib import Path
import ast
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT.parent / 'research/lower-floor-3744/Saved/Package3744'
assert u.Paths.get_project_file_path().endswith('LowerFloor3744.uproject')
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.AbilitySystemLibrary
report = {}
L = u.BlueprintEditorLibrary
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests/standalone_world'))
from local_context import NeutralWorld
from ue_traits import traits_adapter


def effect(name, attribute, tag):
    factory = u.BlueprintFactory()
    factory.set_editor_property('ParentClass', u.GameplayEffect)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset('GE_TestRgl_' + name,
        '/Game/RglEditorFixtures', u.Blueprint, factory)
    assert bp and L.compile_blueprint(bp)
    cls = L.generated_class(bp)
    obj = u.get_default_object(cls)
    report['class'] = cls.get_path_name()
    obj.set_editor_property('DurationPolicy', u.GameplayEffectDurationType.INFINITE)
    obj.set_editor_property('StackLimitCount', 1)
    obj.set_editor_property('bFactorInStackCount', False)
    modifier = u.GameplayModifierInfo()
    modifier.import_text('(Attribute=' + attribute.export_text() +
                         ',ModifierOp=AddBase,ModifierMagnitude=(MagnitudeCalculationType=SetByCaller,SetByCallerMagnitude=(DataTag=' +
                         tag.export_text() + ')))')
    report['modifier'] = modifier.export_text()
    obj.set_editor_property('Modifiers', [modifier])
    return cls


def compile_host(mapping):
    # Keep production ownership checks. Only recipe data and attribute names
    # are substituted for the engine's built-in test set.
    factory = u.BlueprintFactory()
    factory.set_editor_property('ParentClass', u.Actor)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset('BP_TestRglTraits',
        '/Game/RglEditorFixtures', u.Blueprint, factory)
    assert bp
    for name in ('RglActive3745', 'PlanReady', 'EndingRound3744'):
        assert L.add_member_variable(bp, name, L.get_basic_type_by_name('bool'))
    for name in ('PlanMatch','PlanGeneration','PlanDigest'):
        assert L.add_member_variable(bp, name, L.get_basic_type_by_name('string'))
    assert L.add_member_variable(bp, 'RoundPawn3744', L.get_object_reference_type(u.Pawn))
    assert L.add_member_variable(bp, 'RoundController3744', L.get_object_reference_type(u.PlayerController))
    env = {'u': u, 'L': L, 'bp': bp}
    exec(compile(traits_adapter.declare_source(), 'declare_test_traits.py', 'exec'), env)
    assert L.compile_blueprint(bp)
    src = (WORK / 'room_graph_3744.py').read_text(encoding='utf8')
    helpers = {'pin','wire','call','value','after','store','get','branch','valid','equal',
               'join','foreach','entry','append','current_manager','reset_ref'}
    tree = ast.parse(src)
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in helpers]
    assert len(nodes) == len(helpers)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'manager_helpers.py', 'exec'), env)
    source = traits_adapter.graph_source()
    source = source[source.index('# Assembled'):]
    env['rgl_trait_recipes'] = tuple(mapping)
    source = source.replace('DCAttributeSet.', 'AbilitySystemTestAttributeSet.')
    exec(compile(source, 'apply_test_traits.py', 'exec'), env)
    assert L.compile_blueprint(bp)
    return L.generated_class(bp)


def check_graph(pawn, asc):
    definitions = []
    attrs = {a.attribute_name: a for a in asc.get_all_attributes()}
    names = ('Strength', 'SpellDamage', 'PhysicalDamage', 'CritChance', 'CritMultiplier',
             'ArmorDamageReduction', 'DodgeChance', 'LifeSteal', 'StackingAttribute1', 'StackingAttribute2')
    for (identifier, _, _, text, delta, limit), name in zip(traits_adapter.load_recipes(), names, strict=True):
        tag = u.GameplayTag()
        tag.import_text('(TagName="' + text + '")')
        kind = effect(name + '_Graph', attrs[name], tag)
        definitions.append((identifier, name, kind.get_path_name(), text, delta, limit))
    cls = compile_host(definitions)
    host = actors.spawn_actor_from_class(cls, u.Vector(), transient=True)
    system = u.get_default_object(u.load_class(None, '/Script/Engine.KismetSystemLibrary'))
    for key, value in {'RglActive3745': True, 'PlanReady': True, 'PlanMatch': 'test',
                       'PlanGeneration': '41', 'PlanDigest': 'a'*64,
                       'RoundController3744': scene.pc, 'RoundPawn3744': pawn}.items():
        kind = {bool: 'Bool', str: 'String'}.get(type(value), 'Object')
        system.call_method('Set' + kind + 'PropertyByName', (host, key, value))
        assert host.get_editor_property(key) == value
    report['graph'] = {}
    try:
        for identifier, name, _, _, step, limit in definitions:
            base = asc.get_gameplay_attribute_value(attrs[name])[0]
            current = report['graph'][identifier] = {'start': base, 'values': []}
            for n in range(1, limit + 1):
                for _ in range(2):
                    host.call_method('ApplyRglTrait3745', (identifier, 'map-' + str(n)))
                    assert host.get_editor_property('RglTraitApplied3745'), (identifier, n)
                amount = asc.get_gameplay_attribute_value(attrs[name])[0]
                current['values'].append(amount)
                assert abs(amount - base - float(step) * n) < 0.0001, (identifier, n, amount)
                assert len(host.get_editor_property('RglTraitClaims3745')) == n
                assert len(host.get_editor_property('RglTraitHandles3745')) == 1
            handle = host.get_editor_property('RglTraitHandles3745')[0]
            assert asc.remove_active_gameplay_effect(handle, 1)
            assert abs(asc.get_gameplay_attribute_value(attrs[name])[0] - base) < 0.0001
            host.call_method('AuditRglTraits3745', ())
            assert host.get_editor_property('RglTraitAuditPassed3745')
            assert abs(asc.get_gameplay_attribute_value(attrs[name])[0] - amount) < 0.0001
            host.call_method('ClearRglTraits3745', ())
            assert not host.get_editor_property('RglTraitClaims3745')
            current['cleared'] = asc.get_gameplay_attribute_value(attrs[name])[0]
            assert abs(current['cleared'] - base) < 0.0001
    finally:
        actors.destroy_actor(host)


def check(pawn):
    asc = pawn.call_method('AddComponentByClass', (u.AbilitySystemComponent.static_class(),False,u.Transform(),False))
    assert asc
    report['owner'] = asc.get_owner().get_name()
    asc.init_stats(u.AbilitySystemTestAttributeSet, None)
    attribute = next(a for a in asc.get_all_attributes() if a.attribute_name == 'Strength')
    report['attribute'] = lib.get_debug_string_from_gameplay_attribute(attribute)
    before, found = asc.get_gameplay_attribute_value(attribute)
    assert found
    report['before'] = before
    tag = u.GameplayTag()
    tag.import_text('(TagName="Data.SetByCaller.StrengthBase")')
    report['tag'] = tag.export_text()
    cls = effect('Strength', attribute, tag)
    spec = asc.make_outgoing_spec(cls, 1, asc.make_effect_context())
    assert lib.get_duration_policy_from_gameplay_effect_spec_handle(spec) == u.GameplayEffectDurationType.INFINITE
    spec = lib.assign_tag_set_by_caller_magnitude(spec, tag, 3.0)
    handle = asc.apply_gameplay_effect_spec_to_self(spec)
    report['initial'] = asc.get_gameplay_attribute_value(attribute)[0]
    report['stacks'] = lib.get_active_gameplay_effect_stack_count(handle)
    report['measurements'] = []
    assert report['stacks'] == 1
    for value in (3, 6, 9, 12, 15, 18, 3):
        asc.update_active_gameplay_effect_set_by_caller_magnitude(handle, tag, float(value))
        actual, found = asc.get_gameplay_attribute_value(attribute)
        magnitude = asc.get_gameplay_effect_magnitude(handle, attribute)
        report['measurements'].append([value, actual, magnitude])
        assert found and abs(actual - before - value) < 0.0001 and abs(magnitude - value) < 0.0001
    assert asc.remove_active_gameplay_effect(handle, 1)
    report['after'] = asc.get_gameplay_attribute_value(attribute)[0]
    assert report['after'] == before
    check_graph(pawn, asc)


scene = NeutralWorld()
try:
    report['context'] = {}
    scene.setup(report['context'])
    check(scene.pawn)
    report['ok'] = True
except Exception:
    report['error'] = traceback.format_exc()
    raise
finally:
    scene.close()
    (WORK / 'rgl-gas-effects.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
