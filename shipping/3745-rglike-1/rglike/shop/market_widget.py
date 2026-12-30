"""Author the rest-stop merchant overlay. The manager owns inventory and settlement."""
from ue_input.author_input import Graph, function
from shop import ledger_grid

ASSET_NAME = "WBP_DNDRglMarket"
ASSET_PATH = "/Game/DNDLocal/LowerFloor/" + ASSET_NAME
ASSETS = (ASSET_PATH,)
BAG_ITEM = "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/v2_WB_BagItem.v2_WB_BagItem_C"
UMG = "/Script/UMG.WidgetBlueprintLibrary"
WIDGET = "/Script/UMG.Widget"
SYSTEM = "KismetSystemLibrary"
FIELDS = ("Total", "Hint")
BUTTONS = {"BuyTab": 1, "SellTab": 2, "SellConfirm": 4, "ClearList": 5,
           **{f"Remove{i+1}": 11 + i for i in ledger_grid.SLOTS}}


def _layout(u, tool, bp):
    from ue_ui.art import texture
    from ue_ui.author_ui import GOLD, TRANSPARENT, HOVER_TINT, PRESSED_TINT

    plate = texture(u, "HeraldPlate")
    vis = u.SlateVisibility
    child = vis.SELF_HIT_TEST_INVISIBLE
    matte = (.004, .003, .003, 1)
    leather = (.041, .019, .011, 1)
    width, height = 672, 850

    def add(cls, name, parent=None, rect=None, *, variable=False, visibility=None):
        item = tool.call_method("AddWidget", (bp, cls, name, parent, -1))
        w = item.widget
        assert w, name
        if rect is not None:
            x, y, dx, dy = rect
            item.slot.set_anchors(u.Anchors(u.Vector2D(), u.Vector2D()))
            item.slot.set_alignment(u.Vector2D())
            item.slot.set_position(u.Vector2D(x, y))
            item.slot.set_size(u.Vector2D(dx, dy))
        if variable:
            tool.call_method("ToggleWidgetAsVariable", (bp, w, True))
        w.set_visibility(vis.HIT_TEST_INVISIBLE if visibility is None else visibility)
        return w

    def fill(w, x=0, y=0, right=1, bottom=1):
        w.slot.set_anchors(u.Anchors(u.Vector2D(x, y), u.Vector2D(right, bottom)))
        w.slot.set_alignment(u.Vector2D())
        w.slot.set_offsets(u.Margin(0, 0, 0, 0))
        return w

    def box(parent, name, rect, color, **kw):
        w = add(u.Border, name, parent, rect, **kw)
        w.set_brush_color(u.LinearColor(*color))
        return w

    def plate_image(parent, name):
        w = add(u.Image, name, parent)
        lib = u.get_default_object(u.load_class(None, "/Script/UMG.WidgetBlueprintLibrary"))
        brush = lib.call_method("MakeBrushFromTexture", (plate, 180, 60))
        brush.set_editor_property("draw_as", u.SlateBrushDrawType.BOX)
        brush.set_editor_property("margin", u.Margin(.105, .25, .105, .25))
        w.set_brush(brush)
        return w

    def label(parent, name, rect, text, size, color, *, dynamic=False, left=False):
        w = add(u.TextBlock, name, parent, rect, variable=dynamic)
        w.set_text(text)
        font = w.get_editor_property("font")
        font.set_editor_property("size", size)
        w.set_font(font)
        w.set_editor_property("justification", u.TextJustify.LEFT if left else u.TextJustify.CENTER)
        w.set_color_and_opacity(u.SlateColor(u.LinearColor(*color)))
        w.set_shadow_color_and_opacity(u.LinearColor(.004, .002, .001, .98))
        w.set_shadow_offset(u.Vector2D(1, 1.5))
        w.set_clipping(u.WidgetClipping.CLIP_TO_BOUNDS)
        w.set_text_overflow_policy(u.TextOverflowPolicy.ELLIPSIS)
        return w

    def button(parent, name, rect, shield=False):
        w = add(u.Button, name, parent, rect, variable=not shield, visibility=vis.VISIBLE)
        style = u.ButtonStyle()
        for state, tint in zip(("normal", "hovered", "pressed"), (TRANSPARENT, HOVER_TINT, PRESSED_TINT)):
            brush = u.SlateBrush()
            brush.set_editor_property("draw_as", u.SlateBrushDrawType.IMAGE)
            brush.set_editor_property("tint_color", u.SlateColor(u.LinearColor(*(TRANSPARENT if shield else tint))))
            style.set_editor_property(state, brush)
        w.set_style(style)
        w.set_editor_property("is_focusable", False)
        w.set_click_method(u.ButtonClickMethod.DOWN_AND_UP)
        return w

    def canvas(parent, name, dx, dy):
        scale = fill(add(u.ScaleBox, name + "Scale", parent, visibility=child))
        scale.set_stretch(u.Stretch.SCALE_TO_FIT)
        size = add(u.SizeBox, name + "Size", scale, visibility=child)
        size.slot.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        size.slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        size.set_width_override(dx)
        size.set_height_override(dy)
        return add(u.CanvasPanel, name, size, visibility=child)

    root = next((i.widget for i in tool.call_method("GetWidgets", (bp,)).widgets if not i.parent), None)
    if root is None:
        root = add(u.CanvasPanel, "MarketRoot")
    root.set_visibility(child)
    # Keep the hit shield outside the fitted content, including letterbox margins.
    sheet = fill(add(u.CanvasPanel, "SellSheet", root, variable=True, visibility=vis.COLLAPSED), y=.08)
    fill(box(sheet, "SellMatte", None, matte))
    backdrop = fill(add(u.Image, "SaleBackground", sheet, variable=True, visibility=vis.COLLAPSED))
    backdrop.set_opacity(.7)
    fill(button(sheet, "SellShield", None, shield=True))
    body = canvas(sheet, "Ledger", width, height)
    ledger_grid.layout(u, body, add, fill, box, button, label)

    for index, (name, text) in enumerate((("BuyTab", "购买"), ("SellTab", "出售"))):
        tab = fill(add(u.CanvasPanel, name + "Pane", root, visibility=child),
                   index * .5, 0, (index + 1) * .5, .08)
        fill(box(tab, name + "Base", None, leather))
        fill(plate_image(tab, name + "Plate"))
        fill(box(tab, name + "Active", None, GOLD, variable=True,
                 visibility=vis.COLLAPSED if index else vis.HIT_TEST_INVISIBLE), .11, .89, .89, .94)
        title = canvas(tab, name + "Title", 260, 60)
        label(title, name + "Text", (0, 10, 260, 43), text, 21, GOLD)
        fill(button(tab, name, None))


