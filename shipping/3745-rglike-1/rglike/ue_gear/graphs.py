def rgl_gear_int(operation, a, b):
    return value("KismetMathLibrary", operation + "_IntInt", A=a, B=b)


def rgl_gear_equal(a, b):
    return value("KismetStringLibrary", "EqualEqual_StrStr", A=a, B=b)


def rgl_gear_slot(prefix):
    return value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=get("RglGearMatch3745"))


def rgl_gear_guard(edge):
    keep = [get("RglActive3745"), get("PlanReady"), value("Actor", "HasAuthority")]
    pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
    keep.extend((valid(pawn), valid(controller), equal(pawn, get("RoundPawn3744")),
                 equal(controller, get("RoundController3744")),
                 value("Actor", "HasAuthority", self=pawn),
                 value("Controller", "IsLocalController", self=controller)))
    invalid = []
    for condition in keep:
        edge, bad = branch(edge, condition)
        invalid.append(bad)
    bad, edge = branch(edge, get("EndingRound3744"))
    return edge, join(*invalid, bad)


def rgl_gear_rows(magic):
    rows = [magic, *(get(field) for _, field in rgl_gear_identity)]
    for _, field, kind in rgl_gear_inputs:
        row = get(field)
        if kind == "int":
            row = value("KismetStringLibrary", "Conv_IntToString", InInt=row)
        rows.append(row)
    rows.append(value("KismetStringLibrary", "Conv_IntToString", InInt=get("RglGearRequestId3745")))
    return rows


def rgl_gear_clear_timer(edge):
    return after(edge, call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="RglPollGear3745"))


def rgl_gear_next_probe():
    return value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="2.0")


def rgl_gear_event(fields, index):
    return call("KismetArrayLibrary", "Array_Get", TargetArray=fields, Index=str(index)), "Item"


def rgl_gear_pending(edge):
    waiting, other = branch(edge, rgl_gear_int("EqualEqual", get("RglGearStatus3745"), "1"))
    late, _ = branch(other, rgl_gear_int("EqualEqual", get("RglGearStatus3745"), "4"))
    return join(waiting, late)


def rgl_gear_publish():
    return call("GameplayStatics", "SaveGameToSlot", SaveGameObject=get("RglGearRequestRecord3745"),
                SlotName=rgl_gear_slot("DNDRglGearReq3745_"), UserIndex="0")


# Build the record independently of publication. The only initial send
# remains below the live player, stage and item checks in RglRequestGear.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglComposeGearRequest3745")
compose = reset_ref(entry(), "RglGearRequestRecord3745")
create = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
message = create, "ReturnValue"
compose, _ = branch(after(compose, create), valid(message))
compose = after(compose, call("KismetSystemLibrary", "SetObjectPropertyByName", Object=current_manager(),
                            PropertyName="RglGearRequestRecord3745", Value=message))
compose, _ = branch(compose, valid(get("RglGearRequestRecord3745")))
events = g.add_get_member_variable_node("Events", record_class.get_path_name())
wire(events, "self", message)
for value_row in rgl_gear_rows("DND3745.RglGear.Request.1"):
    compose = after(compose, call("KismetArrayLibrary", "Array_Add", TargetArray=(events, "Events"), NewItem=value_row))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglRequestGear3745")
request, _ = rgl_gear_guard(entry())
for unavailable in (1, 4):
    _, request = branch(request, rgl_gear_int("EqualEqual", get("RglGearStatus3745"), str(unavailable)))
input_node = entry()[0]
stage = input_node, "Stage"
option = input_node, "Option"
nonce = input_node, "StageNonce"
item_name = input_node, "ItemId"
for number, maximum in ((stage, "14"), (option, "18")):
    request, _ = branch(request, plan_between(number, "1", maximum))
request, _ = branch(request, rgl_gear_int("EqualEqual", value("KismetStringLibrary", "Len", S=nonce), "32"))
request, _ = branch(request, value("KismetStringLibrary", "StartsWith",
                                  SourceString=item_name, InPrefix="DesignDataItem:Id_Item_"))
granted, available = branch(request, rgl_gear_int("EqualEqual", get("RglGearStatus3745"), "2"))
granted, _ = branch(granted, rgl_gear_int("Greater", stage, get("RglGearStage3745")))
request = join(granted, available)
request, _ = branch(request, rgl_gear_int("Less", get("RglGearRequestId3745"), "2147483646"))
for live, binding in rgl_gear_identity:
    _, request = branch(request, rgl_gear_equal(get(live), ""))
    request = store(request, binding, get(live))
