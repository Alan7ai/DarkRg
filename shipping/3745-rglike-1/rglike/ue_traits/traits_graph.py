# Assembled in the RGL manager after the common graph helpers are defined.
_rgl_trait_gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
_rgl_trait_asc = "/Script/GameplayAbilities.AbilitySystemComponent"
_rgl_trait_manager = L.generated_class(bp).get_path_name()
_rgl_trait_array = "KismetArrayLibrary"
_rgl_trait_math = "KismetMathLibrary"
_rgl_trait_string = "KismetStringLibrary"
_rgl_trait_system = "KismetSystemLibrary"
_rgl_trait_identity = (
    ("RglTraitMatch3745", "PlanMatch"),
    ("RglTraitGeneration3745", "PlanGeneration"),
    ("RglTraitPlanDigest3745", "PlanDigest"),
)


def _rgl_trait_eq(a, b):
    return value(_rgl_trait_string, "EqualEqual_StrStr", A=a, B=b)


def _rgl_trait_item(field, index):
    return call(_rgl_trait_array, "Array_Get", TargetArray=get(field), Index=index), "Item"


def _rgl_trait_logged(flow, description):
    text = value(_rgl_trait_string, "Concat_StrStr", A="DND_RGL_TRAIT ", B=description)
    return after(flow, call(_rgl_trait_system, "PrintString", InString=text,
                           bPrintToScreen="false", bPrintToLog="true"))


def _rgl_trait_text(*parts):
    result, *rest = parts
    for part in rest:
        result = value(_rgl_trait_string, "Concat_StrStr", A=result, B=part)
    return result


def _rgl_trait_gate(flow):
    for field in ("RglActive3745", "PlanReady"):
        flow, _ = branch(flow, get(field))
    for field in ("EndingRound3744", "RglTraitRemovalPending3745", "RglTraitClearing3745"):
        _, flow = branch(flow, get(field))
    _, flow = branch(flow, _rgl_trait_eq(get("PlanMatch"), ""))
    return flow


def _rgl_trait_done(flow):
    cleanup, resume = branch(store(flow, "RglTraitApplying3745", "false"), get("RglTraitRemovalPending3745"))
    after(cleanup, call(_rgl_trait_manager, "ClearRglTraits3745"))
    return resume


def _rgl_trait_call(flow, name, **args):
    return after(flow, call(_rgl_trait_manager, name, **args))


def _rgl_trait_player(flow, expected=None, rejected=None):
    owner = get("RoundPawn3744")
    pc = get("RoundController3744")
    component = value(_rgl_trait_gas, "GetAbilitySystemComponent", Actor=owner)
    checks = [valid(owner), valid(pc), value("Actor", "HasAuthority", self=owner),
              value("Controller", "IsLocalPlayerController", self=pc),
              equal(owner, value("Controller", "K2_GetPawn", self=pc)), valid(component)]
    if expected is not None:
        checks.append(equal(expected, component))
    for check in checks:
        flow, failed = branch(flow, check)
        if rejected is not None:
            rejected.append(failed)
    return flow, component


def _rgl_trait_bound_conditions():
    return [equal(get("RoundPawn3744"), get("RglTraitPawn3745")),
            equal(get("RoundController3744"), get("RglTraitController3745")),
            *(_rgl_trait_eq(get(bound), get(plan)) for bound, plan in _rgl_trait_identity)]


def _rgl_trait_public_entry(result):
    flow = store(entry(), result, "false")
    for field in ("RglTraitApplying3745", "RglTraitTransferBusy3745", "RglTraitAuditBusy3745", "RglTraitClearing3745"):
        _, flow = branch(flow, get(field))
    return flow


def _rgl_trait_build_apply():
    flow = _rgl_trait_public_entry("RglTraitApplied3745")
    flow, component = _rgl_trait_player(_rgl_trait_gate(flow))
    flow = _rgl_trait_call(flow, "EnsureRglTraitOwner3745", Component=component)
    flow, _ = branch(flow, get("RglTraitOwnerReady3745"))
    restore, ready = branch(flow, get("RglTraitRestorePending3745"))
    restore = _rgl_trait_call(restore, "RestoreRglTraitClaims3745", Component=component)
    restore = store(restore, "RglTraitApplied3745", "false")
    restored, _ = branch(restore, get("RglTraitAuditPassed3745"))
    _rgl_trait_call(join(ready, restored), "ApplyRglTraitClaim3745", Component=component,
                    TraitId=(entry()[0], "TraitId"), ClaimId=(entry()[0], "ClaimId"))


