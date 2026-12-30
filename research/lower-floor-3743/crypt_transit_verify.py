"""Verify the reloaded holding-room graphs in the Unreal Editor."""

from pathlib import Path
import re
import sys

import unreal as u


sys.path.insert(0, str(Path(__file__).resolve().parent))
from crypt_transit import PROCEDURES, ROOM_ORIGIN, ROOM_PACKAGE


L = u.BlueprintEditorLibrary
manager = u.load_asset("/Game/DNDLocal/LowerFloor/BP_DNDTransit3723")
assert manager and L.compile_blueprint(manager)


def nodes(name):
    graph = u.BlueprintGraphEditor.get_graph_editor_by_name(manager, name)
    assert graph and not graph.list_nodes_with_errors(), name
    return graph.list_all_nodes()


def pins(node):
    return {str(pin.get_pin_name()): pin for pin in L.list_input_pins(node)}


def with_literal(graph, pin, value):
    return [entry[pin] for node in graph if pin in (entry := pins(node)) and entry[pin].get_pin_value() == value]


def title(node):
    return "".join(letter for letter in str(L.get_node_title(node)).lower() if letter.isalnum())


def vector_components(value):
    return tuple(float(part) for part in re.findall(r"[-+]?\d+(?:\.\d+)?", value))


graphs = {name: nodes(name) for name in PROCEDURES}
loads = [(name, pins(node)) for name, graph in graphs.items() for node in graph if "LevelName" in pins(node)]
assert len(loads) == 1
name, load = loads[0]
assert name == "EnterCryptTransit"
assert load["LevelName"].get_pin_value() == ROOM_PACKAGE
assert vector_components(load["Location"].get_pin_value()) == vector_components(ROOM_ORIGIN)
assert load["execute"].list_connected_pins()
assert with_literal(graphs[name], "B", "6")
assert with_literal(graphs["FindCryptTransitSpawn"], "B", "DCPlayerDown")

landing = graphs["CheckCryptTransitLanding"]
for fn in ("getmovementbaseactor", "closecryptmaps", "releasecryptneighbors", "startcrypttransitcourier"):
    assert any(fn in title(node) for node in landing), fn
assert len([node for node in landing if "bInIsRequestingUnloadAndRemoval" in pins(node)]) == 3
assert with_literal(landing, "Phase", "14")
for graph in graphs.values():
    assert all(not any(fn in title(node) for fn in
                       ("showroomtime", "requesttransitroomremoval", "openlevel", "portalopen",
                        "recordcourierjournal"))
               for node in graph)

for graph_name, functions in (
    ("StartCryptTransitCourier", ("resetcourierjournal", "startcourierlistener")),
    ("TickCryptTransitCourier", ("refreshnativecourierpanel", "stopcourierlistener", "observecryptmonster")),
    ("RegisterCryptTransitCourier", ("getlevel", "requestnativecourierpanel")),
):
    for function in functions:
        assert any(function in title(node) for node in graphs[graph_name]), (graph_name, function)
assert with_literal(graphs["StartCryptTransitCourier"], "PropertyName", "InventoryId")
assert with_literal(graphs["RegisterCryptTransitCourier"], "B", "14")
assert with_literal(nodes("FindNativeCourierPanel"), "PropertyName", "CryptCourierProbeReceiver")

u.log("CRYPT3743_HOLDING_ROOM_NATIVE_SPAWN_RETIREMENT_AND_COURIER_WIRING_PASS")
