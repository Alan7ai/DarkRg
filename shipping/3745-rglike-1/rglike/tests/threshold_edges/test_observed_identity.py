"""Distinguish genuine death evidence from a lost or revived encounter actor."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ue_combat"))
from test_combat_graph import CombatFixture


DEATH = "Mode.Death"


class ObservedIdentityTests(unittest.TestCase):
    def room(self):
        room = CombatFixture()
        room.staged()
        return room

    def tally(self, room):
        return tuple(int(room.field(name)) for name in ("Observed", "Dead", "Required", "Pending"))

    def seal(self, room):
        room.run("SealRGLCombat", Token=room.state["RglRoomToken"])
        return room.field("Sealed")

    def test_a_corpse_without_a_live_sample_never_counts_even_if_previously_pending(self):
        room = self.room()
        live = room.add(room.level)
        corpse = room.add(room.level, labels=(DEATH,))
        uninitialized_corpse = room.add(room.level, ready=False)
        room.poll(1)
        self.assertEqual(self.tally(room), (2, 0, 2, 1))

        # Its first usable ASC puts it in the same evidentiary state as the
        # pre-existing corpse. Neither supplied a positive live observation.
        uninitialized_corpse.asc = {DEATH}
        live.asc.add(DEATH)
        room.poll(4)
        self.assertIn(corpse, room.field("Owned"))
        self.assertIn(uninitialized_corpse, room.field("Owned"))
        self.assertEqual(room.field("Alive"), [live])
        self.assertEqual(self.tally(room), (1, 1, 1, 0))
        self.assertEqual(self.seal(room), "true")

    def test_pending_actor_registers_once_when_first_usable_asc_is_live(self):
        room = self.room()
        target = room.add(room.level, ready=False)
        room.poll(1)
        self.assertIn(target, room.field("Considered"))
        self.assertEqual(self.tally(room), (1, 0, 1, 1))

        first_usable_asc = set()
        target.asc = first_usable_asc
        room.poll(2)
        room.poll(3)
        self.assertEqual(room.field("Alive"), [target])
        self.assertIs(room.field("AliveASCs")[0], first_usable_asc)
        self.assertEqual(self.tally(room), (1, 0, 1, 0))

    def test_missing_pending_actor_does_not_silently_lower_the_quorum(self):
        room = self.room()
        targets = [room.add(room.level) for _ in range(2)]
        pending = room.add(room.level, ready=False)
        room.poll(1)
        self.assertIn(pending, room.field("Considered"))
        self.assertNotIn(pending, room.field("Alive"))
        self.assertEqual(self.tally(room), (3, 0, 3, 1))
        for target in targets:
            target.asc.add(DEATH)
        room.poll(4)
        self.assertEqual(self.tally(room), (3, 2, 3, 1))
        self.assertEqual(room.field("Cleared"), "false")

        # There is no death tag, corpse or positively identified non-target.
        # Dropping the provisional target would incorrectly yield (2, 2, 2, 0).
        pending.live = False
        room.poll(5)
        self.assertEqual(self.tally(room), (3, 2, 3, 1))
        self.assertEqual(self.seal(room), "false", f"unresolved pending actor vanished: {self.tally(room)}")

    def test_same_actor_confirmed_alive_after_asc_replacement_cannot_use_old_kill(self):
        room = self.room()
        target = room.add(room.level)
        room.poll(1)
        old_asc = target.asc
        old_asc.add(DEATH)
        room.poll(4)
        self.assertEqual(room.field("KilledSlots"), [0])
        self.assertEqual(room.field("Cleared"), "true")

        # Model a real native resurrection of the same Actor with a new,
        # living ASC. Mere ASC disappearance is covered by the control below.
        # The graph must resolve this conflicting identity before sealing.
        target.asc = set()
        self.assertIsNot(target.asc, old_asc)
        self.assertEqual(self.seal(room), "false", f"revived actor retained kill slot: {self.tally(room)}")
        self.assertEqual(self.tally(room), (1, 0, 1, 0))
        self.assertIs(room.field("AliveASCs")[0], target.asc)
        target.asc.add(DEATH)
        room.poll(7)
        self.assertEqual(self.seal(room), "true")

    def test_confirmed_kill_survives_normal_corpse_asc_loss_and_despawn(self):
        room = self.room()
        target = room.add(room.level)
        room.poll(1)
        target.asc.add(DEATH)
        room.poll(2)
        self.assertEqual(room.field("KilledSlots"), [0])

        target.asc = None
        room.poll(3)
        self.assertEqual(self.tally(room), (1, 1, 1, 0))
        self.assertEqual(int(room.field("Unresolved")), 0)
        target.live = False
        room.poll(4)
        self.assertEqual(self.tally(room), (1, 1, 1, 0))
        self.assertEqual(self.seal(room), "true")


if __name__ == "__main__":
    unittest.main(verbosity=2)
