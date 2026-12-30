"""Sweep a Character's root capsule across the compiled stage-five gate."""

import json
import math
from pathlib import Path
import sys
import traceback

import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from architecture import MANAGER, QA, WORK, NeutralWorld, check_project, fixture, gates
from local_context import describe


# Independent expectations for the two frames in the Ruins A layers.
# Each tuple contains the D-layer path suffix, floor center and outward axis.
PASSAGES = (
    ('Ruins_Barbican_01/Ruins_Barbican_01_D', (-1, 1582, -1600), (0, 1)),
    ('Ruins_GreatHall_01_Destroyed/Ruins_GreatHall_01_Destroyed_D', (1542.805, 0, -1596), (1, 0)),
)
ROOM_ROTATIONS = (0, 90, 180, 270)
ORIGIN = (3200, -4300, 1200)
FRAME_HALF_WIDTH = 137.5
APPROACH_DISTANCE = 160
EPSILON = 0.75


def coordinates(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def room_vector(x, y, z, yaw):
    angle = math.radians(yaw)
    c, s = math.cos(angle), math.sin(angle)
    return u.Vector(c * x - s * y, s * x + c * y, z)


def routes(center, outward, yaw, radius, height):
    ox, oy = outward
    surface = u.Vector(*ORIGIN) + room_vector(*center, yaw)
    along = room_vector(ox * APPROACH_DISTANCE, oy * APPROACH_DISTANCE, 0, yaw)
    sideways = room_vector(oy, -ox, 0, yaw)
    # A capsule just beyond either jamb still spans the aperture. The second
    # pair of paths leaves space for the whole capsule outside the gate box.
    contact_edge = FRAME_HALF_WIDTH + radius - 8
    outside_edge = FRAME_HALF_WIDTH + radius + 24
    for name, offset, blocked in (
        ('center', 0, True),
        ('left_edge', -contact_edge, True),
        ('right_edge', contact_edge, True),
        ('left_outside_aperture', -outside_edge, False),
        ('right_outside_aperture', outside_edge, False),
    ):
        crossing = surface + u.Vector(sideways.x * offset, sideways.y * offset, height + 2)
        yield name, crossing - along, crossing + along, blocked


def sweep(scene, pawn, start, target):
    pawn.set_actor_location(start, False, True)
    assert (pawn.get_actor_location() - start).length() < EPSILON, start
    result = pawn.set_actor_location(target, True, False)
    assert result is not None, (start, target)
    blocking, penetrating, time, distance, _, impact, _, _, _, actor, component, *_ = (
        scene.game.call_method('BreakHitResult', (result,))
    )
    end = pawn.get_actor_location()
    return {
        'start': coordinates(start), 'target': coordinates(target), 'end': coordinates(end),
        'blocking': bool(blocking), 'initialOverlap': bool(penetrating),
        'actor': describe(actor), 'component': describe(component),
        'impact': coordinates(impact), 'time': float(time), 'distance': float(distance),
        'remaining': float((target - end).length()),
    }, actor, component


def exercise(scene, pawn, manager, body, crossings, phase, records):
    for name, start, target, doorway in crossings:
        expect_block = doorway and phase == 'active'
        result, actor, component = sweep(scene, pawn, start, target)
        result.update(lane=name, phase=phase, expectedBlocking=expect_block)
        records.append(result)
        assert not result['initialOverlap'], result
        if expect_block:
            assert result['blocking'] and actor == manager and component == body, result
            # The capsule must move from the interior and stop before the plane.
            assert 0 < result['distance'] < APPROACH_DISTANCE and result['remaining'] > APPROACH_DISTANCE, result
        else:
            assert not result['blocking'] and result['remaining'] < EPSILON, result


def main():
    content = check_project()
    flags = set(u.SystemLibrary.get_command_line().lower().split())
    assert {'-run=pythonscript', '-unattended', '-nullrhi', '-nop4'} <= flags
    assert u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world() is None
    stone = fixture(content, gates.STONE_MESH, '/Engine/EngineMeshes/SkeletalCube', u.SkeletalMesh)
    report = {
        'client': False, 'success': False, 'fixtureGeometry': 'isolated gate box and skeletal cube',
        'motion': 'Character root capsule SetActorLocation sweep', 'cases': [],
    }
    scene = NeutralWorld(QA)
    try:
        manager_class = u.EditorAssetLibrary.load_blueprint_class(MANAGER)
        assert manager_class, MANAGER
        manager = scene.actors.spawn_actor_from_class(manager_class, u.Vector(), transient=True)
        assert manager and manager.has_authority()
        scene.spawned.append(manager)
        pawn = scene.spawn(u.Character, 800)
        capsule = pawn.get_editor_property('capsule_component')
        assert capsule == pawn.call_method('K2_GetRootComponent', ()) and capsule.is_query_collision_enabled()
        radius = float(capsule.get_scaled_capsule_radius())
        height = float(capsule.get_scaled_capsule_half_height())
        assert 8 < radius <= height and height < APPROACH_DISTANCE
        report['capsule'] = {'radius': radius, 'halfHeight': height}

        get = manager.get_editor_property
        call = manager.call_method
        mesh, body = get('RglVaultGateMesh'), get('RglVaultGateBody')
        assert isinstance(body, u.BoxComponent)

        def field(kind, name, value):
            scene.system.call_method('Set' + kind + 'PropertyByName', (manager, name, value))
            assert get(name) == value, name

        def require_inert():
            assert not mesh.is_visible() and body.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION

        # Change only the moving capsule's object type. The stock channel
        # checks the normal engine path. The alternate channel catches a gate
        # response that blocks only Pawn while ignoring other moving capsules.
        stock = capsule.get_collision_object_type()
        assert stock == u.CollisionChannel.ECC_PAWN, stock
        field('Vector', 'RglRoomOrigin', u.Vector(*ORIGIN))
        for yaw in ROOM_ROTATIONS:
            field('Rotator', 'RglRoomRotation', u.Rotator(yaw=yaw))
            for suffix, center, outward in PASSAGES:
                path = gates.MODULE_ROOT + suffix
                field('String', 'RglRoomPathD', path)
                crossings = tuple(routes(center, outward, yaw, radius, height))
                for channel in (stock, u.CollisionChannel.ECC_WORLD_DYNAMIC):
                    capsule.set_collision_object_type(channel)
                    assert capsule.get_collision_object_type() == channel
                    row = {'room': path, 'yaw': yaw, 'capsuleObjectType': str(channel), 'sweeps': []}
                    report['cases'].append(row)
                    phases = row['sweeps']
                    call('RglRetireRoomSafety')
                    require_inert()
                    exercise(scene, pawn, manager, body, crossings, 'before_prepare', phases)

                    # Prepare the gate in isolation. The nearby perimeter
                    # would also stop a capsule and mask a defective gate.
                    field('Bool', 'RglRoomBossStage', True)
                    call('RglPrepareVaultGate')
                    assert get('RglVaultGateReady') and mesh.is_visible() and mesh.get_skeletal_mesh_asset() == stone
                    exercise(scene, pawn, manager, body, crossings, 'active', phases)

                    call('RglRetireRoomSafety')
                    assert not get('RglVaultGateReady')
                    require_inert()
                    exercise(scene, pawn, manager, body, crossings, 'retired', phases)

                    # A normal room following a sealed gate must also be clear.
                    call('RglPrepareVaultGate')
                    assert get('RglVaultGateReady') and mesh.is_visible()
                    field('Bool', 'RglRoomBossStage', False)
                    call('RglPrepareVaultGate')
                    assert get('RglVaultGateReady')
                    require_inert()
                    exercise(scene, pawn, manager, body, crossings, 'next_room', phases)
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    else:
        report['success'] = True
    finally:
        try:
            scene.close()
        except Exception:
            report.update(success=False, cleanupError=traceback.format_exc())
            raise
        finally:
            (WORK / 'qa-gate-sweep.json').write_text(json.dumps(report, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
