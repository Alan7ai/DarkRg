"""Check the authored state transitions without opening Unreal Editor."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


class GraphRecorder:
    definitions = {}
    textures = {"preview-a", "preview-b", "preview-c"}
    kinds = {}

    def __init__(self, _blueprint, name):
        self.definitions[name] = self
        self.start = []
        self.variables = {}
        self.controls = {}
        self.captions = {}
        self.loaded = {}

    def argument(self, name):
        return lambda args: args[name]

    def read(self, name):
        # The declared graph state defaults to false/zero. Widget members
        # have stable identities even when a caller uses a smaller fixture.
        return lambda _args: self.variables.get(name, False if name in self.kinds else name)

    def resolve(self, expr, args):
        if isinstance(expr, tuple):
            expr, pin = expr
            assert pin in ("ReturnValue", "Item")
            if expr in self.loaded:
                return self.loaded[expr]
        return expr(args) if callable(expr) else expr

    def store(self, source, name, expr):
        def assign(args):
            value = self.resolve(expr, args)
            kind = self.kinds.get(name)
            if isinstance(value, str) and kind in ("bool", "int", "real"):
                value = value == "true" if kind == "bool" else int(value) if kind == "int" else float(value)
            self.variables[name] = value
        source.append(assign)
        return source

    def branch(self, source, condition):
        yes, no = [], []
        source.append(lambda args: self.execute(yes if self.resolve(condition, args) else no, args))
        return yes, no

    def join(self, left, right):
        tail = []
        for source in (left, right):
            source.append(lambda args: self.execute(tail, args))
        return tail

    def set_text(self, source, name, expr):
        source.append(lambda args: self.captions.update({name: self.resolve(expr, args)}))
        return source

    def show(self, source, name, visible):
        source.append(lambda _args: self.controls.update({name: visible}))
        return source

    def both(self, first, second):
        return lambda args: self.resolve(first, args) and self.resolve(second, args)

    def call(self, _owner, name, /, **params):
        def get(param, args, default=None):
            return self.resolve(params.get(param, default), args)

        if name == "IsEmpty":
            return lambda args: get("InString", args) == ""
        if name == "TextIsEmpty":
            return lambda args: get("InText", args) == ""
        if name == "GetText":
            return lambda args: self.captions[get("self", args)]
        if name == "BooleanOR":
            return lambda args: get("A", args) or get("B", args)
        if name in ("EqualEqual_StrStr", "EqualEqual_TextText"):
            return lambda args: get("A", args) == get("B", args)
        if name == "Greater_IntInt":
            return lambda args: int(get("A", args)) > int(get("B", args))
        if name == "Less_IntInt":
            return lambda args: int(get("A", args)) < int(get("B", args))
        if name == "BuildString_Int":
            return lambda args: f"{get('AppendTo', args, '')}{get('Prefix', args)}{get('InInt', args)}{get('Suffix', args)}"
        if name in ("Conv_StringToText", "Conv_TextToString"):
            key = "InString" if name == "Conv_StringToText" else "InText"
            return lambda args: get(key, args)
        if name == "ParseIntoArray":
            def split(args):
                parts = get("SourceString", args).split(get("Delimiter", args))
                return list(filter(None, parts)) if get("CullEmptyStrings", args, "true") == "true" else parts
            return split
        if name == "Array_Length":
            return lambda args: len(get("TargetArray", args))
        if name == "Array_Get":
            return lambda args: get("TargetArray", args)[int(get("Index", args))]
        if name == "EndsWith":
            return lambda args: get("SourceString", args).endswith(get("InSuffix", args))
        if name == "MakeSoftObjectPath":
            return lambda args: get("PathString", args)
        if name == "Conv_SoftObjPathToSoftObjRef":
            return lambda args: get("SoftObjectPath", args)
        if name == "LoadAsset_Blocking":
            def load(args):
                path = get("Asset", args)
                self.controls.setdefault("LoadAttempts", []).append(path)
                return None if path == "missing" else path
            return load
        if name == "ObjectIsA":
            assert params["ObjectClass"] == "/Script/Engine.Texture2D"
            return lambda args: get("Object", args) in self.textures
        if name == "SetBrushResourceObject":
            def brush(args):
                control = get("self", args)
                key = f"{control}Brush" if control.startswith("GearIcon") else control
                self.controls[key] = get("ResourceObject", args)
            return brush
        if name == "SetColorAndOpacity":
            return lambda args: self.controls.update({f"{get('self', args)}Tint": get("InColorAndOpacity", args)})
        if name == "SetHeightOverride":
            return lambda args: self.controls.update(
                {get("self", args): int(get("InHeightOverride", args))}
                if get("self", args) == "ChoicesPanelSize"
                else {f"{get('self', args)}Height": int(get("InHeightOverride", args))})
        if name == "SetWidthOverride":
            return lambda args: self.controls.update(
                {f"{get('self', args)}Width": int(get("InWidthOverride", args))})
        if name == "SlotAsCanvasSlot":
            return lambda args: get("Widget", args)
        if name == "SetPosition":
            return lambda args: self.controls.update({f"{get('self', args)}Position": get("InPosition", args)})
        if name == "SetSize":
            return lambda args: self.controls.update({f"{get('self', args)}Size": get("InSize", args)})
        if name == "ResolveGearArt":
            def resolve(args):
                target = self.definitions[name]
                target.variables = self.variables
                target.execute(target.start, {"ItemId": get("ItemId", args)})
            return resolve
        raise AssertionError(name)

    def after(self, source, operation):
        def execute(args):
            self.loaded[operation] = operation(args)
        source.append(execute)
        return source

    @staticmethod
    def execute(operations, args):
        for operation in operations:
            operation(args)


def mock_authoring():
    declarations = {}
    kinds = {}

    def add_graph(_blueprint, name):
        declarations[name] = []

    def editor_for(_blueprint, name):
        return SimpleNamespace(add_graph_input_parameter=lambda field, kind:
                               declarations[name].append((field, kind)))

    def add_member(_blueprint, name, kind):
        kinds[name] = kind
        return True

    library = SimpleNamespace(add_member_variable=add_member, add_function_graph=add_graph,
                              generated_class=lambda _: SimpleNamespace(get_path_name=lambda: "/Fixture"),
                              get_basic_type_by_name=lambda kind: kind, compile_blueprint=lambda *_: True)
    unreal = SimpleNamespace(BlueprintEditorLibrary=library, BlueprintGraphEditor=SimpleNamespace(
        get_graph_editor_by_name=editor_for))
    with patch.dict(sys.modules, {"unreal": unreal}):
        import author_ui
    for name in ("show_page", "set_choices_height", "hide_rerolls", "hide_reroll", "clear_previews", "clear_gear"):
        method = getattr(author_ui.FunctionGraph, name, None)
        if method:
            setattr(GraphRecorder, name, method)
    GraphRecorder.kinds = kinds
    GraphRecorder.value = author_ui.FunctionGraph.value
    with patch.object(author_ui, "FunctionGraph", GraphRecorder):
        author_ui.populate_graphs(None)
    return author_ui, declarations


class ChoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.author, cls.declarations = mock_authoring()

    def setUp(self):
        self.controls = {}
        self.captions = {}
        self.variables = {f"{field}{i}": f"{field}{i}" for i in (1, 2, 3)
                          for field in ("RoomPreview", "Title", "Subtitle", "Detail", "GearBox", "GearIcon",
                                        "OptionCard", "BoonArt", "BoonTile")}
        self.variables["ChoicesPanelSize"] = "ChoicesPanelSize"

    def invoke(self, name, **args):
        graph = GraphRecorder.definitions[name]
        graph.variables = self.variables
        graph.controls = self.controls
        graph.captions = self.captions
        graph.loaded.clear()
        graph.execute(graph.start, args)

    def choices(self, reward, can_extract, cards=("甲", "乙", "丙"), *, details=None, subtitles=None):
        fields = {field: "" for field in self.author.CHOICE_FIELDS}
        for index, title in enumerate(cards, start=1):
            fields[f"Title{index}"] = title
            if subtitles:
                fields[f"Subtitle{index}"] = subtitles[index - 1]
            fields[f"Detail{index}"] = details[index - 1] if details else f"说明 {index}"
        self.invoke("ShowChoices", Reward=reward, CanExtract=can_extract, **fields)

    def assert_panel(self, expected=None, page=0):
        visible = tuple(panel for panel in self.author.CONTAINERS if self.controls.get(panel))
        self.assertEqual(visible, (expected,) if expected else ())
        self.assertEqual(self.variables["RglPanelPage"], page)
        self.assertIs(self.variables["RglModalOpen"], bool(page))
        self.assertIs(self.controls["ModalBackdrop"], bool(page))
        for control in ("AcceptButton", "BackButton"):
            self.assertIs(self.controls[control], page == 3)

    def test_public_graph_signatures(self):
        self.assertEqual(self.declarations, {
            "ShowChoices": [("Reward", "bool"), ("Title1", "text"), ("Subtitle1", "text"),
                            ("Detail1", "text"), ("Title2", "text"), ("Subtitle2", "text"),
                            ("Detail2", "text"), ("Title3", "text"), ("Subtitle3", "text"),
                            ("Detail3", "text"), ("CanExtract", "bool")],
            "SetChoicesCompact": [("Compact", "bool")],
            "ShowExtractConfirmation": [],
            "HideChoices": [],
            "ShowProgress": [("StageText", "text"), ("ObjectiveText", "text")],
            "HideProgress": [],
            "SetHoldCurtain": [("Visible", "bool")],
            "ShowRoomPreviews": [("Path1", "string"), ("Path2", "string"), ("Path3", "string")],
            "ShowBoonArt": [("Trait1", "string"), ("Trait2", "string"), ("Trait3", "string")],
            "ShowGearArt": [("Id1", "string"), ("Id2", "string"), ("Id3", "string")],
            "ResolveGearArt": [("ItemId", "string")],
            "SetRerolls": [("Visible", "bool"), ("Left1", "int"), ("Left2", "int"), ("Left3", "int")],
            "ShowVictory": [],
        })

    def test_room_choices_cannot_fold_or_extract(self):
        self.choices(False, True)
        self.invoke("SetChoicesCompact", Compact=True)
        self.invoke("ShowExtractConfirmation")
        self.assert_panel("ChoicesPanel", 1)
        self.assertTrue(self.controls["RoomHeading"])
        self.assertTrue(self.controls["RoomClickHint"])
        self.assertFalse(self.controls["ChoiceExtract"])
        self.assertFalse(self.controls["FoldButton"])
        self.assertFalse(self.controls["ExtractButton"])

    def test_reward_fold_confirm_cancel_and_restore(self):
        self.choices(True, True)
        self.assert_panel("ChoicesPanel", 2)
        self.assertTrue(self.controls["ChoiceExtract"])
        self.assertTrue(self.controls["FoldButton"])
        self.assertTrue(self.controls["ExtractButton"])
        self.assertFalse(self.controls["RoomClickHint"])
        self.invoke("SetChoicesCompact", Compact=True)
        self.assert_panel("CompactPanel")
        self.assertTrue(self.controls["CompactExtract"])
        self.invoke("ShowExtractConfirmation")
        self.assert_panel("ConfirmPanel", 3)
        self.invoke("SetChoicesCompact", Compact=True)
        self.assert_panel("CompactPanel")
        self.invoke("SetChoicesCompact", Compact=False)
        self.assert_panel("ChoicesPanel", 2)
        self.assertEqual(self.captions["Detail3"], "说明 3")

    def test_missing_card_and_unavailable_exit_are_hidden(self):
        self.choices(True, False, ("甲", "乙"))
        self.assertTrue(self.controls["OptionCard1"])
        self.assertTrue(self.controls["Pick1"])
        self.assertFalse(self.controls["OptionCard3"])
        self.assertFalse(self.controls["Pick3"])
        self.assertFalse(self.controls["ChoiceExtract"])
        self.invoke("SetRerolls", Visible=True, Left1=5, Left2=5, Left3=5)
        self.assertTrue(self.controls["Roll1"])
        self.assertTrue(self.controls["Roll2"])
        self.assertFalse(self.controls["Roll3"])
        self.invoke("ShowExtractConfirmation")
        self.assert_panel("ChoicesPanel", 2)

    def test_refresh_labels_follow_each_slot_through_fold_and_confirmation(self):
        self.choices(True, True)
        self.invoke("SetRerolls", Visible=True, Left1=5, Left2=0, Left3=1)
        for index, available in enumerate((True, False, True), 1):
            self.assertTrue(self.controls[f"RerollPanel{index}"])
            self.assertEqual(self.controls[f"RerollReady{index}"], available)
            self.assertEqual(self.controls[f"RerollUsed{index}"], not available)
            self.assertEqual(self.controls[f"Roll{index}"], available)
        self.assertEqual(self.captions["RerollCount1"], "剩 5 次")
        self.assertEqual(self.captions["RerollCount3"], "剩 1 次")
        self.invoke("SetChoicesCompact", Compact=True)
        self.assert_panel("CompactPanel")
        self.invoke("ShowExtractConfirmation")
        self.assert_panel("ConfirmPanel", 3)
        self.invoke("SetChoicesCompact", Compact=False)
        self.assert_panel("ChoicesPanel", 2)
        self.assertTrue(self.controls["RerollUsed2"])
        self.assertTrue(self.controls["RerollReady1"])
        self.assertTrue(self.controls["RerollReady3"])
        self.invoke("SetRerolls", Visible=True, Left1=6, Left2=-1, Left3=0)
        self.assertTrue(all(self.controls[f"RerollUsed{i}"] for i in (1, 2, 3)))
        self.assertFalse(any(self.controls[f"Roll{i}"] for i in (1, 2, 3)))
        self.invoke("SetRerolls", Visible=False, Left1=5, Left2=5, Left3=5)
        self.assertFalse(any(self.controls[f"RerollPanel{i}"] for i in (1, 2, 3)))
        self.assertFalse(any(self.controls[f"Roll{i}"] for i in (1, 2, 3)))

    def test_room_and_recovery_never_show_refresh_labels(self):
        self.choices(True, True)
        self.invoke("SetRerolls", Visible=True, Left1=0, Left2=0, Left3=0)
        self.choices(False, False)
        self.invoke("SetRerolls", Visible=True, Left1=5, Left2=5, Left3=5)
        self.assertFalse(any(self.controls[f"RerollPanel{i}"] for i in (1, 2, 3)))
        self.choices(True, True, ("继续下一关",))
        self.assertTrue(self.controls["RecoveryHeading"])
        self.assertFalse(self.controls["RewardHeading"])
        self.assert_rect("OptionCard1", self.author.reward_card_rect(1, recovery=True))
        self.invoke("SetRerolls", Visible=True, Left1=5, Left2=5, Left3=5)
        self.assertFalse(any(self.controls[f"RerollPanel{i}"] for i in (1, 2, 3)))
        self.invoke("SetChoicesCompact", Compact=True)
        self.assert_panel("CompactPanel")
        self.assertTrue(self.controls["ExpandRecoveryCaption"])
        self.choices(True, True)
        self.assert_rect("OptionCard1", self.author.reward_card_rect(1))
        self.assertTrue(self.controls["RewardHeading"])
        self.assertFalse(self.controls["RecoveryHeading"])
        self.assertTrue(self.controls["CompactHeading"])

    def assert_rect(self, name, rect):
        x, y, width, height = rect
        self.assertEqual(self.controls[f"{name}Position"], f"(X={x},Y={y})")
        self.assertEqual(self.controls[f"{name}Size"], f"(X={width},Y={height})")

    def test_reward_layout_preserves_six_base_and_five_extra_lines_on_redraw(self):
        base = "护甲 +33\n移速 −10\n爆头伤害减免 +15%\n力量 +3\n体魄 +3\n幸运 +20"
        affixes = "全属性 +1\n魔法伤害减免 +5.1%\n普通交互速度 +2.2%\n投射物伤害减免 +3.4%\n动作速度 +3.5%"
        full = f"独特 · 头部　{base}　{affixes}"
        self.choices(True, True, details=(full, "精良 · 双手武器　武器伤害 40", "恢复生命值"),
                     subtitles=("独特 · 头部", "", "消耗品"))
        self.assert_panel("ChoicesPanel", 2)
        self.assertEqual(self.controls["ChoicesPanelSizeWidth"], self.author.REWARD_WIDTH)
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.REWARD_HEIGHT)
        self.assertEqual(self.captions["Detail1"], "独特 · 头部")
        self.assertFalse(self.controls["Detail1"])
        self.assertTrue(self.controls["Detail2"])
        self.assertEqual(self.captions["RewardBase1"], base)
        self.assertEqual(self.captions["RewardAffixes1"], affixes)
        self.assertTrue(self.controls["RewardBase1"])
        self.assertTrue(self.controls["RewardAffixes1"])
        self.assertEqual(self.captions["RewardBase2"], "武器伤害 40")
        self.assertFalse(self.controls["RewardAffixes2"])
        self.assertEqual(self.captions["Detail3"], "恢复生命值")
        self.assertFalse(self.controls["RewardBase3"])
        self.assertFalse(self.controls["RewardAffixes3"])
        self.assert_rect("OptionCard1", self.author.reward_card_rect(1))
        self.assert_rect("Pick1", (0, 0, self.author.REWARD_CARD_WIDTH, self.author.REWARD_CARD_HEIGHT))
        self.assert_rect("Detail1", self.author.REWARD_DETAIL)
        self.assert_rect("Detail3", self.author.REWARD_DETAIL_FULL)

        self.choices(True, True, details=("精良 · 单手武器　　最大生命值 +2", "", ""))
        self.assertEqual(self.captions["RewardBase1"], "")
        self.assertFalse(self.controls["RewardBase1"])
        self.assertEqual(self.captions["RewardAffixes1"], "最大生命值 +2")
        self.assertTrue(self.controls["RewardAffixes1"])
        self.choices(False, False)
        self.assertEqual(self.controls["ChoicesPanelSizeWidth"], self.author.CHOICES_WIDTH)
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.CHOICES_HEIGHT)
        self.assertFalse(self.controls["RewardAffixes1"])
        self.assertFalse(self.controls["RewardFace1"])
        self.assertTrue(self.controls["Compass1"])
        self.assertTrue(self.controls["Detail1"])
        self.assert_rect("Detail1", self.author.DETAIL_GEAR)

    def test_closing_choices_does_not_drop_combat_progress(self):
        self.invoke("ShowProgress", StageText="第 3 / 15 关", ObjectiveText="击败敌人 2 / 7")
        self.choices(True, True)
        self.invoke("HideChoices")
        self.invoke("ShowExtractConfirmation")
        self.invoke("SetChoicesCompact", Compact=False)
        self.assert_panel()
        for control in self.author.POINTERS:
            self.assertFalse(self.controls[control], control)
        self.assertTrue(self.controls["ProgressPanel"])
        self.invoke("HideProgress")
        self.assertFalse(self.controls["ProgressPanel"])

    def test_curtain_tracks_world_without_changing_modal_state(self):
        self.choices(False, False)
        self.assertTrue(self.variables["RglHoldCurtain"])
        self.assertTrue(self.controls["HoldCurtain"])
        self.invoke("SetHoldCurtain", Visible=True)
        self.assertTrue(self.variables["RglHoldCurtain"])
        self.assertTrue(self.controls["HoldCurtain"])
        self.assert_panel("ChoicesPanel", 1)
        self.invoke("HideChoices")
        self.assertTrue(self.controls["HoldCurtain"])
        self.invoke("SetHoldCurtain", Visible=False)
        self.assertFalse(self.variables["RglHoldCurtain"])
        self.assertFalse(self.controls["HoldCurtain"])
        self.assert_panel()

    def test_single_banner_changes_content_in_place(self):
        self.invoke("ShowProgress", StageText="废墟 · 1/15", ObjectiveText="目标达成")
        self.choices(True, True)
        for compact in (True, False, True):
            self.invoke("SetChoicesCompact", Compact=compact)
            self.assertTrue(self.controls["ProgressPanel"])
            self.assertEqual(self.controls["ObjectiveText"], not compact)
            self.assertEqual(self.controls["CompactPanel"], compact)
        self.invoke("ShowVictory")
        self.assertTrue(self.controls["VictoryPanel"])
        self.assertFalse(self.controls["CompactPanel"])
        self.assertFalse(self.controls["ObjectiveText"])

    def test_victory_leaves_camera_unblocked_and_can_open_exit_confirmation(self):
        self.choices(True, True)
        self.variables["RglPanelCommand"] = 7
        self.invoke("ShowVictory")
        self.assert_panel("VictoryPanel")
        self.assertEqual(self.variables["RglPanelCommand"], 0)
        self.assertTrue(self.variables["ExtractAllowed"])
        self.invoke("SetChoicesCompact", Compact=True)
        self.assert_panel("VictoryPanel")
        self.invoke("ShowExtractConfirmation")
        self.assert_panel("ConfirmPanel", 3)
        self.invoke("ShowVictory")
        self.assert_panel("VictoryPanel")

    def test_gear_art_uses_local_ids_and_room_redraw_clears_all_three_slots(self):
        rows = json.loads(Path(self.author.__file__).with_name("gear_icons.json").read_text(encoding="utf-8-sig"))
        samples = tuple(list(rows.items())[:3])
        paths = {entry["path"] for _, entry in samples}
        self.choices(True, True)
        with patch.object(GraphRecorder, "textures", paths):
            self.invoke("ShowGearArt", **{f"Id{i}": name for i, (name, _) in enumerate(samples, 1)})
            for index, (_, entry) in enumerate(samples, 1):
                self.assertTrue(self.controls[f"GearIcon{index}"])
                self.assertEqual(self.controls[f"GearIcon{index}Brush"], entry["path"])
                self.assertEqual(self.controls[f"GearBox{index}Width"], entry["width"])
                self.assertEqual(self.controls[f"GearBox{index}Height"], entry["height"])
            self.choices(False, False)
            self.invoke("ShowGearArt", Id1=samples[0][0], Id2=samples[1][0], Id3=samples[2][0])
        for index in range(1, 4):
            self.assertFalse(self.controls[f"GearIcon{index}"])
            self.assertIsNone(self.controls[f"GearIcon{index}Brush"])

    def assert_boon_card(self, slot, tile=None, *, reward=False):
        self.assertIs(self.controls[f"BoonArt{slot}"], tile is not None)
        rect = self.author.REWARD_DETAIL_FULL if reward else (
            self.author.DETAIL_GEAR if tile is None else self.author.DETAIL_BOON)
        self.assert_rect(f"Detail{slot}", rect)
        if tile is not None:
            self.assertEqual(self.controls[f"BoonTile{slot}Position"], f"(X={-56 * (tile % 5)},Y={-56 * (tile // 5)})")

    def test_all_boon_tiles_map_to_the_correct_atlas_cells_on_every_card(self):
        tiles = ("physical-power", "strength", "armor-penetration", "armor-rating", "magic-resistance",
                 "max-health", "fighter-defense-mastery", "move-speed", "action-speed", "cooldown-reduction")
        self.choices(False, False)
        self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="preview-b", Path3="preview-c")
        for offset in range(len(tiles)):
            indices = [(offset + slot - 1) % len(tiles) for slot in (1, 2, 3)]
            self.invoke("ShowBoonArt", **{f"Trait{slot}": tiles[tile] for slot, tile in enumerate(indices, 1)})
            for slot, tile in enumerate(indices, 1):
                with self.subTest(slot=slot, trait=tiles[tile]):
                    self.assert_boon_card(slot, tile)
                    self.assertTrue(self.controls[f"Pick{slot}"])
                    self.assertTrue(self.controls[f"PreviewPick{slot}"])
                    self.assertEqual(self.captions[f"Detail{slot}"], f"说明 {slot}")

    def test_boon_art_is_recycled_for_three_cards_and_ignored_off_the_map(self):
        valid = {"Trait1": "physical-power", "Trait2": "max-health", "Trait3": "cooldown-reduction"}
        self.choices(False, False)
        self.invoke("ShowBoonArt", **valid)
        self.invoke("ShowBoonArt", Trait1="", Trait2="unrecognized-trait", Trait3=valid["Trait3"])
        self.assert_boon_card(1)
        self.assert_boon_card(2)
        self.assert_boon_card(3, 9)
        self.choices(False, False, ("甲", "乙"))
        self.invoke("ShowBoonArt", **valid)
        self.assert_boon_card(1, 0)
        self.assert_boon_card(2, 5)
        self.assert_boon_card(3)

        for transition in ("preview redraw", "close", "reward", "recovery", "choose again"):
            with self.subTest(transition=transition):
                self.choices(False, False)
                self.invoke("ShowBoonArt", **valid)
                for slot, tile in enumerate((0, 5, 9), 1):
                    self.assert_boon_card(slot, tile)
                if transition == "preview redraw":
                    self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="preview-b", Path3="preview-c")
                elif transition == "close":
                    self.invoke("HideChoices")
                elif transition == "reward":
                    self.choices(True, True)
                elif transition == "recovery":
                    self.choices(True, True, ("继续下一关",))
                else:
                    self.choices(False, False)
                reward = transition in ("reward", "recovery")
                for slot in (1, 2, 3):
                    self.assert_boon_card(slot, reward=reward)
                if transition in ("close", "reward", "recovery"):
                    self.invoke("ShowBoonArt", **valid)
                    for slot in (1, 2, 3):
                        self.assert_boon_card(slot, reward=reward)

    def test_previews_map_only_valid_texture_paths_to_their_cards(self):
        self.choices(False, False)
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.CHOICES_HEIGHT)
        self.invoke("ShowRoomPreviews", Path1="", Path2="preview-b", Path3="wrong-class")
        self.assertEqual(self.controls["LoadAttempts"], ["preview-b", "wrong-class"])
        self.assertIsNone(self.controls["RoomPreview1"])
        self.assertEqual(self.controls["RoomPreview2"], "preview-b")
        self.assertIsNone(self.controls["RoomPreview3"])
        self.assertFalse(self.controls["PreviewPanel1"])
        self.assertTrue(self.controls["PreviewPanel2"])
        self.assertFalse(self.controls["PreviewPanel3"])
        self.assertFalse(self.controls["PreviewPick1"])
        self.assertTrue(self.controls["PreviewPick2"])
        self.assertFalse(self.controls["PreviewPick3"])
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.PREVIEW_HEIGHT)
        self.assertEqual(self.captions["Title2"], "乙")
        self.invoke("ShowRoomPreviews", Path1="missing", Path2="", Path3="")
        self.assertIsNone(self.controls["RoomPreview1"])
        self.assertFalse(self.controls["PreviewPanel1"])
        self.assertFalse(self.controls["PreviewPick2"])
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.CHOICES_HEIGHT)

    def test_redraw_and_close_clear_preview_brushes_and_panel_height(self):
        self.choices(False, False)
        self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="preview-b", Path3="preview-c")
        self.invoke("ShowRoomPreviews", Path1="", Path2="", Path3="")
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.CHOICES_HEIGHT)
        self.assertIsNone(self.controls["RoomPreview2"])
        self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="", Path3="")
        self.choices(True, True)
        self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="preview-b", Path3="preview-c")
        self.assertEqual(len(self.controls["LoadAttempts"]), 4)
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.REWARD_HEIGHT)
        self.assertIsNone(self.controls["RoomPreview1"])
        self.choices(False, False, ("甲", "乙"))
        self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="", Path3="preview-c")
        self.assertEqual(len(self.controls["LoadAttempts"]), 5)
        self.assertIsNone(self.controls["RoomPreview3"])
        self.assertFalse(self.controls["PreviewPick3"])
        self.invoke("HideChoices")
        self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="", Path3="")
        self.assertEqual(len(self.controls["LoadAttempts"]), 5)
        self.assertEqual(self.controls["ChoicesPanelSize"], self.author.CHOICES_HEIGHT)
        self.assertIsNone(self.controls["RoomPreview1"])

    def test_transitions_and_redraws_clear_prior_commands(self):
        self.variables["RglPanelCommand"] = 1
        self.choices(False, False)
        self.assertEqual(self.variables["RglPanelCommand"], 0)
        self.variables["RglPanelCommand"] = 2
        self.invoke("ShowRoomPreviews", Path1="preview-a", Path2="", Path3="")
        self.assertEqual(self.variables["RglPanelCommand"], 0)
        self.choices(True, True)
        transitions = (
            ("SetRerolls", {"Visible": True, "Left1": 0, "Left2": 5, "Left3": 1}),
            ("SetChoicesCompact", {"Compact": True}),
            ("ShowExtractConfirmation", {}),
            ("SetChoicesCompact", {"Compact": False}),
            ("HideChoices", {}),
        )
        for name, args in transitions:
            with self.subTest(name=name):
                self.variables["RglPanelCommand"] = 9
                self.invoke(name, **args)
                self.assertEqual(self.variables["RglPanelCommand"], 0)


if __name__ == "__main__":
    unittest.main()
