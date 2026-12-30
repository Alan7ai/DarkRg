"""A transient editor world with a neutral pawn and the Lab synthetic skills."""
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
branch = Path(__file__).resolve().parents[2]
work = Path(os.environ['LAB_DUEL_PROJECT']).resolve()
assert work.parents[1].name.startswith('ww-') and work.parents[2] == branch / 'qa'
assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() == work
assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve() == work / 'User/Saved'
assert not u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
name = os.environ['QA_MANAGER']
assert name in ('BP_DNDTransit3723', 'BP_DNDRglRun3745')
sys.path[:0] = [str(work.parent), str(branch / 'rglike/tests/standalone_world')]
from local_context import NeutralWorld
from whirlwind_scene import check_finish


class Scene(NeutralWorld):
    def __init__(self):
        self.world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
        assert self.world.get_path_name().startswith(('/Temp/', '/Engine/Transient'))
        self.actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        self.game = u.get_default_object(u.load_class(None, '/Script/Engine.GameplayStatics'))
        self.system = u.get_default_object(u.load_class(None, '/Script/Engine.KismetSystemLibrary'))
        self.spawned = []
        self.pc = self.pawn = self.ps = self.gs = self.local_player = None


asset = work / 'Content/DNDLocal/LowerFloor' / (name + '.uasset')
report = dict(manager=name, manager_sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),
              game_client=False, passed=False, engine=u.SystemLibrary.get_engine_version())
scene = Scene()
try:
    assert scene.setup(report)
    cls = u.EditorAssetLibrary.load_blueprint_class('/Game/DNDLocal/LowerFloor/' + name)
    manager = scene.actors.spawn_actor_from_class(cls, u.Vector(0, 0, 1500), transient=True)
    scene.spawned.append(manager)
    scene.assign(manager, 'RoundPawn3744', scene.pawn)
    scene.assign(manager, 'RoundController3744', scene.pc)
    check_finish(scene, manager, report)
except BaseException:
    report['error'] = traceback.format_exc()
    raise
finally:
    (work / (name + '.json')).write_text(json.dumps(report, indent=2), encoding='utf8')
    scene.close()
