"""One-cell perimeter and exit isolation for the original RGL mode."""

_RGL_FIXED_STAIRS = (
    "BP_DownStair_C", "BP_EscapeStair_C", "BP_FixedStairDown_C", "BP_FixedStairEscape_C",
)
_RGL_TERMINAL_PORTALS = (
    "BP_FloorPortal_C", "BP_PedestalPortalScrollDown_C", "BP_PedestalPortalScrollEscape_C",
    "BP_EndlessPortalEscape_C",
)


def rgl_safety_vector(components):
    x, y, z = components
    return f"(X={x},Y={y},Z={z})"


def rgl_safety_note(flow, message):
    prefix = value("KismetStringLibrary", "Concat_StrStr", A="DND RGL safety ", B=rr_field("Token"))
    line = value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=" " + message)
    return after(flow, call(
        "KismetSystemLibrary", "PrintString", InString=line, bPrintToScreen="false", bPrintToLog="true",
    ))


def rgl_safety_class_match(flow, class_name, names):
    matched = []
    for name in names:
        yes, flow = branch(flow, rr_same_string(class_name, name))
        matched.append(yes)
    return join(*matched), flow


g = rr_graph("RglRetireRoomSafety")
source = store(entry(), "RglSafetyReady", "false")
source = rr_run(source, "RglRetireVaultGate")
for name in _RGL_BOUNDARY_WALLS:
    wall = get(name)
    present, absent = branch(source, valid(wall))
    disabled = after(present, call("PrimitiveComponent", "SetCollisionEnabled", self=wall, NewType="NoCollision"))
    source = join(disabled, absent)


g = rr_graph("RglPrepareRoomSafety")
source, _ = branch(entry(), value("Actor", "HasAuthority"))
_, source = branch(source, get("RglSafetyReady"))
source = rr_run(source, "RglSuppressRoomExits")
source, failed = branch(source, get("RglSafetySuppressionOk"))
rgl_safety_note(failed, "room exit volume was not recognized")
source = rr_run(source, "RglPrepareVaultGate")
source, failed = branch(source, get("RglVaultGateReady"))
rgl_safety_note(failed, "ruins vault gate could not be sealed")

walls = {name: get(name) for name in _RGL_BOUNDARY_WALLS}
for wall in walls.values():
    source, missing = branch(source, valid(wall))
    rgl_safety_note(missing, "missing wall component")

room_transform = rr_math("MakeTransform", Location=rr_field("Origin"), Rotation=rr_field("Rotation"))
for name, (center, extent) in _RGL_BOUNDARY_WALLS.items():
    wall = walls[name]
    location = rr_math("TransformLocation", T=room_transform, Location=rgl_safety_vector(center))
    transform = rr_math("MakeTransform", Location=location, Rotation=rr_field("Rotation"))
    source = after(source, call(
        "SceneComponent", "K2_SetWorldTransform", self=wall, NewTransform=transform, bSweep="false", bTeleport="true",
    ))
    source = after(source, call(
        "BoxComponent", "SetBoxExtent", self=wall, InBoxExtent=rgl_safety_vector(extent), bUpdateOverlaps="false",
    ))
    source = after(source, call("PrimitiveComponent", "SetCollisionObjectType", self=wall, Channel="ECC_WorldStatic"))
    source = after(source, call("PrimitiveComponent", "SetCollisionResponseToAllChannels", self=wall, NewResponse="ECR_Ignore"))
    source = after(source, call(
        "PrimitiveComponent", "SetCollisionResponseToChannel", self=wall, Channel="ECC_Pawn", NewResponse="ECR_Block",
    ))
    source = after(source, call("PrimitiveComponent", "SetCollisionEnabled", self=wall, NewType="QueryOnly"))

for wall in walls.values():
    source, inactive = branch(source, value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=wall))
    retired = rr_run(inactive, "RglRetireRoomSafety")
    rgl_safety_note(retired, "wall collision could not be enabled")

source = store(source, "RglSafetyReady", "true")
rgl_safety_note(source, "perimeter active")


