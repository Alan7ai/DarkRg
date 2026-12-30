"""RGL authored graph restoring only audited native linker attachments."""

_SECRET_SYSTEM = "KismetSystemLibrary"
_SECRET_STRING = "KismetStringLibrary"


def rgl_secret_cat(a, b):
    return value(_SECRET_STRING, "Concat_StrStr", A=a, B=b)


def rgl_secret_field(array, index):
    return call("KismetArrayLibrary", "Array_Get", TargetArray=array, Index=str(index)), "Item"


def rgl_secret_note(flow, level, child, note):
    message = rgl_secret_cat("DND RGL native-object-link ", rr_field("Token"))
    for part in (" ", value(_SECRET_SYSTEM, "GetPathName", Object=level), " ", child, " " + note):
        message = rgl_secret_cat(message, part)
    return after(flow, call(_SECRET_SYSTEM, "PrintString", InString=message,
                            bPrintToLog="true", bPrintToScreen="false"))


def rgl_secret_actor(flow, level, name, class_name, reject=None):
    """Resolve an already loaded object by this exact ULevel and authored identity."""
    level_path = value(_SECRET_SYSTEM, "GetPathName", Object=level)
    path = rgl_secret_cat(level_path, rgl_secret_cat(".", name))
    soft_path = value(_SECRET_SYSTEM, "MakeSoftObjectPath", PathString=path)
    soft = value(_SECRET_SYSTEM, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft_path)
    object_ref = value(_SECRET_SYSTEM, "Conv_SoftObjectReferenceToObject", SoftObject=soft)
    for condition in (
        valid(object_ref),
        equal(value(_SECRET_SYSTEM, "GetOuterObject", Object=object_ref), level),
        rr_same_string(value(_SECRET_SYSTEM, "GetPathName", Object=object_ref), path),
    ):
        flow, failed = branch(flow, condition)
        if reject is not None:
            reject.append(failed)
    flow, actor = crypt_cast_widget(flow, object_ref, u.Actor.static_class())
    flow, _ = branch(flow, valid(actor))
    cls = value("GameplayStatics", "GetObjectClass", Object=actor)
    class_path = value(_SECRET_SYSTEM, "Conv_SoftClassReferenceToString", SoftClassReference=value(
        _SECRET_SYSTEM, "Conv_ClassToSoftClassReference", Class=cls))
    parts = value(_SECRET_STRING, "ParseIntoArray", SourceString=class_path, Delimiter=".")
    leaf = call("KismetArrayLibrary", "Array_Get", TargetArray=parts,
                Index=value("KismetArrayLibrary", "Array_LastIndex", TargetArray=parts)), "Item"
    flow, failed = branch(flow, rr_same_string(leaf, class_name))
    if reject is not None:
        reject.append(failed)
    return flow, actor


def rgl_secret_object(flow, level, name, class_name, component_name):
    flow, actor = rgl_secret_actor(flow, level, name, class_name)
    root = value("Actor", "K2_GetRootComponent", self=actor)
    flow, _ = branch(flow, valid(root))
    flow, _ = branch(flow, rr_same_string(value(_SECRET_SYSTEM, "GetObjectName", Object=root), component_name))
    return flow, actor, root


def switch_spawned_types(rows):
    # Run once while authoring. Placed actors resolve by exact object path.
    paths = set()
    for row in rows:
        fields = row.split("|")
        if fields[2] == "BP_GameSpawner_C":
            paths.add(fields[4])
        if fields[11] != "-":
            paths.add(fields[11])
    if any(not path.startswith("/Game/DungeonCrawler/Props/Common/") or not path.endswith("_C")
           or ";" in path for path in paths):
        raise ValueError("Unexpected spawned mechanism class")
    return ";".join(sorted(paths)) or "-"


def clear_switch_actors(flow):
    return after(flow, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("MapSwitchActors3745")))


