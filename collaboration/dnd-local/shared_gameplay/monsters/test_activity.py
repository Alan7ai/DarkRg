"""Exercise both authoring outputs offline. Run with python -B test_activity.py."""
import ast
import json
from pathlib import Path
import runpy
import sys
import unittest

from activity import wire_activity

ROOT = Path(__file__).resolve().parents[4]
MODES = ("3745", "3745-rglike-1")


def build(mode):
    directory = ROOT / "candidates" / mode / "framework/ue"
    old_path = sys.path[:]
    try:
        sys.modules.pop("guard_spawn_queue", None)
        source = runpy.run_path(str(directory / "range_author.py"))["build"]()
    finally:
        sys.path[:] = old_path
    if "def unfocused_distance_candidate" not in source:
        source = wire_activity(source)
    compile(source, mode, "exec")
    return source


class Activity(unittest.TestCase):
    def test_connections(self):
        for mode in MODES:
            source = build(mode)
            self.assertEqual(source.count("unfocused_distance_candidate("), 3)
            self.assertIn("process=unfocused_distance_candidate(process,controller)\nnear,_=branch(near,", source)
            self.assertIn('each=unfocused_distance_candidate(each,ai)\nmanage(each,comp,"UpdateRate")', source)
            self.assertIn("process=collect_sight(collect_sight(process,controller),pawn)", source)
            self.assertIn("finish=reconcile(finish,group)", source)
            self.assertIn("finish=reconcile_trial(finish,group)", source)
            with self.assertRaises(ValueError):
                wire_activity(source)

    def test_range_and_focus(self):
        for mode in MODES:
            source = build(mode)
            # Run only the authored predicate functions. Boolean flow models
            # the live execution pin, with distance in cm along a single axis.
            functions = [f for f in ast.parse(source).body if isinstance(f, ast.FunctionDef)
                         and f.name in ("split_range", "unfocused_distance_candidate")]
            player, other = object(), object()
            def pure(owner, name, **args):
                self.assertEqual((owner, name), ("AIController", "GetFocusActor"))
                return args["self"]["focus"]

            def math(name, **kw):
                if name == "Vector_DistanceSquared":
                    return (kw["V1"] - kw["V2"]) ** 2
                if name == "Greater_DoubleDouble":
                    return kw["A"] > int(kw["B"])
                self.assertEqual(name, "EqualEqual_ObjectObject")
                return kw["A"] is kw["B"]

            ns = dict(player=player, pure=pure, AI="AIController", math=math,
                      branch=lambda src, cond: (src and cond, src and not cond),
                      join=lambda *pins: any(pins), get=lambda name: 0)
            exec(compile(ast.Module(body=functions, type_ignores=[]), mode, "exec"), ns)
            for limit in (800, 1600):
                ns["far_position"] = lambda distance: distance > limit
                for distance in (799, 800, 801, 1200, 1600, 1601, 4000):
                    far, near = ns["split_range"](True, distance)
                    self.assertEqual((far, near), (distance > limit, distance <= limit))
                    for focus in (None, player, other, player, None):
                        candidate = ns["unfocused_distance_candidate"](far, {"focus": focus})
                        self.assertEqual(candidate, distance > limit and focus is not player)

    def test_catalog(self):
        for mode in MODES:
            base = ROOT / "candidates" / mode / "framework/generation"
            actors = json.loads((base / "actor-classes-3745.json").read_text("utf-8-sig"))
            monsters = {k for k in actors if k.startswith("Id_Monster_")}
            self.assertTrue(monsters)
            for key in monsters:
                self.assertTrue(actors[key].startswith("/Game/DungeonCrawler/Characters/Monster/"), key)
            catalog = json.loads((base / "spawner-grades.json").read_text("utf-8-sig"))
            print(mode, len(monsters), "monster resources")
            for index, floor in enumerate(("ruins", "crypt", "inferno"), 1):
                rooms = catalog["placements"][floor].values()
                spawners = {s for room in rooms for layer in room["layers"].values() for s in layer}
                rows = [r for s in spawners for r in catalog["resources"][s]["rows"]
                        if r["resources"].get("MonsterId", "").startswith("Id_Monster_")]
                candidates = {r["resources"]["MonsterId"] for r in rows}
                self.assertFalse(candidates - monsters)
                counts = {}
                for grade in (2020 + index, 3020 + index):
                    ids = {r["resources"]["MonsterId"] for r in rows if grade in r["grades"]}
                    self.assertTrue(ids)
                    counts[grade] = len(ids)
                print(floor, len(candidates), "all IDs, explicit grades", counts)


if __name__ == "__main__":
    unittest.main()
