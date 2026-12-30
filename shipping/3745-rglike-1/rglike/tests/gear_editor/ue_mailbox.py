"""Isolated UE half of the gear GVAS interoperability test.

No PIE, live inventory, external profile or client. A neutral Character,
PlayerController and GameState in the editor satisfy the game's ordinary
ownership checks. The read-only cases include detached and expired requests.
"""
from pathlib import Path
import base64
import json
import sys
import traceback

import unreal as u


Q = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Q / 'tests/standalone_world'))
from local_context import NeutralWorld
PROJECT = Q.parent / 'research' / 'lower-floor-3744'
WORK = PROJECT / 'Saved' / 'Package3744'
ROOT = '/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745'
REWARDED_STAGES = 14
OPTIONS_PER_STAGE = 18
OFFERS_PER_GENERATION = REWARDED_STAGES * OPTIONS_PER_STAGE


def load(name):
    return json.loads((WORK / name).read_text(encoding='utf8'))


def write(name, data):
    target = WORK / name
    assert not target.is_symlink() and target.resolve().parent == WORK.resolve()
    target.write_text(json.dumps(data, separators=(',', ':')) + '\n', encoding='utf8')


def binary(encoded):
    data = base64.b64decode(encoded, validate=True)
    assert data.startswith(b'GVAS')
    return data


def set_property(actor, name, value):
    system = u.get_default_object(u.load_class(None, '/Script/Engine.KismetSystemLibrary'))
    kind = {bool: 'Bool', int: 'Int', float: 'Double', str: 'String'}[type(value)]
    system.call_method('Set' + kind + 'PropertyByName', (actor, name, value))
    assert actor.get_editor_property(name) == value, (name, actor.get_editor_property(name), value)


