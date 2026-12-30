"""Check neutral controller and pawn facilities in an unsaved, non-PIE editor world."""
import json
from pathlib import Path
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
Q = Path(__file__).resolve().parents[2]
U = Q.parent / 'research/lower-floor-3744'
QA = Q.parent / 'research/rgl-standalone-qa'
W = U / 'Saved/Package3744'
REPORT = W / 'rgl-editor-context.json'


def describe(obj):
    return obj.get_path_name() if obj else None


class NeutralWorld:
    def __init__(self, project=U):
        assert project in (U, QA) and project.resolve() == project
        saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
        assert saved == project / 'User' / 'Saved', saved
        assert W.resolve() == U.resolve() / 'Saved' / 'Package3744'
        self.world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
        assert describe(self.world).startswith(('/Temp/', '/Engine/Transient'))
        self.actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        self.game = u.get_default_object(u.load_class(None, '/Script/Engine.GameplayStatics'))
        self.system = u.get_default_object(u.load_class(None, '/Script/Engine.KismetSystemLibrary'))
        self.spawned = []
        self.pc = self.pawn = self.ps = self.gs = self.local_player = None

    def assign(self, obj, field, value):
        self.system.call_method('SetObjectPropertyByName', (obj, field, value))

    def spawn(self, cls, z):
        transform = u.Transform(location=u.Vector(0, 0, z))
        scale = u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
        actor = self.game.call_method('BeginDeferredActorSpawnFromClass', (self.world, cls.static_class(),
                    transform, u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, None, scale))
        assert actor, cls
        self.spawned.append(actor)
        result = self.game.call_method('FinishSpawningActor', (actor, transform, scale))
        assert actor == result and actor.has_authority()
        return actor

    def setup(self, out):
        out.update(world=describe(self.world), had_controller=bool(u.GameplayStatics.get_player_controller(self.world, 0)))
        assert not out['had_controller']
        self.pawn = self.spawn(u.Character, 150)
        self.pc = self.spawn(u.PlayerController, 800)
        self.ps = self.spawn(u.PlayerState, 1000)
        out.update(controller=describe(self.pc), pawn=describe(self.pawn), state=describe(self.ps),
                   registered_before=describe(u.GameplayStatics.get_player_controller(self.world, 0)))
        self.assign(self.pc, 'PlayerState', self.ps)
        self.pc.call_method('Possess', (self.pawn,))
        # A non-playing editor world doesn't run actor PostInitializeComponents.
        # Supply a test GameState and Player through the same reflected fields
        # used by the engine's lookup. Never register with a viewport.
        assert not u.GameplayStatics.get_game_state(self.world)
        self.gs = self.spawn(u.GameStateBase, 1600)
        self.assign(self.world, 'GameState', self.gs)
        assert u.GameplayStatics.get_game_state(self.world) == self.gs
        self.ps.set_owner(self.pc)
        out['game_state'] = describe(self.gs)
        array = self.gs.get_editor_property('player_array')
        if self.ps not in array:
            array.append(self.ps)
        out['state_controllers'] = len(array)
        out['pc_from_state'] = describe(u.GameplayStatics.get_player_controller(self.world, 0))
        engine = self.actors.get_outer()
        out['engine'] = describe(engine)
        expected = u.load_class(None, '/Script/Engine.Engine')
        math = u.get_default_object(u.load_class(None, '/Script/Engine.KismetMathLibrary'))
        out['engine_type'] = describe(engine.get_class())
        assert math.call_method('ClassIsChildOf', (engine.get_class(), expected)), out['engine_type']
        self.local_player = u.new_object(u.load_class(None, '/Script/Engine.LocalPlayer'), outer=engine)
        self.assign(self.pc, 'Player', self.local_player)
        out['local_player'] = describe(self.local_player)
        out.update(local=self.pc.call_method('IsLocalController', ()),
                   controlled=self.pc.call_method('K2_GetPawn', ()) == self.pawn,
                   has_state=self.pawn.get_editor_property('player_state') == self.ps,
                   registered=u.GameplayStatics.get_player_controller(self.world, 0) == self.pc,
                   resolved=u.GameplayStatics.get_player_pawn(self.world, 0) == self.pawn)
        return all(out[k] for k in ('local', 'controlled', 'has_state', 'registered', 'resolved'))

    def close(self):
        if self.gs:
            self.assign(self.world, 'GameState', None)
        if self.local_player:
            self.assign(self.pc, 'Player', None)
        if self.pc and self.pc.call_method('K2_GetPawn', ()):
            self.pc.call_method('UnPossess', ())
        # A streamed-world flush can collect destroyed test enemies and
        # detach their Python wrappers. IsValid cannot accept those wrappers.
        live = {id(a): a for a in u.GameplayStatics.get_all_actors_of_class(self.world, u.Actor)}
        assert self.pc is None or live.get(id(self.pc)) is self.pc
        for actor in reversed(self.spawned):
            if live.get(id(actor)) is actor and u.SystemLibrary.is_valid(actor):
                assert self.actors.destroy_actor(actor), describe(actor)
        self.spawned.clear()


def probe():
    report = {'available': False}
    world = NeutralWorld()
    try:
        report['available'] = world.setup(report)
    except Exception:
        report['probe_error'] = traceback.format_exc()
    finally:
        try:
            world.close()
            report['cleanup'] = True
        except Exception:
            report['cleanup_error'] = traceback.format_exc()
        REPORT.write_text(json.dumps(report, indent=2), encoding='utf8')
    assert not report.get('cleanup_error'), report['cleanup_error']
    assert report['available'], report


if __name__ == '__main__':
    probe()