def _rgl_trait_build_apply_claim():
    trait_id, claim_id, component = ((entry()[0], pin) for pin in ("TraitId", "ClaimId", "Component"))
    _, flow = branch(entry(), get("RglTraitApplying3745"))
    flow = _rgl_trait_gate(store(flow, "RglTraitApplied3745", "false"))
    _, flow = branch(flow, _rgl_trait_eq(claim_id, ""))
    _, flow = branch(flow, _rgl_trait_eq(trait_id, ""))
    flow, _ = _rgl_trait_player(flow, expected=component)
    flow, _ = branch(flow, equal(component, get("RglTraitASC3745")))
    for condition in _rgl_trait_bound_conditions():
        flow, _ = branch(flow, condition)
    pending, ready = branch(flow, get("RglTraitRollbackPending3745"))
    pending = store(pending, "RglTraitApplying3745", "true")
    pending = after(pending, call(_rgl_trait_manager, "RetryRglTraitRollback3745"))
    _, pending = branch(_rgl_trait_done(pending), get("RglTraitRollbackPending3745"))
    index = value(_rgl_trait_array, "Array_Find", TargetArray=get("RglTraitClaims3745"), ItemToFind=claim_id)
    replay, flow = branch(join(ready, _rgl_trait_gate(pending)),
                          value(_rgl_trait_math, "GreaterEqual_IntInt", A=index, B="0"))
    replay, _ = branch(replay, _rgl_trait_eq(_rgl_trait_item("RglTraitIds3745", index), trait_id))
    replay = store(replay, "RglTraitReplay3745", "true")
    claim_count = value(_rgl_trait_array, "Array_Length", TargetArray=get("RglTraitClaims3745"))
    flow, _ = branch(flow, value(_rgl_trait_math, "Less_IntInt", A=claim_count, B=str(rgl_trait_max_claims)))
    flow = store(flow, "RglTraitReplay3745", "false")
    flow = store(join(replay, flow), "RglTraitCount3745", "0")
    scan = foreach(flow, get("RglTraitIds3745"))
    same, _ = branch((scan, "LoopBody"), _rgl_trait_eq((scan, "Array Element"), trait_id))
    same = store(same, "RglTraitCount3745",
                 value(_rgl_trait_math, "Add_IntInt", A=get("RglTraitCount3745"), B="1"))
    flow = (scan, "Completed")
    for row_id, attribute, class_path, tag, delta, limit in rgl_trait_recipes:
        match, flow = branch(flow, _rgl_trait_eq(trait_id, row_id))
        within = value(_rgl_trait_math, "Less_IntInt", A=get("RglTraitCount3745"), B=str(limit))
        match, _ = branch(match, value(_rgl_trait_math, "BooleanOR", A=within, B=get("RglTraitReplay3745")))
        match = store(match, "RglTraitApplying3745", "true")
        match = after(match, call(_rgl_trait_manager, "AddRglTraitEffect3745",
                                  TraitId=trait_id, ClaimId=claim_id, Component=component,
                                  AttributeName="DCAttributeSet." + attribute, ClassPath=class_path,
                                  MagnitudeTag='(TagName="' + tag + '")', Magnitude=delta))
        _rgl_trait_done(match)


def _rgl_trait_build_check_attributes():
    component, target = (entry()[0], "Component"), (entry()[0], "AttributeName")
    flow = store(entry(), "RglTraitLiving3745", "false")
    flow = store(flow, "RglTraitAttributeFound3745", "false")
    flow, _ = branch(flow, valid(component))
    attributes = call(_rgl_trait_asc, "GetAllAttributes", self=component)
    flow = store(flow, "RglTraitAttributes3745", (attributes, "OutAttributes"))
    scan = foreach(flow, get("RglTraitAttributes3745"))
    attribute = scan, "Array Element"
    scan_flow, _ = branch((scan, "LoopBody"), value(_rgl_trait_gas, "IsValid", Attribute=attribute))
    name = value(_rgl_trait_gas, "GetDebugStringFromGameplayAttribute", Attribute=attribute)
    wanted, other = branch(scan_flow, _rgl_trait_eq(name, target))
    wanted = store(wanted, "RglTraitTargetAttribute3745", attribute)
    store(wanted, "RglTraitAttributeFound3745", "true")
    health, _ = branch(other, _rgl_trait_eq(name, "DCAttributeSet.Health"))
    read = call(_rgl_trait_asc, "GetGameplayAttributeValue", self=component, Attribute=attribute)
    health, _ = branch(health, (read, "bFound"))
    health, _ = branch(health, value(_rgl_trait_math, "Greater_DoubleDouble", A=(read, "ReturnValue"), B="0"))
    store(health, "RglTraitLiving3745", "true")


