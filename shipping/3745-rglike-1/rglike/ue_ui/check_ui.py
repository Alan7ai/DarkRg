"""Exercise the generated choices widget in the isolated editor project."""

import json
from pathlib import Path

import unreal as u

from author_ui import (ASSET_PATH, CARD_HEIGHT, CARD_LEFT, CARD_TOP, CARD_WIDTH, CARDS, CHOICES_HEIGHT,
                       CHOICES_WIDTH, CONTAINERS, FUNCTIONS, POINTER_PANELS, POINTERS, PREVIEW_HEIGHT,
                       REWARD_AFFIXES, REWARD_BASE, REWARD_CARD_HEIGHT, REWARD_CARD_WIDTH, REWARD_DETAIL,
                       REWARD_DETAIL_FULL, REWARD_HEIGHT, REWARD_WIDTH, reward_card_rect, reward_reroll_rect)


DEFAULT_TEXTURE = "/Engine/EngineResources/DefaultTexture.DefaultTexture"
WHITE_TEXTURE = "/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"
WRONG_ASSET_TYPE = "/Engine/EngineFonts/Roboto.Roboto"
MISSING_OBJECT = "/Engine/EngineResources/DefaultTexture.MissingRglRoomPreview"


def verify_widget(world_context, asset=None):
    asset = asset or u.load_asset(ASSET_PATH)
    assert asset and u.BlueprintEditorLibrary.compile_blueprint(asset)
    for name in FUNCTIONS:
        graph = u.BlueprintGraphEditor.get_graph_editor_by_name(asset, name)
        assert graph and not graph.list_nodes_with_errors(), name

    tool = u.get_default_object(u.load_class(None, "/Script/UMGToolSet.UMGToolSet"))
    expected_labels = {"CompactToggleKey": "F1", "ExpandShortcutKey": "F1",
                       "CompactToggleCaption": "收起",
                       "RoomClickHint": "点击地图进入区块，附带的强化将在本局持续生效",
                       "ChoiceExtractShortcutKey": "F2",
                       "CompactExitShortcutKey": "F2", "ConfirmExitShortcutKey": "F2",
                       "CancelExitShortcutKey": "退格键", "ConfirmExitCaption": "确认撤离",
                       "CancelExitCaption": "返回探索",
                       "RewardFooter": "点击装备领取，每格刷新次数独立计算",
                       "ConfirmDetail": "随身战利品寄回大厅，本局强化重置。",
                       "VictoryCaption": "首领已击败  ·  可以搜刮战利品",
                       "FinishShortcutKey": "F2", "FinishCaption": "结束并回大厅",
                       **{f"RerollCaption{i}": "刷新此格" for i in CARDS}}
    labels = {str(item.widget.get_name()): str(item.widget.get_text())
              for item in tool.call_method("GetWidgets", (asset,)).widgets
              if str(item.widget.get_name()) in expected_labels}
    assert labels == expected_labels, labels

    library = u.get_default_object(u.load_class(None, "/Script/UMG.WidgetBlueprintLibrary"))
    overlay = library.call_method("Create", (world_context, asset.generated_class(), None))
    assert overlay
    assert overlay.get_editor_property("is_focusable")
    shown = u.SlateVisibility.HIT_TEST_INVISIBLE
    child_hits = u.SlateVisibility.SELF_HIT_TEST_INVISIBLE
    pointer_hits = u.SlateVisibility.VISIBLE
    hidden = u.SlateVisibility.COLLAPSED

    def control(name):
        result = overlay.get_editor_property(name)
        assert result, name
        return result

    def expect_visibility(name, expected):
        actual = control(name).get_visibility()
        assert actual == expected, (name, actual, expected)

    def panel(expected=None, page=0):
        for name in CONTAINERS:
            active = child_hits if name in POINTER_PANELS else shown
            expect_visibility(name, active if name == expected else hidden)
        assert overlay.get_editor_property("RglPanelPage") == page
        assert overlay.get_editor_property("RglModalOpen") == bool(page)
        assert overlay.get_editor_property("RglPanelCommand") == 0
        expect_visibility("ModalBackdrop", pointer_hits if page else hidden)
        for name in ("AcceptButton", "BackButton"):
            expect_visibility(name, pointer_hits if page == 3 else hidden)

    def expect_text(name, expected):
        actual = str(control(name).get_text())
        assert actual == expected, (name, actual, expected)

    def invoke(name, *args):
        overlay.call_method(name, args)

    def expect_rect(name, rect):
        slot = control(name).get_editor_property("slot")
        position, size = slot.get_position(), slot.get_size()
        actual = (position.x, position.y, size.x, size.y)
        assert actual == rect, (name, actual, rect)

    def expect_gear_cleared():
        for index in CARDS:
            name = f"GearIcon{index}"
            assert not control(name).get_editor_property("brush").get_editor_property("resource_object"), name
            expect_visibility(name, hidden)

    def expect_previews(paths, *, reward=False):
        height = REWARD_HEIGHT if reward else (PREVIEW_HEIGHT if any(paths) else CHOICES_HEIGHT)
        size = control("ChoicesPanelSize")
        assert size.get_editor_property("height_override") == height
        assert size.get_editor_property("width_override") == (REWARD_WIDTH if reward else CHOICES_WIDTH)
        for index, expected in zip(CARDS, paths):
            image = control(f"RoomPreview{index}")
            brush = image.get_editor_property("brush")
            resource = brush.get_editor_property("resource_object")
            actual = resource.get_path_name() if resource else ""
            assert actual == expected, (index, actual, expected)
            assert image.get_editor_property("render_transform").angle == 0
            expect_visibility(f"PreviewPanel{index}", child_hits if expected else hidden)
            expect_visibility(f"PreviewPick{index}", pointer_hits if expected else hidden)

    for name in (*POINTERS, "ModalBackdrop"):
        button = control(name)
        assert isinstance(button, u.Button), name
        assert not button.get_editor_property("is_focusable"), name
        assert button.get_editor_property("click_method") == u.ButtonClickMethod.DOWN_AND_UP, name
        expect_visibility(name, hidden)

    cards = ("倒塌的庭院", "废墟", "击败 7 个敌人", "碎裂石门", "西翼", "击败 6 个敌人",
             "回廊", "北入口", "击败 8 个敌人")
    panel()
    expect_visibility("ProgressPanel", hidden)
    expect_visibility("HoldCurtain", hidden)
    assert not overlay.get_editor_property("RglHoldCurtain")
    expect_gear_cleared()
    expect_previews(("", "", ""))

    invoke("ShowProgress", "遗忘城堡 · 10/15 · 首领", "选择区块 · 强化持续到本局结束")
    expect_visibility("ProgressPanel", shown)
    expect_text("StageText", "遗忘城堡 · 10/15 · 首领")
    expect_text("ObjectiveText", "选择区块 · 强化持续到本局结束")
    invoke("ShowChoices", False, *cards, True)
    panel("ChoicesPanel", 1)
    expect_rect("OptionCard1", (CARD_LEFT, CARD_TOP, CARD_WIDTH, CARD_HEIGHT))
    expect_visibility("RoomHeading", shown)
    expect_text("RoomHeading", "选择下一区块")
    expect_visibility("ChoiceExtract", hidden)
    expect_visibility("FoldButton", hidden)
    for index in CARDS:
        expect_visibility(f"OptionCard{index}", child_hits)
        expect_visibility(f"Pick{index}", pointer_hits)
    expect_text("Title1", cards[0])
    expect_text("Subtitle2", cards[4])
    expect_text("Detail3", cards[8])
    expect_previews(("", "", ""))
    invoke("ShowRoomPreviews", DEFAULT_TEXTURE, "", WHITE_TEXTURE)
    expect_previews((DEFAULT_TEXTURE, "", WHITE_TEXTURE))
    invoke("ShowRoomPreviews", "", WRONG_ASSET_TYPE, MISSING_OBJECT)
    expect_previews(("", "", ""))
    expect_text("Title1", cards[0])
    invoke("SetChoicesCompact", True)
    invoke("ShowExtractConfirmation")
    panel("ChoicesPanel", 1)

    assert overlay.get_editor_property("RglHoldCurtain")
    expect_visibility("HoldCurtain", shown)
    invoke("SetHoldCurtain", True)
    assert overlay.get_editor_property("RglHoldCurtain")
    expect_visibility("HoldCurtain", shown)
    panel("ChoicesPanel", 1)
    invoke("SetHoldCurtain", False)
    assert not overlay.get_editor_property("RglHoldCurtain")
    expect_visibility("HoldCurtain", hidden)
    invoke("ShowRoomPreviews", DEFAULT_TEXTURE, "", "")
    expect_previews((DEFAULT_TEXTURE, "", ""))

    base = "护甲 +33\n移速 −10\n爆头伤害减免 +15%\n力量 +3\n体魄 +3\n幸运 +20"
    affixes = "全属性 +1\n魔法伤害减免 +5.1%\n普通交互速度 +2.2%\n投射物伤害减免 +3.4%\n动作速度 +3.5%"
    rewards = ("重盔", "独特 · 头部", f"独特 · 头部　{base}　{affixes}",
               "治疗药水", "消耗品", "恢复生命值", "", "", "")
    control("PreviewPick1").on_clicked.broadcast()
    assert overlay.get_editor_property("RglPanelCommand") == 1
    invoke("ShowChoices", True, *rewards, False)
    panel("ChoicesPanel", 2)
    expect_visibility("RewardHeading", shown)
    expect_visibility("ChoiceExtract", hidden)
    expect_visibility("ExtractButton", hidden)
    expect_visibility("FoldButton", pointer_hits)
    expect_previews(("", "", ""), reward=True)
    invoke("ShowRoomPreviews", DEFAULT_TEXTURE, WHITE_TEXTURE, DEFAULT_TEXTURE)
    expect_previews(("", "", ""), reward=True)
    expect_text("Detail1", "独特 · 头部")
    expect_visibility("Detail1", hidden)
    expect_visibility("Detail2", shown)
    expect_text("RewardBase1", base)
    expect_text("RewardAffixes1", affixes)
    expect_visibility("RewardBase1", shown)
    expect_visibility("RewardAffixes1", shown)
    expect_visibility("RewardAffixes2", hidden)
    expect_rect("Detail1", REWARD_DETAIL)
    expect_rect("Detail2", REWARD_DETAIL_FULL)
    expect_rect("RewardBase1", REWARD_BASE)
    expect_rect("RewardAffixes1", REWARD_AFFIXES)
    base_color = control("RewardBase1").get_editor_property("color_and_opacity").get_editor_property("specified_color")
    affix_color = control("RewardAffixes1").get_editor_property("color_and_opacity").get_editor_property("specified_color")
    assert (base_color.r, base_color.g, base_color.b) != (affix_color.r, affix_color.g, affix_color.b)
    for index in CARDS:
        expect_visibility(f"OptionCard{index}", child_hits if index != 3 else hidden)
        expect_visibility(f"Pick{index}", pointer_hits if index != 3 else hidden)
        expect_rect(f"OptionCard{index}", reward_card_rect(index))
        expect_rect(f"Pick{index}", (0, 0, REWARD_CARD_WIDTH, REWARD_CARD_HEIGHT))
        expect_rect(f"RerollPanel{index}", reward_reroll_rect(index))

    rewards = rewards[:6] + ("战斧", "装备 · 优秀 武器", "武器伤害 35")
    invoke("ShowChoices", True, *rewards, True)
    expect_visibility("ChoiceExtract", child_hits)
    expect_visibility("ExtractButton", pointer_hits)
    invoke("SetRerolls", True, 5, 0, 1)
    for index in CARDS:
        available = index != 2
        expect_visibility(f"RerollPanel{index}", child_hits)
        expect_visibility(f"RerollReady{index}", shown if available else hidden)
        expect_visibility(f"RerollUsed{index}", hidden if available else shown)
        expect_visibility(f"Roll{index}", pointer_hits if available else hidden)
        expect_text(f"RerollUsed{index}", "次数已用完")
    expect_text("RerollCount1", "剩 5 次")
    expect_text("RerollCount3", "剩 1 次")
    control("Roll1").on_clicked.broadcast()
    assert overlay.get_editor_property("RglPanelCommand") == 7
    invoke("SetChoicesCompact", True)
    panel("CompactPanel")
    expect_visibility("CompactExtract", shown)
    expect_text("CompactHeading", "目标达成")
    expect_visibility("ObjectiveText", hidden)
    assert control("CompactPanel").get_parent() == control("ProgressPanel")
    expect_text("ExpandCaption", "领取奖励并前进")
    invoke("ShowExtractConfirmation")
    panel("ConfirmPanel", 3)
    invoke("SetChoicesCompact", True)
    panel("CompactPanel")
    invoke("SetChoicesCompact", False)
    panel("ChoicesPanel", 2)
    expect_text("Detail2", rewards[5])
    expect_visibility("RerollUsed2", shown)
    expect_visibility("RerollReady1", shown)
    expect_visibility("RerollReady3", shown)
    invoke("SetRerolls", True, 6, -1, 0)
    for index in CARDS:
        expect_visibility(f"RerollUsed{index}", shown)
        expect_visibility(f"Roll{index}", hidden)
        control(f"Roll{index}").on_clicked.broadcast()
        assert overlay.get_editor_property("RglPanelCommand") == 0
    invoke("SetRerolls", False, 5, 5, 5)
    for index in CARDS:
        expect_visibility(f"RerollPanel{index}", hidden)
        expect_visibility(f"Roll{index}", hidden)

    invoke("ShowChoices", True, "继续下一关", "物品发放未确认", "保留背包现状。", *("",) * 6, True)
    invoke("SetRerolls", True, 5, 5, 5)
    expect_visibility("RecoveryHeading", shown)
    expect_visibility("RewardHeading", hidden)
    expect_rect("OptionCard1", reward_card_rect(1, recovery=True))
    expect_visibility("RewardBase1", hidden)
    expect_visibility("RewardAffixes1", hidden)
    expect_text("RewardAffixes1", "")
    for index in CARDS:
        expect_visibility(f"RerollPanel{index}", hidden)
    invoke("SetChoicesCompact", True)
    panel("CompactPanel")
    expect_text("ExpandRecoveryCaption", "查看恢复选项")

    icons = json.loads(Path(__file__).with_name("gear_icons.json").read_text(encoding="utf-8-sig"))
    item_id, gear = next(iter(icons.items()))
    invoke("ResolveGearArt", item_id)
    assert overlay.get_editor_property("ResolvedIcon") == gear["path"]
    assert overlay.get_editor_property("ResolvedWidth") == gear["width"]
    assert overlay.get_editor_property("ResolvedHeight") == gear["height"]
    invoke("ResolveGearArt", DEFAULT_TEXTURE)
    assert not overlay.get_editor_property("ResolvedIcon")
    texture = u.load_asset(DEFAULT_TEXTURE)
    assert texture
    for index in CARDS:
        image = control(f"GearIcon{index}")
        image.set_brush_from_texture(texture, True)
        image.set_visibility(shown)
    invoke("ShowChoices", False, *cards, False)
    expect_rect("OptionCard1", (CARD_LEFT, CARD_TOP, CARD_WIDTH, CARD_HEIGHT))
    expect_rect("Pick1", (0, 0, CARD_WIDTH, CARD_HEIGHT))
    expect_visibility("RewardFace1", hidden)
    expect_visibility("Compass1", shown)
    expect_visibility("Detail1", shown)
    expect_gear_cleared()
    invoke("ShowGearArt", item_id, item_id, item_id)
    expect_gear_cleared()
    invoke("ShowRoomPreviews", "", WHITE_TEXTURE, "")
    expect_previews(("", WHITE_TEXTURE, ""))
    invoke("HideChoices")
    panel()
    for name in POINTERS:
        expect_visibility(name, hidden)
    expect_previews(("", "", ""))
    invoke("ShowRoomPreviews", DEFAULT_TEXTURE, WHITE_TEXTURE, DEFAULT_TEXTURE)
    expect_previews(("", "", ""))
    invoke("ShowExtractConfirmation")
    invoke("SetChoicesCompact", True)
    panel()
    invoke("ShowVictory")
    panel("VictoryPanel")
    assert control("VictoryPanel").get_parent() == control("ProgressPanel")
    expect_visibility("ObjectiveText", hidden)
    assert overlay.get_editor_property("ExtractAllowed")
    invoke("SetChoicesCompact", True)
    panel("VictoryPanel")
    control("ExtractButton").on_clicked.broadcast()
    assert overlay.get_editor_property("RglPanelCommand") == 0
    invoke("ShowExtractConfirmation")
    panel("ConfirmPanel", 3)
    invoke("RglQueuePanelCommand", 4)
    assert overlay.get_editor_property("RglPanelCommand") == 4
    invoke("ShowVictory")
    panel("VictoryPanel")
    invoke("HideChoices")
    panel()
    expect_visibility("ProgressPanel", shown)
    invoke("HideProgress")
    expect_visibility("ProgressPanel", hidden)
    overlay.remove_from_parent()
    u.log("Roguelike curtain, victory, gear, modals, previews, rerolls, recovery and extraction verified")
