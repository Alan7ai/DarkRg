"""Author the Blueprint for both lower-floor map surfaces."""
import json
import re

import unreal as u
from exit_map_widget import EXIT_LIMIT, ICON_SIDE, configure_icons, native_zoom

GRID = 5
PITCH = 3200
COUNT = GRID**2
WORLD_SIZE = GRID * PITCH
FIRST_LOWER_ROW = 4 + COUNT
ATLAS_SIZE = GRID * 300
MAP_SCALE = 0.0835
MINI_ZOOM = 2
PLAYER_ICON = "/Game/DungeonCrawler/UI/Resources/MiniMap/Resources/UserMarker.UserMarker"
OVERVIEW_MATERIAL = "/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/MiniMap/MI_FullMapRandom.MI_FullMapRandom"
RENDER_EXTENT = 2048
WIDGET = "/Script/UMG.Widget"
IMAGE = "/Script/UMG.Image"
WIDGET_LIBRARY = "/Script/UMG.WidgetBlueprintLibrary"
LAYOUT = "/Script/UMG.WidgetLayoutLibrary"
SLOT = "/Script/UMG.CanvasPanelSlot"
MATH = "KismetMathLibrary"
STR = "KismetStringLibrary"
ARRAY = "KismetArrayLibrary"
SYSTEM = "KismetSystemLibrary"
TEXT = "KismetTextLibrary"
RENDERING = "KismetRenderingLibrary"
L = u.BlueprintEditorLibrary


