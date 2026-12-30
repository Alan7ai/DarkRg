"""Exercise compiled ground-lantern graphs in isolated, unsaved editor maps."""
from pathlib import Path
import json
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_maps import WORK, check_project
from local_context import QA, NeutralWorld

ROOT = '/Game/DNDLocal/LowerFloor/'
HOLDER = '/Game/DungeonCrawler/Core/Item/BP_LanternHolder'
OUT = WORK / 'qa-lantern.json'
BRANCHES = (('ordinary', 'BP_DNDTransit3723'), ('rgl', 'BP_DNDRglRun3745'))


def neutral_holder(content):
    # Only the lookup path is shared with the game. Never load or save a game asset.
    file = content / (HOLDER[6:] + '.uasset')
    assert file.resolve() == file and not file.exists()
    assert not u.EditorAssetLibrary.does_asset_exist(HOLDER)
    lib = u.BlueprintEditorLibrary
    bp = lib.create_blueprint_asset_with_parent(HOLDER, u.SkeletalMeshActor)
    assert bp and lib.compile_blueprint(bp)
    cls = lib.generated_class(bp)
    assert cls.get_path_name() == HOLDER + '.BP_LanternHolder_C'
    return cls


def spawn(scene, cls):
    loc = u.Vector(0, 0, 2400 + len(scene.spawned)*400)
    actor = scene.actors.spawn_actor_from_class(cls, loc, transient=True)
    assert actor and actor.has_authority()
    scene.spawned.append(actor)
    return actor


def add(actor, cls):
    comp = actor.call_method('AddComponentByClass', (cls.static_class(), False, u.Transform(), False))
    assert comp and comp.get_owner() == actor
    return comp


def specimen(scene, cls, active=True):
    actor = spawn(scene, cls)
    actor.set_actor_hidden_in_game(False)
    mesh = actor.get_component_by_class(u.SkeletalMeshComponent)
    mesh.set_mobility(u.ComponentMobility.MOVABLE)
    mesh.set_skinned_asset_and_update(u.load_asset('/Engine/EngineMeshes/SkeletalCube'), True)
    mesh.set_simulate_physics(False)
    mesh.set_hidden_in_game(False, False)
    mesh.set_visibility(True, False)
    assert mesh.is_visible() and not actor.get_attach_parent_actor()
    # No FX asset, ticking or renderer in this commandlet. Supply the native
    # burning-state input only. The compiled graph must read it via IsActive.
    fx = add(actor, u.ParticleSystemComponent)
    scene.system.call_method('SetBoolPropertyByName', (fx, 'bIsActive', active))
    assert fx.call_method('IsActive', ()) == active
    lights = []
    for intensity in (40., 7.):
        light = add(actor, u.PointLightComponent)
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_intensity(intensity)
        light.set_hidden_in_game(False, False)
        light.set_visibility(True, False)
        assert light.is_visible() and light.get_editor_property('intensity') == intensity
        lights.append(light)
    lights[0].set_hidden_in_game(True, False)
    lights[1].set_visibility(False, False)
    assert not any(light.is_visible() for light in lights)
    return actor, lights


