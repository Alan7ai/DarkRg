"""Inlined editor graph for one native pedestal per eligible Crypt module."""

PORTAL_SYS = "KismetSystemLibrary"
PORTAL_MATH = "KismetMathLibrary"


def portal_when(edge, condition):
    return branch(edge, condition)[0]


def portal_write(edge, field, index, item):
    return after(edge, call("KismetArrayLibrary", "Array_Set", TargetArray=get(field), Index=index, Item=item))


def portal_named(actor, name):
    return value("KismetStringLibrary", "EqualEqual_StrStr",
                 A=value(PORTAL_SYS, "GetObjectName", Object=actor), B=name)


def portal_save_note(edge, field, text):
    saved, unsaved = floor1_save(floor1_record(edge, field, text))
    return join(saved, unsaved)


def portal_capsule_contact(edge, box, player):
    capsule = value("Actor", "GetComponentByClass", self=player, ComponentClass="/Script/Engine.CapsuleComponent")
    outside, no_capsule = branch(edge, valid(capsule))
    center = value("SceneComponent", "K2_GetComponentLocation", self=capsule)
    axis = value("SceneComponent", "GetUpVector", self=capsule)
    radius = value("CapsuleComponent", "GetScaledCapsuleRadius", self=capsule)
    shaft = value("CapsuleComponent", "GetScaledCapsuleHalfHeight_WithoutHemisphere", self=capsule)
    extent = value("BoxComponent", "GetScaledBoxExtent", self=box)
    bound = value(PORTAL_MATH, "Add_DoubleDouble", A=value(PORTAL_MATH, "VSize", A=extent),
                  B=value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=capsule))
    box_center = value("SceneComponent", "K2_GetComponentLocation", self=box)
    outside, distant = branch(outside, value(PORTAL_MATH, "LessEqual_DoubleDouble", B=bound,
                                             A=value(PORTAL_MATH, "Vector_Distance", V1=center, V2=box_center)))
    offset = value(PORTAL_MATH, "Multiply_VectorFloat", A=axis, B=shaft)
    samples = (center,
               value(PORTAL_MATH, "Subtract_VectorVector", A=center, B=offset),
               value(PORTAL_MATH, "Add_VectorVector", A=center, B=offset))
    # Query the real rotated Box without generating its native overlap event.
    hits = []
    for sample in samples:
        probe = call("PrimitiveComponent", "K2_SphereOverlapComponent", self=box,
                     InSphereCentre=sample, InSphereRadius=radius, bTraceComplex="false",
                     bShowTrace="false", bPersistentShowTrace="false")
        hit, outside = branch(after(outside, probe), (probe, "ReturnValue"))
        hits.append(hit)
    return join(*hits), join(outside, no_capsule, distant)


def unregistered_portal(edge, stream, index):
    edge = portal_when(edge, valid(stream))
    edge = portal_when(edge, value("LevelStreaming", "IsLevelVisible", self=stream))
    level = value("LevelStreaming", "GetLoadedLevel", self=stream)
    edge = portal_when(edge, valid(level))
    existing = read_item("CryptPortalGates", index)
    checked, missing = branch(edge, valid(existing))
    _, moved = branch(checked, equal(value("Actor", "GetLevel", self=existing), level))
    return join(missing, moved), level


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptPortals")
portal_update = portal_when(entry(), phase(6))
portal_update = portal_when(portal_update, value("Actor", "HasAuthority"))

for marker_type in ("BP_GameSpawner_C", "BP_FloorPortal_C"):
    points = [(slot, point) for slot, point in enumerate(crypt_portal_plan)
              if not point["reuse"] and point["marker_class"] == marker_type]
    checking = store(portal_update, "CryptPortalNeedsScan", "false")
    for slot, point in points:
        checking = after(checking, call(manager_class, "FlagCryptPortalScan", Index=str(slot),
                                        PortalStream=crypt_a_stream(point["module"])))
    pending, up_to_date = branch(checking, get("CryptPortalNeedsScan"))
    skips = [up_to_date]
    if marker_type == "BP_FloorPortal_C":
        marker_class = get("CryptLegacyPortalMarkerClass")
        pending, no_legacy_markers = branch(pending,
            value(PORTAL_SYS, "IsValidClass", Class=marker_class))
        skips.append(no_legacy_markers)
    else:
        marker_class = spawner_class.get_path_name()
    candidates = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=marker_class)
    pending = after(pending, candidates)
    for slot, point in points:
        pending = after(pending, call(manager_class, "UpdateCryptPortal",
            Index=str(slot), ModuleName=point["module"], PortalStream=crypt_a_stream(point["module"]),
            Candidates=(candidates, "OutActors"), MarkerName=point["marker"], PropsPath=point["props"],
            PortalClassName=point["portal_class"], IsRed=str(point["red"]).lower()))
    portal_update = join(pending, *skips)
