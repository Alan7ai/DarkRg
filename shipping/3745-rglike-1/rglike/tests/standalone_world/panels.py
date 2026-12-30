"""Drive generated director commands in an editor fixture, without a viewport or keyboard."""
from pathlib import Path
import base64
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'ue'))
from make_maps import QA, WORK, check_project
from encounters import EncounterTest, add_asc
from pointer import expect_boon_tile, expect_choices_size, expect_mode_card, expect_reward_text, expect_tint
from presentation import thumbnail_index

OUT = WORK / 'qa-panels.json'
CARDS = '/Game/DNDLocal/LowerFloor/WBP_DNDRglikeChoices'
VIEW = u.get_default_object(u.load_class(None, '/Script/UMG.WidgetBlueprintLibrary'))
THUMBS = thumbnail_index()
GEAR_ART = json.loads((HERE.parents[1] / 'ue_ui/gear_icons.json').read_text(encoding='utf8'))
SHOWN = u.SlateVisibility.HIT_TEST_INVISIBLE
HIDDEN = u.SlateVisibility.COLLAPSED
PANELS = ('ChoicesPanel', 'CompactPanel', 'ConfirmPanel', 'VictoryPanel')


def neutral_textures(ctx, paths):
    # Generate unsaved empty Texture2D objects only in this temporary project.
    # Distinct handles let the test verify which brush becomes visible.
    check_project()
    assets = u.AssetToolsHelpers.get_asset_tools()
    for ref in paths:
        obj = THUMBS[ref['id']] if isinstance(ref, dict) else ref
        package, name = obj.split('.')
        if obj in ctx.textures:
            continue
        assert package.startswith(('/Game/DungeonCrawler/Data/Art/DungeonModuleMapImage/', '/Game/DungeonCrawler/Item/'))
        if u.EditorAssetLibrary.does_asset_exist(package):
            texture = u.EditorAssetLibrary.load_asset(obj)
        else:
            factory = u.Texture2DFactoryNew()
            for field in ('Width', 'Height'):
                ctx.scene.system.call_method('SetIntPropertyByName', (factory, field, 8))
            texture = assets.create_asset(name, package.rsplit('/', 1)[0], u.Texture2D, factory)
        assert isinstance(texture, u.Texture2D) and texture.get_path_name() == obj
        ctx.textures[obj] = texture


