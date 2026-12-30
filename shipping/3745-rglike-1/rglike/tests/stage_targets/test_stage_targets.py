"""Exercise roster sealing, native kill evidence and recovery on the authored combat graph."""
from pathlib import Path
import json
import sys
from types import SimpleNamespace
import unittest

Q = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Q / "ue_combat"))
from test_combat_graph import BOSS_ROOMS, CRYPT_BOSSES, RGL_CRYPT_BOSS_PATH, CombatFixture, Subject


class StageTargetTests(unittest.TestCase):
    def test_manager_reuse_through_fifteen_real_room_paths_with_threshold_edges(self):
        floors = json.loads((Q / "rooms/rooms.json").read_text(encoding="utf8"))["floors"]
        stages = [room for floor in floors.values() for room in (floor["normal"][:4] + floor["boss"][:1])]
        self.assertEqual(len(stages), 15)
        combat = CombatFixture()
        old_persistent = combat.add(combat.persistent)
        for number, stage in enumerate(stages, 1):
            with self.subTest(stage=number, room=stage["id"]):
                package = stage["layers"]["D"]
                token = "s" + str(number)
                combat.level = SimpleNamespace(path=package + f"_LevelInstance_{number}.Room:PersistentLevel")
                combat.stream = SimpleNamespace(level=combat.level, visible=False)
                combat.arch = SimpleNamespace(level=object(), visible=True)
                combat.scene = SimpleNamespace(level=object(), visible=True)
                combat.surface.level = combat.arch.level
                combat.state.update(RglRoomToken=token, RglRoomReady=False, RglRoomD=combat.stream,
                                    RglRoomA=combat.arch, RglRoomS=combat.scene)
                is_boss = stage["encounter"]["kind"] == "boss"
                combat.begin(package, boss="true" if is_boss else "false")
                if package == RGL_CRYPT_BOSS_PATH:
                    group = Subject("BP_GameSpawnerGroup_C", combat.level)
                    combat.marker_paths[combat.level.path + ".BP_GameSpawnerGroup_C_0"] = group
                    for index, _ in enumerate(CRYPT_BOSSES):
                        combat.marker_paths[combat.level.path + ".BP_GameSpawner_C_" + str(index)] = Subject(
                            "BP_GameSpawner_C", combat.level, parent=group)
                    combat.choice = 2
                    combat.run("PrepareRglCryptBoss")
                    self.assertEqual(combat.field("CryptPrepared"), "true")
                combat.stream.visible = True
                time = number * 100
                in_room = (combat.level, combat.arch.level, combat.scene.level)
                if is_boss:
                    boss_name = CRYPT_BOSSES[combat.choice] if package == RGL_CRYPT_BOSS_PATH else BOSS_ROOMS[package][0]
                    targets = [combat.add(combat.level, "BP_" + boss_name + "_Elite_C", ["Type.Monster.Class.Boss"])]
                    bystander = combat.add(combat.level)
                    count = needed = 1
                else:
                    count = number * 2 - 1
                    needed = (7 * count + 9) // 10
                    targets = [combat.add(in_room[index % len(in_room)]) for index in range(count - 1)]
                    targets.append(combat.add(combat.persistent))
                    bystander = combat.add(combat.level, labels=["Mode.Death"])
                combat.poll(time)
                self.assertEqual(combat.field("Required"), needed)
                self.assertEqual(combat.field("Observed"), count)
                for target in targets[:needed - 1]:
                    target.asc.add("Mode.Death")
                bystander.asc.add("Mode.Death")
                combat.poll(time + 3)
                self.assertEqual(combat.field("Dead"), needed - 1)
                self.assertEqual(combat.field("Cleared"), "false")
                targets[needed - 1].asc.add("Mode.Death")
                combat.poll(time + 4)
                self.assertEqual(combat.field("Cleared"), "true")
                combat.run("SealRGLCombat", Token=token)
                self.assertEqual(combat.field("Sealed"), "true")
                combat.run("EndRGLCombat", RemovePersistent="true")
                self.assertEqual(combat.field("Owned"), [])
                self.assertTrue(old_persistent.live)
                if not is_boss:
                    self.assertFalse(targets[-1].live)

    def test_authored_boss_receiver_uses_classes_in_actual_room_assets(self):
        def read(path):
            return json.loads(path.read_text(encoding="utf8"))

        rules = {**BOSS_ROOMS, RGL_CRYPT_BOSS_PATH: CRYPT_BOSSES}
        floors = read(Q / "rooms/rooms.json")["floors"]
        placements = read(Q.parent / "qa/boss/original-placements.json")["rooms"]
        catalog = read(Q.parent / "framework/generation/spawner-grades.json")["resources"]
        classes = read(Q.parent / "qa/grade-coverage/actor-classes-3745.json")
        self.assertEqual(len(placements), len(rules))
        for floor in floors.values():
            for room in floor["boss"]:
                package = room["layers"]["D"]
                placement = next(row for row in placements if row["module"] == room["id"])
                self.assertTrue(package.endswith("/" + placement["package"]))
                self.assertEqual(room["layerSha256"]["D"], placement["sha256"])
                planned = {"BP_" + name + "_Common_C" for name in rules[package]}
                actual = []
                for boss in placement["bosses"]:
                    candidates = [classes[row["resources"]["MonsterId"]].rsplit(".", 1)[-1]
                                  for row in catalog[boss["spawner"]]["rows"]
                                  if room["grade"] in row["grades"] and "MonsterId" in row["resources"]]
                    self.assertEqual(len(candidates), 1)
                    actual.extend(candidates)
                self.assertEqual(set(actual), planned)
                if package == RGL_CRYPT_BOSS_PATH:
                    self.assertEqual(actual, ["BP_" + name + "_Common_C" for name in CRYPT_BOSSES])

    def test_corpse_seen_before_first_live_sample_never_enters_gate(self):
        room = CombatFixture()
        room.staged()
        alive = room.add(room.level)
        room.add(room.level, labels=("Mode.Death",))
        room.poll(1)
        alive.asc.add("Mode.Death")
        room.poll(4)
        self.assertEqual(tuple(room.field(field) for field in ("Observed", "Dead", "Required")), (1, 1, 1))
        self.assertEqual(room.field("Cleared"), "true")

    def test_permanently_pending_actors_use_conservative_quorum_and_ignore_known_summons(self):
        room = CombatFixture()
        room.staged()
        alive = [room.add(room.level) for _ in range(3)]
        room.add(room.level, ready=False)
        summon = room.add(room.level, name="BP_DeathSkull_Common_Summoned_C", ready=False)
        room.poll(1)
        for actor in alive:
            actor.asc.add("Mode.Death")
        room.poll(100)
        self.assertEqual(tuple(room.field(field) for field in ("Observed", "Dead", "Required", "Pending")),
                         (4, 3, 3, 1))
        self.assertIn(summon, room.field("Owned"))
        self.assertEqual(room.field("Cleared"), "true")
        self.assertEqual(room.field("Fault"), "")

    def test_seal_rechecks_late_enemies_then_freezes_the_determined_roster(self):
        room = CombatFixture()
        room.staged()
        alive = room.add(room.level)
        room.poll(1)
        alive.asc.add("Mode.Death")
        room.poll(4)
        self.assertEqual(room.field("Cleared"), "true")
        new_enemy = room.add(room.level)
        room.run("SealRGLCombat", Token="s1")
        self.assertEqual(room.field("Sealed"), "false")
        self.assertEqual(room.field("Cleared"), "false")
        new_enemy.asc.add("Mode.Death")
        room.poll(6)
        room.run("SealRGLCombat", Token="other-room")
        self.assertEqual(room.field("Sealed"), "false")
        room.run("SealRGLCombat", Token="s1")
        self.assertEqual(room.field("Sealed"), "true")
        late = room.add(room.level)
        room.add(room.level, name="BP_DeathSkull_Common_Summoned_C")
        room.poll(7)
        room.poll(8)
        self.assertEqual(room.field("LateActors"), [late])
        self.assertEqual(room.field("Late"), 1)
        self.assertEqual(tuple(room.field(field) for field in ("Observed", "Dead", "Required")), (2, 2, 2))
        self.assertEqual(room.field("Cleared"), "true")

    def test_foreign_owner_rejects_persistent_actor_and_retirement_removes_confirmed_owned(self):
        room = CombatFixture()
        old = room.add(room.persistent)
        room.staged()
        late = room.add(room.persistent, name="BP_SpiderMummy_Common_C", coords=(1500, -1499, 1))
        outside = room.add(room.persistent, coords=(1600, 0, 0))
        old_stream = room.add(object())
        foreign = room.add(room.persistent, spawn_owner=old_stream)
        baseline_child = room.add(room.persistent, spawn_owner=old)
        current = room.add(room.persistent, spawn_owner=room.surface)
        room.poll(1)
        self.assertEqual(room.field("Owned"), [late, current])
        late.coords = (4000, 0, 0)
        room.run("EndRGLCombat", RemovePersistent="true")
        self.assertFalse(late.live)
        self.assertFalse(current.live)
        self.assertTrue(all(actor.live for actor in (old, outside, old_stream, foreign, baseline_child)))

    def test_two_native_bosses_each_require_evidence_and_duplicate_remains_visible(self):
        package, (boss_name,) = next(iter(BOSS_ROOMS.items()))
        room = CombatFixture(package)
        room.begin(package, boss="true")
        room.stream.visible = True
        name = "BP_" + boss_name + "_Common_C"
        labels = ("Type.Monster.Class.Boss",)
        bosses = [room.add(room.level, name, labels) for _ in range(2)]
        room.poll(1)
        bosses[0].asc.add("Mode.Death")
        room.poll(4)
        self.assertEqual(room.field("BossBound"), "true")
        self.assertEqual(room.field("BossDead"), "false")
        self.assertEqual(room.field("BossAmbiguous"), "true")
        self.assertEqual(room.field("Cleared"), "false")
        room.poll(60)
        self.assertEqual(room.field("Fault"), "")
        bosses[1].asc.add("Mode.Death")
        room.poll(61)
        self.assertEqual(room.field("BossDead"), "true")
        room.run("SealRGLCombat", Token="s1")
        self.assertEqual(room.field("Sealed"), "true")
        self.assertEqual(room.field("BossAmbiguous"), "true")

    def test_unresolved_roster_has_a_grace_period_and_does_not_award_fake_kills(self):
        for mode in ("never-initialized", "removed-unconfirmed", "replaced-ability"):
            with self.subTest(mode=mode):
                room = CombatFixture()
                room.staged()
                legal = room.add(room.level)
                uncertain = room.add(room.level, ready=mode != "never-initialized")
                room.poll(1)
                legal.asc.add("Mode.Death")
                if mode == "removed-unconfirmed":
                    uncertain.live = False
                if mode == "replaced-ability":
                    uncertain.asc = {"Mode.Death"}
                room.poll(2)
                room.poll(25)
                self.assertEqual(room.field("FaultCandidate"), "ordinary-roster-unresolved")
                self.assertEqual(room.field("Fault"), "")
                room.poll(27)
                self.assertEqual(room.field("Fault"), "ordinary-roster-unresolved")
                self.assertEqual(room.field("Dead"), 1)
                self.assertEqual(room.field("Cleared"), "false")
                room.run("SealRGLCombat", Token="s1")
                self.assertEqual(room.field("Sealed"), "false")

    def test_resolution_before_grace_and_verified_quorum_with_one_lost_actor(self):
        room = CombatFixture()
        room.staged()
        available = [room.add(room.level) for _ in range(3)]
        returning = room.add(room.level, ready=False)
        lost = room.add(room.level)
        room.poll(1)
        lost.live = False
        room.poll(2)
        self.assertEqual(room.field("FaultCandidate"), "ordinary-roster-unresolved")
        returning.asc = set()
        room.poll(10)
        self.assertEqual(room.field("FaultCandidate"), "")
        for enemy in [*available, returning]:
            enemy.asc.add("Mode.Death")
        room.poll(12)
        self.assertEqual(room.field("Unresolved"), 1)
        self.assertEqual(tuple(room.field(field) for field in ("Observed", "Dead", "Required")), (5, 4, 4))
        self.assertNotIn(lost, room.field("Killed"))
        self.assertEqual(room.field("Cleared"), "true")

    def test_revived_actor_retracts_death_evidence_before_seal(self):
        room = CombatFixture()
        room.staged()
        enemy = room.add(room.level)
        room.poll(1)
        enemy.asc.add("Mode.Death")
        room.poll(4)
        self.assertEqual(room.field("Cleared"), "true")
        enemy.asc.remove("Mode.Death")
        room.run("SealRGLCombat", Token="s1")
        self.assertEqual(room.field("Dead"), 0)
        self.assertEqual(room.field("Sealed"), "false")

    def test_boss_must_be_observed_and_a_removed_duplicate_keeps_the_stage_unwon(self):
        package, (boss_name,) = next(iter(BOSS_ROOMS.items()))
        for present in (False, True):
            with self.subTest(present=present):
                room = CombatFixture(package)
                room.begin(package, boss="true")
                room.stream.visible = True
                if present:
                    name = "BP_" + boss_name + "_Common_C"
                    labels = ("Type.Monster.Class.Boss",)
                    primary, duplicate = [room.add(room.level, name, labels) for _ in range(2)]
                room.poll(1)
                if present:
                    primary.asc.add("Mode.Death")
                    duplicate.live = False
                room.poll(2)
                expected = "boss-identity-lost" if present else "boss-never-observed"
                self.assertEqual(room.field("FaultCandidate"), expected)
                self.assertEqual(room.field("Fault"), "")
                room.poll(30)
                self.assertEqual(room.field("Fault"), expected)
                self.assertEqual(room.field("BossDead"), "false")
                self.assertEqual(room.field("Cleared"), "false")


if __name__ == "__main__":
    unittest.main(verbosity=2)
