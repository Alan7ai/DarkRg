"""Exercise Recast and the compiled perimeter in an unsaved editor-only QA world."""

import json
from math import dist
from pathlib import Path
import sys

import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from local_context import QA, NeutralWorld, describe
from make_maps import WORK, check_project


MANAGER = '/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745'
BOUNDS = (10000, 10000, 3200)
PLATE_SIZE = (2600, 2600, 20)
CONTROL = (0, 0, 0)
WALL_DIRECTIONS = {'West': (-1, 0), 'East': (1, 0), 'South': (0, -1), 'North': (0, 1)}


def coords(vector):
    return vector.x, vector.y, vector.z


def point(origin, x=0, y=0, z=0):
    return u.Vector(origin[0] + x, origin[1] + y, origin[2] + z)


def source_origins():
    layout = WORK / 'rgl-fixtures.json'
    assert layout.resolve() == layout and layout.is_relative_to(QA), layout
    fixtures = json.loads(layout.read_text(encoding='utf8'))
    assert fixtures, 'Existing QA publication fixtures are required'
    all_rows = []
    for fixture in fixtures:
        rows = [(stage['index'], (float(stage['originX']), float(stage['originY']), 0.0))
                for stage in fixture['deck']['stages']]
        assert [index for index, _ in rows] == list(range(1, 16)), rows
        all_rows.append(rows)
    rows = all_rows[0]
    assert all(other == rows for other in all_rows), 'Published seeds disagree on cell placement'
    assert len({origin for _, origin in rows}) == 15, rows
    for _, origin in rows:
        assert origin != CONTROL and max(abs(origin[0]), abs(origin[1])) + 1680 < BOUNDS[0], origin
    return rows


def spawn_box(scene, mesh, center, size):
    transform = u.Transform(location=center, scale=u.Vector(*(axis / 100 for axis in size)))
    scale_method = u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
    actor = scene.game.call_method('BeginDeferredActorSpawnFromClass', (
        scene.world, u.StaticMeshActor.static_class(), transform,
        u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, None, scale_method,
    ))
    assert actor, center
    scene.spawned.append(actor)
    component = actor.get_editor_property('static_mesh_component')
    assert component.set_static_mesh(mesh)
    component.set_editor_property('can_ever_affect_navigation', True)
    component.set_collision_profile_name('BlockAll', True)
    assert scene.game.call_method('FinishSpawningActor', (actor, transform, scale_method)) == actor
    actual_center, extent = actor.get_actor_bounds(True, False)
    assert dist(coords(actual_center), coords(center)) < 0.5, (center, actual_center)
    assert dist(coords(extent), tuple(axis / 2 for axis in size)) < 0.5, (extent, size)
    return actor


def make_recast(scene):
    world = scene.world
    assert u.GameplayStatics.get_player_controller(world, 0) is None
    volume_class = u.load_class(None, '/Script/NavigationSystem.NavMeshBoundsVolume')
    recast_class = u.load_class(None, '/Script/NavigationSystem.RecastNavMesh')
    override_class = getattr(u, 'NavSystemConfigOverride')
    assert volume_class and recast_class
    assert not u.GameplayStatics.get_all_actors_of_class(world, volume_class)
    # NewMap(false) supplies a cube builder brush at the origin. Copy the
    # brush through the native editor facility so bounds are actual geometry.
    u.SystemLibrary.execute_console_command(world, 'BRUSH ADDVOLUME CLASS=' + describe(volume_class))
    volumes = u.GameplayStatics.get_all_actors_of_class(world, volume_class)
    assert len(volumes) == 1, 'The editor did not create the requested navigation volume'
    volume = volumes[0]
    scene.spawned.append(volume)
    before, extent = volume.get_actor_bounds(False, False)
    assert dist(coords(before), CONTROL) < 0.5 and min(coords(extent)) > 0, (before, extent)
    volume.set_actor_scale3d(u.Vector(*(wanted / actual for wanted, actual in zip(BOUNDS, coords(extent)))))
    center, extent = volume.get_actor_bounds(False, False)
    assert dist(coords(center), CONTROL) < 0.5 and dist(coords(extent), BOUNDS) < 1, (center, extent)

    # The reflected editor action initializes the navigation system with the
    # already placed bounds and geometry, and registers its default NavData.
    # Use the native world-local console rebuild, avoiding the editor build UI.
    override = scene.spawn(override_class, 0)
    override.call_method('ApplyChanges', ())
    nav = u.NavigationSystemV1.get_navigation_system(world)
    recasts = u.GameplayStatics.get_all_actors_of_class(world, recast_class)
    assert nav and len(recasts) == 1, 'Native ground NavData was not created in the QA world'
    u.SystemLibrary.execute_console_command(world, 'RebuildNavigation')
    assert not u.NavigationSystemV1.is_navigation_being_built(world), 'Recast build still active'
    return recasts[0], coords(extent)


