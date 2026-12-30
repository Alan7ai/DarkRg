"""Verify the compiled modal's UMG delegates and hit-test configuration offscreen."""

import json
import math
from pathlib import Path
import sys
import traceback

import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from local_context import NeutralWorld, QA
from make_maps import WORK, check_project
from ue_ui.author_ui import (
    AFFIX_TINT, CARD_HEIGHT, CARD_LEFT, CARD_SPAN, CARD_TOP, CARD_WIDTH,
    CHOICES_HEIGHT, CHOICES_WIDTH, DETAIL_BOON, DETAIL_GEAR, GOLD, PAPER,
    REWARD_AFFIXES, REWARD_BASE, REWARD_DETAIL, REWARD_DETAIL_FULL, REWARD_HEIGHT,
    REWARD_STATS_FONT, REWARD_SUBTITLE, REWARD_TITLE, REWARD_WIDTH, ROOM_SUBTITLE,
    ROOM_TITLE, TRAIT_TILES, reward_card_rect, reward_reroll_rect,
)


OUT = WORK / 'qa-pointer.json'
ASSET = '/Game/DNDLocal/LowerFloor/WBP_DNDRglikeChoices'
VISIBLE = u.SlateVisibility.VISIBLE
CHILD_HITS = u.SlateVisibility.SELF_HIT_TEST_INVISIBLE
PASS = u.SlateVisibility.HIT_TEST_INVISIBLE
COLLAPSED = u.SlateVisibility.COLLAPSED
PICKS = {f'Pick{i}': i for i in range(1, 4)}
PREVIEWS = {f'PreviewPick{i}': i for i in range(1, 4)}
ROLLS = {f'Roll{i}': i + 6 for i in range(1, 4)}
REWARD_CONTROLS = {**ROLLS, 'FoldButton': 6, 'ExtractButton': 4}
CONFIRM_CONTROLS = {'AcceptButton': 4, 'BackButton': 5}
BUTTONS = {**PICKS, **PREVIEWS, **REWARD_CONTROLS, **CONFIRM_CONTROLS}
PANELS = ('ChoicesPanel', 'CompactPanel', 'ConfirmPanel', 'VictoryPanel')
PASS_THROUGH = ('CompactPanel', 'VictoryPanel')
CARD_TEXT = ('A', 'Kind A', 'Detail A', 'B', 'Kind B', 'Detail B', 'C', 'Kind C', 'Detail C')
REWARD_CARD_TEXT = (
    'A', 'Kind A', 'Kind A\u3000护甲 +31\n魔抗 +10\n移速 −10\n护甲穿透 +2%\n力量 +2\n体魄 +1'
    '\u3000动作速度 +1%\n投射物伤害减免 +2.9%\n魔法强度 +3\n额外移速 +1\n意志 +1',
    'B', 'Kind B', 'Alternate B\u3000护甲 +24\u3000体魄 +1',
    'C', 'Kind C', 'Kind C\u3000武器伤害 21',
)
TRAIT_ATLAS = '/Game/DNDLocal/Roguelike/T_DNDRglTraitAtlas.T_DNDRglTraitAtlas'


def expect_rect(widget, expected):
    point, size = widget.slot.get_position(), widget.slot.get_size()
    actual = (point.x, point.y, size.x, size.y)
    assert actual == expected, (widget.get_name(), actual, expected)


def expect_tint(widget, expected):
    tint = widget.get_editor_property('color_and_opacity').get_editor_property('specified_color')
    actual = (tint.r, tint.g, tint.b, tint.a)
    assert all(math.isclose(value, component, abs_tol=1e-6)
               for value, component in zip(actual, expected)), (widget.get_name(), actual, expected)


def expect_choices_size(control, reward):
    size = control('ChoicesPanelSize')
    actual = (size.get_editor_property('width_override'), size.get_editor_property('height_override'))
    assert actual == ((REWARD_WIDTH, REWARD_HEIGHT) if reward else (CHOICES_WIDTH, CHOICES_HEIGHT)), actual


