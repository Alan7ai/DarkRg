"""Author the single-room surface mounted by the game's existing map HUD."""

WIDGET_NAME = "WBP_DNDRglRoomMap"
ASSET_PATH = f"/Game/DNDLocal/LowerFloor/{WIDGET_NAME}"
PLAYER_ICON = "/Game/DungeonCrawler/UI/Resources/MiniMap/Resources/UserMarker.UserMarker"
ROOM_SIDE = 3200
OVERVIEW_TILE_FRACTION = .0835 * ROOM_SIDE / 300


def populate_widgets(u, tool, blueprint):
    def add(widget_type, name, parent=None, size=None):
        result = tool.call_method("AddWidget", (blueprint, widget_type, name, parent, -1))
        widget = result.widget
        assert widget, name
        widget.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        if size is not None:
            midpoint = u.Vector2D(.5, .5)
            result.slot.set_anchors(u.Anchors(midpoint, midpoint))
            result.slot.set_alignment(midpoint)
            result.slot.set_position(u.Vector2D())
            result.slot.set_size(u.Vector2D(*size))
            widget.set_visibility(u.SlateVisibility.COLLAPSED)
            tool.call_method("ToggleWidgetAsVariable", (blueprint, widget, True))
        return widget

    canvas = next((item.widget for item in tool.call_method("GetWidgets", (blueprint,)).widgets
                   if not item.parent), None)
    if canvas is None:
        canvas = add(u.CanvasPanel, "RoomMapCanvas")
    canvas.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
    canvas.set_clipping(u.WidgetClipping.CLIP_TO_BOUNDS_ALWAYS)
    tile = add(u.Image, "RoomTile", canvas, (0, 0))
    tile.set_render_transform_pivot(u.Vector2D(.5, .5))
    pointer = add(u.Image, "PlayerPointer", canvas, (28, 36))
    pointer.set_render_transform_pivot(u.Vector2D(.5, .5))
    pointer.slot.set_z_order(1)