class PanelTest(EncounterTest):
    def field(self, key):
        return self.get('Rgl' + key + '3745')

    def set_field(self, key, value):
        key = 'Rgl' + key + '3745'
        slot = {str: 'String', int: 'Int', bool: 'Bool'}[type(value)]
        self.scene.system.call_method('Set' + slot + 'PropertyByName', (self.manager, key, value))
        assert self.get(key) == value

    def proc(self, proc):
        return self.call('Rgl' + proc + '3745')

    def control(self, name):
        return self.widget.get_editor_property(name)

    def active(self, name):
        state = self.control(name).get_visibility()
        assert state in (SHOWN, HIDDEN, u.SlateVisibility.SELF_HIT_TEST_INVISIBLE, u.SlateVisibility.VISIBLE), (name, str(state))
        return state != HIDDEN

    def panel(self, name):
        states = [name for name in PANELS if self.active(name)]
        assert states == ([name] if name else []), (states, name)
        modal = name in ('ChoicesPanel','ConfirmPanel')
        assert self.active('ModalBackdrop') == self.control('RglModalOpen') == modal
        expected = 3 if name=='ConfirmPanel' else (2 if self.field('Phase')==5 else 1) if modal else 0
        assert self.control('RglPanelPage') == expected, (name, self.control('RglPanelPage'),expected)
        assert not self.get('RglPointerOwned'), 'No live player viewport in this fixture'

    def texts(self, field):
        return [str(self.control(field + str(i)).get_text()) for i in range(1,4)]

    def command(self, number, *, choose=True):
        # This is a function call on a neutral editor actor. No hardware,
        # action injection, player viewport or gameplay subsystem is used.
        helper = self.get('RglInputActor')
        assert helper and self.get('RglInputActive') and self.get('RglInputBound')
        page = self.control('RglPanelPage')
        assert not self.control('RglPanelCommand')
        if page == 0 and number in (4, 6):
            # The compact prompt is the sole Enhanced Input path.
            helper.call_method('RglProcessCommand', (number,))
        else:
            controls = {4:'AcceptButton' if page==3 else 'ExtractButton',5:'BackButton',6:'FoldButton'}
            if number <= 3:
                name = ('PreviewPick' if page==1 and self.field('Stage')%2 else 'Pick') + str(number)
            elif number >= 7:
                name = 'Roll' + str(number-6)
            else:
                name = controls[number]
            button = self.control(name)
            assert isinstance(button, u.Button) and button.on_clicked.is_bound(), name
            # Broadcast the compiled UButton delegate. Intentionally include
            # hidden, spent and transitioning slots, without synthesizing mouse input.
            button.on_clicked.broadcast()
            pending = self.control('RglPanelCommand')
            self.report.setdefault('button_events', []).append([page,name,pending])
            assert pending in (0, number), (name, number, pending)
        self.call('RglInputPoll')
        assert not self.control('RglPanelCommand')
        if choose:
            self.proc('Choose')
        self.report['commands'].append([number, self.field('Phase'), self.field('Compact'),
                                        self.field('ExitPrompt'), self.get('RglInputChoice')])

    def before_cards(self, toggle, previous, mask, keys):
        # One input poll can run before the director redraws the menu.
        self.command(toggle, choose=False)
        self.panel(previous)
        for key in keys:
            self.command(key, choose=False)
            self.panel(previous)
            assert self.get('RglInputChoice') == 0, (previous, key, self.get('RglInputChoice'))
            assert not self.paths['GearReq'].exists()
        self.proc('Choose')
        self.proc('Choose')
        assert not self.paths['GearReq'].exists()
        assert [bool(self.field('Refreshed'+str(i+1))) for i in range(3)] == [
            bool(mask & (1 << i)) for i in range(3)]
        self.report.setdefault('before_cards', []).append([previous, mask, list(keys)])

    def expect_cards(self, rewards, mask):
        assert self.field('Phase') == 5
        self.panel('ChoicesPanel')
        state = [bool(mask & (1 << i)) for i in range(3)]
        cards = [rewards[i + 3 * state[i]] for i in range(3)]
        expected = [card['label'] for card in cards]
        assert self.texts('Title') == expected, (self.texts('Title'), expected)
        assert self.field('RefreshBudget') == 1
        icons = []
        properties = self.expect_gear_properties(cards)
        for i, used in enumerate(state, 1):
            assert self.active('RerollPanel' + str(i))
            assert self.active('RerollReady' + str(i)) == (not used)
            assert self.active('RerollUsed' + str(i)) == used
            assert self.field('RefreshUsed' + str(i)) == int(used)
            assert self.field('Refreshed' + str(i)) == used
            assert not self.active('PreviewPanel' + str(i))
            entry = GEAR_ART[cards[i - 1]['id']]
            icon, box = self.control(f'GearIcon{i}'), self.control(f'GearBox{i}')
            assert icon.get_visibility() == SHOWN
            resource = icon.get_editor_property('brush').get_editor_property('resource_object')
            assert resource == self.textures[entry['path']], (i, resource, entry)
            assert (box.get_editor_property('width_override'), box.get_editor_property('height_override')) == (
                entry['width'], entry['height'])
            assert entry['rarity'] in ('Common', 'Uncommon')
            expected_tint = {'Common': (.94, .93, .88, 1.0), 'Uncommon': (.32, .86, .325, 1.0)}[entry['rarity']]
            expect_tint(self.control(f'Subtitle{i}'), expected_tint)
            icons.append(entry['path'])
        assert self.active('ChoiceExtract')
        self.report['cards'].append(dict(mask=mask, titles=expected, subtitles=self.texts('Subtitle'),
                                         details=self.texts('Detail'), properties=properties, icons=icons))

    def expect_gear_properties(self, cards):
        expect_choices_size(self.control, True)
        assert self.active('RewardBannerRules')
        properties = []
        for index, card in enumerate(cards, 1):
            expect_mode_card(self.control, index, True)
            subtitle, _, _ = card['detail'].partition('\u3000')
            assert '\u3000' in card['detail'], card
            properties.append(expect_reward_text(self.control, index, subtitle, card['detail']))
        return properties

    def expect_rooms(self, rooms):
        assert self.field('Phase') == 2
        self.panel('ChoicesPanel')
        expect_choices_size(self.control, False)
        assert not self.active('RewardBannerRules')
        assert not self.active('ChoiceExtract')
        assert self.texts('Title') == [r['label'] for r in rooms]
        log = []
        for i, room in enumerate(rooms):
            n = str(i + 1)
            expect_mode_card(self.control, i + 1, False)
            assert not self.active('RerollPanel' + n)
            assert self.active('PreviewPanel' + n)
            brush = self.control('RoomPreview' + n).get_editor_property('brush')
            texture = brush.get_editor_property('resource_object')
            name = THUMBS[room['id']]
            assert texture == self.textures[name] and self.field('Thumb' + n) == name
            assert self.texts('Subtitle')[i].startswith(room['boonLabel'])
            assert self.texts('Detail')[i].startswith(room['boonText'])
            offset = expect_boon_tile(self.control, i + 1, room['boon'])
            log.append(dict(id=room['id'], thumbnail=name, title=room['label'], trait=room['boon'], tile_offset=offset))
        self.report['rooms'].append(log)

    def bind(self):
        self.textures = {}
        self.report.update(rooms=[], commands=[], cards=[])
        self.slots = QA / 'User' / 'Saved' / 'SaveGames'
        self.identity = self.fixture['identity']['matchKey']
        self.paths = {}
        for prefix in ('History','GearReq','GearAck','FloorReq','FloorAck','ExitReq','ExitAck'):
            path = self.slots / ('DNDRgl' + prefix + '3745_' + self.identity + '.sav')
            assert path.resolve() == path and not path.exists(), path
            self.paths[prefix] = path
        self.widget = VIEW.call_method('Create', (self.world, u.EditorAssetLibrary.load_blueprint_class(CARDS), self.pc))
        assert self.widget and not self.widget.is_in_viewport()
        self.scene.assign(self.manager, 'RglView3745', self.widget)
        assert self.field('View') == self.widget

    def run(self):
        self.setup()
        self.bind()
        add_asc(self.pawn)
        stage = self.fixture['deck']['stages'][0]
        rewards = stage['rewards'] + stage['rerolls']
        neutral_textures(self, [THUMBS[room['id']] for room in stage['rooms']] +
                         [GEAR_ART[card['id']]['path'] for card in rewards[:6]])
        self.proc('BeginStage')
        self.expect_rooms(stage['rooms'])
        for key in (4, 6, 7):
            self.command(key)
            self.expect_rooms(stage['rooms'])
            assert not self.field('Compact') and not self.field('ExitPrompt')
        # There is no native DCAttributeSet in an editor world. The real
        # route must refuse to charge a stat and leave all cards selectable.
        self.command(2)
        self.expect_rooms(stage['rooms'])
        assert not self.field('ChoiceLocked') and not self.get('RglTraitApplied3745')
        self.proc('Dismiss')
        self.panel(None)
        for index in range(1, 4):
            expect_boon_tile(self.control, index)
        self.retired, self.seq, self.spawned = set(), 0, []
        self.current = self.report['fight'] = dict(samples=[])
        self.load(stage)
        self.set_field('Phase', 4)
        self.normal(stage)
        self.proc('Battle')
        assert self.field('Compact') and self.field('CardsOpen')
        self.panel('CompactPanel')
        for key in (1, 7):
            self.command(key)
            self.panel('CompactPanel')
        self.before_cards(6, 'CompactPanel', 0, (1,2,3,7,8,9))
        self.expect_cards(rewards, 0)
        for key, mask in [(7,1),(7,1),(9,5),(9,5)]:
            self.command(key)
            self.expect_cards(rewards, mask)
        self.command(6)
        self.panel('CompactPanel')
        for index in range(1, 4):
            expect_boon_tile(self.control, index)
        self.command(6)
        self.expect_cards(rewards, 5)
        self.command(4)
        self.panel('ConfirmPanel')
        self.command(8)
        self.panel('ConfirmPanel')
        self.before_cards(5, 'ConfirmPanel', 5, (8,1,2,3))
        self.expect_cards(rewards, 5)
        self.command(8)
        self.expect_cards(rewards, 7)
        self.command(3)
        self.panel(None)
        assert {row[1] for row in self.report['button_events'] if row[2]} >= {
            'PreviewPick2','Pick3','FoldButton','ExtractButton','BackButton','Roll1','Roll2','Roll3'}
        assert self.field('Phase') == 6
        assert self.field('LastClaim') == rewards[5]['id'] and self.field('Choice') == 6
        packet = self.paths['GearReq'].read_bytes()
        assert packet.startswith(b'GVAS')
        self.report.update(request=base64.b64encode(packet).decode(), claimed=self.field('LastClaim'),
                           history=list(self.field('History')), viewport=self.widget.is_in_viewport())
        assert not self.report['viewport']
        self.call('RglStopGear3745')
        self.retire(stage)

    def close(self):
        try:
            if self.manager:
                self.call('RglInputClose')
        finally:
            try:
                super().close()
            finally:
                for path in getattr(self, 'paths', {}).values():
                    if path.exists():
                        assert path.parent == self.slots and path.resolve() == path
                        assert path.read_bytes().startswith(b'GVAS'), path
                        path.unlink()


def main():
    out = {'game_client': False, 'hardware_input': False, 'success': False}
    runner = PanelTest(out)
    try:
        runner.run()
        out['success'] = True
    except Exception:
        out['failure'] = traceback.format_exc()
        raise
    finally:
        try:
            runner.close()
        finally:
            OUT.write_text(json.dumps(out, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
