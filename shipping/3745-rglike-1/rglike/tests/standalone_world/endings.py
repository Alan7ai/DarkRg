"""Neutral terminal paths through UE health callbacks, active input and item receipts."""
from pathlib import Path
import base64
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from journey import Journey, WORK

OUT = WORK/'qa-endings.json'
HITS = {}


def damage_effect(attribute, amount):
    if amount in HITS:
        return HITS[amount]
    factory = u.BlueprintFactory()
    factory.set_editor_property('ParentClass', u.GameplayEffect)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset('GE_NeutralHit' + str(abs(amount)),
                                     '/Game/RglQA/Effects', u.Blueprint, factory)
    assert bp and u.BlueprintEditorLibrary.compile_blueprint(bp)
    cls = u.BlueprintEditorLibrary.generated_class(bp)
    defaults = u.get_default_object(cls)
    defaults.set_editor_property('DurationPolicy', u.GameplayEffectDurationType.INSTANT)
    modifier = u.GameplayModifierInfo()
    modifier.import_text('(Attribute=' + attribute.export_text() +
                         ',ModifierOp=AddBase,ModifierMagnitude=(MagnitudeCalculationType=ScalableFloat,' +
                         'ScalableFloatMagnitude=(Value=' + str(float(amount)) + ')))')
    defaults.set_editor_property('Modifiers', [modifier])
    HITS[amount] = cls
    return cls


