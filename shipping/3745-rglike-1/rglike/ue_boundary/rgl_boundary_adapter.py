"""Editor-only entry points for the independent RGL manager's perimeter."""

from pathlib import Path

if __package__:
    from . import rgl_ruins_gate as vault
else:
    import rgl_ruins_gate as vault


# Each inner face is on its cell seam. The tangential overlap closes the
# corners without introducing a collider inside the rest of the room.
WALLS = {
    "RglBoundaryWest": ((-1640, 0, 1200), (40, 1680, 3600)),
    "RglBoundaryEast": ((1640, 0, 1200), (40, 1680, 3600)),
    "RglBoundarySouth": ((0, -1640, 1200), (1680, 40, 3600)),
    "RglBoundaryNorth": ((0, 1640, 1200), (1680, 40, 3600)),
}


def ensure_wall_components(u, blueprint):
    """Install inert room safety components before compiling manager signatures."""
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    library = u.SubobjectDataBlueprintFunctionLibrary

    def handles_by_name():
        handles = subsystem.k2_gather_subobject_data_for_blueprint(blueprint)
        return {str(library.get_variable_name(library.get_data(handle))): handle for handle in handles}

    def add_component(parent, component_class, name):
        params = u.AddNewSubobjectParams(
            parent_handle=parent, new_class=component_class.static_class(), blueprint_context=blueprint,
        )
        handle, error = subsystem.add_new_subobject(params)
        assert library.is_handle_valid(handle), f"Cannot add {name} to RGL manager: {error}"
        assert subsystem.rename_subobject(handle, u.Text(name)), f"Cannot name RGL component {name}"

    handles = handles_by_name()
    roots = [handle for handle in handles.values() if library.is_root_component(library.get_data(handle))]
    assert len(roots) == 1, "RGL manager must have one scene root"
    root = roots[0]
    if library.is_default_scene_root(library.get_data(root)):
        # Keep the scene root outside the four walls so moving a wall cannot
        # move the host or any other wall.
        add_component(root, u.SceneComponent, "RglBoundaryRoot")
        handles = handles_by_name()
        root = handles["RglBoundaryRoot"]
        if not library.is_root_component(library.get_data(root)):
            assert subsystem.make_new_scene_root(handles["DefaultSceneRoot"], root, blueprint)
            handles = handles_by_name()
            root = handles["RglBoundaryRoot"]
        assert library.is_root_component(library.get_data(root)), "RGL boundary root was not installed"

    boxes = {name: extent for name, (_, extent) in WALLS.items()}
    boxes["RglVaultGateBody"] = vault.BLOCK_HALF_EXTENT
    for name, extent in boxes.items():
        if name not in handles:
            add_component(root, u.BoxComponent, name)
            handles = handles_by_name()
            root = next(handle for handle in handles.values() if library.is_root_component(library.get_data(handle)))
        data = library.get_data(handles[name])
        component = library.get_object_for_blueprint(data, blueprint)
        assert isinstance(component, u.BoxComponent), f"Unexpected RGL wall component {name}"
        assert not library.is_root_component(data), f"RGL wall {name} cannot be the manager root"
        component.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        component.set_editor_property("can_ever_affect_navigation", False)
        component.set_box_extent(u.Vector(*extent), False)
        component.set_collision_profile_name("NoCollision", False)
        component.set_editor_property("generate_overlap_events", False)
        component.set_hidden_in_game(True, False)

    mesh_name = "RglVaultGateMesh"
    if mesh_name not in handles:
        add_component(root, u.SkeletalMeshComponent, mesh_name)
        handles = handles_by_name()
    data = library.get_data(handles[mesh_name])
    mesh = library.get_object_for_blueprint(data, blueprint)
    assert isinstance(mesh, u.SkeletalMeshComponent) and not library.is_root_component(data)
    mesh.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    mesh.set_editor_property("can_ever_affect_navigation", False)
    mesh.set_collision_profile_name("NoCollision", False)
    mesh.set_editor_property("generate_overlap_events", False)
    mesh.set_visibility(False, False)


def declare_source():
    return (
        f"\n_RGL_BOUNDARY_WALLS = {WALLS!r}\n"
        f"_RGL_VAULT_GATES = {vault.RUINS_GATES!r}\n"
        f"_RGL_VAULT_MESH = {vault.STONE_MESH!r}\n"
        f"_RGL_VAULT_BLOCK_HEIGHT = {vault.BLOCK_HEIGHT!r}\n"
        f"_RGL_VAULT_BLOCK_HALF_EXTENT = {vault.BLOCK_HALF_EXTENT!r}\n"
        f"_RGL_VAULT_MATCH_RADIUS = {vault.MATCH_RADIUS!r}\n"
        + Path(__file__).with_name("rgl_boundary_declarations.py").read_text(encoding="utf-8")
    )


def graph_source():
    return Path(__file__).with_name("rgl_boundary_graph.py").read_text(encoding="utf-8")
