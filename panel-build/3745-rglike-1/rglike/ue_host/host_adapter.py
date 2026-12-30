"""Route the offline Ruins host to its mode's gameplay actor at BeginPlay."""

import json
from pathlib import Path


_FORMAT = json.loads((Path(__file__).resolve().parents[1] / 'core' / 'format.json').read_text(encoding='utf-8'))
GATE_SLOT = 'DNDRoundPlan3744'
GATE_TAG = _FORMAT['mode']
PLAN_SLOT = _FORMAT['name']
PLAN_TAG = _FORMAT['magic']
_STAGE_ROWS = len(_FORMAT['stage']) + _FORMAT['slots'] * (
    len(_FORMAT['room']) + _FORMAT['rewardBanks'] * len(_FORMAT['reward']))
PLAN_ROWS = len(_FORMAT['header']) + _FORMAT['stages'] * _STAGE_ROWS
ERROR_SLOT = 'DNDRglHostFault3745'
RECORD_CLASS = '/Game/DNDLocal/LowerFloor/BP_CryptTransitRecord'
MANAGER_CLASS = '/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745'


def adapt_start(source):
    def replace(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f'Unexpected Ruins bootstrap anchor {anchor!r}')
        source = source.replace(anchor, replacement)

    replace("graph = ue.BlueprintGraphEditor.get_graph_editor_by_name(owner, 'EventGraph')",
            "rgl_declare_host(ue, owner)\n"
            "graph = ue.BlueprintGraphEditor.get_graph_editor_by_name(owner, 'EventGraph')")
    anchor = "for name in ('BP_DNDTransit3723', 'BP_DNDStairs3723', 'BP_DNDPortals3723', 'BP_DNDFloorCounts3723'):"
    replace(anchor,
            'then = rgl_route_host(ue, graph, then, transform, pin, connect)\n' + anchor)
    return source


def declare_host(ue, owner):
    library = ue.BlueprintEditorLibrary
    record_class = ue.EditorAssetLibrary.load_blueprint_class(RECORD_CLASS)
    assert record_class, RECORD_CLASS
    record_type = library.get_object_reference_type(record_class)
    for name in ('RglGateRecord3745', 'RglPlanRecord3745'):
        assert library.add_member_variable(owner, name, record_type), name
    assert library.compile_blueprint(owner)


