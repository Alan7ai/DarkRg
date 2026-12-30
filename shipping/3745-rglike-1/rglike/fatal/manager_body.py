# Author the registered-enemy watcher roster after the manager's first compile.
def build_rgl_fatal_manager():
    global g
    previous_graph = g
    owner = L.generated_class(bp).get_path_name()
    watcher_class = rgl_hit_watch_class.get_path_name()
    array = "KismetArrayLibrary"
    math = "KismetMathLibrary"
    string = "KismetStringLibrary"
    system = "KismetSystemLibrary"
    gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    asc = "/Script/GameplayAbilities.AbilitySystemComponent"
    marker = "DNDRglFatalLive3745"

    def graph(name):
        return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)

    def invoke(flow, name, **args):
        return after(flow, call(owner, name, **args))

    def checks(flow, *conditions):
        skipped = []
        for condition in conditions:
            flow, skip = branch(flow, condition)
            skipped.append(skip)
        return flow, join(*skipped)

    def either(first, second):
        return value(math, "BooleanOR", A=first, B=second)

    def negate(flag):
        return value(math, "Not_PreBool", A=flag)

    def number(a, b):
        return value(math, "EqualEqual_IntInt", A=a, B=b)

    def text(a, b):
        return value(string, "EqualEqual_StrStr", A=a, B=b)

    def positive_health(amount):
        return value(math, "Greater_DoubleDouble", A=amount, B="0.0")

    def ability(subject):
        return value(gas, "GetAbilitySystemComponent", Actor=subject)

    def alive(component):
        count = value(asc, "GetGameplayTagCount", self=component, GameplayTag='(TagName="Mode.Death")')
        return number(count, "0")

    def contains(field, item):
        return value(array, "Array_Contains", TargetArray=get(field), ItemToFind=item)

    def watcher_field(watcher, name):
        node = g.add_get_member_variable_node(name, watcher_class)
        assert node, name
        wire(node, "self", watcher)
        return node, name

    def clear_array(flow, field):
        return after(flow, call(array, "Array_Clear", TargetArray=get(field)))

    def release(flow, watcher):
        flow = after(flow, call(watcher_class, "RglReleaseFatal3745", self=watcher))
        return after(flow, call("Actor", "K2_DestroyActor", self=watcher))

    g = graph("RglFatalEligible3745")
    enemy = entry()[0], "Enemy"
    hero = get("RglFatalHero3745")
    eligible, declined = checks(entry(), valid(enemy), negate(equal(enemy, hero)),
        value("Actor", "HasAuthority", self=enemy))
    enemy_type = value("GameplayStatics", "GetObjectClass", Object=enemy)
    enemy_soft = value(system, "Conv_ClassToSoftClassReference", Class=enemy_type)
    class_path = value(system, "Conv_SoftClassReferenceToString", SoftClassReference=enemy_soft)
    # The combat manager admits native monsters to Owned. Recheck the
    # class and reject summoned/Pawn-owned allies before installing a callback.
    enemy_owner = value("Actor", "GetOwner", self=enemy)
    eligible, rejected = checks(eligible,
        value(string, "StartsWith", SourceString=class_path, InPrefix="/Game/DungeonCrawler/Characters/Monster/"),
        negate(value(string, "Contains", SearchIn=class_path, Substring="_Summoned_", bUseCase="false")),
        negate(equal(enemy_owner, hero)), negate(equal(enemy_owner, get("RoundController3744"))),
        negate(equal(value("Actor", "GetInstigator", self=enemy), hero)))
    component = ability(enemy)
    eligible, no_component = checks(eligible, valid(component),
        negate(equal(component, get("RglFatalHeroASC3745"))), alive(component))
    health = call(asc, "GetGameplayAttributeValue", self=component, Attribute=get("RglHealthAttribute3745"))
    eligible, no_health = checks(eligible, (health, "bFound"),
        positive_health((health, "ReturnValue")))
    accepted = next(node for node in g.list_all_nodes() if isinstance(node, u.K2Node_FunctionResult))
    rejected_return = g.add_return_node()
    wire(accepted, "Accepted", "true")
    wire(rejected_return, "Accepted", "false")
    after(eligible, accepted)
    after(join(declined, rejected, no_component, no_health), rejected_return)

    g = graph("RglClearFatal3745")
    tagged, untagged = branch(entry(), value("Actor", "ActorHasTag", Tag=marker))
    closed = after(tagged, call(array, "Array_RemoveItem", TargetArray=get("Tags"), Item=marker))
    tracked = foreach(join(closed, untagged), get("RglFatalWatchers3745"))
    target = tracked, "Array Element"
    watcher, _ = branch((tracked, "LoopBody"), valid(target))
    release(watcher, target)
    cleared = (tracked, "Completed")
    for field in ("RglFatalWatchers3745", "RglFatalKept3745", "RglFatalCovered3745", "RglFatalFailed3745"):
        cleared = clear_array(cleared, field)
    for field in ("RglFatalCandidate3745", "RglFatalHero3745", "RglFatalHeroASC3745"):
        cleared = reset_ref(cleared, field)
    cleared = store(cleared, "RglFatalRetryAt3745", "0.0")
    store(cleared, "RglFatalToken3745", "")

    g = graph("RglSyncFatal3745")
    hero, pc = get("RoundPawn3744"), get("RoundController3744")
    phase = get("RglPhase3745")
    token = get("RglNonce3745")
    stream = get("RglCombatStream")
    hero_component = ability(hero)
    sync, disabled = checks(entry(), get("RglDevFatal3745"), get("PlanReady"), get("RglActive3745"),
        negate(get("EndingRound3744")), negate(get("AbandonStairAccepted3745")), negate(get("RglFaulted3745")),
        either(either(number(phase, "4"), number(phase, "5")), number(phase, "11")),
        value("Actor", "HasAuthority"))
    sync, detached = checks(sync, valid(hero), valid(pc), get("RglHealthBound3745"),
        negate(get("RglHealthChanging3745")), valid(get("HealthTask3744")),
        value("Controller", "IsLocalPlayerController", self=pc),
        equal(pc, value("GameplayStatics", "GetPlayerController", PlayerIndex="0")),
        equal(hero, value("Controller", "K2_GetPawn", self=pc)),
        valid(hero_component), equal(hero_component, get("RglHealthSource3745")), alive(hero_component))
    sync, offroom = checks(sync, get("RglRoomReady"), number(get("RglRoomState"), "6"),
        get("RglCombatActive"), text(get("RglCombatFault"), ""), negate(text(token, "")),
        text(get("RglRoomToken"), token), text(get("RglCombatToken"), token), valid(stream),
        value("LevelStreaming", "IsLevelVisible", self=stream),
        valid(value("LevelStreaming", "GetLoadedLevel", self=stream)))
    health = call(asc, "GetGameplayAttributeValue", self=hero_component, Attribute=get("RglHealthAttribute3745"))
    sync, no_health = checks(sync, (health, "bFound"), positive_health((health, "ReturnValue")))
    # A closed gate usually has no allocations. The actor tag marks the
    # open window even when the current roster contains zero live enemies.
    count = value(array, "Array_Length", TargetArray=get("RglFatalWatchers3745"))
    close, _ = branch(join(disabled, detached, offroom, no_health), either(
        value("Actor", "ActorHasTag", Tag=marker), value(math, "Greater_IntInt", A=count, B="0")))
    invoke(close, "RglClearFatal3745")

    current, changed = checks(sync, text(get("RglFatalToken3745"), token),
        equal(get("RglFatalHero3745"), hero), equal(get("RglFatalHeroASC3745"), hero_component))
    changed = invoke(changed, "RglClearFatal3745")
    changed = store(changed, "RglFatalToken3745", token)
    changed = store(changed, "RglFatalHero3745", hero)
    changed = store(changed, "RglFatalHeroASC3745", hero_component)
    tagged, not_tagged = branch(join(current, changed), value("Actor", "ActorHasTag", Tag=marker))
    reopened = after(not_tagged, call(array, "Array_AddUnique", TargetArray=get("Tags"), NewItem=marker))
    retry, same_epoch = branch(join(tagged, reopened),
        value(math, "GreaterEqual_DoubleDouble", A=now(), B=get("RglFatalRetryAt3745")))
    retry = clear_array(retry, "RglFatalFailed3745")
    retry = store(retry, "RglFatalRetryAt3745", value(math, "Add_DoubleDouble", A=now(), B="1.0"))
    prune = join(retry, same_epoch)
    for field in ("RglFatalKept3745", "RglFatalCovered3745"):
        prune = clear_array(prune, field)
    tracked = foreach(prune, get("RglFatalWatchers3745"))
    watcher = tracked, "Array Element"
    active, _ = branch((tracked, "LoopBody"), valid(watcher))
    enemy = watcher_field(watcher, "RglHitEnemy3745")
    keep, stale = checks(active, watcher_field(watcher, "RglHitLive3745"), valid(enemy),
        equal(value("Actor", "GetOwner", self=watcher), current_manager()),
        equal(watcher_field(watcher, "RglHitHero3745"), hero),
        equal(watcher_field(watcher, "RglHitHeroASC3745"), hero_component),
        equal(watcher_field(watcher, "RglHitEnemyASC3745"), ability(enemy)),
        contains("RglCombatOwned", enemy), negate(contains("RglFatalCovered3745", enemy)))
    candidate = call(owner, "RglFatalEligible3745", Enemy=enemy)
    keep, dead = branch(after(keep, candidate), (candidate, "Accepted"))
    release(join(stale, dead), watcher)
    keep = append(keep, "RglFatalKept3745", watcher)
    append(keep, "RglFatalCovered3745", enemy)
    pruned = clear_array((tracked, "Completed"), "RglFatalWatchers3745")
    pruned = after(pruned, call(array, "Array_Append", TargetArray=get("RglFatalWatchers3745"),
        SourceArray=get("RglFatalKept3745")))
    pruned = clear_array(pruned, "RglFatalKept3745")

    # Iterate only the combat observer's existing room roster. A valid
    # watcher is retained and attempted binds are throttled per failed target.
    owned = foreach(pruned, get("RglCombatOwned"))
    enemy = owned, "Array Element"
    add, _ = checks((owned, "LoopBody"), valid(enemy), negate(contains("RglFatalCovered3745", enemy)),
        negate(contains("RglFatalFailed3745", enemy)))
    candidate = call(owner, "RglFatalEligible3745", Enemy=enemy)
    add, _ = branch(after(add, candidate), (candidate, "Accepted"))
    transform = value("Actor", "GetTransform", self=hero)
    start = call("GameplayStatics", "BeginDeferredActorSpawnFromClass",
        ActorClass=watcher_class, Owner=current_manager(), SpawnTransform=transform,
        CollisionHandlingOverride="AlwaysSpawn")
    deferred = start, "ReturnValue"
    adding, failed = branch(after(add, start), valid(deferred))
    finish = call("GameplayStatics", "FinishSpawningActor", Actor=deferred, SpawnTransform=transform)
    spawned = finish, "ReturnValue"
    complete, unspawned = branch(after(adding, finish), valid(spawned))
    unspawned = after(unspawned, call("Actor", "K2_DestroyActor", self=deferred))
    complete = after(complete, call(system, "SetObjectPropertyByName", Object=current_manager(),
        PropertyName="RglFatalCandidate3745", Value=spawned))
    watcher = get("RglFatalCandidate3745")
    typed, wrong = branch(complete, valid(watcher))
    wrong = after(wrong, call("Actor", "K2_DestroyActor", self=spawned))
    bound = after(typed, call(watcher_class, "RglBindFatal3745", self=watcher, Hero=hero, Enemy=enemy,
        Health=get("RglHealthAttribute3745")))
    accepted, inactive = branch(bound, watcher_field(watcher, "RglHitLive3745"))
    dropped = release(inactive, watcher)
    declined = append(join(failed, unspawned, wrong, dropped), "RglFatalFailed3745", enemy)
    accepted = append(accepted, "RglFatalWatchers3745", watcher)
    accepted = append(accepted, "RglFatalCovered3745", enemy)
    reset_ref(join(accepted, declined), "RglFatalCandidate3745")
    clear_array((owned, "Completed"), "RglFatalCovered3745")
    g = previous_graph


build_rgl_fatal_manager()
