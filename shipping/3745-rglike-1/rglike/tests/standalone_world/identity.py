"""Regression for an authority-side component disappearing or being replaced."""
from pathlib import Path
import hashlib
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from transfer import WORK
from endings import Terminal
from journey import PanelTest, block, CATALOG
from fixture_manager import INFO, variant
from encounters import EncounterTest, tag, add_asc, GAS


def change(actor):
    old = GAS.call_method('GetAbilitySystemComponent', (actor,))
    assert old and old.get_owner() == actor
    old.call_method('K2_DestroyComponent',(actor,))
    assert not GAS.call_method('GetAbilitySystemComponent',(actor,))
    new = add_asc(actor)
    assert new != old and new.get_owner() == actor
    return new


class Roster(EncounterTest):
    def observe(self):
        self.setup()
        self.retired = set()
        add_asc(self.pawn)
        cases = self.report['samples'] = []
        for stage in self.fixture['deck']['stages'][:4]:
            self.seq, self.spawned = 0, []
            self.current = dict(samples=[],stage=stage['index'])
            cases.append(self.current)
            self.load(stage, hidden_d=True)
            if stage['index'] == 1:
                a,b = self.specimen(),self.specimen()
                pending = self.specimen(activate=False)
                before = self.sample('not-ready')
                assert before['Pending']==1 and before['Required']==3
                tag(a)
                tag(b)
                self.sample('killed-both')
                assert self.scene.actors.destroy_actor(pending)
                sample = self.sample('lost-before-ready')
                self.report['lost'] = sample
                self.specimen()
                self.sample('replacement-considered-separately')
            elif stage['index']==2:
                a = self.specimen()
                self.sample('alive')
                tag(a)
                row = self.sample('death')
                assert row['Dead']==1 and row['Cleared']
                change(a)
                self.call('SealRGLCombat',stage['nonce'])
                sample = self.sample('new-asc-revival')
                self.report['revived'] = sample
                tag(a)
                sample = self.sample('died-again')
                self.report['killed_again'] = sample
            elif stage['index']==3:
                a = self.specimen()
                self.sample('alive')
                tag(a)
                self.sample('death')
                old = GAS.call_method('GetAbilitySystemComponent',(a,))
                old.call_method('K2_DestroyComponent',(a,))
                assert self.sample('corpse-lost-asc')['Dead']==1
                assert self.scene.actors.destroy_actor(a)
                self.report['ordinary_corpse'] = self.sample('removed-corpse')
            else:
                # Never give credit for a provisional slot. Only the first
                # positive room sample makes this actor a permanent target.
                a,b = self.specimen(),self.specimen()
                target = self.specimen(activate=False)
                inside = target.get_actor_location()
                outside = self.combat('Origin') + u.Vector(1750, -400, inside.z)
                assert self.sample('placing')['Pending']==1
                target.set_actor_location(outside,False,True)
                tag(a)
                tag(b)
                row = self.sample('unresolved-outside')
                assert (row['Observed'],row['Dead'],row['Pending'],row['Cleared'])==(3,2,1,False), row
                add_asc(target)
                row = self.sample('confirmed-outside')
                assert (row['Observed'],row['Dead'],row['Pending'],row['Cleared'])==(2,2,0,False), row
                assert self.sample('placed-stable')['Cleared']
                target.set_actor_location(inside,False,True)
                self.call('SealRGLCombat', stage['nonce'])
                assert not self.combat('Sealed')
                row = self.sample('registered-inside')
                assert (row['Observed'],row['Dead'],row['Required'],row['Cleared'])==(3,2,3,False), row
                target.set_actor_location(outside,False,True)
                row = self.sample('registered-still-counts')
                assert row['FaultCandidate']=='ordinary-outside-room' and row['Required']==3, row
                target.set_actor_location(inside,False,True)
                tag(target)
                row = self.sample('third-confirmed-kill')
                assert row['Dead']==3 and row['Cleared'] and not row['FaultCandidate'], row
                self.report['boundary_placement'] = self.current['samples']
            self.retire(stage)


