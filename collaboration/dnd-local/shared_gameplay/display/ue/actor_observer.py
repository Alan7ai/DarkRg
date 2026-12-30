"""Shared, round-scoped character, controller and equipment observations."""
from pathlib import Path


def patch_manager_source(source: str) -> str:
    insertions = (
        ('    "PlanRecord": L.get_object_reference_type(record_class),', _FIELDS),
        ('listen_event=eg.add_custom_event_node("StartCourierListener")', _GRAPH),
        ('after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",\n'
         '                        FunctionName="RepairRuinsKeepSeam",', _TIMER),
        ('assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]', _BODY),
    )
    for anchor, addition in insertions:
        if source.count(anchor) != 1:
            raise ValueError(f"Expected one actor probe insertion point: {anchor}")
        source = source.replace(anchor, addition + "\n" + anchor)
    anchor = 'mesh_tick = value("ActorComponent", "IsComponentTickEnabled", self=mesh)'
    assert source.count(anchor) == 1
    source = source.replace(anchor, anchor + '''
attacking,no_action = branch(body,valid(montage))
attacking,other_action = branch(attacking,value("KismetStringLibrary","StartsWith",
    SourceString=hallway_text("object",montage),
    InPrefix="/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/AM_Shield_Attack"))
attacking = after(attacking,call(manager_class,"CheckOwnedGear3744",Subject=character))
body = join(no_action,other_action,attacking)
''')
    compile(source, "room_graph_3744.py", "exec")
    return source


_FIELDS = """\
    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),
    "IdentityControllerClass3744": L.get_class_reference_type(u.Controller),
    "IdentityRecord3744": L.get_object_reference_type(record_class),
    "IdentityMatch3744": L.get_basic_type_by_name("string"),
    "IdentitySeen3744": L.get_array_type(L.get_basic_type_by_name("string")),
    "GearSeen3744": L.get_array_type(L.get_basic_type_by_name("string")),
    "GearDisplaySeen3744": L.get_array_type(L.get_basic_type_by_name("string")),
    "GearShieldClass3744": L.get_class_reference_type(u.Actor),
    "GearShieldCount3744": L.get_basic_type_by_name("int"),
    "GearHasShield3744": L.get_basic_type_by_name("bool"),
    "GearDetached3744": L.get_object_reference_type(u.Actor),
    "GearAttempted3744": L.get_array_type(L.get_basic_type_by_name("string")),
    "IdentityScanKey3744": L.get_basic_type_by_name("string"),
    "IdentityPawnCount3744": L.get_basic_type_by_name("int"),
    "IdentityControllerCount3744": L.get_basic_type_by_name("int"),
    "IdentityDirty3744": L.get_basic_type_by_name("bool"),"""

_GRAPH = '''
L.add_function_graph(bp, "ObserveActorIdentity3744")
L.add_function_graph(bp, "ObserveNearbyGear3744")
L.add_function_graph(bp, "RefreshActiveGear3745")
gear_refresh = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RefreshActiveGear3745")
gear_refresh.add_graph_input_parameter("Subject", L.get_object_reference_type(u.Pawn))
L.add_function_graph(bp, "CheckOwnedGear3744")
gear_check = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"CheckOwnedGear3744")
gear_check.add_graph_input_parameter("Subject", L.get_object_reference_type(u.Character))
L.add_function_graph(bp,"TryRestoreOwnedGear3744")
gear_restore = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"TryRestoreOwnedGear3744")
gear_restore.add_graph_input_parameter("Subject", L.get_object_reference_type(u.Character))
gear_restore.add_graph_input_parameter("Item", L.get_object_reference_type(u.Actor))
for proc in ("InspectEquippedGear3744", "RevealEquippedGear3744"):
    L.add_function_graph(bp,proc)
    gear_flow = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,proc)
    gear_flow.add_graph_input_parameter("Subject",L.get_object_reference_type(
        u.Character if proc=="InspectEquippedGear3744" else u.Actor))
    gear_flow.add_graph_input_parameter("Item",L.get_object_reference_type(u.Actor))
gear_flow.add_graph_input_parameter("ActiveUse",L.get_basic_type_by_name("bool"))
gear_flow.add_graph_input_parameter("VisibleBody",L.get_basic_type_by_name("bool"))
gear_flow.add_graph_input_parameter("VisibleMesh",L.get_basic_type_by_name("bool"))
'''