def expect_boon_tile(control, index, trait=None):
    window = control(f'BoonArt{index}')
    if trait is None:
        assert window.get_visibility() == COLLAPSED, index
        return None
    tile = control(f'BoonTile{index}')
    assert window.get_parent() == control(f'OptionCard{index}') and tile.get_parent() == window
    assert window.get_visibility() == tile.get_visibility() == PASS
    assert window.get_editor_property('clipping') == u.WidgetClipping.CLIP_TO_BOUNDS_ALWAYS
    origin, size = window.slot.get_position(), window.slot.get_size()
    assert (origin.x, origin.y, size.x, size.y) == (160, 403, 56, 56), index
    expect_rect(control(f'Detail{index}'), DETAIL_BOON)
    resource = tile.get_editor_property('brush').get_editor_property('resource_object')
    assert isinstance(resource, u.Texture2D) and resource.get_path_name() == TRAIT_ATLAS
    order = TRAIT_TILES.index(trait)
    expected = (-(order % 5) * 56, -(order // 5) * 56)
    offset, size = tile.slot.get_position(), tile.slot.get_size()
    assert (size.x, size.y) == (280, 112), index
    assert (offset.x, offset.y) == expected, (index, trait, offset, expected)
    return expected


def expect_mode_card(control, index, reward, *, recovery=False):
    card, pick = (control(f'{name}{index}') for name in ('OptionCard', 'Pick'))
    rect = (reward_card_rect(index, recovery) if reward else
            (CARD_LEFT + (index - 1) * CARD_SPAN, CARD_TOP, CARD_WIDTH, CARD_HEIGHT))
    expect_rect(card, rect)
    expect_rect(pick, (0, 0, *rect[2:]))
    expect_rect(control(f'Title{index}'), REWARD_TITLE if reward else ROOM_TITLE)
    expect_rect(control(f'Subtitle{index}'), REWARD_SUBTITLE if reward else ROOM_SUBTITLE)
    assert control(f'RewardFace{index}').get_visibility() == (PASS if reward else COLLAPSED), index
    for name in ('CardShadow', 'Folio', 'Compass'):
        assert control(f'{name}{index}').get_visibility() == (COLLAPSED if reward else PASS), (name, index)
    if reward:
        expect_boon_tile(control, index)
        assert control(f'PreviewPanel{index}').get_visibility() == COLLAPSED, index
        expect_rect(control(f'RerollPanel{index}'), reward_reroll_rect(index))
    else:
        assert control(f'RerollPanel{index}').get_visibility() == COLLAPSED, index
        expect_tint(control(f'Subtitle{index}'), GOLD)
        for name in ('RewardBase', 'RewardAffixes'):
            hidden = control(f'{name}{index}')
            assert hidden.get_visibility() == COLLAPSED and not str(hidden.get_text()), (name, index)


def expect_reward_text(control, index, subtitle, description):
    sections = description.split('\u3000')
    assert 1 <= len(sections) <= 3, sections
    title = control(f'Subtitle{index}')
    detail = control(f'Detail{index}')
    assert str(title.get_text()) == subtitle, (index, title.get_text(), subtitle)
    assert str(detail.get_text()) == sections[0], (index, detail.get_text(), sections[0])
    assert detail.get_visibility() == (COLLAPSED if len(sections) > 1 and sections[0] == subtitle else PASS), index
    expect_rect(detail, REWARD_DETAIL if len(sections) > 1 else REWARD_DETAIL_FULL)
    parts = dict()
    for group, position, rect, maximum, tint in (
        ('RewardBase', 1, REWARD_BASE, 6, PAPER), ('RewardAffixes', 2, REWARD_AFFIXES, 5, AFFIX_TINT),
    ):
        expected = sections[position] if len(sections) > position else ''
        caption = control(f'{group}{index}')
        assert str(caption.get_text()) == expected, (index, group, caption.get_text(), expected)
        assert caption.get_visibility() == (PASS if expected else COLLAPSED), (index, group)
        assert len(expected.splitlines()) <= maximum, (index, group, expected)
        assert caption.get_editor_property('font').get_editor_property('size') == REWARD_STATS_FONT
        expect_tint(caption, tint)
        expect_rect(caption, rect)
        parts[group] = expected
    return parts


class PointerProbe:
    def __init__(self, world, report):
        self.report = report
        asset = u.EditorAssetLibrary.load_asset(ASSET)
        assert asset and u.BlueprintEditorLibrary.compile_blueprint(asset), ASSET
        for name in ('EventGraph', 'RglQueuePanelCommand', 'OnPreviewKeyDown', 'ShowBoonArt'):
            graph = u.BlueprintGraphEditor.get_graph_editor_by_name(asset, name)
            assert graph and not graph.list_nodes_with_errors(), name
        self.view = u.get_default_object(u.load_class(None, '/Script/UMG.WidgetBlueprintLibrary'))
        self.widget = self.view.call_method('Create', (world.world, asset.generated_class(), None))
        assert self.widget and not self.widget.is_in_viewport()
        self.system = world.system
        self.backdrop = self.control('ModalBackdrop')
        self.root = self.backdrop.get_parent()
        self.delegates = {name: self.control(name).on_clicked for name in BUTTONS}
        self.report['bound_buttons'] = {name: delegate.is_bound() for name, delegate in self.delegates.items()}
        assert len(self.delegates) == 13 and all(self.report['bound_buttons'].values())

    def control(self, name):
        widget = self.widget.get_editor_property(name)
        assert widget, name
        return widget

    def field(self, name):
        return self.widget.get_editor_property(name)

    def invoke(self, name, *args):
        return self.widget.call_method(name, args)

    def clear_command(self):
        # Model the consumer acknowledging a command without instantiating it.
        self.system.call_method('SetIntPropertyByName', (self.widget, 'RglPanelCommand', 0))
        assert self.field('RglPanelCommand') == 0

    @staticmethod
    def pointer_path(button):
        if button.get_visibility() != VISIBLE or not button.get_is_enabled():
            return False
        parent = button.get_parent()
        while parent:
            if parent.get_visibility() not in (VISIBLE, CHILD_HITS) or not parent.get_is_enabled():
                return False
            parent = parent.get_parent()
        return True

    def expect_page(self, label, page, panel, buttons=()):
        actual = [name for name in BUTTONS if self.pointer_path(self.control(name))]
        self.report['pages'].append(dict(step=label, page=self.field('RglPanelPage'),
                                         modal=self.field('RglModalOpen'), command=self.field('RglPanelCommand'),
                                         eligible_widget_paths=actual))
        assert self.field('RglPanelPage') == page, label
        assert self.field('RglModalOpen') == bool(page), label
        assert self.field('RglPanelCommand') == 0, label
        assert self.pointer_path(self.backdrop) == bool(page), label
        assert self.backdrop.get_visibility() == (VISIBLE if page else COLLAPSED), label
        assert set(actual) == set(buttons), (label, actual, list(buttons))
        for name in PANELS:
            expected = (PASS if name in PASS_THROUGH else CHILD_HITS) if name == panel else COLLAPSED
            assert self.control(name).get_visibility() == expected, (label, name, expected)
        assert not self.widget.is_in_viewport()

    def click(self, name, expected, *, clear=True):
        button = self.control(name)
        (self.backdrop.on_clicked if name == 'ModalBackdrop' else self.delegates[name]).broadcast()
        actual = self.field('RglPanelCommand')
        self.report['broadcasts'].append(dict(button=name, page=self.field('RglPanelPage'), command=actual,
                                              eligible_widget_path=self.pointer_path(button)))
        assert actual == expected, (name, expected, actual)
        if clear and expected:
            self.clear_command()

    def expect_clicks(self, commands):
        # Even a hidden control can be broadcast directly. This tests the
        # callback's stale-event guards separately from the widget path above.
        for name in BUTTONS:
            self.click(name, commands.get(name, 0))
        self.click('ModalBackdrop', 0)

    def check_layout(self):
        assert isinstance(self.root, u.CanvasPanel)
        assert self.widget.get_visibility() == self.root.get_visibility() == CHILD_HITS
        assert self.widget.get_editor_property('is_focusable')
        assert not self.backdrop.on_clicked.is_bound()
        assert not self.backdrop.get_editor_property('is_focusable')
        anchors = self.backdrop.slot.get_anchors()
        assert (anchors.minimum.x, anchors.minimum.y, anchors.maximum.x, anchors.maximum.y) == (0, 0, 1, 1)
        offsets = self.backdrop.slot.get_offsets()
        assert (offsets.left, offsets.top, offsets.right, offsets.bottom) == (0, 0, 0, 0)

        layout = {}
        for name in PANELS:
            panel = self.control(name)
            group = panel
            if name in PASS_THROUGH:
                group = panel.get_parent()
                assert group == self.control('ProgressPanel')
                assert not any(w.get_name() in ('CompactBanner', 'ClearPlate') for w in panel.get_all_children())
            size = group.get_parent()
            scale = size.get_parent()
            assert isinstance(size, u.SizeBox) and isinstance(scale, u.ScaleBox)
            assert scale.get_parent() == self.root
            if name in PASS_THROUGH:
                assert size.get_visibility() == scale.get_visibility() == PASS
            else:
                assert size.get_visibility() == scale.get_visibility() == CHILD_HITS
                assert self.layer(self.root, self.backdrop) < self.layer(self.root, scale)
            layout[name] = [self.root.get_name(), scale.get_name(), size.get_name(), group.get_name()]
            if panel != group:
                layout[name].append(panel.get_name())

        parents = {f'Pick{i}': f'OptionCard{i}' for i in range(1, 4)}
        parents.update({f'PreviewPick{i}': f'PreviewPanel{i}' for i in range(1, 4)})
        parents.update({f'Roll{i}': f'RerollPanel{i}' for i in range(1, 4)})
        parents.update(FoldButton='RewardHelp', ExtractButton='ChoiceExtract',
                       AcceptButton='ConfirmPanel', BackButton='ConfirmPanel')
        for name, parent_name in parents.items():
            button, parent = self.control(name), self.control(parent_name)
            assert isinstance(button, u.Button) and button.get_parent() == parent, name
            assert not button.get_editor_property('is_focusable'), name
            assert button.get_editor_property('click_method') == u.ButtonClickMethod.DOWN_AND_UP, name
            assert button.slot.get_size().x > 0 and button.slot.get_size().y > 0, name
            if name.startswith(('Pick', 'PreviewPick', 'Roll')):
                style = button.get_editor_property('widget_style')
                opacities = []
                for state in ('normal', 'hovered', 'pressed'):
                    brush = style.get_editor_property(state)
                    color = brush.get_editor_property('tint_color').get_editor_property('specified_color')
                    opacities.append(color.a)
                assert opacities[0] == 0 and 0 < opacities[1] < opacities[2], (name, opacities)
            for child in parent.get_all_children():
                if child == button:
                    continue
                # Confirm and Back are drawn as two separate button groups on
                # the same canvas. Check the actual hit rects, including that
                # another button can never obscure this one's click target.
                a, b = button.slot, child.slot
                ap, bp = a.get_position(), b.get_position()
                az, bz = a.get_size(), b.get_size()
                overlaps = (ap.x < bp.x + bz.x and bp.x < ap.x + az.x and
                            ap.y < bp.y + bz.y and bp.y < ap.y + az.y)
                if overlaps:
                    assert not isinstance(child, u.Button), (name, child.get_name())
                    assert self.layer(parent, child) < self.layer(parent, button), (name, child.get_name())
        self.report['layout'] = dict(panels=layout, button_parents=parents,
                                     root_focusable=True, buttons_focusable=False,
                                     full_canvas_backdrop=True, compact_pointer_passthrough=True)
        artwork = {}
        for panel, name, asset in (('OptionCard1', 'Folio1', 'RelicCard'),
                                   ('OptionCard1', 'Compass1', 'Astrolabe'),
                                   ('RewardFace1', 'RewardFolio1', 'RelicCard'),
                                   ('RewardFace1', 'RewardCompass1', 'Astrolabe'),
                                   ('ProgressPanel', 'ProgressBanner', 'HeraldPlate'),
                                   ('HoldCurtain', 'WarRoom', 'WarRoom')):
            image, = [child for child in self.control(panel).get_all_children() if child.get_name() == name]
            brush = image.get_editor_property('brush')
            texture = brush.get_editor_property('resource_object')
            expected = f'/Game/DNDLocal/Roguelike/T_DNDRgl{asset}.T_DNDRgl{asset}'
            assert isinstance(texture, u.Texture2D) and texture.get_path_name() == expected, name
            assert image.get_visibility() == PASS, name
            if name == 'WarRoom':
                assert self.control('HoldCurtain').get_parent() == self.root
                for child in (image, self.control('HoldCurtain')):
                    anchor = child.slot.get_anchors()
                    offset = child.slot.get_offsets()
                    assert (anchor.minimum.x, anchor.minimum.y, anchor.maximum.x, anchor.maximum.y) == (0, 0, 1, 1)
                    assert (offset.left, offset.top, offset.right, offset.bottom) == (0, 0, 0, 0)
            if name == 'ProgressBanner':
                assert brush.get_editor_property('draw_as') == u.SlateBrushDrawType.BOX
                margin = brush.get_editor_property('margin')
                assert all(value > 0 for value in (margin.left, margin.top, margin.right, margin.bottom))
            artwork[name] = expected
        self.report['layout']['artwork'] = artwork

    @staticmethod
    def layer(parent, child):
        return child.slot.get_z_order(), parent.get_child_index(child)

    def probe_key(self, label):
        # The reflected FKeyEvent exposes only a default constructor. This
        # invokes the real UMG event for an unspecified key with no Slate routing.
        reply = self.invoke('OnPreviewKeyDown', u.Geometry(), u.KeyEvent())
        assert isinstance(reply, u.EventReply), (label, reply)
        actual = self.field('RglPanelCommand')
        assert actual == 0, (label, actual)
        self.report['default_key_events'].append(dict(step=label, page=self.field('RglPanelPage'), command=actual))

    def expect_no_boons(self):
        for index in range(1, 4):
            expect_boon_tile(self.control, index)

    def paint_and_check_boons(self, traits):
        self.invoke('ShowBoonArt', *traits)
        return [expect_boon_tile(self.control, index, trait) for index, trait in enumerate(traits, 1)]

    def expect_reward_hand(self, hand):
        expect_choices_size(self.control, True)
        parts = []
        for index in range(1, 4):
            expect_mode_card(self.control, index, True)
            title, subtitle, details = hand[3 * (index - 1):3 * index]
            assert str(self.control(f'Title{index}').get_text()) == title, index
            parts.append(expect_reward_text(self.control, index, subtitle, details))
        return parts

    def run(self):
        self.check_layout()
        self.invoke('HideChoices')
        self.expect_page('closed', 0, None)
        self.expect_clicks({})
        self.probe_key('closed')
        self.invoke('ShowBoonArt', *TRAIT_TILES[:3])
        self.expect_no_boons()

        self.invoke('ShowChoices', False, *CARD_TEXT, True)
        self.report['boon_tiles'] = []
        for first in range(len(TRAIT_TILES)):
            traits = tuple(TRAIT_TILES[(first + column) % len(TRAIT_TILES)] for column in range(3))
            offsets = self.paint_and_check_boons(traits)
            self.report['boon_tiles'].append(dict(traits=traits, offsets=offsets))
        self.invoke('ShowBoonArt', '', 'unknown-trait', '')
        self.expect_no_boons()
        for index in range(1, 4):
            expect_rect(self.control(f'Detail{index}'), DETAIL_GEAR)
        self.paint_and_check_boons(TRAIT_TILES[:3])
        self.invoke('HideChoices')
        self.expect_no_boons()

        self.invoke('ShowChoices', False, *CARD_TEXT, True)
        self.expect_page('room cards', 1, 'ChoicesPanel', PICKS)
        self.click('Pick2', 2, clear=False)
        texture = '/Engine/EngineResources/DefaultTexture.DefaultTexture'
        self.invoke('ShowRoomPreviews', texture, texture, texture)
        self.paint_and_check_boons(TRAIT_TILES[-3:])
        for index in range(1, 4):
            assert not self.pointer_path(self.control(f'BoonArt{index}'))
            assert not self.pointer_path(self.control(f'BoonTile{index}'))
        self.expect_page('room previews', 1, 'ChoicesPanel', (*PICKS, *PREVIEWS))
        self.expect_clicks({**PICKS, **PREVIEWS})
        self.invoke('ShowExtractConfirmation')
        self.expect_page('room exit refused', 1, 'ChoicesPanel', (*PICKS, *PREVIEWS))

        self.click('PreviewPick3', 3, clear=False)
        self.invoke('ShowChoices', True, *REWARD_CARD_TEXT, True)
        self.report['reward_properties'] = {'initial': self.expect_reward_hand(REWARD_CARD_TEXT)}
        self.expect_no_boons()
        self.invoke('ShowBoonArt', *TRAIT_TILES[:3])
        self.expect_no_boons()
        self.expect_page('reward cards', 2, 'ChoicesPanel', (*PICKS, 'FoldButton', 'ExtractButton'))
        self.click('Pick1', 1, clear=False)
        self.invoke('SetRerolls', True, 5, 3, 1)
        rewards = {**PICKS, **REWARD_CONTROLS}
        self.expect_page('three refresh controls', 2, 'ChoicesPanel', rewards)
        self.expect_clicks(rewards)
        self.probe_key('expanded')
        for code in (-1, 0, 5, 10):
            self.invoke('RglQueuePanelCommand', code)
            assert self.field('RglPanelCommand') == 0, code

        self.click('Roll2', 8, clear=False)
        self.click('Pick3', 8, clear=False)
        replaced = REWARD_CARD_TEXT[:3] + ('B2', 'Kind B2', 'Kind B2\u3000护甲 +27') + REWARD_CARD_TEXT[6:]
        self.invoke('ShowChoices', True, *replaced, True)
        refreshed = self.expect_reward_hand(replaced)
        initial = self.report['reward_properties']['initial']
        assert refreshed[0] == initial[0] and refreshed[2] == initial[2]
        assert initial[1]['RewardAffixes'] and not refreshed[1]['RewardAffixes']
        self.report['reward_properties']['refreshed'] = refreshed
        self.invoke('SetRerolls', True, 4, 0, 1)
        rewards.pop('Roll2')
        self.expect_page('second refresh budget exhausted', 2, 'ChoicesPanel', rewards)
        assert self.control('Roll2').get_visibility() == COLLAPSED
        assert self.control('RerollUsed2').get_visibility() == PASS
        self.expect_clicks(rewards)

        self.click('FoldButton', 6, clear=False)
        self.invoke('SetChoicesCompact', True)
        self.expect_page('folded', 0, 'CompactPanel')
        self.expect_no_boons()
        self.expect_clicks({})
        self.probe_key('folded')
        self.invoke('SetChoicesCompact', False)
        self.expect_page('reopened', 2, 'ChoicesPanel', rewards)
        self.expect_no_boons()
        assert self.expect_reward_hand(replaced) == refreshed

        self.click('ExtractButton', 4, clear=False)
        assert self.field('RglPanelPage') == 2
        self.invoke('ShowExtractConfirmation')
        self.expect_page('confirmation open', 3, 'ConfirmPanel', CONFIRM_CONTROLS)
        self.expect_clicks(CONFIRM_CONTROLS)
        self.probe_key('confirmation')
        self.click('BackButton', 5, clear=False)
        self.invoke('SetChoicesCompact', False)
        self.expect_page('confirmation cancelled', 2, 'ChoicesPanel', rewards)
        self.click('AcceptButton', 0)
        self.click('ExtractButton', 4, clear=False)
        self.invoke('ShowExtractConfirmation')
        self.expect_page('confirmation reopened', 3, 'ConfirmPanel', CONFIRM_CONTROLS)
        self.click('AcceptButton', 4, clear=False)
        self.invoke('HideChoices')
        self.expect_page('confirmation dismissed', 0, None)
        self.expect_clicks({})

        self.invoke('ShowChoices', False, *CARD_TEXT, False)
        expect_choices_size(self.control, False)
        for index in range(1, 4):
            expect_mode_card(self.control, index, False)
            assert str(self.control(f'Detail{index}').get_text()) == CARD_TEXT[3 * index - 1]
        self.paint_and_check_boons(TRAIT_TILES[-3:])
        self.expect_page('map restored after rewards', 1, 'ChoicesPanel', PICKS)

        self.invoke('ShowChoices', True, *CARD_TEXT[:3], *('',) * 6, False)
        expect_mode_card(self.control, 1, True, recovery=True)
        expect_reward_text(self.control, 1, *CARD_TEXT[1:3])
        self.invoke('SetRerolls', True, 5, 5, 5)
        recovery = {'Pick1': 1, 'FoldButton': 6}
        self.expect_page('single recovery option', 2, 'ChoicesPanel', recovery)
        self.expect_clicks(recovery)
        self.invoke('ShowExtractConfirmation')
        self.expect_page('unavailable exit refused', 2, 'ChoicesPanel', recovery)

        self.invoke('ShowVictory')
        self.expect_page('victory allows looting', 0, 'VictoryPanel')
        self.expect_clicks({})
        self.probe_key('victory')
        self.invoke('ShowExtractConfirmation')
        self.expect_page('victory confirmation', 3, 'ConfirmPanel', CONFIRM_CONTROLS)
        self.click('BackButton', 5, clear=False)
        self.invoke('ShowVictory')
        self.expect_page('victory confirmation cancelled', 0, 'VictoryPanel')
        self.click('ExtractButton', 0)
        self.invoke('ShowExtractConfirmation')
        self.click('AcceptButton', 4, clear=False)
        self.invoke('HideChoices')
        self.expect_page('victory confirmation accepted', 0, None)


def main():
    check_project()
    report = dict(success=False, game_client=False, hardware_input=False, viewport=False,
                  slate_hit_test_executed=False, pages=[], broadcasts=[], default_key_events=[],
                  key_probe_scope='Default FKeyEvent and command readback. Named keys and handled reply require a native fixture.')
    try:
        world = NeutralWorld(QA)
        report['world'] = world.world.get_path_name()
        try:
            probe = PointerProbe(world, report)
            probe.run()
        finally:
            world.close()
        report['success'] = True
    except Exception:
        report['failure'] = traceback.format_exc()
        raise
    finally:
        OUT.write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
