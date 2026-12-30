"""Author the Crypt descent into its native holding room."""

from pathlib import Path


ROOM_PACKAGE = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Inferno_DownRooms"
# Stream away from both the Crypt grid and the already-used first transfer room.
ROOM_ORIGIN = "(X=600000,Y=0,Z=0)"
PROCEDURES = (
    "EnterCryptTransit",
    "FindCryptTransitSpawn",
    "CheckCryptTransitLanding",
    "AbortCryptTransit",
    "DrainCryptTransit",
    "StartCryptTransitCourier",
    "TickCryptTransitCourier",
    "RegisterCryptTransitCourier",
)


def patch_crypt_transit_source(source):
    def replace(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected Crypt transit graph anchor {anchor!r}")
        source = source.replace(anchor, replacement)

    replace(
        "reveal_graph = u.BlueprintGraphEditor",
        f"""for procedure in {PROCEDURES!r}:
    L.add_function_graph(bp, procedure)
reveal_graph = u.BlueprintGraphEditor""",
    )
    replace('reveal_graph = u.BlueprintGraphEditor', '''crypt_courier_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RegisterCryptTransitCourier")
crypt_courier_graph.add_graph_input_parameter("TargetActor", L.get_object_reference_type(u.Actor))
reveal_graph = u.BlueprintGraphEditor''')
    replace('    "CourierPanel":', '''    "CryptTransitRoom": L.get_object_reference_type(u.LevelStreamingDynamic),
    "CryptTransitLoadBy": L.get_basic_type_by_name("real"),
    "CryptTransitLandBy": L.get_basic_type_by_name("real"),
    "CryptTransitNextProbe": L.get_basic_type_by_name("real"),
    "CryptTransitReturn": L.get_struct_type(u.Vector.static_struct()),
    "CryptTransitFacing": L.get_struct_type(u.Rotator.static_struct()),
    "FirstCourierBox": L.get_object_reference_type(u.Object),
    "CryptCourierProbeReceiver": L.get_object_reference_type(raw_class),
    "CourierPanel":''')
    replace("ticking = after(transit_tick,", '''# The terminal room runs its courier lifecycle without entering the first room's timer.
for holding_phase, procedure in ((12, "FindCryptTransitSpawn"), (13, "CheckCryptTransitLanding"),
                                 (14, "TickCryptTransitCourier"), (15, "DrainCryptTransit")):
    holding_tick, transit_tick = branch(transit_tick, phase(holding_phase))
    after(holding_tick, call(L.generated_class(bp).get_path_name(), procedure))
ticking = after(transit_tick,''')
    replace('def build_listener():', '''def courier_room_active():
    return value("KismetMathLibrary", "BooleanOR", A=phase(2), B=phase(14))


def build_listener():''')
    replace('arm,_=branch((listen_event,"then"),phase(2))',
            'arm,_=branch((listen_event,"then"),courier_room_active())')
    replace('received,_=branch((listener,"EventReceived"),phase(2))',
            'received,_=branch((listener,"EventReceived"),courier_room_active())')
    replace('    received,_=branch(received,value("KismetMathLibrary","Less_DoubleDouble",A=now(),B=get("Deadline")))',
            '''    crypt_room, first_room = branch(received, phase(14))
    first_room, _ = branch(first_room, value("KismetMathLibrary", "Less_DoubleDouble", A=now(), B=get("Deadline")))
    received = join(crypt_room, first_room)''')
    replace('''    received,_=branch(received,valid(get("Room")))
    room_level=value("LevelStreaming","GetLoadedLevel",self=get("Room"))
    received,_=branch(received,valid(room_level))
    received,_=branch(received,equal(value("KismetSystemLibrary","GetOuterObject",Object=hit_actor),room_level))''',
            '''    crypt_room, first_room = branch(received, phase(14))
    room_paths = []
    for check, room_field in ((first_room, "Room"), (crypt_room, "CryptTransitRoom")):
        check, _ = branch(check, valid(get(room_field)))
        room_level = value("LevelStreaming", "GetLoadedLevel", self=get(room_field))
        check, _ = branch(check, valid(room_level))
        if room_field == "Room":
            actor_level = value("KismetSystemLibrary", "GetOuterObject", Object=hit_actor)
        else:
            actor_level = value("Actor", "GetLevel", self=hit_actor)
        check, _ = branch(check, equal(actor_level, room_level))
        room_paths.append(check)
    received = join(*room_paths)''')
    replace('source = after(source, call(cargo_manager, "RecordCourierJournal", Stage="room-open", OpenedCourier=target))',
            '''crypt_open, source = branch(source, phase(14))
after(crypt_open, call(cargo_manager, "RegisterCryptTransitCourier", TargetActor=target))
source = after(source, call(cargo_manager, "RecordCourierJournal", Stage="room-open", OpenedCourier=target))''')
    replace('first = store(first, "CourierJournalOpeningVerified", "true")',
            '''first = store(first, "CourierJournalOpeningVerified", "true")
first_room_box, crypt_room_box = branch(first, phase(2))
first = join(store(first_room_box, "FirstCourierBox", remember_box), crypt_room_box)''')
    replace('# Stock inventory visibility and CommonUI activation can diverge after closing.',
            '''# Accept the inventory mounted by the stock interaction. A live first-room
# box, or a new box on a reopen, cannot serve as this room's destination.
terminal_probe, first_room_view = branch(candidate, phase(14))
owner = call("GameplayStatics", "GetActorOfClass", ActorClass=native_panel_owner)
terminal_probe = reset_ref(after(terminal_probe, owner), "CryptCourierProbeReceiver")
terminal_probe = after(terminal_probe, call("KismetSystemLibrary", "SetObjectPropertyByName",
    Object=(owner, "ReturnValue"), PropertyName="CryptCourierProbeReceiver", Value=candidate_receiver))
terminal_probe, _ = branch(terminal_probe, valid(get("CryptCourierProbeReceiver")))
terminal_box = g.add_get_member_variable_node("Inventory", raw_class.get_path_name())
wire(terminal_box, "self", get("CryptCourierProbeReceiver"))
terminal_inventory = terminal_box, "Inventory"
terminal_probe, waiting_inventory = branch(terminal_probe, valid(terminal_inventory))
reused_first, terminal_probe = branch(terminal_probe, equal(terminal_inventory, get("FirstCourierBox")))
reopening, initial = branch(terminal_probe, get("CourierJournalOpeningVerified"))
reopening, changed_inventory = branch(reopening, equal(terminal_inventory, get("CourierJournalStoredBox")))
reset_ref(join(waiting_inventory, reused_first, changed_inventory), "CryptCourierProbeReceiver")
candidate = join(first_room_view, reset_ref(join(initial, reopening), "CryptCourierProbeReceiver"))

# Stock inventory visibility and CommonUI activation can diverge after closing.''')
    replace('after(bind_clock, call("/Script/UMG.TextBlock", "SetText", self=get("ReceiverClock"),',
            '''terminal_clock, bind_clock = branch(bind_clock, phase(14))
after(terminal_clock, call(widget_api, "SetVisibility", self=get("ReceiverClock"), InVisibility="Collapsed"))
after(bind_clock, call("/Script/UMG.TextBlock", "SetText", self=get("ReceiverClock"),''')
    replace(
        'end_restored = after(end_closed,',
        'end_closed = release(end_closed, "CryptTransitRoom")\nend_restored = after(end_closed,',
    )
    # Preserve the resident Crypt layers while waiting for room-floor contact or rollback.
    replace(
        'active, _ = branch(entry(), get("CryptStarted"))',
        '''active, _ = branch(entry(), get("CryptStarted"))
_, active = branch(active, phase(13))''',
    )

    anchor = "assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]"
    graph = Path(__file__).with_name("crypt_transit_graph.py").read_text(encoding="utf-8")
    graph = graph.replace('"@CRYPT_TRANSIT_ROOM@"', repr(ROOM_PACKAGE))
    graph = graph.replace('"@CRYPT_TRANSIT_ORIGIN@"', repr(ROOM_ORIGIN))
    replace(anchor, graph + "\n" + anchor)
    return source
