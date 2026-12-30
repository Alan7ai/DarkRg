"""Apply the existing Ruins door repair to every nearby verified door slot."""

_SCAN = r'''
def ruins_slot_get(field):
    return read_item(field, get("RuinsRepairIndex"))


def ruins_slot_set(source, field, item):
    return after(source, call("KismetArrayLibrary", "Array_Set", TargetArray=get(field),
                             Index=get("RuinsRepairIndex"), Item=item, bSizeToFit="true"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RepairRuinsKeepSeam")
source, not_ruins = branch(entry(), phase(0))
not_ruins, _ = branch(not_ruins, crypt_bool("Greater_IntInt",
    A=value("KismetArrayLibrary", "Array_Length", TargetArray=get("RuinsRepairFirst")), B="0"))
for field in ("RuinsRepairFirst", "RuinsRepairSecond", "RuinsKeepPreparedConnector", "RuinsKeepNativeDoor",
              "RuinsKeepLastStatus", "RuinsKeepSpawnRequested", "RuinsMissingConnectorScans", "RuinsRepairLastScan"):
    not_ruins = after(not_ruins, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
source, _ = branch(source, value("Actor", "HasAuthority"))
source = store(source, "RuinsRepairScan", crypt_bool("Add_IntInt", A=get("RuinsRepairScan"), B="1"))
walker = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
source, _ = branch(source, valid(walker))
coords = call("KismetMathLibrary", "BreakVector", InVec=position(walker))
near_axes = []
for axis in ("X", "Y"):
    offset = crypt_bool("Subtract_DoubleDouble", A=(coords, axis), B="1600")
    grid = crypt_bool("GridSnap_Float", Location=offset, GridSize="3200")
    delta = crypt_bool("Subtract_DoubleDouble", A=offset, B=grid)
    near_axes.append(crypt_bool("InRange_FloatFloat", Value=delta, Min="-750", Max="750",
                               InclusiveMin="true", InclusiveMax="true"))
source, _ = branch(source, crypt_bool("BooleanOR", A=near_axes[0], B=near_axes[1]))

# Collect candidate pairs with the existing local range and authored marker
# filters. The second pass checks uniqueness with the complete marker list.
for field in ("RuinsNearMarkers", "RuinsPairFirst", "RuinsPairSecond"):
    source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=spawner_class.get_path_name())
markers = foreach(after(source, scan), (scan, "OutActors"))
marker = markers, "Array Element"
near, _ = branch((markers, "LoopBody"), valid(marker))
near, _ = branch(near, crypt_near(position(marker), position(walker), 950))
name = value("KismetSystemLibrary", "GetObjectName", Object=marker)
near, _ = branch(near, value("KismetStringLibrary", "StartsWith", SourceString=name,
                            InPrefix="BP_RuinsModuleConnector_C_"))
level = crypt_current_level(marker)
path = value("KismetSystemLibrary", "GetPathName", Object=level)
for token in ("/Modules/Ruins/", "/DCLayout_", "_A_"):
    near, _ = branch(near, value("KismetStringLibrary", "Contains", SearchIn=path, Substring=token))
prior = foreach(near, get("RuinsNearMarkers"))
mate = prior, "Array Element"
_, other = branch((prior, "LoopBody"), equal(crypt_current_level(mate), level))
paired, _ = branch(other, crypt_near(position(mate), position(marker), 20))
paired = append(paired, "RuinsPairFirst", mate)
append(paired, "RuinsPairSecond", marker)
append((prior, "Completed"), "RuinsNearMarkers", marker)

source, no_slots = branch((markers, "Completed"), crypt_bool("Greater_IntInt",
    A=value("KismetArrayLibrary", "Array_Length", TargetArray=get("RuinsPairFirst")), B="0"))
# Share the connector snapshot. Scan for doors only when the normal repair
# needs to verify an uncached door, at most once during this pass.
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=ruins_connector_class.get_path_name())
source = store(after(source, scan), "RuinsConnectorSnapshot", (scan, "OutActors"))
source = store(source, "RuinsDoorSnapshotReady", "false")
slots = foreach(source, get("RuinsPairFirst"))
after((slots, "LoopBody"), call(manager_class, "RepairRuinsSlot3744", First=(slots, "Array Element"),
        Second=read_item("RuinsPairSecond", (slots, "Array Index"))))
clean = join(no_slots, (slots, "Completed"))
for field in ("RuinsNearMarkers", "RuinsPairFirst", "RuinsPairSecond", "RuinsConnectorSnapshot", "RuinsDoorSnapshot"):
    clean = after(clean, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RepairRuinsSlot3744")
first, second = [(entry()[0], name) for name in ("First", "Second")]
source, _ = branch(entry(), valid(first))
source, _ = branch(source, valid(second))
source = store(source, "RuinsSlotMarkerCount", "0")
at_slot = foreach(source, get("RuinsNearMarkers"))
match, _ = branch((at_slot, "LoopBody"), crypt_near(position((at_slot, "Array Element")), position(first), 20))
store(match, "RuinsSlotMarkerCount", crypt_bool("Add_IntInt", A=get("RuinsSlotMarkerCount"), B="1"))
source, _ = branch((at_slot, "Completed"), crypt_bool("EqualEqual_IntInt", A=get("RuinsSlotMarkerCount"), B="2"))

def ruins_find_marker(marker):
    return value("KismetArrayLibrary", "Array_Find", TargetArray=get("RuinsRepairFirst"), ItemToFind=marker)

index = get("RuinsRepairIndex")
same, reverse = branch(source, crypt_bool("GreaterEqual_IntInt", A=ruins_find_marker(first), B="0"))
same = store(same, "RuinsRepairIndex", ruins_find_marker(first))
same, _ = branch(same, equal(ruins_slot_get("RuinsRepairSecond"), second))
reverse, new_slot = branch(reverse, crypt_bool("GreaterEqual_IntInt", A=ruins_find_marker(second), B="0"))
reverse = store(reverse, "RuinsRepairIndex", ruins_find_marker(second))
reverse, _ = branch(reverse, equal(ruins_slot_get("RuinsRepairSecond"), first))
new_slot = store(new_slot, "RuinsRepairIndex", value("KismetArrayLibrary", "Array_Length",
                                                   TargetArray=get("RuinsRepairFirst")))
# There are 80 authored interior slots in a 5x5 floor, plus exterior marker
# points that never pair. Bound retained per-round data even on a bad input.
new_slot, _ = branch(new_slot, crypt_bool("Less_IntInt", A=index, B="80"))
new_slot = append(new_slot, "RuinsRepairFirst", first)
new_slot = append(new_slot, "RuinsRepairSecond", second)
for field, default in (
    ("RuinsKeepPreparedConnector", "None"), ("RuinsKeepNativeDoor", "None"),
    ("RuinsKeepLastStatus", ""), ("RuinsKeepSpawnRequested", "false"),
    ("RuinsMissingConnectorScans", "0"), ("RuinsRepairLastScan", "0"),
):
    new_slot = ruins_slot_set(new_slot, field, default)
source = join(same, reverse, new_slot)
previous_scan = crypt_bool("Subtract_IntInt", A=get("RuinsRepairScan"), B="1")
continuous, interrupted = branch(source, crypt_bool("EqualEqual_IntInt",
                                      A=ruins_slot_get("RuinsRepairLastScan"), B=previous_scan))
interrupted = ruins_keep_clear_spawn_wait(interrupted)
source = ruins_slot_set(join(continuous, interrupted), "RuinsRepairLastScan", get("RuinsRepairScan"))
source = store(source, "RuinsKeepMarker", ruins_slot_get("RuinsRepairFirst"))
source = store(source, "RuinsStablesMarker", ruins_slot_get("RuinsRepairSecond"))
'''