def _render(bp):
    g = function(bp, "RglMarketRender")
    sell, buy = g.branch(g.entry(), g.get("RglMarketSelling"))
    for name, when_selling, when_buying in (
        ("SellSheet", "SelfHitTestInvisible", "Collapsed"),
        ("SellTabActive", "HitTestInvisible", "Collapsed"),
        ("BuyTabActive", "Collapsed", "HitTestInvisible"),
    ):
        sell = g.run(sell, "/Script/UMG.Widget", "SetVisibility", self=g.get(name), InVisibility=when_selling)
        buy = g.run(buy, "/Script/UMG.Widget", "SetVisibility", self=g.get(name), InVisibility=when_buying)
    g.run(_forget(g, buy), "KismetArrayLibrary", "Array_Clear", TargetArray=g.get("RglMarketItems"))
    sell = ledger_grid.paint(g, bp, ledger_grid.artwork(g, sell))
    for field in FIELDS:
        text = g.value("KismetTextLibrary", "Conv_StringToText", InString=g.get("RglMarket" + field))
        sell = g.run(sell, "/Script/UMG.TextBlock", "SetText", self=g.get("Market" + field), InText=text)


def _buttons(u, tool, bp):
    g = Graph(bp, "EventGraph")
    for name, action in BUTTONS.items():
        before = {n.get_path_name() for n in g.editor.list_all_nodes()}
        assert tool.call_method("BindToEventProperty", (bp, "OnClicked", name, u.Button.static_class())), name
        event, = [n for n in g.editor.list_all_nodes() if n.get_path_name() not in before]
        assert "ComponentBoundEvent" in event.get_class().get_name(), name
        flow, _ = g.branch((event, "then"), g.integer(g.get("RglMarketAction"), "0"))
        selling, buying = g.branch(flow, g.get("RglMarketSelling"))
        flow = buying if action == 2 else selling
        if action >= 11:
            size = g.value("KismetArrayLibrary", "Array_Length", TargetArray=g.get("RglMarketTiles"))
            flow, _ = g.branch(flow, g.value("KismetMathLibrary", "Greater_IntInt", A=size, B=str(action-11)))
        g.set(flow, "RglMarketAction", str(action))


