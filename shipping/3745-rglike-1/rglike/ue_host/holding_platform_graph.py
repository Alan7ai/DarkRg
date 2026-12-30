# Executed in the standalone RGL manager's graph authoring environment.
_rgl_hold_event_graph = g


def _rgl_hold_graph(name):
    return u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)


def _rgl_hold_pawn(source):
    pawn = entry()[0], "Pawn"
    source, _ = branch(source, value("Actor", "HasAuthority"))
    source, _ = branch(source, valid(pawn))
    current = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    source, _ = branch(source, equal(pawn, current))
    return source, pawn


g = _rgl_hold_graph("RglPrepareHold3745")
source, hold_pawn = _rgl_hold_pawn(entry())
hold_capsule = value("Actor", "GetComponentByClass", self=hold_pawn,
                     ComponentClass="/Script/Engine.CapsuleComponent")
source, _ = branch(source, valid(hold_capsule))
hold_floor = get("RglHoldFloor3745")
present, create = branch(source, valid(hold_floor))
# In UE, spawning with no explicit owner uses CurrentLevel, which can be a
# room that is about to be retired. Keep the holding actor on the level of
# the local controller, independent of whichever layer streamed in last.
hold_owner = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
create, _ = branch(create, valid(hold_owner))
create, _ = branch(create, equal(hold_pawn, value("Controller", "K2_GetPawn", self=hold_owner)))
hold_transform = value("KismetMathLibrary", "MakeTransform", Location=_RGL_HOLD_POSITION,
                       Rotation="(Pitch=0,Yaw=0,Roll=0)", Scale="(X=1,Y=1,Z=1)")
hold_spawn = call("GameplayStatics", "BeginDeferredActorSpawnFromClass",
                  ActorClass=_RGL_HOLD_CLASS.get_path_name(), CollisionHandlingOverride="AlwaysSpawn",
                  SpawnTransform=hold_transform, Owner=hold_owner)
create, _ = branch(after(create, hold_spawn), valid((hold_spawn, "ReturnValue")))
hold_spawned = call("GameplayStatics", "FinishSpawningActor", Actor=(hold_spawn, "ReturnValue"),
                    SpawnTransform=hold_transform)
create, _ = branch(after(create, hold_spawned), valid((hold_spawned, "ReturnValue")))
create = store(create, "RglHoldFloor3745", (hold_spawned, "ReturnValue"))
height = value("KismetMathLibrary", "Add_DoubleDouble",
               A=value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=hold_capsule), B="3.0")
rise = value("KismetMathLibrary", "MakeVector", X="0", Y="0", Z=height)
destination = value("KismetMathLibrary", "Add_VectorVector", A=rise, B=_RGL_HOLD_POSITION)
source = store(join(present, create), "RglHoldLocation3745", destination)
store(source, "RglHoldRotation3745", "(Pitch=0,Yaw=0,Roll=0)")


g = _rgl_hold_graph("RglEnterHold3745")
source, hold_pawn = _rgl_hold_pawn(store(entry(), "RglOnHold3745", "false"))
hold_controller = entry()[0], "Controller"
source, _ = branch(source, valid(hold_controller))
source, _ = branch(source, equal(hold_controller, value("GameplayStatics", "GetPlayerController", PlayerIndex="0")))
source, _ = branch(source, equal(hold_pawn, value("Controller", "K2_GetPawn", self=hold_controller)))
source = after(source, call(manager_class, "RglPrepareHold3745", Pawn=hold_pawn))
floor = get("RglHoldFloor3745")
source, _ = branch(source, valid(floor))
base = value("Pawn", "GetMovementBaseActor", Pawn=hold_pawn)
arrived, transfer = branch(source, equal(base, floor))
store(arrived, "RglOnHold3745", "true")

# K2_TeleportTo can succeed a tick before walking establishes MovementBase.
# Leave the pawn still while the floor contact resolves and publish only once
# the next call sees this actor as the real floor.
location = get("RglHoldLocation3745")
distance = value("KismetMathLibrary", "Vector_Distance", V1=location,
                 V2=value("Actor", "K2_GetActorLocation", self=hold_pawn))
transfer, _ = branch(transfer, value("KismetMathLibrary", "Greater_DoubleDouble", A=distance, B="10"))
trace = call("KismetSystemLibrary", "LineTraceSingle", Start=location,
             End=value("KismetMathLibrary", "Add_VectorVector", A=location, B="(X=0,Y=0,Z=-250)"),
             TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None",
             bIgnoreSelf="true")
ground, _ = branch(after(transfer, trace), (trace, "ReturnValue"))
hit = call("GameplayStatics", "BreakHitResult", Hit=(trace, "OutHit"))
ground, _ = branch(ground, equal((hit, "HitActor"), floor))
movement = value("Pawn", "GetMovementComponent", self=hold_pawn)
stopped, no_movement = branch(ground, valid(movement))
stopped = after(stopped, call("MovementComponent", "StopMovementImmediately", self=movement))
hold_rotation = get("RglHoldRotation3745")
teleport = call("Actor", "K2_TeleportTo", self=hold_pawn, DestLocation=location, DestRotation=hold_rotation)
teleported, _ = branch(after(join(stopped, no_movement), teleport), (teleport, "ReturnValue"))
after(teleported, call("Controller", "SetControlRotation", self=hold_controller, NewRotation=hold_rotation))

g = _rgl_hold_event_graph