def _rgl_trait_build_native_effect():
    inputs = {name: (entry()[0], name) for name in (
        "TraitId", "ClaimId", "Component", "AttributeName", "ClassPath", "MagnitudeTag", "Magnitude")}
    component = inputs["Component"]
    flow = _rgl_trait_gate(entry())
    flow, _ = branch(flow, get("RglTraitApplying3745"))
    flow, _ = branch(flow, valid(component))
    flow, _ = branch(flow, value("/Script/GameplayTags.BlueprintGameplayTagLibrary", "IsGameplayTagValid",
                                 GameplayTag=inputs["MagnitudeTag"]))

    flow = _rgl_trait_call(flow, "CheckRglTraitAttributes3745", Component=component, AttributeName=inputs["AttributeName"])
    flow, _ = branch(flow, get("RglTraitLiving3745"))
    flow, _ = branch(flow, get("RglTraitAttributeFound3745"))
    target_attribute = get("RglTraitTargetAttribute3745")
    before = call(_rgl_trait_asc, "GetGameplayAttributeValue", self=component, Attribute=target_attribute)
    flow, _ = branch(flow, (before, "bFound"))
    flow = store(flow, "RglTraitValueBefore3745", (before, "ReturnValue"))

    soft_path = value(_rgl_trait_system, "MakeSoftClassPath", PathString=inputs["ClassPath"])
    soft_class = value(_rgl_trait_system, "Conv_SoftClassPathToSoftClassRef", SoftClassPath=soft_path)
    loaded = call(_rgl_trait_system, "LoadClassAsset_Blocking", AssetClass=soft_class)
    flow, _ = branch(after(flow, loaded), value(_rgl_trait_math, "ClassIsChildOf",
                     TestClass=(loaded, "ReturnValue"), ParentClass="/Script/GameplayAbilities.GameplayEffect"))
    flow = after(flow, call(_rgl_trait_system, "SetClassPropertyByName", Object=current_manager(),
                            PropertyName="RglTraitEffectClass3745", Value=(loaded, "ReturnValue")))
    effect_class = get("RglTraitEffectClass3745")
    flow, _ = branch(flow, value(_rgl_trait_system, "IsValidClass", Class=effect_class))
    context = call(_rgl_trait_asc, "MakeEffectContext", self=component)
    spec = call(_rgl_trait_asc, "MakeOutgoingSpec", self=component, GameplayEffectClass=effect_class,
                Level="1.0", Context=(context, "ReturnValue"))
    # Both ASC factory nodes are Blueprint-pure in 5.8. Materialize once so
    # validation and assignment share the very same outgoing spec handle.
    flow = store(flow, "RglTraitDraft3745", (spec, "ReturnValue"))
    # Only an infinite, non-periodic modifier can grant this run-long stat.
    # This enum distinguishes duration-limited effects from infinite effects.
    duration = call(_rgl_trait_gas, "GetDurationPolicyFromGameplayEffectSpecHandle", Handle=get("RglTraitDraft3745"))
    flow, limited = branch(after(flow, duration), value(_rgl_trait_math, "EqualEqual_ByteByte",
                           A=(duration, "ReturnValue"), B="1"))
    _rgl_trait_logged(limited, _rgl_trait_text("apply=not-infinite id=", inputs["TraitId"]))
    definition = call(_rgl_trait_gas, "GetGameplayEffectFromSpecHandle", Handle=get("RglTraitDraft3745"))
    flow, _ = branch(after(flow, definition), valid((definition, "ReturnValue")))

    def prop(name):
        member = g.add_get_member_variable_node(name, "/Script/GameplayAbilities.GameplayEffect")
        wire(member, "self", (definition, "ReturnValue"))
        return member, name

    def close(a, b):
        return value(_rgl_trait_math, "NearlyEqual_FloatFloat", A=a, B=b, ErrorTolerance="0.0001")

    def native_count(ongoing):
        return value(_rgl_trait_asc, "GetGameplayEffectCount", self=component,
                     SourceGameplayEffect=effect_class, bEnforceOnGoingCheck=ongoing)

    def read_magnitude(handle):
        return value(_rgl_trait_asc, "GetGameplayEffectMagnitude", self=component, Handle=handle,
                     Attribute=target_attribute)

    def read_after():
        return call(_rgl_trait_asc, "GetGameplayAttributeValue", self=component, Attribute=target_attribute)

    def update(flow, handle, amount):
        return after(flow, call(_rgl_trait_asc, "UpdateActiveGameplayEffectSetByCallerMagnitude",
                                self=component, ActiveHandle=handle, SetByCallerTag=inputs["MagnitudeTag"],
                                NewValue=amount))

    def validated(flow, handle):
        # A larger stack count by itself need not change a character's stat.
        # Require both the requested source modifier and a visible increase.
        okay, mismatch = branch(flow, close(read_magnitude(handle), get("RglTraitTargetMagnitude3745")))
        after_value = read_after()
        okay, missing = branch(okay, (after_value, "bFound"))
        okay, saturated = branch(okay, value(_rgl_trait_math, "Greater_DoubleDouble",
                                A=(after_value, "ReturnValue"), B=get("RglTraitValueBefore3745")))
        okay, ended = branch(okay, get("RglActive3745"))
        stopped, okay = branch(okay, get("EndingRound3744"))
        pending, okay = branch(okay, get("RglTraitRemovalPending3745"))
        changed = []
        okay, _ = _rgl_trait_player(okay, expected=component, rejected=changed)
        for condition in _rgl_trait_bound_conditions():
            okay, invalid = branch(okay, condition)
            changed.append(invalid)
        mismatch = _rgl_trait_logged(mismatch, _rgl_trait_text("apply=magnitude-mismatch id=", inputs["TraitId"]))
        saturated = _rgl_trait_logged(saturated, _rgl_trait_text("apply=no-attribute-gain id=", inputs["TraitId"]))
        other = _rgl_trait_logged(join(ended, stopped, pending, missing, *changed),
                                  _rgl_trait_text("apply=interrupted id=", inputs["TraitId"]))
        return okay, join(mismatch, saturated, other)

    def undo(flow, handle):
        flow = store(flow, "RglTraitRollbackHandle3745", handle)
        flow = store(flow, "RglTraitRollbackPending3745", "true")
        after(flow, call(_rgl_trait_manager, "RetryRglTraitRollback3745"))

    period = value(_rgl_trait_gas, "Conv_ScalableFloatToDouble", Input=prop("Period"), Level="1.0")
    flow, periodic = branch(flow, close(period, "0"))
    _rgl_trait_logged(periodic, _rgl_trait_text("apply=periodic id=", inputs["TraitId"]))

    # Keep one live native handle per attribute, independent of the original
    # class's stack cap, overflow policy and bFactorInStackCount setting.
    count = value(_rgl_trait_math, "Conv_IntToDouble", InInt=get("RglTraitCount3745"))
    flow = store(flow, "RglTraitPriorMagnitude3745",
                 value(_rgl_trait_math, "Multiply_DoubleDouble", A=count, B=inputs["Magnitude"]))
    replay, next_pick = branch(flow, get("RglTraitReplay3745"))
    replay = store(replay, "RglTraitTargetMagnitude3745", get("RglTraitPriorMagnitude3745"))
    next_pick = store(next_pick, "RglTraitTargetMagnitude3745", value(
        _rgl_trait_math, "Add_DoubleDouble", A=get("RglTraitPriorMagnitude3745"), B=inputs["Magnitude"]))
    flow = store(join(replay, next_pick), "RglTraitHandleIndex3745", value(
        _rgl_trait_array, "Array_Find", TargetArray=get("RglTraitOwnedIds3745"), ItemToFind=inputs["TraitId"]))
    index = get("RglTraitHandleIndex3745")
    existed = value(_rgl_trait_math, "GreaterEqual_IntInt", A=index, B="0")
    owns, first = branch(flow, existed)
    previous = _rgl_trait_item("RglTraitHandles3745", index)
    old_stacks = call(_rgl_trait_gas, "GetActiveGameplayEffectStackCount", ActiveHandle=previous)
    owns, expired = branch(after(owns, old_stacks), value(_rgl_trait_math, "Greater_IntInt",
                           A=(old_stacks, "ReturnValue"), B="0"))
    owns, shared = branch(owns, value(_rgl_trait_math, "EqualEqual_IntInt", A=(old_stacks, "ReturnValue"), B="1"))
    _rgl_trait_logged(shared, _rgl_trait_text("apply=shared-stack id=", inputs["TraitId"]))
    owner = call(_rgl_trait_gas, "GetAbilitySystemComponentFromActiveGameplayEffectHandle", Handle=previous)
    owns, _ = branch(after(owns, owner), equal((owner, "ReturnValue"), component))
    owns, _ = branch(owns, close(read_magnitude(previous), get("RglTraitPriorMagnitude3745")))
    owns, _ = branch(owns, value(_rgl_trait_math, "Greater_IntInt", A=native_count("false"), B="0"))
    owns, inhibited = branch(owns, value(_rgl_trait_math, "EqualEqual_IntInt",
                              A=native_count("false"), B=native_count("true")))
    _rgl_trait_logged(inhibited, _rgl_trait_text("apply=inactive id=", inputs["TraitId"]))
    replay, increase = branch(owns, get("RglTraitReplay3745"))
    store(replay, "RglTraitApplied3745", "true")

    increase = update(increase, previous, get("RglTraitTargetMagnitude3745"))
    increased, reject_update = validated(increase, previous)
    restore = update(reject_update, previous, get("RglTraitPriorMagnitude3745"))
    restored, broken = branch(restore, close(read_magnitude(previous), get("RglTraitPriorMagnitude3745")))
    _rgl_trait_logged(restored, _rgl_trait_text("update=restored id=", inputs["TraitId"]))
    undo(broken, previous)

    # No existing handle in this run. Never merge with an equipment or skill
    # effect that already owns an aggregate instance of the same class.
    flow = store(join(first, expired), "RglTraitNativeCount3745", native_count("false"))
    foreign, empty = branch(flow, value(_rgl_trait_math, "Greater_IntInt",
                            A=get("RglTraitNativeCount3745"), B="0"))
    separate, collision = branch(foreign, value(_rgl_trait_math, "EqualEqual_ByteByte", A=prop("StackingType"), B="0"))
    _rgl_trait_logged(collision, _rgl_trait_text("apply=foreign-stack id=", inputs["TraitId"]))
    flow = store(join(empty, separate), "RglTraitActiveCount3745", native_count("true"))
    magnitude = call(_rgl_trait_gas, "AssignTagSetByCallerMagnitude", SpecHandle=get("RglTraitDraft3745"),
                     DataTag=inputs["MagnitudeTag"], Magnitude=get("RglTraitTargetMagnitude3745"))
    applied = call(_rgl_trait_asc, "BP_ApplyGameplayEffectSpecToSelf", self=component,
                   SpecHandle=(magnitude, "ReturnValue"))
    flow = after(after(flow, magnitude), applied)
    handle = applied, "ReturnValue"
    stacks = call(_rgl_trait_gas, "GetActiveGameplayEffectStackCount", ActiveHandle=handle)
    flow = after(flow, stacks)
    present, absent = branch(flow, value(_rgl_trait_math, "Greater_IntInt", A=(stacks, "ReturnValue"), B="0"))
    present, unchanged = branch(present, value(_rgl_trait_math, "Greater_IntInt",
                                               A=native_count("false"), B=get("RglTraitNativeCount3745")))
    _rgl_trait_logged(join(absent, unchanged), _rgl_trait_text("apply=failed id=", inputs["TraitId"]))
    active, inhibited = branch(present, value(_rgl_trait_math, "Greater_IntInt",
                              A=native_count("true"), B=get("RglTraitActiveCount3745")))
    active, unexpected = branch(active, value(_rgl_trait_math, "EqualEqual_IntInt", A=(stacks, "ReturnValue"), B="1"))
    checked, bad = validated(active, handle)
    inhibited = _rgl_trait_logged(join(inhibited, unexpected), _rgl_trait_text("apply=inhibited id=", inputs["TraitId"]))
    undo(join(inhibited, bad), handle)
    replace, insert = branch(checked, existed)
    replace = after(replace, call(_rgl_trait_array, "Array_Set", TargetArray=get("RglTraitHandles3745"),
                                  Index=index, Item=handle, bSizeToFit="false"))
    insert = append(insert, "RglTraitOwnedIds3745", inputs["TraitId"])
    insert = append(insert, "RglTraitHandles3745", handle)
    restored, granted = branch(join(replace, insert, increased), get("RglTraitReplay3745"))
    granted = append(granted, "RglTraitIds3745", inputs["TraitId"])
    granted = append(granted, "RglTraitClaims3745", inputs["ClaimId"])
    done = store(join(restored, granted), "RglTraitApplied3745", "true")
    _rgl_trait_logged(done, _rgl_trait_text(
        "apply=ok id=", inputs["TraitId"], " claim=", inputs["ClaimId"],
        " activeClassStacks=", value(_rgl_trait_string, "Conv_IntToString", InInt=native_count("true")),
        " magnitude=", value(_rgl_trait_string, "Conv_DoubleToString", InDouble=get("RglTraitTargetMagnitude3745")),
        " before=", value(_rgl_trait_string, "Conv_DoubleToString", InDouble=get("RglTraitValueBefore3745")),
        " after=", value(_rgl_trait_string, "Conv_DoubleToString", InDouble=(read_after(), "ReturnValue"))))