g = rr_graph("RglSuppressRoomExits")
source = store(entry(), "RglSafetySuppressionOk", "true")
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
loop = foreach(after(source, scan), (scan, "OutActors"))
actor = loop, "Array Element"
live, _ = branch((loop, "LoopBody"), valid(actor))
soft_class = value("KismetSystemLibrary", "Conv_ClassToSoftClassReference",
                   Class=value("GameplayStatics", "GetObjectClass", Object=actor))
full_class = value("KismetSystemLibrary", "Conv_SoftClassReferenceToString", SoftClassReference=soft_class)
class_parts = value("KismetStringLibrary", "ParseIntoArray", SourceString=full_class, Delimiter=".")
class_name = call("KismetArrayLibrary", "Array_Get", TargetArray=class_parts,
                  Index=value("KismetArrayLibrary", "Array_LastIndex", TargetArray=class_parts)), "Item"
stairs, other = rgl_safety_class_match(live, class_name, _RGL_FIXED_STAIRS)
portals, other = rgl_safety_class_match(other, class_name, _RGL_TERMINAL_PORTALS)
room_layers = (rr_field("A"), rr_field("D"), rr_field("S"))

# Fixed stairs own pieces of traversable scenery. Retire just the known
# overlap trigger and its opening timer. Leave the remaining stair collision.
stairs, _ = rr_in_scope(stairs, actor, room_layers)
box = value("Actor", "GetComponentByClass", self=actor, ComponentClass="/Script/Engine.BoxComponent")
stairs, missing = branch(stairs, valid(box))
stairs, unexpected = branch(stairs, rr_same_string(value("KismetSystemLibrary", "GetObjectName", Object=box), "Box"))
store(join(missing, unexpected), "RglSafetySuppressionOk", "false")
stairs = after(stairs, call(
    "PrimitiveComponent", "SetGenerateOverlapEvents", self=box, bInGenerateOverlapEvents="false",
))
stairs = after(stairs, call("KismetSystemLibrary", "K2_ClearTimer", Object=actor, FunctionName="OpenExit"))
rgl_safety_note(stairs, "fixed stair exit disabled")

# Standalone exit props can arm themselves later, so remove them from the
# selected room. The result-window extraction actor lives in PersistentLevel.
portals, _ = rr_in_scope(portals, actor, room_layers)
portals = after(portals, call("Actor", "SetActorEnableCollision", self=actor, bNewActorEnableCollision="false"))
portals = after(portals, call("Actor", "K2_DestroyActor", self=actor))
rgl_safety_note(portals, "preplaced portal removed")

# Remove a native interactive exterior prop if one was initialized. Its
# collision and visual replacement are installed before the player transfer.
exterior, _ = branch(other, rr_same_string(class_name, "BP_BossReward_DoubleStoneDoor_C"))
exterior, _ = branch(exterior, rr_field("BossStage"))
streamed, persistent = rr_in_scope(exterior, actor, (rr_field("D"),))
actor_level = value("Actor", "GetLevel", self=actor)
manager_level = value("Actor", "GetLevel", self=current_manager())
persistent, _ = branch(persistent, equal(actor_level, manager_level))
exterior = join(streamed, persistent)
room = rr_math("MakeTransform", Location=rr_field("Origin"), Rotation=rr_field("Rotation"))
door_local = rr_math("InverseTransformLocation", T=room, Location=position(actor))
for path, gate in _RGL_VAULT_GATES.items():
    picked, exterior = branch(exterior, rr_same_string(rr_field("PathD"), path))
    matches = []
    for point in (gate["marker"], gate["seal"]):
        delta = rr_math("Subtract_VectorVector", A=door_local, B=rgl_safety_vector(point))
        within = rr_math("Less_DoubleDouble", A=rr_math("VSize", A=delta), B=str(_RGL_VAULT_MATCH_RADIUS))
        found, picked = branch(picked, within)
        matches.append(found)
    removed = after(join(*matches), call(
        "Actor", "SetActorEnableCollision", self=actor, bNewActorEnableCollision="false",
    ))
    removed = after(removed, call("Actor", "K2_DestroyActor", self=actor))
    rgl_safety_note(removed, "interactive exterior vault door retired")


