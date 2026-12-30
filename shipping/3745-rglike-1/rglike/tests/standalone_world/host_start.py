"""Invoke the compiled host's start event in a disposable editor world only."""
from pathlib import Path
import base64
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from transfer import QA, WORK, BATH, ROOT, RoomTest, describe
from make_maps import check_project

HOST = '/Game/DNDLocal/Performance/BP_DNDIdleSleep'
LEGACY = ('BP_DNDTransit3723', 'BP_DNDStairs3723', 'BP_DNDPortals3723', 'BP_DNDFloorCounts3723')
OUT = WORK / 'qa-host-start.json'


class Host(RoomTest):
    def spawn(self, path):
        kind = u.EditorAssetLibrary.load_blueprint_class(path)
        assert kind, path
        actor = self.scene.actors.spawn_actor_from_class(kind, u.Vector(), transient=True)
        assert actor and actor.has_authority()
        self.scene.spawned.append(actor)
        return actor

    def test(self, mode):
        check_project()
        assert self.scene.setup(self.report.setdefault('neutral', {}))
        self.pc, self.pawn = self.scene.pc, self.scene.pawn
        self.host = self.spawn(HOST)
        assert self.host.get_level() == self.pc.get_level()
        match = self.fixture['identity']['matchKey']
        slots = QA / 'User' / 'Saved' / 'SaveGames'
        slots.mkdir(exist_ok=True)
        def slot(name):
            file = slots / (name + '.sav')
            assert not file.exists() and file.resolve() == file
            return file
        self.managed = [slot('DNDRglHostFault3745'), slot('DNDRglHistory3745_' + match)]
        plan_key = mode if mode in ('wrongRound', 'wrongGeneration', 'wrongMap', 'truncated') else 'rgl'
        for file, key in (('DNDRoundPlan3744', 'ordinary' if mode == 'ordinary' else 'main'),
                          ('DNDRglPlan3745', plan_key)):
            if mode == 'missing' and key == 'rgl' or mode == 'no-gate' and key == 'main':
                continue
            location = slot(file)
            data = base64.b64decode(self.fixture[key], validate=True)
            if mode == 'wrongVersion' and key == 'rgl':
                # Retain the current save length and identity and vary only the magic.
                current = b'DNDRGL3745.3\0'
                assert data.count(current) == 1
                data = data.replace(current, b'DNDRGL3745.2\0', 1)
            self.files.append((location,data))
            location.write_bytes(data)
        initial = []
        if mode == 'streamed':
            for layer in 'ADS':
                stream = u.EditorLevelUtils.add_level_to_world(self.world, BATH.format(layer), u.LevelStreamingDynamic)
                assert stream and stream.is_level_visible()
                stream.call_method('SetShouldBeLoaded',(True,))
                initial.append(stream)
        self.host.call_method('ReceiveBeginPlay', ())
        actors = u.GameplayStatics.get_all_actors_of_class(self.world, u.Actor)
        selected = [actor for actor in actors if actor.get_class().get_name() == ROOT.rsplit('/',1)[1] + '_C']
        ordinary = [actor for actor in actors if actor.get_class().get_name().removesuffix('_C') in LEGACY]
        self.scene.spawned.extend([*selected,*ordinary])
        fault, history = self.managed
        self.report.update(ordinary=[actor.get_class().get_name() for actor in ordinary], rgl=len(selected),
                           fault=fault.exists(), host=describe(self.host.get_level()))
        if mode in ('ordinary','no-gate'):
            assert not selected and not fault.exists() and not history.exists()
            assert sorted(self.report['ordinary']) == sorted(n+'_C' for n in LEGACY)
            return
        assert not ordinary and not self.host.call_method('IsActorTickEnabled', ())
        if mode not in ('valid','streamed'):
            assert not selected and fault.exists() and not history.exists(),self.report
            saved = u.GameplayStatics.load_game_from_slot(fault.stem,0)
            assert list(saved.get_editor_property('Events'))[1] == match
            return
        assert not fault.exists()
        self.manager, = selected
        self.report.update(level=describe(self.manager.get_level()), owner=describe(self.manager.get_owner()),
                           persistent=self.manager.get_level() == self.host.get_level(),
                           initial=[describe(s.get_loaded_level()) for s in initial])
        # In this editor world spawning doesn't dispatch the event.
        assert not self.get('RglActive3745')
        self.call('ReceiveBeginPlay')
        self.report.update(bound=self.get('PlanReady'), active=self.get('RglActive3745'),
                           phase=self.get('RglPhase3745'), history=list(self.get('RglHistory3745')))
        assert self.get('PlanReady') and self.get('RglActive3745') and self.get('PlanMatch') == match
        assert self.get('RglPhase3745') == 1 and history.exists()
        assert self.report['history'][0].startswith('1|1|boot|')
        self.call('RglDispatch3745')
        assert not self.get('RglView3745') and not self.get('HealthTask3744')
        assert self.report['persistent'], (self.report['level'],self.report['host'])
        assert self.manager.get_owner() == self.host
        for stream in initial:
            self.call('RglRoomRetireStream', stream)
        if initial:
            ids = [str(s.call_method('GetWorldAssetPackageFName', ())) for s in initial]
            self.flush()
            assert not any(u.GameplayStatics.get_streaming_level(self.world, name) for name in ids)
            actors = u.GameplayStatics.get_all_actors_of_class(self.world, u.Actor)
            assert self.manager in actors and self.host in actors
            assert self.manager.get_level() == self.pc.get_level()
            self.call('RglDispatch3745')
            assert self.get('RglActive3745') and self.get('PlanMatch') == match
            self.report['retained_after_removal'] = len(ids)
        self.call('RglStop3745')
        assert not self.get('RglActive3745')

    def close(self):
        try:
            super().close()
        finally:
            for path in getattr(self, 'managed', []):
                if path.exists():
                    assert path.resolve() == path and path.parent == QA/'User'/'Saved'/'SaveGames'
                    assert path.read_bytes().startswith(b'GVAS')
                    path.unlink()


def main():
    result = dict(success=False,client=False,editor_only=True,cases=[])
    for mode in ('ordinary', 'no-gate', 'missing', 'wrongVersion', 'truncated',
                 'wrongRound', 'wrongGeneration', 'wrongMap', 'valid', 'streamed'):
        row = dict(mode=mode,success=False)
        result['cases'].append(row)
        host = Host(row)
        try:
            host.test(mode)
            row['success'] = True
        except Exception:
            row['error'] = traceback.format_exc()
            raise
        finally:
            try:
                host.close()
            finally:
                OUT.write_text(json.dumps(result, indent=2), encoding='utf8')
    result['success'] = True
    OUT.write_text(json.dumps(result, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
