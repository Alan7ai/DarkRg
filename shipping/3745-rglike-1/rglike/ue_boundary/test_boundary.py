import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import rgl_boundary_adapter as adapter


class BoundaryLayoutTest(unittest.TestCase):
    def test_walls_close_each_seam_and_corner(self):
        def contains(point):
            return any(all(abs(p - c) <= e for p, c, e in zip(point, center, extent))
                       for center, extent in adapter.WALLS.values())

        for z in (-2400, 0, 4800):
            for side in (-1600, 1600):
                for offset in range(-1640, 1641, 10):
                    self.assertTrue(contains((side, offset, z)))
                    self.assertTrue(contains((offset, side, z)))
            for x in range(-1599, 1600, 200):
                for y in range(-1599, 1600, 200):
                    self.assertFalse(contains((x, y, z)))
        self.assertFalse(contains((1200, 1200, -1200)))

    def test_current_catalog_fits_the_single_cell_contract(self):
        catalog_path = Path(__file__).parents[1] / "rooms" / "rooms.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.assertEqual(catalog["pitch"], 3200)
        rooms = [room for floor in catalog["floors"].values() for kind in ("normal", "boss") for room in floor[kind]]
        self.assertGreaterEqual(len(rooms), 15)
        for room in rooms:
            with self.subTest(room=room["id"]):
                self.assertEqual(room["size"], [1, 1])
                self.assertEqual(room["footprint"], [[0, 0]])
                for marker in room["spawnCandidates"]:
                    if marker["location"] is not None:
                        x, y, z = marker["location"]
                        self.assertLess(max(abs(x), abs(y)), 1500)
                        self.assertTrue(-2400 < z < 4800)

    def test_generated_flows_scope_exit_effects_and_gate_wall_readiness(self):
        written = []
        current = None

        def label(graph):
            nonlocal current
            current = graph
            return graph

        def after(flow, operation):
            written.append((current, flow, operation))
            return (operation, "after", flow)

        def branch(flow, predicate):
            return (predicate, "yes", flow), (predicate, "no", flow)

        def in_room(flow, actor, layers):
            written.append((current, layers, ("scope", actor)))
            return ("in-room", flow), ("elsewhere", flow)

        class BlueprintLibrary:
            def get_basic_type_by_name(self, name):
                return name

            def add_member_variable(self, blueprint, name, type_name):
                self.assertion(blueprint, name, type_name)

            def add_function_graph(self, blueprint, name):
                self.assertion(blueprint, name, "function")

            def assertion(self, blueprint, name, kind):
                written.append((blueprint, name, kind))

        env = {
            "L": BlueprintLibrary(), "bp": "manager", "rr_graph": label,
            "store": lambda flow, name, value: after(flow, ("store", name, value)),
            "entry": lambda: ("entry", current), "after": after, "branch": branch,
            "get": lambda name: ("member", name), "rr_field": lambda name: ("room", name),
            "valid": lambda item: ("valid", item), "join": lambda *flows: ("join", flows),
            "rr_run": lambda flow, name: after(flow, ("call", "manager", name)),
            "call": lambda owner, name, **pins: ("call", owner, name, pins),
            "value": lambda owner, name, **pins: ("value", owner, name, pins),
            "rr_math": lambda name, **pins: ("math", name, pins),
            "rr_same_string": lambda a, b: ("same", a, b),
            "foreach": lambda flow, array: ("foreach", flow, array),
            "rr_in_scope": in_room,
            "position": lambda actor: ("position", actor),
            "current_manager": lambda: "manager",
            "equal": lambda a, b: ("equal", a, b),
            "crypt_cast_widget": lambda flow, source, kind: (("cast", flow), ("cast-result", source, kind)),
            "u": SimpleNamespace(SkeletalMesh=SimpleNamespace(static_class=lambda: "SkeletalMesh")),
        }
        exec(compile(adapter.declare_source(), "boundary_declarations", "exec"), env)
        exec(compile(adapter.graph_source(), "boundary_graph", "exec"), env)

        effects = [(operation[2], flow) for graph, flow, operation in written
                   if graph == "RglSuppressRoomExits" and operation[0] == "call"]
        preserved = {"SetGenerateOverlapEvents", "K2_ClearTimer", "SetActorEnableCollision", "K2_DestroyActor"}
        for function, flow in effects:
            if function in preserved:
                self.assertIn("'in-room'", repr(flow))
        scopes = [layers for _, layers, operation in written if operation[0] == "scope"]
        self.assertEqual(scopes, [(('room', 'A'), ('room', 'D'), ('room', 'S'))] * 2 + [(('room', 'D'),)])

        ready_paths = [flow for graph, flow, operation in written if graph == "RglPrepareRoomSafety" and
                       operation == ("store", "RglSafetyReady", "true")]
        self.assertEqual(len(ready_paths), 1)
        self.assertEqual(repr(ready_paths[0]).count("K2_IsQueryCollisionEnabled"), 4)
        self.assertIn("RglSafetySuppressionOk", repr(ready_paths[0]))
        self.assertIn("RglVaultGateReady", repr(ready_paths[0]))
        retired = [operation[3]["NewType"] for graph, _, operation in written
                   if graph == "RglRetireRoomSafety" and operation[:3] == ("call", "PrimitiveComponent", "SetCollisionEnabled")]
        self.assertEqual(retired, ["NoCollision"] * 4)

        gates = [flow for graph, flow, operation in written if graph == "RglPrepareVaultGate" and
                 operation[:3] == ("call", "SceneComponent", "SetVisibility")]
        self.assertEqual(len(gates), 2)
        for path, flow in zip(adapter.vault.RUINS_GATES, gates):
            sequence = repr(flow)
            for check in ("BossStage", path, adapter.vault.STONE_MESH, "SetSkinnedAssetAndUpdate", "SetCollisionEnabled",
                          "SetBoxExtent", "K2_IsQueryCollisionEnabled"):
                self.assertIn(check, sequence)
            self.assertIn("'Scale': '(X=1,Y=1,Z=1)'", sequence)

        body = ("member", "RglVaultGateBody")
        settings = [(operation[2], {pin: val for pin, val in operation[3].items() if pin != "self"})
                    for graph, _, operation in written if graph == "RglPrepareVaultGate" and
                    len(operation) == 4 and operation[0] == "call" and operation[3].get("self") == body and
                    operation[2] != "K2_SetWorldTransform"]
        x, y, z = adapter.vault.BLOCK_HALF_EXTENT
        self.assertEqual(settings, [
            ("SetBoxExtent", {"InBoxExtent": f"(X={x},Y={y},Z={z})", "bUpdateOverlaps": "false"}),
            ("SetCollisionObjectType", {"Channel": "ECC_WorldStatic"}),
            ("SetCollisionResponseToAllChannels", {"NewResponse": "ECR_Block"}),
            ("SetCollisionEnabled", {"NewType": "QueryOnly"}),
        ] * 2)
        retire_calls = [operation for graph, _, operation in written if graph == "RglRetireVaultGate"]
        self.assertIn(("call", "PrimitiveComponent", "SetCollisionEnabled",
                       {"self": body, "NewType": "NoCollision"}), retire_calls)


if __name__ == "__main__":
    unittest.main()