def route_host(ue, graph, start, transform, pin, connect):
    """Connect both startup paths and return their ordinary-only continuation."""
    library = ue.BlueprintEditorLibrary
    record_class = ue.EditorAssetLibrary.load_blueprint_class(RECORD_CLASS)
    manager = ue.EditorAssetLibrary.load_blueprint_class(MANAGER_CLASS)
    assert record_class and manager, (RECORD_CLASS, MANAGER_CLASS)

    def wire(node, name, data):
        target = pin(node, name)
        if isinstance(data, tuple):
            connect(pin(*data, output=True), target)
        else:
            assert target.set_pin_value(data), (name, data)

    def call(owner_name, function, **arguments):
        node = graph.add_call_function_node(f'/Script/Engine.{owner_name}:{function}')
        assert node, (owner_name, function)
        for name, data in arguments.items():
            wire(node, name, data)
        return node

    def value(owner_name, function, **arguments):
        return call(owner_name, function, **arguments), 'ReturnValue'

    def after(source, node):
        connect(source, pin(node, 'execute'))
        return pin(node, 'then', True)

    def branch(source, test):
        node = graph.add_branch_node()
        wire(node, 'Condition', test)
        yes = after(source, node)
        return yes, pin(node, 'else', True)

    def equal(a, b):
        return value('KismetStringLibrary', 'EqualEqual_StrStr', A=a, B=b)

    def valid(obj):
        return value('KismetSystemLibrary', 'IsValid', Object=obj)

    def row_count(rows, comparison, size):
        count = value('KismetArrayLibrary', 'Array_Length', TargetArray=rows)
        return value('KismetMathLibrary', comparison, A=count, B=str(size))

    def item(rows, index):
        return call('KismetArrayLibrary', 'Array_Get', TargetArray=rows, Index=str(index)), 'Item'

    def load(source, slot, member):
        read = call('GameplayStatics', 'LoadGameFromSlot', SlotName=slot, UserIndex='0')
        exists, missing = branch(after(source, read), valid((read, 'ReturnValue')))
        assign = call('KismetSystemLibrary', 'SetObjectPropertyByName',
                      Object=self_ref, PropertyName=member, Value=(read, 'ReturnValue'))
        record = graph.add_get_member_variable_node(member), member
        assigned, wrong_type = branch(after(exists, assign), valid(record))
        rows = graph.add_get_member_variable_node('Events', record_class.get_path_name())
        wire(rows, 'self', record)
        return assigned, (rows, 'Events'), (missing, wrong_type), record

    # The stock bootstrap uses this same Blueprint action for its receiver.
    actions = [name for name in graph.list_available_nodes([])
               if str(name).lower().rsplit('|', 1)[-1]
               in ('getareferencetoself', 'self-reference', 'selfreference')]
    assert len(actions) == 1, actions
    reference = graph.create_node_from_name(actions[0], ue.Vector2D(0, 0), [])
    self_pin, = library.list_output_pins(reference)
    self_ref = reference, str(self_pin.get_pin_name())

    # This player build uses the tutorial world for both routes. Its native
    # respawn can otherwise fire while the dead pawn is still falling. Change
    # only the world's delay, once per BeginPlay, before the two routes split.
    # The engine setter accepts a native float and ignores missing properties.
    start = after(start, call('KismetSystemLibrary', 'SetDoublePropertyByName',
                              Object=value('GameplayStatics', 'GetGameMode'),
                              PropertyName='RespawnDelaySeconds', Value='9999.0'))
    gate_ready, gate, legacy, gate_record = load(start, GATE_SLOT, 'RglGateRecord3745')
    has_header, empty = branch(gate_ready, row_count(gate, 'GreaterEqual_IntInt', 1))
    rgl, ordinary = branch(has_header, equal(item(gate, 0), GATE_TAG))
    ordinary_join = graph.add_branch_node()
    wire(ordinary_join, 'Condition', 'true')
    for source in (*legacy, empty, ordinary):
        after(source, ordinary_join)

    # This actor manages distance-based suspension for ordinary Ruins. The
    # new mode owns enemies only inside its current room and keeps their AI live.
    rgl = after(rgl, call('Actor', 'SetActorTickEnabled', bEnabled='false'))
    rgl, bad_gate_size = branch(rgl, row_count(gate, 'GreaterEqual_IntInt', 4))
    ready, plan, missing_plan, _ = load(rgl, PLAN_SLOT, 'RglPlanRecord3745')
    ready, bad_plan_size = branch(ready, row_count(plan, 'EqualEqual_IntInt', PLAN_ROWS))
    ready, bad_plan_tag = branch(ready, equal(item(plan, 0), PLAN_TAG))
    failures = [bad_gate_size, *missing_plan, bad_plan_size, bad_plan_tag]
    for index in (1, 2, 3):
        same, unequal = branch(ready, equal(item(gate, index), item(plan, index)))
        empty, ready = branch(same, equal(item(gate, index), ''))
        failures.extend((unequal, empty))

    # A streaming room may already be the world's current level. Keep the
    # director in the persistent host's level when that first room retires.
    spawn = call('GameplayStatics', 'BeginDeferredActorSpawnFromClass', Owner=self_ref,
                 ActorClass=manager.get_path_name(), CollisionHandlingOverride='AlwaysSpawn',
                 SpawnTransform=(transform, 'ReturnValue'))
    spawned, spawn_failed = branch(after(ready, spawn), valid((spawn, 'ReturnValue')))
    finish = call('GameplayStatics', 'FinishSpawningActor',
                  Actor=(spawn, 'ReturnValue'), SpawnTransform=(transform, 'ReturnValue'))
    _, finish_failed = branch(after(spawned, finish), valid((finish, 'ReturnValue')))
    failures.extend((spawn_failed, finish_failed))

    # PrintString may be suppressed in the shipping client. Save a copy of the
    # bound gate to a separate slot so the controller can report the failure.
    fault = call('GameplayStatics', 'SaveGameToSlot',
                 SaveGameObject=gate_record, SlotName=ERROR_SLOT, UserIndex='0')
    for failure in failures:
        after(failure, fault)
    after(pin(fault, 'then', True), call('KismetSystemLibrary', 'PrintString',
          InString='Roguelike startup failed to verify or activate this run.',
          bPrintToScreen='true', bPrintToLog='true', Duration='8'))
    return pin(ordinary_join, 'then', True)