class Terminal(Journey):
    def hit(self, amount):
        before, ok = self.asc.get_gameplay_attribute_value(self.hp)
        assert ok
        cls = damage_effect(self.hp, amount)
        spec = self.asc.make_outgoing_spec(cls, 1, self.asc.make_effect_context())
        self.asc.apply_gameplay_effect_spec_to_self(spec)
        after, ok = self.asc.get_gameplay_attribute_value(self.hp)
        assert ok
        self.report.setdefault('hits',[]).append(dict(before=before,after=after))
        return before, after

    def stopped(self):
        assert not self.get('RglInputActive') and not self.get('RglInputActor')
        assert not self.field('Active') and not self.combat('Active')
        assert not self.room('MoveLocked') and not self.pc.call_method('IsMoveInputIgnored', ())
        assert not self.field('View') and not self.field('CardsOpen')
        assert not self.field('TraitRemovalPending')
        self.verify_traits(reset=True)

    def kill(self, stage, pending):
        assert not self.paths['Death'].exists() and not self.get('EndingRound3744')
        before, after = self.hit(-1)
        assert before > after > 0 and not self.paths['Death'].exists()
        assert self.field('Active')
        before, after = self.hit(-10000)
        assert before > 0 >= after, (before, after)
        assert self.get('EndingRound3744') and self.paths['Death'].exists()
        self.stopped()
        notice = self.read('Death')
        identity = self.fixture['identity']
        assert notice[:4] == ['DND3744.Death.1',identity['matchKey'],str(identity['generation']),identity['planDigest']]
        assert len(notice)==6 and float(notice[4])>0>=float(notice[5]), notice
        if pending:
            # A successful native response arriving after death cannot restart payout.
            reply = self.replies['rows'][stage['index']-1]
            path = self.paths['GearAck']
            assert path.resolve() == path
            path.write_bytes(base64.b64decode(reply['granted'], validate=True))
            self.call('RglPollGear3745')
            assert self.field('GearStatus') == 0
        self.proc('Dispatch')
        self.call('RecordAbandon3745')
        self.hit(-1)
        assert self.read('Death') == notice and not self.paths['Abandon'].exists()
        self.stopped()
        self.report['death'] = notice
        assert not self.paths['Result'].exists()

    def withdraw(self, stage):
        self.panel('CompactPanel')
        self.replay(4, 5)
        self.panel('ConfirmPanel')
        self.replay(5, 5)
        self.panel('CompactPanel')
        self.replay(4, 5)
        self.panel('ConfirmPanel')
        self.replay(4, 8)
        self.panel(None)
        assert self.field('ExitStatus') == 1 and self.field('WinType') == 'withdrawn'
        assert self.field('ExitOutcome') == 'withdrawn' and self.field('ExitStage') == stage['index']
        assert self.field('ExitStageNonce') == stage['nonce']
        expected = 'boss' if self.current['boss_route'] else 'kills'
        assert self.field('ExitCompletion') == expected and self.field('ExitBoundCompletion') == expected
        assert self.field('GearRequestId') == stage['index']-1
        assert self.room('Ready') and not self.paths['Death'].exists()
        assert not self.get('AbandonStairAccepted3745') and not self.paths['Result'].exists()
        self.verify_traits()
        self.report.update(terminal='withdrawal requested', completion=expected, awards=stage['index']-1)
        self.proc('Stop')
        self.stopped()

    def run_case(self, action, last):
        self.prepare()
        for stage in self.stages[:last]:
            self.current = dict(index=stage['index'],samples=[])
            self.report['stages'].append(self.current)
            room = self.route(stage)
            if action == 'death-transfer' and stage['index']==last:
                self.dispatch(3)
                assert self.room('MoveLocked')
                self.kill(stage, False)
                break
            self.land(stage,room)
            if action == 'death-fight' and stage['index']==last:
                self.dispatch(4)
                self.kill(stage, False)
                break
            self.battle(stage,room)
            if stage['index'] < last:
                self.take(stage)
                self.retire_and_advance(stage)
                continue
            if action == 'withdraw':
                self.withdraw(stage)
            elif action == 'death-reward':
                self.replay(6, 5)
                self.panel('ChoicesPanel')
                self.kill(stage, False)
            elif action == 'death-confirm':
                self.replay(4, 5)
                self.panel('ConfirmPanel')
                self.kill(stage, False)
            elif action == 'death-payout':
                self.replay(6, 5)
                packet = self.replies['rows'][stage['index']-1]
                assert packet['option']==packet['slot']
                self.replay(packet['slot'], 6)
                assert self.read('GearReq') == packet['events']
                self.kill(stage, True)
            elif action == 'abandon':
                self.call('RecordAbandon3745')
                self.proc('Stop')
                self.stopped()
                abandon = self.read('Abandon')
                assert abandon[0]=='DND3745.Abandon.1' and abandon[-1]=='level-transition'
                assert not self.paths['Death'].exists() and not self.paths['Result'].exists()
                self.report['abandon'] = abandon
            else:
                raise AssertionError(action)
        history = self.read('History')
        labels = [item.split('|')[2] for item in history]
        assert labels.count('released')==1, labels[-6:]
        assert not any(t.startswith('fault:') for t in labels)
        assert sum(t.startswith('in-bag:') for t in labels)==last-1
        assert sum(t=='withdrawn' for t in labels)==int(action=='withdraw')
        assert 'cleared' not in labels
        self.report['history'] = history
        self.report['success'] = True


def main():
    out = {'client':False, 'player_data':False, 'hardware_input':False, 'success':False, 'cases':[]}
    for index,(action,last) in enumerate((('death-fight',1),('death-transfer',2),('death-reward',2),
            ('death-confirm',1),('death-payout',2),('abandon',2),('withdraw',1),('withdraw',5),('withdraw',10))):
        item = dict(action=action, last=last, success=False)
        out['cases'].append(item)
        active = Terminal(item, index%2)
        try:
            active.run_case(action,last)
        except Exception:
            item['error'] = traceback.format_exc()
            if active.manager:
                item['at'] = {key:str(active.field(key)) for key in
                              ('Stage','Phase','Fault','LastProgress','Active','GearStatus','ExitStatus')}
                item['recent'] = list(active.field('History'))[-4:]
            raise
        finally:
            try:
                active.close()
            finally:
                OUT.write_text(json.dumps(out,indent=2),encoding='utf8')
    out['success'] = True
    OUT.write_text(json.dumps(out,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
