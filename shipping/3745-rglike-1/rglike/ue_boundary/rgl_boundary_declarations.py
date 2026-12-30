"""Inlined into the RGL manager's declaration pass."""

L.add_member_variable(bp, "RglSafetyReady", L.get_basic_type_by_name("bool"))
L.add_member_variable(bp, "RglSafetySuppressionOk", L.get_basic_type_by_name("bool"))
L.add_member_variable(bp, "RglVaultGateReady", L.get_basic_type_by_name("bool"))
for _rgl_safety_function in ("RglPrepareRoomSafety", "RglRetireRoomSafety", "RglSuppressRoomExits",
                             "RglPrepareVaultGate", "RglRetireVaultGate"):
    L.add_function_graph(bp, _rgl_safety_function)
