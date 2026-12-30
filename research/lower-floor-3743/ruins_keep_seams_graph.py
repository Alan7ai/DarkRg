# Inlined into the local manager after the existing Blueprint helpers.




def ruins_keep_note(source, status):
    return after(source, call(manager_class, "RecordRuinsKeepSeam", Status=status))


def ruins_keep_clear_spawn_wait(source):
    return store(source, "RuinsMissingConnectorScans", "0")


def ruins_keep_update(source, connector, hide_door):
    source, typed = cargo_chest_cast(source, connector, ruins_connector_class)
    for prop, flag in (("bWallHidden", "true"), ("bDoorHidden", str(hide_door).lower())):
        source = after(source, call("KismetSystemLibrary", "SetBoolPropertyByName",
                                   Object=connector, PropertyName=prop, Value=flag))
    return after(source, call(ruins_connector_class.get_path_name(), "OnUpdate", self=typed))


def ruins_keep_spawn_missing(source):
    _, pending = branch(source, get("RuinsKeepSpawnRequested"))
    marker = get("RuinsKeepMarker")
    matched = pending

    # The one-second timer needs four uninterrupted observations, spanning three seconds.
    scans = get("RuinsMissingConnectorScans")
    matched = store(matched, "RuinsMissingConnectorScans",
                    value("KismetMathLibrary", "Add_IntInt", A=scans, B="1"))
    ready, waiting = branch(matched, value("KismetMathLibrary", "GreaterEqual_IntInt", A=scans, B="4"))
    ruins_keep_note(waiting, "no-live-connector-marker-pair-confirmed")
    ready, _ = branch(ready, value("Actor", "HasAuthority", self=marker))
    ready, typed_marker = cargo_chest_cast(ready, marker, spawner_class)
    ready = store(ready, "RuinsKeepSpawnRequested", "true")
    ready = ruins_keep_note(ready, "native-connector-spawn-requested")
    path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString="@CONNECTOR_PROPS@")
    design = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=path)
    spawn = call(spawner_class.get_path_name(), "SpawnProps",
                 self=typed_marker, InPropsData=design, bInPreview="false")
    connector = spawn, "ReturnValue"
    existing, failed = branch(after(ready, spawn), valid(connector))
    ruins_keep_note(failed, "native-connector-spawn-returned-none")
    existing, typed_connector = cargo_chest_cast(existing, connector, ruins_connector_class)
    ruins_keep_note((typed_connector[0], "CastFailed"), "native-connector-spawn-returned-other-class")
    existing = store(existing, "RuinsKeepConnector", connector)
    ruins_keep_note(existing, "native-connector-spawn-returned-connector")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RepairRuinsKeepSeam")
source, not_ruins = branch(entry(), phase(0))
source, no_authority = branch(source, value("Actor", "HasAuthority"))
walker = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
source, no_walker = branch(source, valid(walker))
# All Ruins rooms use 3200 cm cells with two native slots per side. Only
# enumerate spawners when the player is within reach of a boundary.
coords = call("KismetMathLibrary", "BreakVector", InVec=position(walker))
near_axes = []
for axis in ("X", "Y"):
    offset = crypt_bool("Subtract_DoubleDouble", A=(coords, axis), B="1600")
    grid = crypt_bool("GridSnap_Float", Location=offset, GridSize="3200")
    delta = crypt_bool("Subtract_DoubleDouble", A=offset, B=grid)
    near_axes.append(crypt_bool("InRange_FloatFloat", Value=delta, Min="-750", Max="750",
                                InclusiveMin="true", InclusiveMax="true"))
source, far = branch(source, crypt_bool("BooleanOR", A=near_axes[0], B=near_axes[1]))
ruins_keep_clear_spawn_wait(join(not_ruins, no_authority, no_walker, far))

# Match actual marker instances from different streamed Ruins modules, at the
# same position. Interior doors and adjacent rooms without sockets never pair.
source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("RuinsNearMarkers")))
for field in ("RuinsMatchedFirst", "RuinsMatchedSecond"):
    source = after(source, g.add_set_member_variable_node(field))
source = store(source, "RuinsNearestDistance", "950")
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=spawner_class.get_path_name())
markers = foreach(after(source, scan), (scan, "OutActors"))
marker = markers, "Array Element"
near, _ = branch((markers, "LoopBody"), crypt_near(position(marker), position(walker), 950))
name = value("KismetSystemLibrary", "GetObjectName", Object=marker)
near, _ = branch(near, value("KismetStringLibrary", "StartsWith", SourceString=name, InPrefix="BP_RuinsModuleConnector_C_"))
level = crypt_current_level(marker)
path = value("KismetSystemLibrary", "GetPathName", Object=level)
for token in ("/Modules/Ruins/", "/DCLayout_", "_A_"):
    near, _ = branch(near, value("KismetStringLibrary", "Contains", SearchIn=path, Substring=token))
