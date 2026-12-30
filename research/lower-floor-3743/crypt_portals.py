"""Add generic portals to the fixed Crypt layout using installed pedestal assets."""

import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
LAYOUT_PATH = HERE.parent / "lower-floor-3742/crypt-floor.json"
MARKER = "BP_FloorPortal_C"
SPAWNER = "BP_GameSpawner_C"
GENERIC = "/Game/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/Id_Spawner_New_Props_FloorPortal"
PROPS = "/Game/DungeonCrawler/Data/Generated/V2/Props/Props/"


def build_portal_plan(layout, exports):
    modules = layout["modules"]
    if {module["name"] for module in modules} != set(exports):
        raise ValueError("The Crypt portal census must cover the complete fixed layout")
    plan = []
    for module in modules:
        name = module["name"]
        layers = exports[name]
        if not layers:
            continue
        if len(layers) != 1 or layers[0]["layer"] != module["layers"][0]:
            raise ValueError(f"Unexpected portal marker layer for {name}")
        markers = layers[0]["actors"]
        for marker in markers:
            if (marker["name"], marker["kind"]) not in ((MARKER, None), (SPAWNER, GENERIC)):
                raise ValueError(f"Unexpected generic portal marker in {name}: {marker}")
        reuse = name == layout["spawnModule"]
        if reuse:
            # FName stores the displayed suffix plus one. Use the accepted
            # 3742 spawn marker at BP_FloorPortal_C_4 as this module's blue.
            chosen, = [marker for marker in markers if marker["name"] == MARKER and marker["number"] == 5]
        else:
            chosen = min(markers, key=lambda marker: (marker["number"], marker["name"]))
        number = chosen["number"]
        name_at_runtime = f"{chosen['name']}_{number - 1}" if number else chosen["name"]
        red = (module["x"] + module["y"]) % 2 == 1
        if reuse and red:
            raise ValueError("The accepted AdmirerRoom blue must match the layout color")
        suffix = "Down" if red else "Escape"
        props = "Id_Props_PedestalPortalScroll" + suffix
        plan.append(dict(module=name, marker=name_at_runtime, marker_class=chosen["name"],
                         red=red, reuse=reuse, props=f"{PROPS}{props}.{props}",
                         portal_class="BP_PedestalPortalScroll" + suffix + "_C"))
    if not plan or abs(len(plan) - 2 * sum(point["red"] for point in plan)) > 1:
        raise ValueError("The fixed Crypt portal plan must balance blue and red")
    return plan


def load_portal_plan():
    layout = json.loads(LAYOUT_PATH.read_text(encoding="utf-8"))
    exports = json.loads((HERE / "crypt-portal-exports.json").read_text(encoding="utf-8-sig"))
    return build_portal_plan(layout, exports)


def patch_crypt_portals_source(source):
    points = load_portal_plan()

    def edit(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected Crypt portal graph anchor {anchor!r}")
        source = source.replace(anchor, replacement)

    edit("reveal_graph = u.BlueprintGraphEditor", '''
for procedure in ("UpdateCryptPortals", "FlagCryptPortalScan", "UpdateCryptPortal", "CheckCryptRedPortals", "CheckCryptRedPortal"):
    L.add_function_graph(bp, procedure)
portal_setup = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptPortal")
portal_scan = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FlagCryptPortalScan")
portal_red_check = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptRedPortal")
for portal_graph in (portal_setup, portal_scan, portal_red_check):
    portal_graph.add_graph_input_parameter("Index", L.get_basic_type_by_name("int"))
for portal_graph in (portal_setup, portal_red_check):
    portal_graph.add_graph_input_parameter("ModuleName", L.get_basic_type_by_name("string"))
for portal_graph in (portal_setup, portal_scan):
    portal_graph.add_graph_input_parameter("PortalStream", L.get_object_reference_type(u.LevelStreamingDynamic))
portal_setup.add_graph_input_parameter("Candidates", L.get_array_type(L.get_object_reference_type(u.Actor)))
for field in ("MarkerName", "PropsPath", "PortalClassName"):
    portal_setup.add_graph_input_parameter(field, L.get_basic_type_by_name("string"))
portal_setup.add_graph_input_parameter("IsRed", L.get_basic_type_by_name("bool"))
reveal_graph = u.BlueprintGraphEditor''')
    edit('    "CourierPanel":', '''
    "CryptPortalGates": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptPortalTouchLatched": L.get_array_type(L.get_basic_type_by_name("bool")),
    "CryptPortalOpenObserved": L.get_array_type(L.get_basic_type_by_name("bool")),
    "CryptLegacyPortalMarkerClass": L.get_class_reference_type(u.Actor),
    "CryptPortalNeedsScan": L.get_basic_type_by_name("bool"),
    "CryptPortalJournalDirty": L.get_basic_type_by_name("bool"),
    "CryptPortalNextContactCheck": L.get_basic_type_by_name("real"),
    "CourierPanel":''')
    prepare = 'g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "StreamCryptNeighbors")'
    reuse_index, = [i for i, row in enumerate(points) if row["reuse"]]
    edit(prepare, f'''
for field in ("CryptPortalGates", "CryptPortalTouchLatched", "CryptPortalOpenObserved"):
    source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get(field), Size="{len(points)}"))
source = after(source, call("KismetArrayLibrary", "Array_Set", TargetArray=get("CryptPortalGates"),
                            Index="{reuse_index}", Item=get("EscapeGate")))
legacy_path = "/Game/DungeonCrawler/Props/Common/FloorPortal/BP_FloorPortal.BP_FloorPortal_C"
legacy_soft_path = value("KismetSystemLibrary", "MakeSoftClassPath", PathString=legacy_path)
legacy_class_load = call("KismetSystemLibrary", "LoadClassAsset_Blocking",
    AssetClass=value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=legacy_soft_path))
loaded_legacy, _ = branch(after(source, legacy_class_load),
    value("KismetSystemLibrary", "IsValidClass", Class=(legacy_class_load, "ReturnValue")))
after(loaded_legacy, call("KismetSystemLibrary", "SetClassPropertyByName", Object=current_manager(),
                         PropertyName="CryptLegacyPortalMarkerClass", Value=(legacy_class_load, "ReturnValue")))

{prepare}''')
    # Both calls run after neighbor streaming requests. Only visible source
    # layers can create a portal, so newly visible layers are covered next poll.
    refresh = 'source = after(source, call(manager_class, "RefreshCryptNavigation"))'
    edit(refresh, refresh + '\nsource = after(source, call(manager_class, "UpdateCryptPortals"))')
    stair = 'after(crypt_tick, call(L.generated_class(bp).get_path_name(), "CheckCryptStairContact"))'
    edit(stair, 'crypt_tick = ' + stair + '\nafter(crypt_tick, call(L.generated_class(bp).get_path_name(), "CheckCryptRedPortals"))')
    release = 'handles = foreach(source, get("CryptLayerHandles"))'
    edit(release, '''for field in ("CryptPortalGates", "CryptPortalTouchLatched", "CryptPortalOpenObserved"):
    source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
''' + release)
    anchor = 'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'
    graph = (HERE / "crypt_portals_graph.py").read_text(encoding="utf-8")
    edit(anchor, f"crypt_portal_plan = {points!r}\n" + graph + "\n" + anchor)
    return source
