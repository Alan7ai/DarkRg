"""One editor world per synthetic lobby run. No PIE, viewport, input or player data."""
from pathlib import Path
import base64
import json
import os
import re
import sys
import time
import traceback
import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from endings import Terminal
from journey import block, CATALOG
from panels import PanelTest
from portal_adapter import variant, INFO
from make_maps import WORK, check_project


def packet(path):
    assert path.resolve() == path
    data = path.read_bytes()
    assert data.startswith(b'GVAS')
    return base64.b64encode(data).decode('ascii')


def write_slot(path, encoded):
    assert path.resolve() == path
    content = base64.b64decode(encoded, validate=True)
    assert content.startswith(b'GVAS')
    path.write_bytes(content)


class Channel:
    def __init__(self):
        check_project()
        name = os.environ['RGL_QA_SESSION']
        assert re.fullmatch('qa-campaign-[a-zA-Z0-9]{6}', name)
        self.folder = WORK / name
        assert self.folder.resolve() == self.folder and self.folder.is_dir()
        self.seq = 0

    def exchange(self, index, action, **args):
        self.seq += 1
        call = dict(seq=self.seq, round=index, type=action, **args)
        source = self.folder / f'event-{self.seq}.json'
        reply = self.folder / f'reply-{self.seq}.json'
        assert not source.exists() and not reply.exists()
        part = source.with_suffix('.tmp')
        with part.open('x', encoding='utf8') as stream:
            json.dump(call, stream, ensure_ascii=False)
        part.rename(source)
        until = time.monotonic() + 70
        while not reply.exists():
            if (self.folder/'abort.json').exists():
                raise RuntimeError('Campaign controller stopped after ' + action)
            if time.monotonic() > until:
                raise TimeoutError(f'Missing editor reply {self.seq}: {action}')
            time.sleep(.015)
        message = block(reply)
        assert message['seq'] == self.seq
        return message['value']


