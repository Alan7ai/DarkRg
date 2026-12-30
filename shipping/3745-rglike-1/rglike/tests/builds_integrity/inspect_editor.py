"""Run only as a commandlet in the separate UE authoring project."""
from pathlib import Path
import json
import sys
import traceback
import unreal as u

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT.parent / 'research/lower-floor-3744/Saved/Package3744'
assert u.Paths.get_project_file_path().endswith('LowerFloor3744.uproject')
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
details = {}


def attempt(name, action):
    try:
        obj = action()
        details[name] = str(obj)[:3300]
        return obj
    except Exception as exc:
        details[name] = str(exc)[:450]


def describe(name, obj):
    if obj:
        details[name] = ' '.join(n for n in dir(obj) if not n.startswith('_') and not n.startswith('K2_'))


for name in ('AbilitySystemTestPawn', 'AbilitySystemTestAttributeSet', 'GameplayEffect',
             'AbilitySystemComponent', 'AbilitySystemBlueprintLibrary', 'GameplayAttribute',
             'GameplayModifierInfo', 'GameplayEffectModifierMagnitude', 'GameplayTag', 'SetByCallerFloat',
             'AttributeSet', 'AttributeDefaults', 'GameplayEffectDurationType', 'GameplayModMagnitudeCalculation'):
    describe(name, getattr(u, name, None))

pawn = u.StaticMeshActor
attrs = u.load_class(None, '/Script/GameplayAbilities.AbilitySystemTestAttributeSet')
actor = attempt('spawn', lambda: actors.spawn_actor_from_class(pawn, u.Vector(), transient=True))
try:
    details["abilities"] = [n for n in dir(u) if 'AbilitySystem' in n or 'SetByCaller' in n]
    library = u.get_default_object(u.load_class(None, '/Script/GameplayAbilities.AbilitySystemBlueprintLibrary'))
    describe('ability_library', library)
    details['signatures'] = {n: str(getattr(u.AbilitySystemComponent,n).__doc__)[:370]
        for n in ['init_stats','make_effect_context', 'make_outgoing_spec', 'get_all_attributes',
                  'get_gameplay_attribute_value','apply_gameplay_effect_spec_to_self',
                  'get_gameplay_effect_magnitude','update_active_gameplay_effect_set_by_caller_magnitude']}
    asc = attempt('asc', lambda: actor.add_component_by_class(u.AbilitySystemComponent,False,u.Transform(),False))
    if not asc:
        asc = attempt('newasc', lambda: u.new_object(u.AbilitySystemComponent, outer=actor))
    attempt('owner', lambda: asc.get_owner())
    attempt('init', lambda: asc.init_stats(attrs, None))
    attempt('ascAttributes', lambda: asc.get_all_attributes())
    attempt('actorAttrs', lambda: actor.get_components_by_class(u.AbilitySystemComponent))
    attempt('authority', lambda: actor.has_authority())
    for name in ['spawned_attributes', 'default_starting_data', 'bAutoActivate']:
        attempt(name, lambda: asc.get_editor_property(name))
    attr = attempt('attr', lambda: asc.get_attribute_set(attrs))
    attempt('after', lambda: asc.get_all_attributes())
    attribute = u.GameplayAttribute()
    attempt('attrText', lambda: attribute.export_text())
    attempt('attrActual', lambda: [a.export_text() for a in asc.get_all_attributes()][:5])
    attempt('current', lambda: asc.get_gameplay_attribute_value(asc.get_all_attributes()[0]))
    attempt('attributeName', lambda: attribute.get_editor_property('attribute_name'))
    attempt('mana', lambda: attr.get_editor_property('Mana'))
    attempt('modText', lambda: u.GameplayModifierInfo().export_text())
    attempt('modifierText', lambda: u.GameplayEffectModifierMagnitude().export_text())
    attempt('ownerAttr', lambda: actor.get_class().get_name())
    attempt('lib', lambda: library.get_class().get_name())
    attempt('world', lambda: actor.get_world().get_name())
    attempt('module', lambda: u.Paths.project_dir())
finally:
    if actor:
        actors.destroy_actor(actor)
    (WORK / 'rgl-gas-survey.json').write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding='utf-8')
