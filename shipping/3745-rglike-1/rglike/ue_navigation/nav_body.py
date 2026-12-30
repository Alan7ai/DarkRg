"""Built into the manager after declarations. Observe one native ground point."""


def build_rgl_nav_sampling():
    global g
    nav = "/Script/NavigationSystem.NavigationSystemV1"
    strings = "KismetStringLibrary"
    maximum_attempts = "3"

    def graph(name):
        return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)

    def math(name, **args):
        return value("KismetMathLibrary", name, **args)

    def at_limit(flow, result):
        # The director latches the first nonempty value. Preserve its ability
        # to call again until a positive projection or the final attempt.
        exhausted, _ = branch(flow, math("GreaterEqual_IntInt", A=get("RglNavAttempts3745"),
                                          B=maximum_attempts))
        store(exhausted, "RglNavResult3745", result)

    g = graph("ResetRglNav3745")
    flow, _ = branch(entry(), value("Actor", "HasAuthority"))
    flow = store(flow, "RglNavAttempts3745", "0")
    flow = store(flow, "RglNavNextSample3745", "0.0")
    store(flow, "RglNavResult3745", "")

    g = graph("SampleRglNav3745")
    room_token = get("RglRoomToken")
    flow = entry()
    for condition in (
        value("Actor", "HasAuthority"),
        get("RglRoomReady"),
        get("RglRoomStillLive"),
        math("EqualEqual_IntInt", A=get("RglRoomState"), B="6"),
        math("Not_PreBool", A=get("RglRoomClosing")),
        math("Not_PreBool", A=value(strings, "IsEmpty", InString=room_token)),
        value(strings, "EqualEqual_StrStr", A=room_token, B=get("RglCombatToken")),
        value(strings, "IsEmpty", InString=get("RglNavResult3745")),
        math("Less_IntInt", A=get("RglNavAttempts3745"), B=maximum_attempts),
        math("GreaterEqual_DoubleDouble", A=now(), B=get("RglNavNextSample3745")),
    ):
        flow, _ = branch(flow, condition)

    flow = store(flow, "RglNavNextSample3745", math("Add_DoubleDouble", A=now(), B="2.0"))
    flow = store(flow, "RglNavAttempts3745", math("Add_IntInt", A=get("RglNavAttempts3745"), B="1"))
    player = get("RglRoomPawn")
    actual_player = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    flow, missing_player = branch(flow, valid(player))
    flow, changed_player = branch(flow, equal(player, actual_player))
    base = value("Pawn", "GetMovementBaseActor", Pawn=player)
    flow, no_base = branch(flow, valid(base))
    level = value("Actor", "GetLevel", self=base)
    grounded = []
    for layer in ("A", "D", "S"):
        ready_level = get("RglRoomReadyLevel" + layer)
        available, absent = branch(flow, valid(ready_level))
        here, elsewhere = branch(available, equal(level, ready_level))
        grounded.append(here)
        flow = join(absent, elsewhere)
    foreign_base = flow

    capsule = value("Actor", "GetComponentByClass", self=player, ComponentClass="/Script/Engine.CapsuleComponent")
    flow, no_capsule = branch(join(*grounded), valid(capsule))
    flow, different_root = branch(flow, equal(capsule, value("Actor", "K2_GetRootComponent", self=player)))
    flow, no_nav = branch(flow, valid(value(nav, "GetNavigationSystem")))
    no_source = join(missing_player, changed_player, no_base, foreign_base, no_capsule, different_root, no_nav)
    at_limit(no_source, "nav:unavailable")
    busy, flow = branch(flow, value(nav, "IsNavigationBeingBuiltOrLocked"))
    at_limit(busy, "nav:building")

    half_height = value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=capsule)
    offset = math("MakeVector", Z=math("Multiply_DoubleDouble", A=half_height, B="-1"))
    feet = math("Add_VectorVector", A=position(player), B=offset)
    projection = call(nav, "K2_ProjectPointToNavigation", Point=feet, QueryExtent="(X=30,Y=30,Z=35)")
    # Both outputs feed the same impure setter through a pure select, so the
    # Blueprint data-gathering phase evaluates the projection once.
    projected = math("SelectVector", A=(projection, "ProjectedLocation"),
                     B="(X=1000000,Y=0,Z=0)", bPickA=(projection, "ReturnValue"))
    flow = store(flow, "RglNavProjection3745", projected)
    distance = math("Vector_Distance", V1=feet, V2=get("RglNavProjection3745"))
    near, failed = branch(flow, math("LessEqual_DoubleDouble", A=distance, B="40.0"))
    store(near, "RglNavResult3745", "nav:projected")
    at_limit(failed, "nav:projection-failed")


build_rgl_nav_sampling()
