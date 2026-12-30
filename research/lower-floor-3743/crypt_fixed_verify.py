"""Reload and verify the two fixed Crypt stair routes in the authored manager."""

from pathlib import Path
import sys

import unreal as u


here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from crypt_fixed import fixed_down_layers


baseline = here.with_name("lower-floor-3742")
assert {Path(path).name for path in fixed_down_layers(baseline)} == {
    "CenterTower_A", "FourWayConnect_A", "Catacomb_A", "CliffBridge_A",
}
L = u.BlueprintEditorLibrary
manager = u.load_asset("/Game/DNDLocal/LowerFloor/BP_DNDTransit3723")
assert manager and L.compile_blueprint(manager)


def graph_nodes(name):
    graph = u.BlueprintGraphEditor.get_graph_editor_by_name(manager, name)
    assert graph and not graph.list_nodes_with_errors(), name
    return graph.list_all_nodes()


def inputs(node):
    return {str(pin.get_pin_name()): pin for pin in L.list_input_pins(node)}


def graph_inputs(name):
    return [inputs(node) for node in graph_nodes(name)]


def call_with(nodes, *names):
    matches = [pins for pins in nodes if all(name in pins for name in names)]
    assert len(matches) == 1, names
    return matches[0]


def check_timer(nodes, name):
    matches = [pins for pins in nodes if "FunctionName" in pins and pins["FunctionName"].get_pin_value() == name]
    assert len(matches) == 1, name
    timer = matches[0]
    assert all(timer[pin].list_connected_pins() for pin in ("execute", "Object")), name
    assert timer["bLooping"].get_pin_value().lower() == "false", name


escape_scheduler = graph_inputs("UpdateCryptStairs")
assert any("B" in pins and pins["B"].get_pin_value() == "60.0" for pins in escape_scheduler)
check_timer(escape_scheduler, "OpenExit")
escape_helper = graph_inputs("CreateCryptStairExit")
check_timer(escape_helper, "PortalOpen")
assert any("B" in pins and pins["B"].get_pin_value() == "2.0" for pins in escape_helper)
assert call_with(escape_helper, "InCollisionProfileName")["InCollisionProfileName"].get_pin_value() == "NoCollision"
attempt = graph_inputs("UpdateCryptStairExitAttempt")
profiles = {pins["InCollisionProfileName"].get_pin_value(): pins
            for pins in attempt if "InCollisionProfileName" in pins}
assert profiles.keys() == {"Aura", "NoCollision"}
assert all(pins["execute"].list_connected_pins() and pins["bUpdateOverlaps"].get_pin_value().lower() == "true"
           for pins in profiles.values())
assert any("CryptStairActivationPending" in pins and
           pins["CryptStairActivationPending"].get_pin_value().lower() == "false" for pins in attempt)
assert call_with(attempt, "Other")["Other"].list_connected_pins()
down_scheduler = graph_inputs("UpdateCryptDownStairs")
check_timer(down_scheduler, "OpenExit")
no_native_down_overlap = call_with(down_scheduler, "bInGenerateOverlapEvents")
assert no_native_down_overlap["execute"].list_connected_pins()
assert no_native_down_overlap["bInGenerateOverlapEvents"].get_pin_value().lower() == "false"
down_contact_nodes = graph_nodes("CheckCryptDownStairContact")
down_contact = [inputs(node) for node in down_contact_nodes]
assert any("B" in pins and pins["B"].get_pin_value() == "DCCharacterOverlap" for pins in down_contact)
capsule_probes = [pins for pins in down_contact if "InSphereCentre" in pins]
assert len(capsule_probes) == 3
assert all(pins[name].list_connected_pins() for pins in capsule_probes
           for name in ("execute", "self", "InSphereCentre", "InSphereRadius"))
assert any("B" in pins and pins["B"].get_pin_value() == "350.0" for pins in down_contact)
transit_call, = [node for node in down_contact_nodes
                 if "entercrypttransit" in "".join(str(L.get_node_title(node)).lower().split())]
assert inputs(transit_call)["execute"].list_connected_pins()
graph_nodes("EnterCryptTransit")
u.log("CRYPT3743_FIXED_STAIRS_NATIVE_OPEN_AND_LOCAL_DOWN_WIRING_PASS")
