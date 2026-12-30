"""Visual dressing for the isolated Roguelike merchant refuge."""

from dataclasses import dataclass
from pathlib import Path


ROOT_TAG = 'DND.RglLodge3745'
TAVERN = '/Game/DungeonCrawler/Environment/Tavern'
CUBE = '/Engine/BasicShapes/Cube.Cube'
CUBE_SIZE = 100
FLOOR_HALF_SPAN = 265
WALL_INNER_FACE = 239
CEILING_LOW_POINT = 316


@dataclass(frozen=True)
class Part:
    name: str
    asset: str | None
    anchor: tuple
    size: tuple
    yaw: float = 0
    material: str | None = None
    # Baked cooked-space bounding-box centre and half extents, in centimetres.
    native_bounds: tuple | None = None

    @property
    def path(self):
        return f'{TAVERN}/Meshes/{self.asset}.{self.asset}' if self.asset else CUBE

    @property
    def material_path(self):
        return f'{TAVERN}/Materials/{self.material}.{self.material}' if self.material else None

    @property
    def tag(self):
        return f'{ROOT_TAG}.{self.name}'

    def mesh_transform(self):
        if self.material:
            return (0, 0, 0), tuple(length / CUBE_SIZE for length in self.size)
        center, extents = self.native_bounds
        scale = min(target / (2 * axis) for target, axis in zip(self.size, extents))
        base = center[:2] + (center[2] - extents[2],)
        return tuple(-offset * scale for offset in base), (scale,) * 3


def enclosure():
    # The holding actor owns player collision and floor contact. Use closed
    # solids with a known centred pivot for its visual surround, and overlap
    # each seam. Native tavern materials provide the surface finish.
    span = 2 * FLOOR_HALF_SPAN
    yield Part('Flagstones', None, (0, 0, -5.5), (span, span, 12),
               material='MI_Cobblestone_Floor_01a')
    for name, x, y, yaw in (
        ('East', 252, 0, 90), ('West', -252, 0, -90),
        ('North', 0, 252, 0), ('South', 0, -252, 180),
    ):
        yield Part(name + 'Stone', None, (x, y, 160), (span, 26, 332), yaw,
                   material='MI_Stone_Wall_VB_01a')
    yield Part('Ceiling', None, (0, 0, CEILING_LOW_POINT + 9), (span, span, 18),
               material='MI_WoodenCeiling_01')


def dressing():
    yield from enclosure()
    # The merchant has its own rug, lantern and trade goods. Furniture faces
    # the central aisle from the side bays. The bounds are from the cooked
    # SM_* tavern meshes in pakchunk605-Windows, in mesh-local coordinates.
    yield Part('RestStool', 'SM_Furniture_Stool_01', (107, 156, 0.35), (42, 42, 49), 22,
               native_bounds=((.1274, .0165, 20.2730), (18.4559, 18.5467, 20.4312)))
    yield Part('Cask', 'SM_Wooden_Barrel_Tavern_01', (181, 176, 0.35), (66, 66, 65), 14,
               native_bounds=((-0.0065, 3.9821, 19.0932), (21.0050, 22.8493, 19.1454)))
    yield Part('Sack', 'SM_Mdv_Sack2', (177, 106, 0.35), (42, 42, 65), -17,
               native_bounds=((-5.3907, .4329, 47.4945), (22.2468, 35.0168, 50.4484)))
    yield Part('StashChest', 'SM_Chest_01', (-155, -163, 0.35), (107, 67, 77), -9,
               native_bounds=((0, -.1051, 35.4977), (70.1468, 40.9205, 35.4977)))
    yield Part('SideTable', 'SM_Furniture_Table_Round_01', (65, -159, 0.35), (128, 128, 82),
               native_bounds=((.0756, -.3025, 39.9014), (65.5265, 65.1997, 40.1840)))


# A warm key and subdued fill keep the merchant's face readable from arrival.
LIGHTS = (
    ('Merchant', (100, -74, 153), (255, 211, 157), 135, 325),
    ('Entry', (-123, 105, 133), (255, 189, 126), 65, 286),
)
FLAMES = ()


