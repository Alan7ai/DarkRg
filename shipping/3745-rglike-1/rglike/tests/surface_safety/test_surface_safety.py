"""Replay candidate room, boundary and combat author graphs without an engine."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest


RGL = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RGL / folder) for folder in ("tests/room_risk", "ue_combat")]

import test_room_transfer as room_replay
import test_combat_graph as combat_replay


class CryptProbe(combat_replay.CombatFixture):
    def __init__(self, surface):
        super().__init__(combat_replay.RGL_CRYPT_BOSS_PATH)
        self.traces = []
        cover = combat_replay.Subject("host cover", self.persistent)
        component = SimpleNamespace(response=2 if surface == "blocked" else 1, queries=True)
        sibling = SimpleNamespace(response=2, queries=surface == "blocked-sibling")
        cover.components = [component, sibling]
        steep = (0, 0.8, 0.6)
        normal = (0, 0, 1)
        a_hit = self.surface, self.floor_shape, normal
        decoy = self.surface, SimpleNamespace(response=1, queries=True), normal
        occluder_hit = cover, component, normal
        self.center_hit, self.follow_up_hit = {
            "room": (a_hit, None),
            "miss": (None, None),
            "steep": ((self.surface, self.floor_shape, steep), None),
            "not-solid": (decoy, None),
            "disabled-floor": ((self.surface, SimpleNamespace(response=2, queries=False), normal), None),
            "missing-shape": ((self.surface, None, normal), None),
            "covered": (occluder_hit, a_hit),
            "blocked": (occluder_hit, a_hit),
            "blocked-sibling": (occluder_hit, a_hit),
            "covered-miss": (occluder_hit, None),
            "covered-foreign": (occluder_hit, (combat_replay.Subject("scene", self.scene.level), None, normal)),
            "covered-steep": (occluder_hit, (self.surface, self.floor_shape, steep)),
            "covered-not-solid": (occluder_hit, decoy),
        }[surface]

    def operation(self, node):
        if node.name == "LineTraceSingle":
            args = {key: self.read(value) for key, value in node.args.items()}
            ignores = tuple(args.get("ActorsToIgnore", ()))
            self.traces.append((self.time, args["Start"], args["End"], ignores))
            hit = self.follow_up_hit if ignores else self.center_hit
            return {"ReturnValue": hit is not None, "OutHit": hit}
        if node.name == "BreakHitResult":
            actor, component, normal = self.read(node.args["Hit"])
            return {"HitActor": actor, "HitComponent": component, "ImpactNormal": normal}
        if node.name == "Add_VectorVector":
            return {"ReturnValue": room_replay.add(self.read(node.args["A"]), self.read(node.args["B"]))}
        if node.name in ("K2_GetComponentsByClass", "K2_IsQueryCollisionEnabled", "GetCollisionResponseToChannel"):
            current = self.read(node.args["self"])
            if node.name == "GetCollisionResponseToChannel":
                assert node.args["Channel"] == "ECC_Pawn"
            property_name = {"K2_GetComponentsByClass": "components", "K2_IsQueryCollisionEnabled": "queries",
                             "GetCollisionResponseToChannel": "response"}[node.name]
            return {"ReturnValue": getattr(current, property_name)}
        return super().operation(node)


class CryptTransfer(room_replay.Transfer):
    def __init__(self, surface):
        super().__init__()
        self.combat = CryptProbe(surface)
        level = self.combat.level
        group = combat_replay.Subject("BP_GameSpawnerGroup_C", level)
        self.markers = [combat_replay.Subject("BP_GameSpawner_C", level, parent=group) for _ in range(3)]
        self.combat.marker_paths[level.path + ".BP_GameSpawnerGroup_C_0"] = group
        for index, marker in enumerate(self.markers):
            self.combat.marker_paths[level.path + f".BP_GameSpawner_C_{index}"] = marker

    def native(self, node):
        if node.props["name"] != "PrepareRglCryptBoss":
            return super().native(node)
        active = self.registered_rooms[10]
        self.combat.arch.visible = active["A"].visible
        self.combat.scene.visible = active["S"].visible
        self.combat.stream.visible = active["D"].visible
        if not self.combat.field("Active"):
            self.combat.state["RglRoomToken"] = self.fields["RglRoomToken"]
            self.combat.begin(combat_replay.RGL_CRYPT_BOSS_PATH, boss="true")
            self.combat.state["RglCombatOrigin"] = active["A"].position
        self.combat.time = self.time
        self.combat.run("PrepareRglCryptBoss")
        for name in ("RglCombatCryptPrepared", "RglCombatCryptFailed"):
            self.fields[name] = self.combat.truth(self.combat.state[name])
        self.fields["RglCombatCryptGround"] = self.combat.field("CryptGround")
        return {}


class CleanupAudit(combat_replay.CombatFixture):
    def __init__(self):
        super().__init__()
        self.destroyed = []

    def operation(self, node):
        if node.name == "K2_DestroyActor":
            self.destroyed.append(self.read(node.args["self"]))
        return super().operation(node)


class BoundaryTransfer(room_replay.Transfer):
    def __init__(self):
        super().__init__()
        self.scans = 0

    def native(self, node):
        if node.props["name"] == "RglSuppressRoomExits":
            self.scans += 1
        return super().native(node)


class SurfaceSafetyAudit(unittest.TestCase):
    def start_room(self, replay, stage, room, order=("D", "S", "A")):
        replay.request(stage, room)
        replay.step()
        self.assertEqual(replay.state, 3)
        for stream in tuple(replay.streams):
            replay.unload(stream)
        replay.step()
        self.assertEqual(replay.state, 4)
        current = replay.registered_rooms[stage]
        for layer in order:
            replay.stream_event(current[layer])
            replay.step()
        return current

    def test_unsafe_center_keeps_d_hidden_with_a_specific_timeout(self):
        room = room_replay.CATALOG["crypt"]["boss"][0]
        for case, reason, traces_per_sample in (
            ("miss", "miss", 1), ("steep", "steep", 1),
            ("blocked", "pawn-blocking", 1), ("blocked-sibling", "pawn-blocking", 1),
            ("covered-miss", "miss", 2), ("covered-foreign", "foreign-layer", 2),
            ("covered-steep", "steep", 2),
            ("not-solid", "no-pawn-floor", 1), ("covered-not-solid", "no-pawn-floor", 2),
            ("disabled-floor", "no-pawn-floor", 1), ("missing-shape", "no-pawn-floor", 1),
        ):
            with self.subTest(case=case):
                replay = CryptTransfer(case)
                current = self.start_room(replay, 10, room)
                self.assertTrue(current["D"].loaded and current["A"].visible and current["S"].visible)
                self.assertIn(room_replay.add(current["A"].position, room["spawnCandidates"][0]["location"])[:2],
                              replay.local_hit)
                replay.step(20)
                self.assertEqual(replay.state, 4)
                self.assertFalse(current["D"].want_visible)
                self.assertFalse(replay.fields["RglCombatCryptFailed"])
                self.assertEqual(len(replay.combat.traces), 2 * traces_per_sample)
                replay.step(10)
                self.assertEqual(replay.state, 1)
                self.assertEqual(replay.fields["RglRoomFailure"], f"crypt-center-ground-unconfirmed:{reason};")
                self.assertEqual(replay.first_spawns, [])
                self.assertTrue(all(marker.live for marker in replay.markers))

    def test_no_terrain_probe_before_architecture_is_visible(self):
        replay = CryptTransfer("room")
        room = room_replay.CATALOG["crypt"]["boss"][0]
        current = self.start_room(replay, 10, room, order=("D", "S"))
        replay.step(30)
        self.assertEqual(replay.combat.traces, [])
        self.assertFalse(current["D"].want_visible)
        self.assertEqual(replay.fields["RglRoomFailure"], "stream-or-spawn-timeout;")

    def test_retries_wait_a_quarter_second_and_accept_later_center_ground(self):
        replay = CryptTransfer("miss")
        room = room_replay.CATALOG["crypt"]["boss"][0]
        current = self.start_room(replay, 10, room)
        self.assertEqual(len(replay.combat.traces), 1)
        for delta in (0.08, 0.08, 0.08):
            replay.step(delta)
        self.assertEqual(len(replay.combat.traces), 1)
        self.assertFalse(current["D"].want_visible)
        replay.combat.center_hit = replay.combat.surface, replay.combat.floor_shape, (0, 0, 1)
        replay.step(0.02)
        self.assertEqual(len(replay.combat.traces), 2)
        self.assertTrue(current["D"].want_visible)

    def test_crypt_keeps_one_marker_with_native_or_verified_covered_center(self):
        room = room_replay.CATALOG["crypt"]["boss"][0]
        for case, trace_count in (("room", 1), ("covered", 2)):
            with self.subTest(case=case):
                replay = CryptTransfer(case)
                current = self.start_room(replay, 10, room)
                self.assertTrue(current["D"].want_visible)
                self.assertEqual(len(replay.combat.traces), trace_count)
                self.assertEqual([marker.live for marker in replay.markers], [True, False, False])
                self.assertEqual(replay.combat.field("CryptTraceIgnore"), [])
                first_trace = replay.combat.traces[0]
                center = current["A"].position
                self.assertEqual(first_trace[1:3], (room_replay.add(center, (0, 0, 50)),
                                                    room_replay.add(center, (0, 0, -50))))
                if case == "covered":
                    self.assertEqual(replay.combat.traces[1][:3], first_trace[:3])
                    self.assertEqual(replay.combat.traces[1][3], (replay.combat.center_hit[0],))
                replay.stream_event(current["D"])
                replay.step()
                self.assertEqual(replay.state, 5)
                replay.move_base()
                replay.step()
                self.assertEqual(replay.state, 6)

    def test_landing_rescans_once_and_suppresses_only_the_current_room_exit(self):
        replay = BoundaryTransfer()
        room = room_replay.CATALOG["inferno"]["boss"][0]
        current = self.start_room(replay, 15, room)
        replay.stream_event(current["D"])
        replay.step()
        self.assertEqual(replay.state, 5)
        self.assertEqual(replay.scans, 1)
        exit_class = "/Game/Props/Portal.BP_EndlessPortalEscape_C"
        late = room_replay.WorldObject("late portal", exit_class, level=current["D"].level)
        persistent = room_replay.WorldObject("persistent exit", exit_class, level=replay.persistent)
        other = room_replay.WorldObject("old portal", exit_class, level=replay.bath_streams["A"].level)
        for actor in (late, persistent, other):
            actor.collides = True
            replay.actors.append(actor)
        replay.step()
        self.assertEqual(replay.scans, 1)
        replay.move_base()
        replay.step()
        self.assertEqual(replay.state, 6)
        self.assertTrue(replay.inspect())
        self.assertEqual(replay.scans, 2)
        self.assertFalse(late.collides)
        self.assertNotIn(late, replay.actors)
        for actor in (persistent, other):
            self.assertIn(actor, replay.actors)
            self.assertTrue(actor.collides)
        replay.step()
        self.assertEqual(replay.scans, 2)

    def test_unrecognized_late_stair_returns_to_holding_without_ready(self):
        replay = BoundaryTransfer()
        room = room_replay.CATALOG["inferno"]["boss"][0]
        current = self.start_room(replay, 15, room)
        replay.stream_event(current["D"])
        replay.step()
        self.assertEqual(replay.state, 5)
        stair = room_replay.WorldObject("late stair", "/Game/Props/Stairs.BP_FixedStairDown_C", level=current["A"].level)
        stair.box = room_replay.WorldObject("UnrecognizedBox")
        replay.actors.append(stair)
        replay.move_base()
        replay.step()
        self.assertEqual(replay.state, 1)
        self.assertEqual(replay.fields["RglRoomFailure"], "landing-room-exit-not-suppressed;")
        self.assertFalse(replay.fields["RglRoomReady"])
        self.assertEqual(replay.ignored_move_count, 1)
        replay.step()
        replay.move_base()
        replay.step()
        self.assertEqual(replay.state, 3)
        for stream in tuple(replay.streams):
            replay.unload(stream)
        replay.step()
        self.assertEqual(replay.state, 7)
        self.assertEqual(replay.ignored_move_count, 0)

    def test_retirement_cleanup_does_not_destroy_persistent_targets_twice(self):
        replay = CleanupAudit()
        baseline = replay.add(replay.persistent)
        replay.staged()
        owned = replay.add(replay.persistent)
        streamed = replay.add(replay.level)
        replay.poll(1)
        replay.run("EndRGLCombat", RemovePersistent="true")
        replay.run("EndRGLCombat", RemovePersistent="true")
        self.assertEqual(replay.destroyed, [owned])
        self.assertTrue(baseline.live and streamed.live)
        self.assertEqual(replay.field("Persistent"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
