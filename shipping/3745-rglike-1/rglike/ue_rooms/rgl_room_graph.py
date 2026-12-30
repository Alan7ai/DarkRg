"""RGL single-room transfer, authored with the project's UE graph helpers."""

_RR_IDLE = "0"
_RR_MOVE_TO_HOLD = "1"
_RR_WAIT_ON_HOLD = "2"
_RR_DRAIN = "3"
_RR_LOADING = "4"
_RR_LANDING = "5"
_RR_READY = "6"
_RR_FAILED = "7"
_RR_ALL_STREAMS = (*_RGL_ROOM_LAYERS, "InitialA", "InitialD", "InitialS")
_RR_BATH_PREFIX = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/DCLayout_"
_RR_ENVIRONMENT_LEVEL = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Cursed_Env.Ruins_Cursed_Env:PersistentLevel"
_RR_REQUIRED_LAYERS = ("A", "D", "S")
_RR_PLAN_KEYS = ("Match", "Generation", "Digest")
_RR_BATH_LANDMARKS = (
    ("D", "DCPlayerStart_0", "DCPlayerStart"),
    ("A", "BP_FixedStairDown_C_0", "BP_FixedStairDown_C"),
)


def rr_graph(name):
    return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)


def rr_field(name):
    return get("RglRoom" + name)


def rr_store(flow, name, data):
    return store(flow, "RglRoom" + name, data)


def rr_arg(name):
    return entry()[0], name


def rr_run(flow, name, **args):
    return after(flow, call(manager_class, name, **args))


def rr_fixed_mimic(flow, stream):
    # Only these two authored monster points are fixed Common. Leave chest
    # lotteries, unique rolls, linking, spawn timing and enemy creation native.
    bypass = []

    def guard(source, condition):
        passed, skipped = branch(source, condition)
        bypass.append(skipped)
        return passed

    syslib = "KismetSystemLibrary"
    flow = guard(flow, get("RglActive3745"))
    flow = guard(flow, get("RglBandChecked3745"))
    flow = guard(flow, rr_same_string(rr_field("Token"), get("RglNonce3745")))
    flow = guard(flow, rr_math("Not_PreBool", A=value("LevelStreaming", "IsLevelVisible", self=stream)))
    level = value("LevelStreaming", "GetLoadedLevel", self=stream)
    level_path = value(syslib, "GetPathName", Object=level)
    # Same deck column as director.column('floor'). The 302x receipt alone
    # cannot distinguish the two higher difficulties.
    index = rr_math("Add_IntInt", A=get("RglBase3745"), B=str(_RR_FLOOR_COLUMN))
    floor = call("KismetArrayLibrary", "Array_Get", TargetArray=get("RglDeckRows3745"), Index=index), "Item"
    for qualified, band, room_id, path, name, original in _RR_FIXED_MIMICS:
        chosen, flow = branch(flow, rr_same_string(get("RglRoomId3745"), room_id))
        chosen = guard(chosen, rr_same_string(floor, qualified))
        chosen = guard(chosen, rr_same_string(get("RglBand3745"), band))
        chosen = guard(chosen, rr_same_string(rr_field("PathD"), path))
        chosen = guard(chosen, value("KismetStringLibrary", "StartsWith",
                                     SourceString=level_path, InPrefix=path + "_LevelInstance_"))
        full = value("KismetStringLibrary", "Concat_StrStr", A=level_path, B="." + name)
        soft = value(syslib, "Conv_SoftObjPathToSoftObjRef",
                     SoftObjectPath=value(syslib, "MakeSoftObjectPath", PathString=full))
        actor = value(syslib, "Conv_SoftObjectReferenceToObject", SoftObject=soft)
        chosen = guard(chosen, valid(actor))
        chosen = guard(chosen, equal(value(syslib, "GetOuterObject", Object=actor), level))
        chosen = guard(chosen, rr_same_string(value(syslib, "GetObjectName", Object=actor), name))
        chosen = guard(chosen, rr_same_string(value(syslib, "GetPathName", Object=actor), full))
        cls = value("GameplayStatics", "GetObjectClass", Object=actor)
        soft_cls = value(syslib, "Conv_ClassToSoftClassReference", Class=cls)
        cls_path = value(syslib, "Conv_SoftClassReferenceToString", SoftClassReference=soft_cls)
        chosen = guard(chosen, rr_same_string(cls_path,
            "/Game/DungeonCrawler/Core/Game/Spawner/BP_GameSpawner.BP_GameSpawner_C"))
        elite = original + "_Elite"
        target = "/Game/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/" + elite + "." + elite
        ref = value(syslib, "Conv_SoftObjPathToSoftObjRef",
                    SoftObjectPath=value(syslib, "MakeSoftObjectPath", PathString=target))
        load = call(syslib, "LoadAsset_Blocking", Asset=ref)
        data = load, "ReturnValue"
        chosen = guard(after(chosen, load), valid(data))
        chosen = guard(chosen, rr_same_string(value(syslib, "GetPathName", Object=data), target))
        bypass.append(after(chosen, call(syslib, "SetObjectPropertyByName",
                            Object=actor, PropertyName="SpawnerDataAsset", Value=data)))
    return join(flow, *bypass)


def rr_fail(flow, reason):
    return rr_run(flow, "RglRoomFail", Reason=reason)


def rr_math(operation, **args):
    return value("KismetMathLibrary", operation, **args)


def rr_same_string(a, b):
    return value("KismetStringLibrary", "EqualEqual_StrStr", A=a, B=b)


def rr_state(state):
    return rr_math("EqualEqual_IntInt", A=rr_field("State"), B=state)


def rr_step(flow, state, seconds):
    flow = rr_store(flow, "Deadline", rr_math("Add_DoubleDouble", A=now(), B=seconds))
    flow = rr_store(flow, "State", state)
    return rr_run(flow, "RglRoomPrintState")


def rr_time_left(flow, reason):
    flowed, expired = branch(flow, rr_math("Less_DoubleDouble", A=now(), B=rr_field("Deadline")))
    rr_fail(expired, reason)
    return flowed


def rr_in_scope(flow, actor, layers):
    """Match actual ULevel identity, with guards before reading optional streams."""
    flow, missing = branch(flow, valid(actor))
    found = []
    actor_level = value("Actor", "GetLevel", self=actor)
    for stream in layers:
        present, absent = branch(flow, valid(stream))
        level = value("LevelStreaming", "GetLoadedLevel", self=stream)
        present, empty = branch(present, valid(level))
        owned, other = branch(present, equal(actor_level, level))
        found.append(owned)
        flow = join(absent, empty, other)
    return join(*found), join(missing, flow)


def rr_base():
    return value("Pawn", "GetMovementBaseActor", Pawn=rr_field("Pawn"))


def rr_registered(stream):
    package = value("LevelStreaming", "GetWorldAssetPackageFName", self=stream)
    return equal(stream, value("GameplayStatics", "GetStreamingLevel", PackageName=package))


