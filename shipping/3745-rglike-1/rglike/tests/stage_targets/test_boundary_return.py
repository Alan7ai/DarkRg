"""Rehearse the authored recovery path with isolated target/level observations."""
import unittest
from types import SimpleNamespace

from test_actor_lifecycle import CombatFixture, DEATH, BOSS_TAG, boss_fixture


SAFE = (400, 220, -460)
LOST = (1900, 40, -460)


def setup(others=0, boss=False):
    if boss:
        room, name = boss_fixture()
        target = room.add(room.level, name, labels=[BOSS_TAG], coords=SAFE)
    else:
        room = CombatFixture()
        room.staged()
        target = room.add(room.level, coords=SAFE)
    target.base = room.surface
    others = [room.add(room.level) for _ in range(others)]
    room.poll(1)
    target.coords = LOST
    room.poll(2)
    return room, target, others


class BoundaryTests(unittest.TestCase):
    def test_both_kinds_keep_the_actor_its_native_abilities_and_exact_quota(self):
        for boss in (False, True):
            with self.subTest(boss=boss):
                room, target, others = setup(0 if boss else 2, boss)
                for actor in others:
                    actor.asc.add(DEATH)
                original = target.asc
                room.poll(13.99)
                self.assertEqual(room.return_attempts, [])
                room.poll(14)
                self.assertEqual(room.return_attempts, [(target, SAFE)])
                self.assertEqual(room.stops, [target])
                self.assertIs(target.asc, original)
                self.assertEqual(room.field("ReturnedSlots"), [0])
                self.assertEqual(room.field("Recovered"), 1)
                self.assertEqual(target.coords, SAFE)
                room.poll(15)
                self.assertEqual(room.field("OutsideSlots"), [])
                self.assertEqual(room.field("Dead"), len(others))
                self.assertEqual(room.field("Required"), len(others) + 1)
                self.assertEqual(room.field("Cleared"), "false")
                self.assertEqual(room.field("FaultCandidate"), "")
                target.asc.add(DEATH)
                room.poll(17)
                self.assertEqual(room.field("Cleared"), "true")
                self.assertEqual(room.field("Dead"), len(others) + 1)

    def test_no_rescue_when_native_return_breaks_the_twelve_second_interval(self):
        room, target, _ = setup(boss=True)
        target.coords = (100, 100, -650)
        room.poll(12)
        target.coords = LOST
        room.poll(13)
        room.poll(24)
        self.assertFalse(room.return_attempts)
        room.poll(25)
        self.assertEqual(room.return_attempts, [(target, SAFE)])
        target.coords = LOST
        room.poll(26)
        room.poll(39)
        self.assertEqual(len(room.return_attempts), 1)
        self.assertFalse(room.field("KilledSlots"))
        room.poll(102)
        self.assertEqual(room.field("Fault"), "boss-outside-room")

    def test_original_death_and_nonessential_targets_do_not_need_recovery(self):
        room, target, others = setup(3)
        room.poll(16)
        self.assertEqual(room.field("Observed"), 4)
        self.assertFalse(room.return_attempts)
        for actor in others:
            actor.asc.add(DEATH)
        room.poll(76)
        self.assertEqual(room.field("Cleared"), "true")
        self.assertEqual(room.field("Dead"), 3)
        self.assertFalse(room.return_attempts)
        room.run("SealRGLCombat", Token=room.state["RglRoomToken"])
        room.poll(300)
        self.assertFalse(room.return_attempts)
        self.assertEqual(target.coords, LOST)

        room, target, _ = setup(boss=True)
        target.asc.add(DEATH)
        room.poll(17)
        self.assertFalse(room.return_attempts)
        self.assertEqual(room.field("BossDead"), "true")

    def test_never_uses_a_pawn_a_staging_surface_or_another_level_as_an_anchor(self):
        for kind in ("pawn", "host", "edge", "no-base"):
            with self.subTest(kind=kind):
                room = CombatFixture()
                room.staged()
                target = room.add(room.level, coords=(1510, 500, 0) if kind == "edge" else SAFE)
                target.base = room.surface
                if kind == "pawn":
                    target.base = room.add(room.level, labels=[DEATH])
                if kind == "host":
                    room.surface.level = room.persistent
                if kind == "no-base":
                    target.base = None
                room.poll(1)
                target.coords = LOST
                room.poll(2)
                room.poll(16)
                self.assertEqual(room.field("SafeSlots"), [])
                self.assertEqual(room.return_attempts, [])
                room.poll(77)
                self.assertEqual(room.field("Fault"), "ordinary-outside-room")
                self.assertEqual(room.field("Cleared"), "false")

    def test_missing_floor_hazard_and_identity_guards_before_native_move(self):
        for reason in ("base-destroyed", "other-floor", "miss", "pawn-overlap", "query-disabled",
                       "base-changed-rooms", "actor-changed-rooms", "collision-disabled", "movement-off",
                       "asc-missing", "asc-replaced", "pawn-dead", "room-unready", "stage-replaced", "busy"):
            with self.subTest(reason=reason):
                room, target, _ = setup()
                if reason == "base-destroyed":
                    room.surface.live = False
                if reason == "other-floor":
                    room.surface = SimpleNamespace(level=room.arch.level)
                if reason == "miss":
                    room.surface = None
                if reason == "pawn-overlap":
                    room.floor_shape.response = 1
                if reason == "query-disabled":
                    room.floor_shape.queries = False
                if reason == "base-changed-rooms":
                    room.surface.level = object()
                if reason == "actor-changed-rooms":
                    target.level = object()
                if reason == "collision-disabled":
                    target.collides = False
                if reason == "busy":
                    room.block_anchor = True
                if reason == "movement-off":
                    target.movable = False
                if reason == "asc-missing":
                    target.asc = None
                if reason == "asc-replaced":
                    target.asc = set()
                if reason == "pawn-dead":
                    room.pawn.asc.add(DEATH)
                if reason == "stage-replaced":
                    room.state["RglRoomToken"] = "other"
                room.poll(20, ready=reason != "room-unready")
                self.assertFalse(room.return_attempts)
                self.assertFalse(room.stops)
                self.assertEqual(target.coords, LOST)
                self.assertEqual(room.field("Cleared"), "false")

    def test_blocked_attempt_is_throttled_and_cannot_leak_into_the_next_room(self):
        room, actor, _ = setup()
        actor.can_jump = False
        for t in (14, 14.1, 15.1, 17.999):
            room.poll(t)
        self.assertEqual(room.return_attempts, [(actor, SAFE)])
        self.assertFalse(room.stops)
        actor.can_jump = True
        room.poll(18)
        self.assertEqual(len(room.return_attempts), 2)
        self.assertEqual(room.stops, [actor])
        room.run("EndRGLCombat", RemovePersistent="false")
        for key in ("SafeSlots", "SafeBases", "SafeLocations", "ReturnedSlots", "CheckAfter", "KilledSlots"):
            self.assertEqual(room.field(key), [], key)

    def test_multiple_outside_slots_never_share_a_safe_floor_position(self):
        room = CombatFixture()
        room.staged()
        targets = [room.add(room.level, coords=(400, i * 40, 100)) for i in range(3)]
        for actor in reversed(targets[1:]):
            actor.base = room.surface
        room.poll(1)
        targets[0].base = room.surface
        room.poll(2)
        self.assertEqual(room.field("SafeSlots"), [1, 2, 0])
        expected = [(actor, actor.coords) for actor in targets]
        for actor in targets:
            actor.coords = LOST
        room.poll(3)
        room.poll(16)
        self.assertEqual(room.return_attempts, expected)
        self.assertEqual(room.field("Recovered"), 3)
        self.assertEqual(room.field("Dead"), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