def _rgl_trait_build_ensure_owner():
    component = entry()[0], "Component"
    flow = _rgl_trait_gate(store(entry(), "RglTraitOwnerReady3745", "false"))
    flow, _ = _rgl_trait_player(flow, expected=component)
    for _, plan in _rgl_trait_identity:
        _, flow = branch(flow, _rgl_trait_eq(get(plan), ""))

    fresh, prior = branch(flow, _rgl_trait_eq(get("RglTraitMatch3745"), ""))
    for condition in _rgl_trait_bound_conditions():
        prior, _ = branch(prior, condition)
    old = get("RglTraitASC3745")
    same, candidate = branch(prior, equal(component, old))
    store(same, "RglTraitOwnerReady3745", "true")

    flow = _rgl_trait_call(join(fresh, candidate), "CheckRglTraitAttributes3745", Component=component, AttributeName="")
    flow, _ = branch(flow, get("RglTraitLiving3745"))
    bind, transfer = branch(flow, _rgl_trait_eq(get("RglTraitMatch3745"), ""))
    bind = store(bind, "RglTraitPawn3745", get("RoundPawn3744"))
    bind = store(bind, "RglTraitController3745", get("RoundController3744"))
    for bound, plan in _rgl_trait_identity:
        bind = store(bind, bound, get(plan))
    bind = store(bind, "RglTraitASC3745", component)
    store(bind, "RglTraitOwnerReady3745", "true")

    # Keep the old owner and ledger until every old handle has been examined.
    # Already removed handles read back as empty when a partial transfer retries.
    transfer = store(transfer, "RglTraitTransferBusy3745", "true")
    transfer = _rgl_trait_call(transfer, "RetryRglTraitRollback3745")
    rollback, transfer = branch(transfer, get("RglTraitRollbackPending3745"))
    stopped, transfer = branch(transfer, get("RglTraitRemovalPending3745"))
    transfer = store(transfer, "RglTraitRestorePending3745", "true")
    transfer = store(transfer, "RglTraitTransferBlocked3745", "false")
    scan = foreach(transfer, get("RglTraitHandles3745"))
    handle = scan, "Array Element"
    _, release = branch((scan, "LoopBody"), get("RglTraitTransferBlocked3745"))
    _, release = branch(release, get("RglTraitRemovalPending3745"))
    stacks = call(_rgl_trait_gas, "GetActiveGameplayEffectStackCount", ActiveHandle=handle)
    shared, release = branch(after(release, stacks), value(_rgl_trait_math, "Greater_IntInt",
                             A=(stacks, "ReturnValue"), B="1"))
    release = _rgl_trait_call(release, "RemoveRglTraitLayer3745", Component=old, Handle=handle)
    _, failed = branch(release, get("RglTraitLayerReleased3745"))
    store(join(shared, failed), "RglTraitTransferBlocked3745", "true")
    blocked, ready = branch((scan, "Completed"), get("RglTraitTransferBlocked3745"))
    blocked = _rgl_trait_logged(blocked, "owner-transfer=waiting-old")

    interrupted = []
    ready, _ = _rgl_trait_player(ready, expected=component, rejected=interrupted)
    for condition in (get("RglActive3745"), get("PlanReady"), *_rgl_trait_bound_conditions()):
        ready, failed = branch(ready, condition)
        interrupted.append(failed)
    for field in ("RglTraitRemovalPending3745", "EndingRound3744"):
        failed, ready = branch(ready, get(field))
        interrupted.append(failed)
    ready = _rgl_trait_call(ready, "CheckRglTraitAttributes3745", Component=component, AttributeName="")
    ready, no_health = branch(ready, get("RglTraitLiving3745"))
    interrupted.append(no_health)
    for field in ("RglTraitOwnedIds3745", "RglTraitHandles3745"):
        ready = after(ready, call(_rgl_trait_array, "Array_Clear", TargetArray=get(field)))
    ready = store(ready, "RglTraitASC3745", component)
    ready = store(ready, "RglTraitOwnerReady3745", "true")
    end = store(join(ready, rollback, stopped, blocked, *interrupted), "RglTraitTransferBusy3745", "false")
    cleanup, _ = branch(end, get("RglTraitRemovalPending3745"))
    _rgl_trait_call(cleanup, "ClearRglTraits3745")


