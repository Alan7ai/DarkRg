"""Observe nearby blockers in Ruins using the possessed pawn's capsule and profile."""


def install(source):
    """Install after actor_observer so contacts share its match key and disk writes."""
    for anchor, extra in (
        ('    "IdentitySeen3744": L.get_array_type(L.get_basic_type_by_name("string")),', _FIELDS),
        ('L.add_function_graph(bp, "RepairRuinsKeepSeam")',
         'L.add_function_graph(bp, "ObserveRuinsContact3745")'),
        ('after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",\n'
         '                        FunctionName="RepairRuinsKeepSeam",', _TIMER),
        ('new_match = after(new_match, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("IdentitySeen3744")))',
         'new_match = after(new_match, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("RuinsContacts3745")))'),
        ('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]', _GRAPH),
    ):
        if source.count(anchor) != 1:
            raise ValueError(f"Missing or ambiguous Ruins contact anchor {anchor!r}")
        source = source.replace(anchor, extra + "\n" + anchor)
    return source


_FIELDS = '''    "RuinsContacts3745": L.get_array_type(L.get_basic_type_by_name("string")),
    "RuinsIgnore3745": L.get_array_type(L.get_object_reference_type(u.Actor)),'''

_TIMER = '''begin_ready = after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",
    FunctionName="ObserveRuinsContact3745", Time="0.2", bLooping="true", bMaxOncePerFrame="true"))'''

_GRAPH = '''
def build_ruins_contact_probe():
    global g
    previous = g
    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ObserveRuinsContact3745")
    flow, left = branch(entry(), phase(0))
    after(left, call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="ObserveRuinsContact3745"))
    _, flow = branch(flow, get("EndingRound3744"))
    flow, _ = branch(flow, get("PlanReady"))
    pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    flow, _ = branch(flow, valid(pawn))
    flow, _ = branch(flow, value("Actor", "HasAuthority", self=pawn))
    # Intent is the last consumed world-space movement vector, not camera facing.
    intent = value("Pawn", "GetLastMovementInputVector", self=pawn)
    flow, _ = branch(flow, crypt_bool("Greater_DoubleDouble", A=crypt_bool("VSizeXY", A=intent), B="0.1"))
    direction = crypt_bool("Vector_Normal2D", A=intent)
    velocity = value("Actor", "GetVelocity", self=pawn)
    forward_speed = crypt_bool("Dot_VectorVector", A=velocity, B=direction)
    flow, _ = branch(flow, crypt_bool("Less_DoubleDouble", A=forward_speed, B="35"))

    # A player can hit the first obstruction before the normal five-second poll.
    current, first = branch(flow, value("KismetStringLibrary", "EqualEqual_StrStr",
        A=get("PlanMatch"), B=get("IdentityMatch3744")))
    first = after(first, call(manager_class, "ObserveActorIdentity3744"))
    flow, _ = branch(join(current, first), valid(get("IdentityRecord3744")))
    flow, _ = branch(flow, value("KismetStringLibrary", "EqualEqual_StrStr",
        A=get("PlanMatch"), B=get("IdentityMatch3744")))
    flow, _ = branch(flow, crypt_bool("Less_IntInt", A=floor1_count("RuinsContacts3745"), B="64"))
    capsule = value("Actor", "GetComponentByClass", self=pawn, ComponentClass="/Script/Engine.CapsuleComponent")
    flow, _ = branch(flow, valid(capsule))
    origin = value("SceneComponent", "K2_GetComponentLocation", self=capsule)
    profile = value("PrimitiveComponent", "GetCollisionProfileName", self=capsule)
    fallback = crypt_bool("BooleanOR",
        A=crypt_bool("EqualEqual_NameName", A=profile, B="None"),
        B=crypt_bool("EqualEqual_NameName", A=profile, B="Custom"))
    query = crypt_bool("SelectName", A="Pawn", B=profile, bPickA=fallback)
    # bIgnoreSelf alone ignores the manager. Exclude the player explicitly and
    # release that reference immediately, including misses and duplicate hits.
    flow = append(flow, "RuinsIgnore3745", pawn)
    sweep = call("KismetSystemLibrary", "CapsuleTraceSingleByProfile",
        Start=origin, End=crypt_bool("Add_VectorVector", A=origin,
            B=crypt_bool("Multiply_VectorFloat", A=direction, B="25")),
        Radius=value("CapsuleComponent", "GetScaledCapsuleRadius", self=capsule),
        HalfHeight=value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=capsule),
        ProfileName=query, bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true",
        ActorsToIgnore=get("RuinsIgnore3745"))
    done = after(after(flow, sweep), call("KismetArrayLibrary", "Array_Clear", TargetArray=get("RuinsIgnore3745")))
    hit, miss = branch(done, (sweep, "ReturnValue"))
    parts = call("GameplayStatics", "BreakHitResult", Hit=(sweep, "OutHit"))
    actor, component = (parts, "HitActor"), (parts, "HitComponent")
    hit, _ = branch(hit, valid(actor))
    hit, _ = branch(hit, valid(component))
    key = crypt_actor_field(hallway_text("object", component), "item", identity_int((parts, "HitItem")))

    def name(obj):
        return value("KismetStringLibrary", "Conv_NameToString", InName=obj)

    def record(edge, token, state, fields):
        _, fresh = branch(edge, value("KismetArrayLibrary", "Array_Contains",
            TargetArray=get("RuinsContacts3745"), ItemToFind=token))
        fresh = append(fresh, "RuinsContacts3745", token)
        identity_record(fresh, "RuinsContact3745", identity_common() + (
            ("state", state), ("pawn", hallway_text("vector", origin)),
            ("input", hallway_text("vector", intent)), ("velocity", hallway_text("vector", velocity)),
            ("profile", name(profile)), ("query", name(query)),
        ) + fields)

    record(miss, "clear", "clear", ())
    record(hit, key, "candidate", (
        ("actor", hallway_text("object", actor)), ("component", hallway_text("object", component)),
        ("type", identity_class_name(component)), ("item", identity_int((parts, "HitItem"))),
        ("impact", hallway_text("vector", (parts, "ImpactPoint"))),
        ("normal", hallway_text("vector", (parts, "ImpactNormal"))),
        ("distance", hallway_text("real", (parts, "Distance"))),
        ("overlap", hallway_text("bool", (parts, "bInitialOverlap"))),
        ("collision", name(value("PrimitiveComponent", "GetCollisionProfileName", self=component))),
        ("actorHidden", hallway_text("bool", external_hidden(actor))),
        ("hidden", gear_hidden(component)),
        ("visible", hallway_text("bool", value("SceneComponent", "IsVisible", self=component))),
        ("rendered", hallway_text("bool", value("PrimitiveComponent", "WasRecentlyRendered",
            self=component, Tolerance="0.5"))),
    ))
    g = previous


build_ruins_contact_probe()
'''
