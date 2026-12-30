# Inlined after the shared first-floor helpers.

def floor1_discover_current_ruins(source):
    source = store(source, "Floor1Generation", "")
    source = store(source, "Floor1InvalidLayout", "false")
    for field in ("Floor1Packages", "Floor1Streams", "Floor1SeenLevels", "Floor1Cells"):
        source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
    scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
    loop, body, actor = floor1_loop(after(source, scan), (scan, "OutActors"))
    body, _ = branch(body, valid(actor))
    level = value("Actor", "GetLevel", self=actor)
    path = value("KismetSystemLibrary", "GetPathName", Object=level)
    _, new_level = branch(body, value("KismetArrayLibrary", "Array_Contains",
        TargetArray=get("Floor1SeenLevels"), ItemToFind=path))
    new_level = append(new_level, "Floor1SeenLevels", path)
    after(new_level, call(L.generated_class(bp).get_path_name(), "CaptureRuinsModule", ModuleActor=actor))
    return after((loop, "Completed"), call("KismetArrayLibrary", "Array_Clear", TargetArray=get("Floor1SeenLevels")))


def floor1_mark_ruins_cell(source, x, y):
    for coordinate in (x, y):
        inside = value("KismetMathLibrary", "InRange_IntInt", Value=coordinate, Min="0", Max="4",
            InclusiveMin="true", InclusiveMax="true")
        source, outside = branch(source, inside)
        store(outside, "Floor1InvalidLayout", "true")
    row = value("KismetMathLibrary", "Multiply_IntInt", A=y, B="5")
    cell = value("KismetMathLibrary", "Add_IntInt", A=x, B=row)
    occupied, empty = branch(source, value("KismetArrayLibrary", "Array_Contains",
        TargetArray=get("Floor1Cells"), ItemToFind=cell))
    store(occupied, "Floor1InvalidLayout", "true")
    return append(empty, "Floor1Cells", cell)


def floor1_add_ruins_tower_cell(source, x, y, rotation):
    # The only multi-cell module is Tower Bridge. Its extra cell rotates
    # north, east, south or west around the published anchor.
    for turn, (dx, dy) in enumerate(((0, 1), (1, 0), (0, -1), (-1, 0))):
        selected, source = branch(source, value("KismetMathLibrary", "EqualEqual_IntInt", A=rotation, B=str(turn)))
        floor1_mark_ruins_cell(selected,
            value("KismetMathLibrary", "Add_IntInt", A=x, B=str(dx)),
            value("KismetMathLibrary", "Add_IntInt", A=y, B=str(dy)))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CaptureRuinsModule")