def _rgl_trait_build_audit():
    flow = _rgl_trait_public_entry("RglTraitAuditPassed3745")
    flow, component = _rgl_trait_player(_rgl_trait_gate(flow))
    flow = _rgl_trait_call(flow, "EnsureRglTraitOwner3745", Component=component)
    flow, _ = branch(flow, get("RglTraitOwnerReady3745"))
    _rgl_trait_call(flow, "RestoreRglTraitClaims3745", Component=component)


def _rgl_trait_build_restore():
    component = entry()[0], "Component"
    _, flow = branch(entry(), get("RglTraitAuditBusy3745"))
    flow = store(flow, "RglTraitAuditPassed3745", "false")
    flow = _rgl_trait_gate(flow)
    flow = store(flow, "RglTraitAuditBusy3745", "true")
    flow = store(flow, "RglTraitAuditPassed3745", "true")
    scan = foreach(flow, get("RglTraitIds3745"))
    trait = scan, "Array Element"
    primary = value(_rgl_trait_array, "Array_Find", TargetArray=get("RglTraitIds3745"), ItemToFind=trait)
    once, _ = branch((scan, "LoopBody"), value(_rgl_trait_math, "EqualEqual_IntInt",
                     A=primary, B=(scan, "Array Index")))
    once = _rgl_trait_call(once, "ApplyRglTraitClaim3745", Component=component, TraitId=trait,
                           ClaimId=_rgl_trait_item("RglTraitClaims3745", primary))
    _, failed = branch(once, get("RglTraitApplied3745"))
    failed = store(failed, "RglTraitAuditPassed3745", "false")
    _rgl_trait_logged(failed, _rgl_trait_text("audit=unconfirmed id=", trait))
    done = store((scan, "Completed"), "RglTraitAuditBusy3745", "false")
    cleanup, done = branch(done, get("RglTraitRemovalPending3745"))
    cleanup = store(cleanup, "RglTraitAuditPassed3745", "false")
    _rgl_trait_call(cleanup, "ClearRglTraits3745")
    restored, _ = branch(done, get("RglTraitAuditPassed3745"))
    store(restored, "RglTraitRestorePending3745", "false")


