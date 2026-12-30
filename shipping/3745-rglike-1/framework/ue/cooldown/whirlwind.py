"""Attach the stock V2 Whirlwind cooldown to an observed local cast, once.

The router in run 162706643 returned true from CommitAbilityCooldown without
granting the skill tag. Its V2 ability has only Activate and Animating. The
cooldown is referenced by the skill itself. Keep native effects authoritative.
"""
from pathlib import Path
import json

# Frozen, decoded V2 inputs for this build. Nothing is read from a live game.
_DATA = json.loads(Path(__file__).with_name("whirlwind-v2.json").read_text(encoding="utf-8"))
_ROW = _DATA["Id_SkillEffect_Whirlwind_Cooldown"]
_SKILL = _DATA["Id_Skill_Whirlwind"]
TAG, = _ROW["GrantedTags[179]"]
ASSET_TAG, = _ROW["AssetTags[180]"]
CLASS_PATH = _ROW["EffectClass[1]"]
DURATION_TAG = _DATA["durationTag"]
SECONDS = _ROW["Duration[4]"] / 1000.0
assert _ROW["EventTag[2]"] == "Event.Skill.Active.On"
assert TAG == _SKILL["SkillCooldownTag[17]"] == "State.Character.Skill.Cooldown.Whirlwind"
assert _SKILL["SkillCooldownEffect[18]"].endswith("/Id_SkillEffect_Whirlwind_Cooldown")
assert ASSET_TAG == "Type.Effect.Cooldown" and DURATION_TAG == "Data.SetByCaller.Duration"
assert CLASS_PATH.endswith("/GE_Dur_TagOnly.GE_Dur_TagOnly_C") and 0 < SECONDS < 120

DECLARE = '''
L.add_function_graph(bp, "LabWhirlwindCooldown3745")
_lab_cd = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "LabWhirlwindCooldown3745")
_lab_cd.add_graph_input_parameter("Router", L.get_object_reference_type(u.GameplayAbility))
_lab_cd.add_graph_input_parameter("Component", L.get_object_reference_type(u.AbilitySystemComponent))
for _cd_name, _cd_type in {
    "LabSpinChecked3745": L.get_basic_type_by_name("bool"),
    "LabSpinClass3745": L.get_class_reference_type(u.GameplayEffect),
    "LabSpinSpec3745": L.get_struct_type(u.load_object(None, "/Script/GameplayAbilities.GameplayEffectSpecHandle")),
    "LabSpinHandle3745": L.get_struct_type(u.load_object(None, "/Script/GameplayAbilities.ActiveGameplayEffectHandle")),
    "LabSpinMonitor3745": L.get_basic_type_by_name("bool"),
    "LabSpinOwner3745": L.get_object_reference_type(u.AbilitySystemComponent),
}.items():
    assert L.add_member_variable(bp, _cd_name, _cd_type)
'''

