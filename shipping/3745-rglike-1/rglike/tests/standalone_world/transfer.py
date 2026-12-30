"""Use the compiled room service in a neutral editor world. No PIE and no game."""
from pathlib import Path
import base64
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from local_context import QA, NeutralWorld, describe
from make_maps import BATH, FLAT, WORK, check_project

ROOT = '/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745'
REPORT = WORK / 'qa-transfer.json'


def point(p):
    return tuple(round(v, 3) for v in (p.x, p.y, p.z))


def stream_info(stream):
    if not u.SystemLibrary.is_valid(stream):
        return None
    return dict(name=str(stream.call_method('GetWorldAssetPackageFName', ())),
                registered=u.GameplayStatics.get_streaming_level(stream, stream.call_method('GetWorldAssetPackageFName', ())) == stream,
                requested=stream.call_method('ShouldBeLoaded', ()), visible=stream.is_level_visible(),
                removing=stream.call_method('GetIsRequestingUnloadAndRemoval', ()),
                loaded=stream.is_level_loaded(), level=describe(stream.get_loaded_level()))


class RoomTest:
    manager_path = ROOT

    def __init__(self, report):
        check_project()
        self.report = report
        self.files = []
        self.manager = None
        self.scene = NeutralWorld(QA)
        self.world = self.scene.world
        self.fixture = json.loads((WORK / 'rgl-fixtures.json').read_text(encoding='utf8'))[0]

    def call(self, name, *args):
        return self.manager.call_method(name, args)

    def get(self, name):
        return self.manager.get_editor_property(name)

    def room(self, name):
        return self.get('RglRoom' + name)

    def base(self):
        return u.Pawn.get_movement_base_actor(self.pawn)

    def walk(self, pose=None):
        self.move.set_movement_mode(u.MovementMode.MOVE_FALLING)
        if pose is not None:
            self.pawn.set_actor_location(pose, False, True)
        self.move.set_movement_mode(u.MovementMode.MOVE_WALKING)
        return self.base()

    def snapshot(self, label):
        row = dict(name=label, state=self.room('State'), token=self.room('Token'), error=self.room('Failure'),
                   pose=point(self.pawn.get_actor_location()), base=describe(self.base()),
                   ignored=self.pc.call_method('IsMoveInputIgnored', ()), locked=self.room('MoveLocked'),
                   on_hold=self.get('RglOnHold3745'), ready=self.room('Ready'), waiting=self.room('WaitingD'),
                   current=[stream_info(self.room(layer)) for layer in 'ADS'],
                   initial=[stream_info(self.room('Initial' + layer)) for layer in 'ADS'])
        self.report.setdefault('timeline', []).append(row)
        assert row['ignored'] == row['locked'], (label, row['state'], row['ignored'], row['locked'])
        return row

    def setup(self):
        neutral = self.report['neutral'] = {}
        assert self.scene.setup(neutral), neutral
        self.pc, self.pawn, self.ps = self.scene.pc, self.scene.pawn, self.scene.ps
        self.move = self.pawn.get_editor_property('character_movement')
        caps = self.pawn.get_editor_property('capsule_component')
        self.height = caps.get_scaled_capsule_half_height()
        self.move.set_editor_property('run_physics_with_no_controller', True)
        self.move.set_updated_component(caps)
        slots = QA / 'User' / 'Saved' / 'SaveGames'
        slots.mkdir(exist_ok=True)
        for name, key in [('DNDRoundPlan3744', 'main'), ('DNDRglPlan3745', 'rgl')]:
            path = slots / (name + '.sav')
            data = base64.b64decode(self.fixture[key], validate=True)
            assert data.startswith(b'GVAS') and not path.exists() and path.resolve() == path, path
            self.files.append((path, data))
            path.write_bytes(data)
        klass = u.EditorAssetLibrary.load_blueprint_class(self.manager_path)
        self.manager = self.scene.actors.spawn_actor_from_class(klass, u.Vector(), transient=True)
        assert self.manager and self.manager.has_authority()
        self.scene.spawned.append(self.manager)
        self.call('ReadRoundPlan3744')
        self.call('RglReadDeck3745')
        assert self.get('PlanReady') and self.get('RglActive3745')
        assert self.get('PlanMatch') == self.fixture['identity']['matchKey']
        self.scene.assign(self.manager, 'RoundPawn3744', self.pawn)
        self.scene.assign(self.manager, 'RoundController3744', self.pc)
        self.initial = []
        for layer in 'ADS':
            package = BATH.format(layer)
            stream = u.EditorLevelUtils.add_level_to_world(self.world, package, u.LevelStreamingDynamic)
            assert stream and stream.is_level_loaded() and stream.is_level_visible(), package
            stream.call_method('SetShouldBeLoaded', (True,))
            self.initial.append(stream)
        base = self.walk(u.Vector(0, 0, self.height + 3))
        self.snapshot('before-capture')
        assert base and base.get_level() == self.initial[0].get_loaded_level(), describe(base)
        self.call('RglCaptureInitialRoom', self.pawn)
        self.report['capture'] = dict(root=self.room('CaptureRoot'), primary=self.room('CapturePrimary'),
                                      adopted=self.room('AdoptedInitial'), observation=self.room('CaptureObservation'))
        assert self.room('AdoptedInitial') and self.room('CapturePrimary'), self.report['capture']
        assert all(self.room('Initial'+s) == r for s, r in zip('ADS', self.initial))
        self.call('RglPrepareHold3745', self.pawn)
        self.hold = self.get('RglHoldFloor3745')
        self.hold_pos, self.hold_rot = self.get('RglHoldLocation3745'), self.get('RglHoldRotation3745')
        assert self.hold
        self.report['binding'] = {
            'hold': describe(self.hold), 'pc': describe(self.pc), 'pawn': describe(self.pawn),
            'floor_level': describe(self.hold.get_level()), 'manager_level': describe(self.manager.get_level()),
            'player_state': self.ps == self.pawn.get_editor_property('player_state'),
            'local': self.pc.call_method('IsLocalController', ()),
            'plan': [str(self.get('Plan'+s)) for s in ('Match','Generation','Digest')],
            'initial': [str(self.room('Initial'+s)) for s in ('Match','Generation','Digest')],
        }
        assert self.hold.get_owner() == self.pc and self.hold.get_level() == self.pc.get_level()
        assert all(self.hold.get_level() != s.get_loaded_level() for s in self.initial)
        self.call('RglEnterHold3745', self.pawn, self.pc)
        self.snapshot('hold-teleport')
        assert self.walk() == self.hold
        self.call('RglEnterHold3745', self.pawn, self.pc)
        self.snapshot('hold-confirmed')
        assert self.get('RglOnHold3745')

    def request(self, stage, *, test_rejection=False, local_pose=None, paths=None):
        token = stage['nonce']
        origin = u.Vector(float(stage['originX']), float(stage['originY']), 0)
        self.call('RglRequestRoom', token, self.pawn, self.pc, self.ps, self.hold, self.hold_pos, self.hold_rot,
                  origin, u.Rotator(), *(paths or (FLAT.format(s) for s in 'ADS')), '', [], [], [],
                  True, local_pose or u.Vector(200, -180, 0), u.Rotator(), stage['kind'] == 'boss')
        if test_rejection:
            assert self.room('State') == 0 and not self.room('MoveLocked')
            return
        row = self.snapshot('requested')
        assert row['token'] == token and row['state'] == 1 and row['locked'] and row['ignored'], self.report['binding']
        return origin

    def flush(self):
        u.GameplayStatics.flush_level_streaming(self.world)

    def tick(self, label, state):
        self.call('RglTickRoom')
        row = self.snapshot(label)
        assert row['state'] == state, (label, row['state'], row['error'])
        assert row['locked'] == (state not in (0, 6, 7)), (label, row['locked'])
        return row

    def assert_gone(self, aliases):
        for name in aliases:
            assert name not in self.retired, name
            assert not u.GameplayStatics.get_streaming_level(self.world, name), name
            self.retired.add(name)

    def load(self, stage, paths=None, hidden_d=False, *, initial=False):
        # A single-room probe also starts in a fresh world containing the
        # three initial streams, even when testing a later campaign stage.
        first = initial or stage['index'] == 1
        origin = self.request(stage, paths=paths)
        row = self.tick('retire-old', 3)
        if first:
            assert all(s['removing'] for s in row['initial'])
            # Refuse to load a replacement while the initial room still exists.
            waiting = self.tick('wait-initial', 3)
            assert not any(waiting['current'])
            self.flush()
            self.assert_gone([s['name'] for s in row['initial']])
        row = self.tick('loading', 4)
        assert row['waiting'] and self.get('RglCombatToken') == stage['nonce']
        assert not any(row['initial']) and all(s['registered'] and s['requested'] for s in row['current'])
        assert not any(s['name'] in self.retired for s in row['current'])
        assert all(not s['loaded'] for s in row['current'])
        self.tick('wait-load', 4)
        if hidden_d:
            # The editor has a separate visibility flag and no world tick.
            self.scene.system.call_method('SetBoolPropertyByName',
                                          (self.room('D'), 'bShouldBeVisibleInEditor', False))
        self.flush()
        row = self.snapshot('loaded')
        assert all(s['loaded'] and s['registered'] for s in row['current'])
        if hidden_d:
            assert not self.room('D').is_level_visible()
            self.tick('admit-D', 4)
            assert not self.room('WaitingD'), (self.get('RglCombatCryptGround'), self.get('RglCombatCryptFailed'))
            u.EditorLevelUtils.set_level_visibility(self.room('D').get_loaded_level(), True, False)
            self.flush()
            assert self.room('D').is_level_visible()
        row = self.tick('landing', 5)
        assert not row['waiting'] and not row['ready']
        assert self.get('RglSafetyReady')
        assert abs(row['pose'][0]-origin.x-200)<.1 and abs(row['pose'][1]-origin.y+180)<.1
        base = self.walk()
        assert base and base.get_level() == self.room('A').get_loaded_level(), describe(base)
        row = self.tick('ready', 6)
        assert row['ready'] and not row['ignored']
        self.call('RglInspectReadyRoom')
        assert self.room('StillLive')
        # Stale closure must not seize movement or unload the current room.
        self.call('RglCloseRoom', 'invalid-' + stage['nonce'])
        assert self.room('State') == 6 and not self.room('MoveLocked')
        assert self.get('RglCombatToken') == self.room('Token') == stage['nonce']
        self.call('ResetRglNav3745')
        self.call('SampleRglNav3745')
        self.call('SampleRglNav3745')
        assert self.get('RglNavAttempts3745') == 1
        return dict(index=stage['index'], boss=stage['kind']=='boss', placed=row['pose'],
                    base=describe(base), streams=[s['name'] for s in row['current']],
                    navigation=self.get('RglNavResult3745'))

    def retire(self, stage):
        self.call('RglCloseRoom', stage['nonce'])
        row = self.snapshot('closing')
        assert row['state'] == 1 and row['locked'] and not row['ready']
        assert all(s['visible'] and not s['removing'] for s in row['current'])
        self.call('RglCloseRoom', stage['nonce'])
        self.tick('to-hold', 2)
        assert self.walk() == self.hold
        row = self.tick('on-hold', 3)
        assert not self.get('RglSafetyReady')
        assert all(s['removing'] for s in row['current'])
        self.tick('wait-retire', 3)
        self.flush()
        self.assert_gone([s['name'] for s in row['current']])
        row = self.tick('idle', 0)
        assert not any(row['current']) and not row['ignored']
        assert self.base() == self.hold
        self.request(stage, test_rejection=True)

    def run(self):
        self.setup()
        self.retired = set()
        self.report.update(stages=[], test_geometry='flat placeholder A, empty D and S',
                           movement='manual MOVE_Falling to MOVE_Walking, no gameplay tick',
                           final_retirement='test-only teardown after 15th landing')
        for stage in self.fixture['deck']['stages']:
            self.report['stages'].append(self.load(stage))
            self.retire(stage)
        assert len(self.retired) == 48
        assert len(set(tuple(row['placed']) for row in self.report['stages'])) == 15
        self.report['retired'] = len(self.retired)

    def close(self):
        try:
            self.scene.close()
        finally:
            for path, data in self.files:
                assert path.resolve() == path and path.read_bytes() == data
                path.unlink()


def main():
    out = {'client': False, 'editor_only': True, 'success': False}
    runner = RoomTest(out)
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
            REPORT.write_text(json.dumps(out, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
