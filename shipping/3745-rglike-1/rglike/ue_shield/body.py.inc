    def rgl_is_guard(subject):
        return value(string, "StartsWith", SourceString=class_path(object_class(subject)),
                     InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/")

    # The caller has verified the active token, visible encounter stream,
    # bound living player, and the latest set of live combat slots.
    g = graph("RglRefreshGuardShields3745")
    sample, _ = branch(entry(), get("RglActive3745"))
    _, sample = branch(sample, get("EndingRound3744"))
    sample, _ = branch(sample, calculate("GreaterEqual_DoubleDouble",
                                         A=now(), B=get("RglShieldNextSample3745")))
    sample = store(sample, "RglShieldNextSample3745", calculate("Add_DoubleDouble", A=now(), B="1.0"))
    sample, _ = branch(sample, get("PlanReady"))
    _, sample = branch(sample, value(string, "IsEmpty", InString=get("PlanMatch")))
    player = combat("Pawn")
    sample, _ = branch(sample, valid(player))
    sample, _ = branch(sample, authority(player))

    slots = foreach(sample, combat("Alive"))
    subject, slot = (slots, "Array Element"), (slots, "Array Index")
    guard, _ = branch((slots, "LoopBody"), valid(subject))
    _, guard = branch(guard, contains("KilledSlots", slot))
    guard, _ = branch(guard, rgl_is_guard(subject))
    guard, _ = branch(guard, authority(subject))
    component = ability(subject)
    guard, _ = branch(guard, valid(component))
    guard, _ = branch(guard, equal(component, at("AliveASCs", slot)))
    _, guard = branch(guard, tag(component, "Mode.Death"))
    guard, _ = in_play_cell(guard, subject)
    level = actor_level(subject)
    guard, _ = branch(guard, valid(level))
    this_room, other = layers(guard, level)
    persistent, _ = branch(other, equal(level, combat("PersistentLevel")))
    persistent, _ = branch(persistent, contains("Persistent", subject))
    guard, _ = branch(join(this_room, persistent), calculate("LessEqual_DoubleDouble",
        A=value("Actor", "GetDistanceTo", self=subject, OtherActor=player), B="1600"))
    guard, guard_pawn = as_pawn(guard, subject)

    guard = invoke(guard, "RefreshActiveGear3745", Subject=guard_pawn)
    # A detached shield may first become actionable after the startup checks.
    movement = value("Actor", "GetComponentByClass", self=guard_pawn,
                     ComponentClass="/Script/Engine.CharacterMovementComponent")
    guard, _ = branch(guard, valid(movement))
    character = value("CharacterMovementComponent", "GetCharacterOwner", self=movement)
    guard, _ = branch(guard, equal(guard_pawn, character))
    strike, _ = branch(guard, spawn_guard_shield_attack(character))
    invoke(strike, "CheckSpawnGuardShield3745", Subject=guard_pawn)

    g = graph("RglRegisterGuardShield3745")
    subject = arg("Subject")
    register, _ = branch(entry(), get("RglActive3745"))
    _, register = branch(register, get("EndingRound3744"))
    register, _ = branch(register, valid(subject))
    register, _ = branch(register, rgl_is_guard(subject))
    register, _ = branch(register, authority(subject))
    register, guard = as_pawn(register, subject)
    register = invoke(register, "CheckSpawnGuardShield3745", Subject=guard)
    _, pending = branch(register, get("SpawnGuardShieldReady3745"))
    pending = append(pending, "RglShieldPending3745", guard)
    pending = append(pending, "RglShieldAttempts3745", "0")
    append(pending, "RglShieldRetryAt3745", calculate("Add_DoubleDouble", A=now(), B="0.5"))

    g = graph("RglRetrySpawnGuardShields3745")
    retry, _ = branch(entry(), get("RglActive3745"))
    _, retry = branch(retry, get("EndingRound3744"))
    waiting = foreach(retry, get("RglShieldPending3745"))
    guard, slot = (waiting, "Array Element"), (waiting, "Array Index")
    retry, _ = branch((waiting, "LoopBody"), valid(guard))
    retry, _ = branch(retry, authority(guard))
    retry, _ = branch(retry, contains("Owned", guard))
    attempts = call(array, "Array_Get", TargetArray=get("RglShieldAttempts3745"), Index=slot), "Item"
    retry_at = call(array, "Array_Get", TargetArray=get("RglShieldRetryAt3745"), Index=slot), "Item"
    retry, _ = branch(retry, calculate("Less_IntInt", A=attempts, B="4"))
    retry, _ = branch(retry, calculate("GreaterEqual_DoubleDouble", A=now(), B=retry_at))
    retry = after(retry, call(array, "Array_Set", TargetArray=get("RglShieldAttempts3745"), Index=slot,
                             Item=calculate("Add_IntInt", A=attempts, B="1")))
    retry = after(retry, call(array, "Array_Set", TargetArray=get("RglShieldRetryAt3745"), Index=slot,
                             Item=calculate("Add_DoubleDouble", A=now(), B="0.5")))
    retry, _ = in_play_cell(retry, guard)
    component = ability(guard)
    ready_asc, pending_asc = branch(retry, valid(component))
    _, live = branch(ready_asc, tag(component, "Mode.Death"))
    checked = invoke(join(pending_asc, live), "CheckSpawnGuardShield3745", Subject=guard)
    finished, _ = branch(checked, get("SpawnGuardShieldReady3745"))
    after(finished, call(array, "Array_Set", TargetArray=get("RglShieldAttempts3745"), Index=slot, Item="4"))