def rr_live_stream(flow, stream, reject=None):
    """Read validity from this world and the exact streaming object."""
    level = value("LevelStreaming", "GetLoadedLevel", self=stream)
    for condition in (
        valid(stream),
        rr_registered(stream),
        value("LevelStreaming", "ShouldBeLoaded", self=stream),
        value("LevelStreaming", "IsLevelLoaded", self=stream),
        value("LevelStreaming", "IsLevelVisible", self=stream),
        rr_math("Not_PreBool", A=value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=stream)),
        valid(level),
    ):
        flow, bad = branch(flow, condition)
        if reject is not None:
            reject.append(bad)
    return flow, level


def rr_plan(flow, adopted=False):
    flow, _ = branch(flow, get("PlanReady"))
    for key in _RR_PLAN_KEYS:
        plan_value = get("Plan" + key)
        _, flow = branch(flow, rr_same_string(plan_value, ""))
        if adopted:
            flow, _ = branch(flow, rr_same_string(plan_value, rr_field("Initial" + key)))
    return flow


def rr_bath_package_parts(flow, package):
    """Split an observed native package into the exact instance root and placement."""
    flow, _ = branch(flow, value("KismetStringLibrary", "StartsWith", SourceString=package, InPrefix=_RR_BATH_PREFIX))
    split = call(
        "KismetStringLibrary", "Split", SourceString=package, InStr="_Ruins_Bath_", SearchDir="FromEnd",
    )
    flow, _ = branch(flow, (split, "ReturnValue"))
    root, placement = (split, "LeftS"), (split, "RightS")
    serial = value("KismetStringLibrary", "RightChop", SourceString=root, Count=str(len(_RR_BATH_PREFIX)))
    number = value("KismetStringLibrary", "Conv_StringToInt", InString=serial)
    flow, _ = branch(flow, rr_math("Greater_IntInt", A=number, B="0"))
    flow, _ = branch(flow, rr_same_string(serial, value("KismetStringLibrary", "Conv_IntToString", InInt=number)))
    return flow, root, placement


def rr_bath_package_name(root, layer):
    text = value("KismetStringLibrary", "Concat_StrStr", A=root, B="_Ruins_Bath_" + layer + "_2_2_0")
    return value("KismetStringLibrary", "Conv_StringToName", InString=text)


def rr_world_asset(stream):
    return value("LevelStreaming", "GetWorldAssetPackageFName", self=stream)


def rr_local_pawn(flow, pawn, controller, player_state):
    pawn_state = g.add_get_member_variable_node("PlayerState", "/Script/Engine.Pawn")
    wire(pawn_state, "self", pawn)
    rejected = []
    for guard in (
        valid(pawn),
        valid(controller),
        valid(player_state),
        value("Controller", "IsLocalController", self=controller),
        equal(controller, value("GameplayStatics", "GetPlayerController", PlayerIndex="0")),
        equal(pawn, value("Controller", "K2_GetPawn", self=controller)),
        equal(player_state, (pawn_state, "PlayerState")),
    ):
        flow, bad = branch(flow, guard)
        rejected.append(bad)
    return flow, join(*rejected)


def rr_probe(flow, location):
    trace = call(
        "KismetSystemLibrary", "LineTraceSingle",
        Start=rr_math("Add_VectorVector", A=location, B="(X=0,Y=0,Z=40)"),
        End=rr_math("Add_VectorVector", A=location, B="(X=0,Y=0,Z=-250)"),
        TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None",
        bIgnoreSelf="true", ActorsToIgnore=rr_field("TraceIgnore"),
    )
    hit, missed = branch(after(flow, trace), (trace, "ReturnValue"))
    result = call("GameplayStatics", "BreakHitResult", Hit=(trace, "OutHit"))
    return hit, missed, (result, "HitActor"), (result, "ImpactPoint")


def rr_transform():
    return rr_math("MakeTransform", Location=rr_field("Origin"), Rotation=rr_field("Rotation"))


def rr_is_start(marker):
    marker_class = value("GameplayStatics", "GetObjectClass", Object=marker)
    marker_soft = value("KismetSystemLibrary", "Conv_ClassToSoftClassReference", Class=marker_class)
    marker_path = value("KismetSystemLibrary", "Conv_SoftClassReferenceToString", SoftClassReference=marker_soft)
    marker_parts = value("KismetStringLibrary", "ParseIntoArray", SourceString=marker_path, Delimiter=".")
    marker_short = call("KismetArrayLibrary", "Array_Get", TargetArray=marker_parts,
                        Index=value("KismetArrayLibrary", "Array_LastIndex", TargetArray=marker_parts)), "Item"
    return rr_same_string(marker_short, "DCPlayerStart")


def rr_early_room(flow, preparing=False):
    """Constrain the extra lookup to known single starts with no exported pose."""
    matches = []
    for path_d, (path_a, path_s, layer, short) in _RR_EARLY_STARTS.items():
        here, flow = branch(flow, rr_same_string(rr_field("PathD"), path_d))
        here, _ = branch(here, rr_same_string(rr_field("PathA"), path_a))
        here, _ = branch(here, rr_same_string(rr_field("PathS"), path_s))
        here, _ = branch(here, value("KismetArrayLibrary", "Array_Contains",
            TargetArray=rr_field("SpawnNames" + layer), ItemToFind=short))
        for key, item in (("EarlyLayer", layer), ("EarlyName", short),
                          ("EarlyPath", path_d if layer == "D" else path_a)):
            if preparing:
                here = rr_store(here, key, item)
            else:
                here, _ = branch(here, rr_same_string(rr_field(key), item))
        matches.append(here)
    return join(*matches)


def rr_local_bounds(point):
    axes = call("KismetMathLibrary", "BreakVector", InVec=point)
    checks = [rr_math("InRange_FloatFloat", Value=(axes, axis), Min=low, Max=high,
                      InclusiveMin="false", InclusiveMax="false")
              for axis, low, high in (("X", "-1500", "1500"), ("Y", "-1500", "1500"),
                                      ("Z", "-2400", "4800"))]
    return rr_math("BooleanAND", A=checks[0], B=rr_math("BooleanAND", A=checks[1], B=checks[2]))


def rr_stop(flow):
    pawn = rr_field("Pawn")
    component = value("Pawn", "GetMovementComponent", self=pawn)
    moving, absent = branch(flow, valid(component))
    stopped = after(moving, call("MovementComponent", "StopMovementImmediately", self=component))
    return join(stopped, absent)


def rr_teleport(flow, destination, facing):
    jump = call("Actor", "K2_TeleportTo", self=rr_field("Pawn"),
                DestLocation=destination, DestRotation=facing)
    moved, blocked = branch(after(rr_stop(flow), jump), (jump, "ReturnValue"))
    turned = after(moved, call(
        "Controller", "SetControlRotation", self=rr_field("Controller"), NewRotation=facing,
    ))
    return turned, blocked


def rr_hold_arrived(flow):
    retry, retire = branch(flow, rr_field("RetrySpawn"))
    rr_run(retire, "RglRoomRetire")
    rr_step(rr_store(retry, "RetrySpawn", "false"), _RR_LOADING, "5")


