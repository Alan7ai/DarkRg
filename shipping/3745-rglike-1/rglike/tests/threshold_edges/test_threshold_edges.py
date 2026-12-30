"""Characterize encounter edges in the shipped graph source using synthetic actors."""
import json
from math import ceil
from pathlib import Path
import sys
import unittest

Q = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Q / "ue_combat"), str(Q / "tests/director")]
from test_combat_graph import BOSS_ROOMS, CombatFixture
from test_director import FIGHT, REWARD, RETIRE, SELECT, Director, WidgetFixture


DEATH = "Mode.Death"
BOSS = "Type.Monster.Class.Boss"
ROOM_ID = "Id_DungeonModule_Ruins_Forest_02"


def boss_room():
    path, (name,) = next(iter(BOSS_ROOMS.items()))
    combat = CombatFixture(path)
    combat.begin(path, boss="true")
    combat.stream.visible = True
    return combat, "BP_" + name + "_Common_C"


def seal(combat):
    combat.run("SealRGLCombat", Token=combat.state["RglRoomToken"])


class ThresholdEdges(unittest.TestCase):
    def test_room_bounds_match_native_walls_and_keep_real_lower_levels(self):
        for source in ("level", "arch", "scene"):
            for coords in ((1610, 0, 15), (1300, 0, -650), (0, 0, -2500), (-1600, 0, 0),
                           (0, 1600, 15), (0, -1601, 15), (0, 0, 4800), (0, 0, 2401)):
                with self.subTest(source=source, coords=coords):
                    combat = CombatFixture()
                    combat.staged()
                    targets = [combat.add(combat.level) for _ in range(2)]
                    layer = getattr(combat, source)
                    if source != "level":
                        layer = layer.level
                    outside = combat.add(layer, coords=coords)
                    same_place_persistent = combat.add(combat.persistent, coords=(1610, 0, 15))
                    combat.poll(1)
                    for target in targets:
                        target.asc.add(DEATH)
                    combat.poll(4)
                    combat.poll(300)
                    self.assertNotIn(same_place_persistent, combat.field("Owned"))
                    if abs(coords[0]) >= 1600 or abs(coords[1]) >= 1600 or not -2400 < coords[2] < 4800:
                        self.assertNotIn(outside, combat.field("Alive"))
                        self.assertEqual((combat.field("Observed"), combat.field("Dead"),
                                          combat.field("Required")), (2, 2, 2))
                        self.assertEqual(combat.field("Cleared"), "true")
                        continue
                    self.assertIn(outside, combat.field("Alive"))
                    self.assertEqual((combat.field("Observed"), combat.field("Dead"), combat.field("Required")),
                                     (3, 2, 3))
                    self.assertEqual((int(combat.field("Unresolved")), combat.field("FaultCandidate"), combat.field("Fault")),
                                     (0, "", ""))
                    self.assertEqual(combat.field("Cleared"), "false")

    def test_actor_that_enters_late_is_counted_once_and_cannot_reduce_denominator_by_leaving(self):
        for layer in ("level", "persistent"):
            combat = CombatFixture()
            combat.staged()
            combat.state["RglCombatOrigin"] = (6400, -3200, 0)
            target = combat.add(getattr(combat, layer), coords=(8100, -3200, 0))
            combat.poll(1)
            self.assertEqual(combat.field("Observed"), 0)
            target.coords = (6500, -3200, 0)
            combat.poll(2)
            combat.poll(3)
            self.assertEqual(combat.field("Alive"), [target])
            target.coords = (8200, -3200, 0)
            combat.poll(4)
            self.assertEqual(combat.field("Observed"), 1)
            self.assertEqual(combat.field("Dead"), 0)
            self.assertEqual(combat.field("Cleared"), "false")
            target.coords = (6500, -3200, 0)
            target.asc.add(DEATH)
            combat.poll(5)
            self.assertEqual(combat.field("Cleared"), "true")

    def test_class_path_control_and_lurker_or_immune_actor_still_counts(self):
        classes = json.loads((Q.parent / "qa/grade-coverage/actor-classes-3745.json").read_text(encoding="utf8"))
        placement = json.loads((Q.parent / "framework/generation/spawner-grades.json").read_text(encoding="utf8"))
        self.assertIn("Id_Spawner_Monster_LootGoblin", placement["placements"]["ruins"][ROOM_ID]["layers"]["D"])
        self.assertIn("Id_Spawner_New_Monster_MidnightStag", placement["placements"]["ruins"][ROOM_ID]["layers"]["D"])
        combat = CombatFixture()
        combat.staged()

        def actor(key, labels=()):
            path = classes[key]
            subject = combat.add(combat.level, name=path.rsplit(".", 1)[-1], labels=labels)
            subject.full_class = path
            return subject

        excluded = [actor("Id_NPC_TrainingDummy"), actor("Id_NPC_GoblinSmuggler_Goblin_N"),
                    combat.add(combat.level, name="BP_DeathSkull_Common_Summoned_C", ready=False)]
        eligible = [actor("Id_Monster_MidnightStag"), actor("Id_Monster_LootGoblin_Unique"),
                    actor("Id_Monster_SkeletonFootmanFromFakeDeath_Common"),
                    actor("Id_Monster_LivingStatue_Common", labels=["State.Immune.Damage"]),
                    combat.add(combat.level, name="BP_SkeletonRoyalGuard_C")]
        combat.poll(1)
        self.assertEqual(combat.field("Alive"), eligible)
        self.assertTrue(all(subject not in combat.field("Alive") for subject in excluded))
        self.assertEqual((combat.field("Observed"), int(combat.field("Pending"))), (5, 0))

    def test_active_boss_below_the_room_keeps_the_gate_without_a_fault(self):
        combat, name = boss_room()
        below = combat.add(combat.level, name, [BOSS], coords=(0, 0, -665))
        combat.poll(1)
        combat.poll(300)
        self.assertIs(combat.field("Boss"), below)
        self.assertEqual((combat.field("BossBound"), combat.field("BossDead")), ("true", "false"))
        self.assertEqual((combat.field("FaultCandidate"), combat.field("Fault")), ("", ""))

    def test_boss_removed_between_polls_needs_a_native_death_receipt(self):
        for before_snapshot in (True, False):
            with self.subTest(before_snapshot=before_snapshot):
                combat, name = boss_room()
                target = combat.add(combat.level, name, [BOSS])
                combat.poll(1)
                target.asc.add(DEATH)
                if before_snapshot:
                    target.live = False
                combat.poll(3)
                target.live = False
                combat.poll(18)
                self.assertEqual(combat.field("BossDead"), "false" if before_snapshot else "true")
                self.assertEqual(combat.field("Fault"), "boss-identity-lost" if before_snapshot else "")

    def test_very_late_first_boss_is_accepted_only_before_terminal_fault(self):
        for now, can_bind in ((25.9, True), (26.2, False)):
            with self.subTest(now=now):
                combat, name = boss_room()
                combat.poll(1)
                if not can_bind:
                    combat.poll(26)
                target = combat.add(combat.level, name, [BOSS])
                combat.poll(now)
                self.assertEqual(combat.field("BossBound"), "true" if can_bind else "false")
                target.asc.add(DEATH)
                combat.poll(now + 3)
                self.assertEqual(combat.field("Cleared"), "true" if can_bind else "false")

    def test_duplicate_boss_between_final_poll_and_seal_is_required_but_post_seal_is_only_late(self):
        for before_seal in (True, False):
            with self.subTest(before_seal=before_seal):
                combat, name = boss_room()
                primary = combat.add(combat.level, name, [BOSS])
                combat.poll(1)
                primary.asc.add(DEATH)
                combat.poll(50)
                self.assertEqual(combat.field("Cleared"), "true")
                if not before_seal:
                    seal(combat)
                late = combat.add(combat.level, name, [BOSS])
                if before_seal:
                    seal(combat)
                    self.assertEqual((combat.field("Cleared"), combat.field("Sealed")), ("false", "false"))
                    self.assertEqual(combat.field("BossAmbiguous"), "true")
                else:
                    combat.poll(51)
                    self.assertEqual((combat.field("Cleared"), combat.field("Sealed")), ("true", "true"))
                    self.assertEqual(combat.field("BossAmbiguous"), "false")
                    self.assertEqual(combat.field("LateActors"), [late])

    def test_threshold_integer_steps_match_ceiling(self):
        for size in range(1, 21):
            with self.subTest(size=size):
                combat = CombatFixture()
                combat.staged()
                for _ in range(size):
                    combat.add(combat.level)
                combat.poll(1)
                self.assertEqual(combat.field("Required"), ceil(7 * size / 10))

    def test_post_clear_ordinary_combat_keeps_explicit_reroll_and_one_claim(self):
        director = Director()
        widget = WidgetFixture()
        director.callbacks.update({name: widget.callback(name) for name in widget.author.FUNCTIONS})
        director.boot()
        director.fight()
        combat = CombatFixture()
        combat.state["RglRoomToken"] = director.state["RglRoomToken"]
        combat.staged()

        def publish():
            for field in ("Observed", "Dead", "Pending", "Required", "Fault"):
                director.state["RglCombat" + field] = combat.field(field)
            for field in ("Cleared", "Sealed", "BossBound", "BossDead"):
                director.state["RglCombat" + field] = combat.field(field) == "true"

        def real_seal(Token):
            combat.run("SealRGLCombat", Token=Token)
            publish()

        def step(time):
            combat.poll(time)
            publish()
            director.tick()

        director.callbacks["SealRGLCombat"] = real_seal
        first_wave = [combat.add(combat.level) for _ in range(4)]
        step(1)
        for enemy in first_wave[:2]:
            enemy.asc.add(DEATH)
        step(4)
        self.assertEqual((director.phase, combat.field("Required")), (FIGHT, 3))
        first_wave[2].asc.add(DEATH)
        step(5)
        self.assertEqual((director.phase, widget.panels), (REWARD, ("CompactPanel",)))
        director.press("F1")
        director.tick()
        self.assertEqual([card["kind"] for card in director.stage_plan["rewards"]], ["gear"] * 3)
        self.assertEqual([card["kind"] for card in director.stage_plan["rerolls"]], ["gear"] * 15)
        director.command(7)
        director.tick()
        titles = tuple(widget.captions[f"Title{i}"] for i in (1, 2, 3))
        self.assertEqual(titles[0], director.stage_plan["rerolls"][0]["label"])
        self.assertTrue(widget.controls["RerollUsed1"])
        first_wave[-1].asc.add(DEATH)
        new = combat.add(combat.level)
        step(6)
        new.asc.add(DEATH)
        step(7)
        self.assertEqual((combat.field("Dead"), combat.field("Late")), (3, 1))
        self.assertEqual((director.phase, widget.panels), (REWARD, ("ChoicesPanel",)))
        self.assertEqual(tuple(widget.captions[f"Title{i}"] for i in (1, 2, 3)), titles)
        self.assertTrue(widget.controls["RerollUsed1"])
        self.assertEqual([step for _, _, step in director.history if step == "earned"], ["earned"])
        director.command(1)
        director.tick()
        request, = director.gear_requests()
        self.assertEqual(request[6:8], ["4", director.stage_plan["rerolls"][0]["id"]])
        director.reply("granted")
        director.tick()
        self.assertEqual(director.phase, RETIRE)
        director.drain()
        self.assertEqual((director.stage, director.phase), (2, SELECT))
        self.assertEqual(len(director.gear_requests()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