class Campaign(Terminal):
    def __init__(self, report, channel, index, manager_info):
        PanelTest.__init__(self, report)
        self.index = index
        self.channel = channel
        self.watch = None
        self.fixture = channel.exchange(index, 'begin')
        self.outcome, self.last = self.fixture['outcome'], self.fixture['stage']
        self.stages = self.fixture['deck']['stages']
        self.manager_path = manager_info['asset']
        self.catalog = {row['id']:row for row in block(CATALOG)}
        self.awarded = []
        self.retired = set()
        self.waiting_band = None
        self.seen_floors = []
        self.intent_history = None
        self.replies = {'rows': []}
        for stage in self.stages[:-1]:
            n = stage['index']
            mask = (n-1) % 8
            slot = (n-1) % 3 + 1
            refreshes = [int(bool(mask & (1 << i))) for i in range(3)]
            if self.outcome == 'cleared' and n in (5, 10):
                # Exercise the new bank immediately after winning each optional boss.
                refreshes[slot-1] = 3 if n == 5 else 5
            option = slot + 3 * refreshes[slot-1]
            item = (stage['rewards']+stage['rerolls'])[option-1]['id']
            ident = self.fixture['identity']
            rows = ['DND3745.RglGear.Request.1',ident['matchKey'],str(ident['generation']),
                    ident['planDigest'],str(n),stage['nonce'],str(option),item,str(n)]
            self.replies['rows'].append(dict(stage=n,mask=mask,refreshes=refreshes,slot=slot,option=option,
                                             requestId=n,itemId=item,events=rows))
        self.report.update(outcome=self.outcome,last=self.last,identity=self.fixture['identity'])

    def write(self, key, payload):
        # With no game client there is no synchronous save callback. Wait for
        # the original request bytes first, then re-read the C++ response.
        if key == 'FloorAck':
            assert self.waiting_band is None
            self.waiting_band = payload
        else:
            super().write(key,payload)

    def read(self, key):
        event = super().read(key)
        if key not in ('GearReq', 'FloorReq'):
            return event
        stage = int(event[4])
        mode = 'floor' if key == 'FloorReq' else 'grant'
        ack = self.channel.exchange(self.index, mode, stage=stage, packet=packet(self.paths[key]))
        if key == 'FloorReq':
            assert self.waiting_band and self.field('Band') == ''
            write_slot(self.paths['FloorAck'], ack)
            assert super().read('FloorAck') == self.waiting_band
            assert not self.field('BandChecked') and self.field('BandTries') == 1
            assert self.room('State') == 1
            self.dispatch(3)
            assert self.field('BandChecked') and self.field('BandTries') == 2
            assert self.room('State') == 1 and super().read(key) == event
            assert self.field('Band') == self.waiting_band[-1]
            self.seen_floors.append(self.field('Band'))
            self.waiting_band = None
        else:
            row = self.replies['rows'][stage-1]
            assert row['events'] == event and 'granted' not in row
            row['granted'] = ack
        return event

    def set_timer(self, name, value):
        self.scene.system.call_method('SetDoublePropertyByName', (self.manager,'RglExit'+name+'3745',value))

    def check_portal(self):
        # Test the actual decision, spawn, save and arm nodes. This neutral
        # editor world never dispatches overlap events or game travel.
        assert self.field('ExitStatus') == 1 and not self.paths['Result'].exists()
        if not self.move.is_active():
            self.move.activate(True)
        self.call('PollRglExit3745')
        self.report['portal'] = status = dict(spawn=self.field('ExitStatus'),
            cleanup=self.field('ExitNeedsCleanup'), marker=self.field('ExitMarkerWritten'),
            move_active=self.move.is_active(), ignored=self.pc.call_method('IsMoveInputIgnored', ()))
        assert self.field('ExitStatus') == 2 and self.field('ExitMarkerWritten'), status
        gate = self.field('ExitPortal')
        spawner = self.field('ExitSpawner')
        assert gate and spawner and gate.get_owner() == spawner
        assert gate.get_level() == self.manager.get_level() and spawner.get_owner() == self.manager
        self.scene.spawned.extend([spawner, gate])
        box, = gate.get_components_by_class(u.BoxComponent)
        assert not gate.get_editor_property('QAOpened')
        assert not box.get_editor_property('generate_overlap_events')
        assert str(box.get_collision_profile_name()) == 'NoCollision'
        assert box.get_unscaled_box_extent().equals(u.Vector(95,95,110))
        stage = self.stages[self.last-1]
        expected = ['DND3745.RglResult.1', self.identity,str(self.fixture['identity']['generation']),
                    self.fixture['identity']['planDigest'],str(self.last),stage['nonce'],self.outcome,
                    'boss' if self.field('Boss') else 'kills']
        assert self.read('Result') == expected
        # The editor exposes no game timer ticks. Invoke the scheduled
        # no-argument callback explicitly, then advance just the test clock.
        gate.call_method('PortalOpen', ())
        assert gate.get_editor_property('QAOpened')
        self.set_timer('ArmAfter', -1.0)
        self.call('PollRglExit3745')
        assert self.field('ExitArmed') and self.field('ExitStatus') in (2,3)
        assert str(box.get_collision_profile_name()) == 'Aura'
        assert box.get_editor_property('generate_overlap_events')
        capsule = self.pawn.get_editor_property('capsule_component')
        position = self.pawn.get_actor_location()
        world_transform = box.get_world_transform()
        assert world_transform.translation.equals(position)
        actors = u.SystemLibrary.component_overlap_components(box, world_transform,
                   [u.ObjectTypeQuery.ECC_PAWN], u.CapsuleComponent, [gate]) or ()
        assert capsule in actors
        status.update(armed=self.field('ExitStatus'), geometry=True, portal_open=True)
        self.intent_history = self.read('History')
        assert self.outcome in [line.split('|')[2] for line in self.intent_history]
        ack = self.channel.exchange(self.index, 'intent', stage=self.last,
                                    packet=packet(self.paths['Result']), history=packet(self.paths['History']))
        # Neither a movement lock nor stale confirmation is success.
        self.write('NativeAck',['DND3745.RglExit.Accept.1','foreign',*expected[2:]])
        self.set_timer('NextAck',-1.0)
        self.pc.call_method('SetIgnoreMoveInput',(True,))
        try:
            self.call('PollRglExit3745')
            assert self.field('ExitStatus') == 3 and not self.get('AbandonStairAccepted3745')
            assert not self.field('ExitNativeAccepted')
        finally:
            self.pc.call_method('SetIgnoreMoveInput',(False,))
        write_slot(self.paths['NativeAck'], ack)
        self.set_timer('NextAck',-1.0)
        self.call('PollRglExit3745')
        assert self.field('ExitStatus') == 5 and self.get('AbandonStairAccepted3745')
        assert self.field('ExitNativeAccepted') and self.read('Result') == expected
        status.update(wrong_refused=True,accepted=self.field('ExitStatus'))

    def proc(self, proc):
        if proc == 'Stop' and self.outcome != 'death' and self.field('Phase') == 8:
            self.check_portal()
        return super().proc(proc)

    def send(self):
        history = self.read('History')
        labels = [item.split('|')[2] for item in history]
        assert len(self.seen_floors) == self.last and labels.count('landed') == self.last
        assert [l[5:] for l in labels if l.startswith('band:')] == self.seen_floors
        assert not any(l.startswith(('traits-unconfirmed','fault:')) for l in labels)
        assert labels.count('released') == 1
        if self.intent_history is not None:
            assert history[:len(self.intent_history)] == self.intent_history
            assert 'released' in labels[len(self.intent_history):]
        self.stopped()
        death = self.outcome == 'death'
        assert self.paths['Death'].exists() == death and self.paths['Result'].exists() != death
        summary = dict(landings=len(self.report['stages']),map_bonuses=len(self.awarded),
                       bands=self.seen_floors,history=len(history),traits_reset=True,
                       portal=self.report.get('portal'),dead=death)
        result = self.channel.exchange(self.index, 'settle', stage=self.last,
            history=packet(self.paths['History']),summary=summary,
            result=None if death else packet(self.paths['Result']),
            death=packet(self.paths['Death']) if death else None)
        assert result == {'released':True}


def main():
    channel = Channel()
    _, info = variant()
    assert block(INFO) == info, 'Rebuild portal-adapter with the current manager'
    result = {'editor_only':True, 'client':False, 'viewport':False, 'player_data':False, 'success':False,
              'substitutions':info, 'cases':[], 'floor_ack':'production Dispatch retry after external C++ bridge reply'}
    target = WORK / 'qa-campaign-editor.json'
    for i, action in enumerate(('withdraw', 'death-payout', 'cleared')):
        row = {'success':False}
        result['cases'].append(row)
        active = Campaign(row,channel,i,info)
        try:
            if action == 'cleared':
                active.run()
            else:
                active.run_case(action,active.last)
            active.send()
        except Exception:
            row['error'] = traceback.format_exc()
            if active.manager:
                row['at'] = {key:str(active.field(key)) for key in
                              ('Stage','Phase','Fault','LastProgress','Active','GearStatus','ExitStatus')}
                row['recent'] = list(active.field('History'))[-6:]
            raise
        finally:
            try:
                active.close()
            finally:
                target.write_text(json.dumps(result,indent=2),encoding='utf8')
    result['success'] = True
    target.write_text(json.dumps(result,indent=2),encoding='utf8')


if __name__ == '__main__':
    main()
