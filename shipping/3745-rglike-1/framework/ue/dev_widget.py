"""Author the local, keyboard-operated developer tools overlay."""

import unreal as u


ASSET_NAME = "WBP_DNDDevTools3745"
ASSET_PATH = f"/Game/DNDLocal/LowerFloor/{ASSET_NAME}"
ACTION_NAME = "IA_DNDDevF13745"
CONTEXT_NAME = "IMC_DNDDevF13745"
INPUT_FOLDER = ASSET_PATH.rsplit("/", 1)[0]
RGL_INPUT_ACTION = "IA_DNDRglDevF23745"
RGL_INPUT_CONTEXT = "IMC_DNDRglDevF23745"
RGL_WIDGET_NAME = "WBP_DNDRglDevTools3745"
RGL_WIDGET_PATH = f"{INPUT_FOLDER}/{RGL_WIDGET_NAME}"


def build_input(rgl=False):
    # Save before the manager authoring commandlet starts. UE's action menu
    # scans the asset registry once and skips incremental updates in commandlets.
    def create(name, kind):
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", kind)
        asset = u.AssetToolsHelpers.get_asset_tools().create_asset(name, INPUT_FOLDER, kind, factory)
        assert asset, name
        return asset

    action_name, context_name, shortcut = (
        (RGL_INPUT_ACTION, RGL_INPUT_CONTEXT, "F2") if rgl
        else (ACTION_NAME, CONTEXT_NAME, "F1")
    )
    action = create(action_name, u.InputAction)
    action.set_editor_property("value_type", u.InputActionValueType.BOOLEAN)
    action.set_editor_property("consume_input", True)
    action.set_editor_property("consumes_action_and_axis_mappings", True)
    # Include Triggered (also the initial frame), held frames and release.
    # The manager only runs the toggle on Started.
    action.set_editor_property("trigger_events_that_consume_legacy_keys", 31)
    assert u.EditorAssetLibrary.save_loaded_asset(action)
    mapping = create(context_name, u.InputMappingContext)
    key = u.Key()
    key.import_text(shortcut)
    mapping.map_key(action, key)
    assert u.EditorAssetLibrary.save_loaded_asset(mapping, only_if_is_dirty=False)
    u.log(f"3745 developer {shortcut} input action and mapping saved")