g = rr_graph("RglCaptureInitialRoom")
source, _ = branch(entry(), value("Actor", "HasAuthority"))
source, _ = branch(source, rr_state(_RR_IDLE))
_, source = branch(source, rr_field("AdoptedInitial"))
source, _ = branch(source, rr_same_string(rr_field("CaptureFailure"), ""))
source = rr_plan(source)
pawn = rr_arg("Pawn")
source, _ = branch(source, valid(pawn))
source, _ = branch(source, equal(pawn, value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")))
controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
source, _ = branch(source, valid(controller))
source, _ = branch(source, value("Controller", "IsLocalController", self=controller))
source, _ = branch(source, equal(pawn, value("Controller", "K2_GetPawn", self=controller)))
known, first = branch(source, rr_math("Greater_DoubleDouble", A=rr_field("CaptureDeadline"), B="0"))
first = rr_store(first, "CaptureDeadline", rr_math("Add_DoubleDouble", A=now(), B="15"))
source, expired = branch(join(first, known), rr_math("Less_DoubleDouble", A=now(), B=rr_field("CaptureDeadline")))
rr_store(expired, "CaptureFailure", rr_field("CaptureObservation"))
source, _ = branch(source, rr_math("GreaterEqual_DoubleDouble", A=now(), B=rr_field("NextCapture")))
source = rr_store(source, "NextCapture", rr_math("Add_DoubleDouble", A=now(), B="0.25"))
source = rr_store(source, "CaptureRoot", "")
source = rr_store(source, "CaptureAmbiguous", "false")
source = rr_store(source, "CapturePrimary", "false")
source = rr_store(source, "CapturePlayerStart", "false")
source = rr_store(source, "CaptureObservation", "bath-marker-not-found")

# The local pawn must still be in the native center slot. A remote marker
# must not let the same manager claim an earlier or unrelated visible room.
location = value("Actor", "K2_GetActorLocation", self=pawn)
axes = call("KismetMathLibrary", "BreakVector", InVec=location)
for axis in ("X", "Y"):
    source, outside = branch(source, rr_math(
        "InRange_FloatFloat", Value=(axes, axis), Min="-1600", Max="1600",
        InclusiveMin="true", InclusiveMax="true",
    ))
    rr_store(outside, "CaptureObservation", "bath-pawn-outside-center")
base = value("Pawn", "GetMovementBaseActor", Pawn=pawn)
has_base, no_base = branch(source, valid(base))
primary = rr_run(has_base, "RglRoomRecordBathRoot", Candidate=base, LayerHint="")
other_base, primary = branch(primary, rr_same_string(rr_field("CaptureRoot"), ""))
primary = rr_store(primary, "CapturePrimary", "true")
base_level = value("Actor", "GetLevel", self=base)
other_base, no_level = branch(other_base, valid(base_level))
persistent, other_base = branch(other_base, equal(base_level, value("Actor", "GetLevel", self=controller)))
environment, other_base = branch(other_base, rr_same_string(
    value("KismetSystemLibrary", "GetPathName", Object=base_level), _RR_ENVIRONMENT_LEVEL,
))
rr_store(other_base, "CaptureObservation", "bath-pawn-floor-not-current")
source = join(no_base, no_level, persistent, environment, primary)

# Also scan after a valid primary observation so two live native instance
# roots never become a first-match selection.
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
actors = foreach(after(source, scan), (scan, "OutActors"))
actor = actors, "Array Element"
landmark, _ = branch((actors, "LoopBody"), valid(actor))
object_name = value("KismetSystemLibrary", "GetObjectName", Object=actor)
object_class = value("GameplayStatics", "GetObjectClass", Object=actor)
class_name = value("KismetSystemLibrary", "GetClassDisplayName", Class=object_class)
for layer, name, cls in _RR_BATH_LANDMARKS:
    exact, landmark = branch(landmark, rr_same_string(object_name, name))
    class_matches = rr_same_string(class_name, cls)
    if cls.endswith("_C"):
        class_matches = rr_math("BooleanOR", A=class_matches, B=rr_same_string(class_name, cls[:-2]))
    exact, _ = branch(exact, class_matches)
    rr_run(exact, "RglRoomRecordBathRoot", Candidate=actor, LayerHint=layer)
ambiguous, source = branch((actors, "Completed"), rr_field("CaptureAmbiguous"))
rr_store(ambiguous, "CaptureObservation", "bath-instance-ambiguous")
_, source = branch(source, rr_same_string(rr_field("CaptureRoot"), ""))
source, no_start = branch(source, rr_math(
    "BooleanOR", A=rr_field("CapturePrimary"), B=rr_field("CapturePlayerStart"),
))
rr_store(no_start, "CaptureObservation", "bath-player-start-unconfirmed")
initial_streams = {}
for layer in _RR_REQUIRED_LAYERS:
    package_name = rr_bath_package_name(rr_field("CaptureRoot"), layer)
    stream = value("GameplayStatics", "GetStreamingLevel", PackageName=package_name)
    source, missing = branch(source, valid(stream))
    rr_store(missing, "CaptureObservation", "bath-stream-missing." + layer.lower())
    source, wrong = branch(source, rr_math("EqualEqual_NameName", A=rr_world_asset(stream), B=package_name))
    rr_store(wrong, "CaptureObservation", "bath-stream-identity." + layer.lower())
    not_ready = []
    source, _ = rr_live_stream(source, stream, reject=not_ready)
    rr_store(join(*not_ready), "CaptureObservation", "bath-stream-not-ready." + layer.lower())
    initial_streams["Stream" + layer] = stream
source = rr_run(source, "RglAdoptInitialRoom", **initial_streams)
_, rejected = branch(source, rr_field("AdoptedInitial"))
rr_store(rejected, "CaptureObservation", "bath-adoption-rejected")


g = rr_graph("RglRoomRecordBathRoot")
actor = rr_arg("Candidate")
source, _ = branch(entry(), valid(actor))
level = value("Actor", "GetLevel", self=actor)
source, _ = branch(source, valid(level))
path = value("KismetSystemLibrary", "GetPathName", Object=level)
package = call("KismetStringLibrary", "Split", SourceString=path, InStr=".")
source, _ = branch(source, (package, "ReturnValue"))
source, root, placement = rr_bath_package_parts(source, (package, "LeftS"))
observed = []
for layer in _RR_REQUIRED_LAYERS:
    here, source = branch(source, rr_same_string(placement, layer + "_2_2_0"))
    unknown_hint = rr_same_string(rr_arg("LayerHint"), "")
    exact_hint = rr_same_string(rr_arg("LayerHint"), layer)
    here, _ = branch(here, rr_math("BooleanOR", A=unknown_hint, B=exact_hint))
    package_name = rr_bath_package_name(root, layer)
    stream = value("GameplayStatics", "GetStreamingLevel", PackageName=package_name)
    here, _ = branch(here, valid(stream))
    here, _ = branch(here, rr_math("EqualEqual_NameName", A=rr_world_asset(stream), B=package_name))
    here, loaded = rr_live_stream(here, stream)
    here, _ = branch(here, equal(level, loaded))
    observed.append(here)
first, known = branch(join(*observed), rr_same_string(rr_field("CaptureRoot"), ""))
first = rr_store(first, "CaptureRoot", root)
same_root, other = branch(known, rr_same_string(rr_field("CaptureRoot"), root))
rr_store(other, "CaptureAmbiguous", "true")
player_start, _ = branch(join(first, same_root), rr_same_string(rr_arg("LayerHint"), "D"))
rr_store(player_start, "CapturePlayerStart", "true")


g = rr_graph("RglAdoptInitialRoom")
source, _ = branch(entry(), value("Actor", "HasAuthority"))
source, _ = branch(source, rr_state(_RR_IDLE))
source, _ = branch(source, rr_same_string(rr_field("Token"), ""))
_, source = branch(source, rr_field("AdoptedInitial"))
_, source = branch(source, rr_field("CaptureAmbiguous"))
source = rr_plan(source)
stream_a = rr_arg("StreamA")
source, _ = branch(source, valid(stream_a))
package_a = value("KismetStringLibrary", "Conv_NameToString", InName=rr_world_asset(stream_a))
source, root, placement = rr_bath_package_parts(source, package_a)
source, _ = branch(source, rr_same_string(placement, "A_2_2_0"))
unchecked, observed = branch(source, rr_same_string(rr_field("CaptureRoot"), ""))
observed, _ = branch(observed, rr_same_string(root, rr_field("CaptureRoot")))
source = join(unchecked, observed)
levels = {}
for layer in _RR_REQUIRED_LAYERS:
    stream = rr_arg("Stream" + layer)
    source, level = rr_live_stream(source, stream)
    source, _ = branch(source, rr_math("EqualEqual_NameName", A=rr_world_asset(stream), B=rr_bath_package_name(root, layer)))
    levels[layer] = level
for first, second in (("A", "D"), ("A", "S"), ("D", "S")):
    _, source = branch(source, equal(rr_arg("Stream" + first), rr_arg("Stream" + second)))
    _, source = branch(source, equal(levels[first], levels[second]))
for layer in _RR_REQUIRED_LAYERS:
    source = rr_store(source, "Initial" + layer, rr_arg("Stream" + layer))
for key in _RR_PLAN_KEYS:
    source = rr_store(source, "Initial" + key, get("Plan" + key))
rr_store(source, "AdoptedInitial", "true")


g = rr_graph("RglRequestRoom")
source, _ = branch(entry(), value("Actor", "HasAuthority"))
source, _ = branch(source, rr_math("BooleanOR", A=rr_state(_RR_IDLE), B=rr_state(_RR_READY)))
source, _ = branch(source, rr_field("AdoptedInitial"))
source = rr_plan(source, adopted=True)
_, source = branch(source, rr_same_string(rr_arg("Token"), ""))
_, source = branch(source, rr_same_string(rr_arg("Token"), rr_field("Token")))
source, _ = rr_local_pawn(source, rr_arg("Pawn"), rr_arg("Controller"), rr_arg("PlayerState"))
source, _ = branch(source, valid(rr_arg("HoldFloor")))
_, source = rr_in_scope(source, rr_arg("HoldFloor"), tuple(rr_field(layer) for layer in _RR_ALL_STREAMS))
for layer in ("A", "D", "S"):
    _, source = branch(source, rr_same_string(rr_arg("Path" + layer), ""))
for name in _rr_parameters:
    source = rr_store(source, name, rr_arg(name))
source = rr_store(source, "Failure", "")
source = rr_store(source, "Closing", "false")
source = rr_store(source, "Ready", "false")
source = rr_store(source, "StillLive", "false")
source = rr_store(source, "MoveLocked", "true")
source = after(source, call(
    "Controller", "SetIgnoreMoveInput", self=rr_field("Controller"), bNewMoveInput="true",
))
source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=rr_field("TraceIgnore")))
source = after(source, call(
    "KismetArrayLibrary", "Array_Add", TargetArray=rr_field("TraceIgnore"), NewItem=rr_field("Pawn"),
))
rr_step(source, _RR_MOVE_TO_HOLD, "5")