_SLOT_FIELDS = (
    "RuinsKeepPreparedConnector", "RuinsKeepNativeDoor", "RuinsKeepLastStatus",
    "RuinsKeepSpawnRequested", "RuinsMissingConnectorScans",
)


def patch_manager_source(source: str) -> str:
    """Keep the existing repair decisions and give each nearby door its own state."""
    def replace_once(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise RuntimeError(f"Cannot locate Ruins door adapter anchor: {old}")
        source = source.replace(old, new)

    fields = {
        **{name: "u.Actor" for name in (
            "RuinsPairFirst", "RuinsPairSecond", "RuinsRepairFirst", "RuinsRepairSecond",
            "RuinsConnectorSnapshot", "RuinsDoorSnapshot",
        )},
        "RuinsRepairLastScan": '"int"',
    }
    declarations = []
    for name, item in fields.items():
        factory = "get_object_reference_type" if item == "u.Actor" else "get_basic_type_by_name"
        declarations.append(f'    "{name}": L.get_array_type(L.{factory}({item})),\n')
    for name in ("RuinsRepairIndex", "RuinsRepairScan"):
        declarations.append(f'    "{name}": L.get_basic_type_by_name("int"),\n')
    declarations.append('    "RuinsDoorSnapshotReady": L.get_basic_type_by_name("bool"),\n')
    replace_once('    "RuinsNearestDistance": L.get_basic_type_by_name("real"),\n', "".join(declarations))
    for name, item in zip(_SLOT_FIELDS, ('u.Actor', 'u.Actor', '"string"', '"bool"', '"int"')):
        factory = "get_object_reference_type" if item == "u.Actor" else "get_basic_type_by_name"
        prefix = f'    "{name}": '
        replace_once(prefix + f'L.{factory}({item}),', prefix + f'L.get_array_type(L.{factory}({item})),')
    replace_once(
        'L.add_function_graph(bp, "RepairRuinsKeepSeam")',
        '''L.add_function_graph(bp, "RepairRuinsKeepSeam")
L.add_function_graph(bp, "RepairRuinsSlot3744")
ruins_slot_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RepairRuinsSlot3744")
for name in ("First", "Second"):
    ruins_slot_graph.add_graph_input_parameter(name, L.get_object_reference_type(u.Actor))''',
    )

    first = source.index('def ruins_keep_note(source, status):')
    scan = source.index('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RepairRuinsKeepSeam")', first)
    verify = source.index('ruins_keep_point = position(get("RuinsKeepMarker"))', scan)
    end = source.index('store(saved, "RuinsKeepLastStatus", status)', verify) + len(
        'store(saved, "RuinsKeepLastStatus", status)')
    repair = source[first:scan] + _SCAN + source[verify:end]
    for name in _SLOT_FIELDS:
        repair = repair.replace(f'get("{name}")', f'ruins_slot_get("{name}")')
    for entry in (
        ('store(source, "RuinsMissingConnectorScans",', 'ruins_slot_set(source, "RuinsMissingConnectorScans",'),
        ('store(matched, "RuinsMissingConnectorScans",', 'ruins_slot_set(matched, "RuinsMissingConnectorScans",'),
        ('store(ready, "RuinsKeepSpawnRequested",', 'ruins_slot_set(ready, "RuinsKeepSpawnRequested",'),
        ('after(needs_update, g.add_set_member_variable_node("RuinsKeepNativeDoor"))',
         'ruins_slot_set(needs_update, "RuinsKeepNativeDoor", "None")'),
        ('store(ruins_keep_update(needs_update, retained, False), "RuinsKeepPreparedConnector", retained)',
         'ruins_slot_set(ruins_keep_update(needs_update, retained, False), "RuinsKeepPreparedConnector", retained)'),
        ('store(found, "RuinsKeepNativeDoor", door)', 'ruins_slot_set(found, "RuinsKeepNativeDoor", door)'),
        ('store(saved, "RuinsKeepLastStatus", status)', 'ruins_slot_set(saved, "RuinsKeepLastStatus", status)'),
        ('scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=ruins_connector_class.get_path_name())\n'
         'connectors = foreach(after(source, scan), (scan, "OutActors"))',
         'connectors = foreach(source, get("RuinsConnectorSnapshot"))'),
        ('scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=ruins_door_class.get_path_name())\n'
         'doors = foreach(after(find, scan), (scan, "OutActors"))',
         '''snapshot, scan_doors = branch(find, get("RuinsDoorSnapshotReady"))
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=ruins_door_class.get_path_name())
scan_doors = store(after(scan_doors, scan), "RuinsDoorSnapshot", (scan, "OutActors"))
scan_doors = store(scan_doors, "RuinsDoorSnapshotReady", "true")
doors = foreach(join(snapshot, scan_doors), get("RuinsDoorSnapshot"))'''),
    ):
        if repair.count(entry[0]) != 1:
            raise RuntimeError(f"Cannot locate Ruins slot state: {entry[0]}")
        repair = repair.replace(*entry)
    return source[:first] + repair + source[end:]
