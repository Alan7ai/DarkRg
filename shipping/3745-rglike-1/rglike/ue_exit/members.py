# This source is inlined into the 3745 Blueprint author script.
rgl_exit_actors = ("RglExitPortal3745", "RglExitSpawner3745")
rgl_exit_plan = (("PlanMatch", "RglExitMatch3745"),
                 ("PlanGeneration", "RglExitGeneration3745"),
                 ("PlanDigest", "RglExitDigest3745"))
rgl_exit_inputs = (("Stage", "RglExitStage3745", "int"),
                   ("StageNonce", "RglExitStageNonce3745", "string"),
                   ("Outcome", "RglExitOutcome3745", "string"),
                   ("Completion", "RglExitBoundCompletion3745", "string"))

for field in rgl_exit_actors:
    assert L.add_member_variable(bp, field, L.get_object_reference_type(u.Actor)), field
assert L.add_member_variable(bp, "RglExitAckRecord3745", L.get_object_reference_type(record_class))
for field, type_name in (
        ("RglExitStatus3745", "int"),
        ("RglExitDeadline3745", "real"),
        ("RglExitArmAfter3745", "real"),
        ("RglExitArmed3745", "bool"),
        ("RglExitNeedsCleanup3745", "bool"),
        ("RglExitMarkerWritten3745", "bool"),
        ("RglExitNextAck3745", "real"),
        ("RglExitNativeAccepted3745", "bool"),
        *((name, "string") for _, name in rgl_exit_plan),
        *((name, kind) for _, name, kind in rgl_exit_inputs)):
    assert L.add_member_variable(bp, field, L.get_basic_type_by_name(type_name)), field

for proc in ("RequestRglExit3745", "PollRglExit3745", "SpawnRglExit3745", "FailRglExit3745",
             "ReadRglExitAcceptance3745", "ResolveRglExitTimeout3745"):
    L.add_function_graph(bp, proc)
request_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RequestRglExit3745")
for field, _, type_name in rgl_exit_inputs:
    request_graph.add_graph_input_parameter(field, L.get_basic_type_by_name(type_name))
