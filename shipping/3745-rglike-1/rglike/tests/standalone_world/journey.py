"""UE commandlet journey with test-only native data bindings. Never runs a client.
The commandlet has no viewport or engine game tick. Drive the generated manager
with explicit pulses, movement floor updates, supplied actor tags, and C++ QA
receipts after matching the byte-decoded request to the selected plan row.
"""
from collections import Counter
from pathlib import Path
import base64
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from panels import PanelTest, neutral_textures, WORK, QA
from encounters import add_asc, DEATH, tag
from fixture_manager import recipes, variant, INFO
from fixture_catalog import REPORT as CATALOG
from transfer import point, describe

OUT = WORK/'qa-journey.json'
REPLIES = WORK/'qa-gear-replies.json'
RECORD = '/Game/DNDLocal/LowerFloor/BP_CryptTransitRecord'
BOUND = {}
IMAGES = {}
REST_STAGES = (3, 6, 9, 12)


def block(path):
    assert path.resolve() == path and path.is_relative_to(WORK)
    return json.loads(path.read_text(encoding='utf8'))


def make_effect(attribute, path, magnitude_tag):
    # Fill the fixture class only in memory. It is never saved or packaged.
    if path in BOUND:
        return BOUND[path]
    package, cls = path.split('.')
    folder, stem = package.rsplit('/', 1)
    assert folder == '/Game/RglQA/Effects' and cls == stem + '_C'
    factory = u.BlueprintFactory()
    factory.set_editor_property('ParentClass', u.GameplayEffect)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(stem, folder, u.Blueprint, factory)
    assert bp and u.BlueprintEditorLibrary.compile_blueprint(bp)
    kind = u.BlueprintEditorLibrary.generated_class(bp)
    assert kind.get_path_name() == path
    obj = u.get_default_object(kind)
    obj.set_editor_property('DurationPolicy', u.GameplayEffectDurationType.INFINITE)
    obj.set_editor_property('StackLimitCount', 1)
    obj.set_editor_property('bFactorInStackCount', False)
    value = u.GameplayTag()
    value.import_text('(TagName="' + magnitude_tag + '")')
    mod = u.GameplayModifierInfo()
    mod.import_text('(Attribute=' + attribute.export_text() +
                    ',ModifierOp=AddBase,ModifierMagnitude=(MagnitudeCalculationType=SetByCaller,SetByCallerMagnitude=(DataTag=' +
                    value.export_text() + ')))')
    obj.set_editor_property('Modifiers', [mod])
    BOUND[path] = kind
    return kind