# Called after CaptureWhirlwind3745 has finished iterating the ASC, or from the
# original guarded finish path if the pair was never sampled simultaneously.
GRANT = '''
    component_api = "/Script/GameplayAbilities.AbilitySystemComponent"
    system, math = "KismetSystemLibrary", "KismetMathLibrary"
    cd_field = "WhirlwindCooldown3745"
    cd_tag = '(TagName="@TAG@")'
    cd_once = "LabSpinChecked3745"

    def cooling(component):
        return value(math, "Greater_IntInt",
                     A=value(component_api, "GetGameplayTagCount", self=component, GameplayTag=cd_tag), B="0")

    def check_context(flow, route, component):
        flow, _, current, current_anim, current_asc = local(flow)
        flow, _ = branch(flow, equal(current_anim, get(observer)))
        flow, _ = branch(flow, equal(current_asc, component))
        flow, _ = branch(flow, valid(route))
        flow, _ = branch(flow, equal(route, get(skill)))
        _, flow = branch(flow, get(conflict))
        return live(flow, route, current, component)

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "LabWhirlwindCooldown3745")
    subject, component = (entry()[0], "Router"), (entry()[0], "Component")

    def cd_note(flow, stage):
        return note(flow, stage, subject, field=cd_field)

    def unattached(flow, stage):
        tagged, check = branch(flow, cooling(component))
        remaining = value(api, "GetCooldownTimeRemaining", self=subject)
        running, check = branch(check, value(math, "Greater_DoubleDouble", A=remaining, B="0"))
        available = call(api, "K2_CheckAbilityCooldown", self=subject)
        missing, blocked = branch(after(check, available), (available, "ReturnValue"))
        cd_note(join(tagged, running, blocked), stage)
        return missing

    _, check = branch(entry(), get(cd_once))
    check = check_context(check, subject, component)
    check = store(check, cd_once, "true")
    missing = unattached(check, "cooldown-existing")
    # A rejected commit must never be forced. A successful one is not itself
    # proof of a cooldown (an empty CooldownGameplayEffectClass is legal).
    commit = call(api, "K2_CommitAbilityCooldown", self=subject,
                  BroadcastCommitEvent="false", ForceCooldown="false")
    accepted, refused = branch(after(missing, commit), (commit, "ReturnValue"))
    cd_note(refused, "cooldown-refused")
    check = check_context(cd_note(accepted, "cooldown-submitted"), subject, component)
    missing = unattached(check, "cooldown-native")
    missing = cd_note(missing, "cooldown-native-empty")

    # Resolve a typed, stock class from the V2 record. The design asset itself
    # is not an effect class. Relinquish to normal gameplay on any mismatch.
    path = value(system, "MakeSoftClassPath", PathString="@CLASS_PATH@")
    ref = value(system, "Conv_SoftClassPathToSoftClassRef", SoftClassPath=path)
    load = call(system, "LoadClassAsset_Blocking", AssetClass=ref)
    ready, invalid_class = branch(after(missing, load), value(math, "ClassIsChildOf",
        TestClass=(load, "ReturnValue"), ParentClass="/Script/GameplayAbilities.GameplayEffect"))
    cd_note(invalid_class, "cooldown-class-unavailable")
    ready = after(ready, call(system, "SetClassPropertyByName", Object=current_manager(),
                             PropertyName="LabSpinClass3745", Value=(load, "ReturnValue")))
    klass = get("LabSpinClass3745")
    ready, bad_class = branch(ready, value(system, "IsValidClass", Class=klass))
    cd_note(bad_class, "cooldown-class-invalid")
    ready = check_context(ready, subject, component)
    ready = unattached(ready, "cooldown-during-load")
    duration_tag, asset_tag = '(TagName="@DURATION_TAG@")', '(TagName="@ASSET_TAG@")'
    for tag in (duration_tag, asset_tag, cd_tag):
        ready, invalid = branch(ready, value("/Script/GameplayTags.BlueprintGameplayTagLibrary",
                                           "IsGameplayTagValid", GameplayTag=tag))
        cd_note(invalid, "cooldown-invalid-tag")
    context = value(component_api, "MakeEffectContext", self=component)
    spec = value(component_api, "MakeOutgoingSpec", self=component,
                 GameplayEffectClass=klass, Level="1.0", Context=context)
    ready = store(ready, "LabSpinSpec3745", spec)
    draft = get("LabSpinSpec3745")
    policy = call(gas, "GetDurationPolicyFromGameplayEffectSpecHandle", Handle=draft)
    ready, wrong = branch(after(ready, policy), value(math, "EqualEqual_ByteByte",
                                                   A=(policy, "ReturnValue"), B="2"))
    cd_note(wrong, "cooldown-not-duration")
    # The shared stock class must not stack with another skill's effect.
    definition = call(gas, "GetGameplayEffectFromSpecHandle", Handle=draft)
    ready, no_def = branch(after(ready, definition), valid((definition, "ReturnValue")))
    cd_note(no_def, "cooldown-no-definition")
    stacking = g.add_get_member_variable_node("StackingType", "/Script/GameplayAbilities.GameplayEffect")
    wire(stacking, "self", (definition, "ReturnValue"))
    ready, stacks = branch(ready, value(math, "EqualEqual_ByteByte", A=(stacking, "StackingType"), B="0"))
    cd_note(stacks, "cooldown-stack-unsafe")
    duration = call(gas, "AssignTagSetByCallerMagnitude", SpecHandle=draft, DataTag=duration_tag,
                    Magnitude="@SECONDS@")
    typed = call(gas, "AddAssetTag", SpecHandle=(duration, "ReturnValue"), NewGameplayTag=asset_tag)
    granted = call(gas, "AddGrantedTag", SpecHandle=(typed, "ReturnValue"), NewGameplayTag=cd_tag)
    ready = after(after(after(ready, duration), typed), granted)
    apply = call(component_api, "BP_ApplyGameplayEffectSpecToSelf", self=component,
                 SpecHandle=(granted, "ReturnValue"))
    ready = store(after(ready, apply), "LabSpinHandle3745", (apply, "ReturnValue"))
    handle = get("LabSpinHandle3745")
    owner = call(gas, "GetAbilitySystemComponentFromActiveGameplayEffectHandle", Handle=handle)
    ready, rejected = branch(after(ready, owner), equal((owner, "ReturnValue"), component))
    cd_note(rejected, "cooldown-no-handle")
    total = call(gas, "GetActiveGameplayEffectTotalDuration", ActiveHandle=handle)
    ready, invalid_time = branch(after(ready, total), value(math, "Greater_DoubleDouble",
                                                     A=(total, "ReturnValue"), B="0"))
    cd_note(invalid_time, "cooldown-no-duration")
    ready, absent = branch(ready, cooling(component))
    cd_note(absent, "cooldown-applied-without-tag")
    ready = store(ready, "LabSpinOwner3745", component)
    ready = store(ready, "LabSpinMonitor3745", "true")
    cd_note(ready, crypt_actor_field("cooldown-data-applied","seconds",
                                     hallway_text("real",(total, "ReturnValue"))))
'''