prior = foreach(near, get("RuinsNearMarkers"))
mate = prior, "Array Element"
_, other = branch((prior, "LoopBody"), equal(crypt_current_level(mate), level))
paired, _ = branch(other, crypt_near(position(mate), position(marker), 20))
distance = crypt_bool("Vector_Distance", V1=position(walker), V2=position(marker))
closer, _ = branch(paired, crypt_bool("Less_DoubleDouble", A=distance, B=get("RuinsNearestDistance")))
closer = store(closer, "RuinsMatchedFirst", mate)
closer = store(closer, "RuinsMatchedSecond", marker)
store(closer, "RuinsNearestDistance", distance)
append((prior, "Completed"), "RuinsNearMarkers", marker)
source, missing = branch((markers, "Completed"), valid(get("RuinsMatchedFirst")))
ruins_keep_clear_spawn_wait(missing)
source = store(source, "RuinsSlotMarkerCount", "0")
at_slot = foreach(source, get("RuinsNearMarkers"))
match, _ = branch((at_slot, "LoopBody"), crypt_near(position((at_slot, "Array Element")),
                                                     position(get("RuinsMatchedFirst")), 20))
store(match, "RuinsSlotMarkerCount", crypt_bool("Add_IntInt", A=get("RuinsSlotMarkerCount"), B="1"))
source, ambiguous = branch((at_slot, "Completed"), crypt_bool("EqualEqual_IntInt",
                            A=get("RuinsSlotMarkerCount"), B="2"))
ruins_keep_clear_spawn_wait(ambiguous)
same = equal(get("RuinsMatchedFirst"), get("RuinsKeepMarker"))
reverse = equal(get("RuinsMatchedFirst"), get("RuinsStablesMarker"))
other_same = equal(get("RuinsMatchedSecond"), get("RuinsStablesMarker"))
other_reverse = equal(get("RuinsMatchedSecond"), get("RuinsKeepMarker"))
unchanged, changed = branch(source, crypt_bool("BooleanOR",
    A=crypt_bool("BooleanAND", A=same, B=other_same), B=crypt_bool("BooleanAND", A=reverse, B=other_reverse)))
changed = store(changed, "RuinsKeepMarker", get("RuinsMatchedFirst"))
changed = store(changed, "RuinsStablesMarker", get("RuinsMatchedSecond"))
for field in ("RuinsKeepPreparedConnector", "RuinsKeepNativeDoor"):
    changed = after(changed, g.add_set_member_variable_node(field))
changed = store(changed, "RuinsKeepLastStatus", "")
changed = store(changed, "RuinsKeepSpawnRequested", "false")
source = join(unchanged, ruins_keep_clear_spawn_wait(changed))
ruins_keep_point = position(get("RuinsKeepMarker"))
keep_level = crypt_current_level(get("RuinsKeepMarker"))
stable_level = crypt_current_level(get("RuinsStablesMarker"))
for field in ("RuinsKeepConnector", "RuinsStableConnector", "RuinsRetainedConnector", "RuinsDuplicateConnector"):
    source = after(source, g.add_set_member_variable_node(field))

source = store(source, "RuinsConnectorAmbiguous", "false")

# Both editor-placed names resolve to GameSpawner exports. Find live products by
# class and transformed location, then prove a side from the actor or owner's level.
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=ruins_connector_class.get_path_name())
connectors = foreach(after(source, scan), (scan, "OutActors"))
connector = connectors, "Array Element"
at_site, _ = branch((connectors, "LoopBody"), valid(connector))
at_site, _ = branch(at_site, crypt_near(position(connector), ruins_keep_point, 70))
connector_level = crypt_current_level(connector)
keep_side, other = branch(at_site, equal(connector_level, keep_level))
stable_side, unresolved = branch(other, equal(connector_level, stable_level))
owner = value("Actor", "GetOwner", self=connector)
owned, no_owner = branch(unresolved, valid(owner))
owner_level = crypt_current_level(owner)
keep_owned, other = branch(owned, equal(owner_level, keep_level))
stable_owned, unknown_owner = branch(other, equal(owner_level, stable_level))
store(join(no_owner, unknown_owner), "RuinsConnectorAmbiguous", "true")
for edge, field in (
    (join(keep_side, keep_owned), "RuinsKeepConnector"),
    (join(stable_side, stable_owned), "RuinsStableConnector"),
):
    repeated, first = branch(edge, valid(get(field)))
    store(repeated, "RuinsConnectorAmbiguous", "true")
    store(first, field, connector)

ambiguous, found = branch((connectors, "Completed"), get("RuinsConnectorAmbiguous"))
ruins_keep_note(ruins_keep_clear_spawn_wait(ambiguous), "ambiguous-source-connectors")
keep = get("RuinsKeepConnector")
stable = get("RuinsStableConnector")
with_keep, without_keep = branch(found, valid(keep))
with_stable, keep_only = branch(with_keep, valid(stable))
stable_only, missing = branch(without_keep, valid(stable))
ruins_keep_spawn_missing(missing)
paired, mismatch = branch(with_stable, crypt_near(position(keep), position(stable), 100))
ruins_keep_note(ruins_keep_clear_spawn_wait(mismatch), "connector-distance-mismatch")

