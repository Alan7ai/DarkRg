"""Exercise the room generator without loading Unreal or touching assets."""

import sys
from types import SimpleNamespace

from rgl_room_adapter import declare_source, graph_source


def main():
    room_fields = {
        "PlanReady", "PlanMatch", "PlanGeneration", "PlanDigest",
        "RglCombatCryptFailed", "RglCombatCryptPrepared", "RglCombatCryptGround",
        "RglSafetyReady", "RglSafetySuppressionOk",
        "RglActive3745", "RglBandChecked3745", "RglBand3745", "RglNonce3745",
        "RglDeckRows3745", "RglBase3745", "RglRoomId3745",
    }
    external_functions = {
        "BeginRGLCombat": {"Token", "Origin", "Stream", "RoomPath", "BossStage"},
        "EndRGLCombat": {"RemovePersistent"},
        "PrepareRglCryptBoss": set(),
        "FilterInfernoGroups3745": {"Stream", "Path"},
        "RglPrepareRoomSafety": set(),
        "RglRetireRoomSafety": set(),
        "RglSuppressRoomExits": set(),
        "RglRestoreNativeRoomLinks": {"Stream", "Layer"},
        "RglCheckNativeRoomLinks": {"Stream", "Layer"},
        "RglPollNativeRoomLinks": set(),
    }
    graphs = {}
    graph_calls = {}

    class Graph:
        def __init__(self, name):
            self.name = name
            self.inputs = set()

        def add_graph_input_parameter(self, name, kind):
            assert name not in self.inputs
            self.inputs.add(name)

        def add_get_member_variable_node(self, name, source):
            assert (name, source) == ("PlayerState", "/Script/Engine.Pawn")
            return ("get-member", name)

        def add_macro_node(self, name):
            assert name.endswith(":ForEachLoopWithBreak")
            return ("macro", name)

    def add_variable(bp, name, kind):
        assert name not in room_fields
        room_fields.add(name)
        return True

    def add_graph(bp, name):
        assert name not in graphs
        graphs[name] = Graph(name)

    type_stub = SimpleNamespace(static_struct=lambda: "struct")
    unreal = SimpleNamespace(
        Actor="Actor", Controller="Controller", Pawn="Pawn", PlayerState="PlayerState",
        LevelStreamingDynamic="LevelStreamingDynamic", LevelStreaming="LevelStreaming", Object="Object",
        Vector=type_stub, Rotator=type_stub,
        BlueprintGraphEditor=SimpleNamespace(get_graph_editor_by_name=lambda bp, name: graphs[name]),
    )
    mock = {
        "u": unreal,
        "L": SimpleNamespace(
            get_basic_type_by_name=lambda name: name,
            get_struct_type=lambda struct: struct,
            get_object_reference_type=lambda cls: cls,
            get_array_type=lambda kind: ("array", kind),
            add_member_variable=add_variable,
            add_function_graph=add_graph,
        ),
        "bp": object(),
        "manager_class": "/RGL_Manager",
    }

    def call(owner, function, **params):
        graph = mock["g"].name
        graph_calls.setdefault(graph, []).append((owner, function))
        if owner == mock["manager_class"]:
            expected = graphs[function].inputs if function in graphs else external_functions[function]
            assert params.keys() == expected, (graph, function, params.keys(), expected)
        for data in params.values():
            if isinstance(data, tuple) and data[:1] == ("input",):
                assert data[1] in graphs[graph].inputs, (graph, data)
        return owner, function

    def get(name):
        assert name in room_fields, name
        return ("field", name), name

    mock.update(
        rgl_secret_layer=lambda _: "secret-layer",
        call=call, value=lambda owner, name, **values: (call(owner, name, **values), "ReturnValue"),
        wire=lambda node, pin, source: None,
        after=lambda source, node, pin="execute": (node, "then"),
        store=lambda source, name, data: (get(name), "then"),
        get=get, entry=lambda: ("input", "then"), now=lambda: 0,
        branch=lambda source, condition: ("yes", "no"),
        valid=lambda data: ("valid", data), equal=lambda *parts: ("equal", parts),
        join=lambda *sources: ("join", len(sources)),
        foreach=lambda source, array: "foreach",
        reset_ref=lambda source, name: (get(name), "then"),
        current_manager=lambda: "self-reference",
    )
    exec(compile(declare_source(), "room-declarations", "exec"), mock)
    exec(compile(graph_source(), "room-graph", "exec"), mock)

    def assert_calls(graph, *expected):
        calls = [function for _, function in graph_calls[graph]]
        position = 0
        for function in expected:
            position = calls.index(function, position) + 1

    assert_calls(
        "RglCaptureInitialRoom", "GetMovementBaseActor", "RglRoomRecordBathRoot",
        "GetAllActorsOfClass", "RglRoomRecordBathRoot", "GetStreamingLevel", "RglAdoptInitialRoom",
    )
    assert_calls("RglRoomRecordBathRoot", "GetPathName", "GetStreamingLevel", "GetLoadedLevel")
    assert_calls("RglRoomMoveToHold", "GetMovementBaseActor", "LineTraceSingle", "K2_TeleportTo")
    assert_calls("RglRoomRetire", "EndRGLCombat", "RglRetireRoomSafety", "RglRoomRetireStream")
    assert_calls("RglRoomDrain", "GetStreamingLevel", "IsLevelLoaded", "IsLevelVisible", "RglRoomLoad")
    assert_calls("RglRoomLoad", "LoadLevelInstance", "BeginRGLCombat", "LoadLevelInstance", "LoadLevelInstance")
    assert_calls("RglRoomWaitForLayers", "PrepareRglCryptBoss", "FilterInfernoGroups3745",
                 "LoadAsset_Blocking", "SetObjectPropertyByName",
                 "SetShouldBeVisible", "RglPrepareRoomSafety", "RglRoomFindSpawn")
    assert_calls("RglRoomWaitForLayers", "RglRoomCaptureEarlyStart", "SetShouldBeVisible",
                 "RglRoomCaptureEarlyStart", "SetShouldBeVisible", "RglRoomFindSpawn")
    assert_calls("RglRoomCaptureEarlyStart", "GetLoadedLevel", "GetPathName", "MakeSoftObjectPath",
                 "Conv_SoftObjPathToSoftObjRef", "Conv_SoftObjectReferenceToObject", "GetOuterObject",
                 "GetObjectName", "GetPathName", "GetObjectClass", "SetObjectPropertyByName",
                 "K2_GetRootComponent", "GetAttachParent", "GetRelativeTransform", "BreakTransform",
                 "Vector_IsNearlyZero", "InverseTransformLocation")
    assert_calls("RglRoomTryEarlyStart", "GetLoadedLevel", "IsLevelVisible", "InverseTransformLocation",
                 "RglRoomTrySpawn")
    assert_calls("RglRoomTrySpawn", "InverseTransformLocation", "LineTraceSingle", "GetScaledCapsuleHalfHeight", "K2_TeleportTo")
    assert_calls("RglRoomWaitForLanding", "GetMovementBaseActor", "GetLevel", "RglSuppressRoomExits",
                 "RglReleaseRoomMovement")
    assert_calls("RglInspectReadyRoom", "K2_GetPawn", "GetLoadedLevel", "IsLevelVisible")
    print(f"Authored {len(graphs)} graphs across {len(room_fields)} room and integration fields.")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
