"""Offline checks for the isolated native-model merchant refuge."""

from math import cos, radians, sin
from pathlib import Path
from types import SimpleNamespace
import unittest

import lodge
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ue_host import holding_platform


class Scene:
    def __init__(self, parent=None):
        self.parent = parent
        self.properties = {}

    def set_editor_property(self, name, value):
        self.properties[name] = value

    def set_visibility(self, visible, propagate):
        self.visible = visible


class Mesh(Scene):
    def set_collision_profile_name(self, profile, update_overlaps):
        self.profile = profile


class Light(Scene):
    pass


class Fire(Scene):
    pass


def installed_bounds(part):
    x, y, z = part.anchor
    offset, scale = part.mesh_transform()
    center, extents = part.native_bounds or ((0, 0, 0), (50, 50, 50))
    cx, cy, cz = (point * ratio + shift for point, ratio, shift in zip(center, scale, offset))
    hx, hy, hz = (part_extent * ratio for part_extent, ratio in zip(extents, scale))
    yaw = radians(part.yaw)
    x += cx * cos(yaw) - cy * sin(yaw)
    y += cx * sin(yaw) + cy * cos(yaw)
    z += cz
    extent_x = abs(hx * cos(yaw)) + abs(hy * sin(yaw))
    extent_y = abs(hx * sin(yaw)) + abs(hy * cos(yaw))
    return x - extent_x, x + extent_x, y - extent_y, y + extent_y, z - hz, z + hz