g = rr_graph("RglCloseRoom")
source, _ = branch(entry(), value("Actor", "HasAuthority"))
source, _ = branch(source, rr_same_string(rr_arg("Token"), rr_field("Token")))
_, source = branch(source, rr_state(_RR_IDLE))
_, source = branch(source, rr_field("Closing"))
source = rr_store(source, "Failure", "")
source = rr_store(source, "Closing", "true")
source = rr_store(source, "RetrySpawn", "false")
source = rr_store(source, "Ready", "false")
source = rr_store(source, "StillLive", "false")
draining, moving = branch(source, rr_state(_RR_DRAIN))
rr_run(draining, "RglRoomPrintState")
moving, _ = rr_local_pawn(moving, rr_field("Pawn"), rr_field("Controller"), rr_field("PlayerState"))
locked, lock = branch(moving, rr_field("MoveLocked"))
lock = after(lock, call(
    "Controller", "SetIgnoreMoveInput", self=rr_field("Controller"), bNewMoveInput="true",
))
lock = rr_store(lock, "MoveLocked", "true")
rr_step(join(locked, lock), _RR_MOVE_TO_HOLD, "5")


g = rr_graph("RglReleaseRoomMovement")
source, _ = branch(entry(), rr_field("MoveLocked"))
source = rr_store(source, "MoveLocked", "false")
source, _ = branch(source, valid(rr_field("Controller")))
after(source, call("Controller", "SetIgnoreMoveInput", self=rr_field("Controller"), bNewMoveInput="false"))


g = rr_graph("RglRoomFail")
source = rr_store(entry(), "Ready", "false")
source = rr_store(source, "StillLive", "false")
source = rr_store(source, "RetrySpawn", "false")
reason = rr_arg("Reason")
source = rr_store(source, "Failure", value(
    "KismetStringLibrary", "Concat_StrStr", A=rr_field("Failure"), B=reason,
))
loading, other = branch(source, rr_math("BooleanOR", A=rr_state(_RR_LOADING), B=rr_state(_RR_LANDING)))
# Reach holding ground before cleaning up a partially loaded or landed room.
recover = rr_store(loading, "Closing", "true")
rr_step(recover, _RR_MOVE_TO_HOLD, "5")
failed = rr_store(other, "State", _RR_FAILED)
failed = rr_run(failed, "RglReleaseRoomMovement")
rr_run(failed, "RglRoomPrintState")


g = rr_graph("RglTickRoom")
source, _ = branch(entry(), value("Actor", "HasAuthority"))
_, source = branch(source, rr_state(_RR_IDLE))
_, source = branch(source, rr_state(_RR_FAILED))
source, replaced = rr_local_pawn(source, rr_field("Pawn"), rr_field("Controller"), rr_field("PlayerState"))
# A different pawn never inherits the transition. The main mode can end or travel.
replaced = rr_store(replaced, "State", _RR_FAILED)
rr_fail(replaced, "player-identity-changed;")
for state, procedure in (
    (_RR_MOVE_TO_HOLD, "RglRoomMoveToHold"),
    (_RR_WAIT_ON_HOLD, "RglRoomWaitOnHold"),
    (_RR_DRAIN, "RglRoomDrain"),
    (_RR_LOADING, "RglRoomWaitForLayers"),
    (_RR_LANDING, "RglRoomWaitForLanding"),
):
    selected, source = branch(source, rr_state(state))
    rr_run(selected, procedure)


