# Inlined after the 3745 manager's existing exit and death graphs.
def rgl_exit_int(operator, a, b):
    return value("KismetMathLibrary", operator + "_IntInt", A=a, B=b)


def rgl_exit_text(a, b):
    return value("KismetStringLibrary", "EqualEqual_StrStr", A=a, B=b)


def rgl_exit_status(status):
    return rgl_exit_int("EqualEqual", get("RglExitStatus3745"), str(status))


def rgl_exit_guard(source):
    failures = []
    for condition in (get("RglActive3745"), get("PlanReady"), value("Actor", "HasAuthority"),
                      valid(get("HealthTask3744"))):
        source, rejected = branch(source, condition)
        failures.append(rejected)
    for field in ("EndingRound3744", "AbandonStairAccepted3745", "CryptStairActivationPending"):
        rejected, source = branch(source, get(field))
        failures.append(rejected)
    return source, failures


def rgl_exit_local(source):
    player = value("GameplayStatics", "GetPlayerCharacter", PlayerIndex="0")
    controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
    for condition in (valid(player), valid(controller), equal(player, get("RoundPawn3744")),
                      equal(controller, get("RoundController3744")),
                      equal(player, value("Controller", "K2_GetPawn", self=controller)),
                      value("Actor", "HasAuthority", self=player),
                      value("Controller", "IsLocalController", self=controller)):
        source = stair_gate(source, condition)
    return source, player, controller


def rgl_exit_can_move(source, player, controller):
    locked = value("Controller", "IsMoveInputIgnored", self=controller)
    _, source = branch(source, locked)
    movement = value("Pawn", "GetMovementComponent", self=player)
    source = stair_gate(source, valid(movement))
    source = stair_gate(source, value("ActorComponent", "IsActive", self=movement))
    mesh = value("Actor", "GetComponentByClass", self=player, ComponentClass="/Script/Engine.SkeletalMeshComponent")
    source = stair_gate(source, valid(mesh))
    _, source = branch(source, value("SceneComponent", "IsSimulatingPhysics", self=mesh))
    return source


def rgl_exit_transform(player):
    return value("KismetMathLibrary", "MakeTransform", Location=position(player), Rotation=rotation(player))


def rgl_exit_deadline(seconds):
    return value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B=seconds)


def rgl_exit_elapsed(field):
    return value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get(field))


def rgl_exit_stop(source):
    return after(source, call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="PollRglExit3745"))


def rgl_exit_rows(header):
    stage_text = value("KismetStringLibrary", "Conv_IntToString", InInt=get("RglExitStage3745"))
    return (header, *(get(name) for _, name in rgl_exit_plan), stage_text,
            get("RglExitStageNonce3745"), get("RglExitOutcome3745"), get("RglExitBoundCompletion3745"))


rgl_exit_api = L.generated_class(bp).get_path_name()
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RequestRglExit3745")
request, _ = rgl_exit_guard(entry())
request, _, _ = rgl_exit_local(request)
inputs = entry()[0]
stage = inputs, "Stage"
stage_nonce = inputs, "StageNonce"
outcome = inputs, "Outcome"
completion = inputs, "Completion"
request = stair_gate(request, rgl_exit_int("GreaterEqual", stage, "1"))
request = stair_gate(request, rgl_exit_int("LessEqual", stage, "15"))
request = stair_gate(request, rgl_exit_int("EqualEqual",
    value("KismetStringLibrary", "Len", S=stage_nonce), "32"))
final_stage, earlier_stage = branch(request, rgl_exit_int("EqualEqual", stage, "15"))
cleared = stair_gate(final_stage, rgl_exit_text(outcome, "cleared"))
withdrawn = stair_gate(earlier_stage, rgl_exit_text(outcome, "withdrawn"))
optional_boss = value("KismetMathLibrary", "BooleanOR",
    A=rgl_exit_int("EqualEqual", stage, "5"), B=rgl_exit_int("EqualEqual", stage, "10"))
boss_withdrawn, regular_complete = branch(withdrawn, rgl_exit_text(completion, "boss"))
boss_complete = join(stair_gate(cleared, rgl_exit_text(completion, "boss")), stair_gate(boss_withdrawn, optional_boss))
regular_complete = stair_gate(regular_complete, rgl_exit_text(completion, "kills"))
fresh, retry = branch(join(boss_complete, regular_complete), rgl_exit_status(0))
retry = stair_gate(retry, rgl_exit_status(4))
for field, bound in rgl_exit_plan:
    _, fresh = branch(fresh, rgl_exit_text(get(field), ""))
    retry = stair_gate(retry, rgl_exit_text(get(field), get(bound)))
    fresh = store(fresh, bound, get(field))