def switch_candidates(flow, level=None):
    # The soft conversion only resolves a class already resident in this world.
    # Keep a typed Actor subclass pin for GetAllActorsOfClass. Never fall back
    # to the Actor base type, even if the class is missing or redirected.
    flow = clear_switch_actors(reset_ref(flow, "MapSwitchClass3745"))
    types = get("MapSwitchTypes3745")
    placed, spawned = branch(flow, rr_same_string(types, "-"))
    classes = foreach(spawned, value(_SECRET_STRING, "ParseIntoArray", SourceString=types, Delimiter=";"))
    expected = classes, "Array Element"
    path = value(_SECRET_SYSTEM, "MakeSoftClassPath", PathString=expected)
    soft = value(_SECRET_SYSTEM, "Conv_SoftClassPathToSoftClassRef", SoftClassPath=path)
    resolved = value(_SECRET_SYSTEM, "Conv_SoftClassReferenceToClass", SoftClass=soft)
    found, _ = branch((classes, "LoopBody"), value(_SECRET_SYSTEM, "IsValidClass", Class=resolved))
    found, _ = branch(found, rr_math("ClassIsChildOf", TestClass=resolved, ParentClass="/Script/Engine.Actor"))
    found = after(found, call(_SECRET_SYSTEM, "SetClassPropertyByName", Object=current_manager(),
                              PropertyName="MapSwitchClass3745", Value=resolved))
    cls = get("MapSwitchClass3745")
    found, invalid = branch(found, value(_SECRET_SYSTEM, "IsValidClass", Class=cls))
    actual = value(_SECRET_SYSTEM, "Conv_SoftClassReferenceToString", SoftClassReference=value(
        _SECRET_SYSTEM, "Conv_ClassToSoftClassReference", Class=cls))
    found, redirected = branch(found, rr_same_string(actual, expected))
    scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=cls)
    instances = foreach(after(found, scan), (scan, "OutActors"))
    actor = instances, "Array Element"
    valid_actor, _ = branch((instances, "LoopBody"), valid(actor))
    current = value("Actor", "GetLevel", self=actor)
    allowed = equal(current, level) if level is not None else rr_math("BooleanOR",
        A=equal(current, rr_field("ReadyLevelA")), B=equal(current, rr_field("ReadyLevelD")))
    valid_actor, _ = branch(valid_actor, allowed)
    valid_actor, _ = branch(valid_actor, rr_math("EqualEqual_ClassClass",
        A=value("GameplayStatics", "GetObjectClass", Object=actor), B=cls))
    valid_actor, _ = branch(valid_actor, valid(value("Actor", "GetOwner", self=actor)))
    append(valid_actor, "MapSwitchActors3745", actor)
    reset_ref(join(invalid, redirected, (instances, "Completed")), "MapSwitchClass3745")
    return join(placed, (classes, "Completed"))


