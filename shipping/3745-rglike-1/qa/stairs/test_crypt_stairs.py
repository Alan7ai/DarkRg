"""Exercise the generated control flow without launching an editor or client."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/ue"))
from room_adapter import generate


class StairGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = generate()
        start = cls.code.index('snapshot=stair_snapshot3745(down_stair,box,player)')
        stop = cls.code.index('same_contact = equal(get("CryptDownStairLastContact")', start)
        cls.gates = compile(cls.code[start:stop], "CheckCryptDownStairContact", "exec")

    def test_scan_handoff(self):
        start = self.code.index('loaded = store(loaded, "Floor1State", "4")')
        schedule = self.code.index('loaded=after(loaded,call(manager_class,"RetireRuinsDownScan3745"))')
        stream = self.code.index('"LoadLevelInstance"', start)
        self.assertTrue(start < schedule < stream)
        self.assertEqual(self.code.count('call(manager_class,"RetireRuinsDownScan3745")'), 1)
        self.assertIn('call(manager_class,"CheckPlanOwner3744",Candidate=down_stair)', self.code)
        self.assertIn('Object=down_stair, FunctionName="OpenExit"', self.code)
        self.assertIn('contact=stair_gate(contact,component_is_box(box))', self.code)
        self.assertIn('_,request=branch(request,get("InfernoActive3745"))', self.code)
        self.assertIn('call(L.generated_class(bp).get_path_name(), "EnterCryptTransit")', self.code)

    def setUp(self):
        self.events = []
        self.arrays = {}

    def tick(self, time, distance, *, query=True, profile="DCCharacterOverlap", hit=False):
        # Each branch produces a pair of execution wires. Only the live
        # branch may mutate the mock arrays, log, or report a capsule hit.
        def value(api, op, **p):
            if op == "Array_Contains":
                return p["ItemToFind"] in p["TargetArray"]
            a, b = p["A"], p["B"]
            if op.endswith("_DoubleDouble"):
                a, b = float(a), float(b)
            return {"BooleanAND": lambda: a and b, "EqualEqual_NameName": lambda: a == b,
                    "LessEqual_DoubleDouble": lambda: a <= b, "GreaterEqual_DoubleDouble": lambda: a >= b,
                    "Add_DoubleDouble": lambda: a + b}[op]()

        def append(edge, name, item):
            if edge:
                self.arrays.setdefault(name, []).append(item)
            return edge

        def record(edge, field, snapshot):
            if edge:
                self.events.append(field)
            return edge

        env = dict(contact=True, box="Box", player="local", down_stair="placed", queriable=query,
                   profile=profile, distance=distance, now=lambda: time, append=append, value=value,
                   branch=lambda e, c: (e and c, e and not c), join=lambda *paths: any(paths),
                   get=lambda k: 60 if k == "CryptStairDeadline" else self.arrays.get(k, []),
                   stair_snapshot3745=lambda *args: "", floor1_record=record, floor1_save=lambda e: (e, False),
                   portal_capsule_contact=lambda e, *args: (e and hit, e and not hit))
        exec(self.gates, env)
        return env["touching"]

    def test_open_early_and_standing_inside(self):
        for _ in range(10):
            self.assertFalse(self.tick(59.99, 10, hit=True))
        self.assertEqual(self.events, ["CryptDownStairEarlyOpen", "CryptDownStairBeforeDeadline"])
        self.assertTrue(self.tick(60, 10, hit=True))
        self.assertEqual(self.events[-2:], ["CryptDownStairNearProbe", "CryptDownStairReady"])

    def test_native_profile_and_capsule_remain_mandatory(self):
        self.assertFalse(self.tick(60, 10, query=False, hit=True))
        for _ in range(10):
            self.assertFalse(self.tick(61, 10, profile="NoCollision", hit=True))
        self.assertFalse(self.tick(62, 10))
        self.assertTrue(self.tick(63, 10, hit=True))
        self.assertEqual(self.events, ["CryptDownStairNearProbe", "CryptDownStairStillClosed",
                                       "CryptDownStairReady"])

    def test_remote_open_is_not_contact(self):
        for _ in range(10):
            self.assertFalse(self.tick(70, 1500))
        self.assertEqual(self.events, ["CryptDownStairReady"])


if __name__ == "__main__":
    unittest.main()