class Living(Terminal):
    def __init__(self, report, asset):
        PanelTest.__init__(self, report)
        self.index, self.manager_path = 0,asset
        self.watch = None
        self.catalog = {row['id']:row for row in block(CATALOG)}
        self.stages = self.fixture['deck']['stages']
        self.awarded, self.retired = [],set()

    def observe(self):
        self.prepare()
        self.current = dict(index=1,samples=[])
        first = self.stages[0]
        room = self.route(first)
        self.land(first,room)
        assert len(self.awarded)==1
        prev = self.get('HealthTask3744')
        initial = list(self.get('RglTraitClaims3745'))
        assert len(initial)==1
        self.asc = change(self.pawn)
        hp = {a.attribute_name:a for a in self.asc.get_all_attributes()}['Health']
        self.hp = hp
        rejected = self.report['refused'] = []
        def cannot_handoff(why):
            self.proc('ReviewHealth')
            assert self.field('HealthChanging') and not self.field('HealthReviewBusy')
            assert self.get('HealthTask3744') == prev
            assert self.get('RglTraitASC3745') != self.asc
            assert list(self.get('RglTraitClaims3745')) == initial
            assert not self.paths['Death'].exists()
            rejected.append(why)
        # Same pawn is not sufficient evidence for a cross-round rebind.
        for name in ('PlanGeneration', 'PlanMatch', 'PlanDigest'):
            original = self.get(name)
            self.scene.system.call_method('SetStringPropertyByName',(self.manager,name,'mismatch'))
            assert self.get(name)=='mismatch'
            cannot_handoff(name)
            self.scene.system.call_method('SetStringPropertyByName',(self.manager,name,original))
        tag(self.pawn)
        cannot_handoff('Mode.Death')
        tag(self.pawn,active=False)
        self.proc('Dispatch')
        self.proc('Dispatch')
        assert not self.field('HealthChanging') and not self.field('HealthReviewBusy')
        assert self.get('RglHealthSource3745') == self.asc
        self.report['rebound_count'] = sum(row.split('|')[2]=='health-rebound' for row in self.field('History'))
        assert self.report['rebound_count']==1
        new = self.get('HealthTask3744')
        self.watch = new
        self.report.update(new_listener=bool(new and new != prev),
                           restored=self.get('RglTraitASC3745')==self.asc,
                           same_claims=list(self.get('RglTraitClaims3745'))==initial,
                           new_component_hp=self.asc.get_gameplay_attribute_value(hp)[0])
        if self.report['restored']:
            self.verify_traits()
        self.hit(-1)
        self.report['nonlethal'] = self.paths['Death'].exists()
        self.hit(-10000)
        self.report.update(dead=self.paths['Death'].exists(),ending=self.get('EndingRound3744'),
                           stopped=not self.field('Active'))
        if self.paths['Death'].exists():
            self.report['death_event'] = self.read('Death')
            self.stopped()
            self.proc('Dispatch')
            self.hit(-1)
            assert self.read('Death')==self.report['death_event']
            assert not self.paths['Result'].exists() and not self.paths['Abandon'].exists()
        else:
            self.proc('Stop')


def main():
    info = block(INFO)
    file = (WORK/'fixture-journey.py').read_text(encoding='utf8')
    assert hashlib.sha256(file.encode('utf8')).hexdigest() == info['fixture_sha256']
    assert info==variant()[1], 'Regenerate the production-matching QA variant'
    result = dict(success=False,editor_only=True,client=False,fixture=info['fixture_sha256'],
                  roster={},player={})
    target = WORK / 'qa-identity.json'
    try:
        for runner in (lambda: Roster(result['roster']),lambda: Living(result['player'],info['asset'])):
            case = runner()
            try:
                case.observe()
            finally:
                case.close()
        state = result['roster']
        assert state['ordinary_corpse']['Dead']==1 and state['ordinary_corpse']['Cleared']
        assert (state['lost']['Observed'],state['lost']['Pending'],state['lost']['Cleared'])==(3,1,False)
        assert (state['revived']['Observed'],state['revived']['Dead'],state['revived']['Sealed'])==(1,0,False)
        assert state['killed_again']['Dead']==1 and state['killed_again']['Cleared']
        player = result['player']
        assert not player['nonlethal']
        assert all(player[k] for k in ('restored','same_claims','new_listener','dead','ending','stopped'))
        result['success'] = True
    except Exception:
        result['error'] = traceback.format_exc()
        raise
    finally:
        target.write_text(json.dumps(result,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
