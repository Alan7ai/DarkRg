# Executed with the Roguelike manager's Blueprint graph authoring helpers.
_rgl_smuggler_previous_graph = g


def _smuggler_graph(name):
    return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)


def _smuggler_invoke(flow, name):
    return after(flow, call(manager_class, name))


def _smuggler_load_class(flow, path):
    soft_path = value("KismetSystemLibrary", "MakeSoftClassPath", PathString=path)
    soft = value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=soft_path)
    load = call("KismetSystemLibrary", "LoadClassAsset_Blocking", AssetClass=soft)
    result = load, "ReturnValue"
    found, _ = branch(after(flow, load), value("KismetSystemLibrary", "IsValidClass", Class=result))
    return found, result


def _smuggler_origin():
    return value("KismetMathLibrary", "Add_VectorVector",
                 A=value("Actor", "K2_GetActorLocation", self=get("RglHoldFloor3745")),
                 B="(X=155,Y=0,Z=0)")


def _smuggler_recognize(flow, actor):
    flow, _ = branch(flow, valid(actor))
    flow, _ = branch(flow, value("Actor", "HasAuthority", self=actor))
    return branch(flow, _smuggler_class_matches(actor))[0]


def _smuggler_class_matches(actor):
    return value("KismetMathLibrary", "EqualEqual_ClassClass",
                 A=value("GameplayStatics", "GetObjectClass", Object=actor), B=get("RglSmugglerActorClass3745"))


g = _smuggler_graph("RglFindOwnedSmuggler3745")
_shop_scan = reset_ref(entry(), "RglSmugglerCandidate3745")
_shop_scan = store(_shop_scan, "RglSmugglerMatches3745", "0")
_shop_spawner = get("RglSmugglerSpawner3745")
_shop_floor = get("RglHoldFloor3745")
_shop_owner = get("RglSmugglerOwner3745")
for _shop_object in (_shop_spawner, _shop_floor, _shop_owner):
    _shop_scan, _ = branch(_shop_scan, valid(_shop_object))
_shop_scan, _ = branch(_shop_scan, equal(value("Actor", "GetOwner", self=_shop_spawner), _shop_owner))
_shop_level = value("Actor", "GetLevel", self=_shop_spawner)
_shop_scan, _ = branch(_shop_scan, equal(_shop_level, value("Actor", "GetLevel", self=_shop_floor)))
_shop_class = get("RglSmugglerActorClass3745")
_shop_scan, _ = branch(_shop_scan, value("KismetSystemLibrary", "IsValidClass", Class=_shop_class))
_shop_actors = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=_shop_class)
_shop_loop = foreach(after(_shop_scan, _shop_actors), (_shop_actors, "OutActors"))
_shop_npc = _shop_loop, "Array Element"
_shop_candidate = _smuggler_recognize((_shop_loop, "LoopBody"), _shop_npc)
_shop_candidate, _ = branch(_shop_candidate, equal(value("Actor", "GetLevel", self=_shop_npc), _shop_level))
_shop_delta = value("KismetMathLibrary", "Subtract_VectorVector",
                   A=value("Actor", "K2_GetActorLocation", self=_shop_npc), B=_smuggler_origin())
_shop_range = call("KismetMathLibrary", "BreakVector", InVec=_shop_delta)
for _shop_axis, _shop_bound in (("X", "75"), ("Y", "75"), ("Z", "175")):
    _shop_candidate, _ = branch(_shop_candidate, value("KismetMathLibrary", "InRange_FloatFloat",
        Value=(_shop_range, _shop_axis), Min="-" + _shop_bound, Max=_shop_bound,
        InclusiveMin="true", InclusiveMax="true"))
_shop_candidate = store(_shop_candidate, "RglSmugglerCandidate3745", _shop_npc)
store(_shop_candidate, "RglSmugglerMatches3745", value("KismetMathLibrary", "Add_IntInt",
      A=get("RglSmugglerMatches3745"), B="1"))


