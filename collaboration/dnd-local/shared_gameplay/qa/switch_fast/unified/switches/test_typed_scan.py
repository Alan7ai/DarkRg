"""Check the emitted class queries and ensure neither host retains actor references."""
from pathlib import Path
import sys
import ast
import unittest
from test_switches import WATCH, ROOMS, MechanismFixture, HERE, shared
sys.path.insert(0, str(HERE.parent))
from switches import ordinary_adapter


class ScopedScan(unittest.TestCase):
    def test_registered_room_class_sets(self):
        for ident, room in ROOMS.items():
            paths = tuple(room["layers"][layer] for layer in "ADS")
            rows = [r.split("|") for r in WATCH.get(paths, [])]
            if not rows:
                continue
            with self.subTest(module=ident):
                case = MechanismFixture(ident)
                case.soft_objects.clear()
                case.actors.clear()
                case.poll(0)
                expected = {r[4] for r in rows if r[2] == "BP_GameSpawner_C"} | {r[11] for r in rows if r[11] != "-"}
                self.assertEqual(case.queries, sorted(expected))
                self.assertIsNone(case.fields["MapSwitchClass3745"])
                self.assertIsNone(case.fields["RglSecretMatchedActor"])
                self.assertEqual(case.fields["MapSwitchActors3745"], [])
                case.fields["RglRoomClosing"] = True
                case.poll(.30)
                self.assertEqual(case.queries, sorted(expected))

    def test_only_typed_scans(self):
        for body in (shared.body_source(), ordinary_adapter.body_source()):
            self.assertNotIn("Blocking", body)
            calls = [node for node in ast.walk(ast.parse(body)) if isinstance(node, ast.Call) and
                     len(node.args)>1 and isinstance(node.args[1],ast.Constant)
                     and node.args[1].value == "GetAllActorsOfClass"]
            self.assertEqual(len(calls), 1)
            self.assertEqual(ast.unparse(calls[0].keywords[0].value), "cls")


if __name__ == "__main__":
    unittest.main()