BEFORE_END = '''
    router, weapon_only = branch(finish, equal(obj, get(skill)))
    done, missing = branch(router, get(cd_once))
    grant = run(missing, "LabWhirlwindCooldown3745", Router=obj, Component=asc)
    checked = check_context(grant, obj, asc)
    _, checked = branch(checked, value("AnimInstance", "IsAnyMontagePlaying", self=anim))
    ready, empty = branch(join(done, checked), cooling(asc))
    finish = join(weapon_only, note(ready, "cooldown-before-end", obj, field=cd_field),
                  note(empty, "cooldown-missing-before-end", obj, field=cd_field))
'''

AFTER_END = '''
    inspect_cd, weapon_ended = branch(finished, equal(obj, get(skill)))
    inspect_cd, invalid_cd = branch(inspect_cd, valid(asc))
    present, absent = branch(inspect_cd, cooling(asc))
    finished = join(weapon_ended, invalid_cd, note(present, "cooldown-tag-present", obj, field=cd_field),
                    note(absent, "cooldown-tag-absent", obj, field=cd_field))
'''

# This uses the same 100ms sample as the existing observer, never a key
# listener. The spin must already be visible and owned by this local pawn.
ON_SPIN = '''
    sampled = run(store(join(same,start),quiet,"false"),"CaptureWhirlwind3745")
    _, sample_cd = branch(sampled, get(cd_once))
    _, sample_cd = branch(sample_cd, get(conflict))
    sample_cd, _ = branch(sample_cd, valid(get(skill)))
    sample_cd, _ = branch(sample_cd, valid(get(weapon)))
    sample_cd = live(sample_cd, get(weapon), pawn, asc)
    run(sample_cd, "LabWhirlwindCooldown3745", Router=get(skill), Component=asc)
'''

MONITOR = '''
    monitor, skip_cd = branch(flow, get("LabSpinMonitor3745"))
    monitor, detached = branch(monitor, equal(asc, get("LabSpinOwner3745")))
    active_cd, expired = branch(monitor, cooling(asc))
    expired = note(expired, "cooldown-tag-cleared", asc, field=cd_field)
    reset_cd = store(join(expired, detached), "LabSpinMonitor3745", "false")
    flow = join(skip_cd, active_cd, reset_ref(reset_cd, "LabSpinOwner3745"))
'''


def register_editor_tag(path):
    """Register stock names in the authoring project only. No game ini ships."""
    text = path.read_text(encoding='utf-8-sig')
    for label in (TAG, DURATION_TAG, ASSET_TAG):
        if f'Tag="{label}"' not in text:
            row = f'+GameplayTagList=(Tag="{label}",DevComment="Lab local editor validation")'
            text = text.rstrip() + '\n' + row + '\n'
    path.write_text(text, encoding='utf8')


def adapt(source):
    def patch(anchor, body):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError("Unexpected Whirlwind graph anchor: " + anchor[:90])
        source = source.replace(anchor, body)

    if "WhirlwindCooldown3745" in source or "LabWhirlwindCooldown3745" in source:
        raise ValueError("Duplicate cooldown adaptation")
    grant = GRANT
    for key, literal in (('TAG', TAG), ('CLASS_PATH', CLASS_PATH), ('DURATION_TAG', DURATION_TAG),
                         ('ASSET_TAG', ASSET_TAG), ('SECONDS', str(SECONDS))):
        grant = grant.replace('@' + key + '@', literal)
    decl = 'ww_finish.add_graph_input_parameter("Subject",L.get_object_reference_type(u.GameplayAbility))'
    patch(decl, decl + '\n' + DECLARE)
    reset = '    reset = store(entry(),quiet,"false")'
    patch(reset, reset + '\n    reset = store(reset, "LabSpinChecked3745", "false")')
    begin = '    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FinishWhirlwind3745")'
    patch(begin, grant + '\n' + begin)
    start = '    finish = note(finish,"ending-local",obj)'
    stop = '    finished = after(finish,call(api,"K2_EndAbilityLocally",self=obj))'
    patch(start, BEFORE_END + start)
    patch(stop, stop + AFTER_END)
    watch = ('    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"WatchWhirlwind3745")\n'
             '    flow,invalid,pawn,anim,asc = local(entry())')
    patch(watch, watch + MONITOR)
    patch('    run(store(join(same,start),quiet,"false"),"CaptureWhirlwind3745")', ON_SPIN)
    return source