g = _smuggler_graph("RglCloseSmuggler3745")
_shop_spawner = get("RglSmugglerSpawner3745")
_shop_owner = get("RglSmugglerOwner3745")
_shop_close = _smuggler_invoke(entry(), "RglCloseShopPage3745")
_shop_close = store(_smuggler_invoke(_shop_close, "RglStopShopEvents3745"), "RglSmugglerReady3745", "false")
_shop_close, _ = branch(_shop_close, value("Actor", "HasAuthority"))
_shop_defer, _shop_close = branch(_shop_close, get("RglSmugglerBusy3745"))
store(_shop_defer, "RglSmugglerClosePending3745", "true")
_shop_close = store(_shop_close, "RglSmugglerBusy3745", "true")
_shop_npc = get("RglSmuggler3745")
_shop_stored, _shop_unseen = branch(_shop_close, valid(_shop_npc))
_shop_stored, _shop_foreign = branch(_shop_stored, value("Actor", "HasAuthority", self=_shop_npc))
_shop_stored, _shop_wrong_class = branch(_shop_stored, _smuggler_class_matches(_shop_npc))
_shop_stored = after(_shop_stored, call("Actor", "K2_DestroyActor", self=_shop_npc))
_shop_unseen = _smuggler_invoke(join(_shop_unseen, _shop_foreign, _shop_wrong_class), "RglFindOwnedSmuggler3745")
_shop_late, _shop_none = branch(_shop_unseen, value("KismetMathLibrary", "EqualEqual_IntInt",
                              A=get("RglSmugglerMatches3745"), B="1"))
_shop_late = after(_shop_late, call("Actor", "K2_DestroyActor", self=get("RglSmugglerCandidate3745")))
_shop_close = join(_shop_stored, _shop_late, _shop_none)
_shop_owned, _shop_spawner_gone = branch(_shop_close, valid(_shop_spawner))
_shop_owned, _shop_mismatch = branch(_shop_owned, equal(value("Actor", "GetOwner", self=_shop_spawner), _shop_owner))
_shop_owned = after(_shop_owned, call("Actor", "K2_DestroyActor", self=_shop_spawner))
_shop_close = join(_shop_owned, _shop_spawner_gone, _shop_mismatch)
for _shop_field in ("RglSmuggler3745", "RglSmugglerSpawner3745", "RglSmugglerCandidate3745",
                    "RglSmugglerOwner3745"):
    _shop_close = reset_ref(_shop_close, _shop_field)
_shop_close = store(_shop_close, "RglSmugglerClosePending3745", "false")
_shop_close = store(_shop_close, "RglSmugglerAttempted3745", "false")
store(_shop_close, "RglSmugglerBusy3745", "false")


g = _smuggler_graph("RglOpenSmuggler3745")
_shop_floor = get("RglHoldFloor3745")
_shop_owner = get("RglSmugglerOwner3745")
_shop_open = store(entry(), "RglSmugglerReady3745", "false")
for _shop_permitted in (value("Actor", "HasAuthority"), get("PlanReady"), get("RglActive3745"),
                        get("RglOnHold3745"), valid(_shop_floor)):
    _shop_open, _ = branch(_shop_open, _shop_permitted)
for _shop_blocked in ("EndingRound3744", "RglSmugglerBusy3745", "RglSmugglerClosePending3745"):
    _, _shop_open = branch(_shop_open, get(_shop_blocked))
_shop_open, _ = branch(_shop_open, value("KismetMathLibrary", "EqualEqual_IntInt",
                       A=get("RglRoomState"), B="0"))
_shop_allowed = []
for _shop_stage in ("3", "6", "9", "12"):
    _shop_match, _shop_open = branch(_shop_open, value("KismetMathLibrary", "EqualEqual_IntInt",
                                     A=get("RglStage3745"), B=_shop_stage))
    _shop_allowed.append(_shop_match)
_shop_open = join(*_shop_allowed)
_shop_controller = get("RoundController3744")
_shop_pawn = get("RoundPawn3744")
for _shop_permitted in (valid(_shop_controller), valid(_shop_pawn),
                        equal(_shop_controller, value("GameplayStatics", "GetPlayerController", PlayerIndex="0")),
                        value("Controller", "IsLocalController", self=_shop_controller),
                        equal(_shop_pawn, value("Controller", "K2_GetPawn", self=_shop_controller)),
                        value("Actor", "HasAuthority", self=_shop_pawn),
                        equal(_shop_floor, value("Pawn", "GetMovementBaseActor", Pawn=_shop_pawn))):
    _shop_open, _ = branch(_shop_open, _shop_permitted)
