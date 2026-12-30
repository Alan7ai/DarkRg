# Executed by the Roguelike manager author after declaring all function graphs.
def build_rgl_combat():
    global g
    gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    asc = "/Script/GameplayAbilities.AbilitySystemComponent"
    array = "KismetArrayLibrary"
    string = "KismetStringLibrary"
    system = "KismetSystemLibrary"
    crypt_room = __RGL_CRYPT_PATH__
    crypt_bosses = __RGL_CRYPT_BOSSES__
    boss_rooms = __RGL_BOSS_ROOMS__
    owner = L.generated_class(bp).get_path_name()

    def graph(name):
        return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)

    def arg(name):
        return entry()[0], name

    def combat(field):
        return get("RglCombat" + field)

    def set_field(flow, field, data):
        return store(flow, "RglCombat" + field, data)

    def push(flow, field, item):
        return append(flow, "RglCombat" + field, item)

    def contains(field, item):
        return value(array, "Array_Contains", TargetArray=combat(field), ItemToFind=item)

    def count(field):
        return value(array, "Array_Length", TargetArray=combat(field))

    def at(field, index):
        return call(array, "Array_Get", TargetArray=combat(field), Index=index), "Item"

    def next_check(flow, index, delay=None):
        when = calculate("Add_DoubleDouble", A=now(), B=delay) if delay else "0.0"
        return after(flow, call(array, "Array_Set", TargetArray=combat("CheckAfter"), Index=index, Item=when))

    def calculate(name, **args):
        return value("KismetMathLibrary", name, **args)

    def increment(flow, field):
        return set_field(flow, field, calculate("Add_IntInt", A=combat(field), B="1"))

    def text_equal(a, b):
        return value(string, "EqualEqual_StrStr", A=a, B=b)

    def token_matches():
        return text_equal(combat("Token"), get("RglRoomToken"))

    def invoke(flow, name, **args):
        return after(flow, call(owner, name, **args))

    def tag(component, key):
        count_value = value(asc, "GetGameplayTagCount", self=component, GameplayTag='(TagName="' + key + '")')
        return calculate("Greater_IntInt", A=count_value, B="0")

    def ability(subject):
        return value(gas, "GetAbilitySystemComponent", Actor=subject)

    def authority(subject=None):
        params = {"self":subject} if subject is not None else {}
        return value("Actor", "HasAuthority", **params)

    def object_class(subject):
        return value("GameplayStatics", "GetObjectClass", Object=subject)

    def as_pawn(flow, subject):
        candidate = pin(*subject, output=True)
        casts = [str(action) for action in g.list_available_nodes([candidate])
                 if str(action).lower().endswith("|casttopawn")]
        assert len(casts) == 1, casts
        cast = g.create_node_from_name(casts[0], u.Vector2D(), [candidate])
        assert cast
        wire(cast, "Object", subject)
        ports = [str(p.get_pin_name()) for p in L.list_output_pins(cast)
                 if str(p.get_pin_name()).lower().startswith("as")]
        assert len(ports) == 1, ports
        return after(flow, cast), (cast, ports[0])

    def class_path(subject):
        # GetObjectClass emits a class pin, not the object pin required by
        # GetObjectName. Keep the true generated class suffix in cooked builds.
        soft = value(system, "Conv_ClassToSoftClassReference", Class=subject)
        return value(system, "Conv_SoftClassReferenceToString", SoftClassReference=soft)

    def object_name(subject):
        parts = value(string, "ParseIntoArray", SourceString=class_path(subject), Delimiter=".")
        return call(array, "Array_Get", TargetArray=parts,
                    Index=value(array, "Array_LastIndex", TargetArray=parts)), "Item"

    def path(subject):
        return value(system, "GetPathName", Object=subject)

    def actor_level(subject):
        return value("Actor", "GetLevel", self=subject)

    def loaded_level(stream):
        return value("LevelStreaming", "GetLoadedLevel", self=stream)

    def visible(stream):
        return value("LevelStreaming", "IsLevelVisible", self=stream)

    def scan(flow):
        actors = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Character")
        return foreach(after(flow, actors), (actors, "OutActors"))

    def stop_timer(flow):
        return after(flow, call(system, "K2_ClearTimer", FunctionName="PollRGLCombat"))

    def clear_state(flow):
        flow = stop_timer(flow)
        for field in ("Active","BossStage","Cleared","ReadySeen","BossBound","BossDead","BossAmbiguous",
                      "CryptPrepared","CryptFailed","Sealed"):
            flow = set_field(flow, field, "false")
        for field in ("Observed", "Dead", "Pending", "Required", "Unresolved", "Late", "CryptChoice", "BossSlot",
                      "ReadyAt", "LastChange", "FaultSince", "CryptProbeAt", "Recovered"):
            flow = set_field(flow, field, "0")
        for field in ("Token", "RoomPath", "CryptBoss", "CryptGround", "FaultCandidate", "Fault"):
            flow = set_field(flow, field, "")
        for field in ("Stream", "PersistentLevel", "Pawn", "Boss", "BossASC"):
            flow = after(flow, g.add_set_member_variable_node("RglCombat" + field))
        for field in ("Baseline", "Owned", "Persistent", "Considered", "Alive", "AliveASCs", "Killed",
                      "KilledSlots", "PendingSlots", "LateActors", "CryptTraceIgnore", "OutsideSlots", "ReturnedSlots",
                      "SafeLocations", "SafeSlots", "SafeBases", "CheckAfter"):
            flow = after(flow, call(array, "Array_Clear", TargetArray=combat(field)))
        return flow

    def combat_actor(flow, subject):
        flow, _ = branch(flow, valid(subject))
        flow, _ = branch(flow, authority(subject))
        flow, _ = branch(flow, value(string, "StartsWith",
            SourceString=class_path(object_class(subject)), InPrefix="/Game/DungeonCrawler/Characters/Monster/"))
        return flow

    def layers(flow, level):
        matches = []
        for stream in (combat("Stream"), get("RglRoomA"), get("RglRoomS")):
            present, missing = branch(flow, valid(stream))
            present, unloaded = branch(present, valid(loaded_level(stream)))
            match, other = branch(present, equal(level, loaded_level(stream)))
            matches.append(match)
            flow = join(missing, unloaded, other)
        return join(*matches), flow

    def unsummoned(flow, subject):
        _, flow = branch(flow, value(string, "Contains", SearchIn=object_name(object_class(subject)),
                                     Substring="_Summoned_", bUseCase="false"))
        return flow

    def in_play_cell(flow, subject, inset=0):
        # Same inside faces as the four pawn walls. All candidate rotations
        # preserve the square. Negative Z by itself can be a valid basement.
        distance = calculate("Subtract_VectorVector", A=position(subject), B=combat("Origin"))
        axes = call("KismetMathLibrary", "BreakVector", InVec=distance)
        outside = []
        for axis, bottom, top in (("X", "-1600", "1600"), ("Y", "-1600", "1600"),
                                  ("Z", "-2400", "4800")):
            flow, miss = branch(flow, calculate("InRange_FloatFloat", Value=(axes, axis),
                Min=str(int(bottom) + inset), Max=str(int(top) - inset),
                InclusiveMin="false", InclusiveMax="false"))
            outside.append(miss)
        return flow, join(*outside)

    def consider(flow, subject):
        known, first = branch(flow, contains("Considered", subject))
        first = push(first, "Considered", subject)
        return join(known, set_field(first, "LastChange", now()))

    def nonempty(field):
        return calculate("Greater_IntInt", A=combat(field), B="0")

    def elapsed(field, interval):
        earliest = calculate("Add_DoubleDouble", A=combat(field), B=interval)
        return calculate("GreaterEqual_DoubleDouble", A=now(), B=earliest)

    g = graph("BeginRGLCombat")
    begin, _ = branch(entry(), authority())
    _, begin = branch(begin, combat("Active"))
    _, begin = branch(begin, value(string, "IsEmpty", InString=arg("Token")))
    begin, _ = branch(begin, text_equal(get("RglRoomToken"), arg("Token")))
    begin, _ = branch(begin, valid(arg("Stream")))
    _, begin = branch(begin, visible(arg("Stream")))
    controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
    pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    begin, _ = branch(begin, valid(controller))
    begin, _ = branch(begin, valid(pawn))
    begin = clear_state(begin)
    for field in ("Token", "Origin", "Stream", "RoomPath", "BossStage"):
        begin = set_field(begin, field, arg(field))
    begin = set_field(begin, "PersistentLevel", actor_level(controller))
    begin = set_field(begin, "Pawn", pawn)
    baseline = scan(begin)
    existing = baseline, "Array Element"
    push(combat_actor((baseline, "LoopBody"), existing), "Baseline", existing)
    armed = set_field((baseline, "Completed"), "Active", "true")
    after(armed, call(system, "K2_SetTimer", FunctionName="PollRGLCombat",
        Time="0.20", bLooping="true", bMaxOncePerFrame="true"))

    g = graph("RglCombatDiscover")
    discover, _ = branch(entry(), combat("Active"))
    discover, _ = branch(discover, valid(combat("Stream")))
    discover, _ = branch(discover, visible(combat("Stream")))
    discover, _ = branch(discover, valid(loaded_level(combat("Stream"))))
    seen = scan(discover)
    subject = seen, "Array Element"
    _, candidate = branch((seen, "LoopBody"), contains("Baseline", subject))
    _, candidate = branch(candidate, contains("Owned", subject))
    candidate = combat_actor(candidate, subject)
    level = actor_level(subject)
    exact, remaining = layers(candidate, level)
    # Do not promote an out-of-room ornament or an actor still being placed
    # to a kill objective solely because it was created by this ULevel.
    # Discover will see it on entry. Already registered enemies never drop
    # out of the kill requirement when they cross the boundary.
    exact_boss, exact_normal = branch(exact, combat("BossStage"))
    exact_normal, _ = in_play_cell(exact_normal, subject)
    exact = join(exact_boss, exact_normal)
    persistent, _ = branch(remaining, equal(level, combat("PersistentLevel")))
    # A usable source from a retired stream or from the baseline overrides
    # proximity. Ownerless native actors still use the single-cell bounds.
    spawn_owner = value("Actor", "GetOwner", self=subject)
    with_owner, ownerless = branch(persistent, valid(spawn_owner))
    _, with_owner = branch(with_owner, contains("Baseline", spawn_owner))
    owner_persistent, owner_streamed = branch(with_owner, equal(actor_level(spawn_owner), combat("PersistentLevel")))
    owner_here, _ = layers(owner_streamed, actor_level(spawn_owner))
    persistent = join(ownerless, owner_persistent, owner_here)
    persistent, _ = in_play_cell(persistent, subject)
    persistent = push(persistent, "Persistent", subject)
    push(join(exact, persistent), "Owned", subject)

    def missing(flow, subject):
        known, _ = branch(flow, contains("Alive", subject))
        index = value(array, "Array_Find", TargetArray=combat("Alive"), ItemToFind=subject)
        _, unresolved = branch(known, contains("KilledSlots", index))
        increment(unresolved, "Unresolved")

    def check_owned(flow, subject):
        flow, _ = branch(flow, contains("Owned", subject))
        # The slot scan below handles nulls. Actor identities are no
        # longer distinguishable once GC has cleared a reflected array.
        flow, _ = branch(flow, valid(subject))
        return flow

    def check_component(flow, subject, component, boss=False):
        flow, no_component = branch(flow, valid(component))
        unavailable = [no_component]
        if boss:
            flow, no_tag = branch(flow, tag(component, "Type.Monster.Class.Boss"))
            unavailable.append(no_tag)
        known, pending = branch(join(*unavailable), contains("Alive", subject))
        missing(known, subject)
        # Owned is append-only. Preserve the slot rather than a nullable Actor
        # reference across GC, so a provisional target cannot silently shrink
        # the quorum by disappearing. A resolved corpse still earns no credit.
        slot = value(array, "Array_Find", TargetArray=combat("Owned"), ItemToFind=subject)
        _, first = branch(consider(pending, subject), contains("PendingSlots", slot))
        push(first, "PendingSlots", slot)
        check, direct = branch(flow, calculate("Greater_IntInt", A=count("PendingSlots"), B="0"))
        resolved, other = branch(check, contains("PendingSlots", slot))
        done = after(resolved, call(array, "Array_RemoveItem", TargetArray=combat("PendingSlots"), Item=slot))
        return join(done, direct, other)

    def track_life(flow, subject, component):
        known, new = branch(flow, contains("Alive", subject))
        # A corpse that was never observed alive has neither denominator nor kill credit.
        _, new = branch(new, tag(component, "Mode.Death"))
        new = push(consider(new, subject), "Alive", subject)
        new = push(new, "AliveASCs", component)
        new = push(new, "CheckAfter", "0.0")
        new = set_field(new, "LastChange", now())
        index = value(array, "Array_Find", TargetArray=combat("Alive"), ItemToFind=subject)
        prior = call(array, "Array_Get", TargetArray=combat("AliveASCs"), Index=index), "Item"
        known, changed = branch(known, equal(component, prior))
        # A changed component alone cannot identify an unconfirmed death
        # or authorize a move. Rebind only for a live observation on the
        # exact same previously killed actor. Keep the original actor slot.
        after_kill, unproven = branch(changed, contains("KilledSlots", index))
        missing(unproven, subject)
        _, rebound = branch(after_kill, tag(component, "Mode.Death"))
        rebound = after(rebound, call(array, "Array_Set", TargetArray=combat("AliveASCs"),
                                      Index=index, Item=component, bSizeToFit="false"))
        boss, other = branch(rebound, combat("BossBound"))
        primary, extra = branch(boss, equal(subject, combat("Boss")))
        rebound = join(other, extra, set_field(primary, "BossASC", component))
        rebound = set_field(rebound, "LastChange", now())
        dead, alive = branch(known, tag(component, "Mode.Death"))
        _, first_death = branch(dead, contains("KilledSlots", index))
        first_death = next_check(first_death, index)
        push(push(first_death, "KilledSlots", index), "Killed", subject)
        revived, _ = branch(join(alive, rebound), contains("KilledSlots", index))
        revived = after(revived, call(array, "Array_RemoveItem", TargetArray=combat("KilledSlots"), Item=index))
        revived = after(revived, call(array, "Array_RemoveItem", TargetArray=combat("Killed"), Item=subject))
        set_field(revived, "LastChange", now())
        return new

    def match_boss(flow, cls, names):
        selections = []
        for name in names:
            for grade in ("Common", "Elite", "Nightmare"):
                if isinstance(name, str):
                    suffix = "BP_" + name + "_" + grade + "_C"
                else:
                    prefix = value(string, "Concat_StrStr", A="BP_", B=name)
                    suffix = value(string, "Concat_StrStr", A=prefix, B="_" + grade + "_C")
                hit, flow = branch(flow, text_equal(cls, suffix))
                selections.append(hit)
        return join(*selections)

    def boss_eligible(flow, cls):
        crypt, other = branch(flow, text_equal(combat("RoomPath"), crypt_room))
        crypt, _ = branch(crypt, combat("CryptPrepared"))
        eligible = [match_boss(crypt, cls, crypt_bosses)]
        for package, names in boss_rooms.items():
            match, other = branch(other, text_equal(combat("RoomPath"), package))
            eligible.append(match_boss(match, cls, names))
        return join(*eligible)

    g = graph("RglCombatCheckLife")
    subject = arg("Subject")
    check = unsummoned(check_owned(entry(), subject), subject)
    # Placement and ability initialization are asynchronous. A new target
    # must be inside at the first live sample. Existing targets keep their
    # slot even if they later cross a boundary.
    rostered, prospective = branch(check, contains("Alive", subject))
    prospective, placed_elsewhere = in_play_cell(prospective, subject)
    # A provisional spawn is not a combatant until it has a usable ASC in
    # this room. Resolve a confirmed placement outside just as Discover
    # treats an actor already initialized there. A missing actor or ASC is
    # not placement evidence. Previously live slots never enter this path.
    placed_elsewhere, _ = branch(placed_elsewhere, valid(ability(subject)))
    placed_elsewhere, _ = branch(placed_elsewhere, authority(subject))
    provisional = value(array, "Array_Find", TargetArray=combat("Owned"), ItemToFind=subject)
    placed_elsewhere, _ = branch(placed_elsewhere, contains("PendingSlots", provisional))
    placed_elsewhere = after(placed_elsewhere, call(array, "Array_RemoveItem",
                             TargetArray=combat("PendingSlots"), Item=provisional))
    set_field(placed_elsewhere, "LastChange", now())
    check = join(rostered, prospective)
    component = ability(subject)
    track_life(check_component(check, subject, component), subject, component)

    g = graph("RglCombatCheckBoss")
    subject = arg("Subject")
    boss = check_owned(entry(), subject)
    cls = object_name(object_class(subject))
    boss = boss_eligible(boss, cls)
    component = ability(subject)
    new_boss = track_life(check_component(boss, subject, component, boss=True), subject, component)
    duplicate, single = branch(new_boss, calculate("Greater_IntInt", A=count("Alive"), B="1"))
    duplicate = set_field(duplicate, "BossAmbiguous", "true")
    _, try_primary = branch(join(duplicate, single), combat("BossBound"))
    crypt, other = branch(try_primary, text_equal(combat("RoomPath"), crypt_room))
    chosen = join(other, match_boss(crypt, cls, (combat("CryptBoss"),)))
    chosen = set_field(chosen, "Boss", subject)
    chosen = set_field(chosen, "BossSlot", value(array, "Array_Find", TargetArray=combat("Alive"), ItemToFind=subject))
    chosen = set_field(chosen, "BossASC", component)
    set_field(chosen, "BossBound", "true")

    g = graph("RglCombatCheckLate")
    subject = arg("Subject")
    late, _ = branch(entry(), valid(subject))
    for field in ("Alive", "LateActors"):
        _, late = branch(late, contains(field, subject))
    boss, normal = branch(late, combat("BossStage"))
    boss = boss_eligible(boss, object_name(object_class(subject)))
    component = ability(subject)
    boss, _ = branch(boss, valid(component))
    boss, _ = branch(boss, tag(component, "Type.Monster.Class.Boss"))
    normal, _ = branch(unsummoned(normal, subject), valid(component))
    _, late = branch(join(boss, normal), tag(component, "Mode.Death"))
    late = push(late, "LateActors", subject)
    set_field(late, "Late", count("LateActors"))

    # A stored point belongs only to the original occupied slot. A floor in
    # another instance, a hostile's old corpse or an arbitrary room center
    # is never a valid substitute. No traces during normal play.
    g = graph("RglCombatObserveCell")
    subject, slot = arg("Subject"), arg("Slot")
    component = ability(subject)
    sample, missing = branch(entry(), valid(component))
    sample, replaced = branch(sample, equal(component, at("AliveASCs", slot)))
    next_check(join(missing, replaced), slot)
    inside, outside = in_play_cell(sample, subject)
    outside = push(outside, "OutsideSlots", slot)
    _, first = branch(outside, calculate("Greater_DoubleDouble", A=at("CheckAfter", slot), B="0.0"))
    next_check(first, slot, "12.0")
    returned, stable = branch(inside, calculate("Greater_DoubleDouble", A=at("CheckAfter", slot), B="0.0"))
    stable = join(stable, next_check(returned, slot))
    _, capture = branch(stable, contains("SafeSlots", slot))
    capture, _ = in_play_cell(capture, subject, inset=120)
    capture, candidate_pawn = as_pawn(capture, subject)
    base = value("Pawn", "GetMovementBaseActor", Pawn=candidate_pawn)
    capture, _ = branch(capture, valid(base))
    capture, _ = layers(capture, actor_level(base))
    _, capture = branch(capture, calculate("ClassIsChildOf", TestClass=object_class(base),
                                           ParentClass="/Script/Engine.Pawn"))
    capture = push(capture, "SafeSlots", slot)
    capture = push(capture, "SafeBases", base)
    push(capture, "SafeLocations", position(subject))

    g = graph("RglCombatReturnNeeded")
    required, _ = branch(entry(), combat("Active"))
    required, _ = branch(required, token_matches())
    required, _ = branch(required, get("RglRoomReady"))
    _, required = branch(required, combat("Sealed"))
    lost = foreach(required, combat("OutsideSlots"))
    slot = lost, "Array Element"
    subject = at("Alive", slot)
    try_return, _ = branch((lost, "LoopBody"), valid(subject))
    try_return, _ = branch(try_return, authority(subject))
    try_return, _ = branch(try_return, calculate("GreaterEqual_DoubleDouble", A=now(), B=at("CheckAfter", slot)))
    _, try_return = branch(try_return, contains("ReturnedSlots", slot))
    try_return, _ = branch(try_return, contains("SafeSlots", slot))
    try_return = next_check(try_return, slot, "4.0")
    component = ability(subject)
    try_return, _ = branch(try_return, valid(component))
    try_return, _ = branch(try_return, equal(component, at("AliveASCs", slot)))
    _, try_return = branch(try_return, tag(component, "Mode.Death"))
    try_return, _ = branch(try_return, valid(actor_level(subject)))
    this_room, other = layers(try_return, actor_level(subject))
    from_host, _ = branch(other, equal(actor_level(subject), combat("PersistentLevel")))
    from_host, _ = branch(from_host, contains("Persistent", subject))
    invoke(join(this_room, from_host), "RglCombatReturnTarget", Subject=subject, Slot=slot)

    g = graph("RglCombatReturnTarget")
    subject, slot = arg("Subject"), arg("Slot")
    # Physical relocation only. No replacement, damage, resurrection,
    # change to the denominator or automatic completion.
    recover, _ = branch(entry(), authority())
    recover, _ = branch(recover, valid(subject))
    recover, _ = branch(recover, contains("SafeSlots", slot))
    _, recover = branch(recover, contains("KilledSlots", slot))
    _, recover = branch(recover, contains("ReturnedSlots", slot))
    recover, _ = branch(recover, equal(at("Alive", slot), subject))
    _, recover = in_play_cell(recover, subject)
    recover, _ = branch(recover, value("Actor", "GetActorEnableCollision", self=subject))
    recover, escaped_pawn = as_pawn(recover, subject)
    movement = value("Pawn", "GetMovementComponent", self=escaped_pawn)
    recover, _ = branch(recover, valid(movement))
    recover, _ = branch(recover, value("ActorComponent", "IsActive", self=movement))
    anchor_index = value(array, "Array_Find", TargetArray=combat("SafeSlots"), ItemToFind=slot)
    floor = at("SafeBases", anchor_index)
    point = at("SafeLocations", anchor_index)
    recover, _ = branch(recover, valid(floor))
    recover, _ = layers(recover, actor_level(floor))
    probe = call(system, "LineTraceSingle", Start=point,
                 End=calculate("Add_VectorVector", A=point, B="(X=0,Y=0,Z=-350)"),
                 TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true")
    recover, _ = branch(after(recover, probe), (probe, "ReturnValue"))
    hit = call("GameplayStatics", "BreakHitResult", Hit=(probe, "OutHit"))
    recover, _ = branch(recover, equal((hit, "HitActor"), floor))
    component = hit, "HitComponent"
    recover, _ = branch(recover, valid(component))
    recover, _ = branch(recover, value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=component))
    collision = value("PrimitiveComponent", "GetCollisionResponseToChannel", self=component, Channel="ECC_Pawn")
    _, recover = branch(recover, calculate("Less_ByteByte", A=collision, B="2"))
    axis = call("KismetMathLibrary", "BreakVector", InVec=(hit, "ImpactNormal"))
    recover, _ = branch(recover, calculate("GreaterEqual_DoubleDouble", A=(axis, "Z"), B="0.7"))
    capsule = value("Actor", "GetComponentByClass", self=subject, ComponentClass="/Script/Engine.CapsuleComponent")
    recover, _ = branch(recover, valid(capsule))
    # Refuse a crowded anchor before TeleportTo can nudge the monster
    # through a thin wall in search of a nearby free spot.
    sweep = call(system, "CapsuleTraceSingleByProfile", Start=point,
                 End=calculate("Add_VectorVector", A=point, B="(X=0,Y=0,Z=1)"),
                 Radius=value("CapsuleComponent", "GetScaledCapsuleRadius", self=capsule),
                 HalfHeight=value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=capsule),
                 ProfileName="Pawn", bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true")
    _, recover = branch(after(recover, sweep), (sweep, "ReturnValue"))
    travel = call("Actor", "K2_TeleportTo", self=subject, DestLocation=point,
                  DestRotation=value("Actor", "K2_GetActorRotation", self=subject))
    recover, _ = branch(after(recover, travel), (travel, "ReturnValue"))
    recover = after(recover, call("MovementComponent", "StopMovementImmediately", self=movement))
    recover = push(recover, "ReturnedSlots", slot)
    increment(recover, "Recovered")

    g = graph("RglCombatTrackFault")
    clear, candidate = branch(entry(), value(string, "IsEmpty", InString=arg("Reason")))
    set_field(set_field(clear, "FaultCandidate", ""), "FaultSince", "0")
    same, fresh = branch(candidate, text_equal(combat("FaultCandidate"), arg("Reason")))
    set_field(set_field(fresh, "FaultCandidate", arg("Reason")), "FaultSince", now())
    expired, _ = branch(same, elapsed("FaultSince", arg("Grace")))
    set_field(expired, "Fault", arg("Reason"))

    g = graph("PollRGLCombat")
    poll, _ = branch(entry(), combat("Active"))
    poll, _ = branch(poll, authority())
    poll, _ = branch(poll, token_matches())
    poll, _ = branch(poll, valid(combat("Stream")))
    poll, _ = branch(poll, visible(combat("Stream")))
    poll = invoke(poll, "RglCombatDiscover")
    sealed, poll = branch(poll, combat("Sealed"))
    late = foreach(sealed, combat("Owned"))
    invoke((late, "LoopBody"), "RglCombatCheckLate", Subject=(late, "Array Element"))
    poll, _ = branch(poll, value(string, "IsEmpty", InString=combat("Fault")))
    for field in ("Cleared", "BossDead"):
        poll = set_field(poll, field, "false")
    poll = after(poll, call(array, "Array_Clear", TargetArray=combat("OutsideSlots")))
    poll = set_field(poll, "Unresolved", "0")
    boss, normal = branch(poll, combat("BossStage"))
    scans = []
    for flow, function in ((boss, "RglCombatCheckBoss"), (normal, "RglCombatCheckLife")):
        roster = foreach(flow, combat("Owned"))
        invoke((roster, "LoopBody"), function, Subject=(roster, "Array Element"))
        scans.append((roster, "Completed"))
    # Alive never shrinks during an encounter. Counting invalid entries
    # by index keeps a despawned corpse distinct from a missing live enemy.
    slots = foreach(join(*scans), combat("Alive"))
    live, unknown = branch((slots, "LoopBody"), valid((slots, "Array Element")))
    _, live = branch(live, contains("KilledSlots", (slots, "Array Index")))
    invoke(live, "RglCombatObserveCell", Subject=(slots, "Array Element"), Slot=(slots, "Array Index"))
    _, absent = branch(unknown, contains("KilledSlots", (slots, "Array Index")))
    increment(absent, "Unresolved")
    poll = set_field((slots, "Completed"), "Pending", count("PendingSlots"))
    poll = set_field(poll, "Observed", calculate("Add_IntInt", A=count("Alive"), B=combat("Pending")))
    poll = set_field(poll, "Dead", count("KilledSlots"))
    boss, normal = branch(poll, combat("BossStage"))
    boss = set_field(boss, "Required", combat("Observed"))
    # ceil(7n/10). Pending actors are charged at their worst-case count.
    seven_n = calculate("Multiply_IntInt", A=combat("Observed"), B="7")
    required = calculate("Divide_IntInt", A=calculate("Add_IntInt", A=seven_n, B="9"), B="10")
    normal = set_field(normal, "Required", required)
    poll, _ = branch(join(boss, normal), get("RglRoomReady"))
    pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    poll, _ = branch(poll, valid(pawn))
    poll, _ = branch(poll, equal(pawn, combat("Pawn")))
    player_asc = ability(pawn)
    poll, _ = branch(poll, valid(player_asc))
    _, poll = branch(poll, tag(player_asc, "Mode.Death"))
    ready, first_ready = branch(poll, combat("ReadySeen"))
    first_ready = set_field(first_ready, "ReadyAt", now())
    ready = join(ready, set_field(first_ready, "ReadySeen", "true"))
    boss, normal = branch(ready, combat("BossStage"))

    bound, never_bound = branch(boss, combat("BossBound"))
    invoke(never_bound, "RglCombatTrackFault", Reason="boss-never-observed", Grace="25.0")
    unresolved, bound = branch(bound, nonempty("Unresolved"))
    invoke(unresolved, "RglCombatTrackFault", Reason="boss-identity-lost", Grace="15.0")
    pending, bound = branch(bound, nonempty("Pending"))
    invoke(pending, "RglCombatTrackFault", Reason="boss-initialization-unresolved", Grace="25.0")
    lost, bound = branch(bound, calculate("Greater_IntInt", A=count("OutsideSlots"), B="0"))
    invoke(invoke(lost, "RglCombatReturnNeeded"), "RglCombatTrackFault", Reason="boss-outside-room", Grace="75.0")
    bound = invoke(bound, "RglCombatTrackFault", Reason="", Grace="0")
    bound, _ = branch(bound, contains("KilledSlots", combat("BossSlot")))
    bound, _ = branch(bound, calculate("EqualEqual_IntInt", A=combat("Dead"), B=combat("Required")))
    # Validate every discovered official boss before reporting the first victory.
    bound, _ = branch(bound, elapsed("LastChange", "2.0"))
    boss_cleared = set_field(bound, "BossDead", "true")

    normal, empty = branch(normal, nonempty("Observed"))
    invoke(empty, "RglCombatTrackFault", Reason="ordinary-roster-empty", Grace="25.0")
    # Lost targets stay in the denominator and never contribute a kill.
    capacity = calculate("Subtract_IntInt", A=count("Alive"), B=combat("Unresolved"))
    possible, impossible = branch(normal, calculate("GreaterEqual_IntInt", A=capacity, B=combat("Required")))
    invoke(impossible, "RglCombatTrackFault", Reason="ordinary-roster-unresolved", Grace="25.0")
    reachable = calculate("Subtract_IntInt", A=capacity, B=count("OutsideSlots"))
    possible, blocked = branch(possible, calculate("GreaterEqual_IntInt", A=reachable, B=combat("Required")))
    invoke(invoke(blocked, "RglCombatReturnNeeded"), "RglCombatTrackFault", Reason="ordinary-outside-room", Grace="75.0")
    possible = invoke(possible, "RglCombatTrackFault", Reason="", Grace="0")
    possible, _ = branch(possible, elapsed("ReadyAt", "3.0"))
    possible, _ = branch(possible, elapsed("LastChange", "2.0"))
    normal_cleared, _ = branch(possible, calculate("GreaterEqual_IntInt", A=combat("Dead"), B=combat("Required")))
    set_field(join(normal_cleared, boss_cleared), "Cleared", "true")

    g = graph("SealRGLCombat")
    seal, _ = branch(entry(), authority())
    seal, _ = branch(seal, combat("Active"))
    seal, _ = branch(seal, token_matches())
    seal, _ = branch(seal, text_equal(combat("Token"), arg("Token")))
    _, seal = branch(seal, combat("Sealed"))
    seal, _ = branch(seal, get("RglRoomReady"))
    seal, _ = branch(seal, valid(combat("Stream")))
    seal, _ = branch(seal, visible(combat("Stream")))
    seal, _ = branch(seal, combat("Cleared"))
    seal = invoke(seal, "PollRGLCombat")
    seal, _ = branch(seal, value(string, "IsEmpty", InString=combat("Fault")))
    seal, _ = branch(seal, combat("Cleared"))
    set_field(seal, "Sealed", "true")

    g = graph("EndRGLCombat")
    end, _ = branch(entry(), authority())
    remove, forget = branch(end, arg("RemovePersistent"))
    remove = invoke(remove, "RglCombatDiscover")
    remaining = foreach(remove, combat("Persistent"))
    subject = remaining, "Array Element"
    owned, _ = branch((remaining, "LoopBody"), valid(subject))
    owned, _ = branch(owned, authority(subject))
    owned, _ = branch(owned, equal(actor_level(subject), combat("PersistentLevel")))
    after(owned, call("Actor", "K2_DestroyActor", self=subject))
    clear_state(join(forget, (remaining, "Completed")))

    g = graph("PrepareRglCryptBoss")
    prepare, _ = branch(entry(), authority())
    prepare, _ = branch(prepare, combat("Active"))
    prepare, _ = branch(prepare, token_matches())
    prepare, _ = branch(prepare, combat("BossStage"))
    prepare, _ = branch(prepare, text_equal(combat("RoomPath"), crypt_room))
    for field in ("CryptPrepared", "CryptFailed"):
        _, prepare = branch(prepare, combat(field))
    stream = combat("Stream")
    prepare, _ = branch(prepare, valid(stream))
    prepare, _ = branch(prepare, equal(stream, get("RglRoomD")))
    _, prepare = branch(prepare, visible(stream))
    level = loaded_level(stream)
    prepare, _ = branch(prepare, valid(level))
    for field in ("RglRoomA", "RglRoomS"):
        prepare, _ = branch(prepare, valid(get(field)))
        prepare, _ = branch(prepare, visible(get(field)))
    arch_level = loaded_level(get("RglRoomA"))
    prepare, _ = branch(prepare, valid(arch_level))
    prepare, _ = branch(prepare, calculate("GreaterEqual_DoubleDouble", A=now(), B=combat("CryptProbeAt")))
    prepare = set_field(prepare, "CryptProbeAt", calculate("Add_DoubleDouble", A=now(), B="0.25"))
    origin = combat("Origin")

    def trace_center(flow, ignores_occluder=False):
        params = {"ActorsToIgnore": combat("CryptTraceIgnore")} if ignores_occluder else {}
        trace = call(system, "LineTraceSingle",
            Start=calculate("Add_VectorVector", A=origin, B="(X=0,Y=0,Z=50)"),
            End=calculate("Add_VectorVector", A=origin, B="(X=0,Y=0,Z=-50)"),
            TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true",
            **params)
        flow = after(flow, trace)
        if ignores_occluder:
            flow = after(flow, call(array, "Array_Clear", TargetArray=combat("CryptTraceIgnore")))
        hit_flow, miss = branch(flow, (trace, "ReturnValue"))
        set_field(miss, "CryptGround", "miss")
        hit = call("GameplayStatics", "BreakHitResult", Hit=(trace, "OutHit"))
        hit_flow, invalid = branch(hit_flow, valid((hit, "HitActor")))
        set_field(invalid, "CryptGround", "miss")
        return hit_flow, hit

    def walkable(flow, hit):
        # A scenery mesh can answer Visibility traces while allowing pawns
        # through. Only an actual query-enabled, Pawn-blocking floor supports
        # revealing the encounter. This applies after an occluder retry too.
        shape = hit, "HitComponent"
        flow, missing_shape = branch(flow, valid(shape))
        flow, disabled = branch(flow, value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=shape))
        pass_through, flow = branch(flow, ignores_pawn(shape))
        set_field(join(missing_shape, disabled, pass_through), "CryptGround", "no-pawn-floor")
        normal = call("KismetMathLibrary", "BreakVector", InVec=(hit, "ImpactNormal"))
        safe, steep = branch(flow, calculate("GreaterEqual_DoubleDouble", A=(normal, "Z"), B="0.7"))
        set_field(steep, "CryptGround", "steep")
        return safe

    def ignores_pawn(component):
        response = value("PrimitiveComponent", "GetCollisionResponseToChannel", self=component, Channel="ECC_Pawn")
        # ECR_Ignore and ECR_Overlap precede ECR_Block in ECollisionResponse.
        return calculate("Less_ByteByte", A=response, B="2")

    first, hit = trace_center(prepare)
    hit_actor = hit, "HitActor"
    own, foreign = branch(first, equal(actor_level(hit_actor), arch_level))
    hit_component = hit, "HitComponent"
    foreign = set_field(foreign, "CryptGround", "foreign-layer")
    foreign, _ = branch(foreign, valid(hit_component))
    nonblocking, blocking = branch(foreign, ignores_pawn(hit_component))
    set_field(blocking, "CryptGround", "pawn-blocking")

    # The trace ignores an entire actor. Verify its other query colliders before
    # hiding that actor from the follow-up, including separate Pawn-only shapes.
    components = foreach(nonblocking, value("Actor", "K2_GetComponentsByClass", self=hit_actor,
        ComponentClass="/Script/Engine.PrimitiveComponent"))
    component = components, "Array Element"
    sibling, _ = branch((components, "LoopBody"), valid(component))
    _, sibling = branch(sibling, equal(component, hit_component))
    sibling, _ = branch(sibling, value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=component))
    _, blocked = branch(sibling, ignores_pawn(component))
    set_field(blocked, "CryptGround", "pawn-blocking")
    retry, _ = branch((components, "Completed"), text_equal(combat("CryptGround"), "foreign-layer"))
    retry, second_hit = trace_center(push(retry, "CryptTraceIgnore", hit_actor), ignores_occluder=True)
    retry, wrong_layer = branch(retry, equal(actor_level((second_hit, "HitActor")), arch_level))
    set_field(wrong_layer, "CryptGround", "foreign-layer")
    prepare = set_field(join(walkable(own, hit), walkable(retry, second_hit)), "CryptGround", "confirmed")
    prepare, bad_path = branch(prepare, value(string, "StartsWith",
        SourceString=path(level), InPrefix=crypt_room + "_LevelInstance_"))

    def find_marker(suffix):
        soft_path = value(system, "MakeSoftObjectPath",
            PathString=value(string, "Concat_StrStr", A=path(level), B=suffix))
        soft = value(system, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft_path)
        return value(system, "Conv_SoftObjectReferenceToObject", SoftObject=soft)

    # Resolve and verify every authored marker before changing the group.
    group = find_marker(".BP_GameSpawnerGroup_C_0")
    prepare, no_group = branch(prepare, valid(group))
    prepare, wrong_group = branch(prepare, text_equal(object_name(object_class(group)), "BP_GameSpawnerGroup_C"))
    prepare, wrong_outer = branch(prepare, equal(value(system, "GetOuterObject", Object=group), level))
    failures = [bad_path, no_group, wrong_group, wrong_outer]
    markers = []
    for index in range(len(crypt_bosses)):
        marker = find_marker(".BP_GameSpawner_C_" + str(index))
        for condition in (
            valid(marker),
            text_equal(object_name(object_class(marker)), "BP_GameSpawner_C"),
            equal(value(system, "GetOuterObject", Object=marker), level),
        ):
            prepare, failure = branch(prepare, condition)
            failures.append(failure)
        # Resolve a typed actor pin without loading a cooked class into the editor.
        candidate = pin(*marker, output=True)
        casts = [str(action) for action in g.list_available_nodes([candidate])
                 if str(action).lower().endswith("|casttopawn")]
        assert len(casts) == 1, casts
        cast = g.create_node_from_name(casts[0], u.Vector2D(), [candidate])
        assert cast and g.retarget_node_class(cast, u.Pawn.static_class(), u.Actor.static_class())
        wire(cast, "Object", marker)
        after(prepare, cast)
        prepare = cast, "then"
        failures.append((cast, "CastFailed"))
        typed_pins = [str(p.get_pin_name()) for p in L.list_output_pins(cast)
                      if str(p.get_pin_name()).lower().startswith("as")]
        assert len(typed_pins) == 1, typed_pins
        typed = cast, typed_pins[0]
        for condition in (authority(typed), equal(value("Actor", "GetAttachParentActor", self=typed), group)):
            prepare, failure = branch(prepare, condition)
            failures.append(failure)
        markers.append(typed)
    prepare = set_field(prepare, "CryptChoice", calculate("RandomInteger", Max=str(len(crypt_bosses))))
    for index, boss_name in enumerate(crypt_bosses):
        selected, prepare = branch(prepare, calculate("EqualEqual_IntInt", A=combat("CryptChoice"), B=str(index)))
        for number, marker in enumerate(markers):
            if number != index:
                selected = after(selected, call("Actor", "K2_DestroyActor", self=marker))
                failure, selected = branch(selected, valid(marker))
                failures.append(failure)
        selected, failure = branch(selected, valid(markers[index]))
        failures.append(failure)
        selected = set_field(selected, "CryptBoss", boss_name)
        set_field(selected, "CryptPrepared", "true")
    set_field(join(*failures, prepare), "CryptFailed", "true")


build_rgl_combat()