def hit_fields(hit):
    return u.get_default_object(u.GameplayStatics).call_method('BreakHitResult', (hit,))


def ground_hit(world, position):
    return u.SystemLibrary.line_trace_single(
        world, position + u.Vector(0, 0, 300), position - u.Vector(0, 0, 100),
        u.TraceTypeQuery.ECC_VISIBILITY, False, [], u.DrawDebugTrace.NONE, False,
    )


def project(world, recast, position):
    return u.NavigationSystemV1.project_point_to_navigation(
        world, position, nav_data=recast, filter_class=None, query_extent=u.Vector(30, 30, 35),
    )


def require_ground(world, recast, floor, position):
    hit = ground_hit(world, position)
    assert hit is not None, coords(position)
    blocked, overlapping, _, _, _, impact, _, normal, _, actor, *_ = hit_fields(hit)
    assert blocked and not overlapping and actor == floor and normal.z > 0.99, (position, actor, normal)
    assert dist(coords(impact), coords(position)) < 1, (position, impact)
    projected = project(world, recast, impact)
    assert projected is not None and dist(coords(projected), coords(impact)) <= 40, (position, projected)
    return projected


def check_path(world, recast, origin, floor, obstacle):
    center = require_ground(world, recast, floor, point(origin))
    start = require_ground(world, recast, floor, point(origin, -700, 420))
    goal = require_ground(world, recast, floor, point(origin, 700, 420))
    direct = u.SystemLibrary.line_trace_single(
        world, start + u.Vector(0, 0, 85), goal + u.Vector(0, 0, 85), u.TraceTypeQuery.ECC_VISIBILITY,
        False, [], u.DrawDebugTrace.NONE, False,
    )
    assert direct is not None and hit_fields(direct)[9] == obstacle, origin
    path = u.NavigationSystemV1.find_path_to_location_synchronously(world, start, goal, pathfinding_context=recast)
    assert path and path.is_valid() and not path.is_partial(), origin
    points = [coords(p) for p in path.get_editor_property('path_points')]
    assert len(points) >= 3 and dist(points[-1], coords(goal)) <= 40, (origin, points, goal)
    assert all(max(abs(p[0] - origin[0]), abs(p[1] - origin[1])) < 1300 for p in points), (origin, points)
    assert path.get_path_length() > dist(coords(start), coords(goal)) + 30, (origin, points)
    return center, dict(projection=coords(center), path=points, path_length=path.get_path_length())