_shop_poll, _shop_create = branch(_shop_open, get("RglSmugglerAttempted3745"))
_shop_poll, _ = branch(_shop_poll, equal(_shop_owner, _shop_controller))
_shop_create = store(_shop_create, "RglSmugglerAttempted3745", "true")
_shop_create, _shop_npc_class = _smuggler_load_class(_shop_create, _RGL_SMUGGLER_CLASS)
_shop_create = after(_shop_create, call("KismetSystemLibrary", "SetClassPropertyByName", Object=current_manager(),
                     PropertyName="RglSmugglerActorClass3745", Value=_shop_npc_class))
_shop_create, _shop_spawner_class = _smuggler_load_class(_shop_create, _RGL_SPAWNER_CLASS)
_shop_create = after(_shop_create, call("KismetSystemLibrary", "SetClassPropertyByName", Object=current_manager(),
                     PropertyName="RglSmugglerSpawnerClass3745", Value=_shop_spawner_class))
_shop_spawner_class = get("RglSmugglerSpawnerClass3745")
_shop_create, _ = branch(_shop_create, value("KismetSystemLibrary", "IsValidClass", Class=_shop_spawner_class))
_shop_data_path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=_RGL_SMUGGLER_SPAWNER_DATA)
_shop_data_ref = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=_shop_data_path)
_shop_data_load = call("KismetSystemLibrary", "LoadAsset_Blocking", Asset=_shop_data_ref)
_shop_data = _shop_data_load, "ReturnValue"
_shop_create, _ = branch(after(_shop_create, _shop_data_load), valid(_shop_data))
_shop_transform = value("KismetMathLibrary", "MakeTransform", Location=_smuggler_origin(),
                       Rotation=value("KismetMathLibrary", "MakeRotator", Pitch="0", Yaw="180", Roll="0"),
                       Scale="(X=1,Y=1,Z=1)")
_shop_create = store(_shop_create, "RglSmugglerOwner3745", _shop_controller)
_shop_create = store(_shop_create, "RglSmugglerBusy3745", "true")
_shop_deferred = call("GameplayStatics", "BeginDeferredActorSpawnFromClass", ActorClass=_shop_spawner_class,
                      CollisionHandlingOverride="AlwaysSpawn", SpawnTransform=_shop_transform, Owner=_shop_controller)
_shop_new = _shop_deferred, "ReturnValue"
_shop_bound, _shop_failed = branch(after(_shop_create, _shop_deferred), valid(_shop_new))
# The mounted native spawner reads this hard object property when it starts.
# Set the whitelisted DataAsset before FinishSpawningActor can run BeginPlay.
_shop_bound = after(_shop_bound, call("KismetSystemLibrary", "SetObjectPropertyByName",
                    Object=_shop_new, PropertyName="SpawnerDataAsset", Value=_shop_data))
_shop_bound = after(_shop_bound, call("KismetSystemLibrary", "SetBoolPropertyByName",
                    Object=_shop_new, PropertyName="bForceManuallySpawn", Value="false"))
_shop_bound = store(_shop_bound, "RglSmugglerSpawner3745", _shop_new)
_shop_finish = call("GameplayStatics", "FinishSpawningActor", Actor=_shop_new, SpawnTransform=_shop_transform)
_shop_attempt_completed = store(join(after(_shop_bound, _shop_finish), _shop_failed), "RglSmugglerBusy3745", "false")
_shop_interrupted, _shop_completed = branch(_shop_attempt_completed, get("RglSmugglerClosePending3745"))
_smuggler_invoke(_shop_interrupted, "RglCloseSmuggler3745")
_shop_scan = _smuggler_invoke(join(_shop_poll, _shop_completed), "RglFindOwnedSmuggler3745")
_shop_one, _ = branch(_shop_scan, value("KismetMathLibrary", "EqualEqual_IntInt",
                       A=get("RglSmugglerMatches3745"), B="1"))
_shop_one = store(_shop_one, "RglSmuggler3745", get("RglSmugglerCandidate3745"))
store(_shop_one, "RglSmugglerReady3745", "true")

g = _rgl_smuggler_previous_graph
