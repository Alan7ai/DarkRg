"""Build the marker layer once per map binding, independent of room streaming."""

import unreal as u

EXIT_LIMIT = 50  # 25 room owners with at most one assigned portal and one stair each.
ICON_SIDE = 480 * .0835  # 48px map textures, native icon bake uses 10 world cm per px.
ICON_ROOT = "/Game/DungeonCrawler/UI/Resources/Minimap/Resources/"
TEXTURES = {
    "blue": "T_MinimapIcon_PedestalPortal_Solo",
    "red": "T_MinimapIcon_PedestalPortal_Down_Solo",
    "escape": "T_MinimapIcon_FixedStairEscape",
    "down": "T_MinimapIcon_FixedStairDown",
}
COLLECTION = ("/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/MiniMap/"
              "MiniMapMaterialParameterCollection.MiniMapMaterialParameterCollection")
ARRAY = "KismetArrayLibrary"
MATH = "KismetMathLibrary"
STR = "KismetStringLibrary"
SYS = "KismetSystemLibrary"


def configure_icons(source, graph, get, store, branch, after, value, call, wire, foreach, item,
                    math, parse, vector2, visibility, load_asset, atlas_size, scale):
    rows = source[0], "Rows"
    source = store(source, "ExitCount", 0)
    for field in ("ExitIcons", "ExitKeys"):
        source = after(source, call(ARRAY, "Array_Clear", TargetArray=get(field)))
    for index in range(EXIT_LIMIT):
        icon = get(f"ExitIcon{index}")
        source = visibility(source, icon, False)
        source = after(source, call(ARRAY, "Array_Add", TargetArray=get("ExitIcons"), NewItem=icon))

    # Skip the four header fields. The manager validates the entire identity
    # before exposing any rows. Positions already include actor and room yaw.
    loop = foreach(source, rows)
    edge, _ = branch((loop, "LoopBody"), math("GreaterEqual", (loop, "Array Index"), 4, "Int"))
    edge, _ = branch(edge, math("Less", get("ExitCount"), EXIT_LIMIT, "Int"))
    fields = get("RowFields")
    edge = store(edge, "RowFields", parse((loop, "Array Element"), "|"))
    edge, _ = branch(edge, math("EqualEqual", value(ARRAY, "Array_Length", TargetArray=fields), 4, "Int"))
    edge, _ = branch(edge, value(STR, "EqualEqual_StrStr", A=item(fields, 0), B=get("ExitFloor")))
    _, edge = branch(edge, value(ARRAY, "Array_Contains", TargetArray=get("ExitKeys"), ItemToFind=(loop, "Array Element")))
    coords = []
    for index in (2, 3):
        raw = item(fields, index)
        coord = value(STR, "Conv_StringToInt", InString=raw)
        canonical = value(STR, "Conv_IntToString", InInt=coord)
        edge, _ = branch(edge, value(STR, "EqualEqual_StrStr", A=raw, B=canonical))
        edge, _ = branch(edge, value(MATH, "InRange_IntInt", Value=coord, Min=-8000, Max=8000,
                                     InclusiveMin="true", InclusiveMax="true"))
        # A promotable multiply inherits the first connected pin's type.
        # Convert before wiring the fractional world-to-map scale.
        coords.append(value(MATH, "Conv_IntToDouble", InInt=coord))
    icon = item(get("ExitIcons"), get("ExitCount"))
    slot = value("/Script/UMG.WidgetLayoutLibrary", "SlotAsCanvasSlot", Widget=icon)
    x = math("Add", atlas_size / 2, math("Multiply", coords[1], scale))
    y = math("Subtract", atlas_size / 2, math("Multiply", coords[0], scale))
    edge = after(edge, call("/Script/UMG.CanvasPanelSlot", "SetPosition", self=slot, InPosition=vector2(x, y)))
    placed = call(ARRAY, "Array_Add", TargetArray=get("ExitKeys"), NewItem=(loop, "Array Element"))
    for kind, texture in TEXTURES.items():
        use, edge = branch(edge, value(STR, "EqualEqual_StrStr", A=item(fields, 1), B=kind))
        brush = call("/Script/UMG.Image", "SetBrushFromSoftTexture", self=icon,
                     SoftTexture=f"{ICON_ROOT}{texture}.{texture}", bMatchSize="false")
        source = after(after(use, brush), placed)
    source = visibility(source, icon, True)
    store(source, "ExitCount", math("Add", get("ExitCount"), 1, "Int"))

    # The first floor keeps the original native minimap, including any
    # changes to its zoom. Load the collection once and sample it on update.
    edge, _ = branch((loop, "Completed"), value(MATH, "BooleanAND", A=get("IsMiniMap"), B=get("RuinsOverlay")))
    collection = load_asset(COLLECTION)
    edge, _ = branch(after(edge, collection), value(SYS, "IsValid", Object=(collection, "ReturnValue")))
    actions = [name for name in graph.list_available_nodes([]) if str(name).lower().rsplit("|", 1)[-1]
               in ("getareferencetoself", "self-reference", "selfreference")]
    assert len(actions) == 1, actions
    this = graph.create_node_from_name(actions[0], u.Vector2D(), [])
    out, = u.BlueprintEditorLibrary.list_output_pins(this)
    after(edge, call(SYS, "SetObjectPropertyByName", Object=(this, str(out.get_pin_name())),
                     PropertyName="MiniCollection", Value=(collection, "ReturnValue")))


def native_zoom(source, get, store, branch, join, after, value, call, default):
    use, fallback = branch(source, value(MATH, "BooleanAND", A=get("RuinsOverlay"),
                                         B=value(SYS, "IsValid", Object=get("MiniCollection"))))
    read = call("KismetMaterialLibrary", "GetScalarParameterValue",
                Collection=get("MiniCollection"), ParameterName="Zoom")
    if any(str(p.get_pin_name()) == "execute" for p in u.BlueprintEditorLibrary.list_input_pins(read)):
        use = after(use, read)
    valid, bad = branch(use, value(MATH, "Greater_DoubleDouble", A=(read, "ReturnValue"), B=.001))
    native = store(valid, "NativeZoom", value(MATH, "Divide_DoubleDouble", A=1, B=(read, "ReturnValue")))
    return join(native, store(join(fallback, bad), "NativeZoom", default))
