"""QA only. Author empty UWorld fixtures with one optional flat block of collision."""
from pathlib import Path
import json
import sys
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from local_context import QA
sys.path.insert(0, str(HERE.parents[1]))
from ue_combat.combat_graph import BOSS_ROOMS, RGL_CRYPT_BOSS_PATH, CRYPT_BOSSES

WORK = QA / 'Saved/Package3744'
BATH = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/DCLayout_91_Ruins_Bath_{}_2_2_0'
FLAT = '/Game/RglQA/Flat_{}'
PROXIES = '/Game/DungeonCrawler/Characters/Monster/RglQA/'
NORMAL = 'BP_TestPawn_Common'
SUMMON = 'BP_TestPawn_Summoned_Test'
MARKERS = '/Game/RglQA/Markers/'
ENCOUNTERS = tuple(BOSS_ROOMS) + (RGL_CRYPT_BOSS_PATH,)


def check_project():
    saved = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())).resolve()
    content = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
    assert saved == QA / 'User' / 'Saved' and content == QA / 'Content', (saved, content)
    assert (QA / '.standalone-fixture').read_text(encoding='utf8').startswith('isolated UE commandlet fixture')
    return content


def ensure_class(asset, parent):
    check_project()
    assert asset.startswith((PROXIES, MARKERS)) or asset == '/Game/RglQA/BP_QAStart'
    editor = u.EditorAssetLibrary
    lib = u.BlueprintEditorLibrary
    if not editor.does_asset_exist(asset):
        obj = lib.create_blueprint_asset_with_parent(asset, parent)
        assert obj and lib.compile_blueprint(obj)
        assert editor.save_loaded_asset(obj, only_if_is_dirty=False)
    klass = editor.load_blueprint_class(asset)
    assert klass
    return klass


def spawn_markers():
    # Exactly three inert children. No game blueprint or spawn behavior.
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    group_type = ensure_class(MARKERS + 'BP_GameSpawnerGroup', u.Actor)
    marker_type = ensure_class(MARKERS + 'BP_GameSpawner', u.Actor)
    group = actors.spawn_actor_from_class(group_type, u.Vector(0, 0, 15))
    assert group.call_method('K2_GetRootComponent', ())
    if group.get_name() != 'BP_GameSpawnerGroup_C_0':
        assert group.rename('BP_GameSpawnerGroup_C_0')
    keep = u.AttachmentRule.KEEP_WORLD
    for i in range(3):
        obj = actors.spawn_actor_from_class(marker_type, u.Vector(i * 130, 0, 30))
        name = 'BP_GameSpawner_C_' + str(i)
        if obj.get_name() != name:
            assert obj.rename(name)
        assert obj.get_name() == name
        obj.attach_to_actor(group, '', keep, keep, keep, False)
        assert obj.get_attach_parent_actor() == group


def save(package, floor_z=None, markers=()):
    base = check_project()
    assert package.startswith('/Game/') and '..' not in package
    file = (base / (package[6:] + '.umap')).resolve()
    assert file.is_relative_to(base) and not file.with_suffix('.uasset').exists()
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    assert world.get_path_name().startswith(('/Temp/', '/Engine/Transient'))
    if package == RGL_CRYPT_BOSS_PATH:
        spawn_markers()
    for item in markers:
        actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        klass = ensure_class('/Game/RglQA/BP_QAStart', u.Actor)
        start = actors.spawn_actor_from_class(klass, u.Vector(*item['location']))
        assert start.call_method('K2_GetRootComponent', ())
        name = item['objectName']
        if start.get_name() != name:
            assert start.rename(name)
        assert start.get_name() == name and start.get_class() == klass
        start.set_actor_rotation(u.Rotator(yaw=item['yaw']), False)
    if floor_z is not None:
        actors = u.get_editor_subsystem(u.EditorActorSubsystem)
        actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, floor_z - 10))
        surface = actor.get_editor_property('static_mesh_component')
        mesh = u.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube')
        assert mesh and surface.set_static_mesh(mesh)
        actor.set_actor_scale3d(u.Vector(31.2, 31.2, .2))
        surface.set_collision_profile_name('BlockAll', False)
        actor.set_actor_label('QA_Surface')
        center, extent = actor.get_actor_bounds(True, False)
        assert abs(center.z + extent.z - floor_z) < .1 and extent.x > 1530, (center, extent)
    assert u.EditorLoadingAndSavingUtils.save_map(world, package), package
    assert file.stat().st_size > 0
    return dict(package=package, z=floor_z, bytes=file.stat().st_size)


def prepare():
    # The stage-five arrival gate requires a live mesh before it releases
    # the loading curtain. Install the same isolated stand-in as the gate test
    # so a clean journey never depends on the order of the other tests.
    from architecture import fixture, gates
    fixture(check_project(), gates.STONE_MESH, '/Engine/EngineMeshes/SkeletalCube', u.SkeletalMesh)
    names = [NORMAL, SUMMON]
    bosses = [nameset[0] for nameset in BOSS_ROOMS.values()] + list(CRYPT_BOSSES)
    for grade in ('Common','Elite','Nightmare'):
        names.extend('BP_' + boss + '_' + grade for boss in bosses)
    for name in names:
        ensure_class(PROXIES + name, u.Character)
    rows = [save(template.format(layer), 0 if layer == 'A' else None)
            for template in (BATH, FLAT) for layer in 'ADS']
    for package in ENCOUNTERS:
        rows.append(save(package))
    (WORK / 'qa-maps.json').write_text(json.dumps(rows, indent=2), encoding='utf8')
    u.log('QA saved collision and empty streaming fixtures ' + str(len(rows)))


if __name__ == '__main__':
    prepare()
