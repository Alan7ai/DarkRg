"""Author read-only, visit-scoped observations of the stock merchant UI."""

from pathlib import Path
from shop import page


def declare_source():
    return page.declare_source() + '''
assert L.add_member_variable(bp,"RglBoothReceipt3745",L.get_object_reference_type(record_class))
for _visit_kind, _visit_fields in (
    ("bool", ("RglBoothBound3745", "RglBoothPending3745", "RglBoothSent3745", "RglShopPanelOpen3745", "RglVisitFDown3745", "RglVisitCursorSeen3745",
              "RglVisitPanelSeen3745", "RglVisitPanelClosed3745", "RglVisitTraceAttached3745",
              "RglVisitTraceOwnedPanel3745", "RglVisitInteractTargetSeen3745",
              "RglVisitPlayerMerchantSeen3745", "RglVisitNpcInteractTagSeen3745",
              "RglVisitNpcCollisionSeen3745", "RglVisitPlayerPrimary3745", "RglVisitMerchantPrimary3745",
              "RglVisitNpcEvent3745", "RglVisitMerchantTarget3745", "RglVisitMerchantHit3745",
              "RglVisitConfirmedNpc3745", "RglVisitPageFound3745", "RglVisitBoothSent3745", "RglVisitBoothBound3745")),
    ("int", ("RglBoothSerial3745", "RglVisitAttempts3745", "RglVisitScans3745", "RglVisitSaves3745", "RglVisitPanels3745",
             "RglVisitItems3745", "RglVisitPanelCandidates3745", "RglVisitItemCandidates3745",
             "RglVisitPeakItems3745", "RglVisitExamined3745")),
    ("real", ("RglVisitFUntil3745", "RglVisitNextScan3745", "RglVisitNextSave3745")),
    ("string", ("RglVisitSignature3745",)),
):
    for _visit_field in _visit_fields:
        assert L.add_member_variable(bp, _visit_field, L.get_basic_type_by_name(_visit_kind)), _visit_field
assert L.add_member_variable(bp, "RglVisitTraceWidget3745", L.get_object_reference_type(u.Widget))
for _listener in ("PlayerPrimary", "MerchantPrimary", "NpcEvent", "NpcTag"):
    assert L.add_member_variable(bp, "RglWatch" + _listener + "3745", L.get_object_reference_type(u.AbilityAsync))
assert L.add_member_variable(bp, "RglWatchShopPawn3745", L.get_object_reference_type(u.Pawn))
assert L.add_member_variable(bp, "RglWatchShopNpc3745", L.get_object_reference_type(u.Actor))
L.add_function_graph(bp,"RglStopShopEvents3745")
_shop_event_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
_shop_listener_start = _shop_event_graph.add_custom_event_node("RglArmShopEvents3745")
for _visit_name in ("RglBindBooth3745", "RglUnbindBooth3745", "RglObserveShop3745", "RglResetShopObservation3745", "RglScanShopWidgets3745",
                    "RglTraceShopWidget3745", "RglSaveShopObservation3745",
                    "RglScanShopComponents3745", "RglSampleShopAbility3745"):
    L.add_function_graph(bp, _visit_name)
_visit_trace = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "RglTraceShopWidget3745")
_visit_trace.add_graph_input_parameter("Widget", L.get_object_reference_type(u.Widget))
'''


def graph_source():
    return page.graph_source() + '\n' + '\n'.join(Path(__file__).with_name(name).read_text(encoding='utf-8')
                     for name in ('events_graph.py', 'booth_graph.py', 'observe_graph.py'))