def _forget(g, flow):
    # Never clear the public result here. The manager may consume it next tick.
    for field in ("PressedItem", "Match", "LockedDrag", "MouseHeld", "HoverItem"):
        flow = g.set(flow, "RglMarket" + field)
    return g.set(flow, "RglMarketRefreshAt", "0")


def _refresh_items(g, flow):
    """Cache only local instances, including pooled slots that may be reused."""
    flow = g.run(flow, "KismetArrayLibrary", "Array_Clear", TargetArray=g.get("RglMarketItems"))
    now = g.value("GameplayStatics", "GetRealTimeSeconds")
    flow = g.set(flow, "RglMarketRefreshAt", g.value("KismetMathLibrary", "Add_DoubleDouble", A=now, B="1"))
    item_class = g.get("RglMarketItemClass")
    ready, load = g.branch(flow, g.value(SYSTEM, "IsValidClass", Class=item_class))
    path = g.value(SYSTEM, "MakeSoftClassPath", PathString=BAG_ITEM)
    soft = g.value(SYSTEM, "Conv_SoftClassPathToSoftClassRef", SoftClassPath=path)
    node = g.call(SYSTEM, "LoadClassAsset_Blocking", AssetClass=soft)
    load = g.run(g.after(load, node), SYSTEM, "SetClassPropertyByName", Object=g.actor_self(),
                 PropertyName="RglMarketItemClass", Value=(node, "ReturnValue"))
    flow, failed = g.branch(g.join(ready, load), g.value(SYSTEM, "IsValidClass", Class=item_class))
    found = g.call(UMG, "GetAllWidgetsOfClass", WidgetClass=item_class, TopLevelOnly="false")
    loop = g.editor.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    g.wire(loop, "Array", (found, "FoundWidgets"))
    g.wire(loop, "Exec", g.after(flow, found))
    item = loop, "Array Element"
    row, _ = g.branch((loop, "LoopBody"), g.valid(item))
    owner = g.value(WIDGET, "GetOwningPlayer")
    row, _ = g.branch(row, g.valid(owner))
    row, _ = g.branch(row, g.same(owner, g.value(WIDGET, "GetOwningPlayer", self=item)))
    g.run(row, "KismetArrayLibrary", "Array_Add", TargetArray=g.get("RglMarketItems"), NewItem=item)
    return g.join((loop, "Completed"), failed)


def _inside(g, flow, item):
    # GetMousePositionOnPlatform is impure. Both operands use desktop coordinates.
    cursor = g.call("/Script/UMG.WidgetLayoutLibrary", "GetMousePositionOnPlatform")
    hit = g.value("/Script/UMG.SlateBlueprintLibrary", "IsUnderLocation",
                  Geometry=g.value(WIDGET, "GetCachedGeometry", self=item),
                  AbsoluteCoordinate=(cursor, "ReturnValue"))
    return g.branch(g.after(flow, cursor), hit)


def _find_item(g, flow, payload=None, *, cached=False):
    if cached:
        due, current = g.branch(flow, g.value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                A=g.value("GameplayStatics", "GetRealTimeSeconds"), B=g.get("RglMarketRefreshAt")))
        flow = g.join(_refresh_items(g, due), current)
    else:
        flow = _refresh_items(g, flow)
    flow = g.set(flow, "RglMarketMatches", "0")
    flow = g.set(flow, "RglMarketMatch")
    loop = g.editor.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    g.wire(loop, "Array", g.get("RglMarketItems"))
    g.wire(loop, "Exec", flow)
    item = loop, "Array Element"
    row, _ = g.branch((loop, "LoopBody"), g.valid(item))
    if payload is None:
        row, _ = g.branch(row, g.value(WIDGET, "IsHovered", self=item))
        row, _ = g.branch(row, g.value(WIDGET, "IsVisible", self=item))
    else:
        row, _ = g.branch(row, g.same(item, payload))
    owner = g.value(WIDGET, "GetOwningPlayer")
    row, _ = g.branch(row, g.valid(owner))
    row, _ = g.branch(row, g.same(owner, g.value(WIDGET, "GetOwningPlayer", self=item)))
    row = g.set(row, "RglMarketMatch", item)
    g.set(row, "RglMarketMatches", g.value("KismetMathLibrary", "Add_IntInt",
                                         A=g.get("RglMarketMatches"), B="1"))
    return g.branch((loop, "Completed"), g.integer(g.get("RglMarketMatches"), "1"))


