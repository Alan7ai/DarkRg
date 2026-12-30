"""Author the mode-specific instant Health delta. No global GAS changes."""
from pathlib import Path
import sys
import json

Q = Path(__file__).resolve().parents[1]
NAME = 'GE_DNDRglFinish3745'
FOLDER = '/Game/DNDLocal/LowerFloor'
EFFECT = FOLDER + '/' + NAME
KEY = 'RglFatalDelta'


def author(u, hp):
    # Health is a declared property of the engine's editor test set. Both its
    # FFieldPath and owner refer to one and the same class import. Only the
    # cooked copy of this one original effect is bound to the game attribute.
    assert u.AbilitySystemLibrary.get_debug_string_from_gameplay_attribute(hp) == 'AbilitySystemTestAttributeSet.Health'
    factory = u.BlueprintFactory()
    factory.set_editor_property('ParentClass', u.GameplayEffect)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, FOLDER, u.Blueprint, factory)
    assert bp and u.BlueprintEditorLibrary.compile_blueprint(bp)
    klass = u.BlueprintEditorLibrary.generated_class(bp)
    obj = u.get_default_object(klass)
    obj.set_editor_property('DurationPolicy', u.GameplayEffectDurationType.INSTANT)
    modifier = u.GameplayModifierInfo()
    modifier.import_text('(Attribute=' + hp.export_text() + ',ModifierOp=AddBase,'
                         'ModifierMagnitude=(MagnitudeCalculationType=SetByCaller,'
                         'SetByCallerMagnitude=(DataName="' + KEY + '")))')
    obj.set_editor_property('Modifiers', [modifier])
    assert KEY in modifier.export_text(), modifier.export_text()
    assert u.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False)
    return klass


def check(u, scene, klass, asc, hp, report):
    library = u.AbilitySystemLibrary
    ge = u.get_default_object(klass)
    modifiers = ge.get_editor_property('Modifiers')
    assert len(modifiers) == 1
    text = modifiers[0].export_text()
    assert 'Health' in text and KEY in text and 'SetByCaller' in text, text
    report.update(modifier=text, attribute=hp.export_text(), effect=klass.get_path_name(), checks=[])
    for delta in (-2, -3, -0.25):
        # Do not send an actual 9999 hit to the editor fixture's low-HP pawn.
        before, ok = asc.get_gameplay_attribute_value(hp)
        assert ok
        spec = asc.make_outgoing_spec(klass, 1, asc.make_effect_context())
        assert library.get_duration_policy_from_gameplay_effect_spec_handle(spec) == u.GameplayEffectDurationType.INSTANT
        spec = library.assign_set_by_caller_magnitude(spec, KEY, float(delta))
        asc.apply_gameplay_effect_spec_to_self(spec)
        after, ok = asc.get_gameplay_attribute_value(hp)
        report['checks'].append([before, delta, after])
        assert ok and abs(after-before-delta)<.001, report


def command():
    import unreal as u
    sys.path.insert(0, str(Q/'tests/standalone_world'))
    from local_context import NeutralWorld, W
    scene = NeutralWorld()
    report = {}
    try:
        scene.setup(report)
        asc = scene.pawn.call_method('AddComponentByClass',
             (u.AbilitySystemComponent.static_class(), False, u.Transform(), False))
        asc.init_stats(u.AbilitySystemTestAttributeSet, None)
        hp = next(a for a in asc.get_all_attributes() if a.attribute_name == 'Health')
        klass = u.EditorAssetLibrary.load_blueprint_class(EFFECT) if u.EditorAssetLibrary.does_asset_exist(EFFECT) else author(u,hp)
        check(u, scene, klass, asc, hp, report)
        report['ok'] = True
    finally:
        scene.close()
        (W/'rgl-fatal-effect.json').write_text(json.dumps(report,indent=2), encoding='utf-8')


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    command()
