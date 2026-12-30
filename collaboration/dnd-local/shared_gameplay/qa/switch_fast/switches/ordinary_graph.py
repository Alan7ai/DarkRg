"""Full-map host. Only pass a loaded stream from the player's current cell."""
def rr_graph(name):
    return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)


def rr_arg(name):
    return entry()[0], name


def rr_field(name):
    assert name == "Token"
    return get("RglSecretWatchToken")


def rr_math(op, **kw):
    return value("KismetMathLibrary", op, **kw)


def rr_same_string(a, b):
    return value(_SECRET_STRING, "EqualEqual_StrStr", A=a, B=b)


def switch_live(flow, stream):
    level = value("LevelStreaming", "GetLoadedLevel", self=stream)
    for check in (valid(stream), equal(stream, floor1_registered(floor1_world_package(stream))),
                  value("LevelStreaming", "ShouldBeLoaded", self=stream),
                  value("LevelStreaming", "IsLevelLoaded", self=stream),
                  value("LevelStreaming", "IsLevelVisible", self=stream),
                  rr_math("Not_PreBool", A=value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=stream)),
                  valid(level)):
        flow, _ = branch(flow, check)
    return flow, level


def switch_layer(flow, stream, layer, path):
    return after(flow, call(manager_class, "ObserveMapSwitchLayer3745", Stream=stream, Layer=layer, Path=path))


def switch_prefix(text, prefix):
    return value(_SECRET_STRING, "StartsWith", SourceString=text, InPrefix=prefix)


def switch_split(text, sep):
    return call(_SECRET_STRING, "Split", SourceString=text, InStr=sep)


g = rr_graph("ObserveMapSwitches3745")
selected, _ = branch(entry(), value("Actor", "HasAuthority"))
_, selected = branch(selected, get("EndingRound3744"))
selected, _ = branch(selected, rr_math("BooleanOR", A=phase(0), B=phase(6)))
pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
selected, _ = branch(selected, valid(pawn))
base_actor = value("Pawn", "GetMovementBaseActor", Pawn=pawn)
selected, _ = branch(selected, valid(base_actor))
base_level = value("Actor", "GetLevel", self=base_actor)
selected, _ = branch(selected, valid(base_level))
base_name = value(_SECRET_SYSTEM, "GetPathName", Object=base_level)
package = switch_split(base_name, ".")
selected, _ = branch(selected, (package, "ReturnValue"))
base_path = package, "LeftS"
base_stream = floor1_registered(floor1_package_name(base_path))
selected, bound = switch_live(selected, base_stream)
selected, _ = branch(selected, equal(bound, base_level))
selected, _ = branch(selected, rr_same_string(floor1_package_text(floor1_world_package(base_stream)), base_path))

# First contact is only a baseline. Reset pending notifications when the
# floor changes, including when the previous module is still loaded nearby.
same, changed = branch(selected, rr_same_string(get("RglSecretWatchToken"), base_path))
changed = store(changed, "RglSecretWatchToken", base_path)
changed = after(changed, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("RglSecretSpentTargets")))
_switch_stride = max(len(rows) for rows in _RGL_SECRET_WATCH.values())
for _suffix, _kind in _RGL_SECRET_WATCH_FIELDS:
    _state = get("RglSecret" + _suffix)
    changed = after(changed, call("KismetArrayLibrary", "Array_Clear", TargetArray=_state))
    changed = after(changed, call("KismetArrayLibrary", "Array_Resize", TargetArray=_state,
                                  Size=str(2 * _switch_stride)))
ruins, lower = branch(join(same, changed), phase(0))

