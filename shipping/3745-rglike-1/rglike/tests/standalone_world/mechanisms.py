"""Exercise the compiled mechanism observer with local, transient UE fixtures.

All roles are engine actors in an unsaved QA level. The original Refectory
rules supply the modes, sender classes and grouping. The test substitutes
its own actor identities, empty sequence and geometry, never any client data.
"""
import json
from pathlib import Path
import sys
import traceback
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from make_maps import check_project, WORK
from local_context import NeutralWorld, QA
from encounters import add_asc, tag
from ue_secrets.rgl_secret_adapter import watcher_rules

OUT = WORK / 'qa-mechanisms.json'
MANAGER = '/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745'
ON = 'State.Interactable.Activated'
OFF = 'State.Interactable.Deactivated'


def run():
    content = check_project()
    scene = NeutralWorld(QA)
    report = dict(client=False, game_assets=False, success=False, tested=[])
    try:
        _, entries = next((k, v) for k, v in watcher_rules().items() if 'Ruins_Refectory' in k[0])
        cases = [v.split('|') for v in entries]
        assert len(cases) == 3 and sum(x[9] != '-' for x in cases) == 2
        classes = {}

        def empty_class(path, parent):
            if path not in classes:
                folder = path.split('.')[0]
                assert folder.startswith('/Game/') and '..' not in folder
                file = content / (folder[6:] + '.uasset')
                assert file.resolve() == file and not file.exists()
                assert not u.EditorAssetLibrary.does_asset_exist(folder)
                lib = u.BlueprintEditorLibrary
                bp = lib.create_blueprint_asset_with_parent(folder, parent)
                assert bp and lib.compile_blueprint(bp)
                classes[path] = lib.generated_class(bp)
            return classes[path]

        def spawn(kind):
            actor = scene.actors.spawn_actor_from_class(kind, u.Vector(0, 0, 400*len(scene.spawned)), transient=True)
            assert actor
            scene.spawned.append(actor)
            return actor

        def attach(actor, parent):
            root = actor.get_editor_property('root_component')
            if not root:
                root = actor.call_method('AddComponentByClass', (u.SceneComponent.static_class(), False, u.Transform(), False))
                assert root and root == actor.get_editor_property('root_component')
            rule = u.AttachmentRule.KEEP_WORLD
            actor.attach_to_actor(parent, 'None', rule, rule, rule, False)
            assert actor.get_attach_parent_actor() == parent
            return [actor.get_name(), actor.get_class().get_name(), root.get_name()]

        manager = spawn(u.EditorAssetLibrary.load_blueprint_class(MANAGER))
        get = manager.get_editor_property
        linker_type = empty_class('/Game/RglQA/BP_GameObjectLinker', u.Actor)
        marker_type = empty_class('/Game/RglQA/BP_GameSpawner', u.Actor)

        def read(key):
            return get('RglSecret' + key)

        def station(row, target, linker, seq=None):
            index = len(read('Seen'))
            for k, v in (('Seen', 0), ('Due', 0.), ('Direction', 0), ('ActorPath', '')):
                read(k).append(v)
            assert linker.get_editor_property('root_component').get_name() == 'DefaultSceneRoot'
            marker = spawn(marker_type)
            lever = spawn(empty_class(row[4], u.Character))
            add_asc(lever)
            lever.set_owner(marker)
            data = list(row)
            data[1:4] = attach(marker, linker)
            data[5] = linker.get_name()
            data[6:9] = attach(target, linker)
            if seq:
                data[9] = seq.get_path_name()
            assert data[2] == 'BP_GameSpawner_C' and data[4] == lever.get_class().get_path_name()
            level = marker.get_outer()

            def poll():
                manager.call_method('RglPollSecretRule', (list(scene.spawned), level, data, index))

            tag(lever, OFF)
            lever.set_owner(None)
            poll()
            assert not read('Seen')[index]
            lever.set_owner(marker)
            poll()
            assert read('ActorPath')[index] == lever.get_path_name(), (data, lever, read('ActorPath'))
            assert read('Seen')[index] == 1 and read('Direction')[index] == 0
            poll()
            assert read('Direction')[index] == 0

            def change(on):
                tag(lever, OFF if on else ON, False)
                tag(lever, ON if on else OFF)
                poll()
                assert read('Seen')[index] == read('Direction')[index] == (2 if on else 1)
                poll()
                assert read('Direction')[index] != 0
                read('Due')[index] = -1.
                poll()
                assert read('Direction')[index] == 0
                poll()
            return change

        door = scene.spawn(u.Character, 3000)
        add_asc(door)
        mesh = door.get_editor_property('mesh')
        mesh.set_skinned_asset_and_update(u.load_asset('/Engine/EngineMeshes/SkeletalCube'), True)
        mesh.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        mesh.set_animation(None)
        assert mesh.get_anim_instance()
        wall = next(x for x in cases if x[9]=='-')
        switch = station(wall, door, spawn(linker_type))
        tag(door, 'State.Interactable.Close')
        switch(True)
        tag(door, 'State.Interactable.Close', False)
        tag(door, 'State.Interactable.Open')
        switch(False)
        switch(True)  # A native response suppresses a second open.
        report['tested'].append('wall-lever-hysteresis-and-native-response')

        assets = u.AssetToolsHelpers.get_asset_tools()
        seq = assets.create_asset('LS_EmptyRefectory', '/Game/RglQA', u.LevelSequence, u.LevelSequenceFactoryNew())
        assert seq and seq.get_path_name().startswith('/Game/RglQA/')
        seq.set_playback_start(0)
        seq.set_playback_end(90)
        player, slab = u.LevelSequencePlayer.create_level_sequence_player(scene.world, seq, u.MovieSceneSequencePlaybackSettings())
        assert player and slab and player.get_frame_duration() > 0
        scene.spawned.append(slab)
        group = spawn(linker_type)
        controls = [station(entry, slab, group, seq) for entry in cases if entry[9]!='-']
        assert not player.is_playing()
        # Both original levers share one slab. Each initiates a movement
        # in turn. A second lever requesting the same direction must not
        # restart the sequence. Stop() while reversed jumps to the far end
        # in UE, so only stop after completing the two lever cycles.
        for first, second in (controls, controls[::-1]):
            for state, order in ((True, (first, second)), (False, (second, first))):
                for lever in order:
                    lever(state)
                    assert player.is_playing() and player.is_reversed() != state
        player.stop()
        report['tested'].append('two-floor-levers-same-sequence-forward-and-reverse')
        report['success'] = True
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        scene.close()
        OUT.write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    run()