g = rr_graph("RglRoomMoveToHold")
source = rr_time_left(entry(), "holding-timeout;")
source, missing = branch(source, valid(rr_field("HoldFloor")))
rr_fail(missing, "holding-floor-lost;")
on_hold, away = branch(source, equal(rr_base(), rr_field("HoldFloor")))
# Only skip relocation if still at the authored safe pose, not anywhere on
# the same statically placed floor actor.
distance = rr_math("Vector_Distance", V1=rr_field("HoldLocation"), V2=value(
    "Actor", "K2_GetActorLocation", self=rr_field("Pawn"),
))
at_pose, elsewhere = branch(on_hold, rr_math("Less_DoubleDouble", A=distance, B="25"))
rr_hold_arrived(rr_stop(at_pose))
surface, _, hit, _ = rr_probe(join(away, elsewhere), rr_field("HoldLocation"))
surface, _ = branch(surface, equal(hit, rr_field("HoldFloor")))
moved, _ = rr_teleport(surface, rr_field("HoldLocation"), rr_field("HoldRotation"))
rr_step(moved, _RR_WAIT_ON_HOLD, "5")


g = rr_graph("RglRoomWaitOnHold")
source = rr_time_left(entry(), "holding-landing-unconfirmed;")
source, missing = branch(source, valid(rr_field("HoldFloor")))
rr_fail(missing, "holding-floor-lost;")
landed, _ = branch(source, equal(rr_base(), rr_field("HoldFloor")))
rr_hold_arrived(landed)


g = rr_graph("RglRoomRetireStream")
stream = rr_arg("Stream")
source, _ = branch(entry(), valid(stream))
source, _ = branch(source, rr_registered(stream))
source = after(source, call(
    "LevelStreaming", "SetIsRequestingUnloadAndRemoval",
    self=stream, bInIsRequestingUnloadAndRemoval="true",
))
# UE's FailedToLoad state needs the same retirement recovery as 3745.
_, dormant = branch(source, value("LevelStreaming", "ShouldBeLoaded", self=stream))
_, dormant = branch(dormant, value("LevelStreaming", "IsLevelLoaded", self=stream))
after(dormant, call("LevelStreaming", "SetLevelLODIndex", self=stream, LODIndex="0"))


g = rr_graph("RglRoomRetire")
source = rr_run(entry(), "EndRGLCombat", RemovePersistent="true")
source = rr_run(source, "RglRetireRoomSafety")
source = reset_ref(source, "RglRoomEarlyActor")
source = reset_ref(source, "RglRoomEarlyLevel")
for layer in _RR_REQUIRED_LAYERS:
    source = reset_ref(source, "RglRoomReadyLevel" + layer)
for layer in _RR_ALL_STREAMS:
    source = rr_run(source, "RglRoomRetireStream", Stream=rr_field(layer))
rr_step(source, _RR_DRAIN, "30")


g = rr_graph("RglRoomDrain")
source = rr_time_left(entry(), "unload-timeout;")
for layer in _RR_ALL_STREAMS:
    stream = rr_field(layer)
    present, absent = branch(source, valid(stream))
    _, removed = branch(present, rr_registered(stream))
    _, removed = branch(removed, value("LevelStreaming", "IsLevelLoaded", self=stream))
    _, removed = branch(removed, value("LevelStreaming", "IsLevelVisible", self=stream))
    source = reset_ref(join(absent, removed), "RglRoom" + layer)
closing, loading = branch(source, rr_field("Closing"))
rr_run(loading, "RglRoomLoad")
closing = rr_run(closing, "RglReleaseRoomMovement")
clean, failed = branch(closing, rr_same_string(rr_field("Failure"), ""))
clean = rr_store(clean, "Closing", "false")
rr_run(rr_store(clean, "State", _RR_IDLE), "RglRoomPrintState")
rr_run(rr_store(failed, "State", _RR_FAILED), "RglRoomPrintState")


g = rr_graph("RglRoomPrepareEarlyStart")
source = reset_ref(entry(), "RglRoomEarlyActor")
source = reset_ref(source, "RglRoomEarlyLevel")
source = rr_store(source, "UsedEarlyStart", "false")
source = rr_store(source, "WaitingA", "false")
for key in ("EarlyName", "EarlyLayer", "EarlyPath", "EarlyToken", "EarlySpace"):
    source = rr_store(source, key, "")
_, source = branch(source, rr_field("HasSpawnPose"))
_, source = branch(source, rr_same_string(rr_field("Token"), ""))
rr_early_room(source, preparing=True)


g = rr_graph("RglRoomLoad")
source = rr_run(entry(), "RglRoomPrepareEarlyStart")
source = rr_store(source, "WaitingD", "false")
source = rr_store(source, "RejectedFloorPose", "false")
source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=rr_field("RejectedStarts")))
source = rr_store(source, "NextProbe", "0")
source = rr_store(source, "StartBackupAt", "0")
source = rr_store(source, "SawLiveStart", "false")
source = rr_store(source, "UsedStartBackup", "false")
source = rr_step(source, _RR_LOADING, "30")
# UE services streaming on later ticks. Request D and attach the encounter
# observer within this function before any requested package can appear.
for layer in ("D", "A", "S", "Nav"):
    if layer == "Nav":
        skip, source = branch(source, rr_same_string(rr_field("PathNav"), ""))
    load = call(
        "LevelStreamingDynamic", "LoadLevelInstance", LevelName=rr_field("Path" + layer),
        Location=rr_field("Origin"), Rotation=rr_field("Rotation"),
    )
    source = rr_store(after(source, load), layer, (load, "ReturnValue"))
    source, refused = branch(source, (load, "bOutSuccess"))
    source, missing = branch(source, valid(rr_field(layer)))
    rr_fail(join(refused, missing), "stream-" + layer + "-request-failed;")
    if layer == "D":
        source = rr_run(
            source, "BeginRGLCombat", Token=rr_field("Token"), Origin=rr_field("Origin"),
            Stream=rr_field("D"), RoomPath=rr_field("PathD"), BossStage=rr_field("BossStage"),
        )
        # D can finish loading before the room's ground and static setup.
        # Defer its BeginPlay while keeping the observer's pre-spawn baseline.
        source = after(source, call(
            "LevelStreaming", "SetShouldBeVisible", self=rr_field("D"), bInShouldBeVisible="false",
        ))
        source = rr_store(source, "WaitingD", "true")
    if layer == "A":
        boss_stage, ordinary_stage = branch(source, rr_field("BossStage"))
        secret, unlinked = branch(ordinary_stage, rgl_secret_layer(rr_field("PathA")))
        early, ordinary = branch(join(boss_stage, unlinked), rr_same_string(rr_field("EarlyLayer"), "A"))
        observe = join(secret, early)
        hidden = after(observe, call("LevelStreaming", "SetShouldBeVisible",
            self=rr_field("A"), bInShouldBeVisible="false"))
        source = join(ordinary, rr_store(hidden, "WaitingA", "true"))
    if layer == "Nav":
        source = join(skip, source)