def populate_graphs(u, blueprint):
    from ue_ui.author_ui import FunctionGraph, IMAGE, MATH, SYSTEM, WIDGET

    library = u.BlueprintEditorLibrary
    boolean = library.get_basic_type_by_name("bool")
    text = library.get_basic_type_by_name("text")
    real = library.get_basic_type_by_name("real")
    vector = library.get_struct_type(u.Vector.static_struct())
    vector2 = library.get_struct_type(u.Vector2D.static_struct())
    for name, kind in (("AtlasReady", boolean), ("PointerReady", boolean), ("IsMiniMap", boolean),
                       ("CryptModuleLabel", text), ("MapOrigin", vector)):
        assert library.add_member_variable(blueprint, name, kind), name
    for name, params in {
        "ConfigureRglRoomMap": (("Texture", library.get_object_reference_type(u.Object)),
                                ("Origin", vector), ("Label", text), ("Mini", boolean)),
        "SetCryptMapLocation": (("Location", vector), ("Extent", vector2)),
        "SetCryptMapHeading": (("Yaw", real),),
    }.items():
        library.add_function_graph(blueprint, name)
        editor = u.BlueprintGraphEditor.get_graph_editor_by_name(blueprint, name)
        for arg, kind in params:
            editor.add_graph_input_parameter(arg, kind)

    graph = FunctionGraph(blueprint, "ConfigureRglRoomMap")
    source = graph.show(graph.show(graph.start, "RoomTile", False), "PlayerPointer", False)
    source = graph.store(source, "AtlasReady", "false")
    source = graph.store(source, "PointerReady", "false")
    texture = graph.argument("Texture")
    source, _ = graph.branch(source, graph.value(SYSTEM, "IsValid", Object=texture))
    for name, arg in (("IsMiniMap", "Mini"), ("MapOrigin", "Origin"), ("CryptModuleLabel", "Label")):
        source = graph.store(source, name, graph.argument(arg))
    paint = graph.call(IMAGE, "SetBrushResourceObject", self=graph.read("RoomTile"), ResourceObject=texture)
    source = graph.store(graph.after(source, paint), "AtlasReady", "true")
    soft_path = graph.value(SYSTEM, "MakeSoftObjectPath", PathString=PLAYER_ICON)
    pointer = graph.call(SYSTEM, "LoadAsset_Blocking", Asset=graph.value(
        SYSTEM, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft_path))
    icon = pointer, "ReturnValue"
    source, _ = graph.branch(graph.after(source, pointer), graph.value(SYSTEM, "IsValid", Object=icon))
    paint = graph.call(IMAGE, "SetBrushResourceObject", self=graph.read("PlayerPointer"), ResourceObject=icon)
    graph.store(graph.after(source, paint), "PointerReady", "true")

    graph = FunctionGraph(blueprint, "SetCryptMapLocation")
    extent = graph.call(MATH, "BreakVector2D", InVec=graph.argument("Extent"))
    side = graph.value(MATH, "FMin", A=(extent, "X"), B=(extent, "Y"))
    sized = graph.value(MATH, "Greater_DoubleDouble", A=side, B="1")
    source, unavailable = graph.branch(graph.start, graph.both(graph.read("AtlasReady"), sized))
    graph.show(graph.show(unavailable, "RoomTile", False), "PlayerPointer", False)
    location = graph.value(MATH, "Subtract_VectorVector", A=graph.argument("Location"), B=graph.read("MapOrigin"))
    point = graph.call(MATH, "BreakVector", InVec=location)

    def math(op, a, b):
        return graph.value(MATH, f"{op}_DoubleDouble", A=a, B=b)

    def vector_value(x, y):
        return graph.value(MATH, "MakeVector2D", X=x, Y=y)

    # The mini surface is fitted to the native image area. Its entire extent
    # is one cell, with UE +Y to the right and UE +X toward the top.
    mini = graph.read("IsMiniMap")
    overview_side = math("Multiply", side, str(OVERVIEW_TILE_FRACTION))
    width, height = (graph.value(MATH, "SelectFloat", A=(extent, axis), B=overview_side, bPickA=mini)
                     for axis in ("X", "Y"))
    x = math("Multiply", (point, "Y"), math("Divide", width, str(ROOM_SIDE)))
    y = math("Multiply", (point, "X"), math("Divide", height, str(-ROOM_SIDE)))
    tile = graph.read("RoomTile")
    slot = graph.value("/Script/UMG.WidgetLayoutLibrary", "SlotAsCanvasSlot", Widget=tile)
    source = graph.after(source, graph.call("/Script/UMG.CanvasPanelSlot", "SetSize", self=slot,
                                           InSize=vector_value(width, height)))
    source = graph.show(source, "RoomTile", True)
    source = graph.after(source, graph.call(WIDGET, "SetRenderTranslation", self=graph.read("PlayerPointer"),
                                            Translation=vector_value(x, y)))
    in_room = graph.read("PointerReady")
    for axis in ("X", "Y"):
        in_room = graph.both(in_room, graph.value(MATH, "InRange_FloatFloat", Value=(point, axis),
                             Min=str(-ROOM_SIDE / 2), Max=str(ROOM_SIDE / 2),
                             InclusiveMin="true", InclusiveMax="false"))
    visible, hidden = graph.branch(source, in_room)
    graph.show(visible, "PlayerPointer", True)
    graph.show(hidden, "PlayerPointer", False)

    graph = FunctionGraph(blueprint, "SetCryptMapHeading")
    graph.after(graph.start, graph.call(WIDGET, "SetRenderTransformAngle", self=graph.read("PlayerPointer"),
                                        Angle=graph.argument("Yaw")))


def build_widget():
    import unreal as u

    library = u.BlueprintEditorLibrary
    editor = u.EditorAssetLibrary
    if editor.does_asset_exist(ASSET_PATH):
        return library.generated_class(editor.load_asset(ASSET_PATH))
    tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
    folder, name = ASSET_PATH.rsplit("/", 1)
    blueprint = tool.call_method("CreateWidgetBlueprint", (folder, name, u.UserWidget))
    assert blueprint, ASSET_PATH
    populate_widgets(u, tool, blueprint)
    populate_graphs(u, blueprint)
    assert library.compile_blueprint(blueprint)
    assert editor.save_loaded_asset(blueprint, only_if_is_dirty=False)
    return library.generated_class(blueprint)