def _sample_hover(g, flow):
    # One frame of evidence only. Do not retain the last non-empty hover.
    flow = g.set(flow, "RglMarketHoverItem")
    one, _ = _find_item(g, flow, cached=True)
    one, _ = _inside(g, one, g.get("RglMarketMatch"))
    one = g.set(one, "RglMarketHoverFrame", g.value(SYSTEM, "GetFrameCount"))
    g.set(one, "RglMarketHoverItem", g.get("RglMarketMatch"))


def _lock_drag(g, fresh, operation):
    # A native click, including an ambiguous one, always takes precedence.
    # A consumed click has no PlayerController key edge. In that case require
    # consecutive Slate samples inside the same item, before and at drag start.
    fresh = g.set(fresh, "RglMarketLockedDrag", operation)
    _, fallback = g.branch(fresh, g.get("RglMarketMouseHeld"))
    item = g.get("RglMarketHoverItem")
    fallback, _ = g.branch(fallback, g.valid(item))
    age = g.value("KismetMathLibrary", "Subtract_Int64Int64",
                  A=g.value(SYSTEM, "GetFrameCount"), B=g.get("RglMarketHoverFrame"))
    fallback, _ = g.branch(fallback, g.value("KismetMathLibrary", "EqualEqual_Int64Int64", A=age, B="1"))
    fallback, _ = g.branch(fallback, g.same(g.value(WIDGET, "GetOwningPlayer"),
                                           g.value(WIDGET, "GetOwningPlayer", self=item)))
    fallback, _ = _inside(g, fallback, item)
    g.set(fallback, "RglMarketPressedItem", item)


def _track(u, bp):
    g = Graph(bp, "EventGraph")
    tick = g.editor.find_event_node("Tick") or u.BlueprintEditorLibrary.add_event_override(
        bp, "Tick", u.IntPoint(0, 0))
    assert tick
    sell, _ = g.branch((tick, "then"), g.get("RglMarketSelling"))
    sell, _ = g.branch(sell, g.integer(g.get("RglMarketAction"), "0"))
    operation = g.value(UMG, "GetDragDroppingContent")
    dragging, idle = g.branch(sell, g.valid(operation))
    # Never retarget as the cursor passes over other bag items during a drag.
    prior, fresh = g.branch(dragging, g.valid(g.get("RglMarketLockedDrag")))
    _, changed = g.branch(prior, g.same(operation, g.get("RglMarketLockedDrag")))
    _forget(g, changed)
    _lock_drag(g, fresh, operation)

    pc = g.value(WIDGET, "GetOwningPlayer")
    idle, _ = g.branch(idle, g.valid(pc))
    ended, idle = g.branch(idle, g.valid(g.get("RglMarketLockedDrag")))
    idle = g.join(_forget(g, ended), idle)
    down, up = g.branch(idle, g.value("PlayerController", "IsInputKeyDown", self=pc, Key="LeftMouseButton"))
    released, observing = g.branch(up, g.get("RglMarketMouseHeld"))
    _forget(g, released)
    _sample_hover(g, observing)
    held, pressed = g.branch(down, g.get("RglMarketMouseHeld"))
    repeated, _ = g.branch(held, g.value("PlayerController", "WasInputKeyJustPressed",
                                       self=pc, Key="LeftMouseButton"))
    pressed = g.set(g.join(pressed, repeated), "RglMarketMouseHeld", "true")
    pressed = g.set(pressed, "RglMarketPressedItem")
    unique, _ = _find_item(g, pressed)
    g.set(unique, "RglMarketPressedItem", g.get("RglMarketMatch"))


