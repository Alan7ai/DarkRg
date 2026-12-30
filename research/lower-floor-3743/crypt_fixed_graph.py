# Inlined into the manager after the accepted Crypt neighbor and stair helpers.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptStairExitAttempt")
helper = get("CryptStairHelper")
helper_spawner = get("CryptStairHelperSpawner")
live, missing = branch(entry(), valid(helper))
stale_lock, missing = branch(missing, get("CryptStairActivationPending"))
missing = join(store(stale_lock, "CryptStairActivationPending", "false"), missing)
pending, expired = branch(live, get("CryptStairActivationPending"))
timed_out, waiting = branch(pending, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                         A=now(), B=get("CryptStairAttemptUntil")))
helper_box = value("Actor", "GetComponentByClass", self=helper, ComponentClass="/Script/Engine.BoxComponent")
has_box, no_box = branch(timed_out, valid(helper_box))
closed = after(has_box, call("PrimitiveComponent", "SetGenerateOverlapEvents", self=helper_box,
                            bInGenerateOverlapEvents="false"))
closed = after(closed, call("PrimitiveComponent", "SetCollisionProfileName", self=helper_box,
                            InCollisionProfileName="NoCollision", bUpdateOverlaps="true"))
released = store(join(closed, no_box), "CryptStairActivationPending", "false")

_, needs_arm = branch(waiting, get("CryptStairHelperArmed"))
ready = stair_gate(needs_arm, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                    A=now(), B=get("CryptStairHelperArmAfter")))
ready = stair_gate(ready, valid(helper_box))
ready, stair_player = crypt_stair_player(ready)
ready = store(ready, "CryptStairHelperArmed", "true")
ready = after(ready, call("PrimitiveComponent", "SetGenerateOverlapEvents", self=helper_box,
                          bInGenerateOverlapEvents="true"))
# The stock escape Blueprint calls UpdatePortalBox after its native PortalOpen.
# The helper's timer calls PortalOpen directly, so mirror the open Box update.
armed = after(ready, call("PrimitiveComponent", "SetCollisionProfileName", self=helper_box,
                          InCollisionProfileName="Aura", bUpdateOverlaps="true"))
armed = stair_time(armed, "CryptStairBoxArmed")
overlapping, no_overlap = branch(armed, value("PrimitiveComponent", "IsOverlappingActor", self=helper_box,
                                              Other=stair_player))
overlapping = stair_path(overlapping, "CryptStairHelperOverlap", helper)
# Eligibility just before the profile update confirms input was enabled. An
# overlap that synchronously locks it is evidence of this helper consuming it.
accepted, no_lock = branch(overlapping, value("Controller", "IsMoveInputIgnored", self=get("OriginalController")))
accepted = stair_path(accepted, "CryptStairHelperAccepted", helper)
floor1_save(join(accepted, no_lock, no_overlap))

# The native exit can still use the helper during fade. Retain the actor while
# input is locked, with its Box disabled and the shared pending flag released.
cleanup, _ = crypt_stair_player(join(expired, released))
cleanup = stair_path(cleanup, "CryptStairAttemptReleased", helper)
cleanup = after(cleanup, call("Actor", "K2_DestroyActor", self=helper))
cleanup = reset_ref(cleanup, "CryptStairHelper")
has_spawner, _ = branch(join(cleanup, missing), valid(helper_spawner))
removed = after(has_spawner, call("Actor", "K2_DestroyActor", self=helper_spawner))
removed = reset_ref(removed, "CryptStairHelperSpawner")
floor1_save(removed)


fixed_down_class_path = ("/Game/DungeonCrawler/Props/Common/Trigger/DungeonExit/"
                         "BP_DownStair.BP_DownStair_C")
fixed_stream_paths = [path for module in neighbors for path in module["layers"]]
fixed_down_slots = [fixed_stream_paths.index(path) for path in crypt_fixed_down_layers]

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptDownStairs")
active = stair_gate(entry(), phase(6))
down_class = get("CryptDownStairClass")
loaded, not_loaded = branch(active, value("KismetSystemLibrary", "IsValidClass", Class=down_class))
soft_path = value("KismetSystemLibrary", "MakeSoftClassPath", PathString=fixed_down_class_path)
soft_class = value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=soft_path)
load_down_class = call("KismetSystemLibrary", "LoadClassAsset_Blocking", AssetClass=soft_class)
resolved = load_down_class, "ReturnValue"
ready = stair_gate(after(not_loaded, load_down_class), value("KismetSystemLibrary", "IsValidClass", Class=resolved))
ready = after(ready, call("KismetSystemLibrary", "SetClassPropertyByName", Object=current_manager(),
                          PropertyName="CryptDownStairClass", Value=resolved))
find_stairs = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=down_class)
stairs = foreach(after(join(loaded, ready), find_stairs), (find_stairs, "OutActors"))
down_stair = stairs, "Array Element"
placed = stair_gate((stairs, "LoopBody"), valid(down_stair))
registered = value("KismetArrayLibrary", "Array_Contains", TargetArray=get("CryptDownStairs"), ItemToFind=down_stair)
_, placed = branch(placed, registered)
placed = stair_gate(placed, value("KismetStringLibrary", "StartsWith",
    SourceString=value("KismetSystemLibrary", "GetObjectName", Object=down_stair),
    InPrefix="BP_FixedStairDown_C"))