for field, saved, _ in rgl_gear_inputs:
    request = store(request, saved, (input_node, field))
request = store(request, "RglGearRequestId3745", rgl_gear_int("Add", get("RglGearRequestId3745"), "1"))
request = store(request, "RglGearDeadline3745", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="8.0"))
request = store(request, "RglGearNextProbe3745", rgl_gear_next_probe())

request = after(request, call(L.generated_class(bp).get_path_name(), "RglComposeGearRequest3745"))
request, missing = branch(request, valid(get("RglGearRequestRecord3745")))
store(missing, "RglGearStatus3745", "3")
save = rgl_gear_publish()
saved, uncertain = branch(after(request, save), (save, "ReturnValue"))
waiting = join(store(saved, "RglGearStatus3745", "1"), store(uncertain, "RglGearStatus3745", "4"))
after(waiting, call("KismetSystemLibrary", "K2_SetTimer", FunctionName="RglPollGear3745",
                    Time="0.25", bLooping="true", bMaxOncePerFrame="true"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglPollGear3745")
poll, invalid = rgl_gear_guard(rgl_gear_pending(entry()))
# The director allows a short interruption of the local binding. Keep the
# timer alive but do not read, re-publish or spend a different request while
# detached. Failure, death and teardown call RglStopGear3745 explicitly.
uncertain = store(invalid, "RglGearStatus3745", "4")
_, stopped = branch(uncertain, get("RglActive3745"))
rgl_gear_clear_timer(stopped)
for live, binding in rgl_gear_identity:
    poll, stale_identity = branch(poll, rgl_gear_equal(get(live), get(binding)))
    rgl_gear_clear_timer(store(stale_identity, "RglGearStatus3745", "4"))
late, poll = branch(poll, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("RglGearDeadline3745")))
poll = join(store(late, "RglGearStatus3745", "4"), poll)
poll = after(poll, call(L.generated_class(bp).get_path_name(), "RglReadGearReceipt3745"))
# Consume a delayed response before considering another publication. The
# timer never changes the request id or the chosen card.
probe, _ = branch(rgl_gear_pending(poll), value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                              A=now(), B=get("RglGearNextProbe3745")))
probe, _ = branch(probe, valid(get("RglGearRequestRecord3745")))
probe = store(probe, "RglGearNextProbe3745", rgl_gear_next_probe())
after(probe, rgl_gear_publish())


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglReadGearReceipt3745")
# The timer and the director's last check read the same frozen request under
# the same local player and round binding as the initial send.
poll, _ = rgl_gear_guard(rgl_gear_pending(entry()))
for live, binding in rgl_gear_identity:
    poll, _ = branch(poll, rgl_gear_equal(get(live), get(binding)))
reply_slot = rgl_gear_slot("DNDRglGearAck3745_")
exists = call("GameplayStatics", "DoesSaveGameExist", SlotName=reply_slot, UserIndex="0")
poll, _ = branch(after(poll, exists), (exists, "ReturnValue"))
poll = reset_ref(poll, "RglGearReceipt3745")
load = call("GameplayStatics", "LoadGameFromSlot", SlotName=reply_slot, UserIndex="0")
poll, _ = branch(after(poll, load), valid((load, "ReturnValue")))
poll = after(poll, call("KismetSystemLibrary", "SetObjectPropertyByName", Object=current_manager(),
                       PropertyName="RglGearReceipt3745", Value=(load, "ReturnValue")))
receipt = get("RglGearReceipt3745")
poll, _ = branch(poll, valid(receipt))
events = g.add_get_member_variable_node("Events", record_class.get_path_name())
wire(events, "self", receipt)
fields = events, "Events"
poll, _ = branch(poll, size_is(fields, 10))
for index, expected in enumerate(rgl_gear_rows("DND3745.RglGear.Receipt.1")):
    poll, _ = branch(poll, rgl_gear_equal(rgl_gear_event(fields, index), expected))
result = rgl_gear_event(fields, 9)
for label, status in (("granted", "2"), ("retry", "3"), ("blocked", "4")):
    resolved, poll = branch(poll, rgl_gear_equal(result, label))
    resolved = reset_ref(resolved, "RglGearReceipt3745")
    resolved = store(resolved, "RglGearStatus3745", status)
    if label != "blocked":
        rgl_gear_clear_timer(reset_ref(resolved, "RglGearRequestRecord3745"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglStopGear3745")
stopped = reset_ref(rgl_gear_clear_timer(entry()), "RglGearReceipt3745")
stopped = reset_ref(stopped, "RglGearRequestRecord3745")
store(stopped, "RglGearStatus3745", "0")
