"""Neutral UE worlds only: a named start can vanish while the room becomes visible."""
import json
import sys
import traceback
from pathlib import Path

import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from transfer import RoomTest, WORK, point
from fixture_manager import variant, INFO
from fixture_catalog import REPORT as CATALOG


OUTPUT = WORK / 'qa-start-snapshots.json'


def near(p, expected):
    return all(abs(a - b) < .2 for a, b in zip(point(p), expected))


class Starts(RoomTest):
    def run(self):
        _, info = variant()
        assert json.loads(INFO.read_text(encoding='utf8')) == info
        self.manager_path = info['asset']
        self.report['substitutions'] = info
        self.setup()
        self.retired = set()
        rooms = [r for r in json.loads(CATALOG.read_text(encoding='utf8')) if
                 len(r['markers']) == 1 and r['markers'][0]['synthetic']]
        assert len(rooms) == 9
        stages = self.fixture['deck']['stages']
        self.report['checks'] = []
        for mode in ('world', 'local', 'live'):
            for room in rooms:
                index = len(self.report['checks'])
                stage = dict(stages[index % len(stages)], nonce=f'{index + 1:032x}', kind='normal')
                marker, = room['markers']
                layer = marker['layer']
                name = marker['objectName']
                row = dict(room=room['id'], layer=layer, mode=mode, marker=name)
                self.report['checks'].append(row)
                token = stage['nonce']
                origin = u.Vector(float(stage['originX']), float(stage['originY']), 0)
                self.call('RglRequestRoom', token, self.pawn, self.pc, self.ps,
                          self.hold, self.hold_pos, self.hold_rot, origin, u.Rotator(),
                          *(room['layers'][k] for k in 'ADS'), '',
                          *([name] if k == layer else [] for k in 'ADS'), False, u.Vector(), u.Rotator(), False)
                drained = self.tick('drain', 3)
                if index == 0:
                    self.flush()
                    self.assert_gone([s['name'] for s in drained['initial']])
                self.tick('load', 4)
                assert self.room('EarlyName') == name and self.room('EarlyLayer') == layer
                assert self.room('EarlyLevel') is None and not self.room('UsedEarlyStart')
                assert self.room('WaitingA') == (layer == 'A') and self.room('WaitingD')
                for k in ('AD' if layer == 'A' else 'D'):
                    self.scene.system.call_method('SetBoolPropertyByName',
                        (self.room(k), 'bShouldBeVisibleInEditor', False))
                self.flush()
                stream = self.room(layer)
                level = stream.get_loaded_level()
                assert not stream.is_level_visible() and level
                actor = u.find_object(None, level.get_path_name() + '.' + name)
                assert actor and actor.get_level() == level
                if mode == 'local':
                    # Simulate pre-AddToWorld offsets in this editor-only lab.
                    actor.set_actor_location(u.Vector(*marker['location']), False, True)
                row['raw'] = point(actor.get_actor_location())
                self.tick('capture-marker', 4)
                row.update(space=self.room('EarlySpace'), held=bool(self.room('EarlyActor')),
                           token=self.room('EarlyToken'), original=point(self.room('EarlyLocation')-origin))
                assert not row['held'] and row['token'] == token and self.room('EarlyLevel') == level, row
                assert row['space'] == ('local' if mode == 'local' else 'world')
                assert near(self.room('EarlyLocation')-origin, marker['location']), row
                if layer == 'A':
                    assert not self.room('WaitingA') and self.room('WaitingD')
                    u.EditorLevelUtils.set_level_visibility(level, True, False)
                    self.flush()
                    self.tick('admit-d', 4)
                assert not self.room('WaitingD')
                u.EditorLevelUtils.set_level_visibility(self.room('D').get_loaded_level(), True, False)
                self.flush()
                if mode == 'live':
                    expected = [-280, 320, 91]
                    actor.set_actor_location(origin + u.Vector(*expected), False, True)
                    self.tick('live-priority', 5)
                    assert self.room('SawLiveStart') and not self.room('UsedEarlyStart')
                else:
                    expected = marker['location']
                    assert self.scene.actors.destroy_actor(actor)
                    self.tick('grace', 4)
                    assert not self.room('SawLiveStart')
                    assert not self.room('UsedEarlyStart')
                    self.call('RglRoomTryKnownStart')
                    assert self.room('State') == 4
                    self.scene.system.call_method('SetDoublePropertyByName',
                        (self.manager, 'RglRoomStartBackupAt', -1.0))
                    self.call('RglRoomTryKnownStart')
                    assert self.room('State') == 5 and self.room('UsedEarlyStart'), self.room('Failure')
                assert not self.room('UsedStartBackup')
                actor_base = self.walk()
                assert actor_base and actor_base.get_level() == self.room('A').get_loaded_level()
                self.tick('ready', 6)
                position = point(self.pawn.get_actor_location()-origin)
                assert all(abs(position[i]-expected[i]) < .2 for i in (0,1)), (expected,position)
                row.update(landed=position, captured=self.room('UsedEarlyStart'), live=self.room('SawLiveStart'))
                self.retire(stage)
                assert not self.room('EarlyLevel') and not self.room('EarlyActor')
        assert len(self.retired) == 84


if __name__ == '__main__':
    result = dict(client=False, editor_only=True, success=False,
                  geometry='neutral flat floors, synthetic starts, pre-registration poses only')
    test = Starts(result)
    try:
        test.run()
        result['success'] = True
    except Exception:
        result['error'] = traceback.format_exc()
        raise
    finally:
        try:
            test.close()
        finally:
            result.pop('timeline', None)
            OUTPUT.write_text(json.dumps(result, indent=2), encoding='utf8')
