"""Capture the authored choice layout without starting Unreal."""

import argparse
import json
from itertools import combinations
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def surface(include_reward=False):
    unreal = MagicMock()
    unreal.Vector2D.side_effect = lambda x=0, y=0: (x, y)
    unreal.Anchors.side_effect = lambda first, last: (first, last)
    unreal.Margin.side_effect = lambda *args: args
    unreal.LinearColor.side_effect = lambda *args: args
    unreal.SlateColor.side_effect = lambda value: value
    classes = ("CanvasPanel", "ScaleBox", "SizeBox", "Image", "TextBlock", "Button", "Border")
    for name in classes:
        setattr(unreal, name, name)
    art = SimpleNamespace(ART=("WarRoom", "HeraldPlate", "RelicCard", "Astrolabe", "TraitAtlas"),
                          texture=lambda _unreal, name: name)
    records = {}

    def enum_name(value):
        return value._extract_mock_name().split(".")[-1]

    def add_widget(_blueprint, kind, name, parent, _index):
        record = records[name] = {"parent": parent.name if parent else None, "type": kind}
        widget = MagicMock()
        widget.name = name
        widget.set_visibility.side_effect = lambda value: record.update(visibility=enum_name(value))
        widget.set_clipping.side_effect = lambda value: record.update(clipping=enum_name(value))
        widget.set_brush_from_texture.side_effect = lambda texture, _match_size: record.update(texture=texture)
        widget.set_brush_color.side_effect = lambda value: record.update(brush_color=value)
        widget.set_color_and_opacity.side_effect = lambda value: record.update(color=value)
        widget.set_opacity.side_effect = lambda value: record.update(opacity=value)
        widget.set_text.side_effect = lambda value: record.update(text=value)
        widget.set_editor_property.side_effect = lambda name, value: (
            record.update(align=enum_name(value)) if name == "justification" else None
        )
        widget.set_width_override.side_effect = lambda value: record.update(width=value)
        widget.set_height_override.side_effect = lambda value: record.update(height=value)
        widget.slot.set_position.side_effect = lambda value: record.update(position=value)
        widget.slot.set_size.side_effect = lambda value: record.update(size=value)
        widget.slot.set_anchors.side_effect = lambda value: record.update(anchors=value)
        widget.slot.set_offsets.side_effect = lambda value: record.update(offsets=value)
        font = MagicMock()
        font.set_editor_property.side_effect = lambda name, value: record.update(font=value) if name == "size" else None
        widget.get_editor_property.side_effect = lambda name: font if name == "font" else MagicMock()
        return SimpleNamespace(widget=widget, slot=widget.slot)

    def call(name, args):
        if name == "AddWidget":
            return add_widget(*args)
        if name == "GetWidgets":
            return SimpleNamespace(widgets=[])
        assert name == "ToggleWidgetAsVariable", name

    with patch.dict(sys.modules, {"unreal": unreal, "ue_ui.art": art}):
        from ue_ui import author_ui
        author_ui.populate_widgets(SimpleNamespace(call_method=call), object())
    for index in author_ui.CARDS:
        x, y, width, height = author_ui.DETAIL_BOON
        records[f"MapDetail{index}"] = {**records[f"Detail{index}"], "position": (x, y), "size": (width, height)}
    if include_reward:
        return {"map": records, "reward": reward_layout(records, author_ui)}
    return records


def bounds(control):
    x, y = control["position"]
    width, height = control["size"]
    return x, y, x + width, y + height


def inside(inner, outer):
    x, y, right, bottom = inner
    outer_x, outer_y, outer_right, outer_bottom = outer
    return outer_x <= x and outer_y <= y and right <= outer_right and bottom <= outer_bottom


def disjoint(a, b):
    return a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def whole_control(records, button, parent):
    frame = records[parent]
    child = records[button]
    assert child["type"] == "Button" and child["parent"] == parent, button
    assert child["position"] == (0, 0) and child["size"] == frame["size"], button


