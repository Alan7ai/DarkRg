# Inlined into the existing local manager after the accepted Crypt graph.

def crypt_transit_identity(source):
    """Find the same possessed pawn, controller and player state as on entry."""
    traveler = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    player_controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
    player_state = g.add_get_member_variable_node("PlayerState", "/Script/Engine.Pawn")
    wire(player_state, "self", traveler)
    mismatches = []
    for guard in (
        valid(traveler),
        equal(get("Traveler"), traveler),
        valid(player_controller),
        equal(get("OriginalController"), player_controller),
        equal(traveler, value("Controller", "K2_GetPawn", self=player_controller)),
        equal(get("OriginalPlayerState"), (player_state, "PlayerState")),
    ):
        source, mismatch = branch(source, guard)
        mismatches.append(mismatch)
    return source, join(*mismatches)


def crypt_transit_level():
    return value("LevelStreaming", "GetLoadedLevel", self=get("CryptTransitRoom"))


def crypt_transit_owner(actor):
    return equal(value("Actor", "GetLevel", self=actor), crypt_transit_level())


def crypt_transit_note(source, field, text):
    source, no_record = branch(source, valid(get("Record")))
    saved, unsaved = floor1_save(floor1_record(source, field, text))
    return join(saved, unsaved, no_record)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EnterCryptTransit")
request, _ = branch(entry(), phase(6))
request, _ = branch(request, get("CryptStarted"))
request, _ = branch(request, value("Actor", "HasAuthority"))
request, _ = crypt_transit_identity(request)
request = store(request, "Phase", "12")
request = store(request, "CryptTransitLoadBy",
                value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="15"))
request = store(request, "CryptTransitNextProbe", "0")
load = call("LevelStreamingDynamic", "LoadLevelInstance",
            LevelName="@CRYPT_TRANSIT_ROOM@", Location="@CRYPT_TRANSIT_ORIGIN@")
request = store(after(request, load), "CryptTransitRoom", (load, "ReturnValue"))
accepted, refused = branch(request, (load, "bOutSuccess"))
accepted, invalid = branch(accepted, valid(get("CryptTransitRoom")))
crypt_transit_note(accepted, "CryptTransitRequested", "@CRYPT_TRANSIT_ROOM@")
after(join(refused, invalid), call(manager_class, "AbortCryptTransit"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FindCryptTransitSpawn")
source, _ = branch(entry(), phase(12))
source, wrong_player = crypt_transit_identity(source)
expired, source = branch(source, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                       A=now(), B=get("CryptTransitLoadBy")))
source, missing = branch(source, valid(get("CryptTransitRoom")))
after(join(wrong_player, expired, missing), call(manager_class, "AbortCryptTransit"))
source, _ = branch(source, value("LevelStreaming", "IsLevelVisible", self=get("CryptTransitRoom")))
source, _ = branch(source, valid(crypt_transit_level()))
source, _ = branch(source, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                 A=now(), B=get("CryptTransitNextProbe")))
source = store(source, "CryptTransitNextProbe",
               value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.25"))
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
markers = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(markers, "Array", (scan, "OutActors"))
after(after(source, scan), markers, "Exec")
marker = markers, "Array Element"
candidate, _ = branch((markers, "LoopBody"), valid(marker))
candidate, _ = branch(candidate, crypt_transit_owner(marker))
marker_class = value("GameplayStatics", "GetObjectClass", Object=marker)
candidate, _ = branch(candidate, value("KismetStringLibrary", "EqualEqual_StrStr", B="DCPlayerDown",
    A=value("KismetSystemLibrary", "GetClassDisplayName", Class=marker_class)))
destination = position(marker)
probe = call("KismetSystemLibrary", "LineTraceSingle",
    Start=value("KismetMathLibrary", "Add_VectorVector", A=destination, B="(X=0,Y=0,Z=40)"),
    End=value("KismetMathLibrary", "Add_VectorVector", A=destination, B="(X=0,Y=0,Z=-250)"),
    TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true")
candidate, _ = branch(after(candidate, probe), (probe, "ReturnValue"))
hit = call("GameplayStatics", "BreakHitResult", Hit=(probe, "OutHit"))
candidate, _ = branch(candidate, crypt_transit_owner((hit, "HitActor")))
candidate = store(candidate, "CryptTransitReturn", position(get("Traveler")))
candidate = store(candidate, "CryptTransitFacing",
                  value("Controller", "GetControlRotation", self=get("OriginalController")))
facing = rotation(marker)
jump = teleport(destination, facing)
landed, _ = branch(after(candidate, jump), (jump, "ReturnValue"))
landed = store(landed, "Phase", "13")
landed = store(landed, "CryptTransitLandBy",
               value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="3"))
landed = after(landed, call("Controller", "SetControlRotation", self=get("OriginalController"), NewRotation=facing))
after(landed, markers, "Break")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptTransitLanding")
source, _ = branch(entry(), phase(13))
source, _ = crypt_transit_identity(source)
base = value("Pawn", "GetMovementBaseActor", Pawn=get("Traveler"))
based, airborne = branch(source, valid(base))
grounded, other_floor = branch(based, crypt_transit_owner(base))
grounded = store(grounded, "Phase", "14")
package = value("LevelStreaming", "GetWorldAssetPackageFName", self=get("CryptTransitRoom"))
grounded = crypt_transit_note(grounded, "CryptTransitLanded",
    value("KismetStringLibrary", "Conv_NameToString", InName=package))
grounded = after(grounded, call(manager_class, "CloseCryptMaps"))
grounded = after(grounded, call(manager_class, "HideRoomMaps"))
grounded = after(grounded, call(manager_class, "ReleaseCryptNeighbors"))
for layer in ("CryptA", "CryptD", "CryptS"):
    grounded = release(grounded, layer)
    grounded = after(grounded, g.add_set_member_variable_node(layer))
after(grounded, call(manager_class, "StartCryptTransitCourier"))

# Keep both areas resident until a failed transfer can put the same pawn back.
late, _ = branch(join(airborne, other_floor), value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                                  A=now(), B=get("CryptTransitLandBy")))
return_to_crypt = teleport(get("CryptTransitReturn"), get("CryptTransitFacing"))
returned, _ = branch(after(late, return_to_crypt), (return_to_crypt, "ReturnValue"))
returned = after(returned, call("Controller", "SetControlRotation",
    self=get("OriginalController"), NewRotation=get("CryptTransitFacing")))