class Journey(PanelTest):
    def __init__(self, report, index=0):
        super().__init__(report)
        self.index = index
        self.fixture = block(WORK / 'rgl-fixtures.json')[index]
        self.replies = block(REPLIES)['generations'][index]
        assert self.replies['identity'] == self.fixture['identity']
        assert self.replies.get('deckDigest') == self.fixture['deck']['deckDigest'], 'Regenerate the QA reward receipts'
        _, info = variant()
        assert block(INFO) == info, 'Rebuild the QA adapter after changing production graphs'
        self.manager_path = info['asset']
        self.report['substitutions'] = info
        self.catalog = {r['id']:r for r in block(CATALOG)}
        self.stages = self.fixture['deck']['stages']
        self.awarded = []
        self.retired = set()
        self.watch = None

    def prepare(self):
        self.setup()
        self.bind()
        self.refresh_budget = 1
        self.last_boss_award = 0
        self.textures = IMAGES
        for stage in self.stages:
            if stage['kind'] != 'boss':
                neutral_textures(self, stage['rooms'])
        self.paths['Result'] = self.slots / ('DNDRglResult3745_' + self.identity + '.sav')
        assert not self.paths['Result'].exists()
        for key, slot in [('Death', 'DNDDeath3744'), ('Abandon', 'DNDAbandon3745'),
                          ('HealthTrace', 'DNDFirstFloorSkill3745_' + self.identity),
                          ('NativeAck', 'DNDRglExitAck3745')]:
            path = self.slots / (slot + '.sav')
            assert path.resolve() == path and not path.exists(), path
            self.paths[key] = path
        self.asc = add_asc(self.pawn)
        attrs = {a.attribute_name:a for a in self.asc.get_all_attributes()}
        self.effects = {}
        for key, attr, path, magnitude_tag, delta, limit in recipes():
            make_effect(attrs[attr], path, magnitude_tag)
            base, ok = self.asc.get_gameplay_attribute_value(attrs[attr])
            assert ok
            self.effects[key] = (attrs[attr],base,float(delta),limit)
        # The fixture variant changes only the name of the test Health field.
        # Subscribe using the same asynchronous graph as the real manager.
        self.hp = attrs['Health']
        self.call('AttachRoundHealth3744')
        self.watch = self.get('HealthTask3744')
        assert self.watch
        assert self.get('RoundCharacter3744') == self.pawn
        assert self.get('AbandonPlanMatch3745') == self.identity
        self.report.update(stages=[], started_at='confirmed-hold', player='neutral local editor pawn',
                           components='UE ASC test attributes, neutral UMG, no viewport or hardware input')
        self.proc('BeginStage')

    def phase(self, expected):
        assert not self.field('Faulted'), self.field('Fault')
        assert self.field('Phase') == expected, (expected,self.field('Phase'),self.field('LastProgress'))

    def dispatch(self, expected):
        self.proc('Dispatch')
        self.phase(expected)

    def replay(self, key, phase):
        self.command(key, choose=False)
        self.dispatch(phase)

    def verify_traits(self, reset=False):
        expected = [] if reset else self.awarded
        assert list(self.get('RglTraitIds3745')) == expected, (list(self.get('RglTraitIds3745')), expected)
        totals = Counter(expected)
        for name,(attr,base,delta,limit) in self.effects.items():
            assert totals[name] <= limit
            amount, found = self.asc.get_gameplay_attribute_value(attr)
            assert found and abs(amount - (base+delta*totals[name])) < .002, (name,amount,base,delta,totals[name])
        return dict(totals)

    def read(self, key):
        path = self.paths[key]
        assert path.exists() and path.resolve() == path
        saved = u.GameplayStatics.load_game_from_slot(path.stem, 0)
        assert saved
        return list(saved.get_editor_property('Events'))

    def write(self, key, payload):
        path = self.paths[key]
        assert path.resolve() == path
        klass = u.EditorAssetLibrary.load_blueprint_class(RECORD)
        record = u.GameplayStatics.create_save_game_object(klass)
        events = record.get_editor_property('Events')
        for item in payload:
            events.append(item)
        assert u.GameplayStatics.save_game_to_slot(record, path.stem, 0)
        assert self.read(key) == payload

    def route(self, stage):
        n, boss = stage['index'], stage['kind'] == 'boss'
        self.phase(2)
        assert n == self.field('Stage') and self.field('Nonce') == stage['nonce']
        choice_stage = n in (5, 10)
        assert boss == self.field('Final') == (n == 15)
        assert self.field('Boss') == boss and self.field('ChoiceStage') == choice_stage
        assert self.field('RefreshBudget') == self.refresh_budget
        assert all(not self.field('Refreshed'+str(i)) for i in range(1,4))
        assert [self.field(f'RefreshUsed{i}') for i in range(1, 4)] == [0, 0, 0]
        assert not self.field('NavReported')
        self.verify_traits()
        if boss:
            self.panel(None)
            assert len(stage['rooms']) == 1 and not self.field('CardsOpen') and not self.get('RglInputActive')
            choice = 1
        else:
            cards = stage['rooms']
            assert len(cards) == 3 and all(card['boon'] for card in cards)
            if choice_stage:
                assert stage['kind'] == 'choice'
                self.expect_rooms([*cards[:2], dict(cards[2], label='首领 · ' + cards[2]['label'])])
                assert '每格刷新 +2' in self.texts('Detail')[2]
                choice = 3 if self.index % 2 == 0 else (1 if n == 5 else 2)
            else:
                assert stage['kind'] == 'normal'
                self.expect_rooms(cards)
                choice = 1 + (n-1 + self.index) % 3
        room = stage['rooms'][choice-1]
        floor = str(2021+(n-1)//5)
        identity = self.fixture['identity']
        scope = [identity['matchKey'], str(identity['generation']), identity['planDigest'], str(n),
                 stage['nonce'], str(choice), room['id'], self.fixture['deck']['deckDigest']]
        self.write('FloorAck', ['DND3745.RglFloor.Receipt.1', *scope, floor])
        if boss:
            assert not room['boon']
            self.dispatch(3)
        else:
            self.replay(choice, 3)
            self.awarded.append(room['boon'])
        self.panel(None)
        assert self.read('FloorReq') == ['DND3745.RglFloor.Request.1', *scope]
        assert self.field('Band') == floor
        assert self.field('RoomId') == room['id'] and self.room('Token') == stage['nonce']
        boss_route = boss or (choice_stage and choice == 3)
        assert self.field('Boss') == boss_route
        assert self.room('State') == 1 and self.room('MoveLocked') and self.pc.call_method('IsMoveInputIgnored', ())
        self.current.update(room=room['id'], choice=None if boss else choice, trait=room['boon'],
                            totals=self.verify_traits(), band=floor, boss_route=boss_route)
        return room

    def land(self, stage, room):
        self.dispatch(3)
        assert self.room('State') == 3
        if stage['index'] == 1:
            aliases = [str(s.call_method('GetWorldAssetPackageFName', ())) for s in self.initial]
            self.flush()
            self.assert_gone(aliases)
        self.dispatch(3)
        assert self.room('State') == 4 and self.room('WaitingD')
        assert self.combat('Active') and self.combat('Token') == stage['nonce']
        for layer in 'ADS':
            expected = room['path' + layer]
            assert self.room('Path' + layer) == expected
            stream = self.room(layer)
            assert not stream.is_level_loaded()
            assert str(stream.call_method('GetWorldAssetPackageFName', ())).startswith(expected + '_LevelInstance_')
        defer_a = self.room('WaitingA')
        for layer in ('AD' if defer_a else 'D'):
            self.scene.system.call_method('SetBoolPropertyByName', (self.room(layer), 'bShouldBeVisibleInEditor', False))
        self.flush()
        assert not self.room('D').is_level_visible()
        if defer_a:
            assert not self.room('A').is_level_visible()
            self.dispatch(3)
            assert not self.room('WaitingA') and self.room('WaitingD')
            u.EditorLevelUtils.set_level_visibility(self.room('A').get_loaded_level(), True, False)
            self.flush()
        self.dispatch(3)
        assert not self.room('WaitingD'), (self.combat('CryptGround'), self.combat('CryptFailed'))
        u.EditorLevelUtils.set_level_visibility(self.room('D').get_loaded_level(), True, False)
        self.flush()
        self.dispatch(3)
        self.snapshot('landed-pending-base')
        assert self.room('State') == 5 and self.room('MoveLocked'), (self.room('State'), self.room('Failure'))
        base = self.walk()
        assert base and base.get_level() == self.room('A').get_loaded_level(), describe(base)
        assert self.active('HoldCurtain') and not self.field('ArrivalSeen')
        self.dispatch(3)
        assert self.room('Ready') and self.field('ArrivalSeen') and self.active('HoldCurtain')
        self.dispatch(4)
        assert not self.active('HoldCurtain')
        assert self.room('State') == 6 and self.room('Ready') and not self.room('MoveLocked')
        assert not self.pc.call_method('IsMoveInputIgnored', ())
        assert self.get('RglTraitAuditPassed3745')
        data = self.catalog[room['id']]
        actor = self.pawn.get_actor_location()
        center = self.room('Origin')
        assert abs(center.x-float(stage['originX']))<.01 and abs(center.y-float(stage['originY']))<.01
        local = point(actor-center)
        markers = data['markers']
        if markers:
            assert self.room('SawLiveStart') and not self.room('UsedStartBackup') and not self.room('UsedEarlyStart')
            if markers[0]['synthetic']:
                assert self.room('EarlyToken') == stage['nonce']
            assert any(abs(local[0]-m['location'][0])<.1 and abs(local[1]-m['location'][1])<.1 for m in markers)
        else:
            assert room['usePoint'] == '1'
            assert abs(local[0]-float(room['x']))<.1 and abs(local[1]-float(room['y']))<.1
        self.current.update(local_position=local, marker=bool(markers),
                            synthetic_pose=any(m['synthetic'] for m in markers))
        self.verify_traits()

    def seal(self, stage):
        # Let the actual director's Battle graph issue the first seal.
        assert self.combat('Cleared') and not self.combat('Sealed')

    def battle(self, stage, room):
        self.seq, self.spawned = 0, []
        self.dispatch(4)
        boss = self.current['boss_route']
        n = stage['index']
        final = n == 15
        if boss:
            self.boss(stage, room['pathD'])
        else:
            self.normal(stage)
        self.dispatch(11 if final else 5)
        assert self.combat('Sealed') and self.combat('Cleared')
        if boss and not final:
            self.refresh_budget += 2
            self.last_boss_award = n
        assert self.field('RefreshBudget') == self.refresh_budget
        assert self.field('LastBossRewardStage') == self.last_boss_award
        self.current['refresh_budget'] = self.refresh_budget
        if not final:
            self.panel('CompactPanel')
            assert self.field('Compact') and self.field('CardsOpen')
            if not boss:
                self.specimen()
                released = self.sample('sealed-late')
                assert released['Late'] == 1 and released['Cleared']
            self.dispatch(5)
            assert self.field('RefreshBudget') == self.refresh_budget
            self.panel('CompactPanel')
        self.verify_traits()

    def expect_reward_cards(self, rewards, refreshes):
        self.phase(5)
        self.panel('ChoicesPanel')
        cards = [rewards[i + 3 * used] for i, used in enumerate(refreshes)]
        expected = [card['label'] for card in cards]
        assert self.texts('Title') == expected, (self.texts('Title'), expected)
        properties = self.expect_gear_properties(cards)
        for i, used in enumerate(refreshes, 1):
            left = self.refresh_budget - used
            assert self.field(f'RefreshUsed{i}') == used
            assert self.field(f'Refreshed{i}') == (left == 0)
            assert self.active(f'RerollPanel{i}') and not self.active(f'PreviewPanel{i}')
            assert self.active(f'RerollReady{i}') == (left > 0)
            assert self.active(f'RerollUsed{i}') == (left == 0)
            if left:
                assert str(self.control(f'RerollCount{i}').get_text()) == f'剩 {left} 次'
        assert self.active('ChoiceExtract')
        self.report['cards'].append(dict(refreshes=list(refreshes), titles=expected,
                                         subtitles=self.texts('Subtitle'), details=self.texts('Detail'),
                                         properties=properties))

    def take(self, stage):
        packet = self.replies['rows'][stage['index']-1]
        n = stage['index']
        assert packet['stage'] == packet['requestId'] == n
        rewards = stage['rewards'] + stage['rerolls']
        targets = packet.get('refreshes', [int(bool(packet['mask'] & (1 << i))) for i in range(3)])
        assert len(targets) == 3 and all(0 <= count <= self.refresh_budget for count in targets)
        assert packet['option'] == packet['slot'] + 3 * targets[packet['slot'] - 1]
        self.replay(6, 5)
        used = [0, 0, 0]
        self.expect_reward_cards(rewards, used)
        for i in (0, 2, 1):
            for _ in range(targets[i]):
                self.replay(7+i, 5)
                used[i] += 1
                self.expect_reward_cards(rewards, used)
            if used[i] == self.refresh_budget:
                self.replay(7+i, 5)
                self.expect_reward_cards(rewards, used)
        if n in (2, 5, 10):
            self.replay(4, 5)
            self.panel('ConfirmPanel')
            self.replay(5, 5)
            self.expect_reward_cards(rewards, used)
        self.replay(packet['slot'], 6)
        self.panel(None)
        assert self.field('LastClaim') == packet['itemId'] and self.field('Choice') == packet['option']
        assert self.field('GearStatus') == 1 and self.field('GearRequestId') == n
        events = self.read('GearReq')
        assert events == packet['events'], (events, packet['events'])
        self.dispatch(6)
        assert self.room('Ready') and not self.room('Closing')
        payload = base64.b64decode(packet['granted'], validate=True)
        dest = self.paths['GearAck']
        assert payload.startswith(b'GVAS') and dest.resolve() == dest
        dest.write_bytes(payload)
        self.call('RglPollGear3745')
        assert self.field('GearStatus') == 2
        self.dispatch(7)
        assert self.room('Closing') and self.room('MoveLocked')
        self.current['reward'] = {k:packet[k] for k in ('requestId','slot','option','itemId')}
        self.current['reward']['refreshes'] = used

    def retire_and_advance(self, stage):
        aliases = [str(self.room(s).call_method('GetWorldAssetPackageFName', ())) for s in 'ADS']
        self.dispatch(7)
        assert self.room('State') == 2 and self.walk() == self.hold
        self.dispatch(7)
        assert self.room('State') == 3 and not self.combat('Active')
        assert not any(u.SystemLibrary.is_valid(a) for a in self.spawned)
        self.dispatch(7)
        self.flush()
        self.assert_gone(aliases)
        rest = stage['index'] in REST_STAGES
        self.dispatch(10 if rest else 2)
        if rest:
            assert self.room('State') == 0 and not any(self.room(layer) for layer in 'ADS')
            assert self.base() == self.hold and not self.combat('Active')
            self.verify_traits()
            self.call('RglFinishRest3745')
            self.phase(2)
            self.current['rest_skipped'] = True
        assert self.room('State') == 0 and self.field('Stage') == stage['index'] + 1
        assert not self.room('MoveLocked') and not self.pc.call_method('IsMoveInputIgnored', ())
        self.verify_traits()

    def finish(self):
        self.phase(11)
        self.panel('VictoryPanel')
        assert self.active('VictoryPanel') and self.room('Ready')
        assert self.combat('BossDead') and u.SystemLibrary.is_valid(self.spawned[0])
        assert not self.room('MoveLocked') and not self.pc.call_method('IsMoveInputIgnored', ())
        self.dispatch(11)
        assert self.field('ExitStatus') == 0 and self.field('GearRequestId') == 14
        assert not self.paths['Result'].exists()
        assert not (self.stages[-1]['rewards'] or self.stages[-1]['rerolls'])
        last_request = self.paths['GearReq'].read_bytes()
        assert last_request.startswith(b'GVAS')
        self.scene.system.call_method('SetIntPropertyByName', (self.manager, 'RglInputChoice', 4))
        self.dispatch(8)
        assert not self.active('VictoryPanel') and self.paths['GearReq'].read_bytes() == last_request
        assert self.field('ExitStatus') == 1 and self.field('WinType') == 'cleared'
        assert self.field('ExitCompletion') == 'boss' and self.room('Ready')
        assert not self.field('CardsOpen')
        assert len(self.awarded) == 14 and len(self.retired) == 45
        assert not self.paths['Result'].exists()
        self.report.update(end='final portal requested', picks=len(self.awarded), floor_transitions=14)
        self.proc('Stop')
        self.verify_traits(reset=True)
        assert not self.field('Active') and not self.combat('Active')
        history = self.read('History')
        assert history == list(self.field('History'))
        labels = [item.split('|')[2] for item in history]
        for code,expected in (('map-trait:',14),('boss-room',1),('room-request',15),
                             ('landed',15),('earned',14),('in-bag:',14),('victory-loot',1),
                             ('cleared',1),('released',1)):
            assert sum(t.startswith(code) for t in labels) == expected, code
        assert [row['index'] for row in self.report['stages'] if row.get('rest_skipped')] == list(REST_STAGES)
        assert labels.index('victory-loot') < labels.index('cleared') < labels.index('released')
        assert not any(t.startswith(('fault:', 'map-trait-failed:', 'traits-unconfirmed')) for t in labels)
        self.report.update(history=history, cleared_traits=True, success=True)

    def run(self):
        self.prepare()
        for stage in self.stages:
            self.current = dict(index=stage['index'], samples=[])
            self.report['stages'].append(self.current)
            room = self.route(stage)
            self.land(stage, room)
            self.battle(stage, room)
            if stage['index'] < 15:
                self.take(stage)
                self.retire_and_advance(stage)
        self.finish()

    def close(self):
        if self.watch and u.SystemLibrary.is_valid(self.watch):
            self.watch.call_method('EndAction', ())
        if self.manager and u.SystemLibrary.is_valid(self.manager):
            effects = self.get('SkillTraceEffects3745')
            if effects and u.SystemLibrary.is_valid(effects):
                effects.call_method('EndAction', ())
        super().close()


def main():
    out = dict(client=False, viewport=False, player_data=False, success=False, runs=[])
    for index in range(2):
        row = {'success': False}
        out['runs'].append(row)
        active = Journey(row, index)
        try:
            active.run()
        except Exception:
            row['failure'] = traceback.format_exc()
            if active.manager:
                row['at'] = {k:str(active.field(k)) for k in ('Stage','Phase','Fault','LastProgress')}
                row['recent'] = list(active.field('History'))[-5:]
            raise
        finally:
            try:
                active.close()
            finally:
                OUT.write_text(json.dumps(out,indent=2),encoding='utf8')
    out['success'] = True
    OUT.write_text(json.dumps(out,indent=2),encoding='utf8')


if __name__ == '__main__':
    main()
