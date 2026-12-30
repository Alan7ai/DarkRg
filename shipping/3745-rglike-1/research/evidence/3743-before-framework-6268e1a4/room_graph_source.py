"""Extend the accepted transit receiver with a timed same-pawn Crypt transfer."""
import unreal as u

L = u.BlueprintEditorLibrary
asset = "/Game/DNDLocal/LowerFloor/BP_DNDTransit3723"
hud_class = u.EditorAssetLibrary.load_blueprint_class("/Game/DNDLocal/LowerFloor/WBP_CryptCountdown")
assert hud_class
record_class = u.EditorAssetLibrary.load_blueprint_class("/Game/DNDLocal/LowerFloor/BP_CryptTransitRecord")
assert record_class
layers = ("A", "D", "S")
module = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Edge/AdmirerRoom/AdmirerRoom_"
origin = "(X=-6400,Y=-6400,Z=0)"
# Original BP_FloorPortal_C_4 in AdmirerRoom_A. Offset is relative to that instance.
gate_site = "(X=-7250,Y=-6210,Z=0)"
bp = L.create_blueprint_asset_with_parent(asset, u.Actor)
assert bp, asset
for procedure in ("HideRoomMaps", "RestoreRoomMaps", "CourierInput", "SelectRoomCourier", "OpenCourierPanel", "RevealCourierWidget", "CloseCourierPanel", "CountCourierItems", "RequestTransitRoomRemoval", "SelectCryptExit", "RecordCryptExit"):
    L.add_function_graph(bp, procedure)
for procedure in ("StopCourierListener","FitCourierBag","FitCourierBagForAllocation","ClearCourierBagFit","ShowRoomTime","ReadInteractionEventTarget",
                                           "RememberInteractionActor","RefreshRoomInteraction","QueueCourierOpen",
                                           "AdvanceCourierOpen","ApplyObservedInteraction"):
    L.add_function_graph(bp,procedure)
queue_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"QueueCourierOpen")
queue_graph.add_graph_input_parameter("PressedInteractionKey", L.get_struct_type(u.Key.static_struct()))
advance_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"AdvanceCourierOpen")
advance_graph.add_graph_input_parameter("EscapePressed", L.get_basic_type_by_name("bool"))
observed_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ApplyObservedInteraction")
observed_graph.add_graph_input_parameter("InteractionKeyHeld", L.get_basic_type_by_name("bool"))
event_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ReadInteractionEventTarget")
event_graph.add_graph_input_parameter("EventData",L.get_struct_type(u.GameplayEventData.static_struct()))
actor_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RememberInteractionActor")
actor_graph.add_graph_input_parameter("EventActor",L.get_object_reference_type(u.Actor))
time_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ShowRoomTime")
time_graph.add_graph_input_parameter("Caption",L.get_basic_type_by_name("text"))
for procedure in ("FitCourierBag","FitCourierBagForAllocation"):
    fit_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,procedure)
    fit_graph.add_graph_input_parameter("Receiver",L.get_object_reference_type(u.Widget))
    fit_graph.add_graph_input_parameter("Manager",L.get_object_reference_type(u.Actor))
for field in ("OverlayAllocation", "ReceiverAllocation"):
    fit_graph.add_graph_input_parameter(field,L.get_struct_type(u.Vector2D.static_struct()))
L.add_function_graph(bp,"OpenOrdinaryCourierLoot")
loot_graph=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"OpenOrdinaryCourierLoot")
loot_graph.add_graph_input_parameter("TargetActor",L.get_object_reference_type(u.Actor))
loot_graph.add_graph_input_parameter("HitResult",L.get_struct_type(u.HitResult.static_struct()))
L.add_function_graph(bp, "ShowCourierStorage")
show_cargo = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ShowCourierStorage")
show_cargo.add_graph_input_parameter("RefreshExisting", L.get_basic_type_by_name("bool"))
L.add_function_graph(bp, "ReopenCourierStorage")
L.add_function_graph(bp, "KeepCourierCargoHidden")
for procedure in ("SuppressCourierCargoPresentation", "SuppressCourierCargoActor"):
    L.add_function_graph(bp, procedure)
    suppress_cargo = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, procedure)
    suppress_cargo.add_graph_input_parameter("CargoActor", L.get_object_reference_type(u.Actor))
for procedure in ("ArmBoundCourierPanel", "RefreshBoundCourierPanel", "ApplyBoundCourierPanel",
                                           "EnableBoundCourierGridPath", "RestoreBoundCourierPanel"):
    L.add_function_graph(bp, procedure)
swap_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ApplyBoundCourierPanel")
swap_graph.add_graph_input_parameter("StoragePanel", L.get_object_reference_type(u.UserWidget))
for procedure in ("RequestNativeCourierPanel", "RefreshNativeCourierPanel",
                  "FindNativeCourierPanel", "CloseNativeCourierPanel", "SuspendNativeCourierContext"):
    L.add_function_graph(bp, procedure)
native_close = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CloseNativeCourierPanel")
native_close.add_graph_input_parameter("LeaveRoom", L.get_basic_type_by_name("bool"))

# Editor-only declaration of the original chest's authoritative Props setup.
# The cook only stages the DNDLocal manager, which resolves the shipped class.
if u.find_object(chest_class, "SetPropsId") is None:
    L.add_function_graph(chest, "SetPropsId")
    props_setup = u.BlueprintGraphEditor.get_graph_editor_by_name(chest, "SetPropsId")
    props_setup.add_graph_input_parameter("InPropsId", L.get_struct_type(u.PrimaryAssetId.static_struct()))
    assert L.compile_blueprint(chest) and u.EditorAssetLibrary.save_loaded_asset(chest)
    chest_class = L.generated_class(chest)
# Editor declaration only. The cooked manager resolves Inventory through the
# mounted WB_RawStorage's native DCBagWidget parent.
raw_path = "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/WB_RawStorage"
raw_decl = u.EditorAssetLibrary.load_asset(raw_path) if u.EditorAssetLibrary.does_asset_exist(raw_path) else None
if raw_decl is None:
    raw_decl = L.create_blueprint_asset_with_parent(raw_path, u.UserWidget)
    assert raw_decl
    assert L.add_member_variable(raw_decl, "Inventory", L.get_object_reference_type(u.Object))
    assert L.compile_blueprint(raw_decl)
    assert u.EditorAssetLibrary.save_loaded_asset(raw_decl)
raw_class = L.generated_class(raw_decl)
for fn, argument, cls in (("PrepareCourierBox", "CargoActor", u.Actor),
                          ("InitializeCourierProps", "CargoActor", u.Actor),
                          ("CheckBoundCourierBox", "Receiver", u.UserWidget),
                          ("CheckCourierCargoTarget", "Box", u.Object),
                          ("ExportCourierObject", "Object", u.Object),
                          ("ReadCourierLayout", "Box", u.Object)):
    L.add_function_graph(bp, fn)
    setup = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, fn)
    setup.add_graph_input_parameter(argument, L.get_object_reference_type(cls))

for procedure in ("RecordCourierJournal", "ExportCourierJournalObject", "FindCourierJournalPlayerBag",
                  "CaptureCourierJournalInventories",
                  "RememberCourierJournalInventories", "ExportCourierJournalProperties",
                  "InvalidateCourierJournalInventories",
                  "ClearCourierJournalInventories", "ResetCourierJournal", "EncodeCourierJournalIntegers"):
    L.add_function_graph(bp, procedure)
journal_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RecordCourierJournal")
journal_graph.add_graph_input_parameter("Stage", L.get_basic_type_by_name("string"))
journal_graph.add_graph_input_parameter("OpenedCourier", L.get_object_reference_type(u.Actor))
journal_export = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ExportCourierJournalObject")
journal_export.add_graph_input_parameter("Inventory", L.get_object_reference_type(u.Object))
journal_find_bag = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FindCourierJournalPlayerBag")
journal_find_bag.add_graph_input_parameter("Page", L.get_object_reference_type(u.Object))
journal_find_bag.add_graph_input_parameter("Cargo", L.get_object_reference_type(u.Object))
journal_remember = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RememberCourierJournalInventories")
journal_remember.add_graph_input_parameter("Page", L.get_object_reference_type(u.Object))
journal_remember.add_graph_input_parameter("Cargo", L.get_object_reference_type(u.Object))
journal_encode = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EncodeCourierJournalIntegers")
journal_encode.add_graph_input_parameter("Values", L.get_array_type(L.get_basic_type_by_name("int")))

L.add_function_graph(bp, "ReadCourierItemKeys")
keys_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReadCourierItemKeys")
keys_graph.add_graph_input_parameter("Receiver", L.get_object_reference_type(u.UserWidget))
L.add_function_graph(bp, "AppendCourierCell")
cell_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "AppendCourierCell")
cell_graph.add_graph_input_parameter("Tile", L.get_object_reference_type(u.UserWidget))
cell_graph.add_graph_input_parameter("Cell", L.get_basic_type_by_name("int"))

# These are editor declarations of the stock grid lookup and tile count.
# Only the room manager is packaged.
receipt_root = "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/"
receipt_view_classes = {}
for kind, name in (("Raw", "WB_RawStorage"), ("Player", "v2_WB_Bag")):
    path = receipt_root + name
    asset = (u.EditorAssetLibrary.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path)
             else L.create_blueprint_asset_with_parent(path, u.UserWidget))
    assert asset
    view_class = L.generated_class(asset)
    if not view_class or not u.BlueprintGraphEditor.get_graph_editor_by_name(asset, "GetItemWidgetAtGridPosition"):
        L.add_function_graph(asset, "GetItemWidgetAtGridPosition")
        decl = u.BlueprintGraphEditor.get_graph_editor_by_name(asset, "GetItemWidgetAtGridPosition")
        decl.add_graph_input_parameter("GridPos", L.get_struct_type(u.IntPoint.static_struct()))
        decl.add_graph_output_parameter("ReturnValue", L.get_object_reference_type(u.UserWidget))
        assert L.compile_blueprint(asset) and u.EditorAssetLibrary.save_loaded_asset(asset)
    if kind == "Player":
        try:
            u.get_default_object(L.generated_class(asset)).get_editor_property("Inventory")
        except Exception:
            # The mounted stock bag owns this property through DCBagWidget.
            assert L.add_member_variable(asset, "Inventory", L.get_object_reference_type(u.Object))
            L.set_blueprint_variable_instance_editable(asset, "Inventory", True)
            assert L.compile_blueprint(asset) and u.EditorAssetLibrary.save_loaded_asset(asset)
    receipt_view_classes[kind] = L.generated_class(asset)
tile_path = receipt_root + "v2_WB_BagItem"
tile_asset = (u.EditorAssetLibrary.load_asset(tile_path) if u.EditorAssetLibrary.does_asset_exist(tile_path)
              else L.create_blueprint_asset_with_parent(tile_path, u.UserWidget))
try:
    u.get_default_object(L.generated_class(tile_asset)).get_editor_property("Count")
except Exception:
    assert L.add_member_variable(tile_asset, "Count", L.get_basic_type_by_name("int"))
    L.set_blueprint_variable_instance_editable(tile_asset, "Count", True)
    assert L.compile_blueprint(tile_asset) and u.EditorAssetLibrary.save_loaded_asset(tile_asset)
receipt_tile_class = L.generated_class(tile_asset)

L.add_function_graph(bp, "BindCourierClock")
for procedure in ("BeginFloor1RetirementGC", "RestoreFloor1RetirementGC",
                  "BeginFloor1RetirementEndPlay", "RestoreFloor1RetirementEndPlay"):
    L.add_function_graph(bp, procedure)

for name in ("ChooseCryptModules", "PrepareCryptNeighbors", "StreamCryptNeighbors", "UpdateCryptLayer",
             "RetireCryptLayer", "ReleaseCryptNeighbors",
             "OpenCryptMaps", "UpdateCryptMaps", "CloseCryptMaps"):
    L.add_function_graph(bp, name)
chooser = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ChooseCryptModules")
chooser.add_graph_input_parameter("Location", L.get_struct_type(u.Vector.static_struct()))
layer_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptLayer")
layer_graph.add_graph_input_parameter("Index", L.get_basic_type_by_name("int"))
layer_graph.add_graph_input_parameter("Path", L.get_basic_type_by_name("string"))
layer_graph.add_graph_input_parameter("Location", L.get_struct_type(u.Vector.static_struct()))
layer_graph.add_graph_input_parameter("Rotation", L.get_struct_type(u.Rotator.static_struct()))
layer_graph.add_graph_input_parameter("Time", L.get_basic_type_by_name("real"))
retire = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RetireCryptLayer")
retire.add_graph_input_parameter("Stream", L.get_object_reference_type(u.LevelStreamingDynamic))

crypt_hud_types = []
for ui_name in ("WB_DungeonMiniMap", "WB_DungeonFullMap"):
    path = "/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/MiniMap/" + ui_name
    hud = u.EditorAssetLibrary.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else None
    if hud is None:
        # Authoring-only field declarations. The cook stages only our content;
        # the running game resolves these properties on its mounted widgets.
        hud = L.create_blueprint_asset_with_parent(path, u.UserWidget)
        assert hud
        for field in ("MiniMapBG", "MiniMapIcons", "MiniMapFOW", "MiniMapDeathSwarm", "PlayerIcon", "DungeonModuleNameText"):
            field_type = u.TextBlock if field == "DungeonModuleNameText" else (
                u.UserWidget if field == "PlayerIcon" and ui_name == "WB_DungeonFullMap" else u.Image)
            assert L.add_member_variable(hud, field, L.get_object_reference_type(field_type))
        assert L.compile_blueprint(hud) and u.EditorAssetLibrary.save_loaded_asset(hud)
    crypt_hud_types.append(L.generated_class(hud))
group_path = "/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/MiniMap/WB_DungeonMapGroup"
group_hud = u.EditorAssetLibrary.load_asset(group_path) if u.EditorAssetLibrary.does_asset_exist(group_path) else None
if group_hud is None:
    group_hud = L.create_blueprint_asset_with_parent(group_path, u.CommonActivatableWidget)
    assert group_hud
    assert L.add_member_variable(group_hud, "WB_DungeonMiniMap_FullArea", L.get_object_reference_type(crypt_hud_types[1]))
    assert L.compile_blueprint(group_hud) and u.EditorAssetLibrary.save_loaded_asset(group_hud)
crypt_group_type = L.generated_class(group_hud)
hud_path = "/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/WB_Dungeon"
dungeon_hud = u.EditorAssetLibrary.load_asset(hud_path) if u.EditorAssetLibrary.does_asset_exist(hud_path) else None
if dungeon_hud is None:
    dungeon_hud = L.create_blueprint_asset_with_parent(hud_path, u.UserWidget)
    assert dungeon_hud
    assert L.add_member_variable(dungeon_hud, "WB_DungeonMiniMap", L.get_object_reference_type(crypt_hud_types[0]))
    assert L.add_member_variable(dungeon_hud, "WB_DungeonMapGroup", L.get_object_reference_type(crypt_group_type))
    assert L.compile_blueprint(dungeon_hud) and u.EditorAssetLibrary.save_loaded_asset(dungeon_hud)
crypt_dungeon_hud_type = L.generated_class(dungeon_hud)
for name in ("MountCryptMap", "MountCryptMiniMap", "FitCryptMiniMap", "SuppressCryptMapElement"):
    L.add_function_graph(bp, name)
mount_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "MountCryptMap")
mount_graph.add_graph_input_parameter("Background", L.get_object_reference_type(u.Widget))
mini_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "MountCryptMiniMap")
for name in ("NativeMiniMap", "Background"):
    mini_graph.add_graph_input_parameter(name, L.get_object_reference_type(u.Widget))
fade_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SuppressCryptMapElement")
fade_graph.add_graph_input_parameter("Element", L.get_object_reference_type(u.Widget))

crypt_connector_path = '/Game/DungeonCrawler/Props/Common/Door/ModuleConnection/BP_CryptModuleConnector'
crypt_connector_asset = u.EditorAssetLibrary.load_asset(crypt_connector_path) if u.EditorAssetLibrary.does_asset_exist(crypt_connector_path) else None
if crypt_connector_asset is None:
    # The editor project authors against the exported, parameterless
    # OnUpdate signature. Only the manager is shipped; the installed class
    # inherits the actual implementation from DCModuleDoor.
    crypt_connector_asset = L.create_blueprint_asset_with_parent(crypt_connector_path, u.Actor)
    L.add_function_graph(crypt_connector_asset, "OnUpdate")
    assert L.compile_blueprint(crypt_connector_asset) and u.EditorAssetLibrary.save_loaded_asset(crypt_connector_asset)
crypt_connector_class = L.generated_class(crypt_connector_asset)
for method in ("RefreshCryptNavigation", "OpenCryptDoorway", "ProbeCryptDoorwayPath", "SpawnCryptConnector", "ProbeCryptGround", "ProbeCryptHallway", "RecordCryptHallway"):
    L.add_function_graph(bp, method)
door_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenCryptDoorway")
probe_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ProbeCryptDoorwayPath")
hallway_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RecordCryptHallway")
hallway_graph.add_graph_input_parameter("Monster", L.get_object_reference_type(u.Pawn))

for graph in (door_graph, probe_graph):
    graph.add_graph_input_parameter("DoorIndex", L.get_basic_type_by_name("int"))
    graph.add_graph_input_parameter("DoorLocation", L.get_struct_type(u.Vector.static_struct()))
for name in ("First", "Second"):
    door_graph.add_graph_input_parameter(name, L.get_object_reference_type(u.LevelStreamingDynamic))
for name in ("FirstMarker", "SecondMarker"):
    door_graph.add_graph_input_parameter(name, L.get_basic_type_by_name("string"))
door_graph.add_graph_input_parameter("PairUsesTwoConnectors", L.get_basic_type_by_name("bool"))
spawn_door_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SpawnCryptConnector")
spawn_door_graph.add_graph_input_parameter("Marker", L.get_object_reference_type(u.Actor))
spawn_door_graph.add_graph_input_parameter("FirstSide", L.get_basic_type_by_name("bool"))
for name in ("FirstSample", "SecondSample"):
    probe_graph.add_graph_input_parameter(name, L.get_struct_type(u.Vector.static_struct()))
for procedure in ("UpdateCryptStairs", "CheckCryptStairContact", "CreateCryptStairExit",
                  "UpdateCryptStairExitAttempt",
                  "UpdateCryptDownStairs", "CheckCryptDownStairContact"):
    L.add_function_graph(bp, procedure)
L.add_function_graph(bp, "ObserveCryptMonster")
L.add_function_graph(bp, "RestoreStreamedActorAnimation")
restore_actor = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreStreamedActorAnimation")
restore_actor.add_graph_input_parameter("Character", L.get_object_reference_type(u.Character))

for procedure in ('EnterCryptTransit', 'FindCryptTransitSpawn', 'CheckCryptTransitLanding', 'AbortCryptTransit', 'DrainCryptTransit', 'StartCryptTransitCourier', 'TickCryptTransitCourier', 'RegisterCryptTransitCourier'):
    L.add_function_graph(bp, procedure)
crypt_courier_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RegisterCryptTransitCourier")
crypt_courier_graph.add_graph_input_parameter("TargetActor", L.get_object_reference_type(u.Actor))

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

ruins_connector_path = '/Game/DungeonCrawler/Props/Common/Door/ModuleConnection/BP_RuinsModuleConnector'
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
L.add_function_graph(bp, "CaptureRuinsModule")
ruins_capture_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CaptureRuinsModule")
ruins_capture_graph.add_graph_input_parameter("ModuleActor", L.get_object_reference_type(u.Actor))
reveal_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RevealCourierWidget")
reveal_graph.add_graph_input_parameter("PanelToReveal", L.get_object_reference_type(u.UserWidget))
count_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CountCourierItems")
count_graph.add_graph_input_parameter("Receiver", L.get_object_reference_type(u.Widget))
count_graph.add_graph_input_parameter("Rows", L.get_array_type(L.get_object_reference_type(u.UserWidget)))
select_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SelectRoomCourier")


spawner_path = '/Game/DungeonCrawler/Core/Game/Spawner/BP_GameSpawner'
spawner_declaration = u.EditorAssetLibrary.load_asset(spawner_path) if u.EditorAssetLibrary.does_asset_exist(spawner_path) else None
if spawner_declaration is None:
    # Only the manager is staged. At runtime this class inherits the game's SpawnProps.
    spawner_declaration = L.create_blueprint_asset_with_parent(spawner_path, u.Actor)
    L.add_function_graph(spawner_declaration, "SpawnProps")
    spawner_setup = u.BlueprintGraphEditor.get_graph_editor_by_name(spawner_declaration, "SpawnProps")
    converter = spawner_setup.add_call_function_node("/Script/Engine.KismetSystemLibrary:Conv_SoftObjPathToSoftObjRef")
    asset_pin, = L.list_output_pins(converter)
    asset_ref = asset_pin.get_pin_type()
    spawner_setup.remove_nodes([converter])
    for parameter in ("InPropsData", "InLootDropGroupData"):
        spawner_setup.add_graph_input_parameter(parameter, asset_ref)
    spawner_setup.add_graph_input_parameter("bInPreview", L.get_basic_type_by_name("bool"))
    spawner_setup.add_graph_output_parameter("ReturnValue", L.get_object_reference_type(u.Actor))
    assert L.compile_blueprint(spawner_declaration) and u.EditorAssetLibrary.save_loaded_asset(spawner_declaration)
spawner_class = L.generated_class(spawner_declaration)
for procedure in ("AdvanceFirstFloor", "CaptureFirstFloor", "RetireFirstFloor", "CheckFirstFloor", "CreateCryptExit"):
    L.add_function_graph(bp, procedure)
create_exit = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CreateCryptExit")
create_exit.add_graph_input_parameter("CryptOwner", L.get_object_reference_type(u.Actor))
actor_type = L.get_object_reference_type(u.Actor)
exit_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SelectCryptExit")
exit_graph.add_graph_input_parameter("Candidates", L.get_array_type(actor_type))
exit_graph.add_graph_input_parameter("PortalClassName", L.get_basic_type_by_name("string"))

select_graph.add_graph_input_parameter("Visitor", actor_type)
select_graph.add_graph_input_parameter("RoomLevel", L.get_object_reference_type(u.Object))
select_graph.add_graph_input_parameter("Couriers", L.get_array_type(actor_type))
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "HideRoomMaps")
visibility_node = g.add_call_function_node("/Script/UMG.Widget:GetVisibility")
visibility_type = next(p.get_pin_type() for p in L.list_output_pins(visibility_node)
                       if str(p.get_pin_name()) == "ReturnValue")
def slot_field_type(widget_class,field):
    node=g.add_get_member_variable_node(field,widget_class)
    return next(pin.get_pin_type() for pin in L.list_output_pins(node) if str(pin.get_pin_name())==field)
row_api="/Script/UMG.VerticalBoxSlot"
overlay_api="/Script/UMG.OverlaySlot"
for name, kind in {
    "ReceiverRow":L.get_object_reference_type(u.VerticalBoxSlot),
    "ReceiverColumn":L.get_object_reference_type(u.OverlaySlot),
    "ReceiverSpacer":L.get_object_reference_type(u.Spacer),
    "ReceiverRowSize":L.get_struct_type(u.SlateChildSize.static_struct()),
    "ReceiverLayoutPending":L.get_basic_type_by_name("bool"),
    "ReceiverLayoutAfter":L.get_basic_type_by_name("real"),
    **{"Receiver"+slot+axis:slot_field_type(api,axis+"Alignment")
       for slot,api in (("Row",row_api),("Column",overlay_api)) for axis in ("Horizontal","Vertical")},
    "CourierTint": L.get_struct_type(u.LinearColor.static_struct()),
    "ReceiverClock": L.get_object_reference_type(u.TextBlock),
    "CourierStorageActor": L.get_object_reference_type(u.Actor),
    "CourierStorageTraceStart": L.get_struct_type(u.Vector.static_struct()),
    "NextCargoPresentationCheck": L.get_basic_type_by_name("real"),
    "CourierPanelOpenUntil": L.get_basic_type_by_name("real"),
    "CourierPanelNextProbe": L.get_basic_type_by_name("real"),
    "CourierPanelStage": L.get_basic_type_by_name("string"),
    "BoundCourierPage": L.get_object_reference_type(u.Widget),
    "BoundCourierLootPanel": L.get_object_reference_type(u.UserWidget),
    "BoundCourierReceiver": L.get_object_reference_type(u.UserWidget),
    "BoundCourierHitWalk": L.get_object_reference_type(u.Widget),
    "BoundCourierHitAncestors": L.get_array_type(L.get_object_reference_type(u.Widget)),
    "BoundCourierHitVisibility": L.get_array_type(visibility_type),
    "BoundCourierDisabledAncestors": L.get_array_type(L.get_object_reference_type(u.Widget)),
    "NativeCourierPage": L.get_object_reference_type(
        u.load_class(None, "/Script/CommonUI.CommonActivatableWidget")),
    "NativeCourierPane": L.get_object_reference_type(u.UserWidget),
    "NativeCourierReceiver": L.get_object_reference_type(u.UserWidget),
    "NativeCourierSessionActive": L.get_basic_type_by_name("bool"),
    "NativeCourierOpenUntil": L.get_basic_type_by_name("real"),
    "CourierBoxOwner": L.get_object_reference_type(u.Actor),
    "CourierPropsId": L.get_struct_type(u.PrimaryAssetId.static_struct()),
    "PreparedCourierBox": L.get_object_reference_type(u.Object),
    "CourierRawStorage": L.get_object_reference_type(raw_class),
    "CourierLootTargetValid": L.get_basic_type_by_name("bool"),
    "CourierLootComponent": L.get_object_reference_type(u.Object),
    "CourierLootReference": L.get_basic_type_by_name("string"),
    "CourierSequenceHolder": L.get_object_reference_type(u.LevelSequenceActor),
    "CourierLayoutDocument": L.get_struct_type(u.load_object(None, "/Script/JsonUtilities.JsonObjectWrapper")),
    "CourierBoxDocument": L.get_struct_type(u.load_object(None, "/Script/JsonUtilities.JsonObjectWrapper")),
    "CourierCloneDocument": L.get_struct_type(u.load_object(None, "/Script/JsonUtilities.JsonObjectWrapper")),
    "CourierReadExtent": L.get_struct_type(u.IntPoint.static_struct()),
    "CourierReadIndexes": L.get_array_type(L.get_basic_type_by_name("int")),
    "CourierLayoutRead": L.get_basic_type_by_name("bool"),
    "CourierBoxCheck": L.get_basic_type_by_name("string"),
    "CourierGridReady": L.get_basic_type_by_name("bool"),
    "CourierJournal": L.get_object_reference_type(record_class),
    "CourierJournalExpired": L.get_basic_type_by_name("bool"),
    "CourierJournalNextSample": L.get_basic_type_by_name("real"),
    "CourierJournalPreviousCargo": L.get_basic_type_by_name("string"),
    "CourierJournalBindUntil": L.get_basic_type_by_name("real"),
    "CourierJournalOpeningVerified": L.get_basic_type_by_name("bool"),
    "CourierJournalCargo": L.get_basic_type_by_name("string"),
    "CourierJournalCargoIds": L.get_basic_type_by_name("string"),
    "CourierJournalCargoSlots": L.get_basic_type_by_name("string"),
    "CourierJournalCargoCounts": L.get_basic_type_by_name("string"),
    "CourierJournalCargoRows": L.get_basic_type_by_name("string"),
    "CourierJournalCargoWidth": L.get_basic_type_by_name("string"),
    "CourierJournalCargoHeight": L.get_basic_type_by_name("string"),
    "CourierJournalCargoInventoryId": L.get_basic_type_by_name("string"),
    "CourierJournalNativeActor": L.get_object_reference_type(u.Actor),
    "CourierJournalCargoActor": L.get_object_reference_type(u.Actor),
    "CourierJournalCargoBox": L.get_object_reference_type(u.Object),
    "CourierJournalRawReceiver": L.get_object_reference_type(raw_class),
    "CourierJournalTypedPlayerBag": L.get_object_reference_type(receipt_view_classes["Player"]),
    "CourierJournalCandidateBackpack": L.get_object_reference_type(u.Object),
    "CourierJournalStoredBox": L.get_object_reference_type(u.Object),
    "CourierJournalStoredBackpack": L.get_object_reference_type(u.Object),
    "CourierJournalStoredOuter": L.get_object_reference_type(u.Object),
    "CourierJournalPairChanged": L.get_basic_type_by_name("bool"),
    "CourierJournalLogRequested": L.get_basic_type_by_name("bool"),
    "CourierJournalLogExport": L.get_basic_type_by_name("string"),
    "CourierJournalLogPlayerBag": L.get_basic_type_by_name("string"),
    "CourierJournalIntegerStrings": L.get_array_type(L.get_basic_type_by_name("string")),
    "CourierJournalIntegerJson": L.get_basic_type_by_name("string"),
    "CourierJournalPlayer": L.get_basic_type_by_name("string"),
    "CourierJournalPlayerIds": L.get_basic_type_by_name("string"),
    "CourierJournalPlayerBag": L.get_object_reference_type(u.UserWidget),
    "CourierJournalPlayerBagCount": L.get_basic_type_by_name("int"),
    "CourierJournalExport": L.get_basic_type_by_name("string"),
    "CourierJournalPreviousLength": L.get_basic_type_by_name("int"),
    "CourierJournalHolder": L.get_object_reference_type(u.LevelSequenceActor),
    "CourierJournalDocument": L.get_struct_type(u.load_object(None, "/Script/JsonUtilities.JsonObjectWrapper")),
    "CourierItemKeys": L.get_array_type(L.get_basic_type_by_name("string")),
    "CourierItemSlots": L.get_array_type(L.get_basic_type_by_name("int")),
    "CourierItemCounts": L.get_array_type(L.get_basic_type_by_name("int")),
    "CourierItemRows": L.get_array_type(L.get_basic_type_by_name("string")),
    "CourierItemPaths": L.get_array_type(L.get_basic_type_by_name("string")),
    "CourierCellsRead": L.get_basic_type_by_name("bool"),
    "CourierReceiptTile": L.get_object_reference_type(receipt_tile_class),
    "CourierItemKeysRead": L.get_basic_type_by_name("bool"),
    "CourierTileJson": L.get_struct_type(u.load_object(None, "/Script/JsonUtilities.JsonObjectWrapper")),
    **{"CourierKeyView" + n: L.get_object_reference_type(c) for n,c in receipt_view_classes.items()},

    "NearbyCryptModules": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptLayerHandles": L.get_array_type(L.get_object_reference_type(u.LevelStreamingDynamic)),
    "CryptLayerStates": L.get_array_type(L.get_basic_type_by_name("int")),
    "CryptLayerRetryTime": L.get_array_type(L.get_basic_type_by_name("real")),
    "CryptStarted": L.get_basic_type_by_name("bool"),
    "CryptMaps": L.get_object_reference_type(map_class),
    "CryptMapNextRefresh": L.get_basic_type_by_name("real"),

    "CryptModuleMap": L.get_object_reference_type(map_class),
    "CryptMiniNativeView": L.get_object_reference_type(u.Widget),
    "CryptMiniFrame": L.get_object_reference_type(u.Widget),
    "CryptMiniBackground": L.get_object_reference_type(u.Widget),
    "CryptFullBackground": L.get_object_reference_type(u.Widget),
    "CryptMiniLabel": L.get_object_reference_type(u.TextBlock),
    "CryptFullLabel": L.get_object_reference_type(u.TextBlock),
    "CryptMiniOldName": L.get_basic_type_by_name("text"),
    "CryptFullOldName": L.get_basic_type_by_name("text"),
    "CryptNativeMapElements": L.get_array_type(L.get_object_reference_type(u.Widget)),
    "CryptNativeMapOpacities": L.get_array_type(L.get_basic_type_by_name("real")),
    "CryptMapNextBind": L.get_basic_type_by_name("real"),
    "CryptMiniFrameFitted": L.get_basic_type_by_name("bool"),
    "CryptMiniMapSampled": L.get_basic_type_by_name("bool"),
    "CryptFullMapSampled": L.get_basic_type_by_name("bool"),

    "CryptHallwayProbes": L.get_basic_type_by_name("int"),
    "CryptHallwayNextProbe": L.get_basic_type_by_name("real"),
    "CryptHallwayPawn": L.get_object_reference_type(u.Pawn),
    "CryptHallwayDistance": L.get_basic_type_by_name("real"),
    "CryptPlayerNavStatus": L.get_basic_type_by_name("int"),
    "CryptDoorKeepers": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptDoorLevels": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptDoorPeers": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptDoorProbeHistory": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptOpenDoorways": L.get_array_type(L.get_basic_type_by_name("bool")),
    "CryptDoorPathStatus": L.get_array_type(L.get_basic_type_by_name("int")),
    "CryptNextPathCheck": L.get_basic_type_by_name("real"),
    "CryptNextDoorCheck": L.get_basic_type_by_name("real"),
    "CryptConnectors": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptConnectorMarkers": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptDoorFirst": L.get_object_reference_type(u.Actor),
    "CryptDoorSecond": L.get_object_reference_type(u.Actor),
    "CryptStairDeadline": L.get_basic_type_by_name("real"),
    "CryptDownStairClass": L.get_class_reference_type(u.Actor),
    "CryptDownStairs": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptDownStairProbeSeen": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptDownStairLastContact": L.get_object_reference_type(u.Actor),
    "CryptEscapeStairTouchLatched": L.get_basic_type_by_name("bool"),
    "CryptStairHelper": L.get_object_reference_type(u.Actor),
    "CryptStairHelperSpawner": L.get_object_reference_type(u.Actor),
    "CryptStairHelperArmAfter": L.get_basic_type_by_name("real"),
    "CryptStairAttemptUntil": L.get_basic_type_by_name("real"),
    "CryptStairHelperArmed": L.get_basic_type_by_name("bool"),
    "CryptStairClass": L.get_class_reference_type(u.Actor),
    "CryptStair": L.get_object_reference_type(u.Actor),
    "CryptStairBox": L.get_object_reference_type(u.BoxComponent),
    "CryptStairOpeningRequested": L.get_basic_type_by_name("bool"),
    "CryptStairActivationPending": L.get_basic_type_by_name("bool"),
    "SeenMonsterAnimations": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptActorAnimationAttempts": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeAnimations": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeMeshPairs": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeRoleMesh": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptNativeRoleAnimation": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptActorProbeTime": L.get_basic_type_by_name("real"),
    "CryptActorProbeCount": L.get_basic_type_by_name("int"),
    "CryptTransitActorProbeCount": L.get_basic_type_by_name("int"),
    "CryptActorSamplesChanged": L.get_basic_type_by_name("bool"),
    "CryptTransitRoom": L.get_object_reference_type(u.LevelStreamingDynamic),
    "CryptTransitLoadBy": L.get_basic_type_by_name("real"),
    "CryptTransitLandBy": L.get_basic_type_by_name("real"),
    "CryptTransitNextProbe": L.get_basic_type_by_name("real"),
    "CryptTransitReturn": L.get_struct_type(u.Vector.static_struct()),
    "CryptTransitFacing": L.get_struct_type(u.Rotator.static_struct()),
    "FirstCourierBox": L.get_object_reference_type(u.Object),
    "CryptCourierProbeReceiver": L.get_object_reference_type(raw_class),

    "CryptPortalGates": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptPortalTouchLatched": L.get_array_type(L.get_basic_type_by_name("bool")),
    "CryptPortalOpenObserved": L.get_array_type(L.get_basic_type_by_name("bool")),
    "CryptLegacyPortalMarkerClass": L.get_class_reference_type(u.Actor),
    "CryptPortalNeedsScan": L.get_basic_type_by_name("bool"),
    "CryptPortalJournalDirty": L.get_basic_type_by_name("bool"),
    "CryptPortalNextContactCheck": L.get_basic_type_by_name("real"),
    "RuinsKeepConnector": L.get_object_reference_type(u.Actor),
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
    "CourierPanel": L.get_object_reference_type(u.UserWidget),
    "CourierDisabledViews": L.get_array_type(L.get_object_reference_type(u.Widget)),
    "CourierPanelOpacity": L.get_basic_type_by_name("real"),
    "ControllerCourierClass": L.get_class_reference_type(u.ActorComponent),
    "NativeInventoryClass": L.get_class_reference_type(u.ActorComponent),
    "InteractionAbilityClass": L.get_class_reference_type(u.GameplayAbility),
    "NpcInteractionAbilityClass": L.get_class_reference_type(u.GameplayAbility),
    "ObservedInteractionTarget": L.get_object_reference_type(u.Actor),
    "QueuedInteractionTarget": L.get_object_reference_type(u.Actor),
    "CourierListener": L.get_object_reference_type(u.AbilityAsync),
    "ListeningTraveler": L.get_object_reference_type(u.Pawn),
    "AwaitLateCourierHit": L.get_basic_type_by_name("bool"),
    "CourierLateUntil": L.get_basic_type_by_name("real"),
    "CourierQuietUntil": L.get_basic_type_by_name("real"),
    "IgnoreCourierEvents": L.get_basic_type_by_name("bool"),
    "EarlyCourierHit": L.get_object_reference_type(u.Actor),
    "EarlyCourierFrame": L.get_basic_type_by_name("int64"),
    "CourierHadNativeTarget": L.get_basic_type_by_name("bool"),
    "NativeInteractionActive": L.get_basic_type_by_name("bool"),
    "NativeInteractionAmbiguous": L.get_basic_type_by_name("bool"),
    "NativeInteractionDefinitionOnly": L.get_basic_type_by_name("bool"),
    "CourierOpenPending": L.get_basic_type_by_name("bool"),
    "CourierPressedKey": L.get_struct_type(u.Key.static_struct()),
    "CourierPollAt": L.get_basic_type_by_name("real"),
    "CourierEarliestOpen": L.get_basic_type_by_name("real"),
    "CourierBagClass": L.get_class_reference_type(u.UserWidget),
    "CourierItemClass": L.get_class_reference_type(u.UserWidget),
    "CourierBag": L.get_object_reference_type(u.UserWidget),
    "CourierOwnsCursor": L.get_basic_type_by_name("bool"),
    "CourierDragging": L.get_basic_type_by_name("bool"),
    "CourierProbeView": L.get_object_reference_type(u.Widget),
    "CourierItemCount": L.get_basic_type_by_name("int"),
    "CourierTarget": L.get_object_reference_type(u.Actor),
    "CourierWalk": L.get_object_reference_type(u.Widget),
    "CourierSwitcher": L.get_object_reference_type(u.WidgetSwitcher),
    "CourierSwitchers": L.get_array_type(L.get_object_reference_type(u.WidgetSwitcher)),
    "CourierIndices": L.get_array_type(L.get_basic_type_by_name("int")),
    "CourierViews": L.get_array_type(L.get_object_reference_type(u.Widget)),
    "CourierVisibility": L.get_array_type(visibility_type),
    "CourierAction": L.get_object_reference_type(u.InputAction),
    "CourierKeys": L.get_array_type(L.get_struct_type(u.Key.static_struct())),
    "CourierStatus": L.get_basic_type_by_name("string"),
    "RoomMapViews": L.get_array_type(L.get_object_reference_type(u.UserWidget)),
    "RoomMapPreviousVisibility": L.get_array_type(visibility_type),
    "RoomMapClass": L.get_class_reference_type(u.UserWidget),
    "RoomMapInputApplied": L.get_basic_type_by_name("bool"),
    "DungeonMapAction": L.get_object_reference_type(u.InputAction),
    "Room": L.get_object_reference_type(u.LevelStreamingDynamic),
    "Traveler": L.get_object_reference_type(u.Pawn),
    "Entrance": L.get_struct_type(u.Vector.static_struct()),
    "Facing": L.get_struct_type(u.Rotator.static_struct()),
    "Phase": L.get_basic_type_by_name("int"),
    "RoomStanding": L.get_struct_type(u.Vector.static_struct()),
    "RoomStandingFacing": L.get_struct_type(u.Rotator.static_struct()),
    "LandBy": L.get_basic_type_by_name("real"),
    "RoomUnloadPackage": L.get_basic_type_by_name("name"),
    "GateOwnership": L.get_basic_type_by_name("int"),
    "GateMoved": L.get_basic_type_by_name("bool"),
    "Floor1State": L.get_basic_type_by_name("int"),
    "Floor1NextCheck": L.get_basic_type_by_name("real"),
    "Floor1ConfirmedGone": L.get_basic_type_by_name("int"),
    "Floor1SeenLevels": L.get_array_type(L.get_basic_type_by_name("string")),
    "Floor1Cells": L.get_array_type(L.get_basic_type_by_name("int")),
    "Floor1InvalidLayout": L.get_basic_type_by_name("bool"),
    "Floor1RetireIndex": L.get_basic_type_by_name("int"),
    "Floor1RetirePending": L.get_basic_type_by_name("bool"),
    "Floor1Generation": L.get_basic_type_by_name("string"),
    "Floor1OriginalForceGC": L.get_basic_type_by_name("int"),
    "Floor1ScopedEndPlay": L.get_basic_type_by_name("bool"),
    "Floor1CheckpointPrepared": L.get_basic_type_by_name("bool"),
    "Floor1Packages": L.get_array_type(L.get_basic_type_by_name("name")),
    "Floor1Streams": L.get_array_type(L.get_object_reference_type(u.LevelStreaming)),
    "CryptExitSpawner": L.get_object_reference_type(u.Actor),
    "LoadTimeout": L.get_basic_type_by_name("real"),
    "RetryAt": L.get_basic_type_by_name("real"),
    "Deadline": L.get_basic_type_by_name("real"),
    **{"Crypt" + layer: L.get_object_reference_type(u.LevelStreamingDynamic) for layer in layers},
    "Clock": L.get_object_reference_type(hud_class),
    "OrdinaryLootPanelClass": L.get_class_reference_type(u.UserWidget),
    "CharacterLootPanelClass": L.get_class_reference_type(u.UserWidget),
    "CharacterLootBagClass": L.get_class_reference_type(u.UserWidget),
    "ExpressWidgetClass": L.get_class_reference_type(u.UserWidget),
    "ExpressNpcClass": L.get_class_reference_type(u.Actor),
    "ExpressObservations": L.get_object_reference_type(record_class),
    "NextObservation": L.get_basic_type_by_name("real"),
    "ObservationsLeft": L.get_basic_type_by_name("int"),
    "SecondsShown": L.get_basic_type_by_name("int"),
    "OriginalController": L.get_object_reference_type(u.PlayerController),
    "OriginalPlayerState": L.get_object_reference_type(u.PlayerState),
    "EscapeGate": L.get_object_reference_type(u.Actor),
    "GateOrigin": L.get_struct_type(u.Vector.static_struct()),
    "GateRotation": L.get_struct_type(u.Rotator.static_struct()),
    "Record": L.get_object_reference_type(record_class),
    "Attributes": L.get_array_type(L.get_struct_type(u.GameplayAttribute.static_struct())),
    "CourierRoomSeconds": L.get_basic_type_by_name("real"),
}.items():
    assert L.add_member_variable(bp, name, kind)
eg=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"EventGraph")
listen_event=eg.add_custom_event_node("StartCourierListener")
assert L.compile_blueprint(bp)
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")


def pin(node, name, output=False):
    pins = (L.list_output_pins if output else L.list_input_pins)(node)
    for p in pins:
        if str(p.get_pin_name()) == name:
            return p
    raise ValueError((L.get_node_title(node), name, [str(p.get_pin_name()) for p in pins]))


def wire(node, name, value):
    target = pin(node, name)
    if isinstance(value, tuple):
        assert pin(*value, output=True).try_create_connection(target), (name, value)
    else:
        assert target.set_pin_value(value), (name, value)


def call(owner, name, **args):
    path = owner if owner.startswith("/") else "/Script/Engine." + owner
    node = g.add_call_function_node(path + ":" + name)
    assert node, (owner, name)
    for k, v in args.items():
        wire(node, k, v)
    return node


def value(owner, name, **args):
    return call(owner, name, **args), "ReturnValue"


def after(source, node, entry="execute"):
    wire(node, entry, source)
    return node, "then"


def store(source, name, data):
    node = g.add_set_member_variable_node(name)
    wire(node, name, data)
    return after(source, node)


def get(name):
    return g.add_get_member_variable_node(name), name


def branch(source, condition):
    node = g.add_branch_node()
    wire(node, "Condition", condition)
    after(source, node)
    return (node, "then"), (node, "else")


def phase(n):
    return value("KismetMathLibrary", "EqualEqual_IntInt", A=get("Phase"), B=str(n))


def valid(obj):
    return value("KismetSystemLibrary", "IsValid", Object=obj)


def equal(a, b):
    return value("KismetMathLibrary", "EqualEqual_ObjectObject", A=a, B=b)


def now():
    return value("GameplayStatics", "GetTimeSeconds")


def record_stage(source, stage):
    """Take observations synchronously on either side of each transfer."""
    src, skip = branch(source, valid(get("Record")))
    events = g.add_get_member_variable_node("Events", record_class.get_path_name())
    wire(events, "self", get("Record"))
    def append(s, item):
        return after(s, call("KismetArrayLibrary", "Array_Add", TargetArray=(events, "Events"), NewItem=item))
    src = append(src, value("KismetStringLibrary", "BuildString_Double", AppendTo="@", Prefix=stage+" ", InDouble=now()))
    gas = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    component = value(gas, "GetAbilitySystemComponent", Actor=pawn)
    for title, obj in (("Pawn", pawn), ("Controller", controller), ("PlayerState", (state, "PlayerState")), ("ASC", component)):
        src = append(src, value("KismetStringLibrary", "Concat_StrStr", A=title+"=",
                                B=value("KismetSystemLibrary", "GetPathName", Object=obj)))
    src, no_component = branch(src, valid(component))
    all_attrs = call("/Script/GameplayAbilities.AbilitySystemComponent", "GetAllAttributes", self=component)
    src = store(src, "Attributes", (all_attrs, "OutAttributes"))
    loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    after(src, loop, "Exec")
    wire(loop, "Array", get("Attributes"))
    attribute = loop, "Array Element"
    good, _ = branch((loop, "LoopBody"), value(gas, "IsValid", Attribute=attribute))
    read = call("/Script/GameplayAbilities.AbilitySystemComponent", "GetGameplayAttributeValue",
                self=component, Attribute=attribute)
    good, _ = branch(good, (read, "bFound"))
    name = value(gas, "GetDebugStringFromGameplayAttribute", Attribute=attribute)
    append(good, value("KismetStringLibrary", "BuildString_Double", AppendTo=name, Prefix="=", InDouble=(read, "ReturnValue")))
    src = after(join((loop, "Completed"), no_component), call("GameplayStatics", "SaveGameToSlot",
                      SaveGameObject=get("Record"), SlotName="DNDCryptTransit3728", UserIndex="0"))
    return join(src, skip)


def join(*sources):
    node = g.add_branch_node()
    wire(node, "Condition", "true")
    for source in sources:
        after(source, node)
    return node, "then"


def room_seconds_remaining():
    remaining = value("KismetMathLibrary", "Subtract_DoubleDouble",
                      A=get("Deadline"), B=get("CourierRoomSeconds"))
    return value("KismetMathLibrary", "FCeil", A=value("KismetMathLibrary", "FMax", A=remaining, B="0"))


def room_time_caption(seconds):
    digits = value("KismetTextLibrary", "Conv_IntToText", Value=seconds,
                   bUseGrouping="false", MinimumIntegralDigits="2")
    caption = value("KismetStringLibrary", "Concat_StrStr", A="00 : ",
                    B=value("KismetTextLibrary", "Conv_TextToString", InText=digits))
    return value("KismetTextLibrary", "Conv_StringToText", InString=caption)


def release(source, field):
    yes, missing = branch(source, valid(get(field)))
    done = after(yes, call("LevelStreaming", "SetIsRequestingUnloadAndRemoval",
                          self=get(field), bInIsRequestingUnloadAndRemoval="true"))
    return join(done, missing)



def record_exit_selection(source):
    saving, missing = branch(source, valid(get("Record")))
    events = g.add_get_member_variable_node("Events", record_class.get_path_name())
    wire(events, "self", get("Record"))
    def append(source, label, value_string):
        line = value("KismetStringLibrary", "Concat_StrStr", A=label+"=", B=value_string)
        return after(source, call("KismetArrayLibrary", "Array_Add", TargetArray=(events, "Events"), NewItem=line))
    gate = get("EscapeGate")
    crypt, remaining = branch(saving, value("KismetMathLibrary","EqualEqual_IntInt",A=get("GateOwnership"),B="3"))
    persistent, fallback = branch(remaining, value("KismetMathLibrary","EqualEqual_IntInt",A=get("GateOwnership"),B="2"))
    saving = join(append(crypt,"ExitOwnership","crypt-instance"), append(persistent,"ExitOwnership","persistent-level"),
                  append(fallback,"ExitOwnership","floor-dependent/unknown"))
    for name, obj in (("ExitActor",gate), ("ExitOuter",value("KismetSystemLibrary","GetOuterObject",Object=gate)),
                      ("ExitLevel",value("Actor","GetLevel",self=gate))):
        saving = append(saving, name, value("KismetSystemLibrary","GetPathName",Object=obj))
    ability_api = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    spawner = get("CryptExitSpawner")
    asc = value(ability_api, "GetAbilitySystemComponent", Actor=gate)
    for name, obj in (("ExitSpawner", spawner), ("ExitASC", asc)):
        saving = append(saving, name, value("KismetSystemLibrary", "GetPathName", Object=obj))
    inspect, no_asc = branch(saving, valid(asc))
    abilities = call("/Script/GameplayAbilities.AbilitySystemComponent", "GetAllAbilities", self=asc)
    granted = value("KismetArrayLibrary", "Array_Length", TargetArray=(abilities, "OutAbilityHandles"))
    inspect = append(after(inspect, abilities), "ExitGrantedAbilityCount",
                     value("KismetStringLibrary", "Conv_IntToString", InInt=granted))
    saving = join(inspect, append(no_asc, "ExitGrantedAbilityCount", "-1"))
    for layer in layers:
        package = value("LevelStreaming","GetWorldAssetPackageFName",self=get("Crypt"+layer))
        saving = append(saving, "ExitTarget"+layer, value("KismetStringLibrary","Conv_NameToString",InName=package))
    saving = after(saving, call("GameplayStatics","SaveGameToSlot",SaveGameObject=get("Record"),
                                SlotName="DNDCryptTransit3728",UserIndex="0"))
    return join(saving,missing)


def record_room_removal(source, stage):
    saving, missing = branch(source, valid(get("Record")))
    events = g.add_get_member_variable_node("Events", record_class.get_path_name())
    wire(events, "self", get("Record"))
    package = value("KismetStringLibrary", "Conv_NameToString", InName=get("RoomUnloadPackage"))
    line = value("KismetStringLibrary", "BuildString_Double", AppendTo=stage+" ",
                 Prefix="", InDouble=now(), Suffix=" ")
    line = value("KismetStringLibrary", "Concat_StrStr", A=line, B=package)
    saving = after(saving, call("KismetArrayLibrary", "Array_Add", TargetArray=(events, "Events"), NewItem=line))
    saving = after(saving, call("GameplayStatics", "SaveGameToSlot", SaveGameObject=get("Record"),
                                SlotName="DNDCryptTransit3728", UserIndex="0"))
    return join(saving, missing)


def finish_room_removal(source):
    source = after(source, g.add_set_member_variable_node("Room"))
    source = after(source, g.add_set_member_variable_node("RoomUnloadPackage"))
    source = store(source, "Phase", "6")
    source = after(source, call("Actor", "SetActorTickInterval", TickInterval="0"))
    keep_map_input, no_crypt = branch(source, get("CryptStarted"))
    tick_enabled(no_crypt, False)
    return keep_map_input


def remove_clock(source):
    source = after(source,call(L.generated_class(bp).get_path_name(),"StopCourierListener"))
    source = after(source, call(L.generated_class(bp).get_path_name(), "CloseCourierPanel"))
    source = after(source, call(L.generated_class(bp).get_path_name(), "RestoreRoomMaps"))
    yes, missing = branch(source, valid(get("Clock")))
    return join(after(yes, call("/Script/UMG.Widget", "RemoveFromParent", self=get("Clock"))), missing)


def unload(source, phase_after=3):
    source = store(source, "Phase", str(phase_after))
    source = store(source, "Deadline", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="3.0"))
    source = remove_clock(source)
    for field in ("Room", "CryptA", "CryptD", "CryptS"):
        source = release(source, field)


def teleport(destination, rotation):
    return call("Actor", "K2_TeleportTo", self=get("Traveler"), DestLocation=destination, DestRotation=rotation)


def tick_enabled(source, enabled):
    return after(source, call("Actor", "SetActorTickEnabled", bEnabled=str(enabled).lower()))


begin = g.find_event_node("ReceiveBeginPlay") or L.add_event_override(bp, "ReceiveBeginPlay", u.IntPoint(0, 0))
begin_ready = tick_enabled((begin, "then"), False)
after(begin_ready, call("KismetSystemLibrary", "K2_SetTimer",
                        FunctionName="RepairRuinsKeepSeam", Time="1.0",
                        bLooping="true", bMaxOncePerFrame="true"))
request = g.add_custom_event_node("RequestDescent")
start, _ = branch((request, "then"), phase(0))
pawn = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
state = g.add_get_member_variable_node("PlayerState", "/Script/Engine.Pawn")
wire(state, "self", pawn)
start, _ = branch(start, valid(pawn))
start = tick_enabled(start, True)
start = store(start, "Traveler", pawn)
start = store(start, "OriginalController", controller)
start = store(start, "OriginalPlayerState", (state, "PlayerState"))
new_record = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
start = store(after(start, new_record), "Record", (new_record, "ReturnValue"))
start = after(start, call(L.generated_class(bp).get_path_name(), "ResetCourierJournal"))
start = store(start, "Entrance", value("Actor", "K2_GetActorLocation", self=get("Traveler")))
start = store(start, "Facing", value("Actor", "K2_GetActorRotation", self=get("Traveler")))
start = store(start, "Floor1State", "0")
start = store(start, "Floor1NextCheck", "0")
start = store(start, "Floor1CheckpointPrepared", "false")
start = store(start, "Phase", "1")
start = store(start, "Deadline", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="45.0"))
load = call("LevelStreamingDynamic", "LoadLevelInstance",
            LevelName="/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Crypt_DownRooms",
            Location="(X=200000,Y=0,Z=0)")
start = after(start, load)
start = store(start, "Room", (load, "ReturnValue"))
_, failed = branch(start, (load, "bOutSuccess"))
unload(failed)

tick = g.find_event_node("ReceiveTick") or L.add_event_override(bp, "ReceiveTick", u.IntPoint(0, 0))
crypt_tick, transit_tick = branch((tick, "then"), phase(6))
crypt_tick = after(crypt_tick, call(L.generated_class(bp).get_path_name(), "UpdateCryptMaps"))
crypt_tick = after(crypt_tick, call(L.generated_class(bp).get_path_name(), "CheckCryptStairContact"))
crypt_tick = after(crypt_tick, call(L.generated_class(bp).get_path_name(), "CheckCryptRedPortals"))
after(crypt_tick, call(L.generated_class(bp).get_path_name(), "CheckCryptDownStairContact"))
# The terminal room runs its courier lifecycle without entering the first room's timer.
for holding_phase, procedure in ((12, "FindCryptTransitSpawn"), (13, "CheckCryptTransitLanding"),
                                 (14, "TickCryptTransitCourier"), (15, "DrainCryptTransit")):
    holding_tick, transit_tick = branch(transit_tick, phase(holding_phase))
    after(holding_tick, call(L.generated_class(bp).get_path_name(), procedure))
ticking = after(transit_tick,
    call(L.generated_class(bp).get_path_name(), "KeepCourierCargoHidden"))
ticking = after(ticking, call(L.generated_class(bp).get_path_name(), "AdvanceFirstFloor"))
loading, other = branch(ticking, phase(1))
expired = value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("Deadline"))
late, loading = branch(loading, expired)
unload(late)
loading, _ = branch(loading, valid(get("Room")))
loading, _ = branch(loading, value("LevelStreaming", "IsLevelVisible", self=get("Room")))
loading, lost = branch(loading, equal(get("Traveler"), pawn))
unload(lost)
level = value("LevelStreaming", "GetLoadedLevel", self=get("Room"))
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
scanning = after(loading, scan)
loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(loop, "Array", (scan, "OutActors"))
after(scanning, loop, "Exec")
actor = loop, "Array Element"
outer = value("KismetSystemLibrary", "GetOuterObject", Object=actor)
match, _ = branch((loop, "LoopBody"), equal(outer, level))
cls = value("GameplayStatics", "GetObjectClass", Object=actor)
name = value("KismetSystemLibrary", "GetClassDisplayName", Class=cls)
match, _ = branch(match, value("KismetStringLibrary", "EqualEqual_StrStr", A=name, B="DCPlayerDown"))
jump = teleport(value("Actor", "K2_GetActorLocation", self=actor), value("Actor", "K2_GetActorRotation", self=actor))
arrived, _ = branch(after(record_stage(match, "ruins-leave"), jump), (jump, "ReturnValue"))
arrived = record_stage(arrived, "room-arrive")
arrived = after(arrived, call(L.generated_class(bp).get_path_name(), "HideRoomMaps"))
arrived = store(arrived, "Phase", "5")
after(arrived, loop, "Break")
missing, _ = branch((loop, "Completed"), phase(1))
unload(missing)

waiting, other = branch(other, phase(5))
counting, other = branch(other, phase(2))
recovery, idle = branch(other, phase(7))
inside, lost = branch(join(waiting, counting), equal(get("Traveler"), pawn))
unload(lost)
forward = inside
waiting, forward = branch(forward, phase(5))
_, ready = branch(waiting, value("Pawn", "IsMoveInputIgnored", self=pawn))
room_base = value("Pawn","GetMovementBaseActor",Pawn=pawn)
ready, _ = branch(ready,valid(room_base))
ready, _ = branch(ready,equal(value("KismetSystemLibrary","GetOuterObject",Object=room_base),
                             value("LevelStreaming","GetLoadedLevel",self=get("Room"))))
ready = record_stage(ready, "room-stable")
ready = store(ready,"RoomStanding",value("Actor","K2_GetActorLocation",self=pawn))
ready = store(ready,"RoomStandingFacing",value("Actor","K2_GetActorRotation",self=pawn))

clock = call("/Script/UMG.WidgetBlueprintLibrary", "Create", WidgetType=hud_class.get_path_name(),
             OwningPlayer=controller)
receiver = value("GameplayStatics", "GetActorOfClass", ActorClass=L.generated_class(bp).get_path_name())
ready = after(ready, receiver[0])
for field, path in (
        ("ControllerCourierClass", "/Script/DungeonCrawler.DCExpressmanComponent"),
        ("NativeInventoryClass", "/Script/DungeonCrawler.DCInventoryComponent"),
        ("InteractionAbilityClass", "/Script/DungeonCrawler.GA_Interact"),
        ("NpcInteractionAbilityClass", "/Script/DungeonCrawler.DCNPCInteractAbility"),
        ("CourierBagClass", "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/WB_RawStorage.WB_RawStorage_C"),
        ("OrdinaryLootPanelClass", "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/WB_Storage_Looting.WB_Storage_Looting_C"),
        ("CharacterLootPanelClass", "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/WB_CharacterInventory_LootingCharacter.WB_CharacterInventory_LootingCharacter_C"),
        ("CharacterLootBagClass", "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/v2_WB_Bag.v2_WB_Bag_C"),
        ("CourierItemClass", "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/v2_WB_BagItem.v2_WB_BagItem_C"),
        ("ExpressWidgetClass", "/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/NPC/Expressman/WB_Storage_Expressman.WB_Storage_Expressman_C"),
        ("ExpressNpcClass", "/Game/DungeonCrawler/Characters/Npc/Expressman/BP_Expressman.BP_Expressman_C")):
    soft = value("KismetSystemLibrary", "MakeSoftClassPath", PathString=path)
    load_class = call("KismetSystemLibrary", "LoadClassAsset_Blocking", AssetClass=value(
        "KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=soft))
    ready = after(after(ready, load_class), call("KismetSystemLibrary", "SetClassPropertyByName",
                  Object=receiver, PropertyName=field, Value=(load_class, "ReturnValue")))
new_record = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
ready = store(after(ready, new_record), "ExpressObservations", (new_record, "ReturnValue"))
ready = store(ready, "ObservationsLeft", "1")
ready = store(ready, "NextObservation", "0")
ready = after(after(ready, clock), call("KismetSystemLibrary", "SetObjectPropertyByName",
             Object=receiver, PropertyName="Clock", Value=(clock, "ReturnValue")))
ready, no_clock = branch(ready, valid(get("Clock")))
ready = after(ready, call("/Script/UMG.Widget", "SetVisibility", self=get("Clock"), InVisibility="HitTestInvisible"))
ready = after(ready, call("/Script/UMG.UserWidget", "AddToViewport", self=get("Clock"), ZOrder="50"))
# The clock owns its text. Loading the original decorative brush is optional.
brush_path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=
                   "/Game/DungeonCrawler/UI/Resources/Dungeon/GameStartTimer_BG.GameStartTimer_BG")
brush = call("KismetSystemLibrary", "LoadAsset_Blocking", Asset=value(
    "KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=brush_path))
paint, no_brush = branch(after(ready, brush), valid((brush, "ReturnValue")))
bg = g.add_get_member_variable_node("TimerBackground", hud_class.get_path_name())
wire(bg, "self", get("Clock"))
paint = after(paint, call("/Script/UMG.Image", "SetBrushResourceObject", self=(bg, "TimerBackground"),
                          ResourceObject=(brush, "ReturnValue")))
paint = after(paint, call("/Script/UMG.Widget", "SetVisibility", self=(bg, "TimerBackground"),
                          InVisibility="HitTestInvisible"))
ready = store(join(paint, no_brush, no_clock), "SecondsShown", "-1")
ready = store(ready, "CourierRoomSeconds", now())
ready = store(ready, "Deadline", value("KismetMathLibrary", "Add_DoubleDouble", A=get("CourierRoomSeconds"), B="30"))

journal_record = call("GameplayStatics", "CreateSaveGameObject", SaveGameClass=record_class.get_path_name())
ready = store(after(ready, journal_record), "CourierJournal", (journal_record, "ReturnValue"))
ready = store(ready, "CourierJournalExpired", "false")
ready = store(ready, "CourierJournalPreviousCargo", "")
ready = store(ready, "CourierJournalNextSample", get("CourierRoomSeconds"))
ready = after(ready, call(L.generated_class(bp).get_path_name(), "RecordCourierJournal", Stage="room-arrive"))
ready = store(ready, "LoadTimeout",
    value("KismetMathLibrary", "Add_DoubleDouble", A=get("Deadline"), B="45"))
ready = store(ready, "Phase", "2")
after(ready,call(L.generated_class(bp).get_path_name(),"StartCourierListener"))
def courier_room_active():
    return value("KismetMathLibrary", "BooleanOR", A=phase(2), B=phase(14))


def build_listener():
    arm,_=branch((listen_event,"then"),courier_room_active())
    arm,_=branch(arm,valid(get("Traveler")))
    _,arm=branch(arm,valid(get("CourierListener")))
    arm=store(arm,"ListeningTraveler",get("Traveler"))
    actions=[str(x) for x in g.list_available_nodes([]) if "waitgameplayeventtoactor" in str(x).lower()]
    assert len(actions)==1, [actions, [str(x) for x in g.list_available_nodes([]) if "async" in str(x).lower()][:40]]
    listener = g.create_node_from_name(actions[0],u.Vector2D(),[])
    assert listener,actions
    wire(listener,"TargetActor",get("Traveler"))
    wire(listener,"EventTag",'(TagName="Ability.NPC.Interact")')
    wire(listener,"OnlyTriggerOnce","false")
    wire(listener,"OnlyMatchExact","true")
    store(after(arm,listener),"CourierListener",(listener,"AsyncTaskProxy"))
    received,_=branch((listener,"EventReceived"),courier_room_active())
    received,_=branch(received,equal(get("Traveler"),get("ListeningTraveler")))
    received,_=branch(received,valid(get("OriginalController")))
    received,_=branch(received,equal(get("Traveler"),value("Controller","K2_GetPawn",self=get("OriginalController"))))
    received,_=branch(received,value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=now(),B=get("CourierQuietUntil")))
    _,received=branch(received,get("IgnoreCourierEvents"))
    crypt_room, first_room = branch(received, phase(14))
    first_room, _ = branch(first_room, value("KismetMathLibrary", "Less_DoubleDouble", A=now(), B=get("Deadline")))
    received = join(crypt_room, first_room)
    payload=pin(listener,"Payload",output=True)
    breaks=[str(x) for x in g.list_available_nodes([payload]) if "breakgameplayeventdata" in str(x).lower()]
    assert len(breaks)==1,breaks
    fields=g.create_node_from_name(breaks[0],u.Vector2D(),[payload])
    wire(fields,"GameplayEventData",(listener,"Payload"))
    gas_api="/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
    context=fields,"ContextHandle"
    received,_=branch(received,value(gas_api,"EffectContextHasHitResult",EffectContext=context))
    hit=value(gas_api,"EffectContextGetHitResult",EffectContext=context)
    hit_actor=call("GameplayStatics","BreakHitResult",Hit=hit),"HitActor"
    received,_=branch(received,valid(hit_actor))
    # Only the genuine hit from the completed interaction can be opened.
    received,_=branch(received,value("Actor","HasAuthority",self=hit_actor))
    loot_owner_path=value("KismetSystemLibrary","MakeSoftClassPath",PathString="/Script/DungeonCrawler.DCCharacterBase")
    loot_owner=call("KismetSystemLibrary","LoadClassAsset_Blocking",AssetClass=value(
        "KismetSystemLibrary","Conv_SoftClassPathToSoftClassRef",SoftClassPath=loot_owner_path))
    received,_=branch(after(received,loot_owner),value("KismetSystemLibrary","IsValidClass",Class=(loot_owner,"ReturnValue")))
    received,_=branch(received,value("KismetMathLibrary","ClassIsChildOf",
        TestClass=value("GameplayStatics","GetObjectClass",Object=hit_actor),ParentClass=(loot_owner,"ReturnValue")))
    distance=value("Actor","GetDistanceTo",self=get("Traveler"),OtherActor=hit_actor)
    received,_=branch(received,value("KismetMathLibrary","LessEqual_DoubleDouble",A=distance,B="250"))
    crypt_room, first_room = branch(received, phase(14))
    room_paths = []
    for check, room_field in ((first_room, "Room"), (crypt_room, "CryptTransitRoom")):
        check, _ = branch(check, valid(get(room_field)))
        room_level = value("LevelStreaming", "GetLoadedLevel", self=get(room_field))
        check, _ = branch(check, valid(room_level))
        if room_field == "Room":
            actor_level = value("KismetSystemLibrary", "GetOuterObject", Object=hit_actor)
        else:
            actor_level = value("Actor", "GetLevel", self=hit_actor)
        check, _ = branch(check, equal(actor_level, room_level))
        room_paths.append(check)
    received = join(*room_paths)
    after(received,call(L.generated_class(bp).get_path_name(),"OpenOrdinaryCourierLoot",TargetActor=hit_actor,HitResult=hit))

build_listener()


counting, _ = branch(forward, phase(2))
room_delta = value("KismetMathLibrary", "FMax", A=(tick, "DeltaSeconds"), B="0")
counting = store(counting, "CourierRoomSeconds", value("KismetMathLibrary", "Add_DoubleDouble",
                                                      A=get("CourierRoomSeconds"), B=room_delta))
counting = after(counting, call(L.generated_class(bp).get_path_name(), "RefreshBoundCourierPanel"))
counting = after(counting, call(L.generated_class(bp).get_path_name(), "RefreshNativeCourierPanel"))
# Sample only on entry and around an F interaction. No world-wide per-frame searches.
pressed, not_pressed = branch(counting, value("PlayerController", "WasInputKeyJustPressed", self=controller, Key="F"))
pressed = store(store(pressed, "ObservationsLeft", "6"), "NextObservation", "0")
pending, skip = branch(join(pressed, not_pressed), value("KismetMathLibrary", "Greater_IntInt", A=get("ObservationsLeft"), B="0"))
sample, early = branch(pending, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("NextObservation")))
sample = store(store(sample, "ObservationsLeft", value("KismetMathLibrary", "Subtract_IntInt", A=get("ObservationsLeft"), B="1")),
               "NextObservation", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="1"))
sample, no_record = branch(sample, valid(get("ExpressObservations")))
lines = g.add_get_member_variable_node("Events", record_class.get_path_name())
wire(lines, "self", get("ExpressObservations"))
def log_line(src, item):
    return after(src, call("KismetArrayLibrary", "Array_Add", TargetArray=(lines,"Events"), NewItem=item))
def describe(src, name, obj):
    return log_line(src, value("KismetStringLibrary", "Concat_StrStr", A=name+"=", B=value(
        "KismetSystemLibrary", "GetPathName", Object=obj)))
sample = log_line(sample, value("KismetStringLibrary", "BuildString_Double", AppendTo="time=", InDouble=now()))
sample = describe(sample, "timer", get("Clock"))
sample = log_line(sample, value("KismetStringLibrary", "Concat_StrStr", A="openPath=", B=get("CourierStatus")))
sample = describe(sample, "selectedCourier", get("CourierTarget"))

# Observe the controller and the recipient independently. A nearby NPC selected by
# our room manager is not evidence that the player's native interaction selected it.
for key,actor,component_class in (
        ("controllerCourierComponent",controller,get("ControllerCourierClass")),
        ("selectedNpcInventory",get("CourierTarget"),get("NativeInventoryClass")),
        ("travelerInventory",get("Traveler"),get("NativeInventoryClass"))):
    actor_found, no_actor = branch(sample,valid(actor))
    class_found, no_class = branch(actor_found,value("KismetSystemLibrary","IsValidClass",Class=component_class))
    component = value("Actor","GetComponentByClass",self=actor,ComponentClass=component_class)
    sampled = describe(class_found,key,component)
    sample = join(sampled,log_line(no_actor,key+"=actor-unavailable"),
                  log_line(no_class,key+"=class-unavailable"))
drag_operation = value("/Script/UMG.WidgetBlueprintLibrary","GetDragDroppingContent")
sample = describe(sample,"nativeDrag",drag_operation)
dragging, idle_drag = branch(sample,valid(drag_operation))
payload = g.add_get_member_variable_node("Payload","/Script/UMG.DragDropOperation")
wire(payload,"self",drag_operation)
dragging = describe(dragging,"nativeDragPayload",(payload,"Payload"))
sample = join(dragging,log_line(idle_drag,"nativeDragPayload=no-active-drag"))

sample=after(sample,call(L.generated_class(bp).get_path_name(),"RefreshRoomInteraction"))
for key,field in (("interactionActive","NativeInteractionActive"),("interactionAmbiguous","NativeInteractionAmbiguous"),
                  ("interactionDefinitionOnly","NativeInteractionDefinitionOnly")):
    sample=log_line(sample,value("KismetStringLibrary","BuildString_Bool",AppendTo=key+"=",InBool=get(field)))
sample=describe(sample,"interactionEventTarget",get("ObservedInteractionTarget"))
sample=describe(sample,"queuedInteractionTarget",get("QueuedInteractionTarget"))

def foreach(source, array):
    node = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    wire(node, "Array", array)
    after(source, node, "Exec")
    return node



def observe_loot_pane(observing, panel_class, bag_class, pane_name):
    widget_library = "/Script/UMG.WidgetBlueprintLibrary"
    widget = "/Script/UMG.Widget"
    observing, panel_missing = branch(observing,value("KismetSystemLibrary","IsValidClass",Class=panel_class))
    observing, bag_missing = branch(observing,value("KismetSystemLibrary","IsValidClass",Class=bag_class))
    panels = call(widget_library,"GetAllWidgetsOfClass",WidgetClass=panel_class,TopLevelOnly="false")
    panel_views = foreach(after(observing,panels),(panels,"FoundWidgets"))
    panel = panel_views,"Array Element"
    owned, _ = branch((panel_views,"LoopBody"),equal(
        value(widget,"GetOwningPlayer",self=panel),get("OriginalController")))
    visible, _ = branch(owned,value(widget,"IsVisible",self=panel))
    bags = call(widget_library,"GetAllWidgetsOfClass",WidgetClass=bag_class,TopLevelOnly="false")
    bag_views = foreach(after(visible,bags),(bags,"FoundWidgets"))
    bag = bag_views,"Array Element"
    tree = value("KismetSystemLibrary","GetOuterObject",Object=bag)
    in_panel, _ = branch((bag_views,"LoopBody"),equal(value("KismetSystemLibrary","GetOuterObject",Object=tree),panel))
    in_panel, _ = branch(in_panel,value(widget,"IsVisible",self=bag))
    geometry = value(widget,"GetCachedGeometry",self=bag)
    size = call("/Script/UMG.SlateBlueprintLibrary","GetLocalSize",Geometry=geometry)
    dimensions = call("KismetMathLibrary","BreakVector2D",InVec=(size,"ReturnValue"))
    for axis in ("X","Y"):
        in_panel, _ = branch(in_panel,value("KismetMathLibrary","Greater_DoubleDouble",A=(dimensions,axis),B="0"))
    in_panel = log_line(in_panel,"ordinaryLootPane="+pane_name)
    in_panel = describe(in_panel,"visibleOrdinaryLootPanel",panel)
    in_panel = describe(in_panel,"visibleOrdinaryLootBag",bag)
    inspect_items, _ = branch(in_panel,value("KismetSystemLibrary","IsValidClass",Class=get("CourierItemClass")))
    item_views = call(widget_library,"GetAllWidgetsOfClass",WidgetClass=get("CourierItemClass"),TopLevelOnly="false")
    inspect_items = after(after(inspect_items,item_views),call(L.generated_class(bp).get_path_name(),"CountCourierItems",
        Receiver=bag,Rows=(item_views,"FoundWidgets")))
    log_line(inspect_items,value("KismetStringLibrary","BuildString_Int",AppendTo="attachedOrdinaryLootItemViews=",
        InInt=get("CourierItemCount")))
    return join((panel_views,"Completed"),panel_missing,bag_missing)

native_view, sample = branch(sample, valid(get("CourierJournalNativeActor")))
native_view = log_line(native_view, value("KismetStringLibrary", "BuildString_Bool",
    AppendTo="nativeCourierInventoryPairVerified=", InBool=get("CourierJournalOpeningVerified")))
observing, not_selected = branch(sample,valid(get("CourierTarget")))
observing = observe_loot_pane(observing,get("OrdinaryLootPanelClass"),get("CourierBagClass"),"storage")
observing = observe_loot_pane(observing,get("CharacterLootPanelClass"),get("CharacterLootBagClass"),"character")
sample = join(observing,not_selected)
sample = describe(sample, "cargoActor", get("CourierStorageActor"))
sample = describe(sample, "cargoBox", get("PreparedCourierBox"))
sample = log_line(sample, value("KismetStringLibrary", "Concat_StrStr", A="cargoPropsId=", B=value(
    "KismetSystemLibrary", "Conv_PrimaryAssetIdToString", PrimaryAssetId=get("CourierPropsId"))))
for prefix, field in (("cargoLayoutState=", "CourierBoxCheck"), ("courierPanelState=", "CourierPanelStage")):
    sample = log_line(sample, value("KismetStringLibrary","Concat_StrStr", A=prefix, B=get(field)))
sample = log_line(sample, value("KismetStringLibrary","BuildString_Int", AppendTo="registeredCargoCells=",
                                InInt=value("KismetArrayLibrary","Array_Length",TargetArray=get("CourierReadIndexes"))))
observed, closed = branch(sample, valid(get("CourierBag")))
observed, hidden_panel = branch(observed, valid(get("BoundCourierLootPanel")))
observed = describe(observed, "activeCourierPanel", get("BoundCourierLootPanel"))
observed = describe(observed, "activeCargoReceiver", get("CourierBag"))
extent = value("/Script/UMG.SlateBlueprintLibrary","GetLocalSize", Geometry=value(
    "/Script/UMG.Widget","GetCachedGeometry", self=get("CourierBag")))
observed = log_line(observed, value("KismetStringLibrary","Concat_StrStr", A="visibleCargoExtent=",
                                    B=value("KismetStringLibrary","Conv_Vector2dToString",InVec=extent)))
rows = call("/Script/UMG.WidgetBlueprintLibrary", "GetAllWidgetsOfClass",
            WidgetClass=get("CourierItemClass"),TopLevelOnly="false")
observed = after(after(observed,rows), call(L.generated_class(bp).get_path_name(),"CountCourierItems",
                                           Receiver=get("CourierBag"),Rows=(rows,"FoundWidgets")))
observed = log_line(observed, value("KismetStringLibrary","BuildString_Int",AppendTo="attachedCargoItemViews=",
                                    InInt=get("CourierItemCount")))
sample = join(observed,closed,hidden_panel)
saved = after(join(sample, native_view),call("GameplayStatics","SaveGameToSlot", SaveGameObject=get("ExpressObservations"),
                                        SlotName="DNDExpressInteraction3740", UserIndex="0"))
counting = join(skip, early, no_record, saved)
seconds = room_seconds_remaining()
def label(source, message):
    text = g.add_get_member_variable_node("CountdownLabel", hud_class.get_path_name())
    wire(text, "self", get("Clock"))
    return after(source, call("/Script/UMG.TextBlock", "SetText", self=(text, "CountdownLabel"), InText=message))


room_expired = value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=get("CourierRoomSeconds"), B=get("Deadline"))
due, ticking = branch(counting, room_expired)
poll, wait_poll = branch(ticking, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                        A=get("CourierRoomSeconds"), B=get("CourierJournalNextSample")))
native_journal, legacy_journal = branch(poll, valid(get("CourierJournalNativeActor")))
has_box, unopened = branch(legacy_journal, valid(get("PreparedCourierBox")))
has_box = store(has_box, "CourierJournalNextSample",
                value("KismetMathLibrary", "Add_DoubleDouble", A=get("CourierRoomSeconds"), B="0.3"))
has_box = after(has_box, call(L.generated_class(bp).get_path_name(), "RecordCourierJournal",
                              Stage="room-transfer"))
ticking = join(has_box, unopened, native_journal, wait_poll)
saved_expiry, pending_expiry = branch(due, get("CourierJournalExpired"))
pending_expiry = after(pending_expiry, call(L.generated_class(bp).get_path_name(), "RecordCourierJournal",
                                            Stage="room-expired"))
due = join(saved_expiry, pending_expiry)
# End trading at the room deadline even while the next level finishes streaming.
due = after(due, call(L.generated_class(bp).get_path_name(), "CloseNativeCourierPanel", LeaveRoom="true"))
due = after(due, call(L.generated_class(bp).get_path_name(), "RestoreBoundCourierPanel"))
due = after(due,call(L.generated_class(bp).get_path_name(),"StopCourierListener"))
ticking, _ = branch(ticking, value("KismetMathLibrary", "NotEqual_IntInt", A=seconds, B=get("SecondsShown")))
ticking = store(ticking, "SecondsShown", seconds)

after(ticking, call(L.generated_class(bp).get_path_name(), "ShowRoomTime",
                   Caption=room_time_caption(get("SecondsShown"))))


# Allow slow storage to finish streaming without restarting the countdown.
due = after(due,call(L.generated_class(bp).get_path_name(),"ShowRoomTime",Caption="00 : 00"))
due = after(due, g.add_set_member_variable_node("ReceiverClock"))
toolate, due = branch(due, value("KismetMathLibrary", "Greater_DoubleDouble", A=get("CourierRoomSeconds"),
                      B=get("LoadTimeout")))
ready_to_advance = value("KismetMathLibrary", "EqualEqual_IntInt", A=get("Floor1State"), B="4")
due, floor1_waiting = branch(join(due, toolate), ready_to_advance)
after(floor1_waiting, call(L.generated_class(bp).get_path_name(), "ShowRoomTime", Caption="等待一层卸载…"))
toolate, due = branch(due, value("KismetMathLibrary", "Greater_DoubleDouble", A=get("CourierRoomSeconds"), B=get("LoadTimeout")))
failures = [toolate]
for layer in layers:
    handle = get("Crypt" + layer)
    due, missing_layer = branch(due, valid(handle))
    failures.append(missing_layer)
    due, _ = branch(due, value("LevelStreaming", "IsLevelVisible", self=handle))
for expected, actual in (("OriginalController", controller), ("OriginalPlayerState", (state, "PlayerState"))):
    due, changed = branch(due, equal(get(expected), actual))
    failures.append(changed)

# Claim the transfer before searching or moving any actor.
due = store(due, "Phase", "8")
start_cls = "/Script/Engine.Actor"
starts = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=start_cls)
found = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(found, "Array", (starts, "OutActors"))
after(after(due, starts), found, "Exec")
marker = found, "Array Element"
scope = value("KismetSystemLibrary", "GetOuterObject", Object=marker)
at_start, _ = branch((found, "LoopBody"), equal(scope, value("LevelStreaming", "GetLoadedLevel", self=get("CryptA"))))
cls_name = value("KismetSystemLibrary", "GetClassDisplayName", Class=value("GameplayStatics", "GetObjectClass", Object=marker))
at_start, _ = branch(at_start, value("KismetStringLibrary", "EqualEqual_StrStr", A=cls_name, B="DCPlayerStart"))

def in_spawn_level(actor):
    owner = value("KismetSystemLibrary","GetOuterObject",Object=actor)
    hits = [equal(owner,value("LevelStreaming","GetLoadedLevel",self=get("Crypt"+layer))) for layer in layers]
    return value("KismetMathLibrary","BooleanOR",A=hits[0],
                 B=value("KismetMathLibrary","BooleanOR",A=hits[1],B=hits[2]))

marker_location = value("Actor","K2_GetActorLocation",self=marker)
probe = call("KismetSystemLibrary","LineTraceSingle",
    Start=value("KismetMathLibrary","Add_VectorVector",A=marker_location,B="(X=0,Y=0,Z=40)"),
    End=value("KismetMathLibrary","Add_VectorVector",A=marker_location,B="(X=0,Y=0,Z=-250)"),
    TraceChannel="TraceTypeQuery1",bTraceComplex="false",DrawDebugType="None",bIgnoreSelf="true")
at_start, _ = branch(after(at_start,probe),(probe,"ReturnValue"))
impact = call("GameplayStatics","BreakHitResult",Hit=(probe,"OutHit"))
at_start, _ = branch(at_start,in_spawn_level((impact,"HitActor")))

selection = call(L.generated_class(bp).get_path_name(), "SelectCryptExit",
                 Candidates=(starts,"OutActors"), PortalClassName="BP_PedestalPortalScrollEscape_C")

def position(actor):
    return value("Actor", "K2_GetActorLocation", self=actor)


def rotation(actor):
    return value("Actor", "K2_GetActorRotation", self=actor)


selected, create = branch(after(at_start, selection), valid(get("EscapeGate")))
create = after(create, call(L.generated_class(bp).get_path_name(), "CreateCryptExit", CryptOwner=marker))
created, _ = branch(create, valid(get("EscapeGate")))
arrival = record_stage(join(selected, created), "room-leave")
arrival = after(arrival, call(L.generated_class(bp).get_path_name(), "RecordCryptExit"))
jump = teleport(position(marker),rotation(marker))
landed, blocked = branch(after(arrival,jump),(jump,"ReturnValue"))
after(blocked, found, "Break")
landed = store(landed,"LandBy",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="3"))
landed = store(landed,"Phase","9")
landed = after(landed,call("Controller","SetControlRotation",self=controller,NewRotation=rotation(marker)))
after(landed,found,"Break")
missing, _ = branch((found, "Completed"), phase(8))
failures.append(missing)
failed = store(join(*failures), "Phase", "7")
failed = after(failed, call(L.generated_class(bp).get_path_name(), "CloseCourierPanel"))
failed, _ = branch(failed, valid(get("Clock")))
failed = after(failed, call("/Script/UMG.Widget", "SetVisibility", self=get("Clock"), InVisibility="HitTestInvisible"))

label(failed, "正在重新加载下层…")
retry, _ = branch(recovery, equal(get("Traveler"), pawn))
for field, actual in (("OriginalController", controller), ("OriginalPlayerState", (state, "PlayerState"))):
    retry, _ = branch(retry, equal(get(field), actual))
retry, _ = branch(retry, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("RetryAt")))
retry = store(retry, "RetryAt", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="5"))
for layer in layers:
    retry = release(retry, "Crypt" + layer)
store(retry, "Phase", "10")


draining, idle = branch(idle,phase(10))
draining, _ = branch(draining,equal(get("Traveler"),pawn))
for layer in layers:
    previous = get("Crypt"+layer)
    present, absent = branch(draining,valid(previous))
    package = value("LevelStreaming","GetWorldAssetPackageFName",self=previous)
    registered = value("GameplayStatics","GetStreamingLevel",PackageName=package)
    _, removed = branch(present,equal(previous,registered))
    draining = join(absent,removed)
for layer in layers:
    load = call("LevelStreamingDynamic","LoadLevelInstance",LevelName=module+layer,Location=origin)
    draining = store(after(draining,load),"Crypt"+layer,(load,"ReturnValue"))
draining = store(draining,"LoadTimeout",value("KismetMathLibrary","Add_DoubleDouble",A=get("CourierRoomSeconds"),B="45"))
store(draining,"Phase","2")

checking, idle = branch(idle,phase(9))
checking, _ = branch(checking,equal(get("Traveler"),pawn))
floor_actor = value("Pawn","GetMovementBaseActor",Pawn=pawn)
based, airborne = branch(checking,valid(floor_actor))
grounded, wrong_floor = branch(based,in_spawn_level(floor_actor))
grounded = record_stage(grounded,"crypt-arrive")

manager_class = L.generated_class(bp).get_path_name()
crypt_started = store(remove_clock(grounded), "CryptStarted", "true")
crypt_started = after(crypt_started, call(manager_class, "PrepareCryptNeighbors"))
crypt_started = after(crypt_started, call(manager_class, "StreamCryptNeighbors"))
crypt_started = after(crypt_started, call("KismetSystemLibrary", "K2_SetTimer",
    FunctionName="StreamCryptNeighbors", Time="0.5", bLooping="true", bMaxOncePerFrame="true"))
crypt_started = after(crypt_started, call(manager_class, "OpenCryptMaps"))
after(crypt_started, call(manager_class, "RequestTransitRoomRemoval"))
late, _ = branch(join(airborne,wrong_floor),value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=now(),B=get("LandBy")))
back_to_room = teleport(get("RoomStanding"),get("RoomStandingFacing"))
back, _ = branch(after(late,back_to_room),(back_to_room,"ReturnValue"))
back = store(back,"Phase","7")
store(back,"RetryAt",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="1"))

removing, idle = branch(idle,phase(11))
changed = []
for expected, actual in (("Traveler",pawn), ("OriginalController",controller)):
    removing, mismatch = branch(removing,equal(get(expected),actual))
    changed.append(mismatch)
with_pawn, no_pawn = branch(removing,valid(pawn))
same_state, changed_state = branch(with_pawn,equal(get("OriginalPlayerState"),(state,"PlayerState")))
missing_pawn, no_state = branch(no_pawn,valid(get("OriginalPlayerState")))
finish_room_removal(join(*changed,changed_state,missing_pawn))
removing = join(same_state,no_state)
registered = value("GameplayStatics","GetStreamingLevel",PackageName=get("RoomUnloadPackage"))
_, removed = branch(removing,valid(registered))
still_referenced, released = branch(removed,valid(get("Room")))
_, released_level = branch(still_referenced,value("LevelStreaming","IsLevelLoaded",self=get("Room")))
finish_room_removal(record_room_removal(join(released,released_level),"room-unload-complete"))
cooldown, guard = branch(idle, phase(3))
ready, _ = branch(cooldown, expired)
tick_enabled(store(ready, "Phase", "0"), False)
# Hold requests after a return until the player walks clear of the original interaction.
guard, _ = branch(guard, phase(4))
same, replaced = branch(guard, equal(get("Traveler"), pawn))
tick_enabled(store(replaced, "Phase", "0"), False)
distance = value("KismetMathLibrary", "Vector_Distance2D",
                 V1=value("Actor", "K2_GetActorLocation", self=pawn), V2=get("Entrance"))
clear, _ = branch(same, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=distance, B="500"))
tick_enabled(store(clear, "Phase", "0"), False)
end = L.add_event_override(bp, "ReceiveEndPlay", u.IntPoint(0, 0))
end_retirement = after((end, "then"), call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="CheckFirstFloor"))
end_restored_gc = after(end_retirement, call(L.generated_class(bp).get_path_name(), "RestoreFloor1RetirementGC"))
end_restored_retirement = after(end_restored_gc, call(L.generated_class(bp).get_path_name(), "RestoreFloor1RetirementEndPlay"))
end_stopped = after(end_restored_retirement,call(L.generated_class(bp).get_path_name(),"StopCourierListener"))
end_closed = after(end_stopped, call(L.generated_class(bp).get_path_name(), "CloseCourierPanel"))

end_closed = after(end_closed, call(L.generated_class(bp).get_path_name(), "ReleaseCryptNeighbors"))
end_closed = after(end_closed, call(L.generated_class(bp).get_path_name(), "CloseCryptMaps"))
end_closed = release(end_closed, "CryptTransitRoom")
end_restored = after(end_closed, call(L.generated_class(bp).get_path_name(), "RestoreRoomMaps"))
end_removing, _ = branch(end_restored, phase(11))
finish_room_removal(end_removing)


def entry():
    node = next(n for n in g.list_all_nodes() if isinstance(n, u.K2Node_FunctionEntry))
    return node, "then"


def append(source, field, item):
    return after(source, call("KismetArrayLibrary", "Array_Add", TargetArray=get(field), NewItem=item))


context = "/Game/DNDLocal/LowerFloor/IMC_TransitMap.IMC_TransitMap"
unused_action = "/Game/DNDLocal/LowerFloor/IA_TransitMap.IA_TransitMap"
input_api = "/Script/EnhancedInput.EnhancedInputSubsystemInterface"
context_api = "/Script/EnhancedInput.InputMappingContext"
widget_api = "/Script/UMG.Widget"
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "HideRoomMaps")
# Save each widget's original visibility, including hidden pages and map buttons.
def current_manager():
    options = [name for name in g.list_available_nodes([]) if "self" in str(name).lower()]
    menu = [name for name in options if str(name).lower().rsplit("|", 1)[-1] in
            ("getareferencetoself", "self-reference", "selfreference")]
    assert len(menu) == 1, options
    node = g.create_node_from_name(menu[0], u.Vector2D(0, 0), [])
    output = L.list_output_pins(node)
    assert len(output) == 1
    return node, str(output[0].get_pin_name())

receiver = current_manager()
source = entry()
map_folder = "/Game/DungeonCrawler/UI/Widgets/Game/Dungeon/MiniMap/"
for i, path in enumerate((map_folder + "WB_DungeonMapGroup", map_folder + "WB_DungeonMiniMap",
                          map_folder + "WB_DungeonFullMap",
                          "/Game/DungeonCrawler/UI/Widgets/Game/Common/Inventory/WB_InventoryButton_HUD_DungeonMap")):
    full_path = path + "." + path.rsplit("/", 1)[1] + "_C"
    soft = value("KismetSystemLibrary", "MakeSoftClassPath", PathString=full_path)
    cls = call("KismetSystemLibrary", "LoadClassAsset_Blocking", AssetClass=value(
        "KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=soft))
    source = after(after(source, cls), call("KismetSystemLibrary", "SetClassPropertyByName",
                   Object=receiver, PropertyName="RoomMapClass", Value=(cls, "ReturnValue")))
    known, missing = branch(source, value("KismetSystemLibrary", "IsValidClass", Class=get("RoomMapClass")))
    views = call("/Script/UMG.WidgetBlueprintLibrary", "GetAllWidgetsOfClass",
                 WidgetClass=get("RoomMapClass"), TopLevelOnly="false")
    loop = foreach(after(known, views), (views, "FoundWidgets"))
    view = loop, "Array Element"
    owned, _ = branch((loop, "LoopBody"), equal(value(widget_api, "GetOwningPlayer", self=view),
                                               get("OriginalController")))
    read = visibility_node if i == 0 else call(widget_api, "GetVisibility")
    wire(read, "self", view)
    added = append(append(owned, "RoomMapViews", view), "RoomMapPreviousVisibility", (read, "ReturnValue"))
    after(added, call(widget_api, "SetVisibility", self=view, InVisibility="Collapsed"))
    source = join((loop, "Completed"), missing)

# Shadow the local player's actual dungeon-map bindings while the room is active.
def local_input_subsystem():
    owner = pin(*get("OriginalController"), output=True)
    options = [str(n) for n in g.list_available_nodes([owner])
               if "enhancedinputlocalplayersubsystem" in str(n).lower().replace(" ", "")]
    matches = [n for n in options if "subsystem" in n.lower() and "cast" not in n.lower()]
    assert len(matches) == 1, options
    getter = g.create_node_from_name(matches[0], u.Vector2D(0, 0), [owner])
    assert getter, matches
    result = next(p for p in L.list_output_pins(getter) if str(p.get_pin_name()) != "then")
    return getter, str(result.get_pin_name())


subsystem = local_input_subsystem()
source, _ = branch(source, valid(subsystem))
source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("CourierKeys")))
interact_path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=
    "/Game/DungeonCrawler/Core/Input/Action/Character/IA_PrimaryInteract.IA_PrimaryInteract")
load_interact = call("KismetSystemLibrary", "LoadAsset_Blocking", Asset=value(
    "KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=interact_path))
source = after(after(source, load_interact), call("KismetSystemLibrary", "SetObjectPropertyByName",
               Object=receiver, PropertyName="CourierAction", Value=(load_interact, "ReturnValue")))
known, missing = branch(source, valid(get("CourierAction")))
bindings = call(input_api, "QueryKeysMappedToAction", self=subsystem, Action=get("CourierAction"))
if any(str(p.get_pin_name()) == "execute" for p in L.list_input_pins(bindings)):
    known = after(known, bindings)
source = join(store(known, "CourierKeys", (bindings, "ReturnValue")), missing)
path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=
             "/Game/DungeonCrawler/Core/Input/Action/Controller/IA_DungeonMap.IA_DungeonMap")
asset_node = call("KismetSystemLibrary", "LoadAsset_Blocking", Asset=value(
    "KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=path))
source = after(after(source, asset_node), call("KismetSystemLibrary", "SetObjectPropertyByName",
               Object=receiver, PropertyName="DungeonMapAction", Value=(asset_node, "ReturnValue")))
source = after(source, call(context_api, "UnmapAll", self=context))
source, no_action = branch(source, valid(get("DungeonMapAction")))
keys = call(input_api, "QueryKeysMappedToAction", self=subsystem, Action=get("DungeonMapAction"))
if any(str(p.get_pin_name()) == "execute" for p in L.list_input_pins(keys)):
    source = after(source, keys)
has_keys, fallback = branch(source, value("KismetMathLibrary", "Greater_IntInt", A=value(
    "KismetArrayLibrary", "Array_Length", TargetArray=(keys, "ReturnValue")), B="0"))
keys_loop = foreach(has_keys, (keys, "ReturnValue"))
after((keys_loop, "LoopBody"), call(context_api, "MapKey", self=context, Action=unused_action,
                                   ToKey=(keys_loop, "Array Element")))
fallback = after(join(no_action, fallback), call(context_api, "MapKey", self=context, Action=unused_action, ToKey="M"))
applied = after(join((keys_loop, "Completed"), fallback), call(input_api, "AddMappingContext",
      self=subsystem, MappingContext=context, Priority="1000000"))
store(applied, "RoomMapInputApplied", "true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreRoomMaps")
source, no_input = branch(entry(), get("RoomMapInputApplied"))
subsystem = local_input_subsystem()
source, gone = branch(source, valid(subsystem))
source = after(source, call(input_api, "RemoveMappingContext", self=subsystem, MappingContext=context))
source = store(join(source, gone), "RoomMapInputApplied", "false")
loop = foreach(join(source, no_input), get("RoomMapViews"))
view = loop, "Array Element"
alive, _ = branch((loop, "LoopBody"), valid(view))
old = call("KismetArrayLibrary", "Array_Get", TargetArray=get("RoomMapPreviousVisibility"),
           Index=(loop, "Array Index"))
after(alive, call(widget_api, "SetVisibility", self=view, InVisibility=(old, "Item")))
source = loop, "Completed"
for field in ("RoomMapViews", "RoomMapPreviousVisibility"):
    source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
def reset_ref(source, field):
    return after(source, g.add_set_member_variable_node(field))


def read_item(field, index):
    node = call("KismetArrayLibrary", "Array_Get", TargetArray=get(field), Index=index)
    return node, "Item"


def courier_call(source, name):
    return after(source, call(L.generated_class(bp).get_path_name(), name))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CourierInput")
source, _ = branch(entry(), valid(get("OriginalController")))
pressed_key = lambda key: value("PlayerController", "WasInputKeyJustPressed", self=get("OriginalController"), Key=key)
shown, closed = branch(source, valid(get("CourierPanel")))
walked = value("KismetMathLibrary", "Greater_DoubleDouble", A=value("Actor", "GetDistanceTo",
               self=get("Traveler"), OtherActor=get("CourierTarget")), B="300")
here, gone = branch(shown, valid(get("CourierTarget")))
far, here = branch(here, walked)
escape, here = branch(here, pressed_key("Escape"))
courier_call(join(gone, far, escape), "CloseCourierPanel")
umg = "/Script/UMG.WidgetBlueprintLibrary"
dragging = value(umg, "IsDragDropping")
changed, quiet = branch(here, value("KismetMathLibrary", "NotEqual_BoolBool", A=dragging, B=get("CourierDragging")))
changed = store(changed, "CourierDragging", dragging)
started, ended = branch(changed, dragging)
started = store(started, "CourierStatus", "native-drag-start")
ended = store(ended, "CourierStatus", "native-drag-end")
changed = store(store(join(started, ended), "ObservationsLeft", "4"), "NextObservation", "0")
here = join(quiet, changed)
source = join(here, closed)
bound, fallback = branch(source, value("KismetMathLibrary", "Greater_IntInt", A=value(
    "KismetArrayLibrary", "Array_Length", TargetArray=get("CourierKeys")), B="0"))
loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(loop, "Array", get("CourierKeys"))
after(bound, loop, "Exec")
pressed, _ = branch((loop, "LoopBody"), pressed_key((loop, "Array Element")))
fallback, _ = branch(fallback, pressed_key("F"))
for path, breaking, key in ((pressed, True, (loop, "Array Element")), (fallback, False, "F")):
    close, open_panel = branch(path, valid(get("CourierPanel")))
    queued = after(open_panel, call(L.generated_class(bp).get_path_name(), "QueueCourierOpen",
                                    PressedInteractionKey=key))
    done = join(courier_call(close, "CloseCourierPanel"), queued)
    if breaking:
        after(done, loop, "Break")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SelectRoomCourier")
params = entry()[0]
visitor, room, couriers = ((params, n) for n in ("Visitor", "RoomLevel", "Couriers"))
source = reset_ref(entry(), "CourierTarget")
source = store(source, "CourierStatus", "missing-room-level")
source, _ = branch(source, valid(room))
source, _ = branch(source, valid(visitor))
source = store(source, "CourierStatus", "no-courier-in-room")
candidates = foreach(source, couriers)
npc = candidates, "Array Element"
check, _ = branch((candidates, "LoopBody"), valid(npc))
check, _ = branch(check, equal(value("KismetSystemLibrary", "GetOuterObject", Object=npc), room))

locked, free = branch(check,valid(get("QueuedInteractionTarget")))
locked, _ = branch(locked,equal(npc,get("QueuedInteractionTarget")))
check = join(locked,free)
distance = value("Actor", "GetDistanceTo", self=visitor, OtherActor=npc)
near, far = branch(check, value("KismetMathLibrary", "LessEqual_DoubleDouble", A=distance, B="250"))
_, still_empty = branch(far, valid(get("CourierTarget")))
store(still_empty, "CourierStatus", "room-courier-out-of-range")
compare, first = branch(near, valid(get("CourierTarget")))
closer, _ = branch(compare, value("KismetMathLibrary", "Less_DoubleDouble", A=distance,
                  B=value("Actor", "GetDistanceTo", self=visitor, OtherActor=get("CourierTarget"))))
selected = store(join(closer, first), "CourierTarget", npc)
store(selected, "CourierStatus", "room-courier-selected")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenCourierPanel")
source, _ = branch(entry(), phase(2))
source, _ = branch(source, valid(get("Traveler")))
source = store(store(source, "ObservationsLeft", "6"), "NextObservation", "0")
source = store(source, "CourierStatus", "interaction")
source, _ = branch(source, value("KismetSystemLibrary", "IsValidClass", Class=get("ExpressNpcClass")))
npcs = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=get("ExpressNpcClass"))
source = after(source, npcs)
source = after(source, call(L.generated_class(bp).get_path_name(), "SelectRoomCourier",
    Visitor=get("Traveler"), RoomLevel=value("LevelStreaming", "GetLoadedLevel", self=get("Room")), Couriers=(npcs, "OutActors")))
source, _ = branch(source, valid(get("CourierTarget")))
source, _ = branch(source, value("KismetSystemLibrary", "IsValidClass", Class=get("ExpressWidgetClass")))
views = call("/Script/UMG.WidgetBlueprintLibrary", "GetAllWidgetsOfClass",
             WidgetClass=get("ExpressWidgetClass"), TopLevelOnly="false")
search = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(search, "Array", (views, "FoundWidgets"))
after(after(source, views), search, "Exec")
panel = search, "Array Element"
source, _ = branch((search, "LoopBody"), equal(value(widget_api, "GetOwningPlayer", self=panel), get("OriginalController")))
source = store(source, "CourierStatus", "owned-panel-found")
source = after(source, call(L.generated_class(bp).get_path_name(), "RevealCourierWidget", PanelToReveal=panel))
after(source, search, "Break")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RevealCourierWidget")
panel = entry()[0], "PanelToReveal"
source, _ = branch(entry(), valid(panel))

source = store(source, "CourierPanel", panel)
tint = g.add_get_member_variable_node("ColorAndOpacity", "/Script/UMG.UserWidget")
wire(tint, "self", panel)
source = store(source, "CourierTint", (tint, "ColorAndOpacity"))
source = after(source, call("/Script/UMG.UserWidget", "SetColorAndOpacity", self=panel,
                            InColorAndOpacity="(R=1,G=1,B=1,A=1)"))

source = store(source, "CourierPanelOpacity", value(widget_api, "GetRenderOpacity", self=panel))
source = after(source, call(widget_api, "SetRenderOpacity", self=panel, InOpacity="1"))
source = store(source, "CourierWalk", panel)
source = reset_ref(source, "CourierBag")
known, no_class = branch(source, value("KismetSystemLibrary", "IsValidClass", Class=get("CourierBagClass")))
bags = call(umg, "GetAllWidgetsOfClass", WidgetClass=get("CourierBagClass"), TopLevelOnly="false")
bag_loop = foreach(after(known, bags), (bags, "FoundWidgets"))
bag = bag_loop, "Array Element"
tree = value("KismetSystemLibrary", "GetOuterObject", Object=bag)
owned, _ = branch((bag_loop, "LoopBody"), equal(value("KismetSystemLibrary", "GetOuterObject", Object=tree), panel))
store(store(owned, "CourierBag", bag), "CourierWalk", bag)
source = join((bag_loop, "Completed"), no_class)
me = call("GameplayStatics", "GetActorOfClass", ActorClass=L.generated_class(bp).get_path_name())
source = after(source, me)
def set_view(s, field, obj):
    return after(s, call("KismetSystemLibrary", "SetObjectPropertyByName",
                         Object=(me, "ReturnValue"), PropertyName=field, Value=obj))

# Reveal the live embedded panel. A widget-tree root links to its enclosing
# UserWidget through the tree's outer. Switcher selection is independent of visibility.
walk = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoopWithBreak")
wire(walk, "FirstIndex", "0")
wire(walk, "LastIndex", "63")
after(source, walk, "Execute")
current = get("CourierWalk")
advance, _ = branch((walk, "LoopBody"), valid(current))
old = value(widget_api, "GetVisibility", self=current)
enabled, disabled = branch(advance, value(widget_api, "GetIsEnabled", self=current))
disabled = append(disabled, "CourierDisabledViews", current)
disabled = after(disabled, call(widget_api, "SetIsEnabled", self=current, bInIsEnabled="true"))
advance = join(enabled, disabled)
visible, adjust = branch(advance, value("KismetMathLibrary", "EqualEqual_ByteByte", A=old,
                                       B=str(u.SlateVisibility.VISIBLE.value)))
direct, parent_only = branch(adjust, value("KismetMathLibrary", "BooleanOR",
                           A=equal(current, panel), B=equal(current, get("CourierBag"))))
direct = append(append(direct, "CourierViews", current), "CourierVisibility", old)
direct = after(direct, call(widget_api, "SetVisibility", self=current, InVisibility="Visible"))
keep, adjust = branch(parent_only, value("KismetMathLibrary", "EqualEqual_ByteByte", A=old,
                                         B=str(u.SlateVisibility.SELF_HIT_TEST_INVISIBLE.value)))
adjust = append(append(adjust, "CourierViews", current), "CourierVisibility", old)
adjust = after(adjust, call(widget_api, "SetVisibility", self=current, InVisibility="SelfHitTestInvisible"))
parent = value(widget_api, "GetParent", self=current)
has_parent, at_root = branch(join(direct, keep, adjust, visible), valid(parent))
is_switcher = value("KismetMathLibrary", "ClassIsChildOf", TestClass=value("GameplayStatics", "GetObjectClass", Object=parent),
                    ParentClass="/Script/UMG.WidgetSwitcher")
switch, ordinary = branch(has_parent, is_switcher)
switch = set_view(switch, "CourierSwitcher", parent)
switch = append(append(switch, "CourierSwitchers", get("CourierSwitcher")), "CourierIndices",
                value("/Script/UMG.WidgetSwitcher", "GetActiveWidgetIndex", self=get("CourierSwitcher")))
switch = after(switch, call("/Script/UMG.WidgetSwitcher", "SetActiveWidget", self=get("CourierSwitcher"), Widget=current))
store(join(switch, ordinary), "CourierWalk", parent)
tree = value("KismetSystemLibrary", "GetOuterObject", Object=current)
owner = value("KismetSystemLibrary", "GetOuterObject", Object=tree)
at_root, stop = branch(at_root, valid(owner))
at_root, outside = branch(at_root, value("KismetMathLibrary", "ClassIsChildOf",
    TestClass=value("GameplayStatics", "GetObjectClass", Object=owner), ParentClass="/Script/UMG.UserWidget"))
set_view(at_root, "CourierWalk", owner)
after(join(stop, outside), walk, "Break")

resolved, no_bag = branch((walk, "Completed"), valid(get("CourierBag")))
resolved = store(resolved, "ReceiverLayoutAfter",
    value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.1"))
resolved = store(resolved, "ReceiverLayoutPending", "true")
opened = store(join(resolved,no_bag), "CourierStatus", "interactive-native-panel")

opened, _ = branch(opened, valid(get("OriginalController")))
cursor = g.add_get_member_variable_node("bShowMouseCursor", "/Script/Engine.PlayerController")
wire(cursor, "self", get("OriginalController"))
_, opened = branch(opened, (cursor, "bShowMouseCursor"))
opened = store(opened, "CourierOwnsCursor", "true")
opened = after(opened, call(umg, "SetInputMode_GameAndUIEx", PlayerController=get("OriginalController"),
                            bHideCursorDuringCapture="false", bFlushInput="false"))
cursor = g.add_set_member_variable_node("bShowMouseCursor", "/Script/Engine.PlayerController")
wire(cursor, "self", get("OriginalController"))
wire(cursor, "bShowMouseCursor", "true")
after(opened, cursor)

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CloseCourierPanel")
source = after(entry(), call(L.generated_class(bp).get_path_name(), "RestoreBoundCourierPanel"))
source = after(source, call(L.generated_class(bp).get_path_name(), "CloseNativeCourierPanel", LeaveRoom="true"))
source = store(reset_ref(source,"EarlyCourierHit"),"AwaitLateCourierHit","false")
source = store(reset_ref(source,"QueuedInteractionTarget"),"CourierOpenPending","false")
active, inactive = branch(source, valid(get("CourierPanel")))

active = after(active, call("/Script/UMG.UserWidget", "SetColorAndOpacity", self=get("CourierPanel"),
                            InColorAndOpacity=get("CourierTint")))
checking, idle = branch(active, get("CourierDragging"))

checking, lost_pc = branch(checking, valid(get("OriginalController")))
drag, completed = branch(checking, value(umg, "IsDragDropping"))
drag = after(drag, call(umg, "CancelDragDrop"))
active = after(join(drag, idle, lost_pc, completed), call(widget_api, "SetRenderOpacity", self=get("CourierPanel"), InOpacity=get("CourierPanelOpacity")))
source = after(join(active,inactive),call(L.generated_class(bp).get_path_name(),"ClearCourierBagFit"))
source = reset_ref(source, "ReceiverClock")
source = store(source, "CourierDragging", "false")
restore_cursor, other_input = branch(source, get("CourierOwnsCursor"))
restore_cursor, no_pc = branch(restore_cursor, valid(get("OriginalController")))
restore_cursor = after(restore_cursor, call(umg, "SetInputMode_GameOnly", PlayerController=get("OriginalController"), bFlushInput="false"))
cursor = g.add_set_member_variable_node("bShowMouseCursor", "/Script/Engine.PlayerController")
wire(cursor, "self", get("OriginalController"))
wire(cursor, "bShowMouseCursor", "false")
source = store(join(after(restore_cursor, cursor), no_pc, other_input), "CourierOwnsCursor", "false")
disabled = foreach(source, get("CourierDisabledViews"))
view = disabled, "Array Element"
live, _ = branch((disabled, "LoopBody"), valid(view))
after(live, call(widget_api, "SetIsEnabled", self=view, bInIsEnabled="false"))
source = after((disabled, "Completed"), call("KismetArrayLibrary", "Array_Clear", TargetArray=get("CourierDisabledViews")))
for views_field, values_field, owner_api, method, argument in (
        ("CourierSwitchers", "CourierIndices", "/Script/UMG.WidgetSwitcher", "SetActiveWidgetIndex", "Index"),
        ("CourierViews", "CourierVisibility", widget_api, "SetVisibility", "InVisibility")):
    restore = foreach(source, get(views_field))
    view = restore, "Array Element"
    live, _ = branch((restore, "LoopBody"), valid(view))
    after(live, call(owner_api, method, self=view, **{argument: read_item(values_field, (restore, "Array Index"))}))
    source = restore, "Completed"
    for field in (views_field, values_field):
        source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
for field in ("CourierBag", "CourierPanel", "CourierTarget", "CourierWalk", "CourierSwitcher"):
    source = reset_ref(source, field)

# Native drag recipients can create their item widgets with a player as the
# UObject outer. Count attached item rows through the actual UMG layout.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CountCourierItems")
args = entry()[0]
dest = args, "Receiver"
source = store(entry(), "CourierItemCount", "0")
source, _ = branch(source, valid(dest))
me = call("GameplayStatics", "GetActorOfClass", ActorClass=L.generated_class(bp).get_path_name())
rows = foreach(after(source, me), (args, "Rows"))
row = rows, "Array Element"
start, _ = branch((rows, "LoopBody"), valid(row))
walk = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoopWithBreak")
wire(walk, "FirstIndex", "0")
wire(walk, "LastIndex", "63")
after(store(start, "CourierProbeView", row), walk, "Execute")
current = get("CourierProbeView")
yes, next_link = branch((walk, "LoopBody"), equal(current, dest))
yes = store(yes, "CourierItemCount", value("KismetMathLibrary", "Add_IntInt", A=get("CourierItemCount"), B="1"))
parent = value(widget_api, "GetParent", self=current)
up, root = branch(next_link, valid(parent))
store(up, "CourierProbeView", parent)
outer = value("KismetSystemLibrary", "GetOuterObject", Object=current)
owner = value("KismetSystemLibrary", "GetOuterObject", Object=outer)
root, absent = branch(root, valid(owner))
widget_owner, done = branch(root, value("KismetMathLibrary", "ClassIsChildOf",
    TestClass=value("GameplayStatics", "GetObjectClass", Object=owner), ParentClass="/Script/UMG.UserWidget"))
set_view(widget_owner, "CourierProbeView", owner)
after(join(yes, absent, done), walk, "Break")
reset_ref((rows, "Completed"), "CourierProbeView")
# Runs in the room blueprint author's graph context.
layout_api = "/Script/UMG.WidgetLayoutLibrary"

def local_extent(widget):
    return value("/Script/UMG.SlateBlueprintLibrary","GetLocalSize",
                 Geometry=value(widget_api,"GetCachedGeometry",self=widget))

def dimensions(vector):
    return call("KismetMathLibrary","BreakVector2D",InVec=vector)

def has_area(vector):
    xy = dimensions(vector)
    positive = [value("KismetMathLibrary","Greater_DoubleDouble",A=(xy,axis),B="0") for axis in ("X","Y")]
    return value("KismetMathLibrary","BooleanAND",A=positive[0],B=positive[1])

def receiver_slots():
    args = entry()[0]
    bag = args,"Receiver"
    row = value(layout_api,"SlotAsVerticalBoxSlot",Widget=bag)
    column = value(widget_api,"GetParent",self=bag)
    column_slot = value(layout_api,"SlotAsOverlaySlot",Widget=column)
    overlay = value(widget_api,"GetParent",self=column)
    return bag, (args,"Manager"), row, column, column_slot, overlay


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FitCourierBag")
bag, manager, row, column, column_slot, overlay = receiver_slots()
present, missing = branch(entry(),valid(bag))
present, no_row = branch(present,valid(row))
present, no_column = branch(present,valid(column_slot))
store(join(missing,no_row,no_column),"ReceiverLayoutPending","false")
after(present,call(L.generated_class(bp).get_path_name(),"FitCourierBagForAllocation",Receiver=bag,Manager=manager,
                   OverlayAllocation=local_extent(overlay),ReceiverAllocation=local_extent(bag)))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"FitCourierBagForAllocation")
bag, manager, row, column, column_slot, overlay = receiver_slots()
args = entry()[0]
# A prepass supplies desired size but does not allocate geometry. The overlay
# must have been painted before a zero-sized receiver can be diagnosed.
arranged, _ = branch(entry(),has_area((args,"OverlayAllocation")))
arranged = store(arranged,"ReceiverLayoutPending","false")
_, needs_fit = branch(arranged,has_area((args,"ReceiverAllocation")))
_, start = branch(needs_fit,valid(get("ReceiverRow")))
start, _ = branch(start,valid(manager))
spacer = call("GameplayStatics","SpawnObject",ObjectClass="/Script/UMG.Spacer",Outer=bag)
start = after(after(start,spacer),call("KismetSystemLibrary","SetObjectPropertyByName",Object=manager,
                                      PropertyName="ReceiverSpacer",Value=(spacer,"ReturnValue")))
start, _ = branch(start,valid(get("ReceiverSpacer")))
start = store(start,"ReceiverRow",row)
start = store(start,"ReceiverColumn",column_slot)

def read_slot(api,slot,field):
    member = g.add_get_member_variable_node(field,api)
    wire(member,"self",slot)
    return member,field

start = store(start,"ReceiverRowSize",read_slot(row_api,row,"Size"))
start = after(start,call(row_api,"SetSize",self=row,InSize="(Value=1.0,SizeRule=Fill)"))
for slot_name,api,slot in (("Row",row_api,row),("Column",overlay_api,column_slot)):
    for axis,fill in (("Horizontal","HAlign_Fill"),("Vertical","VAlign_Fill")):
        field = axis+"Alignment"
        start = store(start,"Receiver"+slot_name+axis,read_slot(api,slot,field))
        start = after(start,call(api,"Set"+field,self=slot,**{"In"+field:fill}))

# The overlay contributes a minimum size without consuming a row or receiving
# pointer input. The bag stays in its original slot with its existing handlers.
available = dimensions((args,"OverlayAllocation"))
desired = dimensions(value(widget_api,"GetDesiredSize",self=column))
width = value("KismetMathLibrary","FMax",A=(available,"X"),B=(desired,"X"))
height = value("KismetMathLibrary","Add_DoubleDouble",A=(desired,"Y"),
               B=value("KismetMathLibrary","Multiply_DoubleDouble",A=width,B="0.5"))
start = after(start,call("/Script/UMG.Spacer","SetSize",self=get("ReceiverSpacer"),
                         InSize=value("KismetMathLibrary","MakeVector2D",X=width,Y=height)))
start = after(start,call(widget_api,"SetVisibility",self=get("ReceiverSpacer"),InVisibility="HitTestInvisible"))
start = after(start,call("/Script/UMG.PanelWidget","AddChild",self=overlay,Content=get("ReceiverSpacer")))
after(start,call(widget_api,"ForceLayoutPrepass",self=overlay))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ClearCourierBagFit")
source = store(entry(),"ReceiverLayoutPending","false")
present, absent = branch(source,valid(get("ReceiverSpacer")))
present = after(present,call(widget_api,"RemoveFromParent",self=get("ReceiverSpacer")))
source = reset_ref(join(present,absent),"ReceiverSpacer")
for slot_name,api in (("Row",row_api),("Column",overlay_api)):
    slot = get("Receiver"+slot_name)
    present, absent = branch(source,valid(slot))
    if slot_name=="Row":
        present = after(present,call(api,"SetSize",self=slot,InSize=get("ReceiverRowSize")))
    for axis in ("Horizontal","Vertical"):
        field = axis+"Alignment"
        present = after(present,call(api,"Set"+field,self=slot,**{"In"+field:get("Receiver"+slot_name+axis)}))
    source = reset_ref(join(present,absent),"Receiver"+slot_name)

cargo_manager = L.generated_class(bp).get_path_name()


def cargo_loop(source, items):
    loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    after(source, loop, "Exec")
    wire(loop, "Array", items)
    return (loop, "LoopBody"), (loop, "Array Element"), (loop, "Completed")


def cargo_chest_cast(source, cargo, target_class=chest_class):
    candidate = pin(*cargo, output=True)
    cast_options = [str(action) for action in g.list_available_nodes([candidate])
                    if str(action).lower().endswith("|casttopawn")]
    assert len(cast_options) == 1, cast_options
    cast = g.create_node_from_name(cast_options[0], u.Vector2D(), [candidate])
    assert cast and g.retarget_node_class(cast, u.Pawn.static_class(), target_class)
    wire(cast, "Object", cargo)
    typed = [str(p.get_pin_name()) for p in L.list_output_pins(cast)
             if str(p.get_pin_name()).lower().startswith("as")]
    assert len(typed) == 1, typed
    return after(source, cast), (cast, typed[0])


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "InitializeCourierProps")
cargo = entry()[0], "CargoActor"
source, _ = branch(entry(), valid(cargo))
source, _ = branch(source, value("Actor", "HasAuthority", self=cargo))
source, chest_actor = cargo_chest_cast(source, cargo)
native_asset = "/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_WoodChestSmall.Id_Props_WoodChestSmall"
legacy_asset = native_asset.replace("/Generated/V2/Props/Props/", "/Generated/DT_Props/Props/")


def cargo_props_id(asset_path):
    path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=asset_path)
    asset = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=path)
    return value("KismetSystemLibrary", "GetPrimaryAssetIdFromSoftObjectReference", SoftObjectReference=asset)


def cargo_props_registered():
    return value("KismetSystemLibrary", "IsValidPrimaryAssetId", PrimaryAssetId=get("CourierPropsId"))


# The native spawner supplies the design ID before the actor starts. A raw
# SpawnActor call only assigns its class, leaving the PropData default empty.
source = store(source, "CourierPropsId", cargo_props_id(native_asset))
current, legacy = branch(source, cargo_props_registered())
legacy = store(legacy, "CourierPropsId", cargo_props_id(legacy_asset))
legacy, _ = branch(legacy, cargo_props_registered())
after(join(current, legacy), call(chest_class.get_path_name(), "SetPropsId",
                                  self=chest_actor, InPropsId=get("CourierPropsId")))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SuppressCourierCargoActor")
cargo = entry()[0], "CargoActor"
source, _ = branch(entry(), valid(cargo))
_, source = branch(source, equal(cargo, get("CourierTarget")))
source = after(source, call("Actor", "SetActorHiddenInGame", self=cargo, bNewHidden="true"))
source = after(source, call("Actor", "SetActorEnableCollision", self=cargo, bNewActorEnableCollision="false"))

scene = value("Actor", "K2_GetComponentsByClass", self=cargo, ComponentClass="/Script/Engine.SceneComponent")
body, component, source = cargo_loop(source, scene)
body = after(body, call("SceneComponent", "SetVisibility", self=component,
                        bNewVisibility="false", bPropagateToChildren="false"))
after(body, call("SceneComponent", "SetHiddenInGame", self=component,
                 NewHidden="true", bPropagateToChildren="false"))

primitives = value("Actor", "K2_GetComponentsByClass", self=cargo,
                   ComponentClass="/Script/Engine.PrimitiveComponent")
body, component, _ = cargo_loop(source, primitives)
body = after(body, call("PrimitiveComponent", "SetCollisionEnabled", self=component, NewType="NoCollision"))
body = after(body, call("PrimitiveComponent", "SetRenderInMainPass", self=component, bValue="false"))
body = after(body, call("PrimitiveComponent", "SetRenderInDepthPass", self=component, bValue="false"))
body = after(body, call("PrimitiveComponent", "SetRenderCustomDepth", self=component, bValue="false"))
after(body, call("PrimitiveComponent", "SetCastShadow", self=component, NewCastShadow="false"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SuppressCourierCargoPresentation")
cargo = entry()[0], "CargoActor"
source, _ = branch(entry(), valid(cargo))
_, source = branch(source, equal(cargo, get("CourierTarget")))
source = after(source, call(cargo_manager, "SuppressCourierCargoActor", CargoActor=cargo))
for function, array, options in (
    ("GetAllChildActors", "ChildActors", {"bIncludeDescendants": "true"}),
    ("GetAttachedActors", "OutActors", {"bRecursivelyIncludeAttachedActors": "true"}),
):
    children = call("Actor", function, self=cargo, **options)
    if any(str(p.get_pin_name()) == "execute" for p in L.list_input_pins(children)):
        source = after(source, children)
    body, child, source = cargo_loop(source, (children, array))
    after(body, call(cargo_manager, "SuppressCourierCargoActor", CargoActor=child))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "KeepCourierCargoHidden")
cargo = get("CourierStorageActor")
source, _ = branch(entry(), valid(cargo))
source, _ = branch(source, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                A=now(), B=get("NextCargoPresentationCheck")))
source = store(source, "NextCargoPresentationCheck",
               value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.1"))
# Construction and native loot callbacks can register or reshow components after opening.
after(source, call(cargo_manager, "SuppressCourierCargoPresentation", CargoActor=cargo))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenOrdinaryCourierLoot")
parameters = entry()[0]
target = parameters, "TargetActor"
hit = parameters, "HitResult"
source, _ = branch(entry(), valid(get("Traveler")))
source, _ = branch(source, valid(target))
source, _ = branch(source, value("Actor", "HasAuthority", self=target))
hit_fields = call("GameplayStatics", "BreakHitResult", Hit=hit)
source, _ = branch(source, equal(target, (hit_fields, "HitActor")))
source, _ = branch(source, value("KismetMathLibrary", "ClassIsChildOf",
    TestClass=value("GameplayStatics", "GetObjectClass", Object=target), ParentClass=proxy_class.get_path_name()))

crypt_open, source = branch(source, phase(14))
after(crypt_open, call(cargo_manager, "RegisterCryptTransitCourier", TargetActor=target))
source = after(source, call(cargo_manager, "RecordCourierJournal", Stage="room-open", OpenedCourier=target))
# The native NPC ability handles inventory and page binding. This listener
# records the successful interaction for the local room service.
source = store(source, "CourierTarget", target)
source = after(source, call(cargo_manager, "RequestNativeCourierPanel"))
source = store(store(source, "ObservationsLeft", "6"), "NextObservation", "0")
store(source, "CourierStatus", "courier-native-interaction-received")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReopenCourierStorage")
after(entry(), call(cargo_manager, "ShowCourierStorage", RefreshExisting="true"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ShowCourierStorage")
cargo = get("CourierStorageActor")
source, _ = branch(entry(), valid(cargo))
source, _ = branch(source, valid(get("CourierTarget")))
source, _ = branch(source, valid(get("Traveler")))
source, _ = branch(source, value("KismetMathLibrary", "Less_DoubleDouble", A=now(), B=get("Deadline")))
source, _ = branch(source, value("KismetMathLibrary", "LessEqual_DoubleDouble",
    A=value("Actor", "GetDistanceTo", self=get("Traveler"), OtherActor=get("CourierTarget")), B="250"))
# The stock props looting ability takes its target from the hit result.
# Reuse the user's confirmed courier hit only for selection and construct the
# separate container hit for the game-owned chest stored at that actor.
location = value("Actor", "K2_GetActorLocation", self=cargo)
mesh = value("Actor", "GetComponentByClass", self=cargo, ComponentClass="/Script/Engine.SkeletalMeshComponent")
chest_hit = value("GameplayStatics", "MakeHitResult", bBlockingHit="true", HitActor=cargo,
    HitComponent=mesh, Location=location, ImpactPoint=location,
    TraceStart=get("CourierStorageTraceStart"), TraceEnd=location,
    Distance=value("Actor", "GetDistanceTo", self=get("Traveler"), OtherActor=cargo))
source, chest_actor = cargo_chest_cast(source, cargo)
refresh, fresh = branch(source, (entry()[0], "RefreshExisting"))
refresh = after(refresh, call(chest_class.get_path_name(), "FinishLooting", self=chest_actor))
source = after(join(refresh, fresh), call(chest_class.get_path_name(), "StartLooting", self=chest_actor,
                                          Interacter=get("Traveler"), HitResult=chest_hit))
source = after(source, call(cargo_manager, "SuppressCourierCargoPresentation", CargoActor=cargo))
source = after(source, call(cargo_manager, "ArmBoundCourierPanel"))
store(source, "CourierStatus", "courier-storage-open-invoked")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"StopCourierListener")
live,absent=branch(entry(),valid(get("CourierListener")))
ended=after(live,call("/Script/GameplayAbilities.AbilityAsync","EndAction",self=get("CourierListener")))
cleared=reset_ref(join(ended,absent),"CourierListener")
cleared=reset_ref(cleared,"ListeningTraveler")
cleared=reset_ref(cleared,"EarlyCourierHit")
cleared=reset_ref(cleared,"QueuedInteractionTarget")
cleared=store(cleared,"AwaitLateCourierHit","false")
cleared=store(cleared,"CourierQuietUntil","0")
cleared=store(cleared,"IgnoreCourierEvents","false")
store(cleared,"CourierOpenPending","false")
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ShowRoomTime")
caption = entry()[0],"Caption"
hud, no_hud = branch(entry(),valid(get("Clock")))
native, _ = branch(join(label(hud,caption),no_hud),valid(get("ReceiverClock")))
after(native,call("/Script/UMG.TextBlock","SetText",self=get("ReceiverClock"),InText=caption))
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ReadInteractionEventTarget")
event_pin = pin(entry()[0],"EventData",output=True)
options = [str(n) for n in g.list_available_nodes([event_pin])
           if "breakgameplayeventdata" in str(n).lower().replace(" ","")]
assert len(options)==1, options
event_fields = g.create_node_from_name(options[0],u.Vector2D(0,0),[event_pin])
assert event_fields
observed=(event_fields,"Target")
observed_valid,no_actor=branch(entry(),valid(observed))
self_target,explicit_target=branch(observed_valid,equal(observed,get("Traveler")))
after(explicit_target,call(L.generated_class(bp).get_path_name(),"RememberInteractionActor",EventActor=observed))
target_data=(event_fields,"TargetData")
gas_api="/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
count=value(gas_api,"GetDataCountFromTargetData",TargetData=target_data)
entries=g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop")
wire(entries,"FirstIndex","0")
wire(entries,"LastIndex",value("KismetMathLibrary","Subtract_IntInt",A=count,B="1"))
after(join(self_target,no_actor),entries)
event_actors=value(gas_api,"GetActorsFromTargetData",TargetData=target_data,Index=(entries,"Index"))
actors=foreach((entries,"LoopBody"),event_actors)
after((actors,"LoopBody"),call(L.generated_class(bp).get_path_name(),"RememberInteractionActor",EventActor=(actors,"Array Element")))
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RememberInteractionActor")
observed=entry()[0],"EventActor"
observed_valid,_=branch(entry(),valid(observed))
_,other=branch(observed_valid,equal(observed,get("Traveler")))
known,first=branch(other,valid(get("ObservedInteractionTarget")))
store(first,"ObservedInteractionTarget",observed)
_,different=branch(known,equal(get("ObservedInteractionTarget"),observed))
store(different,"NativeInteractionAmbiguous","true")
# The room may expose a local fallback panel. Let an original interaction
# finish before changing its input mode or selecting an inventory recipient.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"RefreshRoomInteraction")
read = reset_ref(entry(),"ObservedInteractionTarget")
for flag in ("NativeInteractionActive","NativeInteractionAmbiguous","NativeInteractionDefinitionOnly"):
    read = store(read,flag,"false")
ability_api = "/Script/GameplayAbilities.AbilitySystemBlueprintLibrary"
asc = value(ability_api,"GetAbilitySystemComponent",Actor=get("Traveler"))
read, _ = branch(read,valid(asc))
abilities = call("/Script/GameplayAbilities.AbilitySystemComponent","GetAllAbilities",self=asc)
each = foreach(after(read,abilities),(abilities,"OutAbilityHandles"))
spec = call(ability_api,"GetGameplayAbilityFromSpecHandle",AbilitySystem=asc,AbilitySpecHandle=(each,"Array Element"))
ability = spec,"ReturnValue"
known, _ = branch((each,"LoopBody"),valid(ability))
ability_class = value("GameplayStatics","GetObjectClass",Object=ability)
types = [value("KismetMathLibrary","ClassIsChildOf",TestClass=ability_class,ParentClass=get(field))
         for field in ("InteractionAbilityClass","NpcInteractionAbilityClass")]
matching, _ = branch(known,value("KismetMathLibrary","BooleanOR",A=types[0],B=types[1]))
instance, definition = branch(matching,(spec,"bIsInstance"))
store(definition,"NativeInteractionDefinitionOnly","true")
active, _ = branch(instance,value(ability_api,"IsGameplayAbilityActive",GameplayAbility=ability))
active = store(active,"NativeInteractionActive","true")
event_data = g.add_get_member_variable_node("CurrentEventData","/Script/GameplayAbilities.GameplayAbility")
wire(event_data,"self",ability)
after(active,call(L.generated_class(bp).get_path_name(),"ReadInteractionEventTarget",EventData=(event_data,"CurrentEventData")))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"QueueCourierOpen")
pressed_key_pin = entry()[0], "PressedInteractionKey"
cancel, start = branch(entry(),get("CourierOpenPending"))
cancel = store(cancel,"CourierStatus","interaction-cancelled")
cancel=store(cancel,"IgnoreCourierEvents","true")
cancel=store(cancel,"CourierQuietUntil",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="1"))
store(reset_ref(cancel,"QueuedInteractionTarget"),"CourierOpenPending","false")
start = reset_ref(start,"QueuedInteractionTarget")
start = store(start,"CourierPressedKey",pressed_key_pin)
start = store(start,"CourierHadNativeTarget","false")
start=store(start,"AwaitLateCourierHit","false")
start=store(start,"IgnoreCourierEvents",value("KismetMathLibrary","Less_DoubleDouble",A=now(),B=get("CourierQuietUntil")))
early,none=branch(start,valid(get("EarlyCourierHit")))
fresh,stale=branch(early,value("KismetMathLibrary","LessEqual_Int64Int64",
    A=value("KismetMathLibrary","Subtract_Int64Int64",A=value("KismetSystemLibrary","GetFrameCount"),B=get("EarlyCourierFrame")),B="1"))
fresh=store(fresh,"QueuedInteractionTarget",get("EarlyCourierHit"))
fresh=store(fresh,"CourierHadNativeTarget","true")
start=reset_ref(join(fresh,stale,none),"EarlyCourierHit")
start = store(start,"CourierPollAt","0")
start = store(start,"CourierEarliestOpen",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="0.5"))
start = store(start,"CourierStatus","await-native-interaction")
store(start,"CourierOpenPending","true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"AdvanceCourierOpen")
pending, _ = branch(entry(),get("CourierOpenPending"))
cancelled, pending = branch(pending,(entry()[0],"EscapePressed"))
cancelled = store(cancelled,"CourierStatus","interaction-cancelled")
cancelled=store(cancelled,"IgnoreCourierEvents","true")
cancelled=store(cancelled,"CourierQuietUntil",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="1"))
reset_ref(store(cancelled,"CourierOpenPending","false"),"QueuedInteractionTarget")
pending, _ = branch(pending,value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=now(),B=get("CourierPollAt")))
pending = store(pending,"CourierPollAt",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="0.1"))
pending = courier_call(pending,"RefreshRoomInteraction")
interaction_key_held = value("PlayerController","IsInputKeyDown",self=get("OriginalController"),
                             Key=get("CourierPressedKey"))
after(pending,call(L.generated_class(bp).get_path_name(),"ApplyObservedInteraction",
                   InteractionKeyHeld=interaction_key_held))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ApplyObservedInteraction")
pending, _ = branch(entry(),get("CourierOpenPending"))
lost_target = value("KismetMathLibrary","BooleanAND",A=get("CourierHadNativeTarget"),B=value(
    "KismetMathLibrary","Not_PreBool",A=valid(get("QueuedInteractionTarget"))))
lost, pending = branch(pending,lost_target)
conflict, pending = branch(pending,get("NativeInteractionAmbiguous"))
observed = get("ObservedInteractionTarget")
has_target, unknown = branch(pending,valid(observed))
is_courier, other_target = branch(has_target,value("KismetMathLibrary","ClassIsChildOf",
    TestClass=value("GameplayStatics","GetObjectClass",Object=observed),ParentClass=get("ExpressNpcClass")))
previous, first = branch(is_courier,valid(get("QueuedInteractionTarget")))
same, changed = branch(previous,equal(observed,get("QueuedInteractionTarget")))
cancel = store(join(lost,conflict,other_target,changed),"CourierOpenPending","false")
cancel = store(cancel,"CourierStatus","interaction-cancelled-or-target-changed")
cancel=store(cancel,"IgnoreCourierEvents","true")
cancel=store(cancel,"CourierQuietUntil",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="1"))
reset_ref(cancel,"QueuedInteractionTarget")
remember = store(first,"QueuedInteractionTarget",observed)
remember = store(remember,"CourierHadNativeTarget","true")
_, finished = branch(join(unknown,same,remember),get("NativeInteractionActive"))
# A definition-only observation cannot report an in-progress hold. Wait for
# the originating key to go up before the fallback can take keyboard focus.
_, released = branch(finished,(entry()[0],"InteractionKeyHeld"))
due, _ = branch(released,value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=now(),B=get("CourierEarliestOpen")))
due = store(due,"CourierOpenPending","false")
done = courier_call(due,"OpenCourierPanel")
done=store(done,"CourierLateUntil",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="1"))
done=store(done,"AwaitLateCourierHit",value("KismetMathLibrary","BooleanAND",A=valid(get("CourierPanel")),B=value("KismetMathLibrary","Not_PreBool",A=get("CourierHadNativeTarget"))))
reset_ref(done,"QueuedInteractionTarget")

# Evaluated in the final room author's Blueprint graph context.
panel_own_class = L.generated_class(bp).get_path_name()


def panel_outer(obj):
    return value("KismetSystemLibrary", "GetOuterObject", Object=obj)


def panel_find(base, relative):
    path = value("KismetStringLibrary", "Concat_StrStr", A=value(
        "KismetSystemLibrary", "GetPathName", Object=base), B=relative)
    soft = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=path)
    ref = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft)
    return value("KismetSystemLibrary", "Conv_SoftObjectReferenceToObject", SoftObject=ref)


def panel_show(source, target, visibility):
    return after(source, call(widget_api, "SetVisibility", self=target, InVisibility=visibility))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ArmBoundCourierPanel")
arm = after(entry(), call(panel_own_class, "RestoreBoundCourierPanel"))
arm = store(arm, "CourierPanelNextProbe", "0")
arm = store(arm, "CourierPanelStage", "waiting-for-loot-panel")
store(arm, "CourierPanelOpenUntil", get("Deadline"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RefreshBoundCourierPanel")
active, waiting = branch(entry(), valid(get("BoundCourierLootPanel")))
held, lost_controller = branch(active, valid(get("OriginalController")))
held, page_closed = branch(held, value(widget_api, "IsVisible", self=get("BoundCourierPage")))
held, loot_closed = branch(held, value(widget_api, "IsVisible", self=get("BoundCourierLootPanel")))
after(join(lost_controller, page_closed, loot_closed), call(panel_own_class, "RestoreBoundCourierPanel"))

waiting, _ = branch(waiting, value("KismetMathLibrary", "Greater_DoubleDouble", A=get("CourierPanelOpenUntil"), B=now()))
waiting, _ = branch(waiting, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("CourierPanelNextProbe")))
waiting, _ = branch(waiting, valid(get("OriginalController")))
waiting = store(waiting, "CourierPanelNextProbe", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.1"))
waiting, _ = branch(waiting, value("KismetSystemLibrary", "IsValidClass", Class=get("OrdinaryLootPanelClass")))
panels = call(umg, "GetAllWidgetsOfClass", WidgetClass=get("OrdinaryLootPanelClass"), TopLevelOnly="false")
panel_loop = foreach(after(waiting, panels), (panels, "FoundWidgets"))
loot_panel = panel_loop, "Array Element"
candidate, _ = branch((panel_loop, "LoopBody"), equal(
    value(widget_api, "GetOwningPlayer", self=loot_panel), get("OriginalController")))
candidate, _ = branch(candidate, value(widget_api, "IsVisible", self=loot_panel))
candidate, _ = branch(candidate, value("KismetMathLibrary", "Not_PreBool", A=valid(get("BoundCourierLootPanel"))))
after(candidate, call(panel_own_class, "ApplyBoundCourierPanel", StoragePanel=loot_panel))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ApplyBoundCourierPanel")
loot_panel = entry()[0], "StoragePanel"
receiver = get("BoundCourierReceiver")
apply = store(entry(), "CourierPanelStage", "found-loot-panel")
apply = reset_ref(apply, "BoundCourierReceiver")
apply, _ = branch(apply, value("KismetSystemLibrary", "IsValidClass", Class=get("CourierBagClass")))
bags = call(umg, "GetAllWidgetsOfClass", WidgetClass=get("CourierBagClass"), TopLevelOnly="false")
bag_loop = foreach(after(apply, bags), (bags, "FoundWidgets"))
found_bag = bag_loop, "Array Element"
found_receiver, _ = branch((bag_loop, "LoopBody"), equal(panel_outer(panel_outer(found_bag)), loot_panel))
store(found_receiver, "BoundCourierReceiver", found_bag)
apply, _ = branch((bag_loop, "Completed"), valid(receiver))
apply = store(apply, "CourierPanelStage", "found-loot-receiver")
apply = after(apply, call(panel_own_class, "CheckBoundCourierBox", Receiver=receiver))
apply, _ = branch(apply, get("CourierGridReady"))

# The native inventory page's drag resolver consults the stock loot panel.
# Retain its WB_RawStorage under the original scroll box and enable the Slate
# path to that grid. The game's drop handling then receives the actual target.
page = panel_outer(panel_outer(loot_panel))
manager = call("GameplayStatics", "GetActorOfClass", ActorClass=panel_own_class)
apply = after(after(apply, manager), call("KismetSystemLibrary", "SetObjectPropertyByName",
                  Object=(manager, "ReturnValue"), PropertyName="BoundCourierPage", Value=page))
apply, _ = branch(apply, valid(get("BoundCourierPage")))
apply = store(apply, "BoundCourierLootPanel", loot_panel)
apply = after(apply, call(panel_own_class, "EnableBoundCourierGridPath"))
apply = after(apply, call(widget_api, "ForceLayoutPrepass", self=get("BoundCourierPage")))
apply = store(apply, "CourierPanelOpenUntil", "0")
apply = store(apply, "CourierBag", receiver)
apply = store(apply, "CourierPanelStage", "native-grid-ready-for-drag")
apply = store(apply, "ObservationsLeft", "31")
store(apply, "CourierStatus", "courier-panel-with-live-storage-grid")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EnableBoundCourierGridPath")
receiver = get("BoundCourierReceiver")
enable = store(entry(), "BoundCourierHitWalk", receiver)
walk = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoopWithBreak")
wire(walk, "FirstIndex", "0")
wire(walk, "LastIndex", "15")
after(enable, walk, "Execute")
cur = get("BoundCourierHitWalk")
held, end = branch((walk, "LoopBody"), valid(cur))
after(end, walk, "Break")
enabled, disabled = branch(held, value(widget_api, "GetIsEnabled", self=cur))
disabled = append(disabled, "BoundCourierDisabledAncestors", cur)
disabled = after(disabled, call(widget_api, "SetIsEnabled", self=cur, bInIsEnabled="true"))
visibility = value(widget_api, "GetVisibility", self=cur)
receiver_root, parent = branch(join(enabled, disabled), equal(cur, receiver))
receiver_ok, receiver_blocked = branch(receiver_root, value("KismetMathLibrary", "EqualEqual_ByteByte",
                                                          A=visibility, B=str(u.SlateVisibility.VISIBLE.value)))
receiver_blocked = append(append(receiver_blocked, "BoundCourierHitAncestors", cur),
                          "BoundCourierHitVisibility", visibility)
receiver_blocked = panel_show(receiver_blocked, cur, "Visible")
parent_ok, parent_blocked = branch(parent, value("KismetMathLibrary", "BooleanOR",
    A=value("KismetMathLibrary", "EqualEqual_ByteByte", A=visibility, B=str(u.SlateVisibility.VISIBLE.value)),
    B=value("KismetMathLibrary", "EqualEqual_ByteByte", A=visibility, B=str(u.SlateVisibility.SELF_HIT_TEST_INVISIBLE.value))))
parent_blocked = append(append(parent_blocked, "BoundCourierHitAncestors", cur),
                        "BoundCourierHitVisibility", visibility)
parent_blocked = panel_show(parent_blocked, cur, "SelfHitTestInvisible")
store(join(receiver_ok, receiver_blocked, parent_ok, parent_blocked), "BoundCourierHitWalk",
      value(widget_api, "GetParent", self=cur))
reset_ref((walk, "Completed"), "BoundCourierHitWalk")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreBoundCourierPanel")
restore = store(entry(), "CourierPanelOpenUntil", "0")
restore, _ = branch(restore, valid(get("BoundCourierLootPanel")))
restore = store(restore, "CourierGridReady", "false")
local_ui, no_player = branch(restore, valid(value(widget_api, "GetOwningPlayer", self=get("BoundCourierLootPanel"))))
dragging, idle = branch(local_ui, value(umg, "IsDragDropping"))
restore = join(after(dragging, call(umg, "CancelDragDrop")), idle, no_player)
blocked = foreach(restore, get("BoundCourierHitAncestors"))
widget = blocked, "Array Element"
present, _ = branch((blocked, "LoopBody"), valid(widget))
panel_show(present, widget, read_item("BoundCourierHitVisibility", (blocked, "Array Index")))
disabled = foreach((blocked, "Completed"), get("BoundCourierDisabledAncestors"))
widget = disabled, "Array Element"
present, _ = branch((disabled, "LoopBody"), valid(widget))
after(present, call(widget_api, "SetIsEnabled", self=widget, bInIsEnabled="false"))
restore = disabled, "Completed"
for field in ("BoundCourierHitAncestors", "BoundCourierHitVisibility", "BoundCourierDisabledAncestors"):
    restore = after(restore, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
restore = reset_ref(restore, "CourierBag")
for field in ("Page", "LootPanel", "Receiver"):
    restore = reset_ref(restore, "BoundCourier" + field)

# Evaluated in the final room author's Blueprint graph context.
native_panel_owner = L.generated_class(bp).get_path_name()
activatable = "/Script/CommonUI.CommonActivatableWidget"


def native_page_active(page):
    return value(activatable, "IsActivated", self=page)


def native_panel_time():
    return value("GameplayStatics", "GetRealTimeSeconds")


def native_panel_cast(source, obj):
    candidate = pin(*obj, output=True)
    actions = [str(action) for action in g.list_available_nodes([candidate])
               if str(action).lower().endswith("|casttouserwidget")]
    assert len(actions) == 1, actions
    cast = g.create_node_from_name(actions[0], u.Vector2D(), [candidate])
    assert cast and g.retarget_node_class(cast, u.UserWidget.static_class(), u.load_class(None, activatable))
    wire(cast, "Object", obj)
    result = next(str(p.get_pin_name()) for p in L.list_output_pins(cast)
                  if str(p.get_pin_name()).startswith("As"))
    return after(source, cast), (cast, result)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RequestNativeCourierPanel")
# The stock interaction runs in the same frame as this listener. Give it the
# frame to bind its actor and inventory before inspecting the viewport widgets.
store(entry(), "NativeCourierOpenUntil", value("KismetMathLibrary", "Add_DoubleDouble",
                                               A=native_panel_time(), B="1.0"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RefreshNativeCourierPanel")
page = get("NativeCourierPage")
pane = get("NativeCourierPane")
active, pending = branch(entry(), get("NativeCourierSessionActive"))
active, lost_page = branch(active, valid(page))
active, lost_pane = branch(active, valid(pane))
active, closed = branch(active, native_page_active(page))
active, hidden_page = branch(active, value(widget_api, "IsVisible", self=page))
active, hidden_pane = branch(active, value(widget_api, "IsVisible", self=pane))
active, changed_player = branch(active, equal(value(widget_api, "GetOwningPlayer", self=page),
                                              get("OriginalController")))
active, missing_controller = branch(active, valid(get("OriginalController")))
active = store(active, "NativeCourierOpenUntil", "0")
after(active, call(native_panel_owner, "CaptureCourierJournalInventories"))
other_owner, no_owner = branch(changed_player, valid(value(widget_api, "GetOwningPlayer", self=page)))
other_owner = after(other_owner, call(native_panel_owner, "InvalidateCourierJournalInventories"))
changed_player = join(other_owner, no_owner)
closed = after(join(lost_page, lost_pane, closed, hidden_page, hidden_pane, changed_player, missing_controller),
               call(native_panel_owner, "CloseNativeCourierPanel", LeaveRoom="false"))
pending, _ = branch(join(pending, closed), value("KismetMathLibrary", "Greater_DoubleDouble",
                                                   A=get("NativeCourierOpenUntil"), B=native_panel_time()))
pending, _ = branch(pending, valid(get("OriginalController")))
after(pending, call(native_panel_owner, "FindNativeCourierPanel"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FindNativeCourierPanel")
source, _ = branch(entry(), value("KismetSystemLibrary", "IsValidClass", Class=get("ExpressWidgetClass")))
source, _ = branch(source, value("KismetSystemLibrary", "IsValidClass", Class=get("CourierBagClass")))
panes = call(umg, "GetAllWidgetsOfClass", WidgetClass=get("ExpressWidgetClass"), TopLevelOnly="false")
panes_loop = foreach(after(source, panes), (panes, "FoundWidgets"))
candidate_pane = panes_loop, "Array Element"
candidate, _ = branch((panes_loop, "LoopBody"), valid(candidate_pane))
_, candidate = branch(candidate, get("NativeCourierSessionActive"))
# The shipped inventory page owns the Expressman widget through its WidgetTree.
candidate_owner = panel_outer(panel_outer(candidate_pane))
candidate, _ = branch(candidate, valid(candidate_owner))
candidate_class = value("GameplayStatics", "GetObjectClass", Object=candidate_owner)
candidate, _ = branch(candidate, value("KismetStringLibrary", "EqualEqual_StrStr",
    A=value("KismetSystemLibrary", "GetClassDisplayName", Class=candidate_class),
    B="WB_IngameInventoryPage_C"))
candidate, candidate_page = native_panel_cast(candidate, candidate_owner)
candidate, _ = branch(candidate, equal(value(widget_api, "GetOwningPlayer", self=candidate_page),
                                       get("OriginalController")))
candidate, _ = branch(candidate, valid(value(widget_api, "GetParent", self=candidate_pane)))
bags = call(umg, "GetAllWidgetsOfClass", WidgetClass=get("CourierBagClass"), TopLevelOnly="false")
bags_loop = foreach(after(candidate, bags), (bags, "FoundWidgets"))
candidate_receiver = bags_loop, "Array Element"
candidate, _ = branch((bags_loop, "LoopBody"), valid(candidate_receiver))
_, candidate = branch(candidate, get("NativeCourierSessionActive"))
candidate, _ = branch(candidate, equal(panel_outer(panel_outer(candidate_receiver)), candidate_pane))
candidate, _ = branch(candidate, valid(value(widget_api, "GetParent", self=candidate_receiver)))

# Accept the inventory mounted by the stock interaction. A live first-room
# box, or a new box on a reopen, cannot serve as this room's destination.
terminal_probe, first_room_view = branch(candidate, phase(14))
owner = call("GameplayStatics", "GetActorOfClass", ActorClass=native_panel_owner)
terminal_probe = reset_ref(after(terminal_probe, owner), "CryptCourierProbeReceiver")
terminal_probe = after(terminal_probe, call("KismetSystemLibrary", "SetObjectPropertyByName",
    Object=(owner, "ReturnValue"), PropertyName="CryptCourierProbeReceiver", Value=candidate_receiver))
terminal_probe, _ = branch(terminal_probe, valid(get("CryptCourierProbeReceiver")))
terminal_box = g.add_get_member_variable_node("Inventory", raw_class.get_path_name())
wire(terminal_box, "self", get("CryptCourierProbeReceiver"))
terminal_inventory = terminal_box, "Inventory"
terminal_probe, waiting_inventory = branch(terminal_probe, valid(terminal_inventory))
reused_first, terminal_probe = branch(terminal_probe, equal(terminal_inventory, get("FirstCourierBox")))
reopening, initial = branch(terminal_probe, get("CourierJournalOpeningVerified"))
reopening, changed_inventory = branch(reopening, equal(terminal_inventory, get("CourierJournalStoredBox")))
reset_ref(join(waiting_inventory, reused_first, changed_inventory), "CryptCourierProbeReceiver")
candidate = join(first_room_view, reset_ref(join(initial, reopening), "CryptCourierProbeReceiver"))

# Stock inventory visibility and CommonUI activation can diverge after closing.
# A confirmed F interaction restores both on the existing page.
visible, hidden = branch(candidate, value(widget_api, "IsVisible", self=candidate_page))
shown = join(visible, panel_show(hidden, candidate_page, "SelfHitTestInvisible"))
opened, inactive = branch(shown, native_page_active(candidate_page))
source = join(opened, after(inactive, call(activatable, "ActivateWidget", self=candidate_page)))
source, _ = branch(source, native_page_active(candidate_page))
source, _ = branch(source, value(widget_api, "IsVisible", self=candidate_page))
source = panel_show(source, candidate_pane, "Visible")
source = after(source, call(widget_api, "ForceLayoutPrepass", self=candidate_page))
source, _ = branch(source, value(widget_api, "IsRendered", self=candidate_page))
source, _ = branch(source, value(widget_api, "IsRendered", self=candidate_pane))
source = store(source, "NativeCourierPage", candidate_page)
source = store(source, "NativeCourierPane", candidate_pane)
source = store(source, "NativeCourierReceiver", candidate_receiver)
source = after(source, call(L.generated_class(bp).get_path_name(), "BindCourierClock"))
source = store(source, "NativeCourierOpenUntil", "0")
source = store(source, "NativeCourierSessionActive", "true")
after(source, call(native_panel_owner, "CaptureCourierJournalInventories"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CloseNativeCourierPanel")
leaving, closed = branch(entry(), (entry()[0], "LeaveRoom"))
leaving = store(leaving, "NativeCourierOpenUntil", "0")
source = after(join(leaving, closed), call(native_panel_owner, "SuspendNativeCourierContext"))
page = get("NativeCourierPage")
pane = get("NativeCourierPane")
local, missing_page = branch(source, valid(page))
local, changed_player = branch(local, equal(value(widget_api, "GetOwningPlayer", self=page),
                                           get("OriginalController")))
local, missing_pane = branch(local, valid(pane))
hide_page, keep_page = branch(local, value("KismetMathLibrary", "BooleanAND",
    A=(entry()[0], "LeaveRoom"), B=get("NativeCourierSessionActive")))
hide_page, closed_pane = branch(hide_page, value(widget_api, "IsVisible", self=pane))
hide_page, hidden = branch(hide_page, value(widget_api, "IsVisible", self=page))
dragging, idle = branch(hide_page, value(umg, "IsDragDropping"))
hide_page = panel_show(join(after(dragging, call(umg, "CancelDragDrop")), idle), page, "Collapsed")
active_page, inactive = branch(join(hide_page, hidden), native_page_active(page))
deactivated = after(active_page, call(activatable, "DeactivateWidget", self=page))
pane_closed = panel_show(join(deactivated, inactive, keep_page, closed_pane), pane, "Collapsed")
source = join(pane_closed, missing_page, changed_player, missing_pane)
source = store(source, "NativeCourierSessionActive", "false")
source = reset_ref(source, "ReceiverClock")
source = reset_ref(source, "NativeCourierReceiver")
# Keep the confirmed widget identity across manual closes so room exit can
# clean up the courier pane even after the stock page has closed.
leaving, _ = branch(source, (entry()[0], "LeaveRoom"))
for field in ("NativeCourierPage", "NativeCourierPane"):
    leaving = reset_ref(leaving, field)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SuspendNativeCourierContext")
box = get("CourierJournalStoredBox")
backpack = get("CourierJournalStoredBackpack")
owner = get("CourierJournalStoredOuter")
suspend, _ = branch(entry(), get("NativeCourierSessionActive"))
for reference in (box, backpack, owner):
    suspend, _ = branch(suspend, valid(reference))
_, suspend = branch(suspend, equal(box, backpack))
for inventory in (box, backpack):
    suspend, _ = branch(suspend, equal(panel_outer(inventory), owner))
# The stock backpack discovers the Expressman destination by InventoryId.
# Keep the verified box registered, with its contents and inventory data, while closed.
after(suspend, call("KismetSystemLibrary", "SetBytePropertyByName", Object=box,
                    PropertyName="InventoryId", Value="0"))

# Evaluated in the final room author's Blueprint graph context.
loot_manager = L.generated_class(bp).get_path_name()
loot_json = "/Script/JsonBlueprintUtilities.JsonBlueprintFunctionLibrary"


def loot_object_path(obj):
    return value("KismetSystemLibrary", "GetPathName", Object=obj)


def loot_exported_path_matches(text, obj):
    path = loot_object_path(obj)
    start = value("KismetStringLibrary", "Concat_StrStr", A="'", B=path)
    suffix = value("KismetStringLibrary", "Concat_StrStr", A=start, B="'")
    return value("KismetMathLibrary", "BooleanOR",
        A=value("KismetStringLibrary", "EqualEqual_StrStr", A=text, B=path),
        B=value("KismetStringLibrary", "EndsWith", SourceString=text, InSuffix=suffix))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "PrepareCourierBox")
cargo = entry()[0], "CargoActor"
ensure, _ = branch(entry(), valid(cargo))
ensure, _ = branch(ensure, equal(cargo, get("CourierStorageActor")))
ensure, _ = branch(ensure, value("Actor", "HasAuthority", self=cargo))
ensure, _ = branch(ensure, value("KismetMathLibrary", "Not_PreBool", A=equal(cargo, get("CourierBoxOwner"))))
ensure = store(ensure, "CourierBoxOwner", cargo)
ensure = store(ensure, "CourierBoxCheck", "waiting-for-storage-view")
ensure = store(ensure, "CourierGridReady", "false")
ensure = store(ensure, "CourierLootTargetValid", "false")
reset_ref(reset_ref(ensure, "PreparedCourierBox"), "CourierRawStorage")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckBoundCourierBox")
receiver = entry()[0], "Receiver"
check = store(entry(), "CourierGridReady", "false")
check, _ = branch(check, valid(receiver))
me = call("GameplayStatics", "GetActorOfClass", ActorClass=loot_manager)
check = reset_ref(after(check, me), "CourierRawStorage")
check = after(check, call("KismetSystemLibrary", "SetObjectPropertyByName",
                          Object=(me, "ReturnValue"), PropertyName="CourierRawStorage", Value=receiver))
check, _ = branch(check, valid(get("CourierRawStorage")))
inventory_field = g.add_get_member_variable_node("Inventory", raw_class.get_path_name())
wire(inventory_field, "self", get("CourierRawStorage"))
box = inventory_field, "Inventory"
check, no_inventory = branch(check, valid(box))
store(no_inventory, "CourierBoxCheck", "storage-view-has-no-inventory")
check = after(check, call(loot_manager, "CheckCourierCargoTarget", Box=box))
check, _ = branch(check, get("CourierLootTargetValid"))
check = after(check, call(loot_manager, "ReadCourierLayout", Box=box))
check, unreadable = branch(check, get("CourierLayoutRead"))
store(unreadable, "CourierBoxCheck", "layout-unavailable")
extent_vector = value("KismetMathLibrary", "Conv_IntPointToVector2D", InIntPoint=get("CourierReadExtent"))
extent = call("KismetMathLibrary", "BreakVector2D", InVec=extent_vector)
columns, wrong_columns = branch(check, value("KismetMathLibrary", "EqualEqual_DoubleDouble", A=(extent, "X"), B="10"))
rows, wrong_rows = branch(columns, value("KismetMathLibrary", "BooleanAND",
    A=value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=(extent, "Y"), B="1"),
    B=value("KismetMathLibrary", "LessEqual_DoubleDouble", A=(extent, "Y"), B="5")))
store(join(wrong_columns, wrong_rows), "CourierBoxCheck", "unexpected-native-loot-layout")
check = rows
check = store(check, "PreparedCourierBox", box)
check = store(check, "CourierBoxCheck", "verified-native-cargo-clone")
store(check, "CourierGridReady", "true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCourierCargoTarget")
box = entry()[0], "Box"
owner = get("CourierBoxOwner")
check = store(entry(), "CourierLootTargetValid", "false")
check, _ = branch(check, valid(box))
check, _ = branch(check, valid(owner))
check, _ = branch(check, equal(owner, get("CourierStorageActor")))
check, _ = branch(check, value("Actor", "HasAuthority", self=owner))
# The stock props-looting ability routes input through this local controller.
# Its native transfer box is TargetChestClone. The dedicated chest does not
# directly own the clone passed to WB_RawStorage.
controller = get("OriginalController")
check, _ = branch(check, valid(controller))
component = get("CourierLootComponent")
check = store(check, "CourierLootComponent", panel_find(controller, ".LootV2"))
check, missing = branch(check, valid(component))
store(missing, "CourierBoxCheck", "native-loot-component-unavailable")
check = after(check, call(loot_manager, "ExportCourierObject", Object=component))
loot_state = call(loot_json, "GetField", JsonObject=get("CourierLayoutDocument"), FieldName="cargo")
check = store(after(check, loot_state), "CourierBoxDocument", (loot_state, "OutValue"))
check, unavailable = branch(check, (loot_state, "ReturnValue"))
store(unavailable, "CourierBoxCheck", "native-loot-state-unavailable")
target = call(loot_json, "GetField", JsonObject=get("CourierBoxDocument"), FieldName="targetActor")
check = store(after(check, target), "CourierLootReference", (target, "OutValue"))
check, missing = branch(check, (target, "ReturnValue"))
check, wrong = branch(check, loot_exported_path_matches(get("CourierLootReference"), owner))
store(join(missing, wrong), "CourierBoxCheck", "native-loot-target-is-not-cargo")

# The component initializes exactly one native clone. UE serializes objects
# in that component's Outer chain by value. Compare that nested property with
# the live receiver from the same component, or match an exported reference.
nested, reference = branch(check, equal(value("KismetSystemLibrary", "GetOuterObject", Object=box), component))
clone = call(loot_json, "GetField", JsonObject=get("CourierBoxDocument"), FieldName="targetChestClone")
nested = store(after(nested, clone), "CourierCloneDocument", (clone, "OutValue"))
nested, missing_clone = branch(nested, (clone, "ReturnValue"))
expected = call(loot_json, "ToString", JsonObject=get("CourierCloneDocument"))
nested, invalid_expected = branch(after(nested, expected), (expected, "ReturnValue"))
nested = after(nested, call(loot_manager, "ExportCourierObject", Object=box))
live = call(loot_json, "GetField", JsonObject=get("CourierLayoutDocument"), FieldName="cargo")
nested = store(after(nested, live), "CourierCloneDocument", (live, "OutValue"))
nested, missing_live = branch(nested, (live, "ReturnValue"))
actual = call(loot_json, "ToString", JsonObject=get("CourierCloneDocument"))
nested, invalid_actual = branch(after(nested, actual), (actual, "ReturnValue"))
nested, wrong_clone = branch(nested, value("KismetStringLibrary", "EqualEqual_StrStr",
                A=(expected, "OutJsonString"), B=(actual, "OutJsonString")))

clone_ref = call(loot_json, "GetField", JsonObject=get("CourierBoxDocument"), FieldName="targetChestClone")
reference = store(after(reference, clone_ref), "CourierLootReference", (clone_ref, "OutValue"))
reference, missing_ref = branch(reference, (clone_ref, "ReturnValue"))
reference, wrong_ref = branch(reference, loot_exported_path_matches(get("CourierLootReference"), box))
store(join(missing_clone, invalid_expected, missing_live, invalid_actual, wrong_clone, missing_ref, wrong_ref),
      "CourierBoxCheck", "native-loot-clone-is-not-receiver")
store(join(nested, reference), "CourierLootTargetValid", "true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ExportCourierObject")
obj = entry()[0], "Object"
# A stock engine instance-data holder lets the JSON exporter read the actual
# UObject properties without writes to its inventory or native target state.
sequence = "/Script/LevelSequence.LevelSequenceActor"
start, _ = branch(entry(), valid(obj))
clear = call(loot_json, "FromString", JsonString="{}")
start = store(after(start, clear), "CourierLayoutDocument", (clear, "OutJsonObject"))
transform = value("KismetMathLibrary", "MakeTransform")
begin = call("GameplayStatics", "BeginDeferredActorSpawnFromClass", ActorClass=sequence,
             SpawnTransform=transform, CollisionHandlingOverride="AlwaysSpawn")
start, _ = branch(after(start, begin), valid((begin, "ReturnValue")))
finish = call("GameplayStatics", "FinishSpawningActor", Actor=(begin, "ReturnValue"), SpawnTransform=transform)
start = after(start, finish)
holder = finish, "ReturnValue"
start = after(start, call("KismetSystemLibrary", "SetObjectPropertyByName",
                          Object=holder, PropertyName="DefaultInstanceData", Value=obj))
inline = g.add_get_member_variable_node("DefaultInstanceData", sequence)
typed_holder = g.add_get_member_variable_node("CourierSequenceHolder")
me = call("GameplayStatics", "GetActorOfClass", ActorClass=loot_manager)
start = after(after(start, me), call("KismetSystemLibrary", "SetObjectPropertyByName",
              Object=(me, "ReturnValue"), PropertyName="CourierSequenceHolder", Value=holder))
wire(inline, "self", (typed_holder, "CourierSequenceHolder"))
start = after(start, call(loot_json, "SetField", JsonObject=get("CourierLayoutDocument"), FieldName="cargo",
                           Value=(inline, "DefaultInstanceData")))
start = after(start, call("Actor", "K2_DestroyActor", self=holder))
reset_ref(start, "CourierSequenceHolder")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReadCourierLayout")
box = entry()[0], "Box"
read = store(entry(), "CourierLayoutRead", "false")
read, _ = branch(read, valid(box))
read = after(read, call(loot_manager, "ExportCourierObject", Object=box))
for source_member, key, output_member in (
        ("CourierLayoutDocument", "cargo", "CourierBoxDocument"),
        ("CourierBoxDocument", "boxSize", "CourierReadExtent")):
    field = call(loot_json, "GetField", JsonObject=get(source_member), FieldName=key)
    read = store(after(read, field), output_member, (field, "OutValue"))
    read, _ = branch(read, (field, "ReturnValue"))
indexes = call(loot_json, "GetField", JsonObject=get("CourierBoxDocument"), FieldName="indexes")
read = store(after(read, indexes), "CourierReadIndexes", (indexes, "OutValue"))
store(read, "CourierLayoutRead", "true")

# Evaluated by the room's Blueprint author.
journal_manager = L.generated_class(bp).get_path_name()


def journal_path(obj):
    return value("KismetSystemLibrary", "GetPathName", Object=obj)


def journal_object_name(obj):
    return value("KismetSystemLibrary", "GetObjectName", Object=obj)


def journal_join_text(*parts):
    text = parts[0]
    for part in parts[1:]:
        text = value("KismetStringLibrary", "Concat_StrStr", A=text, B=part)
    return text


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ClearCourierJournalInventories")
clear_inventories = entry()
for field in ("CourierJournalStoredBox", "CourierJournalStoredBackpack", "CourierJournalTypedPlayerBag",
              "CourierJournalRawReceiver", "CourierJournalPlayerBag", "CourierJournalCargoBox",
              "CourierJournalCandidateBackpack", "CourierJournalStoredOuter"):
    clear_inventories = reset_ref(clear_inventories, field)
clear_inventories = store(clear_inventories, "CourierJournalLogPlayerBag", "None")
store(clear_inventories, "CourierJournalLogExport", "None")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ResetCourierJournal")
reset_journal = after(entry(), call(journal_manager, "ClearCourierJournalInventories"))
reset_journal = reset_ref(reset_ref(reset_journal, "CourierJournal"), "CourierJournalNativeActor")
reset_journal = store(reset_journal, "CourierJournalPairChanged", "false")
reset_journal = store(reset_journal, "CourierJournalOpeningVerified", "false")
reset_journal = store(reset_journal, "CourierJournalBindUntil", "0")
store(reset_journal, "CourierJournalLogRequested", "false")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "InvalidateCourierJournalInventories")
invalidated = store(entry(), "CourierJournalPairChanged", "true")
invalidated = store(invalidated, "CourierJournalOpeningVerified", "false")
store(invalidated, "CourierJournalBindUntil", "0")


def journal_original_player(flow):
    controller, pawn, state = (get(field) for field in ("OriginalController", "Traveler", "OriginalPlayerState"))
    player_state = g.add_get_member_variable_node("PlayerState", "/Script/Engine.Pawn")
    wire(player_state, "self", pawn)
    wrong_player = []
    for reference, current in (
        (controller, value("GameplayStatics", "GetPlayerController", PlayerIndex="0")),
        (pawn, value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")),
        (state, (player_state, "PlayerState")),
    ):
        flow, missing = branch(flow, valid(reference))
        flow, changed = branch(flow, equal(reference, current))
        wrong_player.extend((missing, changed))
    after(join(*wrong_player), call(journal_manager, "InvalidateCourierJournalInventories"))
    return flow


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ExportCourierJournalObject")
journal_object = entry()[0], "Inventory"
journal_export = store(entry(), "CourierJournalExport", "null")
journal_export, _ = branch(journal_export, valid(journal_object))
journal_sequence = "/Script/LevelSequence.LevelSequenceActor"
journal_transform = value("KismetMathLibrary", "MakeTransform")
journal_spawn = call("GameplayStatics", "BeginDeferredActorSpawnFromClass", ActorClass=journal_sequence,
                     SpawnTransform=journal_transform, CollisionHandlingOverride="AlwaysSpawn")
journal_export, _ = branch(after(journal_export, journal_spawn), valid((journal_spawn, "ReturnValue")))
journal_finish = call("GameplayStatics", "FinishSpawningActor", Actor=(journal_spawn, "ReturnValue"),
                      SpawnTransform=journal_transform)
journal_holder = journal_finish, "ReturnValue"
journal_export = after(journal_export, journal_finish)
journal_owner = call("GameplayStatics", "GetActorOfClass", ActorClass=L.generated_class(bp).get_path_name())
journal_export = after(after(journal_export, journal_owner), call("KismetSystemLibrary", "SetObjectPropertyByName",
                       Object=(journal_owner, "ReturnValue"), PropertyName="CourierJournalHolder", Value=journal_holder))
journal_export = after(journal_export, call("KismetSystemLibrary", "SetObjectPropertyByName",
                       Object=journal_holder, PropertyName="DefaultInstanceData", Value=journal_object))
journal_data = g.add_get_member_variable_node("DefaultInstanceData", journal_sequence)
wire(journal_data, "self", get("CourierJournalHolder"))
journal_json = "/Script/JsonBlueprintUtilities.JsonBlueprintFunctionLibrary"
journal_field = call(journal_json, "SetField", JsonObject=get("CourierJournalDocument"), FieldName="inventory",
                     Value=(journal_data, "DefaultInstanceData"))
journal_export = after(journal_export, journal_field)
journal_export = after(journal_export, call("Actor", "K2_DestroyActor", self=journal_holder))
journal_export = reset_ref(journal_export, "CourierJournalHolder")
journal_export, _ = branch(journal_export, (journal_field, "ReturnValue"))
journal_string = call(journal_json, "ToString", JsonObject=get("CourierJournalDocument"))
journal_export, _ = branch(after(journal_export, journal_string), (journal_string, "ReturnValue"))
store(journal_export, "CourierJournalExport", (journal_string, "OutJsonString"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FindCourierJournalPlayerBag")
player_bag_page = entry()[0], "Page"
player_bag_cargo = entry()[0], "Cargo"
player_bag_flow = reset_ref(entry(), "CourierJournalPlayerBag")
player_bag_flow = reset_ref(player_bag_flow, "CourierJournalCandidateBackpack")
player_bag_flow = store(player_bag_flow, "CourierJournalPlayerBagCount", "0")
player_bag_flow, _ = branch(player_bag_flow, valid(player_bag_page))
player_bag_flow, _ = branch(player_bag_flow,
    value("KismetSystemLibrary", "IsValidClass", Class=get("CharacterLootBagClass")))
journal_umg = "/Script/UMG.WidgetBlueprintLibrary"
journal_widget = "/Script/UMG.Widget"
journal_bags = call(journal_umg, "GetAllWidgetsOfClass", WidgetClass=get("CharacterLootBagClass"), TopLevelOnly="false")
journal_bag_loop = foreach(after(player_bag_flow, journal_bags), (journal_bags, "FoundWidgets"))
journal_player_bag = journal_bag_loop, "Array Element"
journal_bag_flow, _ = branch((journal_bag_loop, "LoopBody"), valid(journal_player_bag))
journal_page_path = journal_path(player_bag_page)
journal_bag_path = journal_path(journal_player_bag)
in_page = [value("KismetStringLibrary", "StartsWith", SourceString=journal_bag_path,
    InPrefix=journal_join_text(journal_page_path, separator)) for separator in (".", ":")]
journal_bag_flow, _ = branch(journal_bag_flow, value("KismetMathLibrary", "BooleanOR", A=in_page[0], B=in_page[1]))
journal_bag_flow, _ = branch(journal_bag_flow, equal(get("OriginalController"),
    value(journal_widget, "GetOwningPlayer", self=journal_player_bag)))
journal_bag_flow, _ = branch(journal_bag_flow, value(journal_widget, "IsVisible", self=journal_player_bag))
native_bag, legacy_bag = branch(journal_bag_flow, valid(player_bag_cargo))
native_bag = reset_ref(native_bag, "CourierJournalTypedPlayerBag")
remember_manager = call("GameplayStatics", "GetActorOfClass", ActorClass=journal_manager)
native_bag = after(after(native_bag, remember_manager), call("KismetSystemLibrary", "SetObjectPropertyByName",
    Object=(remember_manager, "ReturnValue"), PropertyName="CourierJournalTypedPlayerBag", Value=journal_player_bag))
native_bag, _ = branch(native_bag, valid(get("CourierJournalTypedPlayerBag")))
player_inventory_pin = g.add_get_member_variable_node("Inventory", receipt_view_classes["Player"].get_path_name())
wire(player_inventory_pin, "self", get("CourierJournalTypedPlayerBag"))
native_bag_object = player_inventory_pin, "Inventory"
native_bag, _ = branch(native_bag, valid(native_bag_object))
_, native_bag = branch(native_bag, equal(native_bag_object, player_bag_cargo))
native_bag_outer = value("KismetSystemLibrary", "GetOuterObject", Object=native_bag_object)
native_bag, _ = branch(native_bag, valid(native_bag_outer))
native_bag, _ = branch(native_bag, equal(native_bag_outer,
    value("KismetSystemLibrary", "GetOuterObject", Object=player_bag_cargo)))
known_bag = get("CourierJournalCandidateBackpack")
have_bag, first_bag = branch(native_bag, valid(known_bag))
_, extra_bag = branch(have_bag, equal(known_bag, native_bag_object))
first_bag = store(first_bag, "CourierJournalCandidateBackpack", native_bag_object)

journal_bag_tree = value("KismetSystemLibrary", "GetOuterObject", Object=journal_player_bag)
journal_bag_panel = value("KismetSystemLibrary", "GetOuterObject", Object=journal_bag_tree)
legacy_bag, _ = branch(legacy_bag, valid(journal_bag_panel))
for journal_widget_object, journal_widget_name in ((journal_bag_panel, "TargetCharacterWidget"),
                                                    (journal_player_bag, "BagWidget")):
    legacy_bag, _ = branch(legacy_bag, value("KismetStringLibrary", "EqualEqual_StrStr",
        A=value("KismetSystemLibrary", "GetObjectName", Object=journal_widget_object), B=journal_widget_name))
legacy_bag = store(legacy_bag, "CourierJournalPlayerBag", journal_player_bag)
store(join(legacy_bag, first_bag, extra_bag), "CourierJournalPlayerBagCount",
      value("KismetMathLibrary", "Add_IntInt", A=get("CourierJournalPlayerBagCount"), B="1"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RememberCourierJournalInventories")
remember_page, remember_box = (entry()[0], "Page"), (entry()[0], "Cargo")
remember, _ = branch(entry(), valid(remember_box))
_, remember = branch(remember, get("CourierJournalPairChanged"))
known_box, first_box = branch(remember, get("CourierJournalOpeningVerified"))
same_box, changed_box = branch(known_box, equal(remember_box, get("CourierJournalStoredBox")))
remember = join(first_box, same_box)
remember = after(remember, call(journal_manager, "FindCourierJournalPlayerBag", Page=remember_page, Cargo=remember_box))
count = get("CourierJournalPlayerBagCount")
ambiguous, remember = branch(remember, value("KismetMathLibrary", "Greater_IntInt", A=count, B="1"))
remember_backpack = get("CourierJournalCandidateBackpack")
remember, _ = branch(remember, valid(remember_backpack))
_, remember = branch(remember, equal(remember_box, remember_backpack))
remember_outer = value("KismetSystemLibrary", "GetOuterObject", Object=remember_box)
compare, first = branch(remember, get("CourierJournalOpeningVerified"))
same_pair, changed_pair = branch(compare, value("KismetMathLibrary", "BooleanAND",
    A=equal(get("CourierJournalStoredBackpack"), remember_backpack),
    B=equal(get("CourierJournalStoredOuter"), remember_outer)))
after(join(changed_box, ambiguous, changed_pair), call(journal_manager, "InvalidateCourierJournalInventories"))
first = store(first, "CourierJournalStoredBox", remember_box)
first = store(first, "CourierJournalStoredBackpack", remember_backpack)
first = store(first, "CourierJournalStoredOuter", remember_outer)
first = store(first, "CourierJournalOpeningVerified", "true")
first_room_box, crypt_room_box = branch(first, phase(2))
first = join(store(first_room_box, "FirstCourierBox", remember_box), crypt_room_box)
store(join(first, same_pair), "CourierJournalBindUntil", "0")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CaptureCourierJournalInventories")
capture, _ = branch(entry(), value("KismetMathLibrary", "Less_DoubleDouble",
    A=get("CourierRoomSeconds"), B=get("CourierJournalBindUntil")))
capture, invalid_actor = branch(capture, valid(get("CourierJournalNativeActor")))
after(invalid_actor, call(journal_manager, "InvalidateCourierJournalInventories"))
capture = journal_original_player(capture)
_, capture = branch(capture, value(journal_umg, "IsDragDropping"))
receiver = get("NativeCourierReceiver")
page = get("NativeCourierPage")
pane = get("NativeCourierPane")
for widget in (page, pane, receiver):
    capture, _ = branch(capture, valid(widget))
    capture, _ = branch(capture, value(journal_widget, "IsVisible", self=widget))
capture, _ = branch(capture, equal(value(journal_widget, "GetOwningPlayer", self=page),
                                     get("OriginalController")))
capture, _ = branch(capture, equal(panel_outer(panel_outer(receiver)), pane))
capture, _ = branch(capture, equal(panel_outer(panel_outer(pane)), page))

# Read the widget's Inventory reference after the native page has mounted.
capture_owner = call("GameplayStatics", "GetActorOfClass", ActorClass=journal_manager)
capture = reset_ref(after(capture, capture_owner), "CourierJournalRawReceiver")
capture = after(capture, call("KismetSystemLibrary", "SetObjectPropertyByName",
    Object=(capture_owner, "ReturnValue"), PropertyName="CourierJournalRawReceiver", Value=receiver))
capture, missing_receiver = branch(capture, valid(get("CourierJournalRawReceiver")))
cargo_pin = g.add_get_member_variable_node("Inventory", raw_class.get_path_name())
wire(cargo_pin, "self", get("CourierJournalRawReceiver"))
cargo_inventory = cargo_pin, "Inventory"
capture, missing_inventory = branch(capture, valid(cargo_inventory))
capture = after(capture, call(journal_manager, "RememberCourierJournalInventories",
    Page=page, Cargo=cargo_inventory))
capture = reset_ref(join(capture, missing_receiver, missing_inventory), "CourierJournalRawReceiver")
capture = reset_ref(capture, "CourierJournalTypedPlayerBag")
reset_ref(capture, "CourierJournalCandidateBackpack")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ExportCourierJournalProperties")
_, export_properties = branch(entry(), get("CourierJournalLogRequested"))
_, export_properties = branch(export_properties, get("CourierJournalPairChanged"))
export_properties, _ = branch(export_properties, get("CourierJournalOpeningVerified"))
export_box = get("CourierJournalStoredBox")
export_backpack = get("CourierJournalStoredBackpack")
export_controller = get("OriginalController")
export_properties = journal_original_player(export_properties)
export_properties, _ = branch(export_properties, value("Controller", "IsLocalController", self=export_controller))
export_outer = get("CourierJournalStoredOuter")
export_properties, _ = branch(export_properties, valid(export_outer))
export_filters = []
for inventory in (export_box, export_backpack):
    outer = value("KismetSystemLibrary", "GetOuterObject", Object=inventory)
    export_properties, _ = branch(export_properties, valid(inventory))
    export_properties, _ = branch(export_properties, equal(outer, export_outer))
    name, outer_path = journal_object_name(inventory), journal_path(outer)
    for argument in (name, outer_path):
        # ConsoleCommand treats a pipe as a command separator. Paths and names
        # are from live UObject references, and each filter must remain one token.
        for character in ("|", '"'):
            _, export_properties = branch(export_properties, value("KismetStringLibrary", "Contains",
                SearchIn=argument, Substring=character))
    export_filters.append(journal_join_text(' NAME="', name, '" OUTER="', outer_path, '"'))
export_properties = store(export_properties, "CourierJournalLogRequested", "true")
signature = journal_join_text(" cargo=", journal_path(export_box), " bag=", journal_path(export_backpack))
export_properties = after(export_properties, call("KismetSystemLibrary", "PrintString",
    InString=journal_join_text("DND_COURIER_UE_V1 BEGIN", signature), bPrintToScreen="false", bPrintToLog="true"))
for index, property_name in ((0, "InventoryId"), (0, "Values"), (0, "InventoryData"),
                             (1, "Values"), (1, "InventoryId")):
    command = journal_join_text("GETALL DCBoxInventory " + property_name, export_filters[index])
    export_properties = after(export_properties, call("KismetSystemLibrary", "ExecuteConsoleCommand",
        Command=command, SpecificPlayer=export_controller))
export_properties = after(export_properties, call("KismetSystemLibrary", "PrintString",
    InString=journal_join_text("DND_COURIER_UE_V1 END", signature), bPrintToScreen="false", bPrintToLog="true"))
export_properties = store(export_properties, "CourierJournalLogPlayerBag", journal_path(export_backpack))
store(export_properties, "CourierJournalLogExport", "ue-properties-v1")


def journal_array_json(strings, separator=","):
    joined = value("KismetStringLibrary", "JoinStringArray", SourceArray=strings, Separator=separator)
    opened = value("KismetStringLibrary", "Concat_StrStr", A="[", B=joined)
    return value("KismetStringLibrary", "Concat_StrStr", A=opened, B="]")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EncodeCourierJournalIntegers")
journal_integer_strings = get("CourierJournalIntegerStrings")
journal_integers = entry()[0], "Values"
journal_clear_strings = call("KismetArrayLibrary", "Array_Clear", TargetArray=journal_integer_strings)
journal_int_loop = foreach(after(entry(), journal_clear_strings), journal_integers)
after((journal_int_loop, "LoopBody"), call("KismetArrayLibrary", "Array_Add", TargetArray=journal_integer_strings,
    NewItem=value("KismetStringLibrary", "Conv_IntToString", InInt=(journal_int_loop, "Array Element"))))
store((journal_int_loop, "Completed"), "CourierJournalIntegerJson", journal_array_json(journal_integer_strings))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RecordCourierJournal")
journal_stage = entry()[0], "Stage"
journal_clock = get("CourierRoomSeconds")
# The stock controller can retain its loot box after closing the page. A
# periodic sample belongs to the open view. Room checkpoints run independently.
periodic, checkpoint = branch(entry(), value("KismetStringLibrary", "EqualEqual_StrStr",
                                             A=journal_stage, B="room-transfer"))
_, periodic = branch(periodic, valid(get("CourierJournalNativeActor")))
periodic, _ = branch(periodic, get("CourierGridReady"))
for field in ("BoundCourierPage", "BoundCourierLootPanel", "BoundCourierReceiver"):
    view = get(field)
    periodic, _ = branch(periodic, valid(view))
    periodic, _ = branch(periodic, value("/Script/UMG.Widget", "IsVisible", self=view))
journal_source, _ = branch(join(periodic, checkpoint), valid(get("CourierJournal")))
journal_source, _ = branch(journal_source, valid(get("Traveler")))
journal_source, _ = branch(journal_source, equal(get("Traveler"),
                              value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")))
journal_source, _ = branch(journal_source, equal(get("OriginalController"),
                              value("GameplayStatics", "GetPlayerController", PlayerIndex="0")))
journal_player_state = g.add_get_member_variable_node("PlayerState", "/Script/Engine.Pawn")
wire(journal_player_state, "self", get("Traveler"))
journal_source, _ = branch(journal_source, equal(get("OriginalPlayerState"),
                                                 (journal_player_state, "PlayerState")))
journal_fields = ("CargoIds", "CargoSlots", "CargoCounts", "CargoRows")
journal_layout_fields = ("CargoWidth", "CargoHeight")
for journal_field in ("Cargo", *journal_fields, *journal_layout_fields, "CargoInventoryId", "Player", "PlayerIds"):
    journal_source = store(journal_source, "CourierJournal" + journal_field, "null")
journal_source = reset_ref(reset_ref(journal_source, "CourierJournalCargoActor"), "CourierJournalCargoBox")
journal_opened_courier = entry()[0], "OpenedCourier"
journal_open, journal_source = branch(journal_source, value("KismetStringLibrary", "EqualEqual_StrStr",
                                                            A=journal_stage, B="room-open"))
journal_open, _ = branch(journal_open, valid(journal_opened_courier))
journal_open, _ = branch(journal_open, value("KismetMathLibrary", "Less_DoubleDouble",
                                             A=journal_clock, B=get("Deadline")))
journal_known_actor, journal_first_open = branch(journal_open, valid(get("CourierJournalNativeActor")))
journal_known_actor, changed_actor = branch(journal_known_actor,
    equal(journal_opened_courier, get("CourierJournalNativeActor")))
lost_actor, journal_first_open = branch(journal_first_open, get("CourierJournalOpeningVerified"))
after(join(changed_actor, lost_actor), call(journal_manager, "InvalidateCourierJournalInventories"))
journal_open = join(journal_known_actor, store(journal_first_open, "CourierJournalNativeActor", journal_opened_courier))
# Keep the verified pair until a new observation shows a conflict.
journal_conflicted, journal_recheck = branch(journal_open, get("CourierJournalPairChanged"))
journal_recheck = store(journal_recheck, "CourierJournalBindUntil",
    value("KismetMathLibrary", "Add_DoubleDouble", A=journal_clock, B="1.0"))
journal_open = join(journal_recheck, journal_conflicted)


def journal_json_ids(flow, receiver, field, include_cargo_details=False):
    flow = after(flow, call(journal_manager, "ReadCourierItemKeys", Receiver=receiver))
    if include_cargo_details:
        measured, unavailable = branch(flow, get("CourierCellsRead"))
        for source_field, journal_field in (("CourierItemSlots", "CourierJournalCargoSlots"),
                                            ("CourierItemCounts", "CourierJournalCargoCounts")):
            measured = after(measured, call(journal_manager, "EncodeCourierJournalIntegers", Values=get(source_field)))
            measured = store(measured, journal_field, get("CourierJournalIntegerJson"))
        measured = store(measured, "CourierJournalCargoRows", journal_array_json(get("CourierItemRows")))
        flow = join(measured, unavailable)
    success, unavailable = branch(flow, get("CourierItemKeysRead"))
    keys = get("CourierItemKeys")
    present, empty = branch(success, value("KismetMathLibrary", "Greater_IntInt",
                           A=value("KismetArrayLibrary", "Array_Length", TargetArray=keys), B="0"))
    joined = value("KismetStringLibrary", "JoinStringArray", SourceArray=keys, Separator='","')
    quoted = value("KismetStringLibrary", "Concat_StrStr", A='["', B=joined)
    quoted = value("KismetStringLibrary", "Concat_StrStr", A=quoted, B='"]')
    return join(store(present, field, quoted), store(empty, field, "[]"), unavailable)


journal_native, journal_legacy = branch(journal_source, valid(get("CourierJournalNativeActor")))
journal_native = store(journal_native, "CourierJournalCargoActor", get("CourierJournalNativeActor"))
journal_dump, journal_native = branch(journal_native, value("KismetStringLibrary", "EqualEqual_StrStr",
                                                          A=journal_stage, B="room-expired"))
# The log reader verifies both inventory IDs, the cargo layout and all
# property lines together. A missing pair leaves the cargo unresolved.
journal_dump = after(journal_dump, call(journal_manager, "ExportCourierJournalProperties"))
journal_dump, journal_no_dump = branch(journal_dump, get("CourierJournalLogRequested"))
journal_dump = store(journal_dump, "CourierJournalCargoBox", get("CourierJournalStoredBox"))
journal_dump = store(journal_dump, "CourierJournalCargoInventoryId", "40")
journal_dump = store(journal_dump, "CourierJournalCargoWidth", "6")
journal_dump = store(journal_dump, "CourierJournalCargoHeight", "5")
journal_native = join(journal_native, journal_dump, journal_no_dump)

journal_legacy = store(journal_legacy, "CourierJournalCargoActor", get("CourierStorageActor"))
journal_legacy = store(journal_legacy, "CourierJournalCargoBox", get("PreparedCourierBox"))
journal_cargo_actor = get("CourierJournalCargoActor")
journal_cargo_box = get("CourierJournalCargoBox")
journal_has_actor, journal_unopened = branch(journal_legacy, valid(journal_cargo_actor))
journal_unopened = store(journal_unopened, "CourierJournalCargo", "{}")
for journal_field in journal_fields:
    journal_unopened = store(journal_unopened, "CourierJournal" + journal_field, "[]")
journal_has_room, journal_no_room = branch(journal_has_actor, valid(get("Room")))
journal_room = value("LevelStreaming", "GetLoadedLevel", self=get("Room"))
journal_here, journal_other_room = branch(journal_has_room,
    equal(journal_room, value("KismetSystemLibrary", "GetOuterObject", Object=journal_cargo_actor)))
journal_right_owner, journal_wrong_owner = branch(journal_here, equal(journal_cargo_actor, get("CourierBoxOwner")))
journal_has_box, journal_unbound = branch(journal_right_owner, valid(journal_cargo_box))
journal_has_box = after(journal_has_box, call(journal_manager, "CheckCourierCargoTarget", Box=journal_cargo_box))
journal_has_box, journal_target_changed = branch(journal_has_box, get("CourierLootTargetValid"))
journal_extent = value("KismetMathLibrary", "Conv_IntPointToVector2D", InIntPoint=get("CourierReadExtent"))
journal_dimensions = call("KismetMathLibrary", "BreakVector2D", InVec=journal_extent)
for journal_field, axis in zip(journal_layout_fields, ("X", "Y")):
    journal_dimension = value("KismetMathLibrary", "FTrunc", A=(journal_dimensions, axis))
    journal_has_box = store(journal_has_box, "CourierJournal" + journal_field,
                            value("KismetStringLibrary", "Conv_IntToString", InInt=journal_dimension))

journal_has_box = after(journal_has_box, call(journal_manager, "ExportCourierJournalObject", Inventory=journal_cargo_box))
journal_has_box = store(journal_has_box, "CourierJournalCargo", get("CourierJournalExport"))
journal_has_view, journal_no_view = branch(journal_has_box, valid(get("BoundCourierReceiver")))
journal_has_view = journal_json_ids(journal_has_view, get("BoundCourierReceiver"), "CourierJournalCargoIds",
                                    include_cargo_details=True)
journal_source = join(journal_has_view, journal_no_view, journal_unopened, journal_wrong_owner,
                      journal_unbound, journal_target_changed, journal_no_room, journal_other_room)

journal_poll, journal_checkpoint = branch(journal_source, value("KismetStringLibrary", "EqualEqual_StrStr",
                                                                A=journal_stage, B="room-transfer"))
journal_cargo_state = get("CourierJournalCargo")
for journal_field in (*journal_fields, *journal_layout_fields):
    journal_cargo_state = value("KismetStringLibrary", "Concat_StrStr",
                                A=journal_cargo_state, B=get("CourierJournal" + journal_field))
journal_status_changed = value("KismetStringLibrary", "NotEqual_StrStr",
                               A=get("CourierJournalPreviousCargo"), B=journal_cargo_state)
journal_changed, _ = branch(journal_poll, journal_status_changed)
journal_source = join(journal_changed, journal_checkpoint)
journal_has_view, journal_no_view = branch(journal_source, valid(get("BoundCourierReceiver")))
journal_has_view = after(journal_has_view, call(journal_manager, "FindCourierJournalPlayerBag",
                                              Page=get("BoundCourierPage")))
journal_one_bag, journal_unknown_bag = branch(journal_has_view, value("KismetMathLibrary", "EqualEqual_IntInt",
                                              A=get("CourierJournalPlayerBagCount"), B="1"))
journal_one_bag = journal_json_ids(journal_one_bag, get("CourierJournalPlayerBag"), "CourierJournalPlayerIds")
journal_source = join(journal_one_bag, journal_unknown_bag)
journal_known_class, journal_unknown_class = branch(journal_source,
     value("KismetSystemLibrary", "IsValidClass", Class=get("NativeInventoryClass")))
journal_player_component = value("Actor", "GetComponentByClass", self=get("Traveler"),
                                 ComponentClass=get("NativeInventoryClass"))
journal_known_class = after(journal_known_class, call(journal_manager, "ExportCourierJournalObject",
                                                      Inventory=journal_player_component))
journal_known_class = store(journal_known_class, "CourierJournalPlayer", get("CourierJournalExport"))
journal_source = join(journal_known_class, journal_unknown_class, journal_no_view)

journal_events = g.add_get_member_variable_node("Events", record_class.get_path_name())
wire(journal_events, "self", get("CourierJournal"))
journal_events = journal_events, "Events"
journal_source = store(join(journal_source, journal_open, journal_native), "CourierJournalPreviousLength",
                        value("KismetArrayLibrary", "Array_Length", TargetArray=journal_events))


def journal_append(flow, line):
    return after(flow, call("KismetArrayLibrary", "Array_Add", TargetArray=journal_events, NewItem=line))


journal_prefix = value("KismetStringLibrary", "Concat_StrStr", A=journal_stage, B=" ")
journal_source = journal_append(journal_source, value("KismetStringLibrary", "BuildString_Double", AppendTo="@",
                                                       Prefix=journal_prefix, InDouble=journal_clock))
for journal_key, journal_value in (
    ("Pawn", journal_path(get("Traveler"))),
    ("Controller", journal_path(get("OriginalController"))),
    ("PlayerState", journal_path(get("OriginalPlayerState"))),
    ("OpenedCourier", journal_path(journal_opened_courier)),
    ("CargoActor", journal_path(journal_cargo_actor)),
    ("CargoBox", journal_path(journal_cargo_box)),
    ("Cargo", get("CourierJournalCargo")),
    ("CargoInventoryId", get("CourierJournalCargoInventoryId")),
    ("CargoLogExport", get("CourierJournalLogExport")),
    *((journal_field, get("CourierJournal" + journal_field)) for journal_field in (*journal_fields, *journal_layout_fields)),
    ("Player", get("CourierJournalPlayer")),
    ("PlayerBag", get("CourierJournalLogPlayerBag")),
    ("PlayerIds", get("CourierJournalPlayerIds")),
):
    journal_source = journal_append(journal_source, value("KismetStringLibrary", "Concat_StrStr",
                                                           A=journal_key + "=", B=journal_value))
journal_save = call("GameplayStatics", "SaveGameToSlot", SaveGameObject=get("CourierJournal"),
                    SlotName="DNDCourierJournal3740", UserIndex="0")
journal_written, journal_failed = branch(after(journal_source, journal_save), (journal_save, "ReturnValue"))
after(journal_failed, call("KismetArrayLibrary", "Array_Resize", TargetArray=journal_events,
                           Size=get("CourierJournalPreviousLength")))
_, journal_written = branch(journal_written, value("KismetStringLibrary", "EqualEqual_StrStr",
                                                   A=journal_stage, B="room-open"))
journal_written = store(journal_written, "CourierJournalPreviousCargo", journal_cargo_state)
journal_expired, journal_not_expired = branch(journal_written, value("KismetStringLibrary", "EqualEqual_StrStr",
                                                                     A=journal_stage, B="room-expired"))
journal_expired = store(journal_expired, "CourierJournalExpired", "true")
journal_aborted, _ = branch(journal_not_expired, value("KismetStringLibrary", "EqualEqual_StrStr",
                                                       A=journal_stage, B="room-abort"))
after(join(journal_expired, journal_aborted), call(journal_manager, "ClearCourierJournalInventories"))

receipt_manager = L.generated_class(bp).get_path_name()
receipt_json = "/Script/JsonBlueprintUtilities.JsonBlueprintFunctionLibrary"

def remember_receipt_object(source, manager, field, obj):
    return after(source, call("KismetSystemLibrary", "SetObjectPropertyByName", Object=manager,
                              PropertyName=field, Value=obj))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReadCourierItemKeys")
receipt_view = entry()[0], "Receiver"
reading = store(store(entry(), "CourierItemKeysRead", "false"), "CourierCellsRead", "false")
for field in ("CourierItemKeys", "CourierItemSlots", "CourierItemCounts", "CourierItemRows", "CourierItemPaths"):
    reading = after(reading, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
reading, _ = branch(reading, valid(receipt_view))
manager_node = call("GameplayStatics", "GetActorOfClass", ActorClass=receipt_manager)
reading = after(reading, manager_node)
read_owner = manager_node, "ReturnValue"
for destination, view_class in receipt_view_classes.items():
    member = "CourierKeyView" + destination
    actual_class = value("GameplayStatics", "GetObjectClass", Object=receipt_view)
    matched, reading = branch(reading, value("KismetMathLibrary", "ClassIsChildOf",
                                    TestClass=actual_class, ParentClass=view_class.get_path_name()))
    matched = remember_receipt_object(matched, read_owner, member, receipt_view)
    matched, _ = branch(matched, valid(get(member)))
    scan = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop")
    after(matched, scan, "execute")
    wire(scan, "FirstIndex", "0")
    last_index = "49"
    row_width = "10"
    if destination == "Raw":
        extent = value("KismetMathLibrary", "Conv_IntPointToVector2D", InIntPoint=get("CourierReadExtent"))
        xy = call("KismetMathLibrary", "BreakVector2D", InVec=extent)
        row_width = value("KismetMathLibrary", "FTrunc", A=(xy,"X"))
        height = value("KismetMathLibrary", "FTrunc", A=(xy,"Y"))
        last_index = value("KismetMathLibrary", "Subtract_IntInt",
                A=value("KismetMathLibrary", "Multiply_IntInt", A=height, B=row_width), B="1")
    wire(scan, "LastIndex", last_index)
    cell = scan, "Index"
    point = value("KismetMathLibrary", "Convert1DTo2D", Index1D=cell, XSize=row_width)
    tile = call(view_class.get_path_name(), "GetItemWidgetAtGridPosition", self=get(member), GridPos=point)
    scan_cell = scan, "LoopBody"
    if any(str(p.get_pin_name()) == "execute" for p in L.list_input_pins(tile)):
        scan_cell = after(scan_cell, tile)
    after(scan_cell, call(receipt_manager, "AppendCourierCell", Tile=(tile, "ReturnValue"), Cell=cell))
    complete = store((scan, "Completed"), "CourierCellsRead", "true")
    complete, _ = branch(complete, value("KismetMathLibrary", "EqualEqual_IntInt",
              A=value("KismetArrayLibrary","Array_Length",TargetArray=get("CourierItemPaths")), B="0"))
    # Zero observed tiles supplies an empty set. An occupied tile without a
    # native item UID is explicitly unresolved and cannot authorize shipment.
    store(complete, "CourierItemKeysRead", "true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "AppendCourierCell")
tile, cell = (entry()[0], "Tile"), (entry()[0], "Cell")
accept, _ = branch(entry(), valid(tile))
tile_path = value("KismetSystemLibrary", "GetPathName", Object=tile)
_, accept = branch(accept, value("KismetArrayLibrary", "Array_Contains",
                                 TargetArray=get("CourierItemPaths"), ItemToFind=tile_path))
accept = append(accept, "CourierItemPaths", tile_path)
me = call("GameplayStatics", "GetActorOfClass", ActorClass=receipt_manager)
accept = remember_receipt_object(after(accept, me), (me, "ReturnValue"), "CourierReceiptTile", tile)
accept, _ = branch(accept, valid(get("CourierReceiptTile")))
count_node = g.add_get_member_variable_node("Count", receipt_tile_class.get_path_name())
wire(count_node, "self", get("CourierReceiptTile"))
tile_count = count_node, "Count"
accept = append(append(accept, "CourierItemSlots", cell), "CourierItemCounts", tile_count)
for field, data in (("slot", cell), ("count", tile_count), ("widget", tile_path)):
    accept = after(accept, call(receipt_json, "SetField", JsonObject=get("CourierTileJson"), FieldName=field, Value=data))
encoded = call(receipt_json, "ToString", JsonObject=get("CourierTileJson"))
append(after(accept, encoded), "CourierItemRows", (encoded, "OutJsonString"))

# Evaluated in the final room author's Blueprint graph context.
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "BindCourierClock")
receiver = get("NativeCourierReceiver")
bind_clock, _ = branch(reset_ref(entry(), "ReceiverClock"), valid(receiver))

# The pane's BagWidget and CountdownText share the live WidgetTree. Reuse the
# receiver selected by FindNativeCourierPanel, including on each new opening.
clock_object = panel_find(panel_outer(receiver), ".CountdownText")
clock_pin = pin(*clock_object, output=True)
clock_cast_action = [str(action) for action in g.list_available_nodes([clock_pin])
                     if str(action).lower().endswith("|casttotextblock")]
assert len(clock_cast_action) == 1, clock_cast_action
clock_cast = g.create_node_from_name(clock_cast_action[0], u.Vector2D(), [clock_pin])
assert clock_cast
wire(clock_cast, "Object", clock_object)
clock_target = next(str(p.get_pin_name()) for p in L.list_output_pins(clock_cast)
                    if str(p.get_pin_name()).lower().startswith("as"))
bind_clock = store(after(bind_clock, clock_cast), "ReceiverClock", (clock_cast, clock_target))
terminal_clock, bind_clock = branch(bind_clock, phase(14))
after(terminal_clock, call(widget_api, "SetVisibility", self=get("ReceiverClock"), InVisibility="Collapsed"))
after(bind_clock, call("/Script/UMG.TextBlock", "SetText", self=get("ReceiverClock"),
                      InText=room_time_caption(room_seconds_remaining())))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RequestTransitRoomRemoval")
request, _ = branch(entry(), phase(9))
ready, missing = branch(request, valid(get("Room")))
finish_room_removal(missing)
package = value("LevelStreaming","GetWorldAssetPackageFName",self=get("Room"))
ready = store(ready, "RoomUnloadPackage", package)
ready = store(ready, "Phase", "11")
ready = release(ready, "Room")
ready = record_room_removal(ready, "room-unload-requested")
after(ready, call("Actor","SetActorTickInterval",TickInterval="0.25"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SelectCryptExit")
inputs = entry()[0]
selecting = after(entry(),g.add_set_member_variable_node("EscapeGate"))
selecting = store(selecting,"GateOwnership","0")
selecting = store(selecting,"GateMoved","false")
choices = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(choices,"Array",(inputs,"Candidates"))
after(selecting,choices,"Exec")
candidate = choices,"Array Element"
qualifies, _ = branch((choices,"LoopBody"),valid(candidate))
class_name = value("KismetSystemLibrary","GetClassDisplayName",Class=value("GameplayStatics","GetObjectClass",Object=candidate))
qualifies, _ = branch(qualifies,value("KismetStringLibrary","EqualEqual_StrStr",A=class_name,B=(inputs,"PortalClassName")))
qualifies, _ = branch(qualifies,valid(value("Actor","K2_GetRootComponent",self=candidate)))
target_level = value("LevelStreaming", "GetLoadedLevel", self=get("CryptA"))
target, _ = branch(qualifies, equal(value("Actor", "GetLevel", self=candidate), target_level))
target, _ = branch(target, value("Actor", "GetActorEnableCollision", self=candidate))
target, _ = branch(target, valid(value("/Script/GameplayAbilities.AbilitySystemBlueprintLibrary",
                                    "GetAbilitySystemComponent", Actor=candidate)))
after(store(store(target, "EscapeGate", candidate), "GateOwnership", "3"), choices, "Break")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RecordCryptExit")
recording, _ = branch(entry(),valid(get("EscapeGate")))
record_exit_selection(recording)
# Inlined into the room author after the shared Blueprint graph helpers.
def floor1_state_is(number):
    return value("KismetMathLibrary", "EqualEqual_IntInt", A=get("Floor1State"), B=str(number))


def floor1_package_name(text):
    return value("KismetStringLibrary", "Conv_StringToName", InString=text)


def floor1_package_text(name):
    return value("KismetStringLibrary", "Conv_NameToString", InName=name)


def floor1_count(field):
    return value("KismetArrayLibrary", "Array_Length", TargetArray=get(field))


def floor1_registered(name):
    return value("GameplayStatics", "GetStreamingLevel", PackageName=name)


def floor1_world_package(stream):
    return value("LevelStreaming", "GetWorldAssetPackageFName", self=stream)


def floor1_record(source, field, text):
    events = g.add_get_member_variable_node("Events", record_class.get_path_name())
    wire(events, "self", get("Record"))
    text = value("KismetStringLibrary", "Concat_StrStr", A=field + "=", B=text)
    return after(source, call("KismetArrayLibrary", "Array_Add", TargetArray=(events, "Events"), NewItem=text))


def floor1_save(source):
    save = call("GameplayStatics", "SaveGameToSlot", SaveGameObject=get("Record"),
                SlotName="DNDCryptTransit3728", UserIndex="0")
    return branch(after(source, save), (save, "ReturnValue"))


def floor1_loop(source, array):
    loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    wire(loop, "Array", array)
    after(source, loop, "Exec")
    return loop, (loop, "LoopBody"), (loop, "Array Element")


def floor1_capture(source, packages):
    names = value("KismetStringLibrary", "ParseIntoArray", SourceString=packages, Delimiter="|")
    loop, body, text = floor1_loop(source, names)
    name = floor1_package_name(text)
    stream = floor1_registered(name)
    body, _ = branch(body, valid(stream))
    body, _ = branch(body, value("KismetMathLibrary", "EqualEqual_NameName", A=floor1_world_package(stream), B=name))
    body = append(body, "Floor1Streams", stream)
    append(body, "Floor1Packages", name)
    return loop, "Completed"


# Inlined after the shared first-floor helpers.

def floor1_discover_current_ruins(source):
    source = store(source, "Floor1Generation", "")
    source = store(source, "Floor1InvalidLayout", "false")
    for field in ("Floor1Packages", "Floor1Streams", "Floor1SeenLevels", "Floor1Cells"):
        source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
    scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
    loop, body, actor = floor1_loop(after(source, scan), (scan, "OutActors"))
    body, _ = branch(body, valid(actor))
    level = value("Actor", "GetLevel", self=actor)
    path = value("KismetSystemLibrary", "GetPathName", Object=level)
    _, new_level = branch(body, value("KismetArrayLibrary", "Array_Contains",
        TargetArray=get("Floor1SeenLevels"), ItemToFind=path))
    new_level = append(new_level, "Floor1SeenLevels", path)
    after(new_level, call(L.generated_class(bp).get_path_name(), "CaptureRuinsModule", ModuleActor=actor))
    return after((loop, "Completed"), call("KismetArrayLibrary", "Array_Clear", TargetArray=get("Floor1SeenLevels")))


def floor1_mark_ruins_cell(source, x, y):
    for coordinate in (x, y):
        inside = value("KismetMathLibrary", "InRange_IntInt", Value=coordinate, Min="0", Max="4",
            InclusiveMin="true", InclusiveMax="true")
        source, outside = branch(source, inside)
        store(outside, "Floor1InvalidLayout", "true")
    row = value("KismetMathLibrary", "Multiply_IntInt", A=y, B="5")
    cell = value("KismetMathLibrary", "Add_IntInt", A=x, B=row)
    occupied, empty = branch(source, value("KismetArrayLibrary", "Array_Contains",
        TargetArray=get("Floor1Cells"), ItemToFind=cell))
    store(occupied, "Floor1InvalidLayout", "true")
    return append(empty, "Floor1Cells", cell)


def floor1_add_ruins_tower_cell(source, x, y, rotation):
    # The only multi-cell module is Tower Bridge. Its extra cell rotates
    # north, east, south or west around the published anchor.
    for turn, (dx, dy) in enumerate(((0, 1), (1, 0), (0, -1), (-1, 0))):
        selected, source = branch(source, value("KismetMathLibrary", "EqualEqual_IntInt", A=rotation, B=str(turn)))
        floor1_mark_ruins_cell(selected,
            value("KismetMathLibrary", "Add_IntInt", A=x, B=str(dx)),
            value("KismetMathLibrary", "Add_IntInt", A=y, B=str(dy)))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CaptureRuinsModule")

def build_capture_ruins_module():
    actor = entry()[0], "ModuleActor"
    source, _ = branch(entry(), valid(actor))
    level = value("Actor", "GetLevel", self=actor)
    path = value("KismetSystemLibrary", "GetPathName", Object=level)
    source, _ = branch(source, value("KismetStringLibrary", "StartsWith", SourceString=path,
        InPrefix="/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/"))
    package = call("KismetStringLibrary", "Split", SourceString=path, InStr=".")
    source, _ = branch(source, (package, "ReturnValue"))
    name = floor1_package_name((package, "LeftS"))
    stream = floor1_registered(name)
    source, _ = branch(source, valid(stream))
    source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_NameName", A=floor1_world_package(stream), B=name))
    source, _ = branch(source, equal(value("LevelStreaming", "GetLoadedLevel", self=stream), level))

    # Only a loaded A layer can identify an actual module. Look up D and S by the
    # same full package directory, generation, module, anchor and rotation. The
    # World can hold these handles even when their levels have no visible actors.
    leaf = call("KismetStringLibrary", "Split", SourceString=(package, "LeftS"), InStr="/", SearchDir="FromEnd")
    source, _ = branch(source, (leaf, "ReturnValue"))
    placement = call("KismetStringLibrary", "Split", SourceString=(leaf, "RightS"), InStr="_A_", SearchDir="FromEnd")
    source, _ = branch(source, (placement, "ReturnValue"))
    module = call("KismetStringLibrary", "Split", SourceString=(leaf, "LeftS"), InStr="/", SearchDir="FromEnd")
    source, _ = branch(source, (module, "ReturnValue"))
    layout = call("KismetStringLibrary", "Split", SourceString=(placement, "LeftS"), InStr="DCLayout_")
    source, _ = branch(source, (layout, "ReturnValue"))
    source, _ = branch(source, value("KismetStringLibrary", "IsEmpty", InString=(layout, "LeftS")))
    generation = call("KismetStringLibrary", "Split", SourceString=(layout, "RightS"), InStr="_")
    source, _ = branch(source, (generation, "ReturnValue"))
    module_name = generation, "RightS"
    chapel = value("KismetStringLibrary", "EqualEqual_StrStr", A=module_name, B="Ruins_Chapel")
    directory = value("KismetMathLibrary", "SelectString", A="Ruins_Chaple", B=module_name, bPickA=chapel)
    source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=directory, B=(module, "RightS")))
    is_tower = value("KismetStringLibrary", "EqualEqual_StrStr", A=module_name, B="Ruins_TowerBridge_Destroyed")
    serial = value("KismetStringLibrary", "Conv_StringToInt", InString=(generation, "LeftS"))
    source, _ = branch(source, value("KismetMathLibrary", "Greater_IntInt", A=serial, B="0"))
    source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=(generation, "LeftS"),
        B=value("KismetStringLibrary", "Conv_IntToString", InInt=serial)))
    first, known = branch(source, value("KismetStringLibrary", "IsEmpty", InString=get("Floor1Generation")))
    first = store(first, "Floor1Generation", (generation, "LeftS"))
    same, mixed = branch(known, value("KismetStringLibrary", "EqualEqual_StrStr",
        A=(generation, "LeftS"), B=get("Floor1Generation")))
    store(mixed, "Floor1InvalidLayout", "true")
    source = join(first, same)

    prefix = value("KismetStringLibrary", "Concat_StrStr", A=(leaf, "LeftS"), B="/")
    prefix = value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=(placement, "LeftS"))
    module_streams = [(name, stream)]
    for layer in "DS":
        suffix = f"_{layer}_"
        if layer == "D":
            # This shipped map uses an HR suffix for the dynamic layer.
            suffix = value("KismetMathLibrary", "SelectString", A="_HR_D_", B=suffix, bPickA=is_tower)
        text = value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=suffix)
        text = value("KismetStringLibrary", "Concat_StrStr", A=text, B=(placement, "RightS"))
        layer_name = floor1_package_name(text)
        layer_stream = floor1_registered(layer_name)
        source, _ = branch(source, valid(layer_stream))
        source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_NameName",
            A=floor1_world_package(layer_stream), B=layer_name))
        module_streams.append((layer_name, layer_stream))
    coordinates = value("KismetStringLibrary", "ParseIntoArray", SourceString=(placement, "RightS"), Delimiter="_")
    source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_IntInt",
        A=value("KismetArrayLibrary", "Array_Length", TargetArray=coordinates), B="3"))
    numbers = []
    for index in range(3):
        text = call("KismetArrayLibrary", "Array_Get", TargetArray=coordinates, Index=str(index)), "Item"
        number = value("KismetStringLibrary", "Conv_StringToInt", InString=text)
        source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=text,
            B=value("KismetStringLibrary", "Conv_IntToString", InInt=number)))
        numbers.append(number)
    x, y, turn = numbers
    source, _ = branch(source, value("KismetMathLibrary", "InRange_IntInt", Value=turn, Min="0", Max="3",
        InclusiveMin="true", InclusiveMax="true"))
    for layer_name, layer_stream in module_streams:
        source = append(source, "Floor1Streams", layer_stream)
        source = append(source, "Floor1Packages", layer_name)
    covered = floor1_mark_ruins_cell(source, x, y)
    tower, _ = branch(covered, is_tower)
    floor1_add_ruins_tower_cell(tower, x, y, turn)

build_capture_ruins_module()


# Inlined after the accepted first-floor checkpoint and stream helpers.

force_gc_variable = "s.ForceGCAfterLevelStreamedOut"
incremental_gc_variable = "s.ContinuouslyIncrementalGCWhileLevelsPendingPurge"
end_play_variable = "s.LevelStreamingRouteActorEndPlayForRemoveFromWorldGranularity"
retirement_scope = " -setby=Temp -tag=DNDRuinsRetirement3742"


def read_gc(source, variable):
    node = call("KismetSystemLibrary", "GetConsoleVariableIntValue", VariableName=variable)
    return after(source, node), (node, "ReturnValue")


def floor1_record_setting(source, variable, field):
    source, actual = read_gc(source, variable)
    return floor1_record(source, field, value("KismetStringLibrary", "Conv_IntToString", InInt=actual))


def floor1_retirement_sample(source, phase):
    frames = value("KismetStringLibrary", "Conv_Int64ToString",
                   InInt=value("KismetSystemLibrary", "GetFrameCount"))
    seconds = value("KismetStringLibrary", "Conv_DoubleToString",
                    InDouble=value("GameplayStatics", "GetRealTimeSeconds"))
    source = floor1_record(source, "Floor1Retire" + phase + "Frame", frames)
    return floor1_record(source, "Floor1Retire" + phase + "RealSeconds", seconds)


def floor1_retirement_progress(source):
    frames = value("KismetStringLibrary", "Conv_Int64ToString",
                   InInt=value("KismetSystemLibrary", "GetFrameCount"))
    seconds = value("KismetStringLibrary", "Conv_DoubleToString",
                    InDouble=value("GameplayStatics", "GetRealTimeSeconds"))
    gone = value("KismetStringLibrary", "Conv_IntToString", InInt=get("Floor1ConfirmedGone"))
    sample = frames
    for part in (seconds, gone):
        sample = value("KismetStringLibrary", "Concat_StrStr", A=sample, B="|")
        sample = value("KismetStringLibrary", "Concat_StrStr", A=sample, B=part)
    return floor1_record(source, "Floor1RetireProgress", sample)


def gc_command(source, command):
    return after(source, call("KismetSystemLibrary", "ExecuteConsoleCommand", Command=command))


def remove_retirement_scope(source, variable):
    return gc_command(source, "unsetcvar " + variable + retirement_scope)


def compare_gc(a, b):
    return value("KismetMathLibrary", "EqualEqual_IntInt", A=a, B=b)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "BeginFloor1RetirementEndPlay")
_, start = branch(entry(), get("Floor1ScopedEndPlay"))
start, current = read_gc(start, end_play_variable)
start, _ = branch(start, compare_gc(current, "0"))
# UE checks its removal budget after each batch. Zero routes the whole level's
# actor EndPlay before checking that budget.
start = gc_command(start, "setcvar " + end_play_variable + " 8" + retirement_scope)
start, current = read_gc(start, end_play_variable)
applied, rejected = branch(start, compare_gc(current, "8"))
store(applied, "Floor1ScopedEndPlay", "true")
remove_retirement_scope(rejected, end_play_variable)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreFloor1RetirementEndPlay")
restore, _ = branch(entry(), get("Floor1ScopedEndPlay"))
store(remove_retirement_scope(restore, end_play_variable), "Floor1ScopedEndPlay", "false")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "BeginFloor1RetirementGC")
start, _ = branch(entry(), compare_gc(get("Floor1OriginalForceGC"), "0"))
start, incremental = read_gc(start, incremental_gc_variable)
start, _ = branch(start, compare_gc(incremental, "1"))
start, before = read_gc(start, force_gc_variable)
_, start = branch(start, compare_gc(before, "0"))
start = store(start, "Floor1OriginalForceGC", before)
start = gc_command(start, "setcvar " + force_gc_variable + " 0" + retirement_scope)
start, during = read_gc(start, force_gc_variable)
_, rejected = branch(start, compare_gc(during, "0"))
store(remove_retirement_scope(rejected, force_gc_variable), "Floor1OriginalForceGC", "0")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreFloor1RetirementGC")
original = get("Floor1OriginalForceGC")
_, restore = branch(entry(), compare_gc(original, "0"))
restore = remove_retirement_scope(restore, force_gc_variable)
restore, actual = read_gc(restore, force_gc_variable)
restored, retry = branch(restore, compare_gc(actual, original))
# Removing our tag cannot roll back a different owner's higher-priority write.
# Retry the cleanup once, then release our state so streaming can continue.
store(join(restored, remove_retirement_scope(retry, force_gc_variable)), "Floor1OriginalForceGC", "0")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "AdvanceFirstFloor")
start, _ = branch(entry(), phase(2))
for field, live in (("Traveler", value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")),
                    ("OriginalController", value("GameplayStatics", "GetPlayerController", PlayerIndex="0"))):
    start, _ = branch(start, valid(get(field)))
    start, _ = branch(start, equal(get(field), live))
first_floor_state = g.add_get_member_variable_node("PlayerState", "/Script/Engine.Pawn")
wire(first_floor_state, "self", get("Traveler"))
start, _ = branch(start, valid(get("OriginalPlayerState")))
start, _ = branch(start, equal((first_floor_state, "PlayerState"), get("OriginalPlayerState")))
start, _ = branch(start, valid(get("Record")))
_, start = branch(start, floor1_state_is(4))
start, _ = branch(start, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=get("CourierRoomSeconds"), B=get("Floor1NextCheck")))
start = store(start, "Floor1NextCheck", value("KismetMathLibrary", "Add_DoubleDouble", A=get("CourierRoomSeconds"), B="0.25"))
capture, after_capture = branch(start, floor1_state_is(0))
room = get("Room")
capture, _ = branch(capture, valid(room))
room_level = value("LevelStreaming", "GetLoadedLevel", self=room)
capture, _ = branch(capture, valid(room_level))
room_base = value("Pawn", "GetMovementBaseActor", Pawn=get("Traveler"))
capture, _ = branch(capture, valid(room_base))
capture, _ = branch(capture, equal(value("Actor", "GetLevel", self=room_base), room_level))
courier_call(capture, "CaptureFirstFloor")
save_complete, _ = branch(after_capture, floor1_state_is(3))
loaded, _ = floor1_save(save_complete)
loaded = store(loaded, "Floor1State", "4")
fresh_timeout = value("KismetMathLibrary", "Add_DoubleDouble", A=get("CourierRoomSeconds"), B="45")
loaded = store(loaded, "LoadTimeout", value("KismetMathLibrary", "FMax", A=get("LoadTimeout"), B=fresh_timeout))
for layer in layers:
    stream = call("LevelStreamingDynamic", "LoadLevelInstance", LevelName=module + layer, Location=origin)
    loaded = store(after(loaded, stream), "Crypt" + layer, (stream, "ReturnValue"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CaptureFirstFloor")
save_checkpoint, capture = branch(entry(), get("Floor1CheckpointPrepared"))
capture = floor1_discover_current_ruins(capture)
invalid_layout, capture = branch(capture, get("Floor1InvalidLayout"))
capture, incomplete = branch(capture, value("KismetMathLibrary", "EqualEqual_IntInt",
    A=floor1_count("Floor1Cells"), B="25"))
store(join(invalid_layout, incomplete), "Floor1NextCheck",
      value("KismetMathLibrary", "Add_DoubleDouble", A=get("CourierRoomSeconds"), B="2"))
capture = floor1_capture(capture, '/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Cursed_Env|/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_A|/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_D|/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/Ruins_Bath_S')
loop, body, name = floor1_loop(capture, get("Floor1Packages"))
floor1_record(body, "Floor1Instance", floor1_package_text(name))
capture = floor1_record((loop, "Completed"), "Floor1Checkpoint",
                        value("KismetStringLibrary", "Conv_DoubleToString", InDouble=get("CourierRoomSeconds")))
capture = store(capture, "Floor1CheckpointPrepared", "true")
checkpoint_saved, _ = floor1_save(join(save_checkpoint, capture))
courier_call(checkpoint_saved, "RetireFirstFloor")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RetireFirstFloor")
retire = floor1_record_setting(entry(), force_gc_variable, "Floor1ForceGCBefore")
retire = floor1_record_setting(retire, end_play_variable, "Floor1EndPlayBatchBefore")
retire = after(retire, call(L.generated_class(bp).get_path_name(), "BeginFloor1RetirementGC"))
retire = after(retire, call(L.generated_class(bp).get_path_name(), "BeginFloor1RetirementEndPlay"))
retire = store(retire, "Floor1State", "1")
retire = floor1_record_setting(retire, force_gc_variable, "Floor1ForceGCDuring")
retire = floor1_record_setting(retire, end_play_variable, "Floor1EndPlayBatchDuring")
retire = floor1_retirement_sample(retire, "Start")
# Inlined after RetireFirstFloor opens its scoped engine settings.
retire = store(retire, "Floor1RetireIndex", "0")
retire = store(retire, "Floor1RetirePending", "false")
retire = after(retire, call("KismetSystemLibrary", "K2_SetTimer", FunctionName="CheckFirstFloor",
                            Time="0.05", bLooping="true", bMaxOncePerFrame="true"))
courier_call(retire, "CheckFirstFloor")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckFirstFloor")
active, _ = branch(entry(), value("KismetMathLibrary", "BooleanOR", A=floor1_state_is(1), B=floor1_state_is(2)))
retire_index = get("Floor1RetireIndex")
more = value("KismetMathLibrary", "Less_IntInt", A=retire_index, B=floor1_count("Floor1Packages"))
current, verify_removed = branch(active, more)
pending, request = branch(current, get("Floor1RetirePending"))

current_name = read_item("Floor1Packages", retire_index)
current_stream = read_item("Floor1Streams", retire_index)
_, absent = branch(pending, valid(floor1_registered(current_name)))
retained, removed = branch(absent, valid(current_stream))
_, unloaded = branch(retained, value("LevelStreaming", "IsLevelLoaded", self=current_stream))

advanced = store(join(removed, unloaded), "Floor1RetireIndex",
                 value("KismetMathLibrary", "Add_IntInt", A=retire_index, B="1"))
advanced = store(advanced, "Floor1RetirePending", "false")
next_request, _ = branch(advanced, more)

# Check the registered package and the original handle before touching streaming.
# A package which is already gone still has to pass the load-state check.
request = join(request, next_request)
registered = floor1_registered(current_name)
registered_path, already_absent = branch(request, valid(registered))
store(already_absent, "Floor1RetirePending", "true")
registered_path, _ = branch(registered_path, valid(current_stream))
registered_path, _ = branch(registered_path, equal(current_stream, registered))
registered_path = after(registered_path, call("LevelStreaming", "SetIsRequestingUnloadAndRemoval",
    self=current_stream, bInIsRequestingUnloadAndRemoval="true"))
registered_path = store(registered_path, "Floor1RetirePending", "true")
request_logged = floor1_record(registered_path, "Floor1UnloadRequested", floor1_package_text(current_name))
floor1_save(request_logged)

# The inherited all-gone poll observes two separate timer callbacks before release.

poll = store(verify_removed, "Floor1ConfirmedGone", "0")
loop, body, name = floor1_loop(poll, get("Floor1Packages"))
_, unregistered = branch(body, valid(floor1_registered(name)))
stream = read_item("Floor1Streams", (loop, "Array Index"))
handle, removed = branch(unregistered, valid(stream))
_, unloaded = branch(handle, value("LevelStreaming", "IsLevelLoaded", self=stream))
store(join(removed, unloaded), "Floor1ConfirmedGone",
      value("KismetMathLibrary", "Add_IntInt", A=get("Floor1ConfirmedGone"), B="1"))
progress = floor1_retirement_progress((loop, "Completed"))
all_gone, remaining = branch(progress, value("KismetMathLibrary", "EqualEqual_IntInt",
                             A=get("Floor1ConfirmedGone"), B=floor1_count("Floor1Packages")))
store(remaining, "Floor1State", "1")
stable, first_observation = branch(all_gone, floor1_state_is(2))
store(first_observation, "Floor1State", "2")
loop, body, name = floor1_loop(stable, get("Floor1Packages"))
floor1_record(body, "Floor1Removed", floor1_package_text(name))
stable = floor1_record((loop, "Completed"), "Floor1UnloadComplete",
                       value("KismetStringLibrary", "Conv_DoubleToString", InDouble=get("CourierRoomSeconds")))
stable = after(stable, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("Floor1Streams")))
stable = after(stable, call("KismetArrayLibrary", "Array_Clear", TargetArray=get("Floor1Packages")))
stable = floor1_retirement_sample(stable, "Done")
stable = after(stable, call(L.generated_class(bp).get_path_name(), "RestoreFloor1RetirementGC"))
stable = after(stable, call(L.generated_class(bp).get_path_name(), "RestoreFloor1RetirementEndPlay"))
stable = floor1_record_setting(stable, force_gc_variable, "Floor1ForceGCAfter")
stable = floor1_record_setting(stable, end_play_variable, "Floor1EndPlayBatchAfter")
stable = after(stable, call("KismetSystemLibrary", "K2_ClearTimer", FunctionName="CheckFirstFloor"))
store(stable, "Floor1State", "3")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CreateCryptExit")
crypt_owner = entry()[0], "CryptOwner"
target_level = value("LevelStreaming", "GetLoadedLevel", self=get("CryptA"))
spawn, _ = branch(entry(), valid(crypt_owner))
spawn, _ = branch(spawn, valid(target_level))
spawn, _ = branch(spawn, equal(value("Actor", "GetLevel", self=crypt_owner), target_level))
spawn, _ = branch(spawn, value("Actor", "HasAuthority", self=crypt_owner))
design_path = "/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape"
props_path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=design_path)
props = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=props_path)
props_id = value("KismetSystemLibrary", "GetPrimaryAssetIdFromSoftObjectReference", SoftObjectReference=props)
spawn, _ = branch(spawn, value("KismetSystemLibrary", "IsValidPrimaryAssetId", PrimaryAssetId=props_id))
transform = value("KismetMathLibrary", "MakeTransform", Location=gate_site)
# The placed portal marker is a FloorPortalBase actor. The level's game
# spawners belong to other props and enemies, so this point owns its spawner.
begin = call("GameplayStatics", "BeginDeferredActorSpawnFromClass", ActorClass=spawner_class.get_path_name(),
             SpawnTransform=transform, CollisionHandlingOverride="AlwaysSpawn", Owner=crypt_owner)
pending_spawner = begin, "ReturnValue"
spawn, _ = branch(after(spawn, begin), valid(pending_spawner))
finish = call("GameplayStatics", "FinishSpawningActor", Actor=pending_spawner, SpawnTransform=transform)
spawner = finish, "ReturnValue"
spawn, failed_finish = branch(after(spawn, finish), valid(spawner))
after(failed_finish, call("Actor", "K2_DestroyActor", self=pending_spawner))
spawn, wrong_spawner_level = branch(spawn, equal(value("Actor", "GetLevel", self=spawner), target_level))
spawn, typed_spawner = cargo_chest_cast(spawn, spawner, spawner_class)

# The same native Props initialization used by the Ruins spawner grants
# interaction and abilities. The installed activation resource handles rise.
native_spawn = call(spawner_class.get_path_name(), "SpawnProps", self=typed_spawner,
                    InPropsData=props, bInPreview="false")
gate = native_spawn, "ReturnValue"
spawn, no_gate = branch(after(spawn, native_spawn), valid(gate))
good, wrong_gate_level = branch(spawn, equal(value("Actor", "GetLevel", self=gate), target_level))
gate_class = value("GameplayStatics", "GetObjectClass", Object=gate)
class_name = value("KismetSystemLibrary", "GetClassDisplayName", Class=gate_class)
good, wrong_gate_class = branch(good, value("KismetStringLibrary", "EqualEqual_StrStr", A=class_name,
                                            B="BP_PedestalPortalScrollEscape_C"))
good, no_asc = branch(good, valid(value("/Script/GameplayAbilities.AbilitySystemBlueprintLibrary",
                                       "GetAbilitySystemComponent", Actor=gate)))
destroyed = after(join(wrong_gate_level, wrong_gate_class, no_asc), call("Actor", "K2_DestroyActor", self=gate))
after(join(wrong_spawner_level, (typed_spawner[0], "CastFailed"), no_gate, destroyed),
      call("Actor", "K2_DestroyActor", self=spawner))
good = store(good, "CryptExitSpawner", spawner)
store(store(good, "EscapeGate", gate), "GateOwnership", "3")


from crypt_hallway_site import neighbors_with_navigation

layout = LAYOUT
def bounds_match(coords, x0, y0, x1, y1):
    bounds = []
    for axis, lo, hi, origin_cm in zip(("X", "Y"), (x0,y0), (x1,y1), layout["origin"]):
        low = origin_cm + (lo - 0.5)*layout["cellCm"]
        high = origin_cm + (hi - 0.5)*layout["cellCm"]
        bounds.append(value("KismetMathLibrary", "InRange_FloatFloat", Value=(coords,axis),
                            Min=str(low), Max=str(high), InclusiveMin="true", InclusiveMax="false"))
    return value("KismetMathLibrary","BooleanAND", A=bounds[0], B=bounds[1])

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ChooseCryptModules")
coords = call("KismetMathLibrary", "BreakVector", InVec=(entry()[0], "Location"))
source = after(entry(),call("KismetArrayLibrary","Array_Clear",TargetArray=get("NearbyCryptModules")))
for m in layout["modules"]:
    x, y = m["x"], m["y"]
    near, far = branch(source, bounds_match(coords, max(0,x-1), max(0,y-1),
                              min(layout["width"],x+m["width"]+1), min(layout["height"],y+m["height"]+1)))
    source = join(append(near,"NearbyCryptModules",m["name"]), far)

neighbors = neighbors_with_navigation(layout)
layer_count = sum(len(m["layers"]) for m in neighbors)
stream_fields = ("CryptLayerHandles", "CryptLayerStates", "CryptLayerRetryTime")
manager_class = L.generated_class(bp).get_path_name()
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "PrepareCryptNeighbors")
source = entry()

for name in stream_fields:
    source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get(name), Size=str(layer_count)))
source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get("CryptOpenDoorways"), Size='39'))
source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get("CryptDoorKeepers"), Size='39'))
source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get("CryptDoorLevels"), Size='39'))
source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get("CryptDoorPeers"), Size='39'))
source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get("CryptDoorPathStatus"), Size='39'))



for field in ("CryptPortalGates", "CryptPortalTouchLatched", "CryptPortalOpenObserved"):
    source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get(field), Size="21"))
source = after(source, call("KismetArrayLibrary", "Array_Set", TargetArray=get("CryptPortalGates"),
                            Index="0", Item=get("EscapeGate")))
legacy_path = "/Game/DungeonCrawler/Props/Common/FloorPortal/BP_FloorPortal.BP_FloorPortal_C"
legacy_soft_path = value("KismetSystemLibrary", "MakeSoftClassPath", PathString=legacy_path)
legacy_class_load = call("KismetSystemLibrary", "LoadClassAsset_Blocking",
    AssetClass=value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=legacy_soft_path))
loaded_legacy, _ = branch(after(source, legacy_class_load),
    value("KismetSystemLibrary", "IsValidClass", Class=(legacy_class_load, "ReturnValue")))
after(loaded_legacy, call("KismetSystemLibrary", "SetClassPropertyByName", Object=current_manager(),
                         PropertyName="CryptLegacyPortalMarkerClass", Value=(legacy_class_load, "ReturnValue")))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "StreamCryptNeighbors")
active, _ = branch(entry(), get("CryptStarted"))
_, active = branch(active, phase(13))
active, _ = branch(active, valid(get("Traveler")))
source = after(active, call(manager_class, "ChooseCryptModules", Location=position(get("Traveler"))))
index = 0
for m in neighbors:
    near, far = branch(source, value("KismetArrayLibrary","Array_Contains",TargetArray=get("NearbyCryptModules"),ItemToFind=m["name"]))
    cx = layout["origin"][0] + (m["x"] + (m["width"]-1)/2)*layout["cellCm"]
    cy = layout["origin"][1] + (m["y"] + (m["height"]-1)/2)*layout["cellCm"]
    cx, cy, cz = m.get("loadLocation", (cx, cy, layout["origin"][2]))
    yaw = m.get("yaw", 0)
    facing = value("KismetMathLibrary", "MakeRotator", Roll="0", Pitch="0", Yaw=str(yaw))
    for path in m["layers"]:
        near = after(near, call(manager_class, "UpdateCryptLayer", Index=str(index), Path=path,
                                Location=f"(X={cx},Y={cy},Z={cz})",
                                Rotation=facing, Time=now()))
        index += 1
    source = join(near, far)

source = after(source, call(manager_class, "RefreshCryptNavigation"))
source = after(source, call(manager_class, "UpdateCryptPortals"))
source = after(source, call(manager_class, "ObserveCryptMonster"))
after(source, call(manager_class, "UpdateCryptStairs"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptLayer")
function = entry()[0]
index, path, location, rotation_input, time = [
    (function, name) for name in ("Index", "Path", "Location", "Rotation", "Time")]
handle = read_item("CryptLayerHandles", index)
state = read_item("CryptLayerStates", index)
retry_at = read_item("CryptLayerRetryTime", index)
# Each slot belongs to one map layer for the run.
not_requested, requested, visible, retrying = ("0", "1", "2", "3")

def set_layer(source, field, item):
    return after(source, call("KismetArrayLibrary", "Array_Set", TargetArray=get(field),
                              Index=index, Item=item))

def set_state(source, state):
    return set_layer(source, "CryptLayerStates", state)

def state_is(expected):
    return value("KismetMathLibrary", "EqualEqual_IntInt", A=state, B=expected)

def defer(source):
    ready = value("KismetMathLibrary", "Add_DoubleDouble", A=time, B="2.0")
    return set_state(set_layer(source, "CryptLayerRetryTime", ready), retrying)

has_handle, no_handle = branch(entry(), valid(handle))
package = value("LevelStreaming", "GetWorldAssetPackageFName", self=handle)
registered = value("GameplayStatics", "GetStreamingLevel", PackageName=package)
present, removed = branch(has_handle, equal(handle, registered))
_, assess = branch(present, state_is(retrying))
external_removal, active = branch(assess, value("LevelStreaming", "GetIsRequestingUnloadAndRemoval", self=handle))
defer(external_removal)
shown, not_shown = branch(active, value("LevelStreaming", "IsLevelVisible", self=handle))
became_visible, _ = branch(shown, value("KismetMathLibrary", "NotEqual_IntInt", A=state, B=visible))
crypt_layer_visible = set_state(became_visible, visible)
should_load = value("LevelStreaming", "ShouldBeLoaded", self=handle)
has_level = value("LevelStreaming", "IsLevelLoaded", self=handle)
pending = value("LevelStreaming", "IsStreamingStatePending", self=handle)
in_progress, failed = branch(not_shown, value("KismetMathLibrary", "BooleanOR", A=should_load,
          B=value("KismetMathLibrary", "BooleanOR", A=has_level, B=pending)))
was_visible, _ = branch(in_progress, state_is(visible))
set_state(was_visible, requested)
defer(after(failed, call(manager_class, "RetireCryptLayer", Stream=handle)))

absent = join(no_handle, removed)
starting, known = branch(absent, state_is(not_requested))
can_retry, lost = branch(known, state_is(retrying))
defer(lost)
ready_to_retry, _ = branch(can_retry, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=time, B=retry_at))
load = call("LevelStreamingDynamic", "LoadLevelInstance", LevelName=path, Location=location, Rotation=rotation_input)
accepted, refused = branch(after(join(starting, ready_to_retry), load), (load, "bOutSuccess"))
accepted, invalid = branch(accepted, valid((load, "ReturnValue")))
set_state(set_layer(accepted, "CryptLayerHandles", (load, "ReturnValue")), requested)
defer(join(refused, invalid))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RetireCryptLayer")
handle = (entry()[0], "Stream")
terminal = value("KismetMathLibrary", "BooleanAND",
                 A=value("KismetMathLibrary", "Not_PreBool", A=value("LevelStreaming", "ShouldBeLoaded", self=handle)),
                 B=value("KismetMathLibrary", "Not_PreBool", A=value("LevelStreaming", "IsLevelLoaded", self=handle)))
retire = after(entry(), call("LevelStreaming", "SetIsRequestingUnloadAndRemoval",
                            self=handle, bInIsRequestingUnloadAndRemoval="true"))
failed, _ = branch(retire, terminal)
# UE stops progressing FailedToLoad handles. Its LevelLODIndex setter resets that
# terminal state so removal can proceed. Only do this to inactive, retiring handles.
after(failed, call("LevelStreaming", "SetLevelLODIndex", self=handle, LODIndex="0"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ReleaseCryptNeighbors")
owner = current_manager()
source = after(entry(), call("KismetSystemLibrary","K2_ClearTimer",Object=owner,
                            FunctionName="StreamCryptNeighbors"))

source = store(source, "CryptNextPathCheck", "0")
source = store(source, "CryptPlayerNavStatus", "0")
for name in ("CryptOpenDoorways", "CryptDoorKeepers", "CryptDoorLevels", "CryptDoorPeers", "CryptDoorProbeHistory", "CryptDoorPathStatus", "CryptConnectors", "CryptConnectorMarkers"):
    source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(name)))
for field in ("CryptPortalGates", "CryptPortalTouchLatched", "CryptPortalOpenObserved"):
    source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
handles = foreach(source, get("CryptLayerHandles"))
handle = handles, "Array Element"
live, _ = branch((handles,"LoopBody"), valid(handle))
package = value("LevelStreaming", "GetWorldAssetPackageFName", self=handle)
registered, _ = branch(live, equal(handle, value("GameplayStatics", "GetStreamingLevel", PackageName=package)))
after(registered, call(manager_class, "RetireCryptLayer", Stream=handle))
source = (handles,"Completed")
for name in (*stream_fields, "NearbyCryptModules", "CryptDownStairs", "CryptDownStairProbeSeen"):
    source = after(source,call("KismetArrayLibrary","Array_Clear",TargetArray=get(name)))
source = reset_ref(source, "CryptDownStairLastContact")
store(source, "CryptStarted", "false")

# Inlined into the Crypt manager. The full map belongs to the CommonUI page.
# Mount the minimap alongside its native invalidation box in the HUD canvas.

widget_api = "/Script/UMG.Widget"
layout_api = "/Script/UMG.WidgetLayoutLibrary"
slate_api = "/Script/UMG.SlateBlueprintLibrary"
canvas_slot_api = "/Script/UMG.CanvasPanelSlot"
text_api = "/Script/UMG.TextBlock"
map_api = map_class.get_path_name()
mini_extent = "(X=446,Y=446)"
mini_frame_inset = "(X=-61,Y=-61)"  # Native 533 frame - 26 leading inset - 446 atlas.


def crypt_geometry(widget):
    return value(widget_api, "GetCachedGeometry", self=widget)


def crypt_map_size(widget):
    return value(slate_api, "GetLocalSize", Geometry=crypt_geometry(widget))


def crypt_map_has_area(size):
    dimensions = call("KismetMathLibrary", "BreakVector2D", InVec=size)
    return value("KismetMathLibrary", "BooleanAND",
        A=value("KismetMathLibrary", "Greater_DoubleDouble", A=(dimensions, "X"), B="1"),
        B=value("KismetMathLibrary", "Greater_DoubleDouble", A=(dimensions, "Y"), B="1"))


def crypt_other_map_property(obj, name, owner):
    node = g.add_get_member_variable_node(name, owner)
    assert node
    wire(node, "self", obj)
    return node, name


def crypt_cast_widget(source, obj, target):
    candidate = pin(*obj, output=True)

    def normalize(name):
        return "".join(character for character in name.lower() if character.isalnum())

    expected = "castto" + normalize(target.get_name().removesuffix("_C"))
    available = [str(action) for action in g.list_available_nodes([candidate])]
    casts = [action for action in available if normalize(action.rsplit("|", 1)[-1]) == expected]
    if len(casts) == 1:
        cast = g.create_node_from_name(casts[0], u.Vector2D(), [candidate])
    else:
        # Use an object-typed action menu when an already compatible pin causes
        # the editor to omit a specific Blueprint class from its cast actions.
        outer = value("KismetSystemLibrary", "GetOuterObject", Object=obj)
        object_pin = pin(*outer, output=True)
        generic = [str(a) for a in g.list_available_nodes([object_pin]) if str(a).lower().endswith("|casttopawn")]
        assert len(generic) == 1, (target.get_name(), casts)
        cast = g.create_node_from_name(generic[0], u.Vector2D(), [])
        assert cast and g.retarget_node_class(cast, u.Pawn.static_class(), target)
        wire(cast, "Object", obj)
        g.remove_nodes([outer[0]])
    output, = [str(p.get_pin_name()) for p in L.list_output_pins(cast) if str(p.get_pin_name()).startswith("As")]
    return after(source, cast), (cast, output)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "MountCryptMap")
background = entry()[0], "Background"
source, no_background = branch(entry(), valid(background))
slot = value(layout_api, "SlotAsCanvasSlot", Widget=background)
source, no_slot = branch(source, valid(slot))
parent = value(widget_api, "GetParent", self=background)
source, no_parent = branch(source, valid(parent))
source, canvas = crypt_cast_widget(source, parent, u.CanvasPanel.static_class())
create = call("/Script/UMG.WidgetBlueprintLibrary", "Create", WidgetType=map_api, OwningPlayer=get("OriginalController"))
surface = create, "ReturnValue"
source, create_failed = branch(after(source, create), valid(surface))
mount = call("/Script/UMG.CanvasPanel", "AddChildToCanvas", self=canvas, Content=surface)
new_slot = mount, "ReturnValue"
source, mount_failed = branch(after(source, mount), valid(new_slot))
source = after(source, call(canvas_slot_api, "SetLayout", self=new_slot,
                           InLayoutData=value(canvas_slot_api, "GetLayout", self=slot)))
source = after(source, call(canvas_slot_api, "SetAutoSize", self=new_slot, InbAutoSize="false"))
source = after(source, call(canvas_slot_api, "SetZOrder", self=new_slot,
                           InZOrder=value(canvas_slot_api, "GetZOrder", self=slot)))


def crypt_start_surface(source, surface, canvas, field, mini, extent):
    source = after(source, call("KismetSystemLibrary", "SetObjectPropertyByName", Object=current_manager(),
                                PropertyName=field, Value=surface))
    mounted_map = get(field)
    source = after(source, call(map_api, "ConfigureCryptMap", self=mounted_map, Mini=str(mini).lower()))
    placed, unplaced = branch(source, valid(get("Traveler")))
    placed = after(placed, call(map_api, "SetCryptMapLocation", self=mounted_map,
                                Location=position(get("Traveler")), Extent=extent))
    yaw = call("KismetMathLibrary", "BreakRotator", InRot=rotation(get("Traveler")))
    placed = after(placed, call(map_api, "SetCryptMapHeading", self=mounted_map, Yaw=(yaw, "Yaw")))
    return after(join(placed, unplaced), call(widget_api, "InvalidateLayoutAndVolatility", self=canvas))


source = store(source, "CryptFullBackground", background)
full_size = LAYOUT["width"] * 300
crypt_start_surface(source, surface, canvas, "CryptMaps", False, f"(X={full_size},Y={full_size})")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "MountCryptMiniMap")
inputs = entry()[0]
native_view, background = (inputs, "NativeMiniMap"), (inputs, "Background")
source, _ = branch(entry(), valid(native_view))
frame = value(widget_api, "GetParent", self=native_view)
source, _ = branch(source, valid(frame))
slot = value(layout_api, "SlotAsCanvasSlot", Widget=frame)
source, _ = branch(source, valid(slot))
parent = value(widget_api, "GetParent", self=frame)
source, _ = branch(source, valid(parent))
source, canvas = crypt_cast_widget(source, parent, u.CanvasPanel.static_class())
create = call("/Script/UMG.WidgetBlueprintLibrary", "Create", WidgetType=map_api, OwningPlayer=get("OriginalController"))
surface = create, "ReturnValue"
source, _ = branch(after(source, create), valid(surface))
mount = call("/Script/UMG.CanvasPanel", "AddChildToCanvas", self=canvas, Content=surface)
new_slot = mount, "ReturnValue"
source, _ = branch(after(source, mount), valid(new_slot))
source = after(source, call(canvas_slot_api, "SetLayout", self=new_slot,
                            InLayoutData=value(canvas_slot_api, "GetLayout", self=slot)))
source = after(source, call(canvas_slot_api, "SetAutoSize", self=new_slot, InbAutoSize="false"))
source = after(source, call(canvas_slot_api, "SetSize", self=new_slot, InSize=mini_extent))
source = after(source, call(canvas_slot_api, "SetPosition", self=new_slot, InPosition=mini_frame_inset))
source = after(source, call(canvas_slot_api, "SetZOrder", self=new_slot,
                            InZOrder=value(canvas_slot_api, "GetZOrder", self=slot)))
source = after(source, call(widget_api, "ForceVolatile", self=surface, bForce="true"))
source = store(source, "CryptMiniNativeView", native_view)
source = store(source, "CryptMiniFrame", frame)
source = store(source, "CryptMiniBackground", background)
source = store(source, "CryptMiniFrameFitted", "false")
source = crypt_start_surface(source, surface, canvas, "CryptModuleMap", True, mini_extent)
record, _ = branch(source, valid(get("Record")))
floor1_save(floor1_record(record, "CryptMiniMount", "HUD canvas; 446x446; native frame inset 61"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FitCryptMiniMap")
surface = get("CryptModuleMap")
source, _ = branch(entry(), valid(surface))
source, _ = branch(source, valid(get("CryptMiniNativeView")))
source, _ = branch(source, valid(get("CryptMiniFrame")))


def crypt_widget_visible(widget):
    visibility = value(widget_api, "GetVisibility", self=widget)
    return value("KismetMathLibrary", "BooleanAND", **{
        pin: value("KismetMathLibrary", "NotEqual_ByteByte", A=visibility, B=str(state.value))
        for pin, state in (("A", u.SlateVisibility.COLLAPSED), ("B", u.SlateVisibility.HIDDEN))
    })


visible = value("KismetMathLibrary", "BooleanAND",
    A=crypt_widget_visible(get("CryptMiniNativeView")), B=crypt_widget_visible(get("CryptMiniFrame")))
same, changed = branch(source, value("KismetMathLibrary", "EqualEqual_BoolBool",
                                    A=visible, B=crypt_widget_visible(surface)))
shown, hidden = branch(changed, visible)
shown = after(shown, call(widget_api, "SetVisibility", self=surface, InVisibility="HitTestInvisible"))
hidden = after(hidden, call(widget_api, "SetVisibility", self=surface, InVisibility="Collapsed"))
source, _ = branch(join(same, shown, hidden), visible)
opacity = value("KismetMathLibrary", "Multiply_DoubleDouble",
    A=value(widget_api, "GetRenderOpacity", self=get("CryptMiniNativeView")),
    B=value(widget_api, "GetRenderOpacity", self=get("CryptMiniFrame")))
same, change_opacity = branch(source, value("KismetMathLibrary", "NearlyEqual_FloatFloat",
    A=opacity, B=value(widget_api, "GetRenderOpacity", self=surface), ErrorTolerance="0.001"))
source = join(same, after(change_opacity, call(widget_api, "SetRenderOpacity", self=surface, InOpacity=opacity)))
_, source = branch(source, get("CryptMiniFrameFitted"))
background = get("CryptMiniBackground")
source, _ = branch(source, valid(background))
parent = value(widget_api, "GetParent", self=surface)
source, _ = branch(source, valid(parent))
slot = value(layout_api, "SlotAsCanvasSlot", Widget=surface)
source, _ = branch(source, valid(slot))
size = crypt_map_size(background)
source, _ = branch(source, crypt_map_has_area(size))
canvas_size = crypt_map_size(parent)
source, _ = branch(source, crypt_map_has_area(canvas_size))


def crypt_corner(local):
    absolute = value(slate_api, "LocalToAbsolute", Geometry=crypt_geometry(background), LocalCoordinate=local)
    in_canvas = value(slate_api, "AbsoluteToLocal", Geometry=crypt_geometry(parent), AbsoluteCoordinate=absolute)
    return call("KismetMathLibrary", "BreakVector2D", InVec=in_canvas)


first, last = crypt_corner("(X=0,Y=0)"), crypt_corner(size)
canvas_dimensions = call("KismetMathLibrary", "BreakVector2D", InVec=canvas_size)
edges = [value("KismetMathLibrary", "FMax", A=(first, axis), B=(last, axis)) for axis in ("X", "Y")]
width, height = [value("KismetMathLibrary", "Abs", A=value("KismetMathLibrary", "Subtract_DoubleDouble",
                         A=(last, axis), B=(first, axis))) for axis in ("X", "Y")]
extent = value("KismetMathLibrary", "MakeVector2D", X=width, Y=height)
source, _ = branch(source, crypt_map_has_area(extent))
x, y = [value("KismetMathLibrary", "Subtract_DoubleDouble", A=edge, B=(canvas_dimensions, axis))
        for edge, axis in zip(edges, ("X", "Y"))]
source = after(source, call(canvas_slot_api, "SetSize", self=slot, InSize=extent))
source = after(source, call(canvas_slot_api, "SetPosition", self=slot,
                            InPosition=value("KismetMathLibrary", "MakeVector2D", X=x, Y=y)))
store(source, "CryptMiniFrameFitted", "true")

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SuppressCryptMapElement")
element = entry()[0], "Element"
source, _ = branch(entry(), valid(element))
source, _ = branch(source, value("KismetMathLibrary", "Not_PreBool",
    A=value("KismetArrayLibrary", "Array_Contains", TargetArray=get("CryptNativeMapElements"), ItemToFind=element)))
source = append(source, "CryptNativeMapElements", element)
source = append(source, "CryptNativeMapOpacities", value(widget_api, "GetRenderOpacity", self=element))
after(source, call(widget_api, "SetRenderOpacity", self=element, InOpacity="0"))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenCryptMaps")
source, _ = branch(entry(), valid(get("OriginalController")))
source, _ = branch(source, value("Controller", "IsLocalPlayerController", self=get("OriginalController")))
hud_class = crypt_dungeon_hud_type.get_path_name()
find = call("/Script/UMG.WidgetBlueprintLibrary", "GetAllWidgetsOfClass", WidgetClass=hud_class, TopLevelOnly="false")
views = foreach(after(source, find), (find, "FoundWidgets"))
own = views, "Array Element"
source, _ = branch((views, "LoopBody"), valid(own))
source, _ = branch(source, equal(value(widget_api, "GetOwningPlayer", self=own), get("OriginalController")))
source, hud = crypt_cast_widget(source, own, crypt_dungeon_hud_type)
for mini, ui in zip((True, False), crypt_hud_types):
    map_field = "CryptModuleMap" if mini else "CryptMaps"
    label_field = "CryptMiniLabel" if mini else "CryptFullLabel"
    old_name_field = "CryptMiniOldName" if mini else "CryptFullOldName"
    background_field = "CryptMiniBackground" if mini else "CryptFullBackground"
    if mini:
        map_widget = crypt_other_map_property(hud, "WB_DungeonMiniMap", hud_class)
        found, absent = branch(source, valid(map_widget))
    else:
        group = crypt_other_map_property(hud, "WB_DungeonMapGroup", hud_class)
        has_group, no_group = branch(source, valid(group))
        map_widget = crypt_other_map_property(group, "WB_DungeonMiniMap_FullArea", crypt_group_type.get_path_name())
        found, absent = branch(has_group, valid(map_widget))
        absent = join(no_group, absent)
    picture = crypt_other_map_property(map_widget, "MiniMapBG", ui.get_path_name())
    if not mini:
        found, no_picture = branch(found, valid(picture))
        absent = join(absent, no_picture)
    already_mounted, new_picture = branch(found, valid(get(map_field)))
    same_picture = equal(picture, get(background_field))
    if mini:
        same_picture = value("KismetMathLibrary", "BooleanAND", A=same_picture,
                             B=equal(map_widget, get("CryptMiniNativeView")))
    unchanged, replacement = branch(already_mounted, same_picture)
    bind = join(new_picture, after(replacement, call(manager_class, "CloseCryptMaps")))
    mount = (call(manager_class, "MountCryptMiniMap", NativeMiniMap=map_widget, Background=picture) if mini
             else call(manager_class, "MountCryptMap", Background=picture))
    attached, failed = branch(after(bind, mount), valid(get(map_field)))
    for field in ("MiniMapBG", "MiniMapIcons", "MiniMapFOW", "MiniMapDeathSwarm", "PlayerIcon"):
        element = crypt_other_map_property(map_widget, field, ui.get_path_name())
        attached = after(attached, call(manager_class, "SuppressCryptMapElement", Element=element))
    label = crypt_other_map_property(map_widget, "DungeonModuleNameText", ui.get_path_name())
    text, no_label = branch(attached, valid(label))
    text = store(text, label_field, label)
    text = store(text, old_name_field, value(text_api, "GetText", self=label))
    source = join(absent, unchanged, failed, no_label, text)

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptMaps")
source, _ = branch(entry(), get("CryptStarted"))
player = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
owned, lost = branch(source, equal(player, get("Traveler")))
owned, gone = branch(owned, valid(player))
owned, changed = branch(owned, equal(value("GameplayStatics", "GetPlayerController", PlayerIndex="0"),
                                     get("OriginalController")))
closed = after(join(lost, gone, changed), call(manager_class, "CloseCryptMaps"))
closed = after(closed, call(manager_class, "ReleaseCryptNeighbors"))
tick_enabled(closed, False)
both_mounted = value("KismetMathLibrary", "BooleanAND", A=valid(get("CryptModuleMap")), B=valid(get("CryptMaps")))
mounted, seeking = branch(owned, both_mounted)
bind, skip = branch(mounted, value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("CryptMapNextBind")))
bind = join(bind, seeking)
bind = store(bind, "CryptMapNextBind", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.35"))
refresh, _ = branch(join(after(bind, call(manager_class, "OpenCryptMaps")), skip),
                    value("KismetMathLibrary", "GreaterEqual_DoubleDouble", A=now(), B=get("CryptMapNextRefresh")))
source = store(refresh, "CryptMapNextRefresh", value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.08"))
source = after(source, call(manager_class, "FitCryptMiniMap"))
heading = call("KismetMathLibrary", "BreakRotator", InRot=rotation(player))
for mini, field, geometry, label_name in ((True, "CryptModuleMap", "CryptMiniFrame", "CryptMiniLabel"),
                                           (False, "CryptMaps", "CryptFullBackground", "CryptFullLabel")):
    surface = get(field)
    ui, missing = branch(source, valid(surface))
    size = crypt_map_size(surface)
    size_available = crypt_map_has_area(size)
    dimensions = call("KismetMathLibrary", "BreakVector2D", InVec=size)
    if mini:
        width, height = (value("KismetMathLibrary", "SelectFloat", A=(dimensions, axis), B="446", bPickA=size_available)
                         for axis in ("X", "Y"))
        extent = value("KismetMathLibrary", "MakeVector2D", X=width, Y=height)
    else:
        extent = size
    update, pending = (ui, None) if mini else branch(ui, size_available)
    ui = after(update, call(map_api, "SetCryptMapLocation", self=surface, Location=position(player), Extent=extent))
    ui = after(ui, call(map_api, "SetCryptMapHeading", self=surface, Yaw=(heading, "Yaw")))
    flag = "CryptMiniMapSampled" if mini else "CryptFullMapSampled"
    sampled, first = branch(ui, get(flag))
    record, no_record = branch(first, value("KismetMathLibrary", "BooleanAND", A=valid(get("Record")), B=size_available))
    line = value("KismetStringLibrary", "Concat_StrStr",
                 A=value("KismetStringLibrary", "Conv_Vector2dToString", InVec=crypt_map_size(get(geometry))),
                 B=value("KismetStringLibrary", "Concat_StrStr", A=" -> ",
                         B=value("KismetStringLibrary", "Conv_Vector2dToString", InVec=size)))
    record = floor1_record(store(record, flag, "true"), "CryptMiniCanvas" if mini else "CryptFullCanvas", line)
    saved, failed = floor1_save(record)
    ui = join(sampled, no_record, saved, failed)
    label = get(label_name)
    label_ok, skip_label = branch(ui, valid(label))
    new_text = crypt_other_map_property(surface, "CryptModuleLabel", map_api)
    same, changed_text = branch(label_ok, value("KismetTextLibrary", "EqualEqual_TextText",
                                                A=value(text_api, "GetText", self=label), B=new_text))
    source = join(after(changed_text, call(text_api, "SetText", self=label, InText=new_text)),
                  same, skip_label, missing, *((pending,) if pending else ()))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CloseCryptMaps")
source = entry()
for name, label, text in (("CryptModuleMap", "CryptMiniLabel", "CryptMiniOldName"),
                          ("CryptMaps", "CryptFullLabel", "CryptFullOldName")):
    shown, missing = branch(source, valid(get(name)))
    shown = after(shown, call(widget_api, "RemoveFromParent", self=get(name)))
    source = after(join(shown, missing), g.add_set_member_variable_node(name))
    live, missing = branch(source, valid(get(label)))
    source = join(after(live, call(text_api, "SetText", self=get(label), InText=get(text))), missing)
    source = after(source, g.add_set_member_variable_node(label))
loop = foreach(source, get("CryptNativeMapElements"))
original = loop, "Array Element"
has_element, _ = branch((loop, "LoopBody"), valid(original))
original_opacity = read_item("CryptNativeMapOpacities", (loop, "Array Index"))
after(has_element, call(widget_api, "SetRenderOpacity", self=original, InOpacity=original_opacity))
source = loop, "Completed"
for field in ("CryptNativeMapElements", "CryptNativeMapOpacities"):
    source = after(source, call("KismetArrayLibrary", "Array_Clear", TargetArray=get(field)))
for field in ("CryptMiniBackground", "CryptFullBackground", "CryptMiniNativeView", "CryptMiniFrame"):
    source = after(source, g.add_set_member_variable_node(field))
store(source, "CryptMiniFrameFitted", "false")

crypt_seams = [{'location': [-7200, -4800, 0], 'modules': ['AdmirerRoom', 'Hallways'], 'axis': 'Y', 'spawnerNumbers': [21, 0]}, {'location': [-7200, 1600, 0], 'modules': ['Crypt_GreatWalkway', 'EightToOne_01'], 'axis': 'Y', 'spawnerNumbers': [93, 62]}, {'location': [-5600, 1600, 0], 'modules': ['Crypt_GreatWalkway', 'EightToOne_01'], 'axis': 'Y', 'spawnerNumbers': [98, 63]}, {'location': [-5600, 4800, 0], 'modules': ['Crypt_GreatWalkway', 'CliffBridge'], 'axis': 'Y', 'spawnerNumbers': [95, 48]}, {'location': [-4800, -7200, 0], 'modules': ['AdmirerRoom', 'SkeletonPit'], 'axis': 'X', 'spawnerNumbers': [24, 21]}, {'location': [-4800, -5600, 0], 'modules': ['AdmirerRoom', 'SkeletonPit'], 'axis': 'X', 'spawnerNumbers': [23, 22]}, {'location': [-4800, -4000, 0], 'modules': ['CenterTower', 'Hallways'], 'axis': 'X', 'spawnerNumbers': [146, 28]}, {'location': [-4800, -800, 0], 'modules': ['CenterTower', 'EightToOne_01'], 'axis': 'X', 'spawnerNumbers': [137, 65]}, {'location': [-4800, 800, 0], 'modules': ['CenterTower', 'EightToOne_01'], 'axis': 'X', 'spawnerNumbers': [147, 64]}, {'location': [-4800, 2400, 0], 'modules': ['Crypt_GreatWalkway', 'OssuaryEdge'], 'axis': 'X', 'spawnerNumbers': [97, 38]}, {'location': [-4800, 5600, 0], 'modules': ['CliffBridge', 'Tomb_Center'], 'axis': 'X', 'spawnerNumbers': [47, 56]}, {'location': [-4800, 7200, 0], 'modules': ['CliffBridge', 'Tomb_Center'], 'axis': 'X', 'spawnerNumbers': [46, 57]}, {'location': [-4000, -4800, 0], 'modules': ['CenterTower', 'SkeletonPit'], 'axis': 'Y', 'spawnerNumbers': [145, 23]}, {'location': [-4000, 1600, 0], 'modules': ['CenterTower', 'OssuaryEdge'], 'axis': 'Y', 'spawnerNumbers': [148, 37]}, {'location': [-4000, 4800, 0], 'modules': ['OssuaryEdge', 'Tomb_Center'], 'axis': 'Y', 'spawnerNumbers': [40, 55]}, {'location': [-1600, 5600, 0], 'modules': ['TreasureRoom_01', 'Tomb_Center'], 'axis': 'X', 'spawnerNumbers': [25, 61]}, {'location': [-1600, 7200, 0], 'modules': ['TreasureRoom_01', 'Tomb_Center'], 'axis': 'X', 'spawnerNumbers': [26, 60]}, {'location': [800, -4800, 0], 'modules': ['CenterTower', 'Catacomb'], 'axis': 'Y', 'spawnerNumbers': [144, 6]}, {'location': [1600, -7200, 0], 'modules': ['Catacomb', 'Crypt_FourRooms'], 'axis': 'X', 'spawnerNumbers': [8, 14]}, {'location': [1600, -5600, 0], 'modules': ['Catacomb', 'Crypt_FourRooms'], 'axis': 'X', 'spawnerNumbers': [7, 15]}, {'location': [1600, -4000, 0], 'modules': ['CenterTower', 'Swamp'], 'axis': 'X', 'spawnerNumbers': [143, 47]}, {'location': [1600, -2400, 0], 'modules': ['CenterTower', 'Swamp'], 'axis': 'X', 'spawnerNumbers': [141, 48]}, {'location': [1600, 800, 0], 'modules': ['CenterTower', 'Maze'], 'axis': 'X', 'spawnerNumbers': [142, 45]}, {'location': [1600, 2400, 0], 'modules': ['Crypt_DarkRitualRoom_01', 'Connector_Trap_02'], 'axis': 'X', 'spawnerNumbers': [6, 10]}, {'location': [1600, 5600, 0], 'modules': ['TreasureRoom_01', 'Armory'], 'axis': 'X', 'spawnerNumbers': [30, 22]}, {'location': [2400, -4800, 0], 'modules': ['Crypt_FourRooms', 'Swamp'], 'axis': 'Y', 'spawnerNumbers': [16, 46]}, {'location': [2400, 1600, 0], 'modules': ['Crypt_DarkRitualRoom_01', 'Maze'], 'axis': 'Y', 'spawnerNumbers': [5, 46]}, {'location': [2400, 4800, 0], 'modules': ['Crypt_DarkRitualRoom_01', 'Armory'], 'axis': 'Y', 'spawnerNumbers': [0, 21]}, {'location': [4000, 1600, 0], 'modules': ['Crypt_DarkRitualRoom_01', 'Maze'], 'axis': 'Y', 'spawnerNumbers': [4, 47]}, {'location': [4800, -5600, 0], 'modules': ['Crypt_FourRooms', 'Cemetery_03'], 'axis': 'X', 'spawnerNumbers': [18, 35]}, {'location': [4800, -4000, 0], 'modules': ['Swamp', 'Cemetery_02'], 'axis': 'X', 'spawnerNumbers': [52, 40]}, {'location': [4800, -2400, 0], 'modules': ['Swamp', 'Cemetery_02'], 'axis': 'X', 'spawnerNumbers': [51, 41]}, {'location': [4800, 800, 0], 'modules': ['Maze', 'FourWayConnect'], 'axis': 'X', 'spawnerNumbers': [48, None]}, {'location': [4800, 2400, 0], 'modules': ['Crypt_DarkRitualRoom_01', 'GuardPost'], 'axis': 'X', 'spawnerNumbers': [3, 24]}, {'location': [4800, 7200, 0], 'modules': ['Cemetery_01', 'Armory'], 'axis': 'X', 'spawnerNumbers': [46, 27]}, {'location': [5600, -1600, 0], 'modules': ['Cemetery_02', 'FourWayConnect'], 'axis': 'Y', 'spawnerNumbers': [42, None]}, {'location': [5600, 1600, 0], 'modules': ['GuardPost', 'FourWayConnect'], 'axis': 'Y', 'spawnerNumbers': [23, None]}, {'location': [5600, 4800, 0], 'modules': ['Cemetery_01', 'GuardPost'], 'axis': 'Y', 'spawnerNumbers': [44, 26]}, {'location': [7200, -1600, 0], 'modules': ['Cemetery_02', 'FourWayConnect'], 'axis': 'Y', 'spawnerNumbers': [43, None]}]
crypt_hallway_probe_center = (-7530.359, -3935.708, -190.0)
"""Inlined Blueprint graph authoring for real Crypt doorways and Recast receipts."""
nav_api = "/Script/NavigationSystem.NavigationSystemV1"
nav_path_api = "/Script/NavigationSystem.NavigationPath"
bool_api = "KismetMathLibrary"


def crypt_bool(operation, **values):
    return value(bool_api, operation, **values)


def crypt_vector(xyz):
    return "(X={},Y={},Z={})".format(*xyz)


def crypt_current_level(actor):
    return value("Actor", "GetLevel", self=actor)


def crypt_stream_ready(source, stream):
    source, _ = branch(source, valid(stream))
    level = value("LevelStreaming", "GetLoadedLevel", self=stream)
    source, _ = branch(source, value("LevelStreaming", "IsLevelVisible", self=stream))
    return source, level


def crypt_set_item(source, name, index, item):
    return after(source, call("KismetArrayLibrary", "Array_Set", TargetArray=get(name), Index=index, Item=item))


def crypt_near(a, b, radius):
    length = value(bool_api, "Vector_Distance", V1=a, V2=b)
    return crypt_bool("Less_DoubleDouble", A=length, B=str(radius))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RefreshCryptNavigation")
module_index = {}
layer_index = 0
for module in neighbors:
    module_index[module["name"]] = layer_index
    layer_index += len(module["layers"])


def crypt_a_stream(name):
    return get("CryptA") if name == layout["spawnModule"] else read_item("CryptLayerHandles", str(module_index[name]))


source = entry()
source, _ = branch(source, crypt_bool("GreaterEqual_DoubleDouble", A=now(), B=get("CryptNextDoorCheck")))
source = store(source, "CryptNextDoorCheck", crypt_bool("Add_DoubleDouble", A=now(), B="1.0"))
for field, cls in (("CryptConnectors", crypt_connector_class), ("CryptConnectorMarkers", spawner_class)):
    scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=cls.get_path_name())
    source = store(after(source, scan), field, (scan, "OutActors"))
for i, doorway in enumerate(crypt_seams):
    a, b = map(crypt_a_stream, doorway["modules"])
    first, second = doorway["spawnerNumbers"]
    first_marker = "BP_GameSpawner_C" if first < 0 else f"BP_GameSpawner_C_{first}"
    second_marker = "" if second is None else ("BP_GameSpawner_C" if second < 0 else f"BP_GameSpawner_C_{second}")
    source = after(source, call(manager_class, "OpenCryptDoorway", DoorIndex=str(i),
                                FirstMarker=first_marker, SecondMarker=second_marker,
                                PairUsesTwoConnectors="false" if second is None else "true",
                                DoorLocation=crypt_vector(doorway["location"]), First=a, Second=b))
probe, _ = branch(source, crypt_bool("GreaterEqual_DoubleDouble", A=now(), B=get("CryptNextPathCheck")))
probe = store(probe, "CryptNextPathCheck", crypt_bool("Add_DoubleDouble", A=now(), B="2.0"))
probe = after(probe, call(manager_class, "ProbeCryptGround"))
probe = after(probe, call(manager_class, "ProbeCryptHallway"))
for i, doorway in enumerate(crypt_seams):
    samples = [doorway["location"].copy(), doorway["location"].copy()]
    for sample, direction in zip(samples, [-1, 1]):
        sample["XY".index(doorway["axis"])] += direction * 240
        sample[2] += 40
    probe = after(probe, call(manager_class, "ProbeCryptDoorwayPath", DoorIndex=str(i),
                              DoorLocation=crypt_vector(doorway["location"]),
                              FirstSample=crypt_vector(samples[0]), SecondSample=crypt_vector(samples[1])))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "OpenCryptDoorway")
inputs = entry()[0]
idx, where, first, second = [(inputs, name) for name in ("DoorIndex", "DoorLocation", "First", "Second")]
first_marker, second_marker, two_connectors = [(inputs, name) for name in ("FirstMarker", "SecondMarker", "PairUsesTwoConnectors")]
pending = entry()
pending, _ = branch(pending, crypt_near(position(get("Traveler")), where, 4500))
pending, first_level = crypt_stream_ready(pending, first)
pending, second_level = crypt_stream_ready(pending, second)
# Inserted in OpenCryptDoorway after both streamed A levels are visible.
def crypt_note_seam(edge, label, number):
    active, _ = branch(edge, valid(get("Record")))
    number_text = value("KismetStringLibrary", "Conv_IntToString", InInt=number)
    label_text = value("KismetStringLibrary", "Concat_StrStr", A=number_text,
                       B=value("KismetStringLibrary", "Concat_StrStr", A=" ",
                               B=value("KismetStringLibrary", "Conv_VectorToString", InVec=where)))
    return floor1_record(active, label, label_text)


seen, pending_first = branch(pending, read_item("CryptOpenDoorways", idx))
first_package = value("KismetSystemLibrary", "GetPathName", Object=first_level)
second_package = value("KismetSystemLibrary", "GetPathName", Object=second_level)
same_levels = crypt_bool("BooleanAND",
    A=value("KismetStringLibrary", "EqualEqual_StrStr", A=first_package, B=read_item("CryptDoorLevels", idx)),
    B=value("KismetStringLibrary", "EqualEqual_StrStr", A=second_package, B=read_item("CryptDoorPeers", idx)))
stable, reloaded = branch(seen, same_levels)
keeper = read_item("CryptDoorKeepers", idx)
# The interactable native door is a different actor from its connector. A
# replaced A level or missing connector must go through pairing again.
stable, missing_keeper = branch(stable, valid(keeper))
pending = join(pending_first, reloaded, missing_keeper)
stable, _ = branch(stable, crypt_near(position(get("Traveler")), where, 1250))
neighbors_at_seam = foreach(stable, get("CryptConnectors"))
neighbor = neighbors_at_seam, "Array Element"
extra, _ = branch((neighbors_at_seam, "LoopBody"), valid(neighbor))
_, extra = branch(extra, equal(keeper, neighbor))
extra, _ = branch(extra, crypt_near(position(neighbor), where, 70))
extra, _ = branch(extra, crypt_bool("BooleanOR", A=equal(crypt_current_level(neighbor), first_level),
                                    B=equal(crypt_current_level(neighbor), second_level)))
extra = after(extra, call("Actor", "K2_DestroyActor", self=neighbor))
crypt_note_seam(extra, "CryptDoorLateDuplicate", idx)

# The stock connector can apply its initial closed-wall presentation after the
# streaming pair pass. Only reapply when that very connector has a visible,
# colliding wall mesh. An ordinary closed wooden door remains interactive.
keeper_meshes = value("Actor", "K2_GetComponentsByClass", self=keeper,
                      ComponentClass="/Script/Engine.StaticMeshComponent")
mesh_loop = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(mesh_loop, "Array", keeper_meshes)
after((neighbors_at_seam, "Completed"), mesh_loop, "Exec")
wall = mesh_loop, "Array Element"
inspect_mesh = mesh_loop, "LoopBody"
wall_name = value("KismetSystemLibrary", "GetObjectName", Object=wall)
wall_frame = value("KismetStringLibrary", "StartsWith", SourceString=wall_name, InPrefix="WallFrame")
repair, _ = branch(inspect_mesh, wall_frame)
repair, _ = branch(repair, value("SceneComponent", "IsVisible", self=wall))
repair, _ = branch(repair, value("PrimitiveComponent", "K2_IsQueryCollisionEnabled", self=wall))
repair, typed_keeper = cargo_chest_cast(repair, keeper, crypt_connector_class)
for field, flag in (("bWallHidden","true"), ("bDoorHidden","false")):
    repair = after(repair, call("KismetSystemLibrary", "SetBoolPropertyByName",
                                Object=keeper, PropertyName=field, Value=flag))
repair = after(repair, call(crypt_connector_class.get_path_name(), "OnUpdate", self=typed_keeper))
# Explicitly refresh this wall component as well so stale component state
# cannot obstruct the existing interaction on the retained door.
repair = after(repair, call("SceneComponent", "SetVisibility", self=wall, bNewVisibility="false"))
repair = after(repair, call("PrimitiveComponent", "SetCollisionEnabled", self=wall, NewType="NoCollision"))
after(crypt_note_seam(repair, "CryptDoorWallRestored", idx), mesh_loop, "Break")

for field in ("CryptDoorFirst", "CryptDoorSecond"):
    pending = after(pending, g.add_set_member_variable_node(field))
actors = foreach(pending, get("CryptConnectors"))
actor = actors, "Array Element"
near, _ = branch((actors, "LoopBody"), crypt_near(position(actor), where, 70))
on_first, elsewhere = branch(near, equal(crypt_current_level(actor), first_level))
store(on_first, "CryptDoorFirst", actor)
on_second, _ = branch(elsewhere, equal(crypt_current_level(actor), second_level))
store(on_second, "CryptDoorSecond", actor)
first_actor = get("CryptDoorFirst")
second_actor = get("CryptDoorSecond")
need_first = crypt_bool("Not_PreBool", A=valid(first_actor))
need_second = crypt_bool("BooleanAND", A=two_connectors, B=crypt_bool("Not_PreBool", A=valid(second_actor)))
lookup_markers, existing = branch((actors, "Completed"), crypt_bool("BooleanOR", A=need_first, B=need_second))
markers = foreach(lookup_markers, get("CryptConnectorMarkers"))
marker = markers, "Array Element"
near_marker, _ = branch((markers, "LoopBody"), crypt_near(position(marker), where, 20))
marker_name = value("KismetSystemLibrary", "GetObjectName", Object=marker)
for tag, level, missing, first_side in (
    (first_marker, first_level, need_first, "true"),
    (second_marker, second_level, need_second, "false"),
):
    place = crypt_bool("BooleanAND", A=missing, B=equal(crypt_current_level(marker), level))
    spawn, near_marker = branch(near_marker, place)
    spawn, _ = branch(spawn, value("KismetStringLibrary", "EqualEqual_StrStr", A=marker_name, B=tag))
    after(spawn, call(manager_class, "SpawnCryptConnector", Marker=marker, FirstSide=first_side))
pair, _ = branch(join(existing, (markers, "Completed")), valid(first_actor))
has_second = crypt_bool("BooleanOR", A=crypt_bool("Not_PreBool", A=two_connectors), B=valid(second_actor))
pair, _ = branch(pair, has_second)
pair, typed = cargo_chest_cast(pair, first_actor, crypt_connector_class)
for field, flag in (("bWallHidden", "true"), ("bDoorHidden", "false")):
    pair = after(pair, call("KismetSystemLibrary", "SetBoolPropertyByName",
                            Object=first_actor, PropertyName=field, Value=flag))
pair = after(pair, call(crypt_connector_class.get_path_name(), "OnUpdate", self=typed))
double, single = branch(pair, two_connectors)
double = after(double, call("Actor", "K2_DestroyActor", self=second_actor))
paired = crypt_set_item(join(double, single), "CryptDoorKeepers", idx, first_actor)
paired = crypt_set_item(paired, "CryptDoorLevels", idx, first_package)
paired = crypt_set_item(paired, "CryptDoorPeers", idx, second_package)
paired = crypt_set_item(paired, "CryptOpenDoorways", idx, "true")
crypt_note_seam(paired, "CryptDoorPaired", idx)

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "SpawnCryptConnector")
inputs = entry()[0]
marker, first_side = (inputs, "Marker"), (inputs, "FirstSide")
authority, _ = branch(entry(), value("Actor", "HasAuthority", self=marker))
authority, marker_typed = cargo_chest_cast(authority, marker, spawner_class)
design = "/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_CryptModuleConnector.Id_Props_CryptModuleConnector"
soft = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=design)
connector_props = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=soft)
spawn = call(spawner_class.get_path_name(), "SpawnProps", self=marker_typed, InPropsData=connector_props, bInPreview="false")
created = spawn, "ReturnValue"
present, _ = branch(after(authority, spawn), valid(created))
same_level, mismatch = branch(present, equal(crypt_current_level(created), crypt_current_level(marker)))
after(mismatch, call("Actor", "K2_DestroyActor", self=created))
same_level, _ = cargo_chest_cast(same_level, created, crypt_connector_class)
first, second = branch(same_level, first_side)
store(first, "CryptDoorFirst", created)
store(second, "CryptDoorSecond", created)

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ProbeCryptDoorwayPath")
inputs = entry()[0]
idx, where, a, b = [(inputs, name) for name in ("DoorIndex", "DoorLocation", "FirstSample", "SecondSample")]
near, far = branch(entry(), crypt_near(position(get("Traveler")), where, 900))
near, no_record = branch(near, valid(get("Record")))
near, full = branch(near, crypt_bool("Less_IntInt", A=floor1_count("CryptDoorProbeHistory"), B=str(3 * len(crypt_seams))))
after_audit = [far, no_record, full]
height = "(X=0,Y=0,Z=55)"
trace = call("KismetSystemLibrary", "LineTraceSingle",
             Start=crypt_bool("Add_VectorVector", A=a, B=height),
             End=crypt_bool("Add_VectorVector", A=b, B=height),
             TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true")
hit, clear = branch(after(near, trace), (trace, "ReturnValue"))
parts = call("GameplayStatics", "BreakHitResult", Hit=(trace, "OutHit"))
actor = parts, "HitActor"
hit_player, hit = branch(hit, equal(actor, get("Traveler")))
after_audit.append(hit_player)
for edge, detail in ((hit, value("KismetStringLibrary", "Concat_StrStr",
        A=value("KismetSystemLibrary", "GetPathName", Object=actor),
        B=value("KismetSystemLibrary", "GetObjectName", Object=(parts, "HitComponent")))), (clear, "clear")):
    line = value("KismetStringLibrary", "Concat_StrStr", A=value("KismetStringLibrary", "Conv_IntToString", InInt=idx),
                 B=value("KismetStringLibrary", "Concat_StrStr", A=" | ", B=detail))
    seen, first = branch(edge, value("KismetArrayLibrary", "Array_Contains", TargetArray=get("CryptDoorProbeHistory"),
                                ItemToFind=line))
    saved, failed = floor1_save(floor1_record(append(first, "CryptDoorProbeHistory", line), "CryptDoorCrossing", line))
    after_audit.extend((seen, saved, failed))
probe, _ = branch(join(*after_audit), crypt_near(position(get("Traveler")), where, 1700))
probe, _ = branch(probe, valid(get("Record")))
probe, building = branch(probe, crypt_bool("Not_PreBool", A=value(nav_api, "IsNavigationBeingBuiltOrLocked")))
ready, waiting = branch(probe, read_item("CryptOpenDoorways", idx))

projection_a = call(nav_api, "K2_ProjectPointToNavigation", Point=a, QueryExtent="(X=100,Y=100,Z=450)")
projection_b = call(nav_api, "K2_ProjectPointToNavigation", Point=b, QueryExtent="(X=100,Y=100,Z=450)")
a_projected, no_a = branch(ready, (projection_a, "ReturnValue"))
no_a_b_projected, no_a_or_b = branch(no_a, (projection_b, "ReturnValue"))
both, no_b = branch(a_projected, (projection_b, "ReturnValue"))
# Both directions must find a complete path. A local nav ray also detects
# a wall/closed door when an alternate path exists around the seam.
start = projection_a, "ProjectedLocation"
end = projection_b, "ProjectedLocation"
forward = call(nav_api, "FindPathToLocationSynchronously", PathStart=start, PathEnd=end)
reverse = call(nav_api, "FindPathToLocationSynchronously", PathStart=end, PathEnd=start)
found = after(after(both, forward), reverse)
path_f, path_r = (forward, "ReturnValue"), (reverse, "ReturnValue")
found, missing = branch(found, crypt_bool("BooleanAND", A=valid(path_f), B=valid(path_r)))
ok_f = value(nav_path_api, "IsValid", self=path_f)
ok_r = value(nav_path_api, "IsValid", self=path_r)
full_f = crypt_bool("Not_PreBool", A=value(nav_path_api, "IsPartial", self=path_f))
full_r = crypt_bool("Not_PreBool", A=value(nav_path_api, "IsPartial", self=path_r))
paths_ok = crypt_bool("BooleanAND", A=crypt_bool("BooleanAND", A=ok_f, B=ok_r),
                      B=crypt_bool("BooleanAND", A=full_f, B=full_r))
full, partial = branch(found, paths_ok)
ray = call(nav_api, "NavigationRaycast", RayStart=start, RayEnd=end)
blocked, direct = branch(after(full, ray), (ray, "ReturnValue"))
check_status = read_item("CryptDoorPathStatus", idx)
world_text = value("KismetStringLibrary", "Conv_VectorToString", InVec=where)


def record_crypt_path(source, status, label):
    changed, _ = branch(source, crypt_bool("NotEqual_IntInt", A=check_status, B=str(status)))
    changed = crypt_set_item(changed, "CryptDoorPathStatus", idx, str(status))
    details = value("KismetStringLibrary", "Concat_StrStr", A=label + " ", B=world_text)
    floor1_save(floor1_record(changed, "CryptNavigation", details))


record_crypt_path(waiting, 1, "connector-pair-waiting")
record_crypt_path(join(no_a_or_b, no_a_b_projected, no_b), 2, "projection-failed")
record_crypt_path(join(missing, partial), 3, "projected-path-incomplete")
record_crypt_path(blocked, 4, "bidirectional-path-doorway-ray-blocked")
record_crypt_path(direct, 5, "bidirectional-path-doorway-ray-clear")

record_crypt_path(building, 6, "navigation-building-or-locked")






g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ProbeCryptGround")
probe, _ = branch(entry(), valid(get("Record")))
player = get("Traveler")
ground = value("Pawn", "GetMovementBaseActor", Pawn=player)
grounded, _ = branch(probe, valid(ground))
root_component = value("Actor", "K2_GetRootComponent", self=player)
capsule = value("Actor", "GetComponentByClass", self=player, ComponentClass="/Script/Engine.CapsuleComponent")
grounded, _ = branch(grounded, valid(capsule))
grounded, _ = branch(grounded, equal(capsule, root_component))
half_height = value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=capsule)
feet_offset = value(bool_api, "MakeVector", Z=crypt_bool("Multiply_DoubleDouble", A=half_height, B="-1"))
feet = value(bool_api, "Add_VectorVector", A=position(player), B=feet_offset)
projected = call(nav_api, "K2_ProjectPointToNavigation", Point=feet, QueryExtent="(X=30,Y=30,Z=35)")
free, building = branch(grounded, crypt_bool("Not_PreBool", A=value(nav_api, "IsNavigationBeingBuiltOrLocked")))
found, absent = branch(free, (projected, "ReturnValue"))
point = projected, "ProjectedLocation"
found, too_far = branch(found, crypt_near(feet, point, 40))
for route, status, label in ((found, 1, "ground-projected"), (join(absent, too_far), 2, "ground-projection-failed"),
                             (building, 3, "ground-recast-building")):
    changed, _ = branch(route, crypt_bool("NotEqual_IntInt", A=get("CryptPlayerNavStatus"), B=str(status)))
    changed = store(changed, "CryptPlayerNavStatus", str(status))
    site = point if status == 1 else feet
    world_text = value("KismetStringLibrary", "Conv_VectorToString", InVec=site)
    details = value("KismetStringLibrary", "Concat_StrStr", A=label + " ", B=world_text)
    floor1_save(floor1_record(changed, "CryptNavigation", details))


"""Capture bounded navigation and AI observations on the Hallways edge stairs."""
ai_controller = "/Script/AIModule.AIController"
ai_helper = "/Script/AIModule.AIBlueprintHelperLibrary"
blackboard_api = "/Script/AIModule.BlackboardComponent"
brain_api = "/Script/AIModule.BrainComponent"


def hallway_log(source, fields):
    text = ""
    for key, field in fields:
        label = value("KismetStringLibrary", "Concat_StrStr", A=" " + key + "=", B=field)
        text = value("KismetStringLibrary", "Concat_StrStr", A=text, B=label)
    return floor1_save(floor1_record(source, "CryptHallwayProbe", text))


def hallway_text(value_type, obj):
    conversion = {"object": ("KismetSystemLibrary", "GetPathName", "Object"),
                  "vector": ("KismetStringLibrary", "Conv_VectorToString", "InVec"),
                  "bool": ("KismetStringLibrary", "Conv_BoolToString", "InBool"),
                  "byte": ("KismetStringLibrary", "Conv_ByteToString", "InByte"),
                  "real": ("KismetStringLibrary", "Conv_DoubleToString", "InDouble")}
    api, method, name = conversion[value_type]
    return value(api, method, **{name: obj})


def hallway_feet(pawn):
    capsule = value("Actor", "GetComponentByClass", self=pawn, ComponentClass="/Script/Engine.CapsuleComponent")
    half = value("CapsuleComponent", "GetScaledCapsuleHalfHeight", self=capsule)
    offset = value(bool_api, "MakeVector", Z=crypt_bool("Multiply_DoubleDouble", A=half, B="-1"))
    return value(bool_api, "Add_VectorVector", A=position(pawn), B=offset), capsule


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ProbeCryptHallway")
site = crypt_vector(crypt_hallway_probe_center)
probe, _ = branch(entry(), crypt_near(position(get("Traveler")), site, 570))
probe, _ = branch(probe, valid(get("Record")))
probe, _ = branch(probe, crypt_bool("Less_IntInt", A=get("CryptHallwayProbes"), B="4"))
probe, _ = branch(probe, crypt_bool("GreaterEqual_DoubleDouble", A=now(), B=get("CryptHallwayNextProbe")))
probe = store(probe, "CryptHallwayNextProbe", crypt_bool("Add_DoubleDouble", A=now(), B="6.0"))
probe = store(probe, "CryptHallwayProbes", crypt_bool("Add_IntInt", A=get("CryptHallwayProbes"), B="1"))
probe = after(probe, g.add_set_member_variable_node("CryptHallwayPawn"))
probe = store(probe, "CryptHallwayDistance", "1200")
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=ai_controller)
loop = foreach(after(probe, scan), (scan, "OutActors"))
candidate = value("Controller", "K2_GetPawn", self=(loop, "Array Element"))
eligible, _ = branch((loop, "LoopBody"), valid(candidate))
cap = value("Actor", "GetComponentByClass", self=candidate, ComponentClass="/Script/Engine.CapsuleComponent")
eligible, _ = branch(eligible, valid(cap))
ground = value("Pawn", "GetMovementBaseActor", Pawn=candidate)
eligible, _ = branch(eligible, valid(ground))
distance = crypt_bool("Vector_Distance", V1=position(candidate), V2=position(get("Traveler")))
nearest, _ = branch(eligible, crypt_bool("Less_DoubleDouble", A=distance, B=get("CryptHallwayDistance")))
store(store(nearest, "CryptHallwayPawn", candidate), "CryptHallwayDistance", distance)
found, absent = branch((loop, "Completed"), valid(get("CryptHallwayPawn")))
after(found, call(manager_class, "RecordCryptHallway", Monster=get("CryptHallwayPawn")))
hallway_log(absent, (("time", hallway_text("real", now())), ("player", hallway_text("vector", position(get("Traveler")))),
                     ("monster", "no-grounded-pawn-within-1200")))

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RecordCryptHallway")
npc = entry()[0], "Monster"
player = get("Traveler")
controller = value(ai_helper, "GetAIController", ControlledActor=npc)
known, _ = branch(entry(), valid(controller))
nav_from, _ = hallway_feet(npc)
nav_to, player_capsule = hallway_feet(player)
known, _ = branch(known, valid(player_capsule))
brain = g.add_get_member_variable_node("BrainComponent", ai_controller)
wire(brain, "self", controller)
brain = brain, "BrainComponent"
blackboard = value(ai_helper, "GetBlackboard", Target=controller)


def hallway_target(name):
    key_name = value("KismetSystemLibrary", "MakeLiteralName", Value=name)
    return value(blackboard_api, "GetValueAsObject", self=blackboard, KeyName=key_name)


move = value(ai_controller, "GetMoveStatus", self=controller)
focus = value(ai_controller, "GetFocusActor", self=controller)
los = value("Controller", "LineOfSightTo", self=controller, Other=player)
fields = (("time", hallway_text("real", now())),
          ("playerFeet", hallway_text("vector", nav_to)),
          ("monster", hallway_text("object", npc)),
          ("monsterFeet", hallway_text("vector", nav_from)),
          ("distance", hallway_text("real", value(bool_api, "Vector_Distance", V1=nav_from, V2=nav_to))),
          ("move", hallway_text("byte", move)),
          ("movePartial", hallway_text("bool", value(ai_controller, "HasPartialPath", self=controller))),
          ("moveSegmentEnd", hallway_text("vector", value(ai_controller, "GetImmediateMoveDestination", self=controller))),
          ("controllerTick", hallway_text("bool", value("Actor", "IsActorTickEnabled", self=controller))),
          ("focusIsPlayer", hallway_text("bool", equal(focus, player))),
          ("lineOfSight", hallway_text("bool", los)))
full, missing = branch(known, crypt_bool("BooleanAND", A=valid(brain), B=valid(blackboard)))
hallway_log(missing, fields + (("result", "missing-brain-or-blackboard"),))
fields += (
    ("brainTick", hallway_text("bool", value("ActorComponent", "IsComponentTickEnabled", self=brain))),
    ("brainRunning", hallway_text("bool", value(brain_api, "IsRunning", self=brain))),
    ("brainPaused", hallway_text("bool", value(brain_api, "IsPaused", self=brain))),
    ("movementTick", hallway_text("bool", value("ActorComponent", "IsComponentTickEnabled",
                                                self=value("Pawn", "GetMovementComponent", self=npc)))),
    ("targetIsPlayer", hallway_text("bool", equal(hallway_target("TargetActor"), player))),
    ("candidateIsPlayer", hallway_text("bool", equal(hallway_target("CandidateActor"), player))),
)
on_recast, building = branch(full, crypt_bool("Not_PreBool", A=value(nav_api, "IsNavigationBeingBuiltOrLocked")))
hallway_log(building, fields + (("result", "recast-building"),))
start = call(nav_api, "K2_ProjectPointToNavigation", Point=nav_from, QueryExtent="(X=30,Y=30,Z=35)")
end = call(nav_api, "K2_ProjectPointToNavigation", Point=nav_to, QueryExtent="(X=30,Y=30,Z=35)")
loc_a, loc_b = (start, "ProjectedLocation"), (end, "ProjectedLocation")
ok_a = crypt_bool("BooleanAND", A=(start, "ReturnValue"), B=crypt_near(nav_from, loc_a, 40))
ok_b = crypt_bool("BooleanAND", A=(end, "ReturnValue"), B=crypt_near(nav_to, loc_b, 40))
ready, no_polygon = branch(on_recast, crypt_bool("BooleanAND", A=ok_a, B=ok_b))
fields += (("monsterOnNav", hallway_text("bool", ok_a)), ("playerOnNav", hallway_text("bool", ok_b)))
hallway_log(no_polygon, fields + (("result", "missing-foot-projection"),))
query = call(nav_api, "FindPathToLocationSynchronously", PathStart=loc_a, PathEnd=loc_b, PathfindingContext=controller)
path = query, "ReturnValue"
have_path, missing_path = branch(after(ready, query), valid(path))
hallway_log(missing_path, fields + (("result", "agent-no-path"),))
complete = crypt_bool("BooleanAND", A=value(nav_path_api, "IsValid", self=path),
                      B=crypt_bool("Not_PreBool", A=value(nav_path_api, "IsPartial", self=path)))
full_path, unfinished = branch(have_path, complete)
hallway_log(full_path, fields + (("result", "agent-complete-path"),
                                ("pathLength", hallway_text("real", value(nav_path_api, "GetPathLength", self=path)))))
hallway_log(unfinished, fields + (("result", "agent-invalid-or-partial-path"),))




# Inlined into the manager once the accepted transition and layout graphs are authored.

stair_class_path = ("/Game/DungeonCrawler/Props/Common/Trigger/DungeonExit/"
                    "BP_EscapeStair.BP_EscapeStair_C")


def stair_gate(source, requirement):
    return branch(source, requirement)[0]


def stair_time(source, field):
    return floor1_record(source, field, value("KismetStringLibrary", "Conv_DoubleToString", InDouble=now()))


def stair_path(source, field, obj):
    return floor1_record(source, field, value("KismetSystemLibrary", "GetPathName", Object=obj))


def component_is_box(box):
    return value("KismetStringLibrary", "EqualEqual_StrStr",
                 A=value("KismetSystemLibrary", "GetObjectName", Object=box), B="Box")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "UpdateCryptStairs")
active = stair_gate(stair_gate(entry(), get("CryptStarted")), phase(6))
active = stair_gate(active, value("Actor", "HasAuthority"))
clock_set, first_landing = branch(active,
    value("KismetMathLibrary", "Greater_DoubleDouble", A=get("CryptStairDeadline"), B="0.0"))
first_landing = store(first_landing, "CryptStairDeadline",
    value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="60.0"))
first_landing = stair_time(first_landing, "CryptStairClockStarted")

update_stairs = after(join(clock_set, first_landing),
                      call(L.generated_class(bp).get_path_name(), "UpdateCryptDownStairs"))
registered, initial = branch(update_stairs, valid(get("CryptStair")))
initial = stair_gate(initial, valid(get("CryptA")))
stair_level = value("LevelStreaming", "GetLoadedLevel", self=get("CryptA"))
initial = stair_gate(initial, valid(stair_level))
class_path = value("KismetSystemLibrary", "MakeSoftClassPath", PathString=stair_class_path)
class_ref = value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef", SoftClassPath=class_path)
load_class = call("KismetSystemLibrary", "LoadClassAsset_Blocking", AssetClass=class_ref)
initial = stair_gate(after(initial, load_class),
                    value("KismetSystemLibrary", "IsValidClass", Class=(load_class, "ReturnValue")))
initial = after(initial, call("KismetSystemLibrary", "SetClassPropertyByName", Object=current_manager(),
                            PropertyName="CryptStairClass", Value=(load_class, "ReturnValue")))
stair_actors = call("GameplayStatics", "GetAllActorsOfClass", ActorClass=get("CryptStairClass"))
loop = foreach(after(initial, stair_actors), (stair_actors, "OutActors"))
stair_actor = loop, "Array Element"
placed = stair_gate((loop, "LoopBody"), valid(stair_actor))
placed = stair_gate(placed, equal(value("Actor", "GetLevel", self=stair_actor), stair_level))
placed = stair_gate(placed, value("KismetStringLibrary", "StartsWith",
    SourceString=value("KismetSystemLibrary", "GetObjectName", Object=stair_actor),
    InPrefix="BP_FixedStairEscape_C"))
box = value("Actor", "GetComponentByClass", self=stair_actor, ComponentClass="/Script/Engine.BoxComponent")
placed = stair_gate(placed, valid(box))
placed = stair_gate(placed, component_is_box(box))
placed = after(placed, call("KismetSystemLibrary", "SetDoublePropertyByName",
                           Object=stair_actor, PropertyName="DelaySecToOpen", Value="86400.0"))
placed = store(store(placed, "CryptStair", stair_actor), "CryptStairBox", box)
placed = store(placed, "CryptStairOpeningRequested", "false")
stair_path(placed, "CryptStairPlaced", stair_actor)

scheduled = stair_gate(join(registered, (loop, "Completed")), valid(get("CryptStair")))
_, unscheduled = branch(scheduled, get("CryptStairOpeningRequested"))
remaining = value("KismetMathLibrary", "Subtract_DoubleDouble", A=get("CryptStairDeadline"), B=now())
timer = call("KismetSystemLibrary", "K2_SetTimer", Object=get("CryptStair"), FunctionName="OpenExit",
             Time=value("KismetMathLibrary", "FMax", A=remaining, B="0.001"), bLooping="false")
store(after(unscheduled, timer), "CryptStairOpeningRequested", "true")


def crypt_stair_player(contact):
    player = value("GameplayStatics", "GetPlayerCharacter", PlayerIndex="0")
    local_controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
    contact = stair_gate(contact, valid(player))
    contact = stair_gate(contact, equal(get("Traveler"), player))
    contact = stair_gate(contact, valid(local_controller))
    contact = stair_gate(contact, equal(get("OriginalController"), local_controller))
    contact = stair_gate(contact, equal(player, value("Controller", "K2_GetPawn", self=local_controller)))
    contact = stair_gate(contact, value("KismetMathLibrary", "Not_PreBool",
        A=value("Controller", "IsMoveInputIgnored", self=local_controller)))
    movement = value("Pawn", "GetMovementComponent", self=player)
    contact = stair_gate(contact, valid(movement))
    contact = stair_gate(contact, value("ActorComponent", "IsActive", self=movement))
    mesh = value("Actor", "GetComponentByClass", self=player, ComponentClass="/Script/Engine.SkeletalMeshComponent")
    contact = stair_gate(contact, valid(mesh))
    contact = stair_gate(contact, value("KismetMathLibrary", "Not_PreBool",
        A=value("SceneComponent", "IsSimulatingPhysics", self=mesh)))
    return contact, player


crypt_fixed_down_layers = ('/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Center/CenterTower/CenterTower_A', '/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Center/FourWayConnect/FourWayConnect_A', '/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Edge/Catacomb/Catacomb_A', '/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Center/CliffBridge/CliffBridge_A')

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


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptStairContact")

contact = after(entry(), call(L.generated_class(bp).get_path_name(), "UpdateCryptStairExitAttempt"))
contact = stair_gate(contact, get("CryptStairOpeningRequested"))
_, contact = branch(contact, get("CryptStairActivationPending"))
contact = stair_gate(contact, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                    A=now(), B=get("CryptStairDeadline")))
stair_actor = get("CryptStair")
stair_box = get("CryptStairBox")
contact = stair_gate(contact, valid(stair_actor))
contact = stair_gate(contact, valid(stair_box))
contact = stair_gate(contact, value("Actor", "HasAuthority", self=stair_actor))
# The stock parent sets DCCharacterOverlap in OpenExit and NoCollision when closed.
contact = stair_gate(contact, value("KismetMathLibrary", "EqualEqual_NameName",
    A=value("PrimitiveComponent", "GetCollisionProfileName", self=stair_box), B="DCCharacterOverlap"))
contact, player = crypt_stair_player(contact)
touching, outside = branch(contact, value("PrimitiveComponent", "IsOverlappingActor", self=stair_box, Other=player))
latched, _ = branch(outside, get("CryptEscapeStairTouchLatched"))
store(latched, "CryptEscapeStairTouchLatched", "false")
_, first_touch = branch(touching, get("CryptEscapeStairTouchLatched"))
_, first_touch = branch(first_touch, valid(get("CryptStairHelper")))
first_touch = store(first_touch, "CryptEscapeStairTouchLatched", "true")
after(first_touch, call(L.generated_class(bp).get_path_name(), "CreateCryptStairExit"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CreateCryptStairExit")
stair_actor = get("CryptStair")
stair_box = get("CryptStairBox")
stair_level = value("Actor", "GetLevel", self=stair_actor)
class_path = spawner_class.get_path_name()
stair_transform = value("Actor", "GetTransform", self=stair_actor)
design_path = "/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape"
props_path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString=design_path)
props = value("KismetSystemLibrary", "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=props_path)
props_id = value("KismetSystemLibrary", "GetPrimaryAssetIdFromSoftObjectReference", SoftObjectReference=props)
spawning = stair_gate(entry(), value("KismetSystemLibrary", "IsValidPrimaryAssetId", PrimaryAssetId=props_id))
begin = call("GameplayStatics", "BeginDeferredActorSpawnFromClass", ActorClass=class_path,
             SpawnTransform=stair_transform, CollisionHandlingOverride="AlwaysSpawn", Owner=stair_actor)
pending_spawner = begin, "ReturnValue"
spawning = stair_gate(after(spawning, begin), valid(pending_spawner))
finish = call("GameplayStatics", "FinishSpawningActor", Actor=pending_spawner, SpawnTransform=stair_transform)
spawner = finish, "ReturnValue"
spawning, failed = branch(after(spawning, finish), valid(spawner))
after(failed, call("Actor", "K2_DestroyActor", self=pending_spawner))
spawning, wrong_level = branch(spawning, equal(value("Actor", "GetLevel", self=spawner), stair_level))
spawning, typed_spawner = cargo_chest_cast(spawning, spawner, spawner_class)
native_spawn = call(class_path, "SpawnProps", self=typed_spawner, InPropsData=props, bInPreview="false")
gate = native_spawn, "ReturnValue"
spawning, no_gate = branch(after(spawning, native_spawn), valid(gate))
spawning, bad_gate_level = branch(spawning, equal(value("Actor", "GetLevel", self=gate), stair_level))
gate_class = value("GameplayStatics", "GetObjectClass", Object=gate)
spawning, wrong_gate = branch(spawning, value("KismetStringLibrary", "EqualEqual_StrStr",
    A=value("KismetSystemLibrary", "GetClassDisplayName", Class=gate_class), B="BP_PedestalPortalScrollEscape_C"))
gate_box = value("Actor", "GetComponentByClass", self=gate, ComponentClass="/Script/Engine.BoxComponent")
helper_asc = value("/Script/GameplayAbilities.AbilitySystemBlueprintLibrary", "GetAbilitySystemComponent", Actor=gate)
spawning, no_asc = branch(spawning, valid(helper_asc))
spawning, no_box = branch(spawning, valid(gate_box))
spawning, wrong_box = branch(spawning, component_is_box(gate_box))
destroy = after(join(bad_gate_level, wrong_gate, no_asc, no_box, wrong_box), call("Actor", "K2_DestroyActor", self=gate))
after(join(wrong_level, (typed_spawner[0], "CastFailed"), no_gate, destroy),
      call("Actor", "K2_DestroyActor", self=spawner))

# Hide just this helper. Its stock Pedestal Box uses the exact orientation, scale
# and extent of the placed stair Box. PortalOpen enables the native overlap
# consumer that already handles eligibility, fade, inventory and lobby travel.
spawning = after(spawning, call("Actor", "SetActorHiddenInGame", self=gate, bNewHidden="true"))
spawning = after(spawning, call("PrimitiveComponent", "SetCollisionProfileName", self=gate_box,
                                InCollisionProfileName="NoCollision", bUpdateOverlaps="true"))
spawning = after(spawning, call("SceneComponent", "K2_SetWorldTransform", self=gate_box,
    NewTransform=value("SceneComponent", "K2_GetComponentToWorld", self=stair_box), bTeleport="true"))
spawning = after(spawning, call("BoxComponent", "SetBoxExtent", self=gate_box,
    InBoxExtent=value("BoxComponent", "GetUnscaledBoxExtent", self=stair_box), bUpdateOverlaps="false"))

spawning = store(spawning, "CryptStairHelper", gate)
spawning = store(spawning, "CryptStairHelperSpawner", spawner)
spawning = store(spawning, "CryptStairHelperArmed", "false")
spawning = store(spawning, "CryptStairHelperArmAfter",
                 value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.05"))
spawning = store(spawning, "CryptStairAttemptUntil",
                 value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="2.0"))
spawning = store(spawning, "CryptStairActivationPending", "true")
spawning = stair_time(spawning, "CryptStairTouched")
spawning = stair_path(spawning, "CryptStairExit", gate)
saved, unsaved = floor1_save(spawning)
after(join(saved, unsaved), call("KismetSystemLibrary", "K2_SetTimer", Object=gate,
                              FunctionName="PortalOpen", Time="0.001", bLooping="false"))


crypt_actor_defaults = {'/Game/DungeonCrawler/Characters/Monster/DeathSkull/BP_DeathSkull_Elite.BP_DeathSkull_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/DeathSkull/Animations/ABP_DeathSkull.ABP_DeathSkull_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/DeathSkull/Meshes/SK_DeathSkull.SK_DeathSkull'}, '/Game/DungeonCrawler/Characters/Monster/DeathSkull/BP_DeathSkull_Nightmare.BP_DeathSkull_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/DeathSkull/Animations/ABP_DeathSkull.ABP_DeathSkull_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/DeathSkull/Meshes/SK_DeathSkull.SK_DeathSkull'}, '/Game/DungeonCrawler/Characters/Monster/GhostKing/BP_GhostKing_Elite.BP_GhostKing_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/GhostKing/Animations/ABP_GhostKing.ABP_GhostKing_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/GhostKing/SkeletalMeshes/SK_GhostKing_Shaped.SK_GhostKing_Shaped'}, '/Game/DungeonCrawler/Characters/Monster/GiantDragonFly/BP_GiantDragonfly_Elite.BP_GiantDragonfly_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/GiantDragonFly/Animations/ABP_GiantDragonfly.ABP_GiantDragonfly_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/GiantDragonFly/Mesh/SK_Mosquito_Vampire_Elite.SK_Mosquito_Vampire_Elite'}, '/Game/DungeonCrawler/Characters/Monster/GiantDragonFly/BP_GiantDragonfly_Nightmare.BP_GiantDragonfly_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/GiantDragonFly/Animations/ABP_GiantDragonfly.ABP_GiantDragonfly_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/GiantDragonFly/Mesh/SK_Mosquito_Vampire.SK_Mosquito_Vampire'}, '/Game/DungeonCrawler/Characters/Monster/Lich/BP_Lich_Elite.BP_Lich_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Lich/Animations/ABP_Lich.ABP_Lich_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Lich/Mesh/SK_Lich.SK_Lich'}, '/Game/DungeonCrawler/Characters/Monster/Mimic/Blueprint_Large/BP_Mimic_Large_Simple_Elite.BP_Mimic_Large_Simple_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Mimic/Animations/Mimic_Large/ABP_Mimic_Large.ABP_Mimic_Large_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Mimic/Models/Mimic_Large/SK_MimicSimpleLarge_Elite.SK_MimicSimpleLarge_Elite'}, '/Game/DungeonCrawler/Characters/Monster/Mimic/Blueprint_Medium/BP_Mimic_Medium_Simple_Common.BP_Mimic_Medium_Simple_Common_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Mimic/Animations/Mimic_Medium/ABP_Mimic_Medium.ABP_Mimic_Medium_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Mimic/Models/Mimic_Medium/SK_MimicSimpleMedium.SK_MimicSimpleMedium'}, '/Game/DungeonCrawler/Characters/Monster/Mimic/Blueprint_Small/BP_Mimic_Small_Simple_Elite.BP_Mimic_Small_Simple_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Mimic/Animations/Mimic_Small/ABP_Mimic_Small.ABP_Mimic_Small_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Mimic/Models/Mimic_Small/SK_MimicSimpleSmall_Elite.SK_MimicSimpleSmall_Elite'}, '/Game/DungeonCrawler/Characters/Monster/Mummy/BP_Mummy_Elite.BP_Mummy_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Mummy/Animations/ABP_Mummy.ABP_Mummy_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Mummy/Mesh/SK_Mummy.SK_Mummy'}, '/Game/DungeonCrawler/Characters/Monster/Mummy/BP_Mummy_Nightmare.BP_Mummy_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Mummy/Animations/ABP_Mummy.ABP_Mummy_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Mummy/Mesh/SK_Mummy.SK_Mummy'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonArcher/BP_SkeletonArcher_Elite.BP_SkeletonArcher_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonArcher/Animations/ABP_SkeletonArcher.ABP_SkeletonArcher_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonArcher/Meshes/SK_Skeleton_Archer.SK_Skeleton_Archer'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonArcher/BP_SkeletonArcher_Nightmare.BP_SkeletonArcher_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonArcher/Animations/ABP_SkeletonArcher.ABP_SkeletonArcher_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonArcher/Meshes/SK_Skeleton_Archer.SK_Skeleton_Archer'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonAxeman/BP_SkeletonAxeman_Elite.BP_SkeletonAxeman_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonAxeman/Animations/ABP_SkeletonAxeman_Edited.ABP_SkeletonAxeman_Edited_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonAxeman/Meshes/SK_SkeletonAxeman.SK_SkeletonAxeman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonAxeman/BP_SkeletonAxeman_Nightmare.BP_SkeletonAxeman_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonAxeman/Animations/ABP_SkeletonAxeman_Edited.ABP_SkeletonAxeman_Edited_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonAxeman/Meshes/SK_SkeletonAxeman.SK_SkeletonAxeman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonChampion/BP_SkeletonChampion_Elite.BP_SkeletonChampion_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonChampion/Animation/ABP_SkeletonChampion.ABP_SkeletonChampion_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonChampion/Mesh/SK_Skeleton_Champion.SK_Skeleton_Champion'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonChampion/BP_SkeletonChampion_Nightmare.BP_SkeletonChampion_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonChampion/Animation/ABP_SkeletonChampion.ABP_SkeletonChampion_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonChampion/Mesh/SK_Skeleton_Champion.SK_Skeleton_Champion'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonCrossbowman/BP_SkeletonCrossbowman_Elite.BP_SkeletonCrossbowman_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonCrossbowman/Animations/ABP_SkeletonCrossbowman.ABP_SkeletonCrossbowman_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonCrossbowman/Meshes/SK_Skeleton_Crossbowman.SK_Skeleton_Crossbowman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonCrossbowman/BP_SkeletonCrossbowman_Nightmare.BP_SkeletonCrossbowman_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonCrossbowman/Animations/ABP_SkeletonCrossbowman.ABP_SkeletonCrossbowman_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonCrossbowman/Meshes/SK_Skeleton_Crossbowman.SK_Skeleton_Crossbowman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/BP_SkeletonFootmanFromFakeDeath_Elite.BP_SkeletonFootmanFromFakeDeath_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/Animations/ABP_SkeletonFootmanFromFakeDeath.ABP_SkeletonFootmanFromFakeDeath_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/Meshes/SK_SkeletonFootman.SK_SkeletonFootman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/BP_SkeletonFootmanFromFakeDeath_Nightmare.BP_SkeletonFootmanFromFakeDeath_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/Animations/ABP_SkeletonFootmanFromFakeDeath.ABP_SkeletonFootmanFromFakeDeath_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/Meshes/SK_SkeletonFootman.SK_SkeletonFootman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/BP_skeletonFootmanFromFakeDeath_Unique.BP_skeletonFootmanFromFakeDeath_Unique_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/Animations/ABP_SkeletonFootmanFromFakeDeath.ABP_SkeletonFootmanFromFakeDeath_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/UniqueSkeletonFootman/Mesh/SK_UniqueSkeletonFootman.SK_UniqueSkeletonFootman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/BP_SkeletonGuardmanFromFakeDeath_Elite.BP_SkeletonGuardmanFromFakeDeath_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/ABP_SkeletonGuardmanFromFakeDeath.ABP_SkeletonGuardmanFromFakeDeath_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Meshes/SK_SkeletonGuardman.SK_SkeletonGuardman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/BP_SkeletonGuardmanFromFakeDeath_Nightmare.BP_SkeletonGuardmanFromFakeDeath_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Animations/ABP_SkeletonGuardmanFromFakeDeath.ABP_SkeletonGuardmanFromFakeDeath_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonGuardman/Meshes/SK_SkeletonGuardman.SK_SkeletonGuardman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonMage/BP_SkeletonMage_Elite.BP_SkeletonMage_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonMage/Animations/ABP_SkeletonMage.ABP_SkeletonMage_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonMage/Mesh/SK_SkeletonMage.SK_SkeletonMage'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonMage/BP_SkeletonMage_Nightmare.BP_SkeletonMage_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonMage/Animations/ABP_SkeletonMage.ABP_SkeletonMage_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonMage/Mesh/SK_SkeletonMage.SK_SkeletonMage'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSpearman/BP_SkeletonSpearman_Elite.BP_SkeletonSpearman_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSpearman/Animations/ABP_SkeletonSpearman.ABP_SkeletonSpearman_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSpearman/Meshes/SK_Skeletonspearman.SK_Skeletonspearman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSpearman/BP_SkeletonSpearman_Nightmare.BP_SkeletonSpearman_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSpearman/Animations/ABP_SkeletonSpearman.ABP_SkeletonSpearman_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSpearman/Meshes/SK_Skeletonspearman.SK_Skeletonspearman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSwordman/BP_SkeletonSwordman_Elite.BP_SkeletonSwordman_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSwordman/Animations/ABP_SkeletonSwordman.ABP_SkeletonSwordman_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSwordman/Meshes/SK_Skeletonswordman.SK_Skeletonswordman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSwordman/BP_SkeletonSwordman_Nightmare.BP_SkeletonSwordman_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSwordman/Animations/ABP_SkeletonSwordman.ABP_SkeletonSwordman_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonSwordman/Meshes/SK_Skeletonswordman.SK_Skeletonswordman'}, '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonWarlord/BP_SkeletonWarlord_Elite.BP_SkeletonWarlord_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonWarlord/Animation/ABP_SkeletonWarlord.ABP_SkeletonWarlord_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonWarlord/Mesh/SK_Skeleton_Warlord.SK_Skeleton_Warlord'}, '/Game/DungeonCrawler/Characters/Monster/Spidermummy/BP_SpiderMummy_Elite.BP_SpiderMummy_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Spidermummy/Animation/ABP_Spider_Mummy.ABP_Spider_Mummy_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Spidermummy/Mesh/Sk_Spider_mummy.Sk_Spider_mummy'}, '/Game/DungeonCrawler/Characters/Monster/Spidermummy/BP_SpiderMummy_Nightmare.BP_SpiderMummy_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Spidermummy/Animation/ABP_Spider_Mummy.ABP_Spider_Mummy_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Spidermummy/Mesh/Sk_Spider_mummy.Sk_Spider_mummy'}, '/Game/DungeonCrawler/Characters/Monster/Wraith/BP_Wraith_Elite.BP_Wraith_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Wraith/Animations/ABP_Wraith.ABP_Wraith_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Wraith/Meshes/SK_Wraith_Scythe.SK_Wraith_Scythe'}, '/Game/DungeonCrawler/Characters/Monster/Wraith/BP_Wraith_Nightmare.BP_Wraith_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Wraith/Animations/ABP_Wraith.ABP_Wraith_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Wraith/Meshes/SK_Wraith_Scythe.SK_Wraith_Scythe'}, '/Game/DungeonCrawler/Characters/Monster/Zombie/Zombie/BP_Zombie_Elite.BP_Zombie_Elite_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Zombie/Zombie/Animation/ABP_Zombie.ABP_Zombie_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Zombie/Zombie/Meshes/SK_Zombie_1.SK_Zombie_1'}, '/Game/DungeonCrawler/Characters/Monster/Zombie/Zombie/BP_Zombie_Nightmare.BP_Zombie_Nightmare_C': {'anim': '/Game/DungeonCrawler/Characters/Monster/Zombie/Zombie/Animation/ABP_Zombie.ABP_Zombie_C', 'mesh': '/Game/DungeonCrawler/Characters/Monster/Zombie/Zombie/Meshes/SK_Zombie_1.SK_Zombie_1'}, '/Game/DungeonCrawler/Characters/Npc/Expressman/BP_Expressman.BP_Expressman_C': {'anim': '/Game/DungeonCrawler/Characters/Npc/Expressman/Animations/ABP_Expressman.ABP_Expressman_C', 'mesh': '/Game/DungeonCrawler/Characters/Npc/Expressman/Meshes/SK_Expressman.SK_Expressman'}, '/Game/DungeonCrawler/Characters/Npc/Expressman/BP_ExpressmanOtto.BP_ExpressmanOtto_C': {'anim': '/Game/DungeonCrawler/Characters/Npc/Expressman/Animations/ABP_ExpressmanOtto.ABP_ExpressmanOtto_C', 'mesh': '/Game/DungeonCrawler/Characters/Npc/Expressman/Meshes/SK_ExpressmanOtto.SK_ExpressmanOtto'}, '/Game/DungeonCrawler/Characters/Npc/GoblinSmuggler/BP_GoblinSmuggler.BP_GoblinSmuggler_C': {'anim': '/Game/DungeonCrawler/Characters/Npc/GoblinSmuggler/Animations/ABP_GoblinSmuggler.ABP_GoblinSmuggler_C', 'mesh': '/Game/DungeonCrawler/Characters/Npc/GoblinSmuggler/Meshes/SK_GoblinSmuggler.SK_GoblinSmuggler'}}

g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "ObserveCryptMonster")


def crypt_actor_field(line, label, text):
    prefix = value("KismetStringLibrary", "Concat_StrStr", A=line, B=" | " + label + "=")
    return value("KismetStringLibrary", "Concat_StrStr", A=prefix, B=text)


def crypt_class_name(cls):
    return value("KismetSystemLibrary", "GetClassDisplayName", Class=cls)


def crypt_actor_class(obj):
    return value("GameplayStatics", "GetObjectClass", Object=obj)


def crypt_actor_contains(field, key):
    return value("KismetArrayLibrary", "Array_Contains", TargetArray=get(field), ItemToFind=key)


def crypt_mesh_property(mesh, name):
    node = g.add_get_member_variable_node(name, "/Script/Engine.SkeletalMeshComponent")
    assert node, name
    wire(node, "self", mesh)
    return node, name


probe, _ = branch(entry(), valid(get("Record")))
probe, _ = branch(probe, valid(get("Traveler")))

def crypt_actor_probe_budget(source):
    room, crypt = branch(source, phase(14))
    room, _ = branch(room, value("KismetMathLibrary", "Less_IntInt",
                               A=get("CryptTransitActorProbeCount"), B="48"))
    crypt, _ = branch(crypt, value("KismetMathLibrary", "Less_IntInt",
                                  A=get("CryptActorProbeCount"), B="160"))
    return join(room, crypt)



probe, _ = branch(probe, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                              A=now(), B=get("CryptActorProbeTime")))
probe = store(probe, "CryptActorProbeTime",
              value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.5"))
probe = store(probe, "CryptActorSamplesChanged", "false")
characters = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Character")
loop, body, actor = floor1_loop(after(probe, characters), (characters, "OutActors"))
body, _ = branch(body, valid(actor))
_, body = branch(body, equal(actor, get("Traveler")))
distance = value("Actor", "GetDistanceTo", self=actor, OtherActor=get("Traveler"))
body, _ = branch(body, value("KismetMathLibrary", "Less_DoubleDouble", A=distance, B="1650"))
level = value("Actor", "GetLevel", self=actor)
crypt_scope, room_scope = branch(body, phase(6))
native_level = value("KismetStringLibrary", "StartsWith",
    SourceString=hallway_text("object", level),
    InPrefix="/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/")
persistent_level = equal(level, value("Actor", "GetLevel", self=get("Traveler")))
crypt_scope, _ = branch(crypt_scope, crypt_bool("BooleanOR", A=native_level, B=persistent_level))
room_scope, _ = branch(room_scope, phase(14))
room_scope, _ = branch(room_scope, valid(get("CryptTransitRoom")))
room_scope, _ = branch(room_scope, value("LevelStreaming", "IsLevelVisible", self=get("CryptTransitRoom")))
body = join(crypt_scope, room_scope)
character = actor
body = after(body, call(manager_class, "RestoreStreamedActorAnimation", Character=character))
mesh_node = g.add_get_member_variable_node("Mesh", "/Script/Engine.Character")
wire(mesh_node, "self", character)
mesh = mesh_node, "Mesh"
body, _ = branch(body, valid(mesh))
actor_path = hallway_text("object", actor)
anim = value("SkeletalMeshComponent", "GetAnimInstance", self=mesh)
montage = value("Character", "GetCurrentMontage", self=character)
asset = value("SkeletalMeshComponent", "GetSkeletalMeshAsset", self=mesh)
controller = value("Pawn", "GetController", self=character)
configured = crypt_mesh_property(mesh, "AnimClass")
mesh_tick = value("ActorComponent", "IsComponentTickEnabled", self=mesh)

signature = actor_path
for label, text in (
    ("class", crypt_class_name(crypt_actor_class(actor))),
    ("level", hallway_text("object", level)),
    ("owner", hallway_text("object", value("Actor", "GetOwner", self=actor))),
    ("mesh", hallway_text("object", asset)),
    ("configuredAnimClass", crypt_class_name(configured)),
    ("animClass", crypt_class_name(crypt_actor_class(anim))),
    ("montage", hallway_text("object", montage)),
    ("controllerClass", crypt_class_name(crypt_actor_class(controller))),
    ("actorTick", hallway_text("bool", value("Actor", "IsActorTickEnabled", self=actor))),
    ("meshTick", hallway_text("bool", mesh_tick)),
):
    signature = crypt_actor_field(signature, label, text)

within_budget = crypt_actor_probe_budget(body)
_, fresh = branch(within_budget, crypt_actor_contains("SeenMonsterAnimations", signature))
fresh = append(fresh, "SeenMonsterAnimations", signature)
sample = crypt_actor_field(signature, "time", hallway_text("real", now()))
sample = crypt_actor_field(sample, "location", hallway_text("vector", position(actor)))
fresh = store(floor1_record(fresh, "CryptMonsterAppearance", sample), "CryptActorSamplesChanged", "true")
room, crypt = branch(fresh, phase(14))
for source, field in ((room, "CryptTransitActorProbeCount"), (crypt, "CryptActorProbeCount")):
    store(source, field, value("KismetMathLibrary", "Add_IntInt", A=get(field), B="1"))

changed, _ = branch((loop, "Completed"), get("CryptActorSamplesChanged"))
floor1_save(changed)







def crypt_soft_class_name(cls):
    path = value("KismetSystemLibrary", "GetSoftClassPath", Class=cls)
    return call("KismetSystemLibrary", "BreakSoftClassPath", InSoftClassPath=path), "PathString"


def crypt_animation_data(items):
    return value("KismetStringLibrary", "ParseIntoArray", SourceString=";".join(items), Delimiter=";")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RestoreStreamedActorAnimation")
character = entry()[0], "Character"
actor_path = hallway_text("object", character)
source, _ = branch(entry(), value("Actor", "HasAuthority", self=character))
_, source = branch(source, crypt_actor_contains("CryptActorAnimationAttempts", actor_path))
# Only modify actors belonging to the proper native layer. Nearby actors with
# another outer remain visible in the observation above.
room, crypt = branch(source, phase(14))
crypt, _ = branch(crypt, value("KismetStringLibrary", "StartsWith",
    SourceString=hallway_text("object", value("Actor", "GetLevel", self=character)),
    InPrefix="/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/"))
room, _ = branch(room, equal(value("Actor", "GetLevel", self=character),
                      value("LevelStreaming", "GetLoadedLevel", self=get("CryptTransitRoom"))))
source = join(room, crypt)
mesh_node = g.add_get_member_variable_node("Mesh", "/Script/Engine.Character")
wire(mesh_node, "self", character)
mesh = mesh_node, "Mesh"
source, _ = branch(source, valid(mesh))
source, _ = branch(source, value("ActorComponent", "IsComponentTickEnabled", self=mesh))
source, _ = branch(source, crypt_mesh_property(mesh, "bEnableAnimation"))
mode = value("SkeletalMeshComponent", "GetAnimationMode", self=mesh)
source, _ = branch(source, value("KismetMathLibrary", "EqualEqual_ByteByte", A=mode, B="0"))
anim = value("SkeletalMeshComponent", "GetAnimInstance", self=mesh)
source, _ = branch(source, valid(anim))
_, source = branch(source, valid(value("Character", "GetCurrentMontage", self=character)))

live = crypt_soft_class_name(crypt_actor_class(anim))
configured = crypt_soft_class_name(crypt_mesh_property(mesh, "AnimClass"))
source, _ = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=live, B=configured))
cached, prepare = branch(source, crypt_bool("Greater_IntInt", A=floor1_count("CryptNativeRoleMesh"), B="0"))
for field, strings in (
    ("CryptNativeAnimations", sorted({row["anim"] for row in crypt_actor_defaults.values()})),
    ("CryptNativeMeshPairs", sorted({row["anim"] + " | mesh=" + row["mesh"] for row in crypt_actor_defaults.values()})),
    ("CryptNativeRoleMesh", [cls + " | mesh=" + row["mesh"] for cls, row in crypt_actor_defaults.items()]),
    ("CryptNativeRoleAnimation", [row["anim"] for row in crypt_actor_defaults.values()]),
):
    prepare = store(prepare, field, crypt_animation_data(strings))
source = join(cached, prepare)
source, _ = branch(source, value("KismetArrayLibrary", "Array_Contains",
                                TargetArray=get("CryptNativeAnimations"), ItemToFind=live))

asset = value("SkeletalMeshComponent", "GetSkeletalMeshAsset", self=mesh)
mesh_path = hallway_text("object", asset)
# A shared mesh can legitimately use several animation blueprints, including
# wake-up or grade variants. Leave the known pair alone.
pair = crypt_actor_field(live, "mesh", mesh_path)
_, source = branch(source, value("KismetArrayLibrary", "Array_Contains",
                                TargetArray=get("CryptNativeMeshPairs"), ItemToFind=pair))
actor_class = crypt_soft_class_name(crypt_actor_class(character))
key = crypt_actor_field(actor_class, "mesh", mesh_path)
index = value("KismetArrayLibrary", "Array_Find", TargetArray=get("CryptNativeRoleMesh"), ItemToFind=key)
source, _ = branch(source, value("KismetMathLibrary", "GreaterEqual_IntInt", A=index, B="0"))
expected = call("KismetArrayLibrary", "Array_Get", TargetArray=get("CryptNativeRoleAnimation"), Index=index), "Item"
_, source = branch(source, value("KismetStringLibrary", "EqualEqual_StrStr", A=live, B=expected))

source = append(source, "CryptActorAnimationAttempts", actor_path)
change = call("KismetSystemLibrary", "LoadClassAsset_Blocking",
              AssetClass=value("KismetSystemLibrary", "Conv_SoftClassPathToSoftClassRef",
                               SoftClassPath=value("KismetSystemLibrary", "MakeSoftClassPath", PathString=expected)))
loaded, _ = branch(after(source, change), value("KismetSystemLibrary", "IsValidClass", Class=(change, "ReturnValue")))
# Snapshot before mutating the mesh, as pure animation lookups would otherwise
# report the new class on both sides of the event.
detail = crypt_actor_field(actor_path, "previousAnimClass", live)
detail = crypt_actor_field(detail, "expectedAnimClass", expected)
loaded = floor1_record(loaded, "CryptActorAnimationRepairRequested", detail)
changed = after(loaded, call("SkeletalMeshComponent", "SetAnimInstanceClass", self=mesh,
                            NewClass=(change, "ReturnValue")))
actual = crypt_soft_class_name(crypt_actor_class(anim))
detail = crypt_actor_field(actor_path, "actualAnimClass", actual)
changed = floor1_record(changed, "CryptActorAnimationAfterRepair", detail)
store(changed, "CryptActorSamplesChanged", "true")

# Inlined into the existing local manager after the accepted Crypt graph.

def crypt_transit_identity(source):
    """Find the same possessed pawn, controller and player state as on entry."""
    traveler = value("GameplayStatics", "GetPlayerPawn", PlayerIndex="0")
    player_controller = value("GameplayStatics", "GetPlayerController", PlayerIndex="0")
    player_state = g.add_get_member_variable_node("PlayerState", "/Script/Engine.Pawn")
    wire(player_state, "self", traveler)
    mismatches = []
    for guard in (
        valid(traveler),
        equal(get("Traveler"), traveler),
        valid(player_controller),
        equal(get("OriginalController"), player_controller),
        equal(traveler, value("Controller", "K2_GetPawn", self=player_controller)),
        equal(get("OriginalPlayerState"), (player_state, "PlayerState")),
    ):
        source, mismatch = branch(source, guard)
        mismatches.append(mismatch)
    return source, join(*mismatches)


def crypt_transit_level():
    return value("LevelStreaming", "GetLoadedLevel", self=get("CryptTransitRoom"))


def crypt_transit_owner(actor):
    return equal(value("Actor", "GetLevel", self=actor), crypt_transit_level())


def crypt_transit_note(source, field, text):
    source, no_record = branch(source, valid(get("Record")))
    saved, unsaved = floor1_save(floor1_record(source, field, text))
    return join(saved, unsaved, no_record)


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EnterCryptTransit")
request, _ = branch(entry(), phase(6))
request, _ = branch(request, get("CryptStarted"))
request, _ = branch(request, value("Actor", "HasAuthority"))
request, _ = crypt_transit_identity(request)
request = store(request, "Phase", "12")
request = store(request, "CryptTransitLoadBy",
                value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="15"))
request = store(request, "CryptTransitNextProbe", "0")
load = call("LevelStreamingDynamic", "LoadLevelInstance",
            LevelName='/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Inferno_DownRooms', Location='(X=600000,Y=0,Z=0)')
request = store(after(request, load), "CryptTransitRoom", (load, "ReturnValue"))
accepted, refused = branch(request, (load, "bOutSuccess"))
accepted, invalid = branch(accepted, valid(get("CryptTransitRoom")))
crypt_transit_note(accepted, "CryptTransitRequested", '/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Inferno_DownRooms')
after(join(refused, invalid), call(manager_class, "AbortCryptTransit"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "FindCryptTransitSpawn")
source, _ = branch(entry(), phase(12))
source, wrong_player = crypt_transit_identity(source)
expired, source = branch(source, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                       A=now(), B=get("CryptTransitLoadBy")))
source, missing = branch(source, valid(get("CryptTransitRoom")))
after(join(wrong_player, expired, missing), call(manager_class, "AbortCryptTransit"))
source, _ = branch(source, value("LevelStreaming", "IsLevelVisible", self=get("CryptTransitRoom")))
source, _ = branch(source, valid(crypt_transit_level()))
source, _ = branch(source, value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                 A=now(), B=get("CryptTransitNextProbe")))
source = store(source, "CryptTransitNextProbe",
               value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="0.25"))
scan = call("GameplayStatics", "GetAllActorsOfClass", ActorClass="/Script/Engine.Actor")
markers = g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
wire(markers, "Array", (scan, "OutActors"))
after(after(source, scan), markers, "Exec")
marker = markers, "Array Element"
candidate, _ = branch((markers, "LoopBody"), valid(marker))
candidate, _ = branch(candidate, crypt_transit_owner(marker))
marker_class = value("GameplayStatics", "GetObjectClass", Object=marker)
candidate, _ = branch(candidate, value("KismetStringLibrary", "EqualEqual_StrStr", B="DCPlayerDown",
    A=value("KismetSystemLibrary", "GetClassDisplayName", Class=marker_class)))
destination = position(marker)
probe = call("KismetSystemLibrary", "LineTraceSingle",
    Start=value("KismetMathLibrary", "Add_VectorVector", A=destination, B="(X=0,Y=0,Z=40)"),
    End=value("KismetMathLibrary", "Add_VectorVector", A=destination, B="(X=0,Y=0,Z=-250)"),
    TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true")
candidate, _ = branch(after(candidate, probe), (probe, "ReturnValue"))
hit = call("GameplayStatics", "BreakHitResult", Hit=(probe, "OutHit"))
candidate, _ = branch(candidate, crypt_transit_owner((hit, "HitActor")))
candidate = store(candidate, "CryptTransitReturn", position(get("Traveler")))
candidate = store(candidate, "CryptTransitFacing",
                  value("Controller", "GetControlRotation", self=get("OriginalController")))
facing = rotation(marker)
jump = teleport(destination, facing)
landed, _ = branch(after(candidate, jump), (jump, "ReturnValue"))
landed = store(landed, "Phase", "13")
landed = store(landed, "CryptTransitLandBy",
               value("KismetMathLibrary", "Add_DoubleDouble", A=now(), B="3"))
landed = after(landed, call("Controller", "SetControlRotation", self=get("OriginalController"), NewRotation=facing))
after(landed, markers, "Break")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckCryptTransitLanding")
source, _ = branch(entry(), phase(13))
source, _ = crypt_transit_identity(source)
base = value("Pawn", "GetMovementBaseActor", Pawn=get("Traveler"))
based, airborne = branch(source, valid(base))
grounded, other_floor = branch(based, crypt_transit_owner(base))
grounded = store(grounded, "Phase", "14")
package = value("LevelStreaming", "GetWorldAssetPackageFName", self=get("CryptTransitRoom"))
grounded = crypt_transit_note(grounded, "CryptTransitLanded",
    value("KismetStringLibrary", "Conv_NameToString", InName=package))
grounded = after(grounded, call(manager_class, "CloseCryptMaps"))
grounded = after(grounded, call(manager_class, "HideRoomMaps"))
grounded = after(grounded, call(manager_class, "ReleaseCryptNeighbors"))
for layer in ("CryptA", "CryptD", "CryptS"):
    grounded = release(grounded, layer)
    grounded = after(grounded, g.add_set_member_variable_node(layer))
after(grounded, call(manager_class, "StartCryptTransitCourier"))

# Keep both areas resident until a failed transfer can put the same pawn back.
late, _ = branch(join(airborne, other_floor), value("KismetMathLibrary", "GreaterEqual_DoubleDouble",
                                                  A=now(), B=get("CryptTransitLandBy")))
return_to_crypt = teleport(get("CryptTransitReturn"), get("CryptTransitFacing"))
returned, _ = branch(after(late, return_to_crypt), (return_to_crypt, "ReturnValue"))
returned = after(returned, call("Controller", "SetControlRotation",
    self=get("OriginalController"), NewRotation=get("CryptTransitFacing")))
after(returned, call(manager_class, "AbortCryptTransit"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "AbortCryptTransit")
source = store(entry(), "Phase", "15")
handle = get("CryptTransitRoom")
retire, absent = branch(source, valid(handle))
retire = after(retire, call(manager_class, "RetireCryptLayer", Stream=handle))
crypt_transit_note(join(retire, absent), "CryptTransitAborted", '/Game/DungeonCrawler/Maps/Dungeon/Modules/Inferno/Inferno_DownRooms')


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "DrainCryptTransit")
draining, _ = branch(entry(), phase(15))
handle = get("CryptTransitRoom")
live, absent = branch(draining, valid(handle))
package = value("LevelStreaming", "GetWorldAssetPackageFName", self=handle)
registered = value("GameplayStatics", "GetStreamingLevel", PackageName=package)
_, removed = branch(live, equal(handle, registered))
drained = after(join(absent, removed), g.add_set_member_variable_node("CryptTransitRoom"))
store(drained, "Phase", "6")


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "StartCryptTransitCourier")
terminal, _ = branch(entry(), phase(14))
terminal = after(terminal, call(manager_class, "StopCourierListener"))
terminal = after(terminal, call(manager_class, "CloseCourierPanel"))
# The first room already wrote its own final slot. Discard only its in-memory
# journal state and keep the verified first box for the terminal pane guard.
terminal = after(terminal, call(manager_class, "ResetCourierJournal"))
terminal = reset_ref(terminal, "CourierTarget")
first_box = get("FirstCourierBox")
has_box, no_box = branch(terminal, valid(first_box))
has_box = after(has_box, call("KismetSystemLibrary", "SetBytePropertyByName",
    Object=first_box, PropertyName="InventoryId", Value="0"))
terminal = store(join(has_box, no_box), "CourierRoomSeconds", native_panel_time())
terminal = after(terminal, call("Actor", "SetActorTickInterval", TickInterval="0.05"))
after(terminal, call(manager_class, "StartCourierListener"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "TickCryptTransitCourier")
terminal, _ = branch(entry(), phase(14))
terminal, replacement = crypt_transit_identity(terminal)
replaced, _ = branch(replacement, value("KismetMathLibrary", "BooleanOR",
    A=valid(get("CourierListener")), B=get("NativeCourierSessionActive")))
replaced = after(replaced, call(manager_class, "StopCourierListener"))
after(replaced, call(manager_class, "CloseNativeCourierPanel", LeaveRoom="true"))

live, restart = branch(terminal, valid(get("CourierListener")))
restart = after(restart, call(manager_class, "StartCourierListener"))
terminal = store(join(live, restart), "CourierRoomSeconds", native_panel_time())
terminal = after(terminal, call(manager_class, "RefreshNativeCourierPanel"))
after(terminal, call(manager_class, "ObserveCryptMonster"))


g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RegisterCryptTransitCourier")
terminal, _ = branch(entry(), phase(14))
terminal, _ = crypt_transit_identity(terminal)
target = entry()[0], "TargetActor"
terminal, _ = branch(terminal, valid(target))
terminal, _ = branch(terminal, valid(get("CryptTransitRoom")))
terminal, _ = branch(terminal, crypt_transit_owner(target))
known, first = branch(terminal, valid(get("CourierJournalNativeActor")))
same, _ = branch(known, equal(get("CourierJournalNativeActor"), target))
first = store(first, "CourierJournalNativeActor", target)
terminal = store(join(first, same), "CourierTarget", target)
terminal = store(terminal, "CourierRoomSeconds", native_panel_time())
terminal = store(terminal, "CourierJournalBindUntil", value("KismetMathLibrary", "Add_DoubleDouble",
    A=get("CourierRoomSeconds"), B="1.0"))
terminal = after(terminal, call(manager_class, "RequestNativeCourierPanel"))
crypt_transit_note(terminal, "CryptTransitCourierInteracted", value("KismetSystemLibrary", "GetPathName", Object=target))

crypt_portal_plan = [{'module': 'AdmirerRoom', 'marker': 'BP_FloorPortal_C_4', 'marker_class': 'BP_FloorPortal_C', 'red': False, 'reuse': True, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'CenterTower', 'marker': 'BP_FloorPortal_C_0', 'marker_class': 'BP_FloorPortal_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'FourWayConnect', 'marker': 'BP_GameSpawner_C_37', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'TreasureRoom_01', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'Crypt_GreatWalkway', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'Cemetery_01', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'SkeletonPit', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'Catacomb', 'marker': 'BP_FloorPortal_C_0', 'marker_class': 'BP_FloorPortal_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'Crypt_FourRooms', 'marker': 'BP_FloorPortal_C_0', 'marker_class': 'BP_FloorPortal_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'Cemetery_03', 'marker': 'BP_GameSpawner_C_12', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'Hallways', 'marker': 'BP_GameSpawner_C_2', 'marker_class': 'BP_GameSpawner_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'Swamp', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'Cemetery_02', 'marker': 'BP_GameSpawner_C_24', 'marker_class': 'BP_GameSpawner_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'EightToOne_01', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'Maze', 'marker': 'BP_FloorPortal_C_1', 'marker_class': 'BP_FloorPortal_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'OssuaryEdge', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'Connector_Trap_02', 'marker': 'BP_GameSpawner_C_31', 'marker_class': 'BP_GameSpawner_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'GuardPost', 'marker': 'BP_FloorPortal_C_0', 'marker_class': 'BP_FloorPortal_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'CliffBridge', 'marker': 'BP_GameSpawner_C_66', 'marker_class': 'BP_GameSpawner_C', 'red': False, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollEscape.Id_Props_PedestalPortalScrollEscape', 'portal_class': 'BP_PedestalPortalScrollEscape_C'}, {'module': 'Tomb_Center', 'marker': 'BP_GameSpawner_C_0', 'marker_class': 'BP_GameSpawner_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}, {'module': 'Armory', 'marker': 'BP_FloorPortal_C_0', 'marker_class': 'BP_FloorPortal_C', 'red': True, 'reuse': False, 'props': '/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_PedestalPortalScrollDown.Id_Props_PedestalPortalScrollDown', 'portal_class': 'BP_PedestalPortalScrollDown_C'}]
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
    path = value("KismetSystemLibrary", "MakeSoftObjectPath", PathString='/Game/DungeonCrawler/Data/Generated/V2/Props/Props/Id_Props_RuinsModuleConnector.Id_Props_RuinsModuleConnector')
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

assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]

assert u.EditorAssetLibrary.save_loaded_asset(bp)
u.log("Transit3723 receiver compiled and saved.")