def build_capture_ruins_module():
    actor = entry()[0], "ModuleActor"
    source, _ = branch(entry(), valid(actor))
    level = value("Actor", "GetLevel", self=actor)
    path = value("KismetSystemLibrary", "GetPathName", Object=level)
    source, _ = branch(source, value("KismetStringLibrary", "StartsWith", SourceString=path,
        InPrefix="/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/"))
    package = call("KismetStringLibrary", "Split", SourceString=path, InStr=".")
    source, _ = branch(source, (package, "ReturnValue"))
    name = floor1_package_name((package, "LeftS"))
    stream = floor1_registered(name)
    source, _ = branch(source, valid(stream))
    source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_NameName", A=floor1_world_package(stream), B=name))
    source, _ = branch(source, equal(value("LevelStreaming", "GetLoadedLevel", self=stream), level))

    # Only a loaded A layer can identify an actual module. Look up D and S by the
    # same full package directory, generation, module, anchor and rotation. The
    # World can hold these handles even when their levels have no visible actors.
    leaf = call("KismetStringLibrary", "Split", SourceString=(package, "LeftS"), InStr="/", SearchDir="FromEnd")
    source, _ = branch(source, (leaf, "ReturnValue"))
    placement = call("KismetStringLibrary", "Split", SourceString=(leaf, "RightS"), InStr="_A_", SearchDir="FromEnd")
    source, _ = branch(source, (placement, "ReturnValue"))
    module = call("KismetStringLibrary", "Split", SourceString=(leaf, "LeftS"), InStr="/", SearchDir="FromEnd")
    source, _ = branch(source, (module, "ReturnValue"))
    layout = call("KismetStringLibrary", "Split", SourceString=(placement, "LeftS"), InStr="DCLayout_")
    source, _ = branch(source, (layout, "ReturnValue"))
    source, _ = branch(source, value("KismetStringLibrary", "IsEmpty", InString=(layout, "LeftS")))
    generation = call("KismetStringLibrary", "Split", SourceString=(layout, "RightS"), InStr="_")
    source, _ = branch(source, (generation, "ReturnValue"))
    module_name = generation, "RightS"
    chapel = value("KismetStringLibrary", "EqualEqual_StrStr", A=module_name, B="Ruins_Chapel")
    directory = value("KismetMathLibrary", "SelectString", A="Ruins_Chaple", B=module_name, bPickA=chapel)
    source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=directory, B=(module, "RightS")))
    is_tower = value("KismetStringLibrary", "EqualEqual_StrStr", A=module_name, B="Ruins_TowerBridge_Destroyed")
    serial = value("KismetStringLibrary", "Conv_StringToInt", InString=(generation, "LeftS"))
    source, _ = branch(source, value("KismetMathLibrary", "Greater_IntInt", A=serial, B="0"))
    source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=(generation, "LeftS"),
        B=value("KismetStringLibrary", "Conv_IntToString", InInt=serial)))
    first, known = branch(source, value("KismetStringLibrary", "IsEmpty", InString=get("Floor1Generation")))
    first = store(first, "Floor1Generation", (generation, "LeftS"))
    same, mixed = branch(known, value("KismetStringLibrary", "EqualEqual_StrStr",
        A=(generation, "LeftS"), B=get("Floor1Generation")))
    store(mixed, "Floor1InvalidLayout", "true")
    source = join(first, same)

    prefix = value("KismetStringLibrary", "Concat_StrStr", A=(leaf, "LeftS"), B="/")
    prefix = value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=(placement, "LeftS"))
    module_streams = [(name, stream)]
    for layer in "DS":
        suffix = f"_{layer}_"
        if layer == "D":
            # This shipped map uses an HR suffix for the dynamic layer.
            suffix = value("KismetMathLibrary", "SelectString", A="_HR_D_", B=suffix, bPickA=is_tower)
        text = value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=suffix)
        text = value("KismetStringLibrary", "Concat_StrStr", A=text, B=(placement, "RightS"))
        layer_name = floor1_package_name(text)
        layer_stream = floor1_registered(layer_name)
        source, _ = branch(source, valid(layer_stream))
        source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_NameName",
            A=floor1_world_package(layer_stream), B=layer_name))
        module_streams.append((layer_name, layer_stream))
    coordinates = value("KismetStringLibrary", "ParseIntoArray", SourceString=(placement, "RightS"), Delimiter="_")
    source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_IntInt",
        A=value("KismetArrayLibrary", "Array_Length", TargetArray=coordinates), B="3"))
    numbers = []
    for index in range(3):
        text = call("KismetArrayLibrary", "Array_Get", TargetArray=coordinates, Index=str(index)), "Item"
        number = value("KismetStringLibrary", "Conv_StringToInt", InString=text)
        source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=text,
            B=value("KismetStringLibrary", "Conv_IntToString", InInt=number)))
        numbers.append(number)
    x, y, turn = numbers
    source, _ = branch(source, value("KismetMathLibrary", "InRange_IntInt", Value=turn, Min="0", Max="3",
        InclusiveMin="true", InclusiveMax="true"))
    for layer_name, layer_stream in module_streams:
        source = append(source, "Floor1Streams", layer_stream)
        source = append(source, "Floor1Packages", layer_name)
    covered = floor1_mark_ruins_cell(source, x, y)
    tower, _ = branch(covered, is_tower)
    floor1_add_ruins_tower_cell(tower, x, y, turn)

build_capture_ruins_module()