def exercise(scene, cls, label, manager_name, cases):
    manager = spawn(scene, u.EditorAssetLibrary.load_blueprint_class(ROOT + manager_name))
    def put(field, val):
        kind = {str: 'String', int: 'Int', bool: 'Bool'}[type(val)]
        scene.system.call_method('Set'+kind+'PropertyByName', (manager, field, val))
        assert manager.get_editor_property(field) == val, field
    def scan():
        manager.call_method('CheckGroundLanterns3745', ())
    def history():
        return list(manager.get_editor_property('GroundLanternLog3745'))
    def records():
        field = 'SkillTraceRecord3745' if label == 'rgl' else 'IdentityRecord3744'
        record = manager.get_editor_property(field)
        assert record
        return [str(row) for row in record.get_editor_property('Events') if 'GroundLantern3745' in str(row)]
    def count():
        return len(u.GameplayStatics.get_all_actors_of_class(scene.world, cls))

    match = '1'*32 if label == 'ordinary' else '2'*32
    put('PlanMatch', match)
    put('Phase', 0)
    put('EndingRound3744', False)
    put('PlanReady', False)
    if label == 'rgl':
        put('RglActive3745', True)
        # Keep QueueSkillTrace running, but prevent a deferred save to disk.
        put('SkillTraceScheduled3745', True)
    else:
        record_cls = u.EditorAssetLibrary.load_blueprint_class(ROOT+'BP_CryptTransitRecord')
        record = scene.game.call_method('CreateSaveGameObject', (record_cls,))
        assert record
        scene.assign(manager, 'IdentityRecord3744', record)
        put('IdentityMatch3744', match)

    assert count() == 0 and not history()
    holder, lights = specimen(scene, cls)
    scan()
    assert not history() and not any(x.is_visible() for x in lights)
    cases.append('before-ready')
    put('PlanReady', True)
    scan()
    assert manager.get_editor_property('GroundLanternClass3745') == cls
    assert all(x.is_visible() and not x.get_editor_property('hidden_in_game') for x in lights)
    assert [x.get_editor_property('intensity') for x in lights] == [40., 7.]
    assert len(history()) == len(records()) == 2, (history(), records())
    assert set(map(str, history())) == {x.get_path_name() for x in lights}
    assert all('intensity' in row and 'burning' in row for row in records())
    scan()
    assert count() == 1 and len(history()) == len(records()) == 2
    assert len(holder.get_components_by_class(u.PointLightComponent)) == 2
    cases.append('restore-hidden-and-invisible-no-duplicates')

    dark, unlit = specimen(scene, cls, False)
    zero, exhausted = specimen(scene, cls)
    for light in exhausted:
        light.set_intensity(0.)
    scan()
    assert not any(x.is_visible() for x in unlit + exhausted)
    assert all(x.get_editor_property('intensity') == 0 for x in exhausted)
    assert len(history()) == len(records()) == 6
    cases.append('inactive-flame-and-zero-intensity')

    rule = u.AttachmentRule.KEEP_WORLD
    holder.attach_to_component(scene.pawn.get_editor_property('capsule_component'), 'None', rule, rule, rule, False)
    assert holder.get_attach_parent_actor() == scene.pawn
    for light in lights:
        light.set_visibility(False, False)
    scan()
    assert not any(x.is_visible() for x in lights)
    assert scene.actors.destroy_actor(holder) and count() == 2
    scan()
    assert count() == 2 and len(history()) == 6
    cases.append('reattach-and-destroy')

    later, lower = specimen(scene, cls)
    put('Phase', 3)
    scan()
    assert not any(x.is_visible() for x in lower) and len(history()) == 6
    put('Phase', 6)
    later.set_actor_hidden_in_game(True)
    scan()
    assert not any(x.is_visible() for x in lower) and len(history()) == 6
    later.set_actor_hidden_in_game(False)
    scan()
    assert all(x.is_visible() for x in lower) and len(history()) == len(records()) == 8
    cases.append('transit-hidden-and-lower-floor')
    # A cosmetic can stay active when the actual flame has gone out.
    skin, skin_lights = specimen(scene, cls, True)
    decor = skin.get_component_by_class(u.ParticleSystemComponent)
    decor.rename('FXS_DemonLantern_Feature')
    flame = add(skin, u.ParticleSystemComponent)
    flame.rename('FXSystem')
    assert flame.get_name() == 'FXSystem' and decor.get_name() == 'FXS_DemonLantern_Feature'
    scene.system.call_method('SetBoolPropertyByName', (flame, 'bIsActive', False))
    scan()
    assert not any(light.is_visible() for light in skin_lights)
    scene.system.call_method('SetBoolPropertyByName', (flame, 'bIsActive', True))
    scene.system.call_method('SetBoolPropertyByName', (decor, 'bIsActive', False))
    scan()
    assert all(light.is_visible() for light in skin_lights)
    assert scene.actors.destroy_actor(skin)
    cases.append('cosmetic-effect-is-not-the-flame')
    put('EndingRound3744', True)
    lower[0].set_visibility(False, False)
    scan()
    assert not lower[0].is_visible() and count() == 3
    cases.append('round-ended')
    for actor in (dark, zero, later):
        assert scene.actors.destroy_actor(actor)
    assert count() == 0
    cases.append('all-holders-removed')


def main():
    content = check_project()
    report = dict(client=False, success=False, cases={}, rendered=False,
                  fixture='engine skeletal cube, two point lights, supplied FX active flag')
    try:
        scene = NeutralWorld(QA)
        try:
            report['context'] = {}
            assert scene.setup(report['context'])
            cls = neutral_holder(content)
            for label, manager in BRANCHES:
                exercise(scene, cls, label, manager, report['cases'].setdefault(label, []))
            # Leave a live specimen for NeutralWorld.close to retire with the map.
            specimen(scene, cls)
            assert len(u.GameplayStatics.get_all_actors_of_class(scene.world, cls)) == 1
        finally:
            scene.close()
        fresh = NeutralWorld(QA)
        try:
            assert not u.GameplayStatics.get_all_actors_of_class(fresh.world, cls)
            for _, manager_name in BRANCHES:
                manager = spawn(fresh, u.EditorAssetLibrary.load_blueprint_class(ROOT + manager_name))
                assert not manager.get_editor_property('GroundLanternLog3745')
            report['new_blank_map_clean'] = True
        finally:
            fresh.close()
        assert not (content / (HOLDER[6:] + '.uasset')).exists()
        report['success'] = True
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        OUT.write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