class LodgeTest(unittest.TestCase):
    def test_shell_overlaps_the_existing_floor_and_clears_jump_height(self):
        parts = {part.name: installed_bounds(part) for part in lodge.enclosure()}
        self.assertEqual(6, len(parts))
        floor = parts['Flagstones']
        roof = parts['Ceiling']
        self.assertEqual((-265, 265, -265, 265), floor[:4])
        self.assertEqual(floor[:4], roof[:4])
        self.assertLess(floor[4], 0)
        self.assertAlmostEqual(.5, floor[5])
        self.assertGreaterEqual(roof[4], 300)
        collision_edge = holding_platform.WALL_OFFSET - holding_platform.WALL_THICKNESS
        for side, inner, across in (('East', 0, 2), ('West', 1, 2),
                                    ('North', 2, 0), ('South', 3, 0)):
            wall = parts[side + 'Stone']
            self.assertAlmostEqual(lodge.WALL_INNER_FACE, abs(wall[inner]))
            self.assertLess(abs(wall[inner]), collision_edge)
            self.assertLessEqual(wall[across], -collision_edge)
            self.assertGreaterEqual(wall[across + 1], collision_edge)
            self.assertLess(wall[4], floor[5])
            self.assertGreater(wall[5], roof[4])

    def test_furnishings_keep_the_full_player_and_merchant_approach_open(self):
        floor_top = installed_bounds(next(lodge.enclosure()))[5]
        for part in lodge.dressing():
            if part.material:
                continue
            x_min, x_max, y_min, y_max, bottom, top = installed_bounds(part)
            if x_min < 195 and x_max > -36:
                self.assertTrue(y_min >= 66 or y_max <= -66, part.name)
            self.assertAlmostEqual(floor_top - .15, bottom, msg=part.name)
            self.assertGreater(top, bottom, part.name)
            self.assertLessEqual(max(map(abs, (x_min, x_max, y_min, y_max))), lodge.WALL_INNER_FACE, part.name)

    def test_native_templates_are_dormant_and_migrate_the_old_room(self):
        root = Scene()
        nodes = {'HoldRoot': root}
        removed = []

        def add(name, kind, parent):
            self.assertNotIn(name, nodes)
            nodes[name] = kind(parent)
            return nodes[name]

        def delete_subobjects(context, handles, bp):
            self.assertIs(context, root)
            names = [name for name, node in nodes.items() if node in handles]
            for name in names:
                removed.append(name)
                del nodes[name]
            return len(names)

        cube = Mesh()
        u = SimpleNamespace(
            SceneComponent=Scene, StaticMeshComponent=Mesh, PointLightComponent=Light,
            StaticMesh=Mesh,
            EditorAssetLibrary=SimpleNamespace(load_asset=lambda path: cube if path == lodge.CUBE else None),
            SubobjectDataSubsystem=object(),
            ComponentMobility=SimpleNamespace(MOVABLE='movable'),
            LightUnits=SimpleNamespace(LUMENS='lumens'), Name=str,
            Vector=lambda *v: v, Rotator=lambda **angles: angles, Color=lambda *v: v,
            get_engine_subsystem=lambda _: SimpleNamespace(delete_subobjects=delete_subobjects),
        )
        shell = add('LodgeVisuals', Scene, root)
        add('LodgeNorthPlaster', Mesh, shell)
        add('LodgeCask1Ring', Mesh, shell)
        arch = add('LodgeVaultAnchor', Scene, shell)
        add('LodgeVaultMesh', Mesh, arch)
        add('LodgeMerchantLeftFlame', Fire, shell)
        for _ in range(2):
            lodge.author(u, object(), root, add, lambda handle: handle, nodes.copy)
        self.assertCountEqual(removed, ('LodgeNorthPlaster', 'LodgeCask1Ring', 'LodgeVaultAnchor',
                                        'LodgeVaultMesh', 'LodgeMerchantLeftFlame'))
        self.assertIs(shell.parent, root)
        self.assertFalse(shell.visible)
        self.assertEqual(shell.properties['component_tags'], [lodge.ROOT_TAG])
        parts = list(lodge.dressing())
        self.assertEqual(len(nodes), 2 + 2 * len(parts) + len(lodge.LIGHTS))
        for spec in parts:
            anchor = nodes['Lodge' + spec.name + 'Anchor']
            mesh = nodes['Lodge' + spec.name + 'Mesh']
            self.assertIs(anchor.parent, shell)
            self.assertEqual(anchor.properties['relative_location'], spec.anchor)
            self.assertIs(mesh.parent, anchor)
            self.assertFalse(mesh.visible)
            self.assertEqual(mesh.profile, 'NoCollision')
            self.assertEqual(mesh.properties['relative_location'], spec.mesh_transform()[0])
            self.assertEqual(mesh.properties['relative_scale3d'], spec.mesh_transform()[1])
            self.assertEqual(mesh.properties.get('static_mesh'), cube if spec.material else None)
            self.assertTrue(mesh.properties['cast_shadow'])
            self.assertFalse(mesh.properties['can_ever_affect_navigation'])
            self.assertFalse(mesh.properties['generate_overlap_events'])
        for name, *_ in lodge.LIGHTS:
            light = nodes['Lodge' + name + 'Light']
            self.assertIs(light.parent, shell)
            self.assertFalse(light.visible)
            red, green, blue, _ = light.properties['light_color']
            self.assertGreater(red, green)
            self.assertGreater(green, blue)

    def test_all_scene_assets_are_locally_indexed(self):
        index = Path(__file__).resolve().parents[2] / 'research/evidence/asset-index.tsv'
        paths = {line.split('\t')[1] for line in index.read_text(encoding='utf-8').splitlines()}
        specs = list(lodge.dressing())
        self.assertEqual(len(specs), len({spec.name for spec in specs}))
        self.assertIn('../../../Engine/Content/BasicShapes/Cube.uasset', paths)
        for spec in specs:
            resource = spec.material_path or spec.path
            package = resource.removeprefix('/Game/').split('.')[0]
            self.assertIn(f'../../../DungeonCrawler/Content/{package}.uasset', paths)
        compile(lodge.declare_source(), 'lodge declarations', 'exec')
        compile(lodge.graph_source(), 'lodge manager graphs', 'exec')


if __name__ == '__main__':
    unittest.main()