def validate(records):
    from ue_input.click_events import BTN

    buttons = {name for name, widget in records.items() if widget["type"] == "Button"}
    assert buttons == BTN.keys() | {"ModalBackdrop"}
    for name, widget in records.items():
        if widget["type"] in ("Image", "TextBlock", "Border"):
            assert widget["visibility"] in ("HIT_TEST_INVISIBLE", "COLLAPSED"), name
    card_boxes = []
    for index in range(1, 4):
        card, preview, refresh = (f"{kind}{index}" for kind in ("OptionCard", "PreviewPanel", "RerollPanel"))
        for button, parent in ((f"Pick{index}", card), (f"PreviewPick{index}", preview), (f"Roll{index}", refresh)):
            whole_control(records, button, parent)
        assert BTN[f"Pick{index}"] == BTN[f"PreviewPick{index}"] == index
        assert BTN[f"Roll{index}"] == index + 6
        card_box, map_box, refresh_box = (bounds(records[name]) for name in (card, preview, refresh))
        assert inside(map_box, card_box), preview
        assert disjoint(card_box, refresh_box), refresh
        labels = [bounds(records[f"{label}{index}"]) for label in ("Title", "Subtitle", "Detail")]
        art_bottom = map_box[3] - card_box[1]
        assert all(inside(label, (0, art_bottom, *records[card]["size"])) for label in labels), card
        assert all(disjoint(a, b) for a, b in zip(labels, labels[1:])), card
        icon = records[f"BoonArt{index}"]
        tile = records[f"BoonTile{index}"]
        map_detail = records[f"MapDetail{index}"]
        assert icon["parent"] == card and icon["type"] == "CanvasPanel", card
        assert icon["visibility"] == "COLLAPSED" and icon["clipping"] == "CLIP_TO_BOUNDS_ALWAYS", card
        assert icon["position"] == (160, 403) and icon["size"] == (56, 56), card
        assert tile["parent"] == f"BoonArt{index}" and tile["type"] == "Image", card
        assert tile["texture"] == "TraitAtlas" and tile["visibility"] == "HIT_TEST_INVISIBLE", card
        assert tile["position"] == (0, 0) and tile["size"] == (280, 112), card
        assert map_detail["position"] == (24, 463) and map_detail["size"] == (328, 86), card
        divider = [bounds(records[f"OptionDivider{index}{side}"]) for side in ("West", "East", "Jewel")]
        map_stack = (*labels[:2], *divider, bounds(icon), bounds(map_detail))
        assert all(inside(item, (0, art_bottom, *records[card]["size"])) for item in map_stack), card
        assert all(disjoint(a, b) for i, a in enumerate(map_stack) for b in map_stack[i + 1:]), card
        card_boxes.append(card_box)
    hint = bounds(records["RoomClickHint"])
    assert all(disjoint(a, b) for i, a in enumerate(card_boxes) for b in card_boxes[i + 1:]), card_boxes
    assert all(disjoint(card, hint) for card in card_boxes)
    accept, cancel = (bounds(records[name]) for name in ("AcceptButton", "BackButton"))
    assert disjoint(accept, cancel)
    for action, button in (("Confirm", accept), ("Cancel", cancel)):
        hotkey = bounds(records[f"{action}ExitShortcutKey"])
        caption = bounds(records[f"{action}ExitCaption"])
        assert inside(hotkey, button) and inside(caption, button) and disjoint(hotkey, caption), action
    for name in ("ChoicesPanel", "ConfirmPanel", "ProgressPanel"):
        size = records[name + "Size"]
        panel = (0, 0, size["width"], size["height"])
        assert all(inside(bounds(child), panel) for widget, child in records.items()
                   if child["parent"] == name and not (name == "ChoicesPanel" and widget.startswith(
                       ("Reward", "RecoveryHeading", "ChoiceExtract", "RerollPanel")))), name

    def separate(names):
        for first, second in combinations(names, 2):
            assert disjoint(bounds(records[first]), bounds(records[second])), (first, second)

    for state, variants in (
        ("CompactPanel", (("CompactHeading", "ExpandCaption"), ("CompactRecoveryHeading", "ExpandRecoveryCaption"))),
        ("VictoryPanel", (("VictoryCaption", "FinishCaption"),)),
    ):
        frame = records[state]
        assert frame["parent"] == "ProgressPanel" and frame["visibility"] == "COLLAPSED", state
        assert not any(state + wrapper in records for wrapper in ("Size", "Scale")), state
        assert frame["position"] == records["CompactPanel"]["position"], state
        assert frame["size"] == records["CompactPanel"]["size"], state
        separate(("StageText", "ProgressDivider", state))
        area = (0, 0, *frame["size"])
        assert all(inside(bounds(child), area) for child in records.values() if child["parent"] == state), state
        for labels in variants:
            extra = ("ExpandShortcutFrame", "CompactExtract") if state == "CompactPanel" else ("FinishShortcutFrame",)
            separate((*labels, *extra))
    separate(("StageText", "ProgressDivider", "ObjectiveText"))
    separate(("CompactExitShortcutFrame", "CompactExitCaption"))
    exit_area = (0, 0, *records["CompactExtract"]["size"])
    assert all(inside(bounds(child), exit_area) for child in records.values() if child["parent"] == "CompactExtract")

    for layer, parent in (
        ("HoldCurtain", "RglChoiceCanvas"), ("WarRoomMatte", "HoldCurtain"),
        ("WarRoom", "HoldCurtain"), ("ModalBackdrop", "RglChoiceCanvas"),
    ):
        widget = records[layer]
        assert widget["parent"] == parent and widget["anchors"] == ((0, 0), (1, 1)), layer
        assert widget["offsets"] == (0, 0, 0, 0), layer
    assert records["WarRoom"]["texture"] == "WarRoom" and records["WarRoom"]["opacity"] == 1.0
    assert records["WarRoomMatte"]["brush_color"][3] == 1.0
    ordered = list(records)
    assert ordered.index("WarRoomMatte") < ordered.index("WarRoom") < ordered.index("ModalBackdrop")
    assert ordered.index("ModalBackdrop") < ordered.index("ProgressPanelScale") < ordered.index("ChoicesPanelScale")