class TestSession:
    def __init__(self):
        saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
        assert saved == (PROJECT / 'User' / 'Saved').resolve() and saved.is_relative_to(PROJECT.resolve()), saved
        assert (WORK / 'rgl-fixtures.json').is_file() and WORK.resolve() == PROJECT.resolve() / 'Saved' / 'Package3744'
        self.slots = saved / 'SaveGames'
        self.slots.mkdir(exist_ok=True)
        assert self.slots.resolve() == self.slots and not self.slots.is_symlink()
        self.owned = set()
        self.context = NeutralWorld()
        self.context_info = {}
        assert self.context.setup(self.context_info), self.context_info
        self.actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        self.runner = u.EditorAssetLibrary.load_blueprint_class(ROOT)
        assert self.runner

    def reserve(self, stem):
        path = self.slots / (stem + '.sav')
        assert path.parent == self.slots and path.resolve() == path and not path.is_symlink()
        if path not in self.owned:
            assert not path.exists(), 'Unexpected existing editor test file ' + str(path)
            self.owned.add(path)
        return path

    def start(self, example):
        self.identity = example['identity']
        self.key = self.identity['matchKey']
        self.reserve('DNDRoundPlan3744').write_bytes(binary(example['main']))
        self.reserve('DNDRglPlan3745').write_bytes(binary(example['rgl']))
        self.request = self.reserve('DNDRglGearReq3745_' + self.key)
        self.receipt = self.reserve('DNDRglGearAck3745_' + self.key)
        self.actor = self.actors.spawn_actor_from_class(self.runner, u.Vector(), transient=True)
        assert self.actor and self.actor.has_authority()
        assert u.GameplayStatics.get_player_controller(self.actor, 0) == self.context.pc
        self.call('ReadRoundPlan3744')
        self.call('RglReadDeck3745')
        for field in ('PlanReady', 'RglActive3745'):
            assert self.get(field), field
        assert self.get('PlanMatch') == self.key
        assert self.get('PlanGeneration') == str(self.identity['generation'])
        assert self.get('PlanDigest') == self.identity['planDigest']
        stage = example['deck']['stages'][0]
        # The manager has not bound this character yet. It may NOT send.
        self.call('RglRequestGear3745', 1, stage['nonce'], 1, stage['rewards'][0]['id'])
        assert not self.request.exists() and self.get('RglGearRequestId3745') == 0
        self.context.assign(self.actor, 'RoundPawn3744', self.context.pawn)
        self.context.assign(self.actor, 'RoundController3744', self.context.pc)
        for invalid_stage, invalid_option in ((0, 1), (15, 1), (1, 0), (1, OPTIONS_PER_STAGE + 1)):
            self.call('RglRequestGear3745', invalid_stage, stage['nonce'], invalid_option, stage['rewards'][0]['id'])
            assert not self.request.exists() and self.get('RglGearRequestId3745') == 0

    def get(self, key):
        return self.actor.get_editor_property(key)

    def set(self, key, value):
        set_property(self.actor, 'RglGear' + key + '3745', value)

    def call(self, method, *args):
        return self.actor.call_method(method, args)

    def close_actor(self):
        if getattr(self, 'actor', None):
            self.call('RglStopGear3745')
            assert self.actors.destroy_actor(self.actor)
            self.actor = None

    def close(self):
        try:
            self.close_actor()
            self.context.close()
        finally:
            for path in self.owned:
                assert path.resolve() == path and path.parent == self.slots and not path.is_symlink()
                if path.is_file():
                    path.unlink()

    def request_item(self, stage, option, request_id, item):
        self.call('RglRequestGear3745', stage['index'], stage['nonce'], option, item)
        assert self.get('RglGearRequestId3745') == request_id, (stage['index'], option, request_id)
        assert self.get('RglGearStatus3745') == 1 and self.request.is_file()
        record = self.get('RglGearRequestRecord3745')
        fields = list(record.get_editor_property('Events'))
        assert fields == ['DND3745.RglGear.Request.1', self.key, str(self.identity['generation']),
                          self.identity['planDigest'], str(stage['index']), stage['nonce'],
                          str(option), item, str(request_id)], fields
        data = self.request.read_bytes()
        assert data[:4] == b'GVAS'
        self.call('RglRequestGear3745', stage['index'], stage['nonce'], option, item)
        assert self.get('RglGearRequestId3745') == request_id and self.request.read_bytes() == data
        return base64.b64encode(data).decode('ascii')

    def read(self, status, full_poll=True):
        self.call('RglPollGear3745' if full_poll else 'RglReadGearReceipt3745')
        actual = self.get('RglGearStatus3745')
        assert actual == status, (self.get('RglGearStage3745'), self.get('RglGearOption3745'), status, actual)

    def receive(self, row, request_id):
        self.receipt.write_bytes(binary(row['granted']))
        # A valid previous response must not satisfy a different serial.
        self.set('RequestId', request_id + 1)
        self.read(1)
        self.set('RequestId', request_id)
        self.set('Generation', str(self.identity['generation'] + 1))
        self.read(1, full_poll=False)
        self.set('Generation', str(self.identity['generation']))
        self.context.assign(self.actor, 'RoundPawn3744', None)
        before = self.request.stat().st_mtime_ns
        self.read(1, full_poll=False)
        self.read(4)
        assert self.request.stat().st_mtime_ns == before
        self.context.assign(self.actor, 'RoundPawn3744', self.context.pawn)
        self.receipt.write_bytes(binary(row['blocked']))
        self.set('Status', 1)
        self.read(4)
        assert self.get('RglGearRequestRecord3745')
        self.receipt.write_bytes(binary(row['retry']))
        self.read(3)
        assert not self.get('RglGearRequestRecord3745')
        self.receipt.write_bytes(binary(row['granted']))
        self.read(3)
        self.set('Status', 4)
        self.set('Deadline', -1.0)
        self.set('NextProbe', -1.0)
        before = self.request.stat().st_mtime_ns
        self.read(2)
        assert self.get('RglGearNextProbe3745') == -1.0
        assert self.request.stat().st_mtime_ns == before
        assert not self.get('RglGearReceipt3745')
        self.call('RglRequestGear3745', row['stage'], self.get('RglGearNonce3745'),
                  OPTIONS_PER_STAGE if row['option'] != OPTIONS_PER_STAGE else 1, row['itemId'])
        assert self.get('RglGearRequestId3745') == request_id
        self.receipt.write_bytes(binary(row['retry']))
        self.read(2)
        self.call('RglStopGear3745')
        self.read(0)

    def exercise(self, example, incoming=None):
        self.start(example)
        report = {'identity': self.identity, 'rows': []}
        if incoming is not None:
            assert self.identity == incoming['identity'] and len(incoming['rows']) == OFFERS_PER_GENERATION
        else:
            report['deck'] = example['rgl']
        for stage in example['deck']['stages'][:REWARDED_STAGES]:
            assert len(stage['rewards']) == 3 and len(stage['rerolls']) == 15
            for slot, card in enumerate(stage['rewards'] + stage['rerolls'], 1):
                serial = (stage['index'] - 1) * OPTIONS_PER_STAGE + slot
                packet = self.request_item(stage, slot, serial, card['id'])
                row = {'stage': stage['index'], 'option': slot, 'requestId': serial, 'itemId': card['id']}
                if incoming is None:
                    row['packet'] = packet
                    self.call('RglStopGear3745')
                else:
                    actual = incoming['rows'][serial-1]
                    assert all(actual[key] == data for key, data in row.items()), (serial, row)
                    self.receive(actual, serial)
                    row.update({'granted': 2, 'retry': 3, 'blocked': 4})
                report['rows'].append(row)
        assert len(report['rows']) == OFFERS_PER_GENERATION
        self.close_actor()
        return report


def main(receive=False):
    name = 'rgl-gear-readback.json' if receive else 'rgl-gear-outgoing.json'
    examples = load('rgl-fixtures.json')
    assert len(examples) == 2
    report = {'version': 1, 'generations': []}
    incoming = [None, None]
    if receive:
        payload = load('rgl-gear-incoming.json')
        incoming = payload['generations']
        assert payload['version'] == 1 and len(incoming) == len(examples)
    session = TestSession()
    report['isolated_context'] = session.context_info
    try:
        for example, result in zip(examples, incoming):
            report['generations'].append(session.exercise(example, result))
    except BaseException:
        write(name, {'version': 1, 'error': traceback.format_exc()})
        raise
    finally:
        session.close()
    write(name, report)
    packets = len(examples) * OFFERS_PER_GENERATION
    u.log('RGL gear editor ' + (f'verified {packets * 3} results' if receive else f'produced {packets} requests'))
