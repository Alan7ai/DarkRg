def build_rgl_boss_loot():
    global g
    ruins = __RGL_LOOT_RUINS__
    crypt = __RGL_LOOT_CRYPT__
    final = __RGL_LOOT_FINAL__
    paths = {"Door": __RGL_LOOT_DOOR__, "Hoard": __RGL_LOOT_HOARD__}
    system = "KismetSystemLibrary"
    strings = "KismetStringLibrary"
    arrays = "KismetArrayLibrary"
    math = "KismetMathLibrary"
    gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    asc = "/Script/GameplayAbilities.AbilitySystemComponent"
    owner = L.generated_class(bp).get_path_name()

    def key(name):
        return "RglLoot" + name

    def field(name):
        return get(key(name))

    def combat(name):
        return get("RglCombat" + name)

    def put(flow, name, data):
        return store(flow, key(name), data)

    def push(flow, name, data):
        return append(flow, key(name), data)

    def graph(name):
        return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "Rgl" + name)

    def run(flow, name, **kw):
        return after(flow, call(owner, "Rgl" + name, **kw))

    def note(flow, state):
        return run(flow, "Record3745", Step="boss-loot:" + state)

    def same(a, b):
        return value(strings, "EqualEqual_StrStr", A=a, B=b)

    def quantity(name, **kw):
        return value(math, name, **kw)

    def is_int(a, b):
        return quantity("EqualEqual_IntInt", A=a, B=b)

    def plus_seconds(amount):
        return quantity("Add_DoubleDouble", A=now(), B=amount)

    def deadline(name):
        return quantity("GreaterEqual_DoubleDouble", A=now(), B=field(name))

    def class_path(subject):
        cls = value("GameplayStatics", "GetObjectClass", Object=subject)
        soft = value(system, "Conv_ClassToSoftClassReference", Class=cls)
        return value(system, "Conv_SoftClassReferenceToString", SoftClassReference=soft)

    def class_name(subject):
        parts = value(strings, "ParseIntoArray", SourceString=class_path(subject), Delimiter=".")
        last = value(arrays, "Array_LastIndex", TargetArray=parts)
        return call(arrays, "Array_Get", TargetArray=parts, Index=last), "Item"

    def component(subject):
        return value(gas, "GetAbilitySystemComponent", Actor=subject)

    def tag(ability, name):
        count = value(asc, "GetGameplayTagCount", self=ability, GameplayTag='(TagName="' + name + '")')
        return quantity("Greater_IntInt", A=count, B="0")

    def send(flow, subject, tag_name):
        return after(flow, call(gas, "SendGameplayEventToActor", Actor=subject,
            EventTag='(TagName="' + tag_name + '")'))

    def contains(name, subject):
        return value(arrays, "Array_Contains", TargetArray=field(name), ItemToFind=subject)

    def loaded():
        return value("LevelStreaming", "GetLoadedLevel", self=get("RglRoomD"))

    def origin_delta(subject):
        return quantity("Subtract_VectorVector", A=position(subject), B=combat("Origin"))

    def should_watch(flow):
        for flag in ("RglActive3745", "RglCombatActive", "RglCombatBossStage"):
            flow, _ = branch(flow, get(flag))
        _, flow = branch(flow, get("EndingRound3744"))
        flow, _ = branch(flow, value("Actor", "HasAuthority"))
        ruins_stage, lower = branch(flow, is_int(get("RglStage3745"), "5"))
        crypt_stage, final_stage = branch(lower, is_int(get("RglStage3745"), "10"))
        crypt_stage, _ = branch(crypt_stage, same(combat("RoomPath"), crypt))
        final_stage, _ = branch(final_stage, is_int(get("RglStage3745"), "15"))
        final_stage, _ = branch(final_stage, same(combat("RoomPath"), final))
        first_room, another = branch(ruins_stage, same(combat("RoomPath"), ruins[0]))
        second_room, _ = branch(another, same(combat("RoomPath"), ruins[1]))
        return join(first_room, second_room, crypt_stage, final_stage)

    def has_hoard():
        return quantity("BooleanOR", A=field("Crypt"), B=field("Final"))

    def require_token(flow):
        _, flow = branch(flow, value(strings, "IsEmpty", InString=combat("Token")))
        for name in ("RglRoomToken", "RglNonce3745"):
            flow, _ = branch(flow, same(combat("Token"), get(name)))
        return flow

    def resolve_class(flow, kind):
        cached, resolve = branch(flow, value(system, "IsValidClass", Class=field(kind + "Class")))
        soft_path = value(system, "MakeSoftClassPath", PathString=paths[kind])
        soft = value(system, "Conv_SoftClassPathToSoftClassRef", SoftClassPath=soft_path)
        obj = call(system, "LoadClassAsset_Blocking", AssetClass=soft)
        resolve, failed = branch(after(resolve, obj), value(system, "IsValidClass", Class=(obj, "ReturnValue")))
        resolve = after(resolve, call(system, "SetClassPropertyByName", Object=current_manager(),
            PropertyName=key(kind + "Class"), Value=(obj, "ReturnValue")))
        return join(cached, resolve), failed

    def list_props(flow, kind):
        scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=field(kind + "Class"))
        return foreach(after(flow, scan), (scan, "OutActors"))

    def scoped(flow, subject, kind):
        flow, _ = branch(flow, valid(subject))
        flow, _ = branch(flow, value("Actor", "HasAuthority", self=subject))
        _, flow = branch(flow, contains(kind + "Baseline", subject))
        level = value("Actor", "GetLevel", self=subject)
        exact, persistent = branch(flow, equal(level, loaded()))
        persistent, _ = branch(persistent, field(kind + "BaselineReady"))
        persistent, _ = branch(persistent, valid(combat("PersistentLevel")))
        persistent, _ = branch(persistent, equal(level, combat("PersistentLevel")))
        axes = call(math, "BreakVector", InVec=origin_delta(subject))
        # The authored single cell and its vault, independent of room yaw.
        for axis, extent in (("X", "1600"), ("Y", "1600"), ("Z", "900")):
            persistent, _ = branch(persistent, quantity("InRange_FloatFloat", Value=(axes, axis),
                Min="-" + extent, Max=extent, InclusiveMin="false", InclusiveMax="false"))
        return join(exact, persistent)

    def checked_room(flow):
        flow = require_token(should_watch(flow))
        flow, _ = branch(flow, same(combat("Token"), field("Token")))
        flow, _ = branch(flow, get("RglRoomReady"))
        stream = get("RglRoomD")
        flow, _ = branch(flow, valid(stream))
        flow, _ = branch(flow, equal(stream, combat("Stream")))
        _, flow = branch(flow, value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=stream))
        flow, _ = branch(flow, value("LevelStreaming", "IsLevelVisible", self=stream))
        flow, _ = branch(flow, valid(loaded()))
        final_room, earlier = branch(flow, field("Final"))
        final_room, _ = branch(final_room, quantity("BooleanOR", A=is_int(get("RglPhase3745"), "4"),
                                                   B=is_int(get("RglPhase3745"), "11")))
        pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
        final_room, _ = branch(final_room, valid(pawn))
        final_room, _ = branch(final_room, equal(pawn, combat("Pawn")))
        player_asc = component(pawn)
        final_room, _ = branch(final_room, valid(player_asc))
        _, final_room = branch(final_room, tag(player_asc, "Mode.Death"))
        return join(earlier, final_room)

    def confirmed_death(flow):
        flow, _ = branch(flow, combat("BossDead"))
        flow, _ = branch(flow, combat("Sealed"))
        flow, _ = branch(flow, combat("Cleared"))
        final_room, earlier = branch(flow, field("Final"))
        _, earlier = branch(earlier, combat("BossAmbiguous"))
        final_room, _ = branch(final_room, is_int(get("RglPhase3745"), "11"))
        return join(earlier, final_room)

    g = graph("ResetBossLoot")
    flow = put(entry(), "Token", "")
    for flag in ("Crypt", "Final", "DoorBaselineReady", "HoardBaselineReady", "HoardBound", "HoardConsumed",
                 "HoardOff", "DoorBusy", "SceneDone"):
        flow = put(flow, flag, "false")
    for name in ("Next", "NativeUntil", "DoorGrace", "HoardScans", "HoardCount", "SceneAttempts", "SceneCount"):
        flow = put(flow, name, "0")
    for name in ("DoorBaseline", "HoardBaseline", "DoorReported"):
        flow = after(flow, call(arrays, "Array_Clear", TargetArray=field(name)))
    for name in ("Hoard", "HoardCandidate", "HoardASC", "OpenedDoor", "SceneActor"):
        flow = reset_ref(flow, key(name))

    g = graph("ArmBossLoot")
    flow = require_token(should_watch(entry()))
    stream = combat("Stream")
    flow, _ = branch(flow, valid(stream))
    _, flow = branch(flow, value("LevelStreaming", "IsLevelVisible", self=stream))
    flow = run(flow, "ResetBossLoot")
    flow = put(flow, "Token", combat("Token"))
    flow = put(flow, "Crypt", same(combat("RoomPath"), crypt))
    flow = put(flow, "Final", same(combat("RoomPath"), final))
    for kind in ("Door", "Hoard"):
        if kind == "Hoard":
            flow, _ = branch(flow, has_hoard())
        flow, absent = resolve_class(flow, kind)
        baseline = list_props(flow, kind)
        push((baseline, "LoopBody"), kind + "Baseline", (baseline, "Array Element"))
        flow = join(absent, put((baseline, "Completed"), kind + "BaselineReady", "true"))

    g = graph("PollBossLoot")
    flow = checked_room(entry())
    flow, _ = branch(flow, deadline("Next"))
    flow = put(flow, "Next", plus_seconds("0.50"))
    hoard, other = branch(flow, has_hoard())
    flow = confirmed_death(join(run(hoard, "WatchBossHoard"), other))
    saw_death, first_death = branch(flow, quantity("Greater_DoubleDouble", A=field("NativeUntil"), B="0"))
    put(first_death, "NativeUntil", plus_seconds("0.50"))
    flow, _ = branch(saw_death, deadline("NativeUntil"))
    final_room, earlier = branch(flow, field("Final"))
    final_room = run(final_room, "StartFinalVaultScene")
    flow = join(earlier, final_room)
    flow, _ = resolve_class(flow, "Door")
    doors = list_props(flow, "Door")
    run((doors, "LoopBody"), "CheckBossRewardDoor", Door=(doors, "Array Element"))

    g = graph("CheckBossRewardDoor")
    door = entry()[0], "Door"
    flow = scoped(confirmed_death(checked_room(entry())), door, "Door")
    door_class = class_name(door)
    lower, first_floor = branch(flow, has_hoard())
    lower, _ = branch(lower, same(door_class, "BP_BossRewardDoor_C"))
    stone, wooden = branch(first_floor, same(door_class, "BP_BossReward_DoubleStoneDoor_C"))
    room = quantity("MakeTransform", Location=combat("Origin"), Rotation=get("RglRoomRotation"))
    local = quantity("InverseTransformLocation", T=room, Location=position(door))
    permitted_stone = []
    for path, gate in __RGL_LOOT_CLOSED_VAULTS__.items():
        checked, stone = branch(stone, same(combat("RoomPath"), path))
        for x, y, z in (gate["marker"], gate["seal"]):
            delta = quantity("Subtract_VectorVector", A=local, B=f"(X={x},Y={y},Z={z})")
            _, checked = branch(checked, quantity("Less_DoubleDouble",
                A=quantity("VSize", A=delta), B=str(__RGL_LOOT_VAULT_RADIUS__)))
        permitted_stone.append(checked)
    stone = join(stone, *permitted_stone)
    wooden, _ = branch(wooden, same(combat("RoomPath"), ruins[0]))
    wooden, _ = branch(wooden, same(door_class, "BP_BossReward_DoubleWoodenDoorArched_C"))
    flow = join(lower, stone, wooden)
    ability = component(door)
    flow, _ = branch(flow, valid(ability))
    seen, inspect = branch(flow, contains("DoorReported", door))
    native, missing = branch(inspect, tag(ability, "State.Special.BossKilled"))
    native = note(push(native, "DoorReported", door), "door-native")
    locked, unchanged = branch(missing, tag(ability, "State.Interactable.Locked"))
    locked = push(locked, "DoorReported", door)
    mark = value("/Script/GameplayTags.BlueprintGameplayTagLibrary", "MakeGameplayTagContainerFromTag",
        SingleTag='(TagName="State.Special.BossKilled")')
    applied = after(locked, call(gas, "AddLooseGameplayTags", Actor=door, GameplayTags=mark, bShouldReplicate="false"))
    applied, lost_door = branch(applied, valid(door))
    applied, lost_ability = branch(applied, valid(ability))
    yes, no = branch(applied, tag(ability, "State.Special.BossKilled"))
    note(join(lost_door, lost_ability), "door-condition-unconfirmed")
    flow = join(seen, native, unchanged, note(yes, "door-condition-restored"), note(no, "door-condition-unconfirmed"))
    flow, _ = branch(flow, has_hoard())
    flow, _ = branch(flow, tag(ability, "State.Interactable.Open"))
    run(flow, "TryBossHoard", Door=door)

    g = graph("FindBossHoard")
    flow, _ = branch(entry(), quantity("Less_IntInt", A=field("HoardScans"), B="6"))
    flow = put(flow, "HoardScans", quantity("Add_IntInt", A=field("HoardScans"), B="1"))
    flow = put(flow, "HoardCount", "0")
    flow = reset_ref(flow, key("HoardCandidate"))
    flow, _ = resolve_class(flow, "Hoard")
    piles = list_props(flow, "Hoard")
    pile = piles, "Array Element"
    precise = scoped((piles, "LoopBody"), pile, "Hoard")
    precise, _ = branch(precise, same(class_path(pile), paths["Hoard"]))
    delta = origin_delta(pile)
    z = call(math, "BreakVector", InVec=delta), "Z"
    radius = quantity("VSizeXY", A=delta)
    dominion, ritual = branch(precise, field("Final"))
    candidates = []
    for scope, height, distance in ((dominion, ("-610", "-460"), ("357", "507")),
                                    (ritual, ("-75", "75"), ("1227", "1378"))):
        for dimension, (smallest, largest) in ((z, height), (radius, distance)):
            scope, _ = branch(scope, quantity("InRange_FloatFloat", Value=dimension, Min=smallest,
                Max=largest, InclusiveMin="true", InclusiveMax="true"))
        candidates.append(scope)
    precise = join(*candidates)
    precise = put(precise, "HoardCount", quantity("Add_IntInt", A=field("HoardCount"), B="1"))
    put(precise, "HoardCandidate", pile)
    bound, _ = branch((piles, "Completed"), is_int(field("HoardCount"), "1"))
    pile = field("HoardCandidate")
    ability = component(pile)
    bound, _ = branch(bound, valid(pile))
    bound, _ = branch(bound, valid(ability))
    early, bound = branch(bound, tag(ability, "State.Interactable.On"))
    note(put(early, "HoardConsumed", "true"), "hoard-native-before-kill")
    bound = put(bound, "Hoard", pile)
    bound = put(bound, "HoardASC", ability)
    bound = put(bound, "HoardBound", "true")
    off, neutral = branch(bound, tag(ability, "State.Interactable.Off"))
    neutral = send(neutral, pile, "Ability.Props.Off")
    neutral, expired = branch(neutral, valid(pile))
    neutral, expired_asc = branch(neutral, valid(field("HoardASC")))
    neutral, changed = branch(neutral, equal(ability, field("HoardASC")))
    now_off, unknown = branch(neutral, tag(field("HoardASC"), "State.Interactable.Off"))
    note(join(expired, expired_asc, changed, unknown), "hoard-initialization-unconfirmed")
    note(put(join(off, now_off), "HoardOff", "true"), "hoard-off")

    g = graph("WatchBossHoard")
    _, flow = branch(entry(), field("HoardConsumed"))
    bound, seek = branch(flow, field("HoardBound"))
    seek, _ = branch(seek, combat("BossBound"))
    _, seek = branch(seek, combat("BossDead"))
    boss = combat("Boss")
    boss_asc = combat("BossASC")
    seek, _ = branch(seek, valid(boss))
    seek, _ = branch(seek, valid(boss_asc))
    seek, _ = branch(seek, equal(boss_asc, component(boss)))
    _, seek = branch(seek, tag(boss_asc, "Mode.Death"))
    run(seek, "FindBossHoard")
    pile = field("Hoard")
    ability = field("HoardASC")
    bound, missing = branch(bound, valid(pile))
    bound, lost_asc = branch(bound, valid(ability))
    bound, replaced = branch(bound, equal(ability, component(pile)))
    active, bound = branch(bound, tag(ability, "State.Interactable.On"))
    off, neutral = branch(bound, tag(ability, "State.Interactable.Off"))
    put(off, "HoardOff", "true")
    lost_off, _ = branch(neutral, field("HoardOff"))
    note(put(active, "HoardConsumed", "true"), "hoard-native-on")
    failure = join(missing, lost_asc, replaced, lost_off)
    note(put(failure, "HoardConsumed", "true"), "hoard-state-changed")

    g = graph("TryBossHoard")
    door = entry()[0], "Door"
    flow = scoped(confirmed_death(checked_room(entry())), door, "Door")
    flow, _ = branch(flow, has_hoard())
    flow, _ = branch(flow, same(class_name(door), "BP_BossRewardDoor_C"))
    _, flow = branch(flow, field("HoardConsumed"))
    flow, _ = branch(flow, field("HoardBound"))
    door_asc = component(door)
    flow, _ = branch(flow, valid(door_asc))
    flow, _ = branch(flow, tag(door_asc, "State.Interactable.Open"))
    # GA_DoorOpen dispatches Event.Props.Open.EndAbility when this native
    # ability finishes. Let the original object linker handle it first.
    flow = put(flow, "DoorBusy", "false")
    handles = call(asc, "GetAllAbilities", self=door_asc)
    abilities = foreach(after(flow, handles), (handles, "OutAbilityHandles"))
    spec = call(gas, "GetGameplayAbilityFromSpecHandle", AbilitySystem=door_asc,
        AbilitySpecHandle=(abilities, "Array Element"))
    instance = spec, "ReturnValue"
    check, _ = branch((abilities, "LoopBody"), valid(instance))
    check, _ = branch(check, (spec, "bIsInstance"))
    check, _ = branch(check, same(class_name(instance), "GA_SingleStoneDoorOpen_C"))
    check, _ = branch(check, value(gas, "IsGameplayAbilityActive", GameplayAbility=instance))
    put(check, "DoorBusy", "true")
    _, opened = branch((abilities, "Completed"), field("DoorBusy"))
    completed, first = branch(opened, valid(field("OpenedDoor")))
    put(put(first, "OpenedDoor", door), "DoorGrace", plus_seconds("0.50"))
    completed, _ = branch(completed, deadline("DoorGrace"))
    pile = field("Hoard")
    ability = field("HoardASC")
    completed = scoped(completed, pile, "Hoard")
    completed, _ = branch(completed, valid(ability))
    completed, _ = branch(completed, equal(ability, component(pile)))
    native, completed = branch(completed, tag(ability, "State.Interactable.On"))
    note(put(native, "HoardConsumed", "true"), "hoard-native-on")
    off, neutral = branch(completed, tag(ability, "State.Interactable.Off"))
    _, neutral = branch(neutral, field("HoardOff"))
    request = put(join(off, neutral), "HoardConsumed", "true")
    request = send(request, pile, "Ability.Props.On")
    request, expired = branch(request, valid(pile))
    request, expired_asc = branch(request, valid(ability))
    request, changed = branch(request, equal(ability, component(pile)))
    active, inactive = branch(request, tag(ability, "State.Interactable.On"))
    note(active, "hoard-activated")
    note(join(expired, expired_asc, changed, inactive), "hoard-activation-unconfirmed")


build_rgl_boss_loot()
