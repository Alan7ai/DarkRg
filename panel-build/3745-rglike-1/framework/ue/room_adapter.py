"""Versioned bridge from the last generated local manager to shared room graphs.

This adapter operates on our own archived Python author source. It does not
edit the original project or execute the previous chain of author scripts.
"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "research/evidence/3743-before-framework-6268e1a4/room_graph_source.py"
PIN = "a4ca980d7a552957517dde1261163a51e9133b4392edfac8ec1720c165caea5b"


def floor_captions(campaign):
    """Resolve the two supported plan windows from the campaign's route.

    Entry and successful extraction already have native presentation. Only
    transitions that keep the current world and pawn need a room caption.
    """
    floors = {floor["id"]: floor for floor in campaign["floors"]}
    current = campaign["entry"]
    order = {current: 1}
    captions = {}
    while floors[current]["transit"]:
        current = floors[current]["transit"]["target"]
        if current in order:
            raise ValueError("cycle in transit route")
        number = len(order) + 1
        order[current] = number
        ordinal = "零一二三四五六七八九十"[number] if number <= 10 else str(number)
        captions[current] = f"正在进入第{ordinal}层…"
    return captions


def generate(seconds=30):
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != PIN:
        raise RuntimeError("3743 manager changed. Recheck adapter boundaries before authoring.")
    original = SOURCE.read_text(encoding="utf-8")
    lines = original.splitlines(keepends=True)
    if seconds != 30:
        raise ValueError("room-journal protocol expects a 30 second deadline")

    def span(first,last):
        return ''.join(lines[first-1:last])

    def indent(block):
        return ''.join('    '+line if line.strip() else line for line in block.splitlines(keepends=True))

    # Build both event graphs with the same clock, transaction and panel nodes.
    start = span(949,950) + span(974,1000)
    start = start.replace("OwningPlayer=controller","OwningPlayer=room_controller")
    start = start.replace('Object=receiver, PropertyName="Clock"', 'Object=room_manager, PropertyName="Clock"')
    start = start.replace('ready = store(ready, "CourierRoomSeconds", now())',
                          'ready = store(ready, "CourierRoomSeconds", now())\nready = store(ready, "RoomJournalSlot", slot)')
    start = '''def begin_delivery(ready, room_controller, room_manager, slot, hud_class=hud_class, record_class=record_class):
    visit="2" if slot=="DNDCourierJournal3744Visit2" else "1"
    if visit=="1":
        ready=after(ready,g.add_set_member_variable_node("FirstCourierBox"))
    ready=store(ready,"NextFloorShown3745","false")
    ready=store(ready,"PlanVisit",visit)
''' + indent(start) + '''
    ready=store(ready,"PlanVisitSeal","DNDCourierSeal3744Visit"+visit)
    ready=store(ready,"PlanVisitSealed","false")
    ready=after(ready,call(L.generated_class(bp).get_path_name(),"OpenVisit3744"))
    return store(ready,"PlanVisitRetry","0")

'''
    tick = span(1205,1228)
    boundary="due, ticking = branch(counting, room_expired)"
    assert tick.count(boundary)==1
    tick=tick.replace(boundary, boundary+'''
due=after(due,call(L.generated_class(bp).get_path_name(),"CloseVisit3744"))''')
    tick = '''def show_next_floor(source):
    return after(source,call(L.generated_class(bp).get_path_name(),"ShowNextFloor3745"))

def update_delivery(counting):
    seconds = room_seconds_remaining()
''' + indent(tick) + '''    due,_=branch(due,get("CourierJournalExpired"))
    confirmed,poll=branch(due,get("PlanVisitSealed"))
    poll,_=branch(poll,value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=now(),B=get("PlanVisitRetry")))
    poll=store(poll,"PlanVisitRetry",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="0.5"))
    poll=after(poll,call(L.generated_class(bp).get_path_name(),"ReadRoomSeal3744"))
    sealed,unconfirmed=branch(poll,get("PlanVisitSealed"))
    delayed,waiting = branch(unconfirmed,value("KismetMathLibrary","GreaterEqual_DoubleDouble",
        A=now(),B=value("KismetMathLibrary","Add_DoubleDouble",A=get("Deadline"),B="3")))
    after(waiting,call(L.generated_class(bp).get_path_name(),"ShowRoomTime",Caption="正在封单"))
    after(delayed,call(L.generated_class(bp).get_path_name(),"ShowRoomTime",Caption="封单未确认"))
    sealed=store(sealed,"LoadTimeout",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="45"))
    return join(confirmed,sealed)

'''
    # The event graph accepts phase 16 only after the matching second seal.
    second = '''
terminal = join(has_box, no_box)
terminal = begin_delivery(terminal, get("OriginalController"), current_manager(), "DNDCourierJournal3744Visit2")
terminal = after(terminal, call("Actor", "SetActorTickInterval", TickInterval="0.05"))
after(terminal, call(manager_class, "StartCourierListener"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "TickCryptTransitCourier")
terminal, _ = branch(entry(), phase(14))
terminal, replacement = crypt_transit_identity(terminal)
replaced, _ = branch(replacement, value("KismetMathLibrary", "BooleanOR",
    A=valid(get("CourierListener")), B=get("NativeCourierSessionActive")))
replaced = after(replaced, call(manager_class, "StopCourierListener"))
after(replaced, call(manager_class, "CloseNativeCourierPanel", LeaveRoom="true"))
terminal = store(terminal, "CourierRoomSeconds", now())
closed, terminal = branch(terminal, value("KismetMathLibrary","GreaterEqual_DoubleDouble",
                                           A=now(), B=get("Deadline")))
live, restart = branch(terminal, valid(get("CourierListener")))
restart = after(restart, call(manager_class, "StartCourierListener"))
terminal = after(join(live, restart), call(manager_class, "RefreshNativeCourierPanel"))
due = update_delivery(join(closed, terminal))
due, _ = branch(due, get("CourierJournalExpired"))
due = store(due, "Phase", "16")
due = after(due, g.add_set_member_variable_node("ReceiverClock"))
due = after(due, call(manager_class,"ShowRoomTime", Caption="已封单"))
due = crypt_transit_note(due, "CryptTransitSealed", "visit-2")
after(due,call("Actor","SetActorTickInterval",TickInterval="0.20"))

'''
    # Boundaries refer to the pinned file above. The room's listener validates
    # the actual level and courier before invoking the common room-open flow.
    fields = '''
    "PlanRecord": L.get_object_reference_type(record_class),
    "NextFloorShown3745": L.get_basic_type_by_name("bool"),
    "InfernoActive3745": L.get_basic_type_by_name("bool"),
    "PreviousFloor3745": L.get_array_type(L.get_object_reference_type(u.LevelStreamingDynamic)),
    "PreviousPending3745": L.get_basic_type_by_name("bool"),
    "PlanSealRecord": L.get_object_reference_type(record_class),
    "PlanVisit": L.get_basic_type_by_name("string"),
    "PlanVisitOpen": L.get_basic_type_by_name("string"),
    "PlanVisitSeal": L.get_basic_type_by_name("string"),
    "PlanVisitSealed": L.get_basic_type_by_name("bool"),
    "PlanVisitRetry": L.get_basic_type_by_name("real"),
    "PlanSpawnCell": L.get_basic_type_by_name("int"),
    "PlanRetries": L.get_basic_type_by_name("int"),
    "PlanNeighbors": L.get_basic_type_by_name("string"),
    "PlanRedNames": L.get_array_type(L.get_basic_type_by_name("string")),
    "PlanRoomOwners3744": L.get_array_type(L.get_basic_type_by_name("int")),
    "PlanHallway3744": L.get_basic_type_by_name("bool"),
    "PlanHallwayCenter3744": L.get_struct_type(u.Vector.static_struct()),
    "PlanEscapeStairs": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "PlanLevelOwned": L.get_basic_type_by_name("bool"),
    **{k:L.get_basic_type_by_name("bool") for k in ("PlanReady","PlanCellValid","PlanStreaming","PlanDoorValid")},
    **{k:L.get_array_type(L.get_basic_type_by_name("string")) for k in ("PlanFields","PlanCellFields","PlanDoors","PlanDoorFields")},
    **{k:L.get_basic_type_by_name("int") for k in ("PlanDoorCount","PlanFirst","PlanSecond","PlanDoorX","PlanDoorY","PlanDoorZ")},
    **{k:L.get_basic_type_by_name("string") for k in ("PlanFirstMarker","PlanSecondMarker")},
    **{k:L.get_basic_type_by_name("string") for k in ("PlanMatch","PlanGeneration","PlanDigest","PlanInstance",
         "PlanA","PlanD","PlanS","PlanMap","PlanColor","PlanMarker","PlanMarkerLayer","PlanSpawn","PlanDown",
         "PlanMarkerClass","PlanSpawnLayer","PlanNav","ActivePlanDigest")},
    **{k:L.get_basic_type_by_name("int") for k in ("PlanX","PlanY","PlanZ","PlanYaw","PlanBoss","PlanMonster","PlanChest","PlanIndex")},
'''
    graphs = '''
L.add_function_graph(bp,"ReadRoundPlan3744")
L.add_function_graph(bp,"ShowNextFloor3745")
L.add_function_graph(bp,"ReadRoomSeal3744")
L.add_function_graph(bp,"OpenVisit3744")
L.add_function_graph(bp,"CloseVisit3744")
L.add_function_graph(bp,"IndexPlan3744")
L.add_function_graph(bp,"CheckPlanOwner3744")
u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckPlanOwner3744").add_graph_input_parameter("Candidate", L.get_object_reference_type(u.Actor))
for proc in ("SelectPlanCell3744","StreamPlanCell3744","RefreshPlanPortal3744"):
    L.add_function_graph(bp,proc)
    plan_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,proc)
    plan_graph.add_graph_input_parameter("CellIndex", L.get_basic_type_by_name("int"))
L.add_function_graph(bp,"SelectPlanDoor3744")
u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"SelectPlanDoor3744").add_graph_input_parameter("DoorIndex", L.get_basic_type_by_name("int"))
for proc in ("BeginPlanStreaming3744","EndPlanStreaming3744","RefreshPlanDoors3744"):
    L.add_function_graph(bp,proc)
'''
    campaign = json.loads((ROOT / "framework/layout/campaign-three.json").read_text(encoding="utf-8"))
    captions = floor_captions(campaign)
    # The same window selector loads the validated plan in ReadRoundPlan3744.
    # First-room landing may poll for many frames. Change the existing clock
    # only once per visit, so a later failed landing keeps its retry message.
    next_floor = f'''
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ShowNextFloor3745")
_,show = branch(entry(),get("NextFloorShown3745"))
show,_ = branch(show,get("PlanVisitSealed"))
show,_ = branch(show,get("PlanReady"))
show = store(show,"NextFloorShown3745","true")
lower,opening = branch(show,get("InfernoActive3745"))
after(opening,call(L.generated_class(bp).get_path_name(),"ShowRoomTime",Caption={captions["crypt"]!r}))
after(lower,call(L.generated_class(bp).get_path_name(),"ShowRoomTime",Caption={captions["inferno"]!r}))
'''
    edits = {
        (261,262):"",
        (618,618):span(618,618)+'    "RoomJournalSlot": L.get_basic_type_by_name("string"),\n',
        (635,635):fields+span(635,635),
        (642,642):graphs+span(642,642),
        (949,950):start,
        (974,1000):'ready = begin_delivery(ready, controller, receiver, "DNDCourierJournal3740")\n',
        (1029,1031):'    received, _ = branch(received, value("KismetMathLibrary", "Less_DoubleDouble", A=now(), B=get("Deadline")))\n',
        (1072,1074):'counting = store(counting, "CourierRoomSeconds", now())\n',
        (1198,1198):"",
        (1205,1228):tick + 'due = update_delivery(counting)\ndue, _ = branch(due, get("CourierJournalExpired"))\n',
        (1232,1232):'',
        (1238,1238):span(1238,1238)+'due = show_next_floor(due)\n',
        (1972,1973):'source, _ = branch(source, value("KismetMathLibrary","Less_DoubleDouble", A=now(), B=get("Deadline")))\nsource = store(source, "CourierRoomSeconds", now())\n',
        (2026,2026):span(2026,2026)+next_floor,
        (3038,3038):span(3038,3038).replace('"DNDCourierJournal3740"', 'get("RoomJournalSlot")'),
        (3021,3021):span(3021,3021)+'''    ("PlanMatch", get("PlanMatch")),
    ("PlanGeneration", get("PlanGeneration")),
    ("PlanDigest", get("PlanDigest")),
    ("PlanVisit", get("PlanVisit")),
''',
        (3139,3140):'bind_clock = after(bind_clock, call(widget_api, "SetVisibility", self=get("ReceiverClock"), InVisibility="HitTestInvisible"))\n',
        (5196,5231):second,
        (5735,5735):Path(__file__).with_name('plan_graph.py').read_text(encoding='utf-8')+'\n'+span(5735,5735),
    }
    from floor_adapter import adapt
    adapt(edits, span)
    from crypt_stairs import adapt as adapt_crypt_stairs
    adapt_crypt_stairs(edits, span)
    from courier_panel import adapt as adapt_courier_panel
    adapt_courier_panel(edits, span)
    from courier_lifecycle import adapt as adapt_courier_lifecycle
    adapt_courier_lifecycle(edits, span)
    from speed_probe import adapt as adapt_speed_probe
    adapt_speed_probe(edits, span)
    for (a,b),replacement in sorted(edits.items(),reverse=True):
        lines[a-1:b] = [replacement]
    source = ''.join(lines)
    from map_adapter import patch_manager_source
    source = patch_manager_source(source)
    from death_graph import install as install_death
    source = install_death(source)
    from dev_tools import install as install_tools
    source = install_tools(source)
    from whirlwind import install as install_whirlwind
    source = install_whirlwind(source)
    from ruins_door_adapter import patch_manager_source as patch_ruins_doors
    from actor_observer import patch_manager_source as patch_actor_observer
    source = patch_ruins_doors(source)
    source = patch_actor_observer(source)
    from ruins_collision import install as install_ruins_collision
    source = install_ruins_collision(source)
    from boss_reward import install as install_boss_reward
    from inferno_reward_scene import install as install_inferno_scene
    source = install_boss_reward(source)
    source = install_inferno_scene(source)
    from treasure_exit import install as install_treasure_exit
    source = install_treasure_exit(source)
    from treasure_hoard import install as install_hoard
    source = install_hoard(source)
    from inferno_population import install as install_population
    from crypt_boss import install as install_boss_group
    source = install_population(source)
    source = install_boss_group(source)
    old_site='site = crypt_vector(crypt_hallway_probe_center)'
    assert source.count(old_site)==1
    source=source.replace('crypt_hallway_probe_center = (-7530.359, -3935.708, -190.0)','')
    source=source.replace(old_site,'site = get("PlanHallwayCenter3744")')
    assert 'crypt_hallway_probe_center' not in source
    # Retire the obsolete room-2 open function and input declaration.
    source = source.replace(", 'RegisterCryptTransitCourier'", "")
    assert 'RegisterCryptTransitCourier' not in source
    assert source.count('SlotName=get("RoomJournalSlot")') == 1
    assert source.count('= update_delivery(') == 2
    assert source.count('= begin_delivery(') == 2
    assert source.count('show_next_floor(') == 3  # definition and both visit exits
    assert 'Caption="00 : 00"' not in source and '正在返回大厅' not in source
    assert 'crypt_portal_plan = ' not in source and 'AdmirerRoom' not in source
    from abandon import install as install_abandon
    source = install_abandon(source)
    compile(source,'room_graph_3744.py','exec')
    return source


if __name__ == '__main__':
    print("Generated", len(generate().splitlines()), "lines")