def check_perimeter(scene, rows):
    # BeginPlay does not run in the neutral editor world. Call only the two
    # perimeter functions on the compiled manager, without adopting a plan.
    manager_class = u.EditorAssetLibrary.load_blueprint_class(MANAGER)
    assert manager_class, MANAGER
    manager = scene.actors.spawn_actor_from_class(manager_class, u.Vector(), transient=True)
    assert manager
    scene.spawned.append(manager)
    walls = {side: manager.get_editor_property('RglBoundary' + side) for side in WALL_DIRECTIONS}
    assert all(walls.values()) and len({describe(wall) for wall in walls.values()}) == 4

    def sweep(origin, x, y):
        return u.SystemLibrary.capsule_trace_single_by_profile(
            scene.world, point(origin, 1520 * x, 1520 * y, 100), point(origin, 1760 * x, 1760 * y, 100),
            34, 88, 'Pawn', False, [], u.DrawDebugTrace.NONE, False,
        )

    for _, origin in rows:
        manager.call_method('RglRetireRoomSafety', ())
        for x, y in WALL_DIRECTIONS.values():
            assert sweep(origin, x, y) is None, (origin, x, y, 'disabled')
        scene.system.call_method('SetVectorPropertyByName', (manager, 'RglRoomOrigin', point(origin)))
        manager.call_method('RglPrepareRoomSafety', ())
        assert manager.get_editor_property('RglSafetyReady'), origin
        for side, (x, y) in WALL_DIRECTIONS.items():
            hit = sweep(origin, x, y)
            assert hit is not None, (origin, side, 'active')
            parts = hit_fields(hit)
            assert parts[0] and not parts[1] and parts[9] == manager and parts[10] == walls[side], (origin, side, parts)
    manager.call_method('RglRetireRoomSafety', ())
    return len(rows) * len(WALL_DIRECTIONS)


def main():
    check_project()
    flags = set(u.SystemLibrary.get_command_line().lower().split())
    assert {'-run=pythonscript', '-unattended', '-nullrhi', '-nop4'} <= flags, 'Use the isolated headless QA commandlet'
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    assert editor and editor.get_game_world() is None, 'A game or PIE world is present'
    rows = source_origins()
    scene = NeutralWorld(QA)
    try:
        world = scene.world
        assert world == editor.get_editor_world() and editor.get_game_world() is None
        mesh = u.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube')
        assert mesh
        u.SystemLibrary.execute_console_command(world, 'Editor.AsyncStaticMeshCompilationFinishAll')
        mesh_editor = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        if mesh_editor:
            assert mesh_editor.get_simple_collision_count(mesh) > 0
        geometry = [(spawn_box(scene, mesh, point(origin, z=-10), PLATE_SIZE),
                     spawn_box(scene, mesh, point(origin, y=420, z=125), (160, 460, 250)))
                    for _, origin in rows]
        sample = geometry[0][0].get_editor_property('static_mesh_component')
        u.log('RGL_QA_GROUND ' + str((sample.get_collision_profile_name(), sample.get_collision_enabled(),
              ground_hit(world, point(rows[0][1])) is not None)))
        recast, extent = make_recast(scene)
        samples = []
        centers = []
        for (stage, origin), (floor, obstacle) in zip(rows, geometry):
            center, sample = check_path(world, recast, origin, floor, obstacle)
            centers.append(center)
            samples.append(dict(stage=stage, origin=origin, **sample))
        empty = point(CONTROL)
        assert ground_hit(world, empty) is None and project(world, recast, empty) is None
        cross = u.NavigationSystemV1.find_path_to_location_synchronously(
            world, centers[0], centers[1], pathfinding_context=recast,
        )
        assert cross is None or not cross.is_valid() or cross.is_partial(), 'Unexpected connection across islands'
        sweeps = check_perimeter(scene, rows)
        report = dict(world=describe(world), nav_data=describe(recast), bounds_extent=extent, stages=samples,
                      empty_control_no_ground=True, empty_control_no_projection=True, islands_disconnected=True,
                      busy_or_locked=u.NavigationSystemV1.is_navigation_being_built_or_locked(world),
                      perimeter_blocked=sweeps, perimeter_clear=sweeps)
        (WORK / 'qa-navmesh.json').write_text(json.dumps(report, indent=2), encoding='utf8')
        u.log('RGL_QA_NAVMESH ' + json.dumps(report, separators=(',', ':')))
    finally:
        scene.close()


if __name__ == '__main__':
    main()