def build_widget(save=True, rgl=False):
    library = u.BlueprintEditorLibrary
    tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
    asset_path = RGL_WIDGET_PATH if rgl else ASSET_PATH
    folder, name = asset_path.rsplit("/", 1)
    widget = tool.call_method("CreateWidgetBlueprint", (folder, name, u.UserWidget))
    assert widget, asset_path

    def add(kind, name, parent=None, position=(0, 0), size=(0, 0),
            anchor=(0, 0), variable=False):
        item = tool.call_method("AddWidget", (widget, kind, name, parent, -1))
        if parent:
            corner = u.Vector2D(*anchor)
            item.slot.set_anchors(u.Anchors(corner, corner))
            item.slot.set_position(u.Vector2D(*position))
            item.slot.set_size(u.Vector2D(*size))
            item.slot.set_alignment(u.Vector2D())
        item.widget.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        if variable:
            tool.call_method("ToggleWidgetAsVariable", (widget, item.widget, True))
        return item.widget

    root = next((item.widget for item in tool.call_method("GetWidgets", (widget,)).widgets
                 if not item.parent), None)
    if not root:
        root = add(u.CanvasPanel, "ToolsCanvas")
    root.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)

    gold = (0.63, 0.43, 0.19, 1)
    muted_gold = (0.29, 0.19, 0.085, 1)
    background = (0.025, 0.023, 0.021, 1)
    row_background = (0.057, 0.050, 0.041, 1)
    title_color = (0.92, 0.83, 0.61, 1)
    text_color = (0.90, 0.88, 0.82, 1)
    secondary = (0.60, 0.57, 0.50, 1)
    enabled_color = (0.53, 0.87, 0.47, 1)

    def border(name, parent, position, size, color):
        control = add(u.Border, name, parent, position, size)
        control.set_brush_color(u.LinearColor(*color))
        return control

    def text(name, parent, position, size, caption, font_size, color, variable=False):
        control = add(u.TextBlock, name, parent, position, size, variable=variable)
        control.set_text(caption)
        font = control.get_editor_property("font")
        font.set_editor_property("size", font_size)
        control.set_font(font)
        control.set_color_and_opacity(u.SlateColor(u.LinearColor(*color)))
        return control

    # This placement avoids the HUD health bar and keeps the map clear.
    panel_height = 209 if rgl else 150
    expanded = add(u.CanvasPanel, "ExpandedPanel", root, (32, 0), (360, panel_height),
                   anchor=(0, 0.26), variable=True)
    border("PanelFrame", expanded, (0, 0), (360, panel_height), muted_gold)
    border("PanelBacking", expanded, (1, 1), (358, panel_height - 2), background)
    border("GoldAccent", expanded, (1, 1), (4, panel_height - 2), gold)
    text("PanelTitle", expanded, (18, 11), (212, 32), "开发者工具", 25, title_color)
    text("CloseShortcut", expanded, (238, 17), (108, 23), "Home  收起", 15, secondary)
    border("HeaderRule", expanded, (18, 46), (324, 1), muted_gold)
    border("GodRow", expanded, (18, 59), (324, 53), row_background)
    text("GodName", expanded, (31, 72), (114, 27), "无敌模式", 20, text_color)
    text("GodShortcut", expanded, (150, 75), (62, 23), "F1", 16, title_color, True)
    text("GodEnabled", expanded, (221, 72), (106, 27), "已开启", 20, enabled_color, True)
    text("GodDisabled", expanded, (221, 72), (106, 27), "已关闭", 20, secondary, True)
    if rgl:
        border("FatalRow", expanded, (18, 118), (324, 53), row_background)
        text("FatalName", expanded, (31, 131), (114, 27), "一击必杀", 20, text_color)
        text("FatalShortcut", expanded, (150, 134), (62, 23), "F2", 16, title_color, True)
        text("FatalEnabled", expanded, (221, 131), (106, 27), "已开启", 20, enabled_color, True)
        text("FatalDisabled", expanded, (221, 131), (106, 27), "已关闭", 20, secondary, True)
        text("FatalUnavailable", expanded, (221, 131), (106, 27), "暂不可用", 20, secondary, True)
    text("PanelHelp", expanded, (20, panel_height - 29), (320, 24),
         "F1 切换无敌状态", 15, secondary, True)

    hint = add(u.CanvasPanel, "CollapsedHint", root, (32, 0), (340 if rgl else 250, 40),
               anchor=(0, 0.26), variable=True)
    hint_width = 340 if rgl else 250
    border("HintFrame", hint, (0, 0), (hint_width, 40), muted_gold)
    border("HintBacking", hint, (1, 1), (hint_width - 2, 38), background)
    border("HintAccent", hint, (1, 1), (4, 38), gold)
    text("HintText", hint, (14, 7), (hint_width - 26, 27), "无敌已开启 · Home",
         19, enabled_color, rgl)
    if rgl:
        text("FatalHint", hint, (14, 7), (hint_width - 26, 27), "一击必杀已开启 · Home",
             19, enabled_color, True)
        text("CombinedHint", hint, (14, 7), (hint_width - 26, 27),
             "无敌与一击必杀已开启 · Home", 19, enabled_color, True)

    expanded.set_visibility(u.SlateVisibility.COLLAPSED)
    hint.set_visibility(u.SlateVisibility.COLLAPSED)

    library.add_function_graph(widget, "RefreshTools")
    graph = u.BlueprintGraphEditor.get_graph_editor_by_name(widget, "RefreshTools")
    parameters = ("Expanded", "Protected", "FatalAvailable", "Fatal") if rgl else ("Expanded", "Protected")
    for parameter in parameters:
        graph.add_graph_input_parameter(parameter, library.get_basic_type_by_name("bool"))
    assert library.compile_blueprint(widget)
    graph = u.BlueprintGraphEditor.get_graph_editor_by_name(widget, "RefreshTools")
    entry = next(node for node in graph.list_all_nodes() if isinstance(node, u.K2Node_FunctionEntry))

    def pin(node, name, output=False):
        pins = (library.list_output_pins if output else library.list_input_pins)(node)
        return next(p for p in pins if str(p.get_pin_name()) == name)

    def wire(node, name, data):
        target = pin(node, name)
        if isinstance(data, tuple):
            assert pin(*data, output=True).try_create_connection(target), name
        else:
            assert target.set_pin_value(data), (name, data)

    def branch(source, condition):
        node = graph.add_branch_node()
        wire(node, "Condition", (entry, condition))
        wire(node, "execute", source)
        return (node, "then"), (node, "else")

    def show(source, field, visible):
        member = graph.add_get_member_variable_node(field)
        node = graph.add_call_function_node("/Script/UMG.Widget:SetVisibility")
        assert member and node, field
        wire(node, "self", (member, field))
        wire(node, "InVisibility", "HitTestInvisible" if visible else "Collapsed")
        wire(node, "execute", source)
        return node, "then"

    def merge(*sources):
        node = graph.add_branch_node()
        wire(node, "Condition", "true")
        for source in sources:
            wire(node, "execute", source)
        return node, "then"

    opened, closed = branch((entry, "then"), "Expanded")
    opened = show(show(opened, "CollapsedHint", False), "ExpandedPanel", True)
    on, off = branch(opened, "Protected")
    on = show(show(on, "GodDisabled", False), "GodEnabled", True)
    off = show(show(off, "GodEnabled", False), "GodDisabled", True)
    if rgl:
        available, unavailable = branch(merge(on, off), "FatalAvailable")
        available = show(show(available, "FatalUnavailable", False), "FatalShortcut", True)
        fatal_on, fatal_off = branch(available, "Fatal")
        show(show(fatal_on, "FatalDisabled", False), "FatalEnabled", True)
        show(show(fatal_off, "FatalEnabled", False), "FatalDisabled", True)
        unavailable = show(show(unavailable, "FatalShortcut", False), "FatalEnabled", False)
        show(show(unavailable, "FatalDisabled", False), "FatalUnavailable", True)

    closed = show(closed, "ExpandedPanel", False)
    on, off = branch(closed, "Protected")
    if rgl:
        both, god_only = branch(on, "Fatal")
        fatal_only, none = branch(off, "Fatal")
        for source, selected in ((both, "CombinedHint"), (god_only, "HintText"),
                                 (fatal_only, "FatalHint"), (none, "")):
            for field in ("HintText", "FatalHint", "CombinedHint"):
                source = show(source, field, field == selected)
            show(source, "CollapsedHint", bool(selected))
    else:
        show(on, "CollapsedHint", True)
        show(off, "CollapsedHint", False)

    assert library.compile_blueprint(widget)
    if save:
        assert u.EditorAssetLibrary.save_loaded_asset(widget)
    return library.generated_class(widget)


if __name__ == "__main__":
    import sys
    build_input(rgl="--rgl" in sys.argv[1:])
