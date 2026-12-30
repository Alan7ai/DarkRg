"""Build an enclosed, mode-local waiting platform and the manager bindings."""

from pathlib import Path

ASSET = '/Game/DNDLocal/LowerFloor/BP_DNDRglHold3745'
PLATFORM = (-18000, 0, 2400)
FLOOR_HALF_WIDTH = 288
WALL_OFFSET = 264
WALL_THICKNESS = 24
WALL_HEIGHT = 600


def _vector(coords):
    return '(' + ','.join(f'{axis}={coord}' for axis, coord in zip('XYZ', coords)) + ')'


def author(u):
    """Create only the locally authored shell. It has no tick, AI or input."""
    editor = u.EditorAssetLibrary
    blueprints = u.BlueprintEditorLibrary
    saved = editor.does_asset_exist(ASSET)
    bp = editor.load_asset(ASSET) if saved else blueprints.create_blueprint_asset_with_parent(ASSET, u.Actor)
    assert bp, ASSET
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    library = u.SubobjectDataBlueprintFunctionLibrary

    def handles():
        all_handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
        return {str(library.get_variable_name(library.get_data(handle))): handle for handle in all_handles}

    def add(name, kind, parent):
        params = u.AddNewSubobjectParams(parent_handle=parent, new_class=kind.static_class(), blueprint_context=bp)
        handle, error = subsystem.add_new_subobject(params)
        assert library.is_handle_valid(handle), (name, error)
        assert subsystem.rename_subobject(handle, u.Text(name)), name
        return handles()[name]

    def component(handle):
        return library.get_object_for_blueprint(library.get_data(handle), bp)

    nodes = handles()
    root = nodes.get('HoldRoot')
    if root is None:
        default_root = nodes['DefaultSceneRoot']
        root = add('HoldRoot', u.SceneComponent, default_root)
        if not library.is_root_component(library.get_data(root)):
            assert subsystem.make_new_scene_root(default_root, root, bp)
            root = handles()['HoldRoot']
    assert library.is_root_component(library.get_data(root))
    component(root).set_editor_property('mobility', u.ComponentMobility.STATIC)

    x, w, t, height = WALL_OFFSET, FLOOR_HALF_WIDTH, WALL_THICKNESS, WALL_HEIGHT
    boxes = {
        'HoldFloor': ((0, 0, -24), (w, w, 24)),
        'HoldEast': ((x, 0, height / 2), (t, w, height / 2)),
        'HoldWest': ((-x, 0, height / 2), (t, w, height / 2)),
        'HoldNorth': ((0, x, height / 2), (w, t, height / 2)),
        'HoldSouth': ((0, -x, height / 2), (w, t, height / 2)),
    }
    for name, (location, extent) in boxes.items():
        handle = handles().get(name)
        box = component(add(name, u.BoxComponent, root) if handle is None else handle)
        assert isinstance(box, u.BoxComponent), name
        box.set_editor_property('mobility', u.ComponentMobility.STATIC)
        box.set_editor_property('relative_location', u.Vector(*location))
        box.set_editor_property('can_ever_affect_navigation', False)
        box.set_box_extent(u.Vector(*extent), False)
        box.set_editor_property('generate_overlap_events',False)
        box.set_collision_profile_name('BlockAll', False)
        box.set_hidden_in_game(True, False)
    from shop import lodge
    lodge.author(u, bp, root, add, component, handles)
    assert blueprints.compile_blueprint(bp)
    assert editor.save_loaded_asset(bp)
    return blueprints.generated_class(bp)


def declare_source():
    return f'''
_RGL_HOLD_CLASS = u.EditorAssetLibrary.load_blueprint_class({ASSET!r})
assert _RGL_HOLD_CLASS
for _name, _type in (("RglHoldFloor3745", L.get_object_reference_type(u.Actor)),
                     ("RglHoldLocation3745", L.get_struct_type(u.Vector.static_struct())),
                     ("RglHoldRotation3745", L.get_struct_type(u.Rotator.static_struct())),
                     ("RglOnHold3745", L.get_basic_type_by_name("bool"))):
    assert L.add_member_variable(bp, _name, _type), _name
for _name in ("RglPrepareHold3745", "RglEnterHold3745"):
    L.add_function_graph(bp, _name)
    _editor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, _name)
    _editor.add_graph_input_parameter("Pawn", L.get_object_reference_type(u.Pawn))
    if _name == "RglEnterHold3745":
        _editor.add_graph_input_parameter("Controller", L.get_object_reference_type(u.PlayerController))
'''


def graph_source():
    return ('\n_RGL_HOLD_POSITION = ' + repr(_vector(PLATFORM)) + '\n' +
            Path(__file__).with_name('holding_platform_graph.py').read_text(encoding='utf-8'))