def reward_layout(records, authored):
    reward = {name: {**record} for name, record in records.items()}

    def set_rect(name, rect):
        x, y, width, height = rect
        reward[name].update(position=(x, y), size=(width, height))

    reward["ChoicesPanelSize"].update(width=authored.REWARD_WIDTH, height=authored.REWARD_HEIGHT)
    for index in authored.CARDS:
        set_rect(f"OptionCard{index}", authored.reward_card_rect(index))
        set_rect(f"Pick{index}", (0, 0, authored.REWARD_CARD_WIDTH, authored.REWARD_CARD_HEIGHT))
        set_rect(f"RerollPanel{index}", authored.reward_reroll_rect(index))
        for control, rect in (("Title", authored.REWARD_TITLE), ("Subtitle", authored.REWARD_SUBTITLE),
                              ("Detail", authored.REWARD_DETAIL), ("RewardBase", authored.REWARD_BASE),
                              ("RewardAffixes", authored.REWARD_AFFIXES)):
            set_rect(f"{control}{index}", rect)
        reward[f"RewardFullDetail{index}"] = {**reward[f"Detail{index}"]}
        set_rect(f"RewardFullDetail{index}", authored.REWARD_DETAIL_FULL)
    return reward


def validate_reward(records):
    frame = records["ChoicesPanelSize"]
    panel = (0, 0, frame["width"], frame["height"])
    top = tuple(bounds(records[name]) for name in ("RewardHeading", "RewardHelp"))
    bottom = tuple(bounds(records[name]) for name in ("RewardFooter", "ChoiceExtract"))
    assert all(inside(box, panel) for box in (*top, *bottom))
    whole_control(records, "FoldButton", "RewardHelp")
    whole_control(records, "ExtractButton", "ChoiceExtract")
    item_boxes = []
    for index in range(1, 4):
        card, roll = (f"{name}{index}" for name in ("OptionCard", "RerollPanel"))
        whole_control(records, f"Pick{index}", card)
        whole_control(records, f"Roll{index}", roll)
        item_boxes.extend((bounds(records[card]), bounds(records[roll])))
        card_area = (0, 0, *records[card]["size"])
        art = bounds(records[f"GearFit{index}"])
        labels = [bounds(records[f"{name}{index}"]) for name in (
            "Title", "Subtitle", "Detail", "RewardBase", "RewardAffixes"
        )]
        for part in (*labels, art, bounds(records[f"RewardFullDetail{index}"])):
            assert inside(part, card_area), (card, part)
        assert all(disjoint(a, b) for a, b in combinations((art, *labels), 2)), card
        count, caption = (bounds(records[f"{name}{index}"]) for name in ("RerollCount", "RerollCaption"))
        assert disjoint(count, caption), roll
        assert records[f"RewardBase{index}"]["color"] != records[f"RewardAffixes{index}"]["color"], card
    ui_boxes = (*top, *item_boxes, *bottom)
    assert all(inside(box, panel) for box in ui_boxes)
    assert all(disjoint(a, b) for a, b in combinations(ui_boxes, 2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenarios", action="store_true")
    arguments = parser.parse_args()
    result = surface(arguments.scenarios)
    validate(result["map"] if arguments.scenarios else result)
    if arguments.scenarios:
        validate_reward(result["reward"])
    print(json.dumps(result, ensure_ascii=True))