def rgl_vault_transform(local_position, yaw):
    # K2's inline rotation literal can silently lose the local yaw. The
    # original two doorframes are perpendicular even in an unrotated room.
    turn = rr_math("MakeRotator", Roll="0", Pitch="0", Yaw=str(yaw))
    unit_scale = rgl_safety_vector((1, 1, 1))
    local = rr_math("MakeTransform", Location=rgl_safety_vector(local_position), Rotation=turn, Scale=unit_scale)
    room = rr_math("MakeTransform", Location=rr_field("Origin"), Rotation=rr_field("Rotation"))
    return rr_math("ComposeTransforms", A=local, B=room)


g = rr_graph("RglRetireVaultGate")
source = store(entry(), "RglVaultGateReady", "false")
mesh = get("RglVaultGateMesh")
body = get("RglVaultGateBody")
present, absent = branch(source, valid(mesh))
hidden = after(present, call("SceneComponent", "SetVisibility", self=mesh,
                             bNewVisibility="false", bPropagateToChildren="false"))
present, _ = branch(join(hidden, absent), valid(body))
after(present, call("PrimitiveComponent", "SetCollisionEnabled", self=body, NewType="NoCollision"))


g = rr_graph("RglPrepareVaultGate")
# Each graph needs its own member reads, even for the same two components.
mesh = get("RglVaultGateMesh")
body = get("RglVaultGateBody")
source = rr_run(entry(), "RglRetireVaultGate")
boss_stage, normal = branch(source, rr_field("BossStage"))
unmatched = boss_stage
for path, gate in _RGL_VAULT_GATES.items():
    picked, unmatched = branch(unmatched, rr_same_string(rr_field("PathD"), path))
    picked, _ = branch(picked, valid(mesh))
    picked, _ = branch(picked, valid(body))
    system = "KismetSystemLibrary"
    soft = value(system, "MakeSoftObjectPath", PathString=_RGL_VAULT_MESH)
    load = call(system, "LoadAsset_Blocking",
                Asset=value(system, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft))
    picked, stone = crypt_cast_widget(after(picked, load), (load, "ReturnValue"), u.SkeletalMesh.static_class())
    picked = after(picked, call("SkinnedMeshComponent", "SetSkinnedAssetAndUpdate", self=mesh,
                               NewMesh=stone, bReinitPose="true"))
    picked, _ = branch(picked, equal(value("SkeletalMeshComponent", "GetSkeletalMeshAsset", self=mesh), stone))
    x, y, z = gate["seal"]
    yaw = gate["yaw"]
    for part, point in ((mesh, gate["seal"]), (body, (x, y, z + _RGL_VAULT_BLOCK_HEIGHT))):
        picked = after(picked, call(
            "SceneComponent", "K2_SetWorldTransform", self=part,
            NewTransform=rgl_vault_transform(point, yaw), bSweep="false", bTeleport="true",
        ))
    picked = after(picked, call("BoxComponent", "SetBoxExtent", self=body,
                              InBoxExtent=rgl_safety_vector(_RGL_VAULT_BLOCK_HALF_EXTENT), bUpdateOverlaps="false"))
    picked = after(picked, call("PrimitiveComponent", "SetCollisionObjectType", self=body, Channel="ECC_WorldStatic"))
    # The gate occupies the doorframe as solid scenery. Include custom object
    # channels in the response table so movement sweeps are not Pawn-only.
    picked = after(picked, call("PrimitiveComponent", "SetCollisionResponseToAllChannels",
                              self=body, NewResponse="ECR_Block"))
    picked = after(picked, call("PrimitiveComponent", "SetCollisionEnabled", self=body, NewType="QueryOnly"))
    picked, _ = branch(picked, value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=body))
    picked = after(picked, call("SceneComponent", "SetVisibility", self=mesh,
                              bNewVisibility="true", bPropagateToChildren="false"))
    ready = store(picked, "RglVaultGateReady", "true")
    rgl_safety_note(ready, "ruins vault gate sealed")

store(join(normal, unmatched), "RglVaultGateReady", "true")