rr_run(source, "RglRoomPrintState")


g = rr_graph("RglRoomWaitForLayers")
source, expired = branch(entry(), rr_math("Less_DoubleDouble", A=now(), B=rr_field("Deadline")))
crypt_ground = get("RglCombatCryptGround")
crypt_wait, expired = branch(expired, rr_math("BooleanAND", A=rr_field("WaitingD"),
    B=rr_same_string(rr_field("PathD"), _RGL_CRYPT_BOSS_D)))
not_started, attempted = branch(crypt_wait, rr_same_string(crypt_ground, ""))
confirmed, unsafe_center = branch(attempted, rr_same_string(crypt_ground, "confirmed"))
rr_fail(unsafe_center, value("KismetStringLibrary", "Concat_StrStr", A="crypt-center-ground-unconfirmed:",
    B=value("KismetStringLibrary", "Concat_StrStr", A=crypt_ground, B=";")))
expired = join(expired, not_started, confirmed)
rejected, unexplored = branch(expired, rr_math("BooleanOR", A=rr_field("RejectedFloorPose"), B=rr_math(
    "Greater_IntInt", A=value("KismetArrayLibrary", "Array_Length", TargetArray=rr_field("RejectedStarts")), B="0",
)))
rr_fail(rejected, "landing-unconfirmed;")
rr_fail(unexplored, "stream-or-spawn-timeout;")
for layer in ("A", "S", "D", "Nav"):
    if layer == "Nav":
        skip, source = branch(source, rr_same_string(rr_field("PathNav"), ""))
    stream = rr_field(layer)
    source, missing = branch(source, valid(stream))
    rr_fail(missing, "stream-" + layer + "-lost;")
    source, removed = branch(source, rr_registered(stream))
    rr_fail(removed, "stream-" + layer + "-removed;")
    source, _ = branch(source, value("LevelStreaming", "IsLevelLoaded", self=stream))
    source, _ = branch(source, valid(value("LevelStreaming", "GetLoadedLevel", self=stream)))
    if layer == "A":
        waiting, source = branch(source, rr_field("WaitingA"))
        waiting = rr_run(waiting, "RglRoomCaptureEarlyStart", Stream=stream, Layer=layer)
        waiting = reset_ref(waiting, "RglRoomEarlyActor")
        waiting = rr_run(waiting, "RglRestoreNativeRoomLinks", Stream=stream, Layer=layer)
        shown = after(waiting, call("LevelStreaming", "SetShouldBeVisible",
            self=stream, bInShouldBeVisible="true"))
        source = join(source, rr_store(shown, "WaitingA", "false"))
    if layer == "D":
        waiting, source = branch(source, rr_field("WaitingD"))
        waiting = rr_run(waiting, "RglRoomCaptureEarlyStart", Stream=stream, Layer=layer)
        waiting = reset_ref(waiting, "RglRoomEarlyActor")
        prepare, show = branch(waiting, rr_math(
            "BooleanAND", A=rr_field("BossStage"), B=rr_same_string(rr_field("PathD"), _RGL_CRYPT_BOSS_D),
        ))
        prepare = rr_run(prepare, "PrepareRglCryptBoss")
        failed, prepare = branch(prepare, get("RglCombatCryptFailed"))
        rr_fail(failed, "crypt-encounter-prepare-failed;")
        prepare, _ = branch(prepare, get("RglCombatCryptPrepared"))
        show = rr_run(join(show, prepare), "FilterInfernoGroups3745", Stream=stream, Path=rr_field("PathD"))
        show = rr_run(show, "RglRestoreNativeRoomLinks", Stream=stream, Layer=layer)
        show = rr_fixed_mimic(show, stream)
        shown = after(show, call(
            "LevelStreaming", "SetShouldBeVisible", self=stream, bInShouldBeVisible="true",
        ))
        source = join(source, rr_store(shown, "WaitingD", "false"))
    source, _ = branch(source, value("LevelStreaming", "IsLevelVisible", self=stream))
    if layer == "Nav":
        source = join(skip, source)
source, _ = branch(source, rr_math("GreaterEqual_DoubleDouble", A=now(), B=rr_field("NextProbe")))
first_look, again = branch(source, rr_math("Less_DoubleDouble", A=rr_field("NextProbe"), B="0.001"))
first_look = rr_store(first_look, "StartBackupAt", rr_math("Add_DoubleDouble", A=now(), B="1.50"))
for layer in ("A", "D"):
    first_look = rr_run(first_look, "RglCheckNativeRoomLinks", Stream=rr_field(layer), Layer=layer)
source = join(first_look, again)
source = rr_store(source, "NextProbe", rr_math("Add_DoubleDouble", A=now(), B="0.25"))
source = rr_run(source, "RglPrepareRoomSafety")
source, unsafe = branch(source, get("RglSafetyReady"))
rr_fail(unsafe, "room-boundary-not-ready;")
rr_run(source, "RglRoomFindSpawn")


g = rr_graph("RglRoomCaptureEarlyStart")
# Soft resolution only. Never load a second map, force registration or retain
# an Actor while the level is being made visible. A miss uses the live path.
stream = rr_arg("Stream")
source, _ = branch(entry(), rr_state(_RR_LOADING))
source, _ = branch(source, rr_same_string(rr_arg("Layer"), rr_field("EarlyLayer")))
_, source = branch(source, rr_same_string(rr_field("EarlyName"), ""))
_, source = branch(source, valid(rr_field("EarlyLevel")))
source, _ = branch(source, valid(stream))
current = []
for layer in ("A", "D"):
    here, source = branch(source, rr_same_string(rr_arg("Layer"), layer))
    here, _ = branch(here, rr_field("Waiting" + layer))
    here, _ = branch(here, equal(stream, rr_field(layer)))
    here, _ = branch(here, rr_same_string(rr_field("Path" + layer), rr_field("EarlyPath")))
    current.append(here)
source, _ = branch(join(*current), rr_registered(stream))
source, _ = branch(source, value("LevelStreaming", "ShouldBeLoaded", self=stream))
source, _ = branch(source, value("LevelStreaming", "IsLevelLoaded", self=stream))
_, source = branch(source, value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=stream))
_, source = branch(source, value("LevelStreaming", "IsLevelVisible", self=stream))
level = value("LevelStreaming", "GetLoadedLevel", self=stream)
source, _ = branch(source, valid(level))
level_path = value("KismetSystemLibrary", "GetPathName", Object=level)
prefix = value("KismetStringLibrary", "Concat_StrStr", A=rr_field("EarlyPath"), B="_LevelInstance_")
source, _ = branch(source, value("KismetStringLibrary", "StartsWith", SourceString=level_path, InPrefix=prefix))
full_path = value("KismetStringLibrary", "Concat_StrStr", A=level_path,
    B=value("KismetStringLibrary", "Concat_StrStr", A=".", B=rr_field("EarlyName")))