journal = portal_when(portal_update, get("CryptPortalJournalDirty"))
saved, _ = floor1_save(journal)
store(saved, "CryptPortalJournalDirty", "false")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FlagCryptPortalScan")
params = entry()[0]
_, checking = branch(entry(), get("CryptPortalNeedsScan"))
needed, _ = unregistered_portal(checking, (params, "PortalStream"), (params, "Index"))
store(needed, "CryptPortalNeedsScan", "true")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptPortal")
params = entry()[0]
portal_index = params, "Index"
create, portal_level = unregistered_portal(entry(), (params, "PortalStream"), portal_index)

# The module-local name identifies the generic point even when two streamed A
# levels use the same BP_GameSpawner_C suffix. No world-space assumption is
# needed for rotated modules or the CenterTower's four-cell footprint.
marker_loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(marker_loop, "Array", (params, "Candidates"))
after(create, marker_loop, "Exec")
marker = marker_loop, "Array Element"
match = portal_when((marker_loop, "LoopBody"), valid(marker))
match = portal_when(match, equal(value("Actor", "GetLevel", self=marker), portal_level))
match = portal_when(match, portal_named(marker, (params, "MarkerName")))

props_path = value(PORTAL_SYS, "MakeSoftObjectPath", PathString=(params, "PropsPath"))
props = value(PORTAL_SYS, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=props_path)
props_id = value(PORTAL_SYS, "GetPrimaryAssetIdFromSoftObjectReference", SoftObjectReference=props)
match = portal_when(match, value(PORTAL_SYS, "IsValidPrimaryAssetId", PrimaryAssetId=props_id))
portal_transform = value(PORTAL_MATH, "MakeTransform", Location=position(marker), Rotation=rotation(marker))
portal_spawner_class = spawner_class.get_path_name()
begin = call("GameplayStatics", "BeginDeferredActorSpawnFromClass", ActorClass=portal_spawner_class,
             SpawnTransform=portal_transform, CollisionHandlingOverride="AlwaysSpawn", Owner=marker)
pending = begin, "ReturnValue"
match = portal_when(after(match, begin), valid(pending))
finish = call("GameplayStatics", "FinishSpawningActor", Actor=pending, SpawnTransform=portal_transform)
portal_spawner = finish, "ReturnValue"
match, failed_finish = branch(after(match, finish), valid(portal_spawner))
after(failed_finish, call("Actor", "K2_DestroyActor", self=pending))
match, bad_spawner_level = branch(match, equal(value("Actor", "GetLevel", self=portal_spawner), portal_level))
match, typed_spawner = cargo_chest_cast(match, portal_spawner, spawner_class)
spawn = call(portal_spawner_class, "SpawnProps", self=typed_spawner, InPropsData=props, bInPreview="false")
portal = spawn, "ReturnValue"
match, no_portal = branch(after(match, spawn), valid(portal))
match, bad_portal_level = branch(match, equal(value("Actor", "GetLevel", self=portal), portal_level))
portal_type = value("KismetSystemLibrary", "GetClassDisplayName",
                    Class=value("GameplayStatics", "GetObjectClass", Object=portal))
match, bad_portal_type = branch(match, value("KismetStringLibrary", "EqualEqual_StrStr",
                                           A=portal_type, B=(params, "PortalClassName")))
asc = value("/Script/GameplayAbilities.AbilitySystemBlueprintLibrary", "GetAbilitySystemComponent", Actor=portal)
match, no_asc = branch(match, valid(asc))

red, blue = branch(match, (params, "IsRed"))
portal_box = value("Actor", "GetComponentByClass", self=portal, ComponentClass="/Script/Engine.BoxComponent")
red, no_box = branch(red, valid(portal_box))
red, wrong_box = branch(red, portal_named(portal_box, "Box"))
# The stock Down pedestal remains interactable and opens its native volume.
# Only the end-of-floor overlap callback is disabled. The local manager
# dispatches from the volume geometry after the player opens and enters it.
red = after(red, call("PrimitiveComponent", "SetGenerateOverlapEvents", self=portal_box,
                       bInGenerateOverlapEvents="false"))