after(returned, call(manager_class, "AbortCryptTransit"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "AbortCryptTransit")
source = store(entry(), "Phase", "15")
handle = get("CryptTransitRoom")
retire, absent = branch(source, valid(handle))
retire = after(retire, call(manager_class, "RetireCryptLayer", Stream=handle))
crypt_transit_note(join(retire, absent), "CryptTransitAborted", "@CRYPT_TRANSIT_ROOM@")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "DrainCryptTransit")
draining, _ = branch(entry(), phase(15))
handle = get("CryptTransitRoom")
live, absent = branch(draining, valid(handle))
package = value("LevelStreaming", "GetWorldAssetPackageFName", self=handle)
registered = value("GameplayStatics", "GetStreamingLevel", PackageName=package)
_, removed = branch(live, equal(handle, registered))
drained = after(join(absent, removed), g.add_set_member_variable_node("CryptTransitRoom"))
store(drained, "Phase", "6")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "StartCryptTransitCourier")
terminal, _ = branch(entry(), phase(14))
terminal = after(terminal, call(manager_class, "StopCourierListener"))
terminal = after(terminal, call(manager_class, "CloseCourierPanel"))
# The first room already wrote its own final slot. Discard only its in-memory
# journal state and keep the verified first box for the terminal pane guard.
terminal = after(terminal, call(manager_class, "ResetCourierJournal"))
terminal = reset_ref(terminal, "CourierTarget")
first_box = get("FirstCourierBox")
has_box, no_box = branch(terminal, valid(first_box))
has_box = after(has_box, call("KismetSystemLibrary", "SetBytePropertyByName",
    Object=first_box, PropertyName="InventoryId", Value="0"))
terminal = store(join(has_box, no_box), "CourierRoomSeconds", native_panel_time())
terminal = after(terminal, call("Actor", "SetActorTickInterval", TickInterval="0.05"))
after(terminal, call(manager_class, "StartCourierListener"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "TickCryptTransitCourier")
terminal, _ = branch(entry(), phase(14))
terminal, replacement = crypt_transit_identity(terminal)
replaced, _ = branch(replacement, value("KismetMathLibrary", "BooleanOR",
    A=valid(get("CourierListener")), B=get("NativeCourierSessionActive")))
replaced = after(replaced, call(manager_class, "StopCourierListener"))
after(replaced, call(manager_class, "CloseNativeCourierPanel", LeaveRoom="true"))

live, restart = branch(terminal, valid(get("CourierListener")))
restart = after(restart, call(manager_class, "StartCourierListener"))
terminal = store(join(live, restart), "CourierRoomSeconds", native_panel_time())
terminal = after(terminal, call(manager_class, "RefreshNativeCourierPanel"))
after(terminal, call(manager_class, "ObserveCryptMonster"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RegisterCryptTransitCourier")
terminal, _ = branch(entry(), phase(14))
terminal, _ = crypt_transit_identity(terminal)
target = entry()[0], "TargetActor"
terminal, _ = branch(terminal, valid(target))
terminal, _ = branch(terminal, valid(get("CryptTransitRoom")))
terminal, _ = branch(terminal, crypt_transit_owner(target))
known, first = branch(terminal, valid(get("CourierJournalNativeActor")))
same, _ = branch(known, equal(get("CourierJournalNativeActor"), target))
first = store(first, "CourierJournalNativeActor", target)
terminal = store(join(first, same), "CourierTarget", target)
terminal = store(terminal, "CourierRoomSeconds", native_panel_time())
terminal = store(terminal, "CourierJournalBindUntil", value("KismetMathLibrary", "Add_DoubleDouble",
    A=get("CourierRoomSeconds"), B="1.0"))
terminal = after(terminal, call(manager_class, "RequestNativeCourierPanel"))
crypt_transit_note(terminal, "CryptTransitCourierInteracted", value("KismetSystemLibrary", "GetPathName", Object=target))
