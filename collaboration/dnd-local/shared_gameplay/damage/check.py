"""Offline graph regression. Run directly with -B, does not invoke UE."""
import operator
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from __init__ import install

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "candidates/3745").is_dir())
NORMAL = ROOT / "candidates/3745"
ROGUE = ROOT / "candidates/3745-rglike-1"
sys.path.insert(0, str(ROGUE / "framework/ue"))
import dev_rgl_test
import graph_runtime


class Keys(dev_rgl_test.DevRuntime):
    """Provide callbacks missing from the historical key-only fixture."""

    def __init__(self, available=True):
        super().__init__(available)
        self.fatal_events = []
        self.callbacks["RglSyncFatal3745"] = lambda: self.fatal_events.append("sync")
        self.callbacks["RglClearFatal3745"] = lambda: self.fatal_events.append("clear")


class Damage(unittest.TestCase):
    def test_both_graphs(self):
        for branch, script in ((NORMAL, "room_graph_3744.py"), (ROGUE, "rgl_graph.py")):
            with self.subTest(branch=branch.name):
                path = branch / "research/lower-floor-3744/Saved/Package3744" / script
                source = path.read_text(encoding="utf-8-sig")
                graph = install(source)
                compile(graph, str(path), "exec")
                self.assertEqual(install(graph), graph)
                self.assertEqual('"devFatal"' in graph, branch == ROGUE)
                self.assertNotIn("SkillTraceNextDamage3745", graph)
                self.assertEqual(graph.count("# SharedDamageTrace3745"), 1)
                self.assertIn('get("SkillTraceDamageCount3745"),B="127"', graph)
                self.assertIn('get("SkillTraceHitEffects3745"),B="4"', graph)
                self.assertIn('get("SharedTraceHealth3745")', graph)
                for method in ("AddLooseGameplayTags", "RemoveLooseGameplayTags",
                               "ApplyGameplayEffectSpecToSelf", "K2_SetTimer", "SaveGameToSlot"):
                    self.assertEqual(graph.count(method), source.count(method))

    def test_same_f1_code(self):
        ordinary, rogue = [(p / "framework/ue/dev_graph.py").read_text(encoding="utf-8-sig")
                           for p in (NORMAL, ROGUE)]
        self.assertEqual(ordinary, rogue)

    def test_other_immunity_sources_and_fatal_toggle(self):
        for baseline in (0, 1, 3):
            dev = Keys()
            dev.count = baseline
            dev.home_press()
            for key, count in (("F1", 1), ("F2", 1), ("F1", 0), ("F2", 0)):
                self.assertTrue(dev.press(key))
                dev.poll()
                self.assertEqual(dev.count, baseline + count)
            self.assertEqual(dev.fatal_events, ["sync", "clear"])
            self.assertFalse(dev.state["DevProtected3745"])
            self.assertFalse(dev.state["RglDevFatal3745"])
            dev.run("StopDevTools3745")
            self.assertEqual(dev.count, baseline)


if __name__ == "__main__":
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls)
                               for cls in (Damage, dev_rgl_test.DevKeysTest))
    with patch.dict(graph_runtime.NUMBER_OPS, LessEqual=operator.le), patch.object(dev_rgl_test, "DevRuntime", Keys):
        sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
