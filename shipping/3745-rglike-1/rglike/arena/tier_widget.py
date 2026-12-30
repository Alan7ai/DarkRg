"""Three exclusive, full-row difficulty controls for the solo lobby."""
FOLDER = "/Game/DNDLocal/LowerFloor"
NAME = "WBP_DNDRglTier3745"
HOST = "WBP_DNDRglTierHost3745"
SLOT = "DNDRglTier3745"
HEADER = "RGLTIER1"
ROWS = (("普通", "普通怪物", "普通掉落"),
        ("豪客", "豪客怪物", "豪客掉落"),
        ("噩梦", "噩梦怪物", "豪客掉落"))


def layout(u, tool, bp):
    vis = u.SlateVisibility

    def add(kind, name, parent=None, rect=None, variable=False):
        item = tool.call_method("AddWidget", (bp, kind, name, parent, -1))
        w = item.widget
        assert w, name
        if rect:
            x, y, width, height = rect
            item.slot.set_anchors(u.Anchors(u.Vector2D(), u.Vector2D()))
            item.slot.set_position(u.Vector2D(x, y))
            item.slot.set_alignment(u.Vector2D())
            item.slot.set_size(u.Vector2D(width, height))
        w.set_visibility(vis.HIT_TEST_INVISIBLE)
        if variable:
            tool.call_method("ToggleWidgetAsVariable", (bp, w, True))
        return w

    root = next((i.widget for i in tool.call_method("GetWidgets", (bp,)).widgets if not i.parent), None)
    if not root:
        root = add(u.CanvasPanel, "TierCanvas")
    root.set_visibility(vis.SELF_HIT_TEST_INVISIBLE)

    def box(parent, name, rect, color):
        w = add(u.Border, name, parent, rect)
        w.set_brush_color(u.LinearColor(*color))
        return w

    def label(name, rect, text, size, color):
        w = add(u.TextBlock, name, root, rect)
        w.set_text(text)
        font = w.get_editor_property("font")
        font.set_editor_property("size", size)
        w.set_font(font)
        w.set_color_and_opacity(u.SlateColor(u.LinearColor(*color)))
        w.set_editor_property("justification", u.TextJustify.CENTER)

    gold = (1, .61, .19, 1)
    line = (.30, .24, .17, .65)
    label("TierTitle", (0, 32, 580, 62), "选择难度", 33, (1, .19, .006, 1))
    box(root, "TierRule", (25, 121, 530, 2), line)
    for x in (23, 290, 557):
        box(root, f"TierDiamond{x}", (x-4, 118, 8, 8), (.63, .53, .38, 1)).set_render_transform_angle(45)
    for i, (title, monsters, loot) in enumerate(ROWS, 1):
        y = 133 + (i - 1) * 105
        box(root, f"Frame{i}", (18, y+35, 31, 31), (.57, .46, .32, 1))
        box(root, f"Inset{i}", (20, y+37, 27, 27), (.012, .009, .006, 1))
        active = add(u.CanvasPanel, f"Selected{i}", root, (0, y, 580, 101), True)
        box(active, f"Glow{i}", (0, 0, 580, 101), (.82, .46, .10, .105))
        box(active, f"StrokeA{i}", (23, 51, 12, 4), gold).set_render_transform_angle(46)
        box(active, f"StrokeB{i}", (29, 48, 21, 4), gold).set_render_transform_angle(-53)
        if i != 1:
            active.set_visibility(vis.COLLAPSED)
        label(f"Name{i}", (62, y+30, 155, 48), f"T{i}  {title}", 25, gold)
        label(f"Monsters{i}", (220, y+34, 170, 44), monsters, 21, (.82, .73, .64, 1))
        label(f"Loot{i}", (393, y+34, 175, 44), loot, 21, (.87, .82, .73, 1))
        box(root, f"Divider{i}", (0, y+102, 580, 2), line)
        button = add(u.Button, f"Choose{i}", root, (0, y, 580, 101), True)
        style = u.ButtonStyle()
        for state, alpha in (("normal", 0), ("hovered", .10), ("pressed", .20)):
            brush = u.SlateBrush()
            brush.set_editor_property("draw_as", u.SlateBrushDrawType.IMAGE)
            brush.set_editor_property("tint_color", u.SlateColor(u.LinearColor(1, .55, .18, alpha)))
            style.set_editor_property(state, brush)
        button.set_style(style)
        button.set_editor_property("is_focusable", False)
        button.set_click_method(u.ButtonClickMethod.DOWN_AND_UP)
        button.set_visibility(vis.VISIBLE)
    note = (.69, .61, .50, 1)
    label("TierFallback", (0, 462, 580, 36), "T3 中没有噩梦形态的怪物使用原版最高档。", 17, note)
    label("TierBoss", (0, 496, 580, 36), "T3 首领使用豪客版。", 17, note)


