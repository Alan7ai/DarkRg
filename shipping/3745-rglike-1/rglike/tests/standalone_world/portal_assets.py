"""Build and probe neutral portal fixtures inside the isolated QA project."""

from pathlib import Path
import sys
import unreal as u

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'ue_input')]
from author_input import Graph
from local_context import NeutralWorld
from make_maps import QA, check_project

FOLDER = '/Game/RglQA/Portal'
GATE = FOLDER + '/BP_PedestalPortalScrollEscape'
SPAWNER = FOLDER + '/BP_QAGateSpawner'
DATA = FOLDER + '/QA_GateData'
EDITOR = u.EditorAssetLibrary
BLUEPRINTS = u.BlueprintEditorLibrary


def blueprint(path):
    assert path in (GATE, SPAWNER)
    fresh = not EDITOR.does_asset_exist(path)
    asset = (BLUEPRINTS.create_blueprint_asset_with_parent(path, u.Actor)
             if fresh else EDITOR.load_asset(path))
    assert asset and asset.get_path_name().split('.')[0] == path
    return asset, fresh


def finish(asset):
    assert BLUEPRINTS.compile_blueprint(asset), asset.get_path_name()
    assert EDITOR.save_loaded_asset(asset, only_if_is_dirty=False), asset.get_path_name()
    klass = BLUEPRINTS.generated_class(asset)
    assert klass
    return klass


def gate_class():
    asset, fresh = blueprint(GATE)
    if not fresh:
        return BLUEPRINTS.generated_class(asset)

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    data = u.SubobjectDataBlueprintFunctionLibrary

    def find_root():
        handles = subs.k2_gather_subobject_data_for_blueprint(asset)
        return next(handle for handle in handles
                    if str(data.get_variable_name(data.get_data(handle))) == 'DefaultSceneRoot')

    def component(name, cls):
        params = u.AddNewSubobjectParams(parent_handle=find_root(), new_class=cls.static_class(),
                                         blueprint_context=asset)
        handle, error = subs.add_new_subobject(params)
        assert data.is_handle_valid(handle), (name, error)
        assert subs.rename_subobject(handle, u.Text(name)), name
        result = data.get_object_for_blueprint(data.get_data(handle), asset)
        assert isinstance(result, cls), name
        return result

    box = component('Box', u.BoxComponent)
    box.set_editor_property('mobility', u.ComponentMobility.MOVABLE)
    box.set_editor_property('can_ever_affect_navigation', False)
    box.set_box_extent(u.Vector(95, 95, 110), False)
    box.set_editor_property('generate_overlap_events', False)
    box.set_collision_profile_name('NoCollision', False)
    component('AbilitySystem', u.AbilitySystemComponent)
    assert BLUEPRINTS.add_member_variable(asset, 'QAOpened', BLUEPRINTS.get_basic_type_by_name('bool'))
    BLUEPRINTS.add_function_graph(asset, 'PortalOpen')
    graph = Graph(asset, 'PortalOpen')
    graph.set(graph.entry(), 'QAOpened', 'true')
    return finish(asset)


def spawner_class(gate):
    asset, fresh = blueprint(SPAWNER)
    if not fresh:
        return BLUEPRINTS.generated_class(asset)

    BLUEPRINTS.add_function_graph(asset, 'SpawnProps')
    graph = Graph(asset, 'SpawnProps')
    converter = graph.call('KismetSystemLibrary', 'Conv_SoftObjPathToSoftObjRef')
    pin, = BLUEPRINTS.list_output_pins(converter)
    kind = pin.get_pin_type()
    graph.editor.remove_nodes([converter])
    for name in ('InPropsData', 'InLootDropGroupData'):
        graph.editor.add_graph_input_parameter(name, kind)
    graph.editor.add_graph_input_parameter('bInPreview', BLUEPRINTS.get_basic_type_by_name('bool'))
    graph.editor.add_graph_output_parameter('ReturnValue', BLUEPRINTS.get_object_reference_type(u.Actor))

    result = next(node for node in graph.editor.list_all_nodes() if isinstance(node, u.K2Node_FunctionResult))
    owner = graph.actor_self()
    transform = graph.value('Actor', 'GetTransform', self=owner)
    begin = graph.call('GameplayStatics', 'BeginDeferredActorSpawnFromClass',
                       ActorClass=gate.get_path_name(), SpawnTransform=transform,
                       CollisionHandlingOverride='AlwaysSpawn', Owner=owner)
    spawned = graph.call('GameplayStatics', 'FinishSpawningActor', Actor=(begin, 'ReturnValue'),
                         SpawnTransform=transform)
    flow = graph.after(graph.after(graph.entry(), begin), spawned)
    graph.after(flow, result)
    graph.wire(result, 'ReturnValue', (spawned, 'ReturnValue'))
    return finish(asset)