# Reconstruct siblings strictly from the registered DCLayout generation,
# exact module directory, anchor and rotation. The Chapel directory is
# authored as Ruins_Chaple and therefore comes directly from the catalog.
layout = switch_split(base_path, "/DCLayout_")
ruins, _ = branch(ruins, (layout, "ReturnValue"))
generation = switch_split((layout, "RightS"), "_")
ruins, _ = branch(ruins, (generation, "ReturnValue"))
prefix = rgl_secret_cat((layout, "LeftS"), rgl_secret_cat("/DCLayout_", rgl_secret_cat((generation, "LeftS"), "_")))
for _paths, _rows in _RGL_SECRET_WATCH.items():
    if "/Ruins/" not in _paths[0]:
        continue
    _dir, _leaf = _paths[0].rsplit("/", 1)
    _prefix = _leaf[:-1]
    hit, ruins = branch(ruins, rr_same_string((layout, "LeftS"), _dir))
    hit, _ = branch(hit, switch_prefix((generation, "RightS"), _prefix))
    _cell = switch_split((generation, "RightS"), _prefix)
    hit, _ = branch(hit, (_cell, "ReturnValue"))
    _pose = switch_split((_cell, "RightS"), "_")
    hit, _ = branch(hit, (_pose, "ReturnValue"))
    _layer = _pose, "LeftS"
    hit, _ = branch(hit, rr_math("BooleanOR", A=rr_same_string(_layer, "A"), B=rr_math(
        "BooleanOR", A=rr_same_string(_layer, "S"), B=rr_same_string(_layer, "D"))))
    for _slot, _letter in enumerate("AD"):
        if not any(row[0] == _letter for row in _rows):
            continue
        _full = rgl_secret_cat(prefix, rgl_secret_cat(_prefix + _letter + "_", (_pose, "RightS")))
        _handle = floor1_registered(floor1_package_name(_full))
        hit, _ = branch(hit, valid(_handle))
        hit, _ = branch(hit, rr_same_string(floor1_package_text(floor1_world_package(_handle)), _full))
        hit = switch_layer(hit, _handle, _letter, _paths[_slot])

# Each lower-floor cell has four consecutive slots A, D, S and navigation.
# Never search another cell for an identically named marker.
handles = get("CryptLayerHandles")
registered = foreach(lower, handles)
lower, _ = branch((registered, "LoopBody"), equal((registered, "Array Element"), base_stream))
slot = registered, "Array Index"
first = rr_math("Multiply_IntInt", A=rr_math("Divide_IntInt", A=slot, B="4"), B="4")
lower, _ = branch(lower, rr_math("Greater_IntInt",
    A=value("KismetArrayLibrary", "Array_Length", TargetArray=handles), B=rr_math("Add_IntInt", A=first, B="1")))
for _slot, _letter in enumerate("AD"):
    _handle = read_item("CryptLayerHandles", rr_math("Add_IntInt", A=first, B=str(_slot)))
    lower = switch_layer(lower, _handle, _letter, "-")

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


def switch_candidates(flow, level):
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
    valid_actor, _ = branch(valid_actor, equal(value("Actor", "GetLevel", self=actor), level))
    valid_actor, _ = branch(valid_actor, rr_math("EqualEqual_ClassClass",
        A=value("GameplayStatics", "GetObjectClass", Object=actor), B=cls))
    valid_actor, _ = branch(valid_actor, valid(value("Actor", "GetOwner", self=actor)))
    append(valid_actor, "MapSwitchActors3745", actor)
    reset_ref(join(invalid, redirected, (instances, "Completed")), "MapSwitchClass3745")
    return join(placed, (classes, "Completed"))


g = rr_graph("ObserveMapSwitchLayer3745")
stream = rr_arg("Stream")
source, level = switch_live(entry(), stream)
actual_path = value(_SECRET_SYSTEM, "GetPathName", Object=level)
options = []
for _paths, _rows in _RGL_SECRET_WATCH.items():
    for _slot, _letter in enumerate("AD"):
        _rules = [row for row in _rows if row[0] == _letter]
        if not _rules:
            continue
        _path = _paths[_slot]
        if "/Ruins/" in _path:
            _check = rr_same_string(rr_arg("Path"), _path)
        else:
            _check = switch_prefix(actual_path, _path + "_LevelInstance_")
        picked, source = branch(source, _check)
        picked, _ = branch(picked, rr_same_string(rr_arg("Layer"), _letter))
        picked = store(picked, "MapSwitchTypes3745", switch_spawned_types(_rules))
        options.append(store(picked, "RglSecretWatchRows", ";".join(_rules)))
rows = value(_SECRET_STRING, "ParseIntoArray", SourceString=get("RglSecretWatchRows"), Delimiter=";")
loop = foreach(switch_candidates(join(*options), level), rows)
item = value(_SECRET_STRING, "ParseIntoArray", SourceString=(loop, "Array Element"), Delimiter="|")
offset = rr_math("SelectInt", A="0", B=str(_switch_stride), bPickA=rr_same_string(rr_arg("Layer"), "A"))
index = rr_math("Add_IntInt", A=offset, B=(loop, "Array Index"))
after((loop, "LoopBody"), call(manager_class, "RglPollSecretRule", Actors=get("MapSwitchActors3745"),
                               RoomLevel=level, Rule=item, Index=index))
clear_switch_actors(reset_ref((loop, "Completed"), "RglSecretMatchedActor"))
