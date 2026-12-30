"""Replay roster edges using the production Blueprint author and synthetic actors."""
from pathlib import Path
import sys
import unittest

Q = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Q / "ue_combat"), str(Q / "ue_boundary")]
from rgl_boundary_adapter import WALLS
from test_combat_graph import BOSS_ROOMS, CombatFixture


DEATH = "Mode.Death"
BOSS_TAG = "Type.Monster.Class.Boss"
EAST_EDGE = WALLS["RglBoundaryEast"][0][0] - WALLS["RglBoundaryEast"][1][0]
LOWEST_EDGE = WALLS["RglBoundaryEast"][0][2] - WALLS["RglBoundaryEast"][1][2]


def boss_fixture():
    package, (boss,) = next(iter(BOSS_ROOMS.items()))
    room = CombatFixture(package)
    room.begin(package, boss="true")
    room.stream.visible = True
    return room, "BP_" + boss + "_Common_C"


class ActorLifecycleTests(unittest.TestCase):
    def test_owned_actor_must_first_be_observed_alive_in_the_play_cell(self):
        room = CombatFixture()
        room.staged()
        normal = [room.add(room.level) for _ in range(2)]
        unresolved_spawn = room.add(room.level, ready=False, coords=(EAST_EDGE - 1, 0, 0))
        room.poll(1, ready=False)
        self.assertIn(unresolved_spawn, room.field("Owned"))
        self.assertNotIn(unresolved_spawn, room.field("Alive"))

        unresolved_spawn.coords = (EAST_EDGE + 81, 0, 0)
        room.poll(1.5)
        self.assertEqual((room.field("Observed"), room.field("Pending")), (3, 1))
        unresolved_spawn.asc = set()
        room.poll(2)
        self.assertEqual((room.field("Observed"), room.field("Pending")), (2, 0))
        self.assertEqual(room.field("Dead"), 0)
        self.assertEqual(room.field("LastChange"), 2)
        self.assertNotIn(unresolved_spawn, room.field("Alive"))
        for target in normal:
            target.asc.add(DEATH)
        room.poll(20)
        room.poll(300)
        self.assertEqual((room.field("Observed"), room.field("Dead"), room.field("Required")), (2, 2, 2))
        self.assertEqual((room.field("Cleared"), room.field("FaultCandidate"), room.field("Fault")), ("true", "", ""))
        unresolved_spawn.coords = (EAST_EDGE - 1, 0, 0)
        room.poll(301)
        self.assertIn(unresolved_spawn, room.field("Alive"))
        self.assertEqual((room.field("Observed"), room.field("Dead"), room.field("Required")), (3, 2, 3))
        self.assertEqual(room.field("Cleared"), "false")
        unresolved_spawn.coords = (EAST_EDGE + 81, 0, 0)
        room.poll(302)
        self.assertEqual((room.field("Observed"), room.field("Dead"), room.field("Required")), (3, 2, 3))
        self.assertEqual(room.field("Cleared"), "false")
        self.assertEqual(room.field("FaultCandidate"), "ordinary-outside-room")

    def test_boss_leaving_under_the_walls_blocks_until_identity_is_lost_or_death_is_seen(self):
        for has_death_tag in (False, True):
            with self.subTest(has_death_tag=has_death_tag):
                room, name = boss_fixture()
                target = room.add(room.level, name, labels=[BOSS_TAG])
                room.poll(1)
                target.coords = (0, 0, LOWEST_EDGE - 20)
                if has_death_tag:
                    target.asc.add(DEATH)
                room.poll(300)
                self.assertIs(room.field("Boss"), target)
                self.assertEqual(room.field("Fault"), "")
                self.assertEqual(room.field("BossDead"), "true" if has_death_tag else "false")
                target.live = False
                room.poll(301)
                room.poll(316)
                self.assertEqual(room.field("Fault"), "" if has_death_tag else "boss-identity-lost")

    def test_unmarked_same_class_child_can_satisfy_ordinary_quorum(self):
        room = CombatFixture()
        room.staged()
        native = [room.add(room.level) for _ in range(3)]
        # Fixture models a child spawned using the same class and the parent
        # as Owner. It makes no claim about a particular real spawn handler.
        child = room.add(room.level, name=native[0].name, spawn_owner=native[-1])
        room.poll(1)
        for actor in (native[0], native[1], child):
            actor.asc.add(DEATH)
        room.poll(4)
        self.assertNotIn(DEATH, native[-1].asc)
        self.assertIn(child, room.field("Killed"))
        self.assertEqual((room.field("Observed"), room.field("Dead"), room.field("Required")), (4, 3, 3))
        self.assertEqual(room.field("Cleared"), "true")

    def test_same_class_and_tag_can_bind_before_the_authored_boss_is_visible(self):
        room, name = boss_fixture()
        caller = room.add(room.level)
        child = room.add(room.level, name, labels=[BOSS_TAG], spawn_owner=caller)
        room.poll(1)
        self.assertIs(room.field("Boss"), child)
        child.asc.add(DEATH)
        room.poll(4)
        room.run("SealRGLCombat", Token=room.state["RglRoomToken"])
        authored = room.add(room.level, name, labels=[BOSS_TAG])
        room.poll(5)
        self.assertEqual((room.field("Sealed"), room.field("BossDead"), room.field("BossAmbiguous")),
                         ("true", "true", "false"))
        self.assertEqual(room.field("LateActors"), [authored])

    def test_two_nulled_actor_references_cannot_mask_unresolved_disappearance(self):
        room = CombatFixture()
        room.staged()
        killed, missing = [room.add(room.level) for _ in range(2)]
        room.poll(1)
        killed.asc.add(DEATH)
        room.poll(4)
        killed.live = missing.live = False
        room.poll(5)
        self.assertEqual(room.field("Unresolved"), 1)
        self.assertEqual(room.field("FaultCandidate"), "ordinary-roster-unresolved")

        # Reflective GC may null references in place. Preserve array lengths
        # to model that transition instead of pretending either slot died.
        for field in ("Owned", "Alive", "Killed"):
            references = room.field(field)
            references[:] = [None] * len(references)
        room.poll(6)
        room.poll(301)
        self.assertEqual((room.field("Observed"), room.field("Dead"), room.field("Required")), (2, 1, 2))
        self.assertEqual(int(room.field("Unresolved")), 1)
        self.assertEqual(room.field("KilledSlots"), [0])
        self.assertEqual((room.field("Cleared"), room.field("FaultCandidate"), room.field("Fault")),
                         ("false", "ordinary-roster-unresolved", "ordinary-roster-unresolved"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
