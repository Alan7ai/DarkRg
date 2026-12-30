"""Generate the local Roguelike choice and combat progress widget."""

import unreal as u


ASSET_NAME = "WBP_DNDRglikeChoices"
ASSET_PATH = f"/Game/DNDLocal/LowerFloor/{ASSET_NAME}"
ASSETS = (ASSET_PATH,)
LIBRARY = u.BlueprintEditorLibrary

VISIBLE = "HitTestInvisible"
CHILD_HITS = "SelfHitTestInvisible"
POINTER_HITS = "Visible"
HIDDEN = "Collapsed"
WIDGET = "/Script/UMG.Widget"
TEXT = "/Script/UMG.TextBlock"
IMAGE = "/Script/UMG.Image"
SIZE_BOX = "/Script/UMG.SizeBox"
MATH = "/Script/Engine.KismetMathLibrary"
KTEXT = "/Script/Engine.KismetTextLibrary"
STRINGS = "/Script/Engine.KismetStringLibrary"
ARRAYS = "/Script/Engine.KismetArrayLibrary"
SYSTEM = "/Script/Engine.KismetSystemLibrary"
GAMEPLAY = "/Script/Engine.GameplayStatics"
LAYOUT = "/Script/UMG.WidgetLayoutLibrary"
CANVAS_SLOT = "/Script/UMG.CanvasPanelSlot"

CARDS = range(1, 4)
CHOICES_WIDTH, CHOICES_HEIGHT = 1232, 774
CARD_LEFT, CARD_SPAN, CARD_TOP = 24, 404, 86
CARD_WIDTH, CARD_HEIGHT = 376, 556
ROOM_TITLE, ROOM_SUBTITLE = (22, 307, 332, 45), (23, 355, 330, 35)
REWARD_WIDTH, REWARD_HEIGHT = 1432, 864
REWARD_CARD_LEFT, REWARD_CARD_SPAN, REWARD_CARD_TOP = 31, 467, 78
REWARD_CARD_WIDTH, REWARD_CARD_HEIGHT = 436, 664
REWARD_TITLE = (24, 185, 388, 47)
REWARD_SUBTITLE = (24, 232, 388, 38)
REWARD_DETAIL = (26, 283, 384, 34)
REWARD_DETAIL_FULL = (26, 283, 384, 180)
REWARD_BASE = (26, 321, 384, 171)
REWARD_AFFIXES = (26, 497, 384, 143)
REWARD_DETAIL_SEPARATOR = "\u3000"
REWARD_STATS_FONT = 16
REROLL_WIDTH, REROLL_HEIGHT = 296, 56
REWARD_REROLL_TOP = 753
# Stable artwork addresses, independent of translated strings and deck order.
TRAIT_TILES = ("physical-power", "strength", "armor-penetration", "armor-rating", "magic-resistance",
               "max-health", "fighter-defense-mastery", "move-speed", "action-speed", "cooldown-reduction")