# Match the loaded Level object of each source-map slot. Its package name
# changes when LoadLevelInstance creates the local streaming level.
source_level = value("Actor", "GetLevel", self=down_stair)
matches = []
for slot in fixed_down_slots:
    stream = read_item("CryptLayerHandles", str(slot))
    has_stream, waiting = branch(placed, valid(stream))
    level = value("LevelStreaming", "GetLoadedLevel", self=stream)
    matched, other_level = branch(has_stream, equal(level, source_level))
    matches.append(matched)
    placed = join(waiting, other_level)
placed = join(*matches)
box = value("Actor", "GetComponentByClass", self=down_stair, ComponentClass="/Script/Engine.BoxComponent")
placed = stair_gate(placed, valid(box))
placed = stair_gate(placed, component_is_box(box))
placed = after(placed, call("KismetSystemLibrary", "SetDoublePropertyByName",
                            Object=down_stair, PropertyName="DelaySecToOpen", Value="86400.0"))
# OpenExit still owns the gate, effects and collision profile. Suppress its
# native overlap event so contact uses the local waiting room entry.
placed = after(placed, call("PrimitiveComponent", "SetGenerateOverlapEvents", self=box,
                            bInGenerateOverlapEvents="false"))
placed = append(placed, "CryptDownStairs", down_stair)
placed = stair_path(placed, "CryptDownStairPlaced", down_stair)
remaining = value("KismetMathLibrary", "Subtract_DoubleDouble", A=get("CryptStairDeadline"), B=now())
after(placed, call("KismetSystemLibrary", "K2_SetTimer", Object=down_stair, FunctionName="OpenExit",
                   Time=value("KismetMathLibrary", "FMax", A=remaining, B="0.001"), bLooping="false"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptDownStairContact")
active = stair_gate(entry(), phase(6))
_, active = branch(active, get("CryptStairActivationPending"))
active = stair_gate(active, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                A=now(), B=get("CryptStairDeadline")))
active, player = crypt_stair_player(active)
stairs = foreach(active, get("CryptDownStairs"))
down_stair = stairs, "Array Element"
contact = stair_gate((stairs, "LoopBody"), phase(6))
contact = stair_gate(contact, valid(down_stair))
contact = stair_gate(contact, value("Actor", "HasAuthority", self=down_stair))
box = value("Actor", "GetComponentByClass", self=down_stair, ComponentClass="/Script/Engine.BoxComponent")
contact = stair_gate(contact, valid(box))
profile = value("PrimitiveComponent", "GetCollisionProfileName", self=box)
queriable = value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=box)
center = value("SceneComponent", "K2_GetComponentLocation", self=box)
distance = value("KismetMathLibrary", "Vector_Distance", V1=position(player), V2=center)
near, far = branch(contact, value("KismetMathLibrary", "LessEqual_DoubleDouble", A=distance, B="350.0"))
known, observe = branch(near, value("KismetArrayLibrary", "Array_Contains",
                                   TargetArray=get("CryptDownStairProbeSeen"), ItemToFind=down_stair))
observe = append(observe, "CryptDownStairProbeSeen", down_stair)
probe_text = value("KismetSystemLibrary", "GetPathName", Object=down_stair)
for label, reading in (
    ("|pawn=", value("KismetStringLibrary", "Conv_VectorToString", InVec=position(player))),
    ("|box=", value("KismetStringLibrary", "Conv_VectorToString", InVec=center)),
    ("|extent=", value("KismetStringLibrary", "Conv_VectorToString",
                       InVec=value("BoxComponent", "GetScaledBoxExtent", self=box))),
    ("|profile=", value("KismetStringLibrary", "Conv_NameToString", InName=profile)),
    ("|query=", value("KismetStringLibrary", "Conv_BoolToString", InBool=queriable)),
):
    probe_text = value("KismetStringLibrary", "Concat_StrStr", A=probe_text,
                       B=value("KismetStringLibrary", "Concat_StrStr", A=label, B=reading))
saved, unsaved = floor1_save(floor1_record(observe, "CryptDownStairNearProbe", probe_text))
contact = stair_gate(join(far, known, saved, unsaved), queriable)
contact = stair_gate(contact, value("KismetMathLibrary", "EqualEqual_NameName", A=profile, B="DCCharacterOverlap"))
touching, outside = portal_capsule_contact(contact, box, player)
same_contact = equal(get("CryptDownStairLastContact"), down_stair)
reset_ref(stair_gate(outside, same_contact), "CryptDownStairLastContact")
_, entered = branch(touching, same_contact)
# If room loading is rolled back while the pawn is still on the stair,
# require a fresh contact before requesting the same transfer again.
entered = store(entered, "CryptDownStairLastContact", down_stair)
contact = stair_path(entered, "CryptDownStairTouched", down_stair)
saved, unsaved = floor1_save(contact)
after(join(saved, unsaved), call(L.generated_class(bp).get_path_name(), "EnterCryptTransit"))