def data_asset():
    if EDITOR.does_asset_exist(DATA):
        asset = EDITOR.load_asset(DATA)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property('data_asset_class', u.PrimaryAssetLabel)
        asset = u.AssetToolsHelpers.get_asset_tools().create_asset(
            DATA.rsplit('/', 1)[1], FOLDER, u.PrimaryAssetLabel, factory)
        assert asset and EDITOR.save_loaded_asset(asset, only_if_is_dirty=False)
    assert isinstance(asset, u.PrimaryAssetLabel) and asset.get_path_name().split('.')[0] == DATA
    return asset


def verify(spawner_type, label):
    scene = NeutralWorld(QA)
    try:
        asset_id = scene.system.call_method('GetPrimaryAssetIdFromSoftObjectReference', (label,))
        assert scene.system.call_method('IsValidPrimaryAssetId', (asset_id,)), asset_id
        assert scene.system.call_method('Conv_PrimaryAssetIdToString', (asset_id,)) == 'PrimaryAssetLabel:QA_GateData'

        location = u.Vector(215, 409, 104)
        rotation = u.Rotator(yaw=31)
        spawner = scene.actors.spawn_actor_from_class(spawner_type, location, rotation, transient=True)
        assert spawner and spawner.has_authority()
        scene.spawned.append(spawner)
        gate = spawner.call_method('SpawnProps', (label, None, False))
        assert gate and gate.has_authority()
        scene.spawned.append(gate)
        assert gate.get_class().get_name() == 'BP_PedestalPortalScrollEscape_C'
        assert gate.get_owner() == spawner and gate.get_level() == spawner.get_level()
        assert gate.get_actor_location().equals(location)
        assert abs(gate.get_actor_rotation().yaw - rotation.yaw) < .01

        box, = gate.get_components_by_class(u.BoxComponent)
        assert box.get_name() == 'Box'
        assert box.get_editor_property('mobility') == u.ComponentMobility.MOVABLE
        assert box.get_unscaled_box_extent().equals(u.Vector(95, 95, 110))
        asc, = gate.get_components_by_class(u.AbilitySystemComponent)
        abilities = u.get_default_object(u.load_class(None, '/Script/GameplayAbilities.AbilitySystemBlueprintLibrary'))
        assert abilities.call_method('GetAbilitySystemComponent', (gate,)) == asc
        assert not gate.get_editor_property('QAOpened')
        assert str(box.get_collision_profile_name()) == 'NoCollision'
        assert not box.get_editor_property('generate_overlap_events')
        gate.call_method('PortalOpen', ())
        assert gate.get_editor_property('QAOpened')
        assert str(box.get_collision_profile_name()) == 'NoCollision'

        # Component geometry queries are available before BeginPlay. They do
        # not imply that this non-playing world dispatches overlap delegates.
        pawn = scene.spawn(u.Character, 104)
        pawn.set_actor_location(location, False, True)
        capsule = pawn.get_editor_property('capsule_component')
        capsule.set_collision_profile_name('Pawn', False)
        capsule.call_method('SetGenerateOverlapEvents', (True,))
        box.call_method('SetGenerateOverlapEvents', (True,))
        box.set_collision_profile_name('Aura', True)
        assert str(box.get_collision_profile_name()) == 'Aura'
        assert box.call_method('K2_IsQueryCollisionEnabled', ())
        queries = [u.ObjectTypeQuery.ECC_PAWN]
        for shift, intersects in ((0, True), (500, False)):
            pose = u.Transform(location=location + u.Vector(shift, 0, 0))
            nearby = u.SystemLibrary.component_overlap_components(box, pose, queries, u.CapsuleComponent, [gate]) or ()
            assert (capsule in nearby) == intersects, (shift, nearby)
        u.log('QA portal verified: exact shape and owner, positive and negative geometry, valid PrimaryAssetId.')
    finally:
        scene.close()


def main():
    content = check_project()
    local = content / 'RglQA' / 'Portal'
    assert local.resolve() == local and local.is_relative_to(QA / 'Content')
    gate = gate_class()
    verify(spawner_class(gate), data_asset())
    assert {path.stem for path in local.glob('*.uasset')} == {path.rsplit('/', 1)[1] for path in (GATE, SPAWNER, DATA)}


if __name__ == '__main__':
    main()