def _rgl_trait_build_remove():
    component, handle = (entry()[0], "Component"), (entry()[0], "Handle")
    count = call(_rgl_trait_gas, "GetActiveGameplayEffectStackCount", ActiveHandle=handle)
    present, gone = branch(after(entry(), count),
                           value(_rgl_trait_math, "Greater_IntInt", A=(count, "ReturnValue"), B="0"))
    present, detached = branch(present, valid(component))
    owner = call(_rgl_trait_gas, "GetAbilitySystemComponentFromActiveGameplayEffectHandle", Handle=handle)
    present, foreign = branch(after(present, owner), equal((owner, "ReturnValue"), component))
    remove = call(_rgl_trait_asc, "RemoveActiveGameplayEffect", self=component, Handle=handle, StacksToRemove="1")
    removed, uncertain = branch(after(present, remove), (remove, "ReturnValue"))
    remaining = call(_rgl_trait_gas, "GetActiveGameplayEffectStackCount", ActiveHandle=handle)
    removed_elsewhere, failed = branch(after(uncertain, remaining),
        value(_rgl_trait_math, "Less_IntInt", A=(remaining, "ReturnValue"), B=(count, "ReturnValue")))
    store(join(detached, foreign, failed), "RglTraitLayerReleased3745", "false")
    store(join(gone, removed, removed_elsewhere), "RglTraitLayerReleased3745", "true")