TRAIT_SIDE = 56
TRAIT_RECT = ((CARD_WIDTH - TRAIT_SIDE) // 2, 403, TRAIT_SIDE, TRAIT_SIDE)
DETAIL_GEAR, DETAIL_BOON = (24, 414, 328, 103), (24, 463, 328, 86)
PREVIEW_TOP, PREVIEW_SIDE = CARD_TOP + 46, 236
PREVIEW_HEIGHT = CHOICES_HEIGHT
PROGRESS_WIDTH, PROGRESS_HEIGHT = 944, 72
STATUS_RECT = (252, 0, 672, PROGRESS_HEIGHT)
CHOICE_FIELDS = tuple(f"{field}{index}" for index in CARDS
                      for field in ("Title", "Subtitle", "Detail"))
FUNCTIONS = {
    "ShowChoices": (("Reward", "bool"), *((f, "text") for f in CHOICE_FIELDS),
                    ("CanExtract", "bool")),
    "SetChoicesCompact": (("Compact", "bool"),),
    "ShowExtractConfirmation": (),
    "HideChoices": (),
    "ShowProgress": (("StageText", "text"), ("ObjectiveText", "text")),
    "HideProgress": (),
    "SetHoldCurtain": (("Visible", "bool"),),
    "ShowRoomPreviews": tuple((f"Path{index}", "string") for index in CARDS),
    "ShowBoonArt": tuple((f"Trait{index}", "string") for index in CARDS),
    "ShowGearArt": tuple((f"Id{index}", "string") for index in CARDS),
    "ResolveGearArt": (("ItemId", "string"),),
    "SetRerolls": (("Visible", "bool"), *((f"Left{index}", "int") for index in CARDS)),
    "ShowVictory": (),
}
CONTAINERS = ("ChoicesPanel", "CompactPanel", "ConfirmPanel", "VictoryPanel")
POINTERS = ("FoldButton", "ExtractButton", "AcceptButton", "BackButton",
            *(f"{name}{index}" for name in ("Pick", "PreviewPick", "Roll") for index in CARDS))
POINTER_PANELS = ("ChoicesPanel", "ConfirmPanel", "RewardHelp", "ChoiceExtract",
                  *(f"{name}{index}" for name in ("OptionCard", "PreviewPanel", "RerollPanel")
                    for index in CARDS))

INK = (.012, .007, .005, .98)
BRONZE = (.51, .29, .116, 1)
GOLD = (.99, .715, .36, 1)
PAPER = (.99, .917, .775, 1)
AFFIX_TINT = (.52, .89, .78, 1)
ASH = (.78, .70, .59, 1)
SHADE = (.005, .003, .002, .53)
TRANSPARENT = (.0, .0, .0, .0)
HOVER_TINT = (.99, .54, .18, .105)
PRESSED_TINT = (.99, .64, .27, .21)
QUALITY = {"Poor": (.51, .50, .47), "Common": (.94, .93, .88), "Uncommon": (.32, .86, .325),
           "Rare": (.24, .57, 1.), "Epic": (.69, .34, 1.), "Legend": (1., .41, .095),
           "Unique": (.96, .687, .185)}


def reward_card_rect(index, recovery=False):
    column = 1 if recovery else index - 1
    return (REWARD_CARD_LEFT + column * REWARD_CARD_SPAN, REWARD_CARD_TOP,
            REWARD_CARD_WIDTH, REWARD_CARD_HEIGHT)


def reward_reroll_rect(index):
    x, _, width, _ = reward_card_rect(index)
    return (x + (width - REROLL_WIDTH) // 2, REWARD_REROLL_TOP, REROLL_WIDTH, REROLL_HEIGHT)


def populate_widgets(tool, blueprint):
    from ue_ui.art import ART, texture
    textures = {key: texture(u, key) for key in ART}

    def add(widget_type, name, parent=None, rect=None, variable=False):
        item = tool.call_method("AddWidget", (blueprint, widget_type, name, parent, -1))
        widget = item.widget
        assert widget, name
        if rect is not None:
            x, y, width, height = rect
            item.slot.set_anchors(u.Anchors(u.Vector2D(), u.Vector2D()))
            item.slot.set_alignment(u.Vector2D())
            item.slot.set_position(u.Vector2D(x, y))
            item.slot.set_size(u.Vector2D(width, height))
        widget.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        if variable:
            tool.call_method("ToggleWidgetAsVariable", (blueprint, widget, True))
        return widget

    root = next((i.widget for i in tool.call_method("GetWidgets", (blueprint,)).widgets
                 if not i.parent), None)
    if root is None:
        root = add(u.CanvasPanel, "RglChoiceCanvas")
    root.set_visibility(u.SlateVisibility.SELF_HIT_TEST_INVISIBLE)

    def pointer(name, parent, rect=None, *, backdrop=False):
        widget = add(u.Button, name, parent, rect, variable=True)
        style = u.ButtonStyle()
        tints = (SHADE, SHADE, SHADE) if backdrop else (TRANSPARENT, HOVER_TINT, PRESSED_TINT)
        for state, tint in zip(("normal", "hovered", "pressed"), tints):
            brush = u.SlateBrush()
            brush.set_editor_property("draw_as", u.SlateBrushDrawType.IMAGE)
            brush.set_editor_property("tint_color", u.SlateColor(u.LinearColor(*tint)))
            style.set_editor_property(state, brush)
        widget.set_style(style)
        widget.set_editor_property("is_focusable", False)
        widget.set_click_method(u.ButtonClickMethod.DOWN_AND_UP)
        widget.set_visibility(u.SlateVisibility.COLLAPSED)
        return widget

    def stretch(widget, left=0, top=0, right=1, bottom=1):
        widget.slot.set_anchors(u.Anchors(u.Vector2D(left, top), u.Vector2D(right, bottom)))
        widget.slot.set_alignment(u.Vector2D())
        widget.slot.set_offsets(u.Margin(0, 0, 0, 0))
        return widget

    def picture(name, parent, rect, art, *, opacity=1.0, variable=False):
        img = add(u.Image, name, parent, rect, variable)
        img.set_brush_from_texture(textures[art], True)
        if art == "HeraldPlate":
            # Nine-slice the leather. Reserve the corners even on narrow controls.
            h = min(96, rect[3])
            library = u.get_default_object(u.load_class(None, "/Script/UMG.WidgetBlueprintLibrary"))
            brush = library.call_method("MakeBrushFromTexture", (textures[art], h * 3, h))
            brush.set_editor_property("draw_as", u.SlateBrushDrawType.BOX)
            brush.set_editor_property("margin", u.Margin(.105, .25, .105, .25))
            img.set_brush(brush)
        img.set_opacity(opacity)
        return img

    def responsive_canvas(name, width, height, top, bottom, *, resize_at_runtime=False):
        scale = stretch(add(u.ScaleBox, name + "Scale", root), .035, top, .965, bottom)
        scale.set_stretch(u.Stretch.SCALE_TO_FIT)
        scale.set_stretch_direction(u.StretchDirection.DOWN_ONLY)
        size = add(u.SizeBox, name + "Size", scale, variable=resize_at_runtime)
        size.slot.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        size.slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        size.set_width_override(width)
        size.set_height_override(height)
        panel = add(u.CanvasPanel, name, size, variable=True)
        if name in POINTER_PANELS:
            for ancestor in (scale, size):
                ancestor.set_visibility(u.SlateVisibility.SELF_HIT_TEST_INVISIBLE)
        return panel

    def border(name, parent, rect, color, *, variable=False):
        node = add(u.Border, name, parent, rect, variable=variable)
        node.set_brush_color(u.LinearColor(*color))
        return node

    def caption(name, parent, rect, content, size, color, *, variable=False, wrap=False):
        label = add(u.TextBlock, name, parent, rect, variable=variable)
        label.set_text(content)
        font = label.get_editor_property("font")
        font.set_editor_property("size", size)
        label.set_font(font)
        label.set_editor_property("justification", u.TextJustify.CENTER)
        label.set_color_and_opacity(u.SlateColor(u.LinearColor(*color)))
        label.set_shadow_color_and_opacity(u.LinearColor(.004, .002, .001, .98))
        label.set_shadow_offset(u.Vector2D(1.15, 1.5))
        label.set_clipping(u.WidgetClipping.CLIP_TO_BOUNDS)
        label.set_text_overflow_policy(u.TextOverflowPolicy.MULTILINE_ELLIPSIS
                                       if wrap else u.TextOverflowPolicy.ELLIPSIS)
        if wrap:
            label.set_editor_property("auto_wrap_text", True)
        return label

    def shortcut(name, parent, x, y, width, key):
        border(name + "Frame", parent, (x, y, width, 28), BRONZE)
        border(name + "Backing", parent, (x + 1, y + 1, width - 2, 26), INK)
        caption(name + "Key", parent, (x, y + 2, width, 25), key, 15, GOLD)

    def divider(name, parent, x, top, width, *, variable=False):
        mid = x + width / 2
        border(name + "West", parent, (x, top, width / 2 - 11, 1), BRONZE, variable=variable)
        border(name + "East", parent, (mid + 11, top, width / 2 - 11, 1), BRONZE, variable=variable)
        border(name + "Jewel", parent, (mid - 3, top - 3, 6, 6), GOLD,
               variable=variable).set_render_transform_angle(45)

    # The full canvas owns the painting. Cooked UImage brushes may lose their
    # natural size, so neither layer depends on a ScaleBox's desired size.
    # The opaque backing also masks the world before the first image paint.
    hold = stretch(add(u.CanvasPanel, "HoldCurtain", root, variable=True))
    stretch(border("WarRoomMatte", hold, None, (.006, .008, .012, 1.0)))
    stretch(picture("WarRoom", hold, None, "WarRoom", variable=True))
    hold.set_visibility(u.SlateVisibility.COLLAPSED)
    stretch(pointer("ModalBackdrop", root, backdrop=True))

    # The right side of the single top banner swaps between objective, loot
    # shortcuts and victory. The stage and its frame never move or duplicate.
    progress = responsive_canvas("ProgressPanel", PROGRESS_WIDTH, PROGRESS_HEIGHT, .048, .119)
    picture("ProgressBanner", progress, (0, 0, PROGRESS_WIDTH, PROGRESS_HEIGHT), "HeraldPlate", opacity=.98)
    caption("StageText", progress, (18, 20, 220, 36), "", 18, GOLD, variable=True)
    border("ProgressDivider", progress, (244, 17, 1, 38), BRONZE)
    caption("ObjectiveText", progress, (261, 20, 645, 36), "", 18, PAPER, variable=True)

    choices = responsive_canvas("ChoicesPanel", CHOICES_WIDTH, CHOICES_HEIGHT, .130, .974,
                                resize_at_runtime=True)
    for x in (207, 826):
        divider(f"BannerRule{x}", choices, x, 37, 199, variable=True)
    reward_rules = add(u.CanvasPanel, "RewardBannerRules", choices, (0, 0, REWARD_WIDTH, 64), variable=True)
    for x in (307, 926):
        divider(f"RewardBannerRule{x}", reward_rules, x, 37, 199)
    for name, value, x in (("RoomHeading", "选择下一区块", 414),
                           ("RewardHeading", "选择本关战利品", 514),
                           ("RecoveryHeading", "核对战利品", 514)):
        caption(name, choices, (x, 8, 404, 58), value, 32, GOLD,
                variable=True).set_visibility(u.SlateVisibility.COLLAPSED)
    caption("RoomClickHint", choices, (135, 673, 962, 40),
            "点击地图进入区块，附带的强化将在本局持续生效", 19, PAPER, variable=True)
    reward_help = add(u.CanvasPanel, "RewardHelp", choices, (1259, 13, 147, 48), variable=True)
    picture("FoldPlate", reward_help, (0, 0, 147, 48), "HeraldPlate")
    shortcut("CompactToggle", reward_help, 17, 10, 44, "F1")
    caption("CompactToggleCaption", reward_help, (62, 10, 69, 30), "收起", 16, PAPER)
    pointer("FoldButton", reward_help, (0, 0, 147, 48))

    for index in CARDS:
        left = CARD_LEFT + (index - 1) * CARD_SPAN
        card = add(u.CanvasPanel, f"OptionCard{index}", choices,
                   (left, CARD_TOP, CARD_WIDTH, CARD_HEIGHT), variable=True)
        border(f"CardShadow{index}", card, (5, 7, CARD_WIDTH, CARD_HEIGHT), (.002, .001, .0, .56), variable=True)
        picture(f"Folio{index}", card, (0, 0, CARD_WIDTH, CARD_HEIGHT), "RelicCard", variable=True)
        picture(f"Compass{index}", card, (44, 22, 288, 288), "Astrolabe", opacity=.88, variable=True)
        reward_face = add(u.CanvasPanel, f"RewardFace{index}", card,
                          (0, 0, REWARD_CARD_WIDTH, REWARD_CARD_HEIGHT), variable=True)
        border(f"RewardCardShadow{index}", reward_face,
               (5, 7, REWARD_CARD_WIDTH, REWARD_CARD_HEIGHT), (.002, .001, .0, .56))
        picture(f"RewardFolio{index}", reward_face, (0, 0, REWARD_CARD_WIDTH, REWARD_CARD_HEIGHT), "RelicCard")
        picture(f"RewardCompass{index}", reward_face, (132, 9, 172, 172), "Astrolabe", opacity=.88)
        divider(f"RewardDivider{index}", reward_face, 58, 274, 320)
        icon_scale = add(u.ScaleBox, f"GearFit{index}", reward_face, (137, 14, 162, 162))
        icon_scale.set_stretch(u.Stretch.SCALE_TO_FIT)
        icon_size = add(u.SizeBox, f"GearBox{index}", icon_scale, variable=True)
        icon_size.slot.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
        icon_size.slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        icon_size.set_width_override(180)
        icon_size.set_height_override(180)
        add(u.Image, f"GearIcon{index}", icon_size, variable=True).set_visibility(u.SlateVisibility.COLLAPSED)
        reward_face.set_visibility(u.SlateVisibility.COLLAPSED)
        caption(f"Title{index}", card, ROOM_TITLE, "", 23, PAPER, variable=True)
        caption(f"Subtitle{index}", card, ROOM_SUBTITLE, "", 18, GOLD, variable=True)
        divider(f"OptionDivider{index}", card, 63, 397, 250, variable=True)
        # Clip the single shared transparent texture in card-local coordinates.
        # All three tile windows are hit-test invisible, so none steals the click.
        emblem = add(u.CanvasPanel, f"BoonArt{index}", card, TRAIT_RECT, variable=True)
        emblem.set_clipping(u.WidgetClipping.CLIP_TO_BOUNDS_ALWAYS)
        picture(f"BoonTile{index}", emblem, (0, 0, 5 * TRAIT_SIDE, 2 * TRAIT_SIDE),
                "TraitAtlas", variable=True)
        emblem.set_visibility(u.SlateVisibility.COLLAPSED)
        caption(f"Detail{index}", card, DETAIL_GEAR, "", 17, PAPER,
                variable=True, wrap=True)
        for name, rect, color in (("RewardBase", REWARD_BASE, PAPER), ("RewardAffixes", REWARD_AFFIXES, AFFIX_TINT)):
            caption(f"{name}{index}", card, rect, "", REWARD_STATS_FONT, color, variable=True,
                    wrap=True).set_visibility(u.SlateVisibility.COLLAPSED)
        pointer(f"Pick{index}", card, (0, 0, CARD_WIDTH, CARD_HEIGHT))

        reroll = add(u.CanvasPanel, f"RerollPanel{index}", choices,
                     reward_reroll_rect(index), variable=True)
        ready = add(u.CanvasPanel, f"RerollReady{index}", reroll, (0, 0, 296, 56), variable=True)
        picture(f"RerollPlate{index}", ready, (0, 0, 296, 56), "HeraldPlate")
        caption(f"RerollCaption{index}", ready, (38, 12, 116, 33), "刷新此格", 17, PAPER)
        border(f"RollDivider{index}", ready, (158, 15, 1, 26), BRONZE)
        caption(f"RerollCount{index}", ready, (169, 12, 87, 33), "", 17, GOLD, variable=True)
        caption(f"RerollUsed{index}", reroll, (12, 12, 272, 33), "次数已用完", 17, ASH,
                variable=True).set_visibility(u.SlateVisibility.COLLAPSED)
        pointer(f"Roll{index}", reroll, (0, 0, 296, 56))
        reroll.set_visibility(u.SlateVisibility.COLLAPSED)

        # The parchment and the leather hit the very same choice; no gap
        # between a map and its title can send a different command.
        preview = add(u.CanvasPanel, f"PreviewPanel{index}", choices,
                      (left + 70, PREVIEW_TOP, PREVIEW_SIDE, PREVIEW_SIDE), variable=True)
        border(f"PreviewFrame{index}", preview, (0, 0, 236, 236), BRONZE)
        border(f"PreviewBacking{index}", preview, (2, 2, 232, 232), INK)
        add(u.Image, f"RoomPreview{index}", preview, (5, 5, 226, 226), variable=True)
        pointer(f"PreviewPick{index}", preview, (0, 0, 236, 236))
        preview.set_visibility(u.SlateVisibility.COLLAPSED)

    extract = add(u.CanvasPanel, "ChoiceExtract", choices, (1216, 812, 188, 50), variable=True)
    picture("ExtractPlate", extract, (0, 0, 188, 50), "HeraldPlate")
    shortcut("ChoiceExtractShortcut", extract, 19, 11, 39, "F2")
    caption("ChoiceExtractCaption", extract, (62, 11, 106, 31), "主动撤离", 16, PAPER)
    pointer("ExtractButton", extract, (0, 0, 188, 50))
    caption("RewardFooter", choices, (345, 819, 742, 37), "点击装备领取，每格刷新次数独立计算",
            17, PAPER, variable=True)

    compact = add(u.CanvasPanel, "CompactPanel", progress, STATUS_RECT, variable=True)
    caption("CompactHeading", compact, (0, 20, 158, 35), "目标达成", 18, GOLD, variable=True)
    caption("CompactRecoveryHeading", compact, (0, 20, 158, 35), "核对战利品", 17, GOLD,
            variable=True).set_visibility(u.SlateVisibility.COLLAPSED)
    shortcut("ExpandShortcut", compact, 167, 22, 50, "F1")
    caption("ExpandCaption", compact, (222, 21, 204, 34), "领取奖励并前进", 17, PAPER, variable=True)
    caption("ExpandRecoveryCaption", compact, (222, 21, 204, 34), "查看恢复选项", 17, PAPER,
            variable=True).set_visibility(u.SlateVisibility.COLLAPSED)
    compact_exit = add(u.CanvasPanel, "CompactExtract", compact, (465, 22, 174, 34), variable=True)
    shortcut("CompactExitShortcut", compact_exit, 0, 0, 39, "F2")
    caption("CompactExitCaption", compact_exit, (44, 0, 121, 30), "主动撤离", 17, PAPER)

    victory = add(u.CanvasPanel, "VictoryPanel", progress, STATUS_RECT, variable=True)
    caption("VictoryCaption", victory, (4, 20, 398, 36), "首领已击败  ·  可以搜刮战利品", 18, GOLD)
    shortcut("FinishShortcut", victory, 426, 22, 45, "F2")
    caption("FinishCaption", victory, (478, 21, 166, 35), "结束并回大厅", 17, PAPER)

    confirm = responsive_canvas("ConfirmPanel", 678, 220, .23, .78)
    picture("ConfirmBanner", confirm, (0, 0, 678, 220), "HeraldPlate")
    caption("ConfirmTitle", confirm, (54, 25, 570, 47), "确认返回大厅？", 26, GOLD)
    caption("ConfirmDetail", confirm, (55, 81, 568, 36), "随身战利品寄回大厅，本局强化重置。", 18, PAPER)
    divider("ConfirmDivider", confirm, 72, 124, 534)
    for name, left, hotkey, label, cmd, key_width in (
            ("Confirm", 66, "F2", "确认撤离", "AcceptButton", 46),
            ("Cancel", 371, "退格键", "返回探索", "BackButton", 74)):
        border(name + "ButtonEdge", confirm, (left, 147, 241, 48), BRONZE)
        border(name + "ButtonFace", confirm, (left + 1, 148, 239, 46), INK)
        shortcut(name + "ExitShortcut", confirm, left + 18, 157, key_width, hotkey)
        caption(name + "ExitCaption", confirm, (left + key_width + 22, 156, 197 - key_width, 33),
                label, 17, GOLD if name == "Confirm" else PAPER)
        pointer(cmd, confirm, (left, 147, 241, 48))

    for group in (progress, choices, compact, confirm, victory):
        group.set_visibility(u.SlateVisibility.COLLAPSED)


class FunctionGraph:
    def __init__(self, blueprint, name):
        self.editor = u.BlueprintGraphEditor.get_graph_editor_by_name(blueprint, name)
        self.entry = next(node for node in self.editor.list_all_nodes()
                          if isinstance(node, u.K2Node_FunctionEntry))
        self.start = (self.entry, "then")

    @staticmethod
    def pin(node, name, output=False):
        pins = (LIBRARY.list_output_pins if output else LIBRARY.list_input_pins)(node)
        for pin in pins:
            if str(pin.get_pin_name()) == name:
                return pin
        raise ValueError((LIBRARY.get_node_title(node), name,
                          [str(pin.get_pin_name()) for pin in pins]))

    def wire(self, node, name, data):
        target = self.pin(node, name)
        linked = (self.pin(*data, output=True).try_create_connection(target)
                  if isinstance(data, tuple) else target.set_pin_value(data))
        assert linked, (LIBRARY.get_node_title(node), name, data)

    def call(self, owner, function, /, **values):
        node = self.editor.add_call_function_node(f"{owner}:{function}")
        assert node, (owner, function)
        for field, value in values.items():
            self.wire(node, field, value)
        return node

    def value(self, owner, function, /, **values):
        return self.call(owner, function, **values), "ReturnValue"

    def after(self, source, node):
        self.wire(node, "execute", source)
        return node, "then"

    def argument(self, name):
        return self.entry, name

    def read(self, name):
        node = self.editor.add_get_member_variable_node(name)
        assert node, name
        return node, name

    def store(self, source, name, value):
        node = self.editor.add_set_member_variable_node(name)
        assert node, name
        self.wire(node, name, value)
        return self.after(source, node)

    def branch(self, source, condition):
        node = self.editor.add_branch_node()
        self.wire(node, "execute", source)
        self.wire(node, "Condition", condition)
        return (node, "then"), (node, "else")

    def join(self, left, right):
        node = self.editor.add_branch_node()
        self.wire(node, "Condition", "true")
        self.after(left, node)
        return self.after(right, node)

    def set_text(self, source, name, value):
        return self.after(source, self.call(TEXT, "SetText", self=self.read(name), InText=value))

    def show(self, source, name, visible):
        visibility = VISIBLE
        if name in POINTERS or name == "ModalBackdrop":
            visibility = POINTER_HITS
        elif name in POINTER_PANELS:
            visibility = CHILD_HITS
        node = self.call(WIDGET, "SetVisibility", self=self.read(name),
                         InVisibility=visibility if visible else HIDDEN)
        return self.after(source, node)

    def show_page(self, source, selected, page):
        source = self.store(source, "RglPanelPage", str(page))
        source = self.store(source, "RglModalOpen", "true" if page else "false")
        source = self.show(source, "ModalBackdrop", bool(page))
        source = self.show(source, "ObjectiveText", selected not in ("CompactPanel", "VictoryPanel"))
        for panel in CONTAINERS:
            source = self.show(source, panel, panel == selected)
        for name in ("AcceptButton", "BackButton"):
            source = self.show(source, name, page == 3)
        return source

    def both(self, first, second):
        return self.value(MATH, "BooleanAND", A=first, B=second)

    def set_choices_height(self, source, height):
        return self.after(source, self.call(SIZE_BOX, "SetHeightOverride",
                          self=self.read("ChoicesPanelSize"), InHeightOverride=str(height)))

    def hide_rerolls(self, source):
        for index in CARDS:
            source = self.hide_reroll(source, index)
        return source

    def hide_reroll(self, source, index):
        source = self.show(source, f"Roll{index}", False)
        return self.show(source, f"RerollPanel{index}", False)

    def clear_previews(self, source):
        source = self.set_choices_height(source, CHOICES_HEIGHT)
        source = self.after(source, self.call(SIZE_BOX, "SetWidthOverride",
                            self=self.read("ChoicesPanelSize"), InWidthOverride=str(CHOICES_WIDTH)))
        for index in CARDS:
            source = self.show(source, f"BoonArt{index}", False)
            source = position_detail(self, source, index, DETAIL_GEAR)
            source = self.show(source, f"GearIcon{index}", False)
            source = self.after(source, self.call(IMAGE, "SetBrushResourceObject", self=self.read(f"GearIcon{index}")))
            source = self.after(source, self.call(TEXT, "SetColorAndOpacity", self=self.read(f"Subtitle{index}"),
                                InColorAndOpacity="(SpecifiedColor=(R=0.99,G=0.715,B=0.36,A=1.0))"))
            source = self.show(source, f"PreviewPick{index}", False)
            source = self.show(source, f"PreviewPanel{index}", False)
            clear = self.call(IMAGE, "SetBrushResourceObject", self=self.read(f"RoomPreview{index}"))
            source = self.after(source, clear)
        return source


def position_widget(graph, source, name, rect):
    slot = graph.value(LAYOUT, "SlotAsCanvasSlot", Widget=graph.read(name))
    x, y, width, height = rect
    source = graph.after(source, graph.call(CANVAS_SLOT, "SetPosition", self=slot, InPosition=f"(X={x},Y={y})"))
    return graph.after(source, graph.call(CANVAS_SLOT, "SetSize", self=slot, InSize=f"(X={width},Y={height})"))


def position_detail(graph, source, index, rect):
    return position_widget(graph, source, f"Detail{index}", rect)


def choices_layout(graph, source, reward):
    if reward:
        source = graph.after(source, graph.call(SIZE_BOX, "SetWidthOverride",
                             self=graph.read("ChoicesPanelSize"), InWidthOverride=str(REWARD_WIDTH)))
        source = graph.set_choices_height(source, REWARD_HEIGHT)
    for x in (207, 826):
        for suffix in ("West", "East", "Jewel"):
            source = graph.show(source, f"BannerRule{x}{suffix}", not reward)
    source = graph.show(source, "RewardBannerRules", reward)
    for index in CARDS:
        rect = (reward_card_rect(index) if reward else
                (CARD_LEFT + (index - 1) * CARD_SPAN, CARD_TOP, CARD_WIDTH, CARD_HEIGHT))
        for name, widget_rect in (("OptionCard", rect), ("Pick", (0, 0, *rect[2:])),
                                  ("Title", REWARD_TITLE if reward else ROOM_TITLE),
                                  ("Subtitle", REWARD_SUBTITLE if reward else ROOM_SUBTITLE)):
            source = position_widget(graph, source, f"{name}{index}", widget_rect)
        for name in (f"CardShadow{index}", f"Folio{index}", f"Compass{index}",
                     *(f"OptionDivider{index}{side}" for side in ("West", "East", "Jewel"))):
            source = graph.show(source, name, not reward)
        source = graph.show(source, f"RewardFace{index}", reward)
        source = graph.show(source, f"Detail{index}", True)
        for kind in ("RewardBase", "RewardAffixes"):
            name = f"{kind}{index}"
            source = graph.set_text(source, name, "")
            source = graph.show(source, name, False)
        if reward:
            source = position_detail(graph, source, index, REWARD_DETAIL_FULL)
            source = display_reward_detail(graph, source, index)
    return source


def display_reward_detail(graph, source, index):
    """Apply the optional caption, base and affix sections from the reward plan."""
    description = graph.value(KTEXT, "Conv_TextToString", InText=graph.argument(f"Detail{index}"))
    sections = graph.value(STRINGS, "ParseIntoArray", SourceString=description,
                          Delimiter=REWARD_DETAIL_SEPARATOR, CullEmptyStrings="false")
    count = graph.value(ARRAYS, "Array_Length", TargetArray=sections)

    def section_text(number):
        item = graph.call(ARRAYS, "Array_Get", TargetArray=sections, Index=str(number)), "Item"
        return graph.value(KTEXT, "Conv_StringToText", InString=item)

    split, plain = graph.branch(source, graph.value(MATH, "Greater_IntInt", A=count, B="1"))
    split = position_detail(graph, split, index, REWARD_DETAIL)
    caption = section_text(0)
    detail = f"Detail{index}"
    split = graph.set_text(split, detail, caption)
    repeated, distinct = graph.branch(split, graph.value(KTEXT, "EqualEqual_TextText", A=caption,
                                           B=graph.argument(f"Subtitle{index}")))
    split = graph.join(graph.show(repeated, detail, False), distinct)
    for number, kind in ((1, "RewardBase"), (2, "RewardAffixes")):
        found, missing = graph.branch(split, graph.value(MATH, "Greater_IntInt", A=count, B=str(number)))
        content = section_text(number)
        empty, present = graph.branch(found, graph.value(KTEXT, "TextIsEmpty", InText=content))
        name = f"{kind}{index}"
        present = graph.set_text(present, name, content)
        present = graph.show(present, name, True)
        split = graph.join(missing, graph.join(empty, present))
    return graph.join(plain, split)


def populate_boons(blueprint):
    import json
    from pathlib import Path
    catalog = json.loads((Path(__file__).parents[1] / "traits/barbarian.json").read_text(encoding="utf-8"))
    assert {row["id"] for row in catalog["traits"]} == set(TRAIT_TILES) and len(TRAIT_TILES) == 10
    graph = FunctionGraph(blueprint, "ShowBoonArt")
    opened, _ = graph.branch(graph.start, graph.read("ChoicesOpen"))
    _, source = graph.branch(opened, graph.read("RewardMode"))
    for index in CARDS:
        source = graph.show(source, f"BoonArt{index}", False)
        source = position_detail(graph, source, index, DETAIL_GEAR)
        title = graph.value(TEXT, "GetText", self=graph.read(f"Title{index}"))
        skip, next_id = graph.branch(source, graph.value(KTEXT, "TextIsEmpty", InText=title))
        slot = graph.value("/Script/UMG.WidgetLayoutLibrary", "SlotAsCanvasSlot", Widget=graph.read(f"BoonTile{index}"))
        target = graph.argument(f"Trait{index}")
        selected = []
        for tile, identifier in enumerate(TRAIT_TILES):
            active, next_id = graph.branch(next_id, graph.value(STRINGS, "EqualEqual_StrStr", A=target, B=identifier))
            x, y = -(tile % 5) * TRAIT_SIDE, -(tile // 5) * TRAIT_SIDE
            selected.append(graph.after(active, graph.call("/Script/UMG.CanvasPanelSlot", "SetPosition",
                                        self=slot, InPosition=f"(X={x},Y={y})")))
        painted = selected[0]
        for path in selected[1:]:
            painted = graph.join(painted, path)
        painted = position_detail(graph, painted, index, DETAIL_BOON)
        painted = graph.show(painted, f"BoonArt{index}", True)
        source = graph.join(skip, graph.join(next_id, painted))


def populate_gear(blueprint):
    """The plan carries IDs, never asset paths. Only locally catalogued icons can load."""
    import json
    from pathlib import Path
    rows = json.loads(Path(__file__).with_name("gear_icons.json").read_text(encoding="utf-8-sig"))
    lookup = FunctionGraph(blueprint, "ResolveGearArt")
    item_id = lookup.argument("ItemId")
    source = lookup.store(lookup.start, "ResolvedIcon", "")
    groups = {}
    for identifier, data in rows.items():
        assert data["path"].startswith("/Game/DungeonCrawler/Item/")
        groups.setdefault((data["path"], data["width"], data["height"]), []).append(identifier)
        assert identifier.endswith(f"_{tuple(QUALITY).index(data['rarity']) + 1}001")
    for (path, width, height), identifiers in groups.items():
        # One branch per brush, not per template. Only exact item IDs can
        # select the texture, including the grades with different silhouettes.
        matches = [lookup.value(STRINGS, "EqualEqual_StrStr", A=item_id, B=identifier)
                   for identifier in identifiers]
        while len(matches) > 1:
            matches = [lookup.value(MATH, "BooleanOR", A=matches[i], B=matches[i+1])
                       if i+1 < len(matches) else matches[i] for i in range(0, len(matches), 2)]
        paint, source = lookup.branch(source, matches[0])
        paint = lookup.store(paint, "ResolvedWidth", str(width))
        paint = lookup.store(paint, "ResolvedHeight", str(height))
        lookup.store(paint, "ResolvedIcon", path)

    graph = FunctionGraph(blueprint, "ShowGearArt")
    source, _ = graph.branch(graph.start, graph.both(graph.read("ChoicesOpen"), graph.read("RewardMode")))
    local = LIBRARY.generated_class(blueprint).get_path_name()
    for i in CARDS:
        identifier = graph.argument(f"Id{i}")
        name = f"GearIcon{i}"
        source = graph.show(source, name, False)
        source = graph.after(source, graph.call(local, "ResolveGearArt", ItemId=identifier))
        path = graph.read("ResolvedIcon")
        missing, found = graph.branch(source, graph.value(STRINGS, "IsEmpty", InString=path))
        # Colour the rarity label even in the authoring project where the
        # runtime textures are deliberately absent. Never alter a boon label.
        tinted = []
        for grade, color in enumerate(QUALITY.values(), 1):
            match, found = graph.branch(found, graph.value(STRINGS, "EndsWith",
                                         SourceString=identifier, InSuffix=f"_{grade}001"))
            tint = f"(SpecifiedColor=(R={color[0]},G={color[1]},B={color[2]},A=1.0))"
            tinted.append(graph.after(match, graph.call(TEXT, "SetColorAndOpacity",
                                self=graph.read(f"Subtitle{i}"), InColorAndOpacity=tint)))
        for branch in tinted:
            found = graph.join(found, branch)
        soft_path = graph.value(SYSTEM, "MakeSoftObjectPath", PathString=path)
        soft_ref = graph.value(SYSTEM, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft_path)
        load = graph.call(SYSTEM, "LoadAsset_Blocking", Asset=soft_ref)
        obj = load, "ReturnValue"
        paint, invalid = graph.branch(graph.after(found, load), graph.value(
            GAMEPLAY, "ObjectIsA", Object=obj, ObjectClass="/Script/Engine.Texture2D"))
        for axis in ("Width", "Height"):
            paint = graph.after(paint, graph.call(SIZE_BOX, "Set" + axis + "Override",
                                self=graph.read(f"GearBox{i}"),
                                **{"In" + axis + "Override": graph.read("Resolved" + axis)}))
        paint = graph.after(paint, graph.call(IMAGE, "SetBrushResourceObject",
                            self=graph.read(name), ResourceObject=obj))
        source = graph.join(missing, graph.join(graph.show(paint, name, True), invalid))


def populate_graphs(blueprint):
    for kind, names in (("bool", ("ChoicesOpen", "RewardMode", "ExtractAllowed", "RglModalOpen",
                                  "RglHoldCurtain")),
                        ("string", ("ResolvedIcon",)),
                        ("real", ("ResolvedWidth", "ResolvedHeight")),
                        ("int", ("RglPanelCommand", "RglPanelPage"))):
        for name in names:
            assert LIBRARY.add_member_variable(blueprint, name, LIBRARY.get_basic_type_by_name(kind))
    for name, parameters in FUNCTIONS.items():
        LIBRARY.add_function_graph(blueprint, name)
        editor = u.BlueprintGraphEditor.get_graph_editor_by_name(blueprint, name)
        for field, pin_type in parameters:
            editor.add_graph_input_parameter(field, LIBRARY.get_basic_type_by_name(pin_type))
    assert LIBRARY.compile_blueprint(blueprint)

    populate_gear(blueprint)
    populate_boons(blueprint)
    graph = FunctionGraph(blueprint, "SetHoldCurtain")
    source = graph.store(graph.start, "RglHoldCurtain", graph.argument("Visible"))
    on, off = graph.branch(source, graph.argument("Visible"))
    graph.show(on, "HoldCurtain", True)
    graph.show(off, "HoldCurtain", False)

    graph = FunctionGraph(blueprint, "ShowVictory")
    source = graph.store(graph.start, "RglPanelCommand", "0")
    source = graph.store(source, "ChoicesOpen", "true")
    source = graph.store(source, "RewardMode", "false")
    source = graph.store(source, "ExtractAllowed", "true")
    graph.show_page(source, "VictoryPanel", 0)

    graph = FunctionGraph(blueprint, "ShowProgress")
    source = graph.start
    for name in ("StageText", "ObjectiveText"):
        source = graph.set_text(source, name, graph.argument(name))
    graph.show(source, "ProgressPanel", True)

    graph = FunctionGraph(blueprint, "HideProgress")
    graph.show(graph.start, "ProgressPanel", False)

    graph = FunctionGraph(blueprint, "ShowRoomPreviews")
    opened, _ = graph.branch(graph.start, graph.read("ChoicesOpen"))
    _, rooms = graph.branch(opened, graph.read("RewardMode"))
    source = graph.store(rooms, "RglPanelCommand", "0")
    source = graph.clear_previews(source)
    for index in CARDS:
        path = graph.argument(f"Path{index}")
        title = graph.value(TEXT, "GetText", self=graph.read(f"Title{index}"))
        empty = graph.value(MATH, "BooleanOR",
                            A=graph.value(STRINGS, "IsEmpty", InString=path),
                            B=graph.value(KTEXT, "TextIsEmpty", InText=title))
        skip, lookup = graph.branch(source, empty)
        soft_path = graph.value(SYSTEM, "MakeSoftObjectPath", PathString=path)
        soft_ref = graph.value(SYSTEM, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft_path)
        loaded = graph.call(SYSTEM, "LoadAsset_Blocking", Asset=soft_ref)
        asset = loaded, "ReturnValue"
        is_texture = graph.value(GAMEPLAY, "ObjectIsA", Object=asset,
                                 ObjectClass="/Script/Engine.Texture2D")
        paint, missing = graph.branch(graph.after(lookup, loaded), is_texture)
        brush = graph.call(IMAGE, "SetBrushResourceObject", self=graph.read(f"RoomPreview{index}"),
                           ResourceObject=asset)
        paint = graph.show(graph.after(paint, brush), f"PreviewPanel{index}", True)
        paint = graph.show(paint, f"PreviewPick{index}", True)
        paint = graph.set_choices_height(paint, PREVIEW_HEIGHT)
        source = graph.join(skip, graph.join(paint, missing))

    graph = FunctionGraph(blueprint, "ShowChoices")
    source = graph.store(graph.start, "RglPanelCommand", "0")
    source = graph.clear_previews(source)
    source = graph.hide_rerolls(source)
    source = graph.store(source, "ChoicesOpen", "true")
    source = graph.store(source, "RewardMode", graph.argument("Reward"))
    allowed = graph.both(graph.argument("Reward"), graph.argument("CanExtract"))
    source = graph.store(source, "ExtractAllowed", allowed)
    for name in CHOICE_FIELDS:
        source = graph.set_text(source, name, graph.argument(name))
    for index in CARDS:
        empty = graph.value(KTEXT, "TextIsEmpty", InText=graph.argument(f"Title{index}"))
        missing, present = graph.branch(source, empty)
        for name in (f"OptionCard{index}", f"Pick{index}"):
            missing = graph.show(missing, name, False)
            present = graph.show(present, name, True)
        source = graph.join(missing, present)
    reward, room = graph.branch(source, graph.argument("Reward"))
    room = choices_layout(graph, room, False)
    reward = choices_layout(graph, reward, True)
    # Assert the curtain again when a map hand is repainted. HideChoices
    # releases the buttons only; the room director owns the eventual reveal.
    room = graph.store(room, "RglHoldCurtain", "true")
    room = graph.show(room, "HoldCurtain", True)
    for name in ("RoomHeading", "RoomClickHint"):
        room = graph.show(room, name, True)
        reward = graph.show(reward, name, False)
    for name in ("RewardHeading", "RewardHelp", "FoldButton", "RewardFooter", "RecoveryHeading",
                 "ChoiceExtract", "CompactExtract", "ExtractButton"):
        room = graph.show(room, name, False)
    graph.show_page(room, "ChoicesPanel", 1)

    reward = graph.show(reward, "RewardHelp", True)
    reward = graph.show(reward, "FoldButton", True)
    single = graph.both(*(graph.value(KTEXT, "TextIsEmpty", InText=graph.argument(f"Title{index}"))
                          for index in (2, 3)))
    recovery, loot = graph.branch(reward, single)
    recovery = position_widget(graph, recovery, "OptionCard1", reward_card_rect(1, recovery=True))
    for source, recovering in ((recovery, True), (loot, False)):
        for name in ("RecoveryHeading", "CompactRecoveryHeading", "ExpandRecoveryCaption"):
            source = graph.show(source, name, recovering)
        for name in ("RewardHeading", "RewardFooter", "CompactHeading", "ExpandCaption"):
            source = graph.show(source, name, not recovering)
        can_extract, no_extract = graph.branch(source, allowed)
        for name in ("ChoiceExtract", "CompactExtract", "ExtractButton"):
            can_extract = graph.show(can_extract, name, True)
            no_extract = graph.show(no_extract, name, False)
        graph.show_page(graph.join(can_extract, no_extract), "ChoicesPanel", 2)

    graph = FunctionGraph(blueprint, "SetRerolls")
    reward, _ = graph.branch(graph.start, graph.both(graph.read("ChoicesOpen"), graph.read("RewardMode")))
    source = graph.store(reward, "RglPanelCommand", "0")
    empty = {}
    for index in CARDS:
        title = graph.value(TEXT, "GetText", self=graph.read(f"Title{index}"))
        empty[index] = graph.value(KTEXT, "TextIsEmpty", InText=title)
    recovery, loot = graph.branch(source, graph.both(empty[2], empty[3]))
    visible, hidden = graph.branch(loot, graph.argument("Visible"))
    graph.hide_rerolls(graph.join(recovery, hidden))
    for index in CARDS:
        missing, present = graph.branch(visible, empty[index])
        missing = graph.hide_reroll(missing, index)
        remaining = graph.argument(f"Left{index}")
        valid = graph.both(graph.value(MATH, "Greater_IntInt", A=remaining, B="0"),
                           graph.value(MATH, "Less_IntInt", A=remaining, B="6"))
        available, used = graph.branch(present, valid)
        label = graph.value(STRINGS, "BuildString_Int", Prefix="剩 ", InInt=remaining, Suffix=" 次")
        available = graph.set_text(available, f"RerollCount{index}",
                                   graph.value(KTEXT, "Conv_StringToText", InString=label))
        available = graph.show(available, f"RerollReady{index}", True)
        available = graph.show(available, f"RerollUsed{index}", False)
        available = graph.show(available, f"Roll{index}", True)
        used = graph.show(used, f"RerollReady{index}", False)
        used = graph.show(used, f"RerollUsed{index}", True)
        used = graph.show(used, f"Roll{index}", False)
        shown = graph.show(graph.join(available, used), f"RerollPanel{index}", True)
        visible = graph.join(missing, shown)

    graph = FunctionGraph(blueprint, "SetChoicesCompact")
    reward, _ = graph.branch(graph.start, graph.both(graph.read("ChoicesOpen"), graph.read("RewardMode")))
    source = graph.store(reward, "RglPanelCommand", "0")
    compact, expanded = graph.branch(source, graph.argument("Compact"))
    graph.show_page(compact, "CompactPanel", 0)
    graph.show_page(expanded, "ChoicesPanel", 2)

    graph = FunctionGraph(blueprint, "ShowExtractConfirmation")
    allowed = graph.both(graph.read("ChoicesOpen"), graph.read("ExtractAllowed"))
    confirm, _ = graph.branch(graph.start, allowed)
    confirm = graph.store(confirm, "RglPanelCommand", "0")
    graph.show_page(confirm, "ConfirmPanel", 3)

    graph = FunctionGraph(blueprint, "HideChoices")
    source = graph.store(graph.start, "RglPanelCommand", "0")
    source = graph.clear_previews(source)
    source = graph.hide_rerolls(source)
    source = graph.store(source, "ChoicesOpen", "false")
    for name in (*POINTERS, *(f"OptionCard{index}" for index in CARDS)):
        source = graph.show(source, name, False)
    graph.show_page(source, None, 0)


def build_widget(save=True):
    """Create the asset and return its generated UUserWidget class."""
    existing = u.EditorAssetLibrary.load_asset(ASSET_PATH) if u.EditorAssetLibrary.does_asset_exist(ASSET_PATH) else None
    if existing:
        return LIBRARY.generated_class(existing)

    tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
    folder, name = ASSET_PATH.rsplit("/", 1)
    blueprint = tool.call_method("CreateWidgetBlueprint", (folder, name, u.UserWidget))
    assert blueprint, ASSET_PATH
    populate_widgets(tool, blueprint)
    populate_graphs(blueprint)
    from ue_input.click_events import attach_events
    attach_events(blueprint)
    assert LIBRARY.compile_blueprint(blueprint)
    generated = LIBRARY.generated_class(blueprint)
    default = u.get_default_object(generated)
    default.set_editor_property("is_focusable", True)
    if save:
        assert u.EditorAssetLibrary.save_loaded_asset(blueprint, only_if_is_dirty=False)
    u.log(f"Roguelike choices widget authored at {ASSET_PATH}")
    return generated


if __name__ == "__main__":
    build_widget()