def author(u, bp, root, add, component, handles):
    """Create the dormant refuge under the existing holding actor."""
    existing = handles()
    expected = {'LodgeVisuals'}

    def part(name, kind, parent):
        key = 'Lodge' + name
        expected.add(key)
        handle = existing.get(key)
        if handle is None:
            handle = add(key, kind, parent)
        obj = component(handle)
        assert isinstance(obj, kind), key
        obj.set_editor_property('mobility', u.ComponentMobility.MOVABLE)
        obj.set_visibility(False, False)
        return handle, obj

    group, scene = part('Visuals', u.SceneComponent, root)
    scene.set_editor_property('component_tags', [u.Name(ROOT_TAG)])
    cube = u.EditorAssetLibrary.load_asset(CUBE)
    assert isinstance(cube, u.StaticMesh), CUBE
    for spec in dressing():
        anchor, pivot = part(spec.name + 'Anchor', u.SceneComponent, group)
        pivot.set_editor_property('relative_location', u.Vector(*spec.anchor))
        pivot.set_editor_property('relative_rotation', u.Rotator(yaw=spec.yaw))
        _, mesh = part(spec.name + 'Mesh', u.StaticMeshComponent, anchor)
        mesh.set_editor_property('component_tags', [u.Name(spec.tag)])
        mesh.set_editor_property('can_ever_affect_navigation', False)
        mesh.set_editor_property('generate_overlap_events', False)
        mesh.set_collision_profile_name('NoCollision', False)
        mesh.set_editor_property('cast_shadow', True)
        mesh.set_editor_property('cast_hidden_shadow', False)
        offset, scale = spec.mesh_transform()
        mesh.set_editor_property('relative_location', u.Vector(*offset))
        mesh.set_editor_property('relative_rotation', u.Rotator(yaw=0))
        mesh.set_editor_property('relative_scale3d', u.Vector(*scale))
        mesh.set_editor_property('static_mesh', cube if spec.material else None)

    for name, centre, color, intensity, attenuation in LIGHTS:
        _, light = part(name + 'Light', u.PointLightComponent, group)
        light.set_editor_property('relative_location', u.Vector(*centre))
        light.set_editor_property('intensity_units', u.LightUnits.LUMENS)
        light.set_editor_property('intensity', intensity)
        light.set_editor_property('attenuation_radius', attenuation)
        light.set_editor_property('light_color', u.Color(*color, 255))
        light.set_editor_property('cast_shadows', name == 'Merchant')

    # Older cooked candidates can leave their geometry in the authoring BP.
    # Those children would otherwise light up again during propagation.
    stale = [handle for name, handle in existing.items()
             if name.startswith('Lodge') and name not in expected]
    if stale:
        subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
        subsystem.delete_subobjects(root, stale, bp)
        assert all(name in expected or not name.startswith('Lodge') for name in handles())


def declare_source():
    return '''
for _lodge_function in ('RglShowLodge3745', 'RglHideLodge3745'):
    assert L.add_function_graph(bp, _lodge_function)
for _lodge_count in ('RglLodgeMeshCount3745', 'RglLodgeMaterialCount3745'):
    assert L.add_member_variable(bp, _lodge_count, L.get_basic_type_by_name('int')), _lodge_count
'''


def graph_source():
    meshes = {}
    surfaces = {}
    for spec in dressing():
        if spec.material:
            surfaces.setdefault(spec.material_path, []).append(spec.tag)
            continue
        meshes.setdefault(spec.path, []).append(spec.tag)
    return (f'_RGL_LODGE_ROOT_TAG = {ROOT_TAG!r}\n'
            f'_RGL_LODGE_MESHES = {meshes!r}\n_RGL_LODGE_SURFACES = {surfaces!r}\n'
            f'_RGL_LODGE_SHELL_SIZE = {sum(map(len, surfaces.values()))!r}\n'
            + Path(__file__).with_name('lodge_graph.py').read_text(encoding='utf-8'))
