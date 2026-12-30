"""Validate the compiled vault gates and tavern in the isolated UE project.

The enclosure uses the same engine cube as the candidate. The tavern
materials and furniture are substituted under isolated fixture paths.
No game package is imported or written.
"""
from pathlib import Path
import json
import sys
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from make_maps import check_project, WORK
from local_context import NeutralWorld, QA
from shop import lodge
from ue_boundary import rgl_ruins_gate as gates

MANAGER = '/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745'
HOLD = '/Game/DNDLocal/LowerFloor/BP_DNDRglHold3745'
TAG = 'RglQaEngineSource'


def fixture(content, path, engine_asset, kind):
    package = path.split('.')[0]
    assert package.startswith(('/Game/DungeonCrawler/', '/Game/RglQA/')) and '..' not in package
    file = content/(package[6:]+'.uasset')
    assert file.resolve() == file and file.is_relative_to(content)
    editor = u.EditorAssetLibrary
    if file.exists() or editor.does_asset_exist(package):
        saved = u.load_asset(package)
        assert editor.get_metadata_tag(saved, TAG) == engine_asset, package
    else:
        assert not file.exists() and content == check_project()
        template = u.load_asset(engine_asset)
        assert isinstance(template, kind), (template,engine_asset)
        folder, name = package.rsplit('/',1)
        saved = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(name,folder,template)
        assert saved is not None and saved.get_path_name() == path, path
        editor.set_metadata_tag(saved, TAG, engine_asset)
        assert editor.save_loaded_asset(saved, only_if_is_dirty=False)
    assert isinstance(saved, kind), path
    return saved


def main():
    content = check_project()
    stone = fixture(content, gates.STONE_MESH, '/Engine/EngineMeshes/SkeletalCube', u.SkeletalMesh)
    pieces = list(lodge.dressing())
    cube = u.load_asset(lodge.CUBE)
    assert isinstance(cube, u.StaticMesh)
    scenery = {part.path: fixture(content, part.path, '/Engine/BasicShapes/Cube', u.StaticMesh)
               for part in pieces if not part.material}
    scenery[lodge.CUBE] = cube
    surfaces = {part.material_path: fixture(content, part.material_path,
                '/Engine/BasicShapes/BasicShapeMaterial', u.MaterialInterface)
                for part in {part.material_path:part for part in pieces if part.material}.values()}
    report = {'client':False, 'fixtureGeometry':'production enclosure and engine cube furniture',
              'gates':[], 'success':False}
    scene = NeutralWorld(QA)
    try:
        def spawn(asset, z):
            actor = scene.actors.spawn_actor_from_class(u.EditorAssetLibrary.load_blueprint_class(asset),
                                                        u.Vector(0,0,z), transient=True)
            assert actor
            scene.spawned.append(actor)
            return actor

        manager = spawn(MANAGER, 0)
        floor = spawn(HOLD, 6200)
        scene.assign(manager, 'RglHoldFloor3745', floor)
        get = manager.get_editor_property
        call = manager.call_method

        def assign(field, value, prop):
            scene.system.call_method('Set'+prop+'PropertyByName', (manager, field, value))
            assert get(field) == value, field

        mesh, body = get('RglVaultGateMesh'), get('RglVaultGateBody')
        def inert():
            assert not mesh.is_visible()
            assert body.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
        inert()
        origin=u.Vector(3200,-4300,1200)
        assign('RglRoomOrigin',origin,'Vector')
        for yaw in (0,90):
            rotation=u.Rotator(yaw=yaw)
            assign('RglRoomRotation',rotation,'Rotator')
            for path, gate in gates.RUINS_GATES.items():
                assign('RglRoomPathD',path,'String')
                assign('RglRoomBossStage',True,'Bool')
                call('RglPrepareVaultGate')
                assert get('RglVaultGateReady') and mesh.is_visible()
                assert mesh.get_skeletal_mesh_asset()==stone and body.is_query_collision_enabled()
                # EngineTypes.h ECollisionResponse (Ignore=0, Overlap=1, Block=2).
                response=body.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)
                assert response.value==2, response
                x,y,z=gate['seal']
                world=origin+(u.Vector(-y,x,z) if yaw else u.Vector(x,y,z))
                delta=mesh.get_world_location()-world
                assert delta.length()<.1, (delta,world)
                box_delta=body.get_world_location()-world-u.Vector(0,0,gates.BLOCK_HEIGHT)
                assert box_delta.length()<.1, box_delta
                for part in (mesh,body):
                    error=(part.get_world_rotation().yaw-yaw-gate['yaw']+180)%360-180
                    assert abs(error)<.1, (path,part.get_name(),part.get_world_rotation(),yaw,gate)
                # Re-entering preparation or changing room type must not leave
                # an extra solid body or a visible door in the following room.
                call('RglPrepareVaultGate')
                assert mesh.is_visible() and body.is_query_collision_enabled()
                assign('RglRoomBossStage',False,'Bool')
                call('RglPrepareVaultGate')
                inert()
                report['gates'].append({'room':path, 'rotation':yaw, 'closed':True, 'released':True})
        for _ in range(2):
            call('RglShowLodge3745')
            visible=floor.get_components_by_class(u.StaticMeshComponent)
            assert len(visible)==len(pieces)==get('RglLodgeMeshCount3745'), get('RglLodgeMeshCount3745')
            expected = {spec.tag: spec for spec in pieces}
            enclosure = list(lodge.enclosure())
            assert get('RglLodgeMaterialCount3745') == len(enclosure)
            for part in visible:
                tag, = part.get_editor_property('component_tags')
                spec = expected.pop(str(tag))
                assert part.is_visible() and part.get_editor_property('static_mesh') == scenery[spec.path]
                assert part.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION
                offset, scale = spec.mesh_transform()
                assert (part.get_editor_property('relative_location') - u.Vector(*offset)).length() < .01
                assert (part.get_editor_property('relative_scale3d') - u.Vector(*scale)).length() < .01
                if spec.material:
                    assert part.get_material(0) == surfaces[spec.material_path]
                    origin, extent, _ = u.SystemLibrary.get_component_bounds(part)
                    assert (origin - floor.get_actor_location() - u.Vector(*spec.anchor)).length() < .1
                    width, depth, height = spec.size
                    if abs(spec.yaw) == 90:
                        width, depth = depth, width
                    assert (extent - u.Vector(width / 2, depth / 2, height / 2)).length() < .1
            assert not expected, expected
            call('RglHideLodge3745')
            assert not any(p.is_visible() for p in visible)
        report.update(success=True, meshSlots=len(pieces), differentMeshes=len(scenery), lodgeCycles=2,
                      lodgeSolidFaces=len(enclosure), lodgeSurfaceMaterials=len(surfaces))
    finally:
        scene.close()
        (WORK/'qa-architecture.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
