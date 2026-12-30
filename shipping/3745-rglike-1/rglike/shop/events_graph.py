"""Observe the original local interactions without sending a second activation."""


def _rgl_install_shop_events():
    global g
    previous = g
    gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    phase = "RglPhase3745"
    pawn_key = "RoundPawn3744"
    npc_key = "RglSmuggler3745"
    lease = (("RglWatchShopPawn3745", pawn_key), ("RglWatchShopNpc3745", npc_key))
    watchers = (("PlayerPrimary", pawn_key), ("MerchantPrimary", npc_key),
                ("NpcEvent", pawn_key), ("NpcTag", pawn_key))

    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglStopShopEvents3745")
    flow = store(entry(), "RglBoothPending3745", "false")
    for watch, _ in watchers:
        task = "RglWatch" + watch + "3745"
        bound, missing = branch(flow, valid(get(task)))
        stopped = after(bound, call("/Script/GameplayAbilities.AbilityAsync", "EndAction", self=get(task)))
        flow = reset_ref(join(stopped, missing), task)
    for owner, _ in lease:
        flow = reset_ref(flow, owner)

    g = _shop_event_graph

    def at_shop(source):
        flow, _ = branch(source, get("RglActive3745"))
        _, flow = branch(flow, get("EndingRound3744"))
        flow, _ = branch(flow, rgl_gear_int("EqualEqual", get(phase), "10"))
        flow, _ = branch(flow, get("RglSmugglerReady3745"))
        for _, actual in lease:
            flow, _ = branch(flow, valid(get(actual)))
        return flow

    def current(source):
        flow = at_shop(source)
        for owner, actual in lease:
            flow, _ = branch(flow, equal(get(owner), get(actual)))
        return flow

    def note(flow, metric):
        return store(flow, "RglVisit" + metric + "3745", "true")

    def request_page(matches):
        confirmed = note(matches, "ConfirmedNpc")
        return store(confirmed, "RglBoothPending3745", "true")

    def measure_hit(flow, hit, field):
        found = call("GameplayStatics", "BreakHitResult", Hit=hit)
        matches, _ = branch(flow, equal((found, "HitActor"), get(npc_key)))
        matches = note(matches, "MerchantHit")
        # Only the completed NPC interaction on the local pawn may open a page.
        # The primary action and F key counters remain purely observational.
        if field == "NpcEvent":
            _, matches = branch(matches, get("RglBoothBound3745"))
            request_page(matches)

    def observe_event(listener, field):
        received = current((listener, "EventReceived"))
        received = note(received, field)
        payload = pin(listener, "Payload", output=True)
        names = [str(x) for x in g.list_available_nodes([payload]) if "breakgameplayeventdata" in str(x).lower()]
        assert len(names) == 1, names
        fields = g.create_node_from_name(names[0], u.Vector2D(), [payload])
        wire(fields, "GameplayEventData", (listener, "Payload"))
        context = fields, "ContextHandle"
        targets = fields, "TargetData"
        target, other = branch(received, equal((fields, "Target"), get(npc_key)))
        in_targets, other = branch(other, value(gas, "DoesTargetDataContainActor",
            TargetData=targets, Index="0", Actor=get(npc_key)))
        target = note(join(target, in_targets), "MerchantTarget")
        if field == "NpcEvent":
            already_open, vacant = branch(target, get("RglBoothBound3745"))
            target = join(already_open, request_page(vacant))
        hit, fallback = branch(join(target, other), value(gas, "EffectContextHasHitResult", EffectContext=context))
        measure_hit(hit, value(gas, "EffectContextGetHitResult", EffectContext=context), field)
        hit, _ = branch(fallback, value(gas, "TargetDataHasHitResult", HitResult=targets, Index="0"))
        measure_hit(hit, value(gas, "GetHitResultFromTargetData", HitResult=targets, Index="0"), field)

    arm = at_shop((_shop_listener_start, "then"))
    keep, changed = branch(arm, value("KismetMathLibrary", "BooleanAND",
        A=equal(get(lease[0][0]), get(pawn_key)), B=equal(get(lease[1][0]), get(npc_key))))
    changed = after(changed, call(manager_class, "RglStopShopEvents3745"))
    for owner, actual in lease:
        changed = store(changed, owner, get(actual))
    arm = join(keep, changed)
    actions = [str(x) for x in g.list_available_nodes([])]
    for field, actor in watchers:
        task = "RglWatch" + field + "3745"
        bound, start = branch(arm, valid(get(task)))
        start, no_component = branch(start, valid(value(gas, "GetAbilitySystemComponent", Actor=get(actor))))
        counter = field == "NpcTag"
        search = "waitgameplaytagcountchangedonactor" if counter else "waitgameplayeventtoactor"
        matches = [x for x in actions if search in x.lower()]
        assert len(matches) == 1, (search, matches)
        listener = g.create_node_from_name(matches[0], u.Vector2D(), [])
        wire(listener, "TargetActor", get(actor))
        if counter:
            wire(listener, "Tag", '(TagName="Ability.NPC.Interact")')
        else:
            tag = "Ability.NPC.Interact" if field == "NpcEvent" else "Event.Interact.Trigger.Primary"
            wire(listener, "EventTag", '(TagName="' + tag + '")')
            wire(listener, "OnlyTriggerOnce", "false")
            wire(listener, "OnlyMatchExact", "true")
        created = store(after(start, listener), task, (listener, "AsyncTaskProxy"))
        arm = join(bound, no_component, created)
        if counter:
            changed = current((listener, "TagCountChanged"))
            active, _ = branch(changed, rgl_gear_int("Greater", (listener, "TagCount"), "0"))
            note(active, "NpcInteractTagSeen")
        else:
            observe_event(listener, field)
    g = previous


_rgl_install_shop_events()
