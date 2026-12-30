"""Exercise the production combat graph with synthetic encounter inputs."""
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
RGLIKE = HERE.parents[1]
sys.path.insert(0, str(RGLIKE / "ue_combat"))
sys.path.insert(0, str(RGLIKE.parent / "framework/ue"))
from test_combat_graph import CombatFixture
from inferno_population import CATALOG


class EncounterInputs(unittest.TestCase):
    def test_inferno_group_choices_match_the_production_ordinary_table(self):
        data = json.loads(subprocess.check_output(["node", str(HERE / "audit.cjs")], encoding="utf8"))
        floor = json.loads((RGLIKE / "rooms/rooms.json").read_text(encoding="utf8"))["floors"]["inferno"]
        by_room = {room["id"]: room["layers"]["D"] for room in floor["normal"] + floor["boss"]}
        for room in data["rooms"]:
            if room["id"] not in by_room:
                continue
            path = by_room[room["id"]]
            with self.subTest(room=room["id"]):
                production = {
                    name: {frozenset(row.split(",")) for row in values.split(";")}
                    for name, _, values in CATALOG.get(path, ())
                }
                reconstructed = {
                    group["group"]: {
                        frozenset(name for branch in drawn for name, _ in branch)
                        for drawn in combinations(group["branches"], group["draw"])
                    }
                    for layer in room["layers"] for group in layer["groups"]
                }
                self.assertEqual(reconstructed, production)

    def test_initial_death_tagged_actor_can_enter_roster_when_it_wakes(self):
        room = CombatFixture()
        room.staged()
        awake = room.add(room.level)
        asleep = room.add(room.level, labels=["Mode.Death"])
        room.poll(1)
        self.assertEqual(room.field("Observed"), 1)
        self.assertEqual(room.field("Dead"), 0)

        awake.asc.add("Mode.Death")
        asleep.asc.remove("Mode.Death")
        room.poll(4)
        self.assertEqual(room.field("Observed"), 2)
        self.assertEqual(room.field("Dead"), 1)
        self.assertEqual(room.field("Required"), 2)
        self.assertEqual(room.field("Cleared"), "false")
        asleep.asc.add("Mode.Death")
        room.poll(7)
        self.assertEqual(room.field("Cleared"), "true")

    def test_revival_after_seal_preserves_clear_only_new_actor_counts_as_late(self):
        room = CombatFixture()
        room.staged()
        enemy = room.add(room.level)
        room.poll(1)
        enemy.asc.add("Mode.Death")
        room.poll(4)
        room.run("SealRGLCombat", Token="s1")
        self.assertEqual(room.field("Sealed"), "true")

        enemy.asc.remove("Mode.Death")
        returned_as_new = room.add(room.level)
        room.poll(5)
        self.assertEqual(room.field("LateActors"), [returned_as_new])
        self.assertEqual(room.field("Dead"), 1)
        self.assertEqual(room.field("Observed"), 1)
        self.assertEqual(room.field("Cleared"), "true")

    def test_persistent_spider_outside_bounds_can_be_recovered_before_empty_fault(self):
        room = CombatFixture()
        room.staged()
        spider = room.add(room.persistent, name="BP_SpiderMummy_Common_C", coords=(1600, 0, 10))
        room.poll(1)
        self.assertEqual(room.field("Observed"), 0)
        self.assertEqual(room.field("FaultCandidate"), "ordinary-roster-empty")

        spider.coords = (1599, 0, 10)
        room.poll(4)
        self.assertIn(spider, room.field("Owned"))
        self.assertEqual(room.field("Observed"), 1)
        self.assertEqual(room.field("FaultCandidate"), "")
        spider.asc.add("Mode.Death")
        spider.coords = (2000, 0, 10)
        room.poll(7)
        self.assertEqual(room.field("Cleared"), "true")


if __name__ == "__main__":
    unittest.main()
