"""Repair paired native doorways in streamed Ruins modules."""

from pathlib import Path


CONNECTOR = "/Game/DungeonCrawler/Props/Common/Door/ModuleConnection/BP_RuinsModuleConnector"
CONNECTOR_PROPS = (
    "/Game/DungeonCrawler/Data/Generated/V2/Props/Props/"
    "Id_Props_RuinsModuleConnector.Id_Props_RuinsModuleConnector"
)


def patch_ruins_keep_seams_source(source):
    def replace(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected Ruins Keep seam anchor {anchor!r}")
        source = source.replace(anchor, replacement)

    replace("reveal_graph = u.BlueprintGraphEditor", f'''
ruins_connector_path = {CONNECTOR!r}
ruins_connector_asset = (u.EditorAssetLibrary.load_asset(ruins_connector_path)
                         if u.EditorAssetLibrary.does_asset_exist(ruins_connector_path) else None)
if ruins_connector_asset is None:
    ruins_connector_asset = L.create_blueprint_asset_with_parent(ruins_connector_path, u.Actor)
    L.add_function_graph(ruins_connector_asset, "OnUpdate")
    assert L.compile_blueprint(ruins_connector_asset) and u.EditorAssetLibrary.save_loaded_asset(ruins_connector_asset)
ruins_connector_class = L.generated_class(ruins_connector_asset)
ruins_door_path = "/Game/DungeonCrawler/Props/Common/Door/SingleWooden/BP_WoodenDoorArched"
if u.EditorAssetLibrary.does_asset_exist(ruins_door_path):
    ruins_door_asset = u.EditorAssetLibrary.load_asset(ruins_door_path)
else:
    ruins_door_asset = L.create_blueprint_asset_with_parent(ruins_door_path, u.Actor)
    assert L.compile_blueprint(ruins_door_asset) and u.EditorAssetLibrary.save_loaded_asset(ruins_door_asset)
ruins_door_class = L.generated_class(ruins_door_asset)
L.add_function_graph(bp, "RepairRuinsKeepSeam")
L.add_function_graph(bp, "RecordRuinsKeepSeam")
ruins_seam_record = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RecordRuinsKeepSeam")
ruins_seam_record.add_graph_input_parameter("Status", L.get_basic_type_by_name("string"))
reveal_graph = u.BlueprintGraphEditor''')
    replace('    "CourierPanel":', '''    "RuinsKeepConnector": L.get_object_reference_type(u.Actor),
    "RuinsNearMarkers": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "RuinsMatchedFirst": L.get_object_reference_type(u.Actor),
    "RuinsMatchedSecond": L.get_object_reference_type(u.Actor),
    "RuinsSlotMarkerCount": L.get_basic_type_by_name("int"),
    "RuinsNearestDistance": L.get_basic_type_by_name("real"),
    "RuinsStableConnector": L.get_object_reference_type(u.Actor),
    "RuinsRetainedConnector": L.get_object_reference_type(u.Actor),
    "RuinsDuplicateConnector": L.get_object_reference_type(u.Actor),
    "RuinsConnectorAmbiguous": L.get_basic_type_by_name("bool"),
    "RuinsKeepPreparedConnector": L.get_object_reference_type(u.Actor),
    "RuinsKeepNativeDoor": L.get_object_reference_type(u.Actor),
    "RuinsKeepMarker": L.get_object_reference_type(u.Actor),
    "RuinsStablesMarker": L.get_object_reference_type(u.Actor),
    "RuinsMissingConnectorScans": L.get_basic_type_by_name("int"),
    "RuinsKeepSpawnRequested": L.get_basic_type_by_name("bool"),
    "RuinsKeepSeamRecord": L.get_object_reference_type(record_class),
    "RuinsKeepLastStatus": L.get_basic_type_by_name("string"),
    "CourierPanel":''')
    replace('tick_enabled((begin, "then"), False)', '''begin_ready = tick_enabled((begin, "then"), False)
after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",
                        FunctionName="RepairRuinsKeepSeam", Time="1.0",
                        bLooping="true", bMaxOncePerFrame="true"))''')
    anchor = 'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'
    graph = Path(__file__).with_name("ruins_keep_seams_graph.py").read_text(encoding="utf-8")
    graph = graph.replace('"@CONNECTOR_PROPS@"', repr(CONNECTOR_PROPS))
    replace(anchor, graph + "\n" + anchor)
    return source