def rgl_secret_setup(inspect):
    global g
    g = rr_graph("RglCheckNativeRoomLinks" if inspect else "RglRestoreNativeRoomLinks")
    stream = rr_arg("Stream")
    layer = rr_arg("Layer")
    flow, _ = branch(entry(), value("Actor", "HasAuthority"))
    flow, _ = branch(flow, get("RglActive3745"))
    flow, _ = branch(flow, get("PlanReady"))
    flow, _ = branch(flow, rr_state(_RR_LOADING))
    _, flow = branch(flow, rr_field("BossStage"))
    _, flow = branch(flow, rr_field("Closing"))
    _, flow = branch(flow, rr_same_string(rr_field("Token"), ""))
    flow, _ = branch(flow, rr_same_string(rr_field("Token"), get("RglNonce3745")))
    flow, _ = branch(flow, valid(stream))
    flow, _ = branch(flow, rr_registered(stream))
    flow, _ = branch(flow, value("LevelStreaming", "ShouldBeLoaded", self=stream))
    flow, _ = branch(flow, value("LevelStreaming", "IsLevelLoaded", self=stream))
    _, flow = branch(flow, value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=stream))
    visible, hidden = branch(flow, value("LevelStreaming", "IsLevelVisible", self=stream))
    flow = visible if inspect else hidden
    level = value("LevelStreaming", "GetLoadedLevel", self=stream)
    flow, _ = branch(flow, valid(level))
    matching = []
    for current_layer in ("A", "D"):
        this_layer, flow = branch(flow, rr_same_string(layer, current_layer))
        this_layer, _ = branch(this_layer, equal(stream, rr_field(current_layer)))
        if not inspect:
            this_layer, _ = branch(this_layer, rr_field("Waiting" + current_layer))
        for (room_d, row_layer, path), rows in _RGL_SECRET_LINKS.items():
            if row_layer != current_layer:
                continue
            candidate, this_layer = branch(this_layer, rr_same_string(rr_field("Path" + current_layer), path))
            candidate, _ = branch(candidate, rr_same_string(rr_field("PathD"), room_d))
            # The stream handle and package prefix must agree. Actor lookup
            # never loads content or resolves actors from another instance.
            candidate, _ = branch(candidate, value(_SECRET_STRING, "StartsWith",
                SourceString=value(_SECRET_SYSTEM, "GetPathName", Object=level),
                InPrefix=path + "_LevelInstance_"))
            matching.append(store(candidate, "RglSecretRuleRows", ";".join(rows)))
    array = value(_SECRET_STRING, "ParseIntoArray", SourceString=get("RglSecretRuleRows"), Delimiter=";")
    loop = foreach(join(*matching), array)
    record = value(_SECRET_STRING, "ParseIntoArray", SourceString=(loop, "Array Element"), Delimiter="|")
    # Strings are validated against the published catalog before graph construction.
    child, cls, root_name, linker, linker_root, point, facing, scale = (
        rgl_secret_field(record, index) for index in range(8))
    valid_pair, _, root = rgl_secret_object((loop, "LoopBody"), level, child, cls, root_name)
    valid_pair, _, parent = rgl_secret_object(valid_pair, level, linker, "BP_GameObjectLinker_C", linker_root)
    current_parent = value("SceneComponent", "GetAttachParent", self=root)
    original, other = branch(valid_pair, equal(current_parent, parent))
    if inspect:
        rgl_secret_note(original, level, child, "live")
        rgl_secret_note(other, level, child, "live-detached")
        return

    existing, missing = branch(other, valid(current_parent))
    rgl_secret_note(existing, level, child, "kept-other-parent")
    pose = call("KismetMathLibrary", "BreakTransform",
                InTransform=value("SceneComponent", "GetRelativeTransform", self=root))
    location = call(_SECRET_STRING, "Conv_StringToVector", InString=point)
    rotation = call(_SECRET_STRING, "Conv_StringToRotator", InString=facing)
    expected_scale = call(_SECRET_STRING, "Conv_StringToVector", InString=scale)
    missing, bad_location = branch(missing, (location, "OutIsValid"))
    missing, bad_rotation = branch(missing, (rotation, "OutIsValid"))
    missing, bad_scale = branch(missing, (expected_scale, "OutIsValid"))
    displacement = rr_math("Subtract_VectorVector", A=(pose, "Location"), B=(location, "OutConvertedVector"))
    missing, different_position = branch(missing, rr_math("Less_DoubleDouble",
        A=rr_math("VSize", A=displacement), B="0.5"))
    scale_delta = rr_math("Subtract_VectorVector", A=(pose, "Scale"), B=(expected_scale, "OutConvertedVector"))
    missing, different_scale = branch(missing, rr_math("Less_DoubleDouble",
        A=rr_math("VSize", A=scale_delta), B="0.005"))
    delta = call("KismetMathLibrary", "BreakRotator", InRot=rr_math(
        "NormalizedDeltaRotator", A=(pose, "Rotation"), B=(rotation, "OutConvertedRotator")))
    for axis in ("Roll", "Pitch", "Yaw"):
        missing, wrong_rotation = branch(missing, rr_math("Less_DoubleDouble",
            A=rr_math("Abs", A=(delta, axis)), B="0.5"))
        rgl_secret_note(wrong_rotation, level, child, "authored-rotation-mismatch")
    rgl_secret_note(join(bad_location, bad_rotation, different_position), level, child, "authored-location-mismatch")
    rgl_secret_note(join(bad_scale, different_scale), level, child, "authored-scale-mismatch")
    attach = call("SceneComponent", "K2_AttachToComponent", self=root, Parent=parent, SocketName="None",
        LocationRule="KeepRelative", RotationRule="KeepRelative", ScaleRule="KeepRelative",
        bWeldSimulatedBodies="false")
    changed, refused = branch(after(missing, attach), (attach, "ReturnValue"))
    confirmed, wrong = branch(changed, equal(value("SceneComponent", "GetAttachParent", self=root), parent))
    rgl_secret_note(confirmed, level, child, "restored-before-registration")
    rgl_secret_note(join(refused, wrong), level, child, "restore-refused")


rgl_secret_setup(False)
rgl_secret_setup(True)
