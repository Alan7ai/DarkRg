"""Rest-stop input lives only on the offline campaign manager."""


def declare_source():
    return """
for _rest_field in ("RglRestContinue3745", "RglRestKeyUp3745"):
    assert L.add_member_variable(bp, _rest_field, L.get_basic_type_by_name("bool"))
L.add_function_graph(bp,"RglRestInput3745")
"""


def graph_source():
    # Don't close the room under an active inventory, merchant or system menu.
    # Require a fresh press after closing it and ignore carried F1 presses.
    return """
_rest = rgl_input.Graph(bp,"RglRestInput3745")
_rest_pc = _rest.get("RoundController3744")
_rest_src = _rest.set(_rest.entry(), "RglRestContinue3745", "false")
_rest_src, _ = _rest.branch(_rest_src, _rest.value("KismetSystemLibrary","IsValid",Object=_rest_pc))
# Re-arm only on an observed release outside the overlay and trade flow.
for _rest_block in (_rest.get("DevExpanded3745"),
                    _rest.value("PlayerController","IsInputKeyDown",self=_rest_pc,Key="Home"),
                    _rest.get("RglShopPanelOpen3745"), _rest.get("RglBoothPending3745")):
    _rest_blocked, _rest_src = _rest.branch(_rest_src, _rest_block)
    _rest.set(_rest_blocked,"RglRestKeyUp3745","false")
_rest_menu, _rest_src = _rest.branch(_rest_src, _rest.get("bShowMouseCursor", "/Script/Engine.PlayerController", _rest_pc))
_rest.set(_rest_menu,"RglRestKeyUp3745","false")
_rest_held, _rest_up = _rest.branch(_rest_src, _rest.value("PlayerController","IsInputKeyDown",self=_rest_pc,Key="F1"))
_rest.set(_rest_up, "RglRestKeyUp3745", "true")
_rest_held, _ = _rest.branch(_rest_held, _rest.get("RglRestKeyUp3745"))
_rest_secs = _rest.value("PlayerController","GetInputKeyTimeDown",self=_rest_pc,Key="F1")
_rest_held, _ = _rest.branch(_rest_held,_rest.value("KismetMathLibrary","GreaterEqual_DoubleDouble",A=_rest_secs,B="0.30"))
_rest_held = _rest.set(_rest_held,"RglRestKeyUp3745","false")
_rest.set(_rest_held,"RglRestContinue3745","true")
"""