def build_widget(root, asset_path):
    folder, name = asset_path.rsplit("/", 1)
    tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
    widget = tool.call_method("CreateWidgetBlueprint", (folder, name, u.UserWidget))
    assert widget, asset_path

    def add(kind, control, parent=None, anchor=(0, 0), size=None, alignment=(0, 0), variable=False):
        item = tool.call_method("AddWidget", (widget, kind, control, parent, -1))
        if parent:
            if size is None:
                item.slot.set_anchors(u.Anchors(u.Vector2D(), u.Vector2D(1, 1)))
                item.slot.set_offsets(u.Margin())
            else:
                corner = u.Vector2D(*anchor)
                item.slot.set_anchors(u.Anchors(corner, corner))
                item.slot.set_size(u.Vector2D(*size))
                item.slot.set_position(u.Vector2D())
            item.slot.set_alignment(u.Vector2D(*alignment))
        item.widget.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        if variable:
            tool.call_method("ToggleWidgetAsVariable", (widget, item.widget, True))
        return item.widget

    canvas = next((item.widget for item in tool.call_method("GetWidgets", (widget,)).widgets
                   if not item.parent), None)
    if not canvas:
        canvas = add(u.CanvasPanel, "CryptMapCanvas")
    canvas.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
    canvas.set_clipping(u.WidgetClipping.CLIP_TO_BOUNDS_ALWAYS)
    backing = add(u.Border, "MapBacking", canvas, variable=True)
    backing.slot.set_z_order(-1)
    backing.set_brush_color(u.LinearColor(0, 0, 0, 1))
    atlas = add(u.CanvasPanel, "Atlas", canvas, anchor=(.5, .5),
                size=(ATLAS_SIZE,) * 2, variable=True)
    atlas.set_render_transform_pivot(u.Vector2D())
    tile_layer = add(u.CanvasPanel, "TileLayer", atlas, variable=True)
    paper = add(u.Image, "OverviewParchment", atlas, variable=True)
    paper.set_visibility(u.SlateVisibility.COLLAPSED)
    # Keep the icons above both the live tiles and the baked parchment.
    for index in range(EXIT_LIMIT):
        icon = add(u.Image, f"ExitIcon{index}", atlas, size=(ICON_SIDE,) * 2,
                   alignment=(.5, .5), variable=True)
        icon.slot.set_z_order(1)
        icon.set_visibility(u.SlateVisibility.COLLAPSED)
    for owner in range(COUNT):
        missing = add(u.Border, f"RoomFallback{owner}", tile_layer, size=(0, 0),
                      alignment=(.5, .5), variable=True)
        missing.set_brush_color(u.LinearColor(.17, .20, .22, 1))
        missing.set_visibility(u.SlateVisibility.COLLAPSED)
        tile = add(u.Image, f"RoomTile{owner}", tile_layer, size=(0, 0),
                   alignment=(.5, .5), variable=True)
        tile.set_render_transform_pivot(u.Vector2D(.5, .5))
        tile.set_visibility(u.SlateVisibility.COLLAPSED)
    pointer = add(u.Image, "PlayerPointer", canvas, anchor=(.5, .5), size=(46, 60),
                  alignment=(.5, .5), variable=True)
    pointer.slot.set_z_order(2)
    pointer.set_visibility(u.SlateVisibility.COLLAPSED)

    string = L.get_basic_type_by_name("string")
    integer = L.get_basic_type_by_name("int")
    boolean = L.get_basic_type_by_name("bool")
    real = L.get_basic_type_by_name("real")
    vector = L.get_struct_type(u.Vector.static_struct())
    vec2 = L.get_struct_type(u.Vector2D.static_struct())
    string_array = L.get_array_type(string)
    members = {
        "AtlasReady": boolean,
        "ExpectedRoomTextures": integer,
        "LoadedRoomTextures": integer,
        "IsMiniMap": boolean,
        "CurrentOwner": integer,
        "MapFloorLabel": L.get_basic_type_by_name("text"),
        "CryptModuleLabel": L.get_basic_type_by_name("text"),
        "Tiles": L.get_array_type(L.get_object_reference_type(u.Image)),
        "FallbackTiles": L.get_array_type(L.get_object_reference_type(u.Border)),
        "CellOwners": L.get_array_type(integer),
        "OwnerRows": string_array,
        "OwnerOccupancy": L.get_array_type(vector),
        "RowFields": string_array,
        "RuinsOverlay": boolean,
        "ExitFloor": string,
        "ExitIcons": L.get_array_type(L.get_object_reference_type(u.Image)),
        "ExitCount": integer,
        "ExitKeys": string_array,
        "NativeZoom": real,
        "MiniCollection": L.get_object_reference_type(u.MaterialParameterCollection),
    }
    for field, kind in members.items():
        assert L.add_member_variable(widget, field, kind), field

    for function, inputs in {
        "ConfigureCryptMap": {"Mini": boolean, "PlanFields": string_array,
                              "Ruins": boolean, "ExitRows": string_array},
        "ConfigureExitIcons": {"Rows": string_array},
        "BakeOverviewMap": {},
        "SetCryptMapLocation": {"Location": vector, "Extent": vec2},
        "SetCryptMapHeading": {"Yaw": real},
    }.items():
        L.add_function_graph(widget, function)
        editor = u.BlueprintGraphEditor.get_graph_editor_by_name(widget, function)
        for field, kind in inputs.items():
            editor.add_graph_input_parameter(field, kind)
    assert L.compile_blueprint(widget)

    def pin(node, name, output=False):
        pins = (L.list_output_pins if output else L.list_input_pins)(node)
        for candidate in pins:
            if str(candidate.get_pin_name()) == name:
                return candidate
        raise ValueError((L.get_node_title(node), name, [str(p.get_pin_name()) for p in pins]))

    def wire(node, name, data):
        target = pin(node, name)
        wired = (pin(*data, output=True).try_create_connection(target) if isinstance(data, tuple)
                 else target.set_pin_value(str(data)))
        assert wired, (L.get_node_title(node), name, data)

    def call(owner, function, **args):
        owner = owner if owner.startswith("/") else "/Script/Engine." + owner
        node = graph.add_call_function_node(f"{owner}:{function}")
        assert node, (owner, function)
        # Wildcard pins must acquire a type before importing literal values.
        for key, data in sorted(args.items(), key=lambda pair: not isinstance(pair[1], tuple)):
            wire(node, key, data)
        return node

    def value(owner, function, **args):
        return call(owner, function, **args), "ReturnValue"

    def after(source, node, exec_pin="execute"):
        wire(node, exec_pin, source)
        return node, "then"

    def start(function):
        editor = u.BlueprintGraphEditor.get_graph_editor_by_name(widget, function)
        entry = next(n for n in editor.list_all_nodes() if isinstance(n, u.K2Node_FunctionEntry))
        return editor, (entry, "then")

    def get(name):
        return graph.add_get_member_variable_node(name), name

    def store(source, field, data):
        node = graph.add_set_member_variable_node(field)
        wire(node, field, data)
        return after(source, node)

    def branch(source, condition):
        node = graph.add_branch_node()
        wire(node, "Condition", condition)
        after(source, node)
        return (node, "then"), (node, "else")

    def join(left, right):
        node = graph.add_branch_node()
        wire(node, "Condition", "true")
        after(left, node)
        return after(right, node)

    def foreach(source, rows):
        node = graph.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
        wire(node, "Array", rows)
        after(source, node, "Exec")
        return node

    def item(rows, index):
        return call(ARRAY, "Array_Get", TargetArray=rows, Index=index), "Item"

    def array_set(source, field, index, data):
        return after(source, call(ARRAY, "Array_Set", TargetArray=get(field), Index=index,
                                  Item=data, bSizeToFit="false"))

    def math(function, a, b, type_name="Double"):
        return value(MATH, f"{function}_{type_name}{type_name}", A=a, B=b)

    def valid_index(number, first, last):
        return value(MATH, "InRange_IntInt", Value=number, Min=first, Max=last,
                     InclusiveMin="true", InclusiveMax="true")

    def parse(line, delimiter):
        return value(STR, "ParseIntoArray", SourceString=line, Delimiter=delimiter, CullEmptyStrings="false")

    def concatenated(a, b):
        return value(STR, "Concat_StrStr", A=a, B=b)

    def vector2(x, y):
        return value(MATH, "MakeVector2D", X=x, Y=y)

    def visibility(source, control, shown):
        return after(source, call(WIDGET, "SetVisibility", self=control,
                                  InVisibility="HitTestInvisible" if shown else "Collapsed"))

    def move(source, control, x, y):
        return after(source, call(WIDGET, "SetRenderTranslation", self=control, Translation=vector2(x, y)))

    def load_asset(path):
        soft_path = value(SYSTEM, "MakeSoftObjectPath", PathString=path)
        return call(SYSTEM, "LoadAsset_Blocking", Asset=value(
            SYSTEM, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft_path))

    graph, source = start("ConfigureCryptMap")
    args = source[0]
    source = store(source, "AtlasReady", "false")
    source = store(source, "ExpectedRoomTextures", 0)
    source = store(source, "LoadedRoomTextures", 0)
    source = store(source, "IsMiniMap", (args, "Mini"))
    source = store(source, "RuinsOverlay", (args, "Ruins"))
    source = store(source, "ExitFloor", "crypt")
    source = store(source, "CurrentOwner", -1)
    source = store(source, "MapFloorLabel", "Crypt")
    source = store(source, "CryptModuleLabel", "Crypt")
    source = visibility(source, get("PlayerPointer"), False)
    source = visibility(source, get("MapBacking"), True)
    source = visibility(source, get("OverviewParchment"), False)
    source = visibility(source, get("TileLayer"), True)
    source = visibility(source, get("Atlas"), False)
    for field in ("Tiles", "FallbackTiles", "CellOwners", "OwnerRows", "OwnerOccupancy"):
        source = after(source, call(ARRAY, "Array_Clear", TargetArray=get(field)))
    for field in ("OwnerRows", "OwnerOccupancy"):
        source = after(source, call(ARRAY, "Array_Resize", TargetArray=get(field), Size=COUNT))
    for owner in range(COUNT):
        for field, name in (("Tiles", f"RoomTile{owner}"), ("FallbackTiles", f"RoomFallback{owner}")):
            tile = get(name)
            source = visibility(source, tile, False)
            source = after(source, call(ARRAY, "Array_Add", TargetArray=get(field), NewItem=tile))

    widget_class = L.generated_class(widget).get_path_name()
    ruins, source = branch(source, get("RuinsOverlay"))
    ruins = visibility(visibility(ruins, get("TileLayer"), False), get("MapBacking"), False)
    ruins = store(ruins, "ExitFloor", "ruins")
    ruins = after(ruins, call(widget_class, "ConfigureExitIcons", Rows=(args, "ExitRows")))
    store(ruins, "AtlasReady", "true")

    # The slot's active lower-floor cells are in world order (X + 5*Y). The repeated owner
    # number on a multi-cell room identifies the same texture and transform.
    rows = foreach(source, (args, "PlanFields"))
    row_index = rows, "Array Index"
    consume, _ = branch((rows, "LoopBody"), valid_index(row_index, FIRST_LOWER_ROW, FIRST_LOWER_ROW + COUNT - 1))
    consume = store(consume, "RowFields", parse((rows, "Array Element"), "|"))
    row_size = value(ARRAY, "Array_Length", TargetArray=get("RowFields"))
    consume, _ = branch(consume, valid_index(row_size, 21, 22))
    identity = parse(item(get("RowFields"), 0), ":")
    inferno, other = branch(consume, value(STR, "EqualEqual_StrStr", A=item(identity, 0), B="inferno"))
    inferno = store(inferno, "ExitFloor", "inferno")
    consume = join(store(inferno, "MapFloorLabel", "Inferno"), other)
    owner = value(STR, "Conv_StringToInt", InString=item(get("RowFields"), 17))
    consume, _ = branch(consume, valid_index(owner, 0, COUNT - 1))
    consume = after(consume, call(ARRAY, "Array_Add", TargetArray=get("CellOwners"), NewItem=owner))
    consume = array_set(consume, "OwnerRows", owner, (rows, "Array Element"))
    cell = math("Subtract", row_index, FIRST_LOWER_ROW, "Int")
    x = math("Multiply", math("Subtract", math("Percent", cell, GRID, "Int"), GRID // 2, "Int"), PITCH, "Int")
    y = math("Multiply", math("Subtract", math("Divide", cell, GRID, "Int"), GRID // 2, "Int"), PITCH, "Int")
    offset = value(MATH, "MakeVector", X=x, Y=y, Z=1)
    accumulated = value(MATH, "Add_VectorVector", A=item(get("OwnerOccupancy"), owner), B=offset)
    array_set(consume, "OwnerOccupancy", owner, accumulated)

    source, _ = branch((rows, "Completed"), math(
        "EqualEqual", value(ARRAY, "Array_Length", TargetArray=get("CellOwners")), COUNT, "Int"))
    source = store(source, "CryptModuleLabel", get("MapFloorLabel"))
    owners = foreach(source, get("OwnerOccupancy"))
    owner = owners, "Array Index"
    occupied = call(MATH, "BreakVector", InVec=(owners, "Array Element"))
    occupied_count = occupied, "Z"
    has_room, _ = branch((owners, "LoopBody"), math("Greater", occupied_count, 0))
    has_room = store(has_room, "ExpectedRoomTextures", math("Add", get("ExpectedRoomTextures"), 1, "Int"))
    has_room = store(has_room, "RowFields", parse(item(get("OwnerRows"), owner), "|"))
    tile = item(get("Tiles"), owner)
    tile_x = math("Divide", (occupied, "X"), occupied_count)
    tile_y = math("Divide", (occupied, "Y"), occupied_count)
    atlas_x = math("Add", ATLAS_SIZE / 2, math("Multiply", tile_y, MAP_SCALE))
    atlas_y = math("Subtract", ATLAS_SIZE / 2, math("Multiply", tile_x, MAP_SCALE))
    side = math("Multiply", PITCH * MAP_SCALE, value(MATH, "Sqrt", A=occupied_count))
    slot = value(LAYOUT, "SlotAsCanvasSlot", Widget=tile)
    positioned = after(has_room, call(SLOT, "SetPosition", self=slot, InPosition=vector2(atlas_x, atlas_y)))
    positioned = after(positioned, call(SLOT, "SetSize", self=slot, InSize=vector2(side, side)))
    yaw = value(STR, "Conv_StringToInt", InString=item(get("RowFields"), 7))
    positioned = after(positioned, call(WIDGET, "SetRenderTransformAngle", self=tile, Angle=yaw))
    package = item(get("RowFields"), 8)
    components = parse(package, "/")
    basename = item(components, value(ARRAY, "Array_LastIndex", TargetArray=components))
    texture_path = concatenated(concatenated(package, "."), basename)
    texture = load_asset(texture_path)
    paint, missing = branch(after(positioned, texture), value(SYSTEM, "IsValid", Object=(texture, "ReturnValue")))
    paint = after(paint, call(IMAGE, "SetBrushResourceObject", self=tile, ResourceObject=(texture, "ReturnValue")))
    paint = store(paint, "LoadedRoomTextures", math("Add", get("LoadedRoomTextures"), 1, "Int"))
    visibility(paint, tile, True)
    fallback = item(get("FallbackTiles"), owner)
    fallback_slot = value(LAYOUT, "SlotAsCanvasSlot", Widget=fallback)
    side_with_gap = math("Subtract", side, 3)
    missing = after(missing, call(SLOT, "SetPosition", self=fallback_slot, InPosition=vector2(atlas_x, atlas_y)))
    missing = after(missing, call(SLOT, "SetSize", self=fallback_slot, InSize=vector2(side_with_gap, side_with_gap)))
    visibility(missing, fallback, True)

    source = after((owners, "Completed"), call(widget_class, "ConfigureExitIcons", Rows=(args, "ExitRows")))
    brush = call(IMAGE, "SetBrushFromSoftTexture", self=get("PlayerPointer"),
                 SoftTexture=PLAYER_ICON, bMatchSize="false")
    source = store(after(source, brush), "AtlasReady", "true")
    _, full = branch(source, get("IsMiniMap"))
    complete, _ = branch(full, math("EqualEqual", get("ExpectedRoomTextures"), get("LoadedRoomTextures"), "Int"))
    after(complete, call(L.generated_class(widget).get_path_name(), "BakeOverviewMap"))

    graph, source = start("ConfigureExitIcons")
    configure_icons(source, graph, get, store, branch, after, value, call, wire, foreach, item,
                    math, parse, vector2, visibility, load_asset, ATLAS_SIZE, MAP_SCALE)

    graph, source = start("BakeOverviewMap")
    background = load_asset(OVERVIEW_MATERIAL)
    source, _ = branch(after(source, background), value(SYSTEM, "IsValid", Object=(background, "ReturnValue")))
    parchment = get("OverviewParchment")
    source = after(source, call(IMAGE, "SetBrushResourceObject", self=parchment,
                                ResourceObject=(background, "ReturnValue")))
    material = call(IMAGE, "GetDynamicMaterial", self=parchment)
    source, _ = branch(after(source, material), value(SYSTEM, "IsValid", Object=(material, "ReturnValue")))
    target = call(RENDERING, "CreateRenderTarget2D", Width=RENDER_EXTENT, Height=RENDER_EXTENT,
                  Format="RTF_RGBA8_SRGB", ClearColor="(R=0,G=0,B=0,A=1)")
    target_ref = target, "ReturnValue"
    source, _ = branch(after(source, target), value(SYSTEM, "IsValid", Object=target_ref))
    drawing = call(RENDERING, "BeginDrawCanvasToRenderTarget", TextureRenderTarget=target_ref)
    tiles = foreach(after(source, drawing), get("Tiles"))
    tile = tiles, "Array Element"
    occupancy = call(MATH, "BreakVector", InVec=item(get("OwnerOccupancy"), (tiles, "Array Index")))
    occupied, _ = branch((tiles, "LoopBody"), math("Greater", (occupancy, "Z"), 0))
    brush = graph.add_get_member_variable_node("Brush", u.Image.static_class().get_path_name())
    wire(brush, "self", tile)
    tile_texture = value(WIDGET_LIBRARY, "GetBrushResourceAsTexture2D", Brush=(brush, "Brush"))
    paint, _ = branch(occupied, value(SYSTEM, "IsValid", Object=tile_texture))
    slot = value(LAYOUT, "SlotAsCanvasSlot", Widget=tile)
    midpoint = call(MATH, "BreakVector2D", InVec=value(SLOT, "GetPosition", self=slot))
    size = call(MATH, "BreakVector2D", InVec=value(SLOT, "GetSize", self=slot))
    # The original parchment material adds the border. Feed it pixels from
    # the occupied world area only so the baked and direct projections agree.
    world_pixels = WORLD_SIZE * MAP_SCALE
    inset = (ATLAS_SIZE - world_pixels) / 2
    to_target = RENDER_EXTENT / world_pixels
    top_left = [math("Multiply", math("Subtract", (midpoint, axis),
                    math("Add", inset, math("Multiply", (size, axis), .5))), to_target) for axis in ("X", "Y")]
    draw_size = [math("Multiply", (size, axis), to_target) for axis in ("X", "Y")]
    after(paint, call("Canvas", "K2_DrawTexture", self=(drawing, "Canvas"), RenderTexture=tile_texture,
                      ScreenPosition=vector2(*top_left), ScreenSize=vector2(*draw_size),
                      CoordinatePosition="(X=0,Y=0)", CoordinateSize="(X=1,Y=1)",
                      Rotation=value(WIDGET, "GetRenderTransformAngle", self=tile), PivotPoint="(X=.5,Y=.5)"))
    source = after((tiles, "Completed"), call(RENDERING, "EndDrawCanvasToRenderTarget", Context=(drawing, "Context")))
    source = after(source, call("MaterialInstanceDynamic", "SetTextureParameterValue", self=(material, "ReturnValue"),
                                ParameterName="MapName", Value=target_ref))
    visibility(visibility(visibility(source, get("TileLayer"), False), get("MapBacking"), False), parchment, True)

    graph, source = start("SetCryptMapLocation")
    args = source[0]
    source, _ = branch(source, get("AtlasReady"))
    coords = call(MATH, "BreakVector", InVec=(args, "Location"))
    extent = call(MATH, "BreakVector2D", InVec=(args, "Extent"))
    half_world = WORLD_SIZE / 2
    side = value(MATH, "FMin", A=(extent, "X"), B=(extent, "Y"))
    px = math("Multiply", (coords, "Y"), MAP_SCALE)
    py = math("Multiply", (coords, "X"), -MAP_SCALE)
    mini, full = branch(source, get("IsMiniMap"))
    mini = native_zoom(mini, get, store, branch, join, after, value, call, MINI_ZOOM)
    zoom = math("Multiply", side, math("Divide", get("NativeZoom"), WORLD_SIZE * MAP_SCALE))
    overview_scale = math("Divide", side, ATLAS_SIZE)

    def place_atlas(source, scale, x, y):
        source = after(source, call(WIDGET, "SetRenderScale", self=get("Atlas"), Scale=vector2(scale, scale)))
        return move(source, get("Atlas"), x, y)

    mini = place_atlas(mini, zoom, math("Multiply", math("Add", px, ATLAS_SIZE / 2), math("Multiply", zoom, -1)),
                       math("Multiply", math("Add", py, ATLAS_SIZE / 2), math("Multiply", zoom, -1)))
    mini = move(mini, get("PlayerPointer"), 0, 0)
    start_offset = math("Multiply", side, -.5)
    full = place_atlas(full, overview_scale, start_offset, start_offset)
    full = move(full, get("PlayerPointer"), math("Multiply", px, overview_scale), math("Multiply", py, overview_scale))

    def in_world(axis):
        return value(MATH, "InRange_FloatFloat", Value=(coords, axis), Min=-half_world, Max=half_world,
                     InclusiveMin="true", InclusiveMax="false")

    inside, outside = branch(join(mini, full), value(MATH, "BooleanAND", A=in_world("X"), B=in_world("Y")))
    outside = visibility(outside, get("PlayerPointer"), False)
    outside = store(outside, "CurrentOwner", -1)
    outside = store(outside, "CryptModuleLabel", get("MapFloorLabel"))
    outside_mini, _ = branch(outside, get("IsMiniMap"))
    visibility(outside_mini, get("Atlas"), False)
    inside = visibility(inside, get("Atlas"), True)
    _, inside = branch(inside, get("RuinsOverlay"))
    inside = visibility(inside, get("PlayerPointer"), True)

    def grid_coord(axis):
        return value(MATH, "FFloor", A=math("Divide", math("Add", (coords, axis), half_world), PITCH))

    cell = math("Add", grid_coord("X"), math("Multiply", grid_coord("Y"), GRID, "Int"), "Int")
    owner = item(get("CellOwners"), cell)
    changed, _ = branch(inside, math("NotEqual", owner, get("CurrentOwner"), "Int"))
    changed = store(changed, "CurrentOwner", owner)
    owner_fields = parse(item(get("OwnerRows"), get("CurrentOwner")), "|")
    rec = parse(item(owner_fields, 0), ":")
    module_id = item(rec, 3)
    module_data = root / "research/evidence/map-generation-audit-20261107/Module-assets.json"
    names = {
        row["data"]["Name"]: row["data"]["Properties"]["Name"]
        for row in json.loads(module_data.read_text(encoding="utf-8-sig"))
        if row["data"]["Properties"].get("ModuleType[1]") in (1, 6)
    }
    lookup_ids = parse("|".join(names), "|")
    lookup = value(ARRAY, "Array_Find", TargetArray=lookup_ids, ItemToFind=module_id)
    named, unknown = branch(changed, math("GreaterEqual", lookup, 0, "Int"))
    store(unknown, "CryptModuleLabel", get("MapFloorLabel"))

    def local_field(field):
        return item(parse("|".join(record[field] for record in names.values()), "|"), lookup)

    localized = call(TEXT, "FindTextInLocalizationTable", Namespace=local_field("Namespace"),
                     Key=local_field("Key"), SourceString=local_field("SourceString"))
    translated, untranslated = branch(named, (localized, "ReturnValue"))
    store(translated, "CryptModuleLabel", (localized, "OutText"))
    fallback_names = [re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", key.removeprefix(
        "Id_DungeonModule_").removeprefix("Crypt_").removeprefix("Inferno_")).replace("_", " ") for key in names]
    fallback = item(parse("|".join(fallback_names), "|"), lookup)
    store(untranslated, "CryptModuleLabel", value(TEXT, "Conv_StringToText", InString=fallback))

    graph, source = start("SetCryptMapHeading")
    after(source, call(WIDGET, "SetRenderTransformAngle", self=get("PlayerPointer"), Angle=(source[0], "Yaw")))
    assert L.compile_blueprint(widget)
    assert u.EditorAssetLibrary.save_loaded_asset(widget)
    return L.generated_class(widget)