_TIMER = """\
begin_ready = after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",
    FunctionName="ObserveActorIdentity3744", Time="5.0", bLooping="true", bMaxOncePerFrame="true"))"""

_BODY = """\
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ObserveActorIdentity3744")


def identity_record(source, event, fields):
    row = event
    for key, data in fields:
        row = crypt_actor_field(row, key, data)
    events = g.add_get_member_variable_node("Events", record_class.get_path_name())
    wire(events, "self", get("IdentityRecord3744"))
    added = after(source, call("KismetArrayLibrary", "Array_Add", TargetArray=(events, "Events"), NewItem=row))
    return store(added, "IdentityDirty3744", "true")


def identity_int(data):
    return value("KismetStringLibrary", "Conv_IntToString", InInt=data)


def identity_class_name(obj):
    return value("KismetSystemLibrary", "GetClassDisplayName",
        Class=value("GameplayStatics", "GetObjectClass", Object=obj))


def identity_common():
    return (
        ("match", get("PlanMatch")),
        ("generation", get("PlanGeneration")),
        ("phase", identity_int(get("Phase"))),
        ("worldSeconds", hallway_text("real", now())),
    )


def record_tutorial_actor(source, actor, controller, reason):
    source, _ = branch(source, valid(actor))
    path = hallway_text("object", actor)
    controller_path = hallway_text("object", controller)
    # A pawn can be seen before its controller is attached. Retain the first
    # observation of that later pairing without writing unchanged snapshots.
    key = crypt_actor_field(path, "controller", controller_path)
    _, fresh = branch(source, value("KismetArrayLibrary", "Array_Contains",
        TargetArray=get("IdentitySeen3744"), ItemToFind=key))
    fresh = append(fresh, "IdentitySeen3744", key)
    identity_record(fresh, "ActorIdentityAnomaly3744", identity_common() + (
        ("reason", reason),
        ("actor", path),
        ("class", identity_class_name(actor)),
        ("controller", controller_path),
        ("controllerClass", identity_class_name(controller)),
        ("level", hallway_text("object", value("Actor", "GetLevel", self=actor))),
        ("location", hallway_text("vector", position(actor))),
    ))


def scan_tutorial_class(source, class_field, count_field, class_name):
    # The standalone editor has no DungeonCrawler script module. Resolve the
    # class in the running game's script package and cache it as an engine type.
    cached, resolve = branch(source, value("KismetSystemLibrary", "IsValidClass", Class=get(class_field)))
    path = value("KismetSystemLibrary", "MakeSoftClassPath",
        PathString="/Script/DungeonCrawler." + class_name)
    soft = value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=path)
    load = call("KismetSystemLibrary", "LoadClassAsset_Blocking", AssetClass=soft)
    loaded, unresolved = branch(after(resolve, load),
        value("KismetSystemLibrary", "IsValidClass", Class=(load, "ReturnValue")))
    loaded = after(loaded, call("KismetSystemLibrary", "SetClassPropertyByName", Object=current_manager(),
        PropertyName=class_field, Value=(load, "ReturnValue")))
    actors = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=get(class_field))
    found = after(join(cached, loaded), actors)
    found = store(found, count_field,
        value("KismetArrayLibrary", "Array_Length", TargetArray=(actors, "OutActors")))
    loop = foreach(found, (actors, "OutActors"))
    return loop, join((loop, "Completed"), store(unresolved, count_field, "-1"))


observer, _ = branch(entry(), get("PlanReady"))
_, observer = branch(observer, get("EndingRound3744"))
local_pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
observer, _ = branch(observer, valid(local_pawn))
observer, _ = branch(observer, value("Actor", "HasAuthority", self=local_pawn))
observer, _ = branch(observer, value("KismetMathLibrary", "Not_PreBool",
    A=value("KismetStringLibrary", "IsEmpty", InString=get("PlanMatch"))))
same_match, new_match = branch(observer, value("KismetStringLibrary", "EqualEqual_StrStr",
    A=get("PlanMatch"), B=get("IdentityMatch3744")))
make_identity_record = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
new_match = store(after(new_match, make_identity_record), "IdentityRecord3744", (make_identity_record, "ReturnValue"))
new_match, _ = branch(new_match, valid(get("IdentityRecord3744")))
new_match = store(new_match, "IdentityMatch3744", get("PlanMatch"))
new_match = store(new_match, "IdentityScanKey3744", "")
new_match = after(new_match, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("IdentitySeen3744")))
for gear_history in ("GearSeen3744","GearDisplaySeen3744","GearAttempted3744"):
    new_match = after(new_match, call("KismetArrayLibrary","Array_Clear",TargetArray=get(gear_history)))
observer = join(same_match, new_match)
observer, _ = branch(observer, valid(get("IdentityRecord3744")))

pawns, next_identity_scan = scan_tutorial_class(observer,
    "IdentityPawnClass3744", "IdentityPawnCount3744", "DCTutorialDummyCharacterBase")
dummy = pawns, "Array Element"
dummy_controller = value("/Script/AIModule.AIBlueprintHelperLibrary", "GetAIController", ControlledActor=dummy)
record_tutorial_actor((pawns, "LoopBody"), dummy, dummy_controller, "tutorial-pawn-class")

controllers, identity_scan_done = scan_tutorial_class(next_identity_scan,
    "IdentityControllerClass3744", "IdentityControllerCount3744", "DCTutorialDummyAIController")
tutorial_controller = controllers, "Array Element"
attached = value("Controller", "K2_GetPawn", self=tutorial_controller)
record_tutorial_actor((controllers, "LoopBody"), attached, tutorial_controller, "tutorial-controller-class")

scan_key = identity_int(get("Phase"))
for label, class_field in (("pawn", "IdentityPawnClass3744"), ("controller", "IdentityControllerClass3744")):
    resolved = hallway_text("bool", value("KismetSystemLibrary", "IsValidClass", Class=get(class_field)))
    scan_key = crypt_actor_field(scan_key, label, resolved)
same_scan, scan_changed = branch(identity_scan_done, value("KismetStringLibrary", "EqualEqual_StrStr",
    A=get("IdentityScanKey3744"), B=scan_key))
scan_changed = store(scan_changed, "IdentityScanKey3744", scan_key)
# A count of -1 means that runtime class resolution failed. Zero means the
# class was resolved and the world had no actor of that class at this scan.
status = identity_record(scan_changed, "ActorIdentityScan3744", identity_common() + (
    ("tutorialPawnCount", identity_int(get("IdentityPawnCount3744"))),
    ("tutorialControllerCount", identity_int(get("IdentityControllerCount3744"))),
    ("level", hallway_text("object", value("Actor", "GetLevel", self=local_pawn))),
    ("playerLocation", hallway_text("vector", position(local_pawn))),
))
observed = after(join(same_scan, status), call(manager_class,"ObserveNearbyGear3744"))
dirty, _ = branch(observed, get("IdentityDirty3744"))
save_identity = call("GameplayStatics", "SaveGameToSlot", SaveGameObject=get("IdentityRecord3744"),
    SlotName="DNDActorIdentity3744", UserIndex="0")
saved, _ = branch(after(dirty, save_identity), (save_identity, "ReturnValue"))
store(saved, "IdentityDirty3744", "false")
"""

_BODY += Path(__file__).with_name('equipment_graph.py').read_text(encoding='utf-8')
