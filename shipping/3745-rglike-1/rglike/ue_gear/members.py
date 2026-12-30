rgl_gear_identity = (("PlanMatch", "RglGearMatch3745"),
                     ("PlanGeneration", "RglGearGeneration3745"),
                     ("PlanDigest", "RglGearDigest3745"))
rgl_gear_inputs = (("Stage", "RglGearStage3745", "int"),
                   ("StageNonce", "RglGearNonce3745", "string"),
                   ("Option", "RglGearOption3745", "int"),
                   ("ItemId", "RglGearItem3745", "string"))
for field, kind in (("RglGearStatus3745", "int"), ("RglGearRequestId3745", "int"),
                    ("RglGearDeadline3745", "real"), ("RglGearNextProbe3745", "real"),
                    *((binding, "string") for _, binding in rgl_gear_identity),
                    *((saved, kind) for _, saved, kind in rgl_gear_inputs)):
    assert L.add_member_variable(bp, field, L.get_basic_type_by_name(kind)), field
for field in ("RglGearReceipt3745", "RglGearRequestRecord3745"):
    assert L.add_member_variable(bp, field, L.get_object_reference_type(record_class)), field
for procedure in ("RglRequestGear3745", "RglComposeGearRequest3745", "RglPollGear3745",
                  "RglReadGearReceipt3745", "RglStopGear3745"):
    L.add_function_graph(bp, procedure)
rgl_gear_request_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglRequestGear3745")
for field, _, kind in rgl_gear_inputs:
    rgl_gear_request_graph.add_graph_input_parameter(field, L.get_basic_type_by_name(kind))