def _origin(g, flow, operation):
    # Only publish the source of this exact operation. An item payload can
    # identify a fast drag even when Slate consumed the player's input.
    flow = g.set(flow, "RglMarketOrigin")
    payload = g.get("Payload", "/Script/UMG.DragDropOperation", operation)
    has_payload, absent = g.branch(flow, g.valid(payload))
    exact, unrelated = _find_item(g, has_payload, payload)
    pressed = g.get("RglMarketPressedItem")
    locked, unobserved = g.branch(g.join(absent, unrelated), g.same(operation, g.get("RglMarketLockedDrag")))
    locked, invalid = g.branch(locked, g.valid(pressed))
    name = lambda obj: g.value(SYSTEM, "GetObjectName", Object=obj)
    locked = g.set(locked, "RglMarketOrigin", name(pressed))
    exact = g.set(exact, "RglMarketOrigin", name(g.get("RglMarketMatch")))
    return _forget(g, g.join(exact, locked, invalid, unobserved))


def _drop(u, bp):
    assert u.BlueprintEditorLibrary.add_function_override(bp, "OnDrop")
    g = Graph(bp, "OnDrop")
    result, = [n for n in g.editor.list_all_nodes() if "FunctionResult" in n.get_class().get_name()]
    g.pin(*g.entry(), output=True).break_pin_links()
    g.pin(result, "ReturnValue").break_pin_links()
    g.pin(result, "execute").break_pin_links()
    selling, buying = g.branch(g.entry(), g.get("RglMarketSelling"))
    passthrough = g.editor.add_return_node()
    g.after(buying, passthrough)
    g.wire(passthrough, "ReturnValue", "false")
    # Never overwrite an unconsumed operation. Even rejected drops are handled
    # on this sheet so they cannot fall through to the world-drop handler.
    operation = g.entry()[0], "Operation"
    idle, busy = g.branch(selling, g.integer(g.get("RglMarketAction"), "0"))
    accept, invalid = g.branch(idle, g.valid(operation))
    accept = ledger_grid.drop_cell(g, accept)
    accept = _origin(g, accept, operation)
    accept = g.set(accept, "RglMarketDrag", operation)
    accept = g.set(accept, "RglMarketAction", "3")
    g.after(g.join(accept, _forget(g, g.join(invalid, busy))), result)
    g.wire(result, "ReturnValue", "true")


def build_widget(save=True):
    import unreal as u
    lib = u.BlueprintEditorLibrary
    if u.EditorAssetLibrary.does_asset_exist(ASSET_PATH):
        return lib.generated_class(u.EditorAssetLibrary.load_asset(ASSET_PATH))
    tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
    bp = tool.call_method("CreateWidgetBlueprint", (*ASSET_PATH.rsplit("/", 1), u.UserWidget))
    assert bp, ASSET_PATH
    _layout(u, tool, bp)
    basic = lib.get_basic_type_by_name
    fields = {"Action": basic("int"), "Selling": basic("bool"),
              "DropCell": basic("int"), "ArtReady": basic("bool"),
              "Tiles": lib.get_array_type(basic("string")),
              "Drag": lib.get_object_reference_type(u.DragDropOperation),
              "Origin": basic("string"), "MouseHeld": basic("bool"), "Matches": basic("int"),
              "ItemClass": lib.get_class_reference_type(u.UserWidget),
              "Items": lib.get_array_type(lib.get_object_reference_type(u.UserWidget)),
              "RefreshAt": basic("real"), "HoverFrame": basic("int64"),
              "HoverItem": lib.get_object_reference_type(u.UserWidget),
              "PressedItem": lib.get_object_reference_type(u.UserWidget),
              "Match": lib.get_object_reference_type(u.UserWidget),
              "LockedDrag": lib.get_object_reference_type(u.DragDropOperation),
              **{field: basic("string") for field in FIELDS}}
    for field, kind in fields.items():
        assert lib.add_member_variable(bp, "RglMarket" + field, kind), field
    assert lib.compile_blueprint(bp)
    ledger_grid.define_tile(u, bp)
    assert lib.compile_blueprint(bp)
    _render(bp)
    _buttons(u, tool, bp)
    _track(u, bp)
    _drop(u, bp)
    assert lib.compile_blueprint(bp)
    generated = lib.generated_class(bp)
    default = u.get_default_object(generated)
    default.set_editor_property("is_focusable", False)
    default.set_editor_property("visibility", u.SlateVisibility.SELF_HIT_TEST_INVISIBLE)
    if save:
        assert u.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False)
    return generated