for field, saved, type_name in rgl_exit_inputs:
    requested = inputs, field
    same = rgl_exit_int("EqualEqual", requested, get(saved)) if type_name == "int" else rgl_exit_text(requested, get(saved))
    retry = stair_gate(retry, same)
    fresh = store(fresh, saved, requested)
queued = store(join(fresh, retry), "RglExitStatus3745", "1")
queued = store(queued, "RglExitNextAck3745", "0.0")
queued = store(queued, "RglExitDeadline3745", rgl_exit_deadline("5.0"))
after(queued, call("KismetSystemLibrary", "K2_SetTimer", FunctionName="PollRglExit3745",
                   Time="0.05", bLooping="true", bMaxOncePerFrame="true"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SpawnRglExit3745")
spawning = stair_gate(entry(), rgl_exit_status(1))
spawning, _ = rgl_exit_guard(spawning)
spawning, _, _ = rgl_exit_local(spawning)
# If spawn or the save fails, the next poll retires the actors before enabling retry.
spawning = store(spawning, "RglExitNeedsCleanup3745", "true")
stair_actor = current_manager()
stair_level = value("Actor", "GetLevel", self=stair_actor)
# STOCK_PORTAL_SPAWN
spawning = store(spawning, "RglExitPortal3745", gate)
spawning = store(spawning, "RglExitSpawner3745", spawner)
spawning = after(spawning, call("PrimitiveComponent", "SetGenerateOverlapEvents", self=gate_box,
                                bInGenerateOverlapEvents="false"))
saved, needs_marker = branch(spawning, get("RglExitMarkerWritten3745"))
make = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
marker = make, "ReturnValue"
needs_marker = stair_gate(after(needs_marker, make), valid(marker))
events = g.add_get_member_variable_node("Events", record_class.get_path_name())
wire(events, "self", marker)
for field in rgl_exit_rows("DND3745.RglResult.1"):
    needs_marker = after(needs_marker, call("KismetArrayLibrary", "Array_Add",
                                            TargetArray=(events, "Events"), NewItem=field))
slot = value("KismetStringLibrary", "Concat_StrStr", A="DNDRglResult3745_", B=get("RglExitMatch3745"))
save = call("GameplayStatics", "SaveGameToSlot", SaveGameObject=marker, SlotName=slot, UserIndex="0")
written = stair_gate(after(needs_marker, save), (save, "ReturnValue"))
written = store(written, "RglExitMarkerWritten3745", "true")
arming = store(join(saved, written), "RglExitNeedsCleanup3745", "false")
arming = store(arming, "RglExitStatus3745", "2")
arming = store(arming, "RglExitArmAfter3745", rgl_exit_deadline("0.05"))
arming = store(arming, "RglExitDeadline3745", rgl_exit_deadline("2.0"))
after(arming, call("KismetSystemLibrary", "K2_SetTimer", Object=gate,
                   FunctionName="PortalOpen", Time="0.001", bLooping="false"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReadRglExitAcceptance3745")
probe = stair_gate(entry(), get("RglExitMarkerWritten3745"))
probe = stair_gate(probe, rgl_exit_elapsed("RglExitNextAck3745"))
probe = store(probe, "RglExitNextAck3745", rgl_exit_deadline("0.25"))
probe = reset_ref(probe, "RglExitAckRecord3745")
ack_slot = "DNDRglExitAck3745"
exists = call("GameplayStatics", "DoesSaveGameExist", SlotName=ack_slot, UserIndex="0")
probe = stair_gate(after(probe, exists), (exists, "ReturnValue"))
load = call("GameplayStatics", "LoadGameFromSlot", SlotName=ack_slot, UserIndex="0")
probe = stair_gate(after(probe, load), valid((load, "ReturnValue")))
probe = after(probe, call("KismetSystemLibrary", "SetObjectPropertyByName", Object=current_manager(),
                         PropertyName="RglExitAckRecord3745", Value=(load, "ReturnValue")))
ack_record = get("RglExitAckRecord3745")
probe = stair_gate(probe, valid(ack_record))
ack_events = g.add_get_member_variable_node("Events", record_class.get_path_name())
wire(ack_events, "self", ack_record)
ack_fields = ack_events, "Events"
probe = stair_gate(probe, size_is(ack_fields, 8))
for ix, expected in enumerate(rgl_exit_rows("DND3745.RglExit.Accept.1")):
    item = call("KismetArrayLibrary", "Array_Get", TargetArray=ack_fields, Index=str(ix)), "Item"
    probe = stair_gate(probe, rgl_exit_text(item, expected))
store(reset_ref(probe, "RglExitAckRecord3745"), "RglExitNativeAccepted3745", "true")


def rgl_exit_confirm(source):
    source = store(source, "RglExitStatus3745", "5")
    rgl_exit_stop(store(source, "AbandonStairAccepted3745", "true"))


# A travel lock or a disappearing pawn must never extend the entire wait.
# Re-read the receipt once, even between polls, before giving up this helper.
# The result file remains an intent. No payout is performed here.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ResolveRglExitTimeout3745")
last, stale_intent = rgl_exit_guard(entry())
for field, bound in rgl_exit_plan:
    last, stale = branch(last, rgl_exit_text(get(field), get(bound)))
    stale_intent.append(stale)
last = store(last, "RglExitNextAck3745", "0.0")
last = after(last, call(rgl_exit_api, "ReadRglExitAcceptance3745"))
accepted, no_receipt = branch(last, get("RglExitNativeAccepted3745"))
rgl_exit_confirm(accepted)
after(join(*stale_intent, no_receipt), call(rgl_exit_api, "FailRglExit3745"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "PollRglExit3745")
poll, rejected = rgl_exit_guard(entry())
for field, bound in rgl_exit_plan:
    poll, stale = branch(poll, rgl_exit_text(get(field), get(bound)))
    rejected.append(stale)
# The watcher confirms the exact frozen intent only after a complete,
# accepted native exit. Check it even if the travelling pawn is already gone.
poll = after(poll, call(rgl_exit_api, "ReadRglExitAcceptance3745"))
accepted, poll = branch(poll, get("RglExitNativeAccepted3745"))
rgl_exit_confirm(accepted)
failed, poll = branch(poll, get("RglExitNeedsCleanup3745"))
already_armed, waiting = branch(poll, get("RglExitArmed3745"))
expired, waiting = branch(waiting, rgl_exit_elapsed("RglExitDeadline3745"))
waiting, player, controller = rgl_exit_local(waiting)
waiting = rgl_exit_can_move(waiting, player, controller)
spawn_portal, arm_portal = branch(waiting, rgl_exit_status(1))
after(spawn_portal, call(rgl_exit_api, "SpawnRglExit3745"))
arm_portal = stair_gate(arm_portal, rgl_exit_status(2))
arm_portal = stair_gate(arm_portal, rgl_exit_elapsed("RglExitArmAfter3745"))
portal = get("RglExitPortal3745")
arm_portal, missing_portal = branch(arm_portal, valid(portal))
box = value("Actor", "GetComponentByClass", self=portal, ComponentClass="/Script/Engine.BoxComponent")
arm_portal, missing_box = branch(arm_portal, valid(box))
arm_portal = store(arm_portal, "RglExitArmed3745", "true")
arm_portal = after(arm_portal, call("SceneComponent", "K2_SetWorldTransform", self=box,
                                      NewTransform=rgl_exit_transform(player), bTeleport="true"))
arm_portal = after(arm_portal, call("PrimitiveComponent", "SetGenerateOverlapEvents", self=box,
                                      bInGenerateOverlapEvents="true"))
armed = after(arm_portal, call("PrimitiveComponent", "SetCollisionProfileName", self=box,
                                 InCollisionProfileName="Aura", bUpdateOverlaps="true"))
# A movement lock can arrive several frames after collision and can also be
# cancelled. Preserve the helper while travelling. A lock alone cannot win.
observing, player, controller = rgl_exit_local(join(armed, already_armed))
locked, free = branch(observing, value("Controller", "IsMoveInputIgnored", self=controller))
locked = store(locked, "RglExitStatus3745", "3")
store(locked, "RglExitDeadline3745", rgl_exit_deadline("2.0"))
# One grace period for a confirmed overlap whose travel has not locked input.
# A stationary but rejected pawn must still be able to retry.
check_box, grace_used = branch(free, rgl_exit_status(2))
check_box, gone = branch(check_box, valid(portal))
check_box, lost_box = branch(check_box, valid(box))
overlap, miss = branch(check_box, value("PrimitiveComponent", "IsOverlappingActor", self=box, Other=player))
overlap = store(overlap, "RglExitStatus3745", "3")
store(overlap, "RglExitDeadline3745", rgl_exit_deadline("3.0"))
retry_due, _ = branch(join(grace_used, gone, lost_box, miss), rgl_exit_elapsed("RglExitDeadline3745"))
after(join(*rejected, failed, expired, missing_portal, missing_box, retry_due),
      call(rgl_exit_api, "FailRglExit3745"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FailRglExit3745")
failure = rgl_exit_stop(entry())
failure = reset_ref(failure, "RglExitAckRecord3745")
for field in rgl_exit_actors:
    actor = get(field)
    exists, missing = branch(failure, valid(actor))
    destroyed = after(exists, call("Actor", "K2_DestroyActor", self=actor))
    failure = reset_ref(join(destroyed, missing), field)
failure = store(failure, "RglExitArmed3745", "false")
failure = store(failure, "RglExitNeedsCleanup3745", "false")
store(failure, "RglExitStatus3745", "4")
