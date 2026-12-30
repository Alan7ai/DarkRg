"""Create the streamed empty level containing just the sleep manager instance."""
import json
from pathlib import Path

import unreal


folder = '/Game/DNDLocal/Performance'
level_path = folder + '/L_IdleSleep3716'
manager_path = folder + '/BP_DNDIdleSleep'
blueprint_class = unreal.EditorAssetLibrary.load_blueprint_class(manager_path)
if not blueprint_class:
    raise RuntimeError(f'Missing compiled Blueprint {manager_path}')

level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if unreal.EditorAssetLibrary.does_asset_exist(level_path):
    if not level_editor.load_level(level_path):
        raise RuntimeError('Could not load the manager level')
else:
    if not level_editor.new_level(level_path, False):
        raise RuntimeError('Could not create an empty non-partitioned level')

instances = [a for a in actors.get_all_level_actors() if a.get_class() == blueprint_class]
if not instances:
    instance = actors.spawn_actor_from_class(blueprint_class, unreal.Vector(0, 0, 0))
    if not instance:
        raise RuntimeError('Could not place the sleep manager')
elif len(instances) != 1:
    raise RuntimeError(f'Found {len(instances)} manager instances')
if not level_editor.save_current_level():
    raise RuntimeError('Could not save manager level')
if not level_editor.load_level(level_path):
    raise RuntimeError('Could not reopen manager level')
instances = [a for a in actors.get_all_level_actors() if a.get_class() == blueprint_class]
if len(instances) != 1:
    raise RuntimeError('Saved level must contain exactly one manager')

report = dict(level=level_path, manager=blueprint_class.get_path_name(), instance=instances[0].get_name())
out = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()))
(out / 'placed-manager.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