def events(u, tool, bp, record):
    from ue_input.author_input import Graph
    lib = u.BlueprintEditorLibrary
    g = Graph(bp, "EventGraph")
    owner = record.get_path_name()
    construct = g.editor.find_event_node("Construct") or lib.add_event_override(bp, "Construct", u.IntPoint(0, 0))
    assert construct
    source = (construct, "then")
    exists = g.call("GameplayStatics", "DoesSaveGameExist", SlotName=SLOT, UserIndex="0")
    source, missing = g.branch(g.after(source, exists), (exists, "ReturnValue"))
    read = g.call("GameplayStatics", "LoadGameFromSlot", SlotName=SLOT, UserIndex="0")
    source = g.run(g.after(source, read), "KismetSystemLibrary", "SetObjectPropertyByName",
                   Object=g.actor_self(), PropertyName="TierRecord", Value=(read, "ReturnValue"))
    source, bad = g.branch(source, g.valid(g.get("TierRecord")))
    fields = g.get("Events", owner, g.get("TierRecord"))
    source, length = g.branch(source, g.integer(g.value("KismetArrayLibrary", "Array_Length", TargetArray=fields), "2"))

    def equals(i, token):
        field = g.call("KismetArrayLibrary", "Array_Get", TargetArray=fields, Index=str(i)), "Item"
        return g.value("KismetStringLibrary", "EqualEqual_StrStr", A=field, B=token)

    source, wrong = g.branch(source, equals(0, HEADER))
    choices = {}
    for i in (2, 3):
        choices[i], source = g.branch(source, equals(1, str(i)))
    choices[1] = g.join(missing, bad, length, wrong, source)
    for i in (1, 2, 3):
        before = {n.get_path_name() for n in g.editor.list_all_nodes()}
        assert tool.call_method("BindToEventProperty", (bp, "OnClicked", f"Choose{i}", u.Button.static_class()))
        click, = [n for n in g.editor.list_all_nodes() if n.get_path_name() not in before]
        assert "ComponentBoundEvent" in click.get_class().get_name()
        make = g.call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=owner)
        obj = (make, "ReturnValue")
        flow, _ = g.branch(g.after((click, "then"), make), g.valid(obj))
        entries = g.get("Events", owner, obj)
        for token in (HEADER, str(i)):
            flow = g.run(flow, "KismetArrayLibrary", "Array_Add", TargetArray=entries, NewItem=token)
        save = g.call("GameplayStatics", "SaveGameToSlot", SaveGameObject=obj, SlotName=SLOT, UserIndex="0")
        saved, _ = g.branch(g.after(flow, save), (save, "ReturnValue"))
        # Never show a successful selection before the local record is committed.
        flow = g.join(saved, choices[i])
        for j in (1, 2, 3):
            flow = g.run(flow, "/Script/UMG.Widget", "SetVisibility", self=g.get(f"Selected{j}"),
                         InVisibility="HitTestInvisible" if i == j else "Collapsed")