soft_path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=full_path)
soft = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft_path)
obj = value("KismetSystemLibrary", "Conv_SoftObjectReferenceToObject", SoftObject=soft)
source, _ = branch(source, valid(obj))
source, _ = branch(source, equal(value("KismetSystemLibrary", "GetOuterObject", Object=obj), level))
source, _ = branch(source, rr_same_string(value("KismetSystemLibrary", "GetObjectName", Object=obj),
                                         rr_field("EarlyName")))
source, _ = branch(source, rr_same_string(value("KismetSystemLibrary", "GetPathName", Object=obj), full_path))
source, _ = branch(source, rr_is_start(obj))
source = after(source, call("KismetSystemLibrary", "SetObjectPropertyByName",
    Object=current_manager(), PropertyName="RglRoomEarlyActor", Value=obj))
marker = rr_field("EarlyActor")
source, _ = branch(source, valid(marker))
source, _ = branch(source, equal(marker, obj))
source, _ = branch(source, equal(value("Actor", "GetLevel", self=marker), level))
root = value("Actor", "K2_GetRootComponent", self=marker)
source, _ = branch(source, valid(root))
_, source = branch(source, valid(value("SceneComponent", "GetAttachParent", self=root)))
# Before AddToWorld, GetActorLocation can still read an uninitialized
# component-to-world. For an unattached root its authored transform is
# unambiguous at our separated origins. Some editor worlds already offset it.
pose = call("KismetMathLibrary", "BreakTransform",
            InTransform=value("SceneComponent", "GetRelativeTransform", self=root))
point, facing = (pose, "Location"), (pose, "Rotation")
_, source = branch(source, rr_math("Vector_IsNearlyZero", A=point, Tolerance="0.01"))
local, world = branch(source, rr_local_bounds(point))
world_in_room = rr_local_bounds(rr_math("InverseTransformLocation", T=rr_transform(), Location=point))
_, local = branch(local, world_in_room)
world, _ = branch(world, world_in_room)
local = rr_store(local, "EarlyLocation", rr_math("TransformLocation", T=rr_transform(), Location=point))
local = rr_store(local, "EarlyRotation", rr_math("TransformRotation", T=rr_transform(), Rotation=facing))
local = rr_store(local, "EarlySpace", "local")
world = rr_store(world, "EarlyLocation", point)
world = rr_store(world, "EarlyRotation", facing)
world = rr_store(world, "EarlySpace", "world")
source = rr_store(join(local, world), "EarlyPackage", rr_world_asset(stream))
source = rr_store(source, "EarlyToken", rr_field("Token"))
rr_store(source, "EarlyLevel", level)


g = rr_graph("RglRoomTryEarlyStart")
source, _ = branch(entry(), rr_state(_RR_LOADING))
_, source = branch(source, rr_field("SawLiveStart"))
_, source = branch(source, rr_field("HasSpawnPose"))
source, _ = branch(source, get("RglSafetyReady"))
source, _ = branch(source, rr_math("Greater_DoubleDouble", A=rr_field("NextProbe"), B="0.0"))
source, _ = branch(source, rr_math("GreaterEqual_DoubleDouble", A=now(), B=rr_field("StartBackupAt")))
source, _ = branch(source, valid(rr_field("EarlyLevel")))
_, source = branch(source, rr_same_string(rr_field("Token"), ""))
source, _ = branch(source, rr_same_string(rr_field("EarlyToken"), rr_field("Token")))
source, _ = branch(source, rr_math("BooleanOR",
    A=rr_same_string(rr_field("EarlySpace"), "local"), B=rr_same_string(rr_field("EarlySpace"), "world")))
source = rr_early_room(source)
for layer in _RR_REQUIRED_LAYERS:
    stream = rr_field(layer)
    source, level = rr_live_stream(source, stream)
    if layer != "S":
        check, ordinary = branch(source, rr_same_string(rr_field("EarlyLayer"), layer))
        check, _ = branch(check, equal(level, rr_field("EarlyLevel")))
        check, _ = branch(check, rr_math("EqualEqual_NameName",
            A=rr_world_asset(stream), B=rr_field("EarlyPackage")))
        source = join(check, ordinary)
source, _ = branch(source, rr_local_bounds(rr_math("InverseTransformLocation",
    T=rr_transform(), Location=rr_field("EarlyLocation"))))
source = rr_run(source, "RglRoomTrySpawn", Location=rr_field("EarlyLocation"),
                Rotation=rr_field("EarlyRotation"), GroundPoint="false")
landed, _ = branch(source, rr_state(_RR_LANDING))
landed = rr_store(landed, "UsedStartBackup", "false")
rr_store(landed, "UsedEarlyStart", "true")


g = rr_graph("RglRoomFindSpawn")
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(loop, "Array", (scan, "OutActors"))
after(after(entry(), scan), loop, "Exec")
marker = loop, "Array Element"
live, _ = branch((loop, "LoopBody"), valid(marker))
live, _ = branch(live, rr_is_start(marker))
matched = []
for layer in ("A", "D", "S"):
    name = value("KismetSystemLibrary", "GetObjectName", Object=marker)
    listed, live = branch(live, value(
        "KismetArrayLibrary", "Array_Contains", TargetArray=rr_field("SpawnNames" + layer), ItemToFind=name,
    ))
    owned, wrong_level = rr_in_scope(listed, marker, (rr_field(layer),))
    matched.append(owned)
    live = join(live, wrong_level)
live = rr_store(join(*matched), "SawLiveStart", "true")
live = rr_store(live, "UsedEarlyStart", "false")
native = rr_run(
    rr_store(live, "UsedStartBackup", "false"), "RglRoomTrySpawn",
    Location=value("Actor", "K2_GetActorLocation", self=marker),
    Rotation=value("Actor", "K2_GetActorRotation", self=marker),
    GroundPoint="false",
)
landed, _ = branch(native, rr_state(_RR_LANDING))
after(landed, loop, "Break")
scan_finished, _ = branch((loop, "Completed"), rr_state(_RR_LOADING))
fallback, missing_marker = branch(scan_finished, rr_field("HasSpawnPose"))
rr_run(missing_marker, "RglRoomTryKnownStart")
_, fallback = branch(fallback, rr_field("RejectedFloorPose"))
room_transform = rr_transform()
rr_run(
    fallback, "RglRoomTrySpawn",
    Location=rr_math("TransformLocation", T=room_transform, Location=rr_field("SpawnLocalLocation")),
    Rotation=rr_math("TransformRotation", T=room_transform, Rotation=rr_field("SpawnLocalRotation")),
    GroundPoint="true",
)


