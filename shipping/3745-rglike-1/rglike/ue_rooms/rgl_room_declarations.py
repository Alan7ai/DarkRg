"""Inlined into the RGL manager's declaration pass."""

_RGL_ROOM_LAYERS = ("A", "D", "S", "Nav")
_RGL_CRYPT_BOSS_D = (
    "/Game/DungeonCrawler/Maps/Dungeon/Modules/Crypt/Center/"
    "DarkRitualRoom_01/Crypt_DarkRitualRoom_01_HR_D"
)
_rr_string = L.get_basic_type_by_name("string")
_rr_bool = L.get_basic_type_by_name("bool")
_rr_vector = L.get_struct_type(u.Vector.static_struct())
_rr_rotator = L.get_struct_type(u.Rotator.static_struct())
_rr_actor = L.get_object_reference_type(u.Actor)
_rr_stream = L.get_object_reference_type(u.LevelStreamingDynamic)
_rr_initial_stream = L.get_object_reference_type(u.LevelStreaming)
_rr_level = L.get_object_reference_type(u.Object)
_rr_name_type = L.get_basic_type_by_name("name")
_rr_string_array = L.get_array_type(_rr_string)
_rr_parameters = {
    "Token": _rr_string,
    "Pawn": L.get_object_reference_type(u.Pawn),
    "Controller": L.get_object_reference_type(u.Controller),
    "PlayerState": L.get_object_reference_type(u.PlayerState),
    "HoldFloor": _rr_actor,
    "HoldLocation": _rr_vector,
    "HoldRotation": _rr_rotator,
    "Origin": _rr_vector,
    "Rotation": _rr_rotator,
    **{"Path" + layer: _rr_string for layer in _RGL_ROOM_LAYERS},
    **{"SpawnNames" + layer: _rr_string_array for layer in ("A", "D", "S")},
    "HasSpawnPose": _rr_bool,
    "SpawnLocalLocation": _rr_vector,
    "SpawnLocalRotation": _rr_rotator,
    "BossStage": _rr_bool,
}
_rr_members = {
    **{"RglRoom" + param: parameter_type for param, parameter_type in _rr_parameters.items()},
    **{"RglRoom" + layer: _rr_stream for layer in _RGL_ROOM_LAYERS},
    "RglRoomState": L.get_basic_type_by_name("int"),
    "RglRoomFailure": _rr_string,
    "RglRoomDeadline": L.get_basic_type_by_name("real"),
    "RglRoomNextProbe": L.get_basic_type_by_name("real"),
    "RglRoomStartBackupAt": L.get_basic_type_by_name("real"),
    "RglRoomSawLiveStart": _rr_bool,
    "RglRoomUsedStartBackup": _rr_bool,
    "RglRoomUsedEarlyStart": _rr_bool,
    "RglRoomWaitingA": _rr_bool,
    "RglRoomEarlyActor": _rr_actor,
    "RglRoomEarlyLevel": _rr_level,
    "RglRoomEarlyName": _rr_string,
    "RglRoomEarlyToken": _rr_string,
    "RglRoomEarlyLayer": _rr_string,
    "RglRoomEarlyPath": _rr_string,
    "RglRoomEarlyPackage": _rr_name_type,
    "RglRoomEarlySpace": _rr_string,
    "RglRoomEarlyLocation": _rr_vector,
    "RglRoomEarlyRotation": _rr_rotator,
    "RglRoomReady": _rr_bool,
    "RglRoomStillLive": _rr_bool,
    "RglRoomClosing": _rr_bool,
    "RglRoomMoveLocked": _rr_bool,
    "RglRoomWaitingD": _rr_bool,
    "RglRoomRetrySpawn": _rr_bool,
    "RglRoomAttemptSpawnLocation": _rr_vector,
    "RglRoomAttemptFloorPose": _rr_bool,
    "RglRoomRejectedStarts": L.get_array_type(_rr_vector),
    "RglRoomRejectedFloorPose": _rr_bool,
    "RglRoomAdoptedInitial": _rr_bool,
    "RglRoomCaptureDeadline": L.get_basic_type_by_name("real"),
    "RglRoomNextCapture": L.get_basic_type_by_name("real"),
    "RglRoomCaptureFailure": _rr_string,
    "RglRoomCaptureObservation": _rr_string,
    "RglRoomCaptureRoot": _rr_string,
    "RglRoomCaptureAmbiguous": _rr_bool,
    "RglRoomCapturePrimary": _rr_bool,
    "RglRoomCapturePlayerStart": _rr_bool,
    **{"RglRoomInitial" + layer: _rr_initial_stream for layer in ("A", "D", "S")},
    **{"RglRoomInitial" + key: _rr_string for key in ("Match", "Generation", "Digest")},
    **{"RglRoomReadyLevel" + layer: _rr_level for layer in ("A", "D", "S")},
    **{"RglRoomReadyPackage" + layer: _rr_name_type for layer in ("A", "D", "S")},
    "RglRoomTraceIgnore": L.get_array_type(_rr_actor),
}
for _rr_name, _rr_type in _rr_members.items():
    assert L.add_member_variable(bp, _rr_name, _rr_type), _rr_name

_rr_functions = {
    "RglCaptureInitialRoom": {"Pawn": _rr_parameters["Pawn"]},
    "RglRoomRecordBathRoot": {"Candidate": _rr_actor, "LayerHint": _rr_string},
    "RglAdoptInitialRoom": {"Stream" + layer: _rr_initial_stream for layer in ("A", "D", "S")},
    "RglInspectReadyRoom": {},
    "RglRequestRoom": _rr_parameters,
    "RglTickRoom": {},
    "RglCloseRoom": {"Token": _rr_string},
    "RglReleaseRoomMovement": {},
    "RglRoomFail": {"Reason": _rr_string},
    "RglRoomRetireStream": {"Stream": _rr_initial_stream},
    "RglRoomRetire": {},
    "RglRoomMoveToHold": {},
    "RglRoomWaitOnHold": {},
    "RglRoomDrain": {},
    "RglRoomLoad": {},
    "RglRoomWaitForLayers": {},
    "RglRoomFindSpawn": {},
    "RglRoomTryKnownStart": {},
    "RglRoomPrepareEarlyStart": {},
    "RglRoomCaptureEarlyStart": {"Stream": _rr_stream, "Layer": _rr_string},
    "RglRoomTryEarlyStart": {},
    "RglRoomTrySpawn": {"Location": _rr_vector, "Rotation": _rr_rotator, "GroundPoint": _rr_bool},
    "RglRoomWaitForLanding": {},
    "RglRoomPrintState": {},
}
for _rr_name, _rr_arg_types in _rr_functions.items():
    L.add_function_graph(bp, _rr_name)
    _rr_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, _rr_name)
    for _rr_param, _rr_type in _rr_arg_types.items():
        _rr_graph.add_graph_input_parameter(_rr_param, _rr_type)