def _rgl_trait_build_rollback():
    flow, _ = branch(entry(), get("RglTraitRollbackPending3745"))
    flow = _rgl_trait_call(flow, "RemoveRglTraitLayer3745", Component=get("RglTraitASC3745"),
                           Handle=get("RglTraitRollbackHandle3745"))
    released, failed = branch(flow, get("RglTraitLayerReleased3745"))
    store(released, "RglTraitRollbackPending3745", "false")
    _rgl_trait_logged(failed, "rollback=pending")


def _rgl_trait_build_clear():
    flow = store(entry(), "RglTraitRemovalPending3745", "true")
    # Native delegates can synchronously signal death during either mutation.
    # The caller finishes this request after the in-flight grant unwinds.
    for field in ("RglTraitApplying3745", "RglTraitClearing3745", "RglTraitTransferBusy3745", "RglTraitAuditBusy3745"):
        _, flow = branch(flow, get(field))
    flow = store(flow, "RglTraitClearing3745", "true")
    flow = store(flow, "RglTraitApplied3745", "false")
    flow = store(flow, "RglTraitAuditPassed3745", "false")
    flow = store(flow, "RglTraitOwnerReady3745", "false")
    flow = after(flow, call(_rgl_trait_manager, "RetryRglTraitRollback3745"))
    flow = after(flow, call(_rgl_trait_array, "Array_Clear", TargetArray=get("RglTraitRetryHandles3745")))
    component = get("RglTraitASC3745")
    # No dependency on current possession. A departed pawn may have left its
    # original ASC attached to PlayerState while another controller takes over.
    scan = foreach(flow, get("RglTraitHandles3745"))
    handle = scan, "Array Element"
    remove = call(_rgl_trait_manager, "RemoveRglTraitLayer3745", Component=component, Handle=handle)
    _, failed = branch(after((scan, "LoopBody"), remove), get("RglTraitLayerReleased3745"))
    append(failed, "RglTraitRetryHandles3745", handle)
    retry, clear = branch((scan, "Completed"), value(
        _rgl_trait_math, "Greater_IntInt",
        A=value(_rgl_trait_array, "Array_Length", TargetArray=get("RglTraitRetryHandles3745")), B="0"))
    retry = store(retry, "RglTraitHandles3745", get("RglTraitRetryHandles3745"))
    # Accepted handles have all been removed. Keep only the pending rollback
    # handle when it still could not be removed.
    clear = after(clear, call(_rgl_trait_array, "Array_Clear", TargetArray=get("RglTraitHandles3745")))
    rollback_pending, complete = branch(clear, get("RglTraitRollbackPending3745"))
    retry = _rgl_trait_logged(join(retry, rollback_pending), "cleanup=pending")
    store(retry, "RglTraitClearing3745", "false")
    flow = complete
    for field in ("RglTraitClaims3745", "RglTraitIds3745", "RglTraitHandles3745", "RglTraitOwnedIds3745",
                  "RglTraitRetryHandles3745", "RglTraitAttributes3745"):
        flow = after(flow, call(_rgl_trait_array, "Array_Clear", TargetArray=get(field)))
    for bound, _ in _rgl_trait_identity:
        flow = store(flow, bound, "")
    for ref in ("RglTraitASC3745", "RglTraitPawn3745", "RglTraitController3745"):
        flow = reset_ref(flow, ref)
    flow = store(flow, "RglTraitRestorePending3745", "false")
    flow = store(flow, "RglTraitRemovalPending3745", "false")
    store(flow, "RglTraitClearing3745", "false")


for _rgl_trait_function, _rgl_trait_build in (
    ("ApplyRglTrait3745", _rgl_trait_build_apply),
    ("ApplyRglTraitClaim3745", _rgl_trait_build_apply_claim),
    ("AddRglTraitEffect3745", _rgl_trait_build_native_effect),
    ("EnsureRglTraitOwner3745", _rgl_trait_build_ensure_owner),
    ("CheckRglTraitAttributes3745", _rgl_trait_build_check_attributes),
    ("AuditRglTraits3745", _rgl_trait_build_audit),
    ("RestoreRglTraitClaims3745", _rgl_trait_build_restore),
    ("RemoveRglTraitLayer3745", _rgl_trait_build_remove),
    ("RetryRglTraitRollback3745", _rgl_trait_build_rollback),
    ("ClearRglTraits3745", _rgl_trait_build_clear),
):
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, _rgl_trait_function)
    _rgl_trait_build()