prepared_connector = get("RuinsKeepPreparedConnector")
retain_stable, retain_keep = branch(paired, equal(prepared_connector, stable))
retain_stable = store(retain_stable, "RuinsDuplicateConnector", keep)
retain_keep = store(retain_keep, "RuinsDuplicateConnector", stable)
retain_stable = store(join(stable_only, retain_stable), "RuinsRetainedConnector", stable)
retain_keep = store(join(keep_only, retain_keep), "RuinsRetainedConnector", keep)
retained = get("RuinsRetainedConnector")
duplicate = get("RuinsDuplicateConnector")
matched = ruins_keep_clear_spawn_wait(join(retain_stable, retain_keep))
prepared, needs_update = branch(matched, equal(retained, prepared_connector))
needs_update = after(needs_update, g.add_set_member_variable_node("RuinsKeepNativeDoor"))
needs_update = store(ruins_keep_update(needs_update, retained, False), "RuinsKeepPreparedConnector", retained)

# A previously verified door stays associated with the same retained connector.
cached, find = branch(join(prepared, needs_update), valid(get("RuinsKeepNativeDoor")))
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=ruins_door_class.get_path_name())
doors = foreach(after(find, scan), (scan, "OutActors"))
door = doors, "Array Element"
found, _ = branch((doors, "LoopBody"), valid(door))
found, _ = branch(found, crypt_near(position(door), ruins_keep_point, 160))
found, _ = branch(found, value("Actor", "GetActorEnableCollision", self=door))
owned = equal(value("Actor", "GetOwner", self=door), retained)
attached = equal(value("Actor", "GetAttachParentActor", self=door), retained)
has_mate, single_candidate = branch(found, valid(duplicate))
mate_owned = equal(value("Actor", "GetOwner", self=door), duplicate)
mate_attached = equal(value("Actor", "GetAttachParentActor", self=door), duplicate)
_, separate = branch(has_mate, crypt_bool("BooleanOR", A=mate_owned, B=mate_attached))
found = join(single_candidate, separate)
retains_keep = equal(retained, keep)
door_level = crypt_current_level(door)
in_source = crypt_bool("BooleanOR",
    A=crypt_bool("BooleanAND", A=retains_keep, B=equal(door_level, keep_level)),
    B=crypt_bool("BooleanAND", A=crypt_bool("Not_PreBool", A=retains_keep), B=equal(door_level, stable_level)))
found, _ = branch(found, crypt_bool("BooleanOR", A=in_source, B=crypt_bool("BooleanOR", A=owned, B=attached)))
store(found, "RuinsKeepNativeDoor", door)
confirmed, unconfirmed = branch(join(cached, (doors, "Completed")), valid(get("RuinsKeepNativeDoor")))
ruins_keep_note(unconfirmed, "native-door-not-observed")

double, single = branch(confirmed, valid(duplicate))
ruins_keep_note(single, "single-connector-door-confirmed")
# Continue polling to verify the retained door after removal or a late mate appears.
double = ruins_keep_note(double, "paired-door-confirmed")
double = ruins_keep_update(double, duplicate, True)
double = after(double, call("Actor", "K2_DestroyActor", self=duplicate))
ruins_keep_note(double, "duplicate-connector-retired")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RecordRuinsKeepSeam")
status = entry()[0], "Status"
unchanged, changed = branch(entry(), value("KismetStringLibrary", "EqualEqual_StrStr",
                                          A=get("RuinsKeepLastStatus"), B=status))
existing, make = branch(changed, valid(get("RuinsKeepSeamRecord")))
record = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
created = store(after(make, record), "RuinsKeepSeamRecord", (record, "ReturnValue"))
write, _ = branch(join(existing, created), valid(get("RuinsKeepSeamRecord")))
events = g.add_get_member_variable_node("Events", record_class.get_path_name())
wire(events, "self", get("RuinsKeepSeamRecord"))
line = status
for label, detail in (
    ("location", value("KismetStringLibrary", "Conv_VectorToString", InVec=position(get("RuinsKeepMarker")))),
    ("time", hallway_text("real", now())),
    ("keep", hallway_text("object", get("RuinsKeepConnector"))),
    ("stables", hallway_text("object", get("RuinsStableConnector"))),
    ("retained", hallway_text("object", get("RuinsRetainedConnector"))),
    ("door", hallway_text("object", get("RuinsKeepNativeDoor"))),
    ("keepMarker", hallway_text("object", get("RuinsKeepMarker"))),
    ("stablesMarker", hallway_text("object", get("RuinsStablesMarker"))),
):
    part = value("KismetStringLibrary", "Concat_StrStr", A=line, B=" | " + label + "=")
    line = value("KismetStringLibrary", "Concat_StrStr", A=part, B=detail)
write = after(write, call("KismetArrayLibrary", "Array_Add", TargetArray=(events, "Events"), NewItem=line))
save = call("GameplayStatics", "SaveGameToSlot", SaveGameObject=get("RuinsKeepSeamRecord"),
            SlotName="DNDRuinsKeepSeam3743", UserIndex="0")
saved, _ = branch(after(write, save), (save, "ReturnValue"))
store(saved, "RuinsKeepLastStatus", status)