def author():
    import unreal as u
    lib = u.BlueprintEditorLibrary
    tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
    record = u.EditorAssetLibrary.load_blueprint_class(FOLDER + "/BP_CryptTransitRecord")
    assert record
    bp = tool.call_method("CreateWidgetBlueprint", (FOLDER, NAME, u.UserWidget))
    assert bp
    layout(u, tool, bp)
    assert lib.add_member_variable(bp, "TierRecord", lib.get_object_reference_type(record))
    assert lib.compile_blueprint(bp)
    events(u, tool, bp, record)
    assert lib.compile_blueprint(bp)
    cls = lib.generated_class(bp)
    u.get_default_object(cls).set_editor_property("visibility", u.SlateVisibility.SELF_HIT_TEST_INVISIBLE)
    assert u.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False)
    # Cook an ordinary embedded instance to supply the generated member layout,
    # import hashes and dependencies for this exact editor and widget revision.
    host = tool.call_method("CreateWidgetBlueprint", (FOLDER, HOST, u.UserWidget))
    root = next((i.widget for i in tool.call_method("GetWidgets", (host,)).widgets if not i.parent), None)
    if not root:
        root = tool.call_method("AddWidget", (host, u.VerticalBox, "HostRows", None, -1)).widget
    assert tool.call_method("AddWidget", (host, cls, "TierInstance", root, -1)).widget
    assert lib.compile_blueprint(host)
    assert u.EditorAssetLibrary.save_loaded_asset(host, only_if_is_dirty=False)
    return cls


def verify(context):
    """Run only in the isolated authoring project, without a player or viewport."""
    from pathlib import Path
    import unreal as u

    project = Path(__file__).resolve().parents[2] / "research/lower-floor-3744"
    saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
    assert saved.is_relative_to(project.resolve()), saved
    slots = saved / "SaveGames"
    slots.mkdir(exist_ok=True)
    assert slots.resolve() == slots and not slots.is_symlink()
    slot = slots / (SLOT + ".sav")
    assert not slot.exists() and not slot.is_symlink(), slot
    assert not u.GameplayStatics.does_save_game_exist(SLOT, 0)
    library = u.get_default_object(u.load_class(None, "/Script/UMG.WidgetBlueprintLibrary"))
    bp = u.load_asset(FOLDER + "/" + NAME)
    host = u.load_asset(FOLDER + "/" + HOST)
    for asset in (bp, host):
        assert asset and u.BlueprintEditorLibrary.compile_blueprint(asset)

    def open_panel():
        view = library.call_method("Create", (context, bp.generated_class(), None))
        assert view
        view.call_method("Construct", ())
        return view

    def selected(view, expected):
        shown = []
        for index in (1, 2, 3):
            check = view.get_editor_property(f"Selected{index}").get_visibility()
            assert check in (u.SlateVisibility.HIT_TEST_INVISIBLE, u.SlateVisibility.COLLAPSED), check
            if check == u.SlateVisibility.HIT_TEST_INVISIBLE:
                shown.append(index)
            button = view.get_editor_property(f"Choose{index}")
            assert button.get_visibility() == u.SlateVisibility.VISIBLE and button.on_clicked.is_bound()
        assert shown == [expected], (expected, shown)

    sequence = (2, 3, 3, 1, 2, 1)
    try:
        panel = open_panel()
        selected(panel, 1)
        assert not slot.exists()
        for tier in sequence:
            panel.get_editor_property(f"Choose{tier}").on_clicked.broadcast()
            selected(panel, tier)
            assert slot.is_file() and not slot.is_symlink()
            record = u.GameplayStatics.load_game_from_slot(SLOT, 0)
            assert record and list(record.get_editor_property("Events")) == [HEADER, str(tier)]
            # Let the local match reader check the actual SaveGame encoding.
            fixture = project / "Saved" / "Package3744" / f"tier-{tier}"
            fixture.mkdir(exist_ok=True)
            assert fixture.resolve() == fixture
            (fixture / slot.name).write_bytes(slot.read_bytes())
            panel = open_panel()
            selected(panel, tier)
        return dict(defaultTier=1, clicks=list(sequence), reopenVerified=True, singleSelection=True)
    finally:
        if slot.exists():
            assert slot.resolve() == slot and slot.is_file() and not slot.is_symlink()
            slot.unlink()