destroy_portal = join(bad_portal_level, bad_portal_type, no_asc, no_box, wrong_box)
destroyed = after(destroy_portal, call("Actor", "K2_DestroyActor", self=portal))
after(join(destroyed, bad_spawner_level, (typed_spawner[0], "CastFailed"), no_portal),
      call("Actor", "K2_DestroyActor", self=portal_spawner))

registered = portal_write(join(red, blue), "CryptPortalGates", portal_index, portal)
registered = portal_write(registered, "CryptPortalTouchLatched", portal_index, "false")
registered = portal_write(registered, "CryptPortalOpenObserved", portal_index, "false")
portal_receipt = value("KismetStringLibrary", "Concat_StrStr", A=(params, "ModuleName"), B=value(
    "KismetStringLibrary", "Concat_StrStr", A="|", B=value(PORTAL_SYS, "GetPathName", Object=portal)))
registered = floor1_record(registered, "CryptPortalPlaced", portal_receipt)
registered = store(registered, "CryptPortalJournalDirty", "true")
after(registered, marker_loop, "Break")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptRedPortals")
contact = portal_when(entry(), phase(6))
contact = portal_when(contact, value("Actor", "HasAuthority"))
contact = portal_when(contact, value(PORTAL_MATH, "GreaterEqual_DoubleDouble", A=now(), B=get("CryptPortalNextContactCheck")))
contact = store(contact, "CryptPortalNextContactCheck", value(PORTAL_MATH, "Add_DoubleDouble", A=now(), B="0.05"))
for slot, point in enumerate(crypt_portal_plan):
    if point["red"]:
        contact = after(contact, call(manager_class, "CheckCryptRedPortal", Index=str(slot), ModuleName=point["module"]))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptRedPortal")
params = entry()[0]
portal_index = params, "Index"
player = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
player_controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
contact = portal_when(entry(), phase(6))
contact = portal_when(contact, valid(player))
contact = portal_when(contact, equal(player, get("Traveler")))
contact = portal_when(contact, valid(player_controller))
contact = portal_when(contact, equal(player_controller, get("OriginalController")))
portal = read_item("CryptPortalGates", portal_index)
contact = portal_when(contact, valid(portal))
portal_box = value("Actor", "GetComponentByClass", self=portal, ComponentClass="/Script/Engine.BoxComponent")
contact = portal_when(contact, valid(portal_box))
extent = value("BoxComponent", "GetUnscaledBoxExtent", self=portal_box)
profile = value("PrimitiveComponent", "GetCollisionProfileName", self=portal_box)
open_box = value(PORTAL_MATH, "BooleanAND", A=value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=portal_box),
    B=value(PORTAL_MATH, "Greater_DoubleDouble", A=value(PORTAL_MATH, "VSize", A=extent), B="1.0"))
opened, closed = branch(contact, open_box)
portal_write(closed, "CryptPortalTouchLatched", portal_index, "false")
observed, first_open = branch(opened, read_item("CryptPortalOpenObserved", portal_index))
first_open = portal_write(first_open, "CryptPortalOpenObserved", portal_index, "true")
profile_name = value("KismetStringLibrary", "Conv_NameToString", InName=profile)
open_details = value("KismetStringLibrary", "Concat_StrStr", A=(params, "ModuleName"), B=value(
    "KismetStringLibrary", "Concat_StrStr", A="|", B=profile_name))
first_open = portal_save_note(first_open, "CryptRedPortalOpened", open_details)

hit, outside = portal_capsule_contact(join(observed, first_open), portal_box, player)
portal_write(outside, "CryptPortalTouchLatched", portal_index, "false")
_, inside = branch(hit, read_item("CryptPortalTouchLatched", portal_index))
inside = portal_write(inside, "CryptPortalTouchLatched", portal_index, "true")
escape_pending, inside = branch(inside, get("CryptStairActivationPending"))
move_locked, inside = branch(inside, value("Controller", "IsMoveInputIgnored", self=player_controller))
for blocked, reason in ((escape_pending, "escape-pending"), (move_locked, "move-locked")):
    detail = value("KismetStringLibrary", "Concat_StrStr", A=(params, "ModuleName"), B="|" + reason)
    portal_save_note(blocked, "CryptRedPortalTouchBlocked", detail)
inside = portal_save_note(inside, "CryptRedPortalContact", (params, "ModuleName"))
after(inside, call(manager_class, "EnterCryptTransit"))