g = rr_graph("RglRoomTryKnownStart")
# Give the actual PlayerStart the first opportunity. A real marker which
# failed collision checks may not be replaced by its exported location.
room, _ = branch(entry(), rr_state(_RR_LOADING))
_, room = branch(room, rr_field("SawLiveStart"))
_, room = branch(room, rr_field("HasSpawnPose"))
room, _ = branch(room, get("RglSafetyReady"))
room, _ = branch(room, rr_math("Greater_DoubleDouble", A=rr_field("NextProbe"), B="0.0"))
room, _ = branch(room, rr_math("GreaterEqual_DoubleDouble", A=now(), B=rr_field("StartBackupAt")))
for layer in _RR_REQUIRED_LAYERS:
    room, _ = rr_live_stream(room, rr_field(layer))
captured, room = branch(room, valid(rr_field("EarlyLevel")))
rr_run(captured, "RglRoomTryEarlyStart")
for path_d, candidates in _RR_VERIFIED_STARTS.items():
    backup_room, room = branch(room, rr_same_string(rr_field("PathD"), path_d))
    path_a, path_s = _RR_START_LAYERS[path_d]
    backup_room, _ = branch(backup_room, rr_same_string(rr_field("PathA"), path_a))
    backup_room, _ = branch(backup_room, rr_same_string(rr_field("PathS"), path_s))
    for layer, package, short_name, point, facing in candidates:
        named, absent = branch(backup_room, value(
            "KismetArrayLibrary", "Array_Contains", TargetArray=rr_field("SpawnNames" + layer),
            ItemToFind=short_name,
        ))
        transform = rr_transform()
        backup_facing = (rr_math("TransformRotation", T=transform, Rotation=facing) if facing is not None
                         else value("Actor", "K2_GetActorRotation", self=rr_field("Pawn")))
        tried = rr_run(named, "RglRoomTrySpawn",
            Location=rr_math("TransformLocation", T=transform, Location=point),
            Rotation=backup_facing, GroundPoint="false")
        landed, failed = branch(tried, rr_state(_RR_LANDING))
        rr_store(landed, "UsedStartBackup", "true")
        backup_room = join(absent, failed)


g = rr_graph("RglRoomTrySpawn")
local = rr_math("InverseTransformLocation", T=rr_transform(), Location=rr_arg("Location"))
axes = call("KismetMathLibrary", "BreakVector", InVec=local)
source = entry()
ground, marker = branch(source, rr_arg("GroundPoint"))
_, marker = branch(marker, value("KismetArrayLibrary", "Array_Contains",
    TargetArray=rr_field("RejectedStarts"), ItemToFind=rr_arg("Location")))
source = join(ground, marker)
for axis in ("X", "Y"):
    source, _ = branch(source, rr_math(
        "InRange_FloatFloat", Value=(axes, axis), Min="-1500", Max="1500",
        InclusiveMin="true", InclusiveMax="true",
    ))
floor, _, hit, impact = rr_probe(source, rr_arg("Location"))
floor, _ = rr_in_scope(floor, hit, (rr_field("A"), rr_field("D"), rr_field("S")))
ground, marker = branch(floor, rr_arg("GroundPoint"))
capsule = value(
    "Actor", "GetComponentByClass", self=rr_field("Pawn"), ComponentClass="/Script/Engine.CapsuleComponent",
)
ground, _ = branch(ground, valid(capsule))
half_height = value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=capsule)
offset = rr_math("MakeVector", X="0", Y="0", Z=rr_math("Add_DoubleDouble", A=half_height, B="5"))
capsule_center = rr_math("Add_VectorVector", A=impact, B=offset)
from_ground, _ = rr_teleport(ground, capsule_center, rr_arg("Rotation"))
from_marker, _ = rr_teleport(marker, rr_arg("Location"), rr_arg("Rotation"))
attempt = rr_store(join(from_ground, from_marker), "AttemptSpawnLocation", rr_arg("Location"))
attempt = rr_store(attempt, "AttemptFloorPose", rr_arg("GroundPoint"))
rr_step(attempt, _RR_LANDING, "3")


g = rr_graph("RglRoomWaitForLanding")
source, expired = branch(entry(), rr_math("Less_DoubleDouble", A=now(), B=rr_field("Deadline")))
# Teleport success alone does not prove the capsule landed in this room.
# Recover on the isolated floor, then try another native start or floor pose.
fallback_failed, start_failed = branch(expired, rr_field("AttemptFloorPose"))
fallback_failed = rr_store(fallback_failed, "RejectedFloorPose", "true")
start_failed = after(start_failed, call("KismetArrayLibrary", "Array_Add",
    TargetArray=rr_field("RejectedStarts"), NewItem=rr_field("AttemptSpawnLocation")))
retry = rr_store(join(fallback_failed, start_failed), "RetrySpawn", "true")
rr_step(retry, _RR_MOVE_TO_HOLD, "5")
landed, _ = rr_in_scope(source, rr_base(), (rr_field("A"), rr_field("D"), rr_field("S")))
for layer in _RR_REQUIRED_LAYERS:
    stream = rr_field(layer)
    landed, level = rr_live_stream(landed, stream)
    landed = rr_store(landed, "ReadyLevel" + layer, level)
    landed = rr_store(landed, "ReadyPackage" + layer, rr_world_asset(stream))
landed = rr_run(landed, "RglSuppressRoomExits")
landed, unsafe_exit = branch(landed, get("RglSafetySuppressionOk"))
rr_fail(unsafe_exit, "landing-room-exit-not-suppressed;")
landed = rr_store(landed, "Ready", "true")
landed = rr_store(landed, "State", _RR_READY)
landed = rr_run(landed, "RglReleaseRoomMovement")
rr_run(landed, "RglRoomPrintState")


g = rr_graph("RglInspectReadyRoom")
source = rr_store(entry(), "StillLive", "false")
source, _ = branch(source, value("Actor", "HasAuthority"))
source, _ = branch(source, rr_state(_RR_READY))
source, _ = branch(source, rr_field("Ready"))
_, source = branch(source, rr_field("Closing"))
_, source = branch(source, rr_same_string(rr_field("Token"), ""))
source = rr_plan(source, adopted=True)
source, _ = rr_local_pawn(source, rr_field("Pawn"), rr_field("Controller"), rr_field("PlayerState"))
for layer in _RR_REQUIRED_LAYERS:
    stream = rr_field(layer)
    source, level = rr_live_stream(source, stream)
    source, _ = branch(source, equal(level, rr_field("ReadyLevel" + layer)))
    source, _ = branch(source, rr_math(
        "EqualEqual_NameName", A=rr_world_asset(stream), B=rr_field("ReadyPackage" + layer),
    ))
source = rr_store(source, "StillLive", "true")
rr_run(source, "RglPollNativeRoomLinks")


g = rr_graph("RglRoomPrintState")
state_text = value(
    "KismetStringLibrary", "BuildString_Int", AppendTo=rr_field("Token"),
    Prefix=" state=", InInt=rr_field("State"),
)
message = value("KismetStringLibrary", "Concat_StrStr", A="DND RGL room ", B=state_text)
message = value("KismetStringLibrary", "Concat_StrStr", A=message, B=rr_field("Failure"))
after(entry(), call(
    "KismetSystemLibrary", "PrintString", InString=message, bPrintToScreen="false", bPrintToLog="true",
))
