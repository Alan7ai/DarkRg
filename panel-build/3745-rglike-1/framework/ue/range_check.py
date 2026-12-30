"""Exercise the authored predicate with serialized client plans in the editor."""
import unreal as u

def set_field(obj,key,value):
    system=u.get_default_object(u.load_class(None,"/Script/Engine.KismetSystemLibrary"))
    kind={bool:'Bool',int:'Int'}.get(type(value),'Object')
    system.call_method('Set'+kind+'PropertyByName',(obj,key,value))
    assert obj.get_editor_property(key)==value,key

def verify_respawn_delay(graph):
    """Read back the saved shared host, including both execution edges."""
    lib = u.BlueprintEditorLibrary
    def named(node, key, output=False):
        pins = lib.list_output_pins(node) if output else lib.list_input_pins(node)
        result, = [p for p in pins if str(p.get_pin_name()) == key]
        return result
    def linked(pin):
        target, = pin.list_connected_pins()
        return target.get_owning_node()
    def title(node):
        return ''.join(str(lib.get_node_title(node)).lower().split())
    begin = graph.find_event_node('ReceiveBeginPlay')
    setter = linked(named(begin, 'then', True))
    assert 'setdoublepropertybyname' in title(setter), title(setter)
    assert str(named(setter, 'PropertyName').get_pin_value()) == 'RespawnDelaySeconds'
    assert float(str(named(setter, 'Value').get_pin_value())) == 9999.0
    get_mode = linked(named(setter, 'Object'))
    assert 'getgamemode' in title(get_mode), title(get_mode)
    gate = linked(named(setter, 'then', True))
    assert str(named(gate, 'SlotName').get_pin_value()) == 'DNDRoundPlan3744'
    u.log('DarkRg tutorial respawn delay 9999 verified before ordinary/Rogue-Like routing')


def verify_native_float(actor):
    # The editor has no game-specific GameMode. Exercise the same reflected
    # double-to-float setter on a transient native float and restore its value.
    system = u.get_default_object(u.load_class(None, '/Script/Engine.KismetSystemLibrary'))
    before = actor.get_editor_property('InitialLifeSpan')
    try:
        system.call_method('SetDoublePropertyByName', (actor, 'InitialLifeSpan', 9999.0))
        assert actor.get_editor_property('InitialLifeSpan') == 9999.0
    finally:
        system.call_method('SetDoublePropertyByName', (actor, 'InitialLifeSpan', before))
    assert actor.get_editor_property('InitialLifeSpan') == before


def verify_range(actors,manager,contents):
    kind=u.EditorAssetLibrary.load_blueprint_class('/Game/DNDLocal/Performance/BP_DNDIdleSleep')
    # Inspect the reloaded asset, not only the Python graph generator. Eight
    # ordered ownership arrays must each feed a native bulk set operation.
    bp=u.load_asset('/Game/DNDLocal/Performance/BP_DNDIdleSleep')
    graph=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,'EventGraph')
    assert graph and not graph.list_nodes_with_errors()
    verify_respawn_delay(graph)
    queues = [node for node in graph.list_all_nodes()
                   if 'queuespawnguardshield3745' in ''.join(str(u.BlueprintEditorLibrary.get_node_title(node)).split()).lower()]
    # Possession, producer notification, and the one bootstrap pass.
    assert len(queues) == 3, len(queues)
    for queue_node in queues:
        scope = {str(pin.get_pin_name()): pin for pin in u.BlueprintEditorLibrary.list_input_pins(queue_node)}
        assert all(scope[key].list_connected_pins() for key in ('execute','Subject','self'))
    bulk=[]
    for node in graph.list_all_nodes():
        inputs={str(p.get_pin_name()):p for p in u.BlueprintEditorLibrary.list_input_pins(node)}
        if 'NewItems' not in inputs or 'TargetSet' not in inputs:
            continue
        assert inputs['execute'].list_connected_pins()
        key,=inputs['TargetSet'].list_connected_pins()
        items,=inputs['NewItems'].list_connected_pins()
        bulk.append((str(key.get_pin_name()),str(items.get_pin_name())))
    groups=('Controller','CrowdFollowing','UpdateRate','Brain','Movement','Animation','Sight','Steering')
    assert sorted(bulk)==sorted(('RangeIndex'+k,'Kept'+k) for k in groups),bulk
    controller=actors.spawn_actor_from_class(kind,u.Vector(0,0,0),transient=True)
    expected=[int(line.split('|')[17]) for line in contents[4:54]]
    assert list(manager.get_editor_property('PlanRoomOwners3744'))==expected
    def field(key):
        return controller.get_editor_property('Range'+key+'3744')
    def probe(a,b,far,ready=True):
        controller.call_method('ProbeRange3744',(u.Vector(*a),u.Vector(*b)))
        assert field('Ready')==ready and field('Far')==far,(a,b,field('Ready'),field('Far'),field('Player'))
    try:
        verify_native_float(controller)
        set_field(controller,'RangeTransit3744',manager)
        for base in (0,25):
            set_field(manager,'Phase',6 if base else 0)
            set_field(manager,'PlanStreaming',bool(base))
            counts=[0,0]
            for i in range(25):
                x,y=(i%5-2)*3200,(i//5-2)*3200
                for dx,dy in [(1,0),(0,1)]:
                    if i%5+dx>=5 or i//5+dy>=5:continue
                    same=expected[base+i]==expected[base+i+dx+5*dy]
                    counts[int(same)]+=1
                    start=(x+1000*dx,y+1000*dy,0)
                    for gap in (800,801,1200,1600,1601):
                        other=(start[0]+dx*gap,start[1]+dy*gap,0)
                        probe(start,other,gap>(1600 if same else 800))
                    probe(other,start,True)
                    assert field('Floor')==base
            assert counts[0] and counts[1],counts
            probe((0,0,0),(0,0,1600),False)
            probe((0,0,0),(0,0,1601),True)
            probe((7900,0,0),(8900,0,0),True)
            probe((-8000,0,0),(-7000,0,0),False)
        set_field(manager,'Phase',14)
        probe((0,0,0),(0,0,1601),True,False)
        probe((0,0,0),(0,0,1600),False,False)
        probe((-1700,0,0),(-900,0,0),False,False)
        probe((-1700,0,0),(-899,0,0),True,False)
        # Losing the manager must not retain the previous floor's cross-cell radius.
        set_field(controller,'RangeTransit3744',None)
        probe((-2200,0,0),(-1000,0,0),True,False)
    finally:
        set_field(manager,'PlanStreaming',False)
        set_field(manager,'Phase',0)
        actors.destroy_actor(controller)

