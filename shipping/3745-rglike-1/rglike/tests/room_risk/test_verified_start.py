"""Exercise the exported PlayerStart fallback in the authored room graph."""

import unittest

from test_room_transfer import CATALOG, HOLD, LAYERS, Transfer, WorldObject, add, xyz
from rgl_room_adapter import known_starts


VERIFIED = known_starts()


def room_by_id(floor, suffix):
    return next(room for room in CATALOG[floor]["normal"] if room["id"] == "Id_DungeonModule_" + suffix)


class DelayedStarts(Transfer):
    """Give layer visibility, query geometry and marker registration independent timings."""

    def __init__(self):
        super().__init__()
        self.teleport_attempts = []
        self.blocked_teleports = set()

    def stream_event(self, stream):
        markers = stream.markers
        stream.markers = []
        try:
            super().stream_event(stream)
        finally:
            stream.markers = markers

    def native(self, node):
        if node.props["name"] == "K2_TeleportTo":
            point = xyz(self.evaluate(node.props["args"]["DestLocation"]))
            self.teleport_attempts.append(point)
            if point in self.blocked_teleports:
                return {"ReturnValue": False}
        return super().native(node)

    def place_floor(self, stage, point):
        self.local_hit[point[:2]] = stage, add(point, (0, 0, -90))

    def place_marker(self, stream, name, point, cls="DCPlayerStart"):
        actor = WorldObject(name, cls, level=stream.level, position=point)
        self.actors.append(actor)
        self.place_floor(stream.stage, point)
        return actor


class VerifiedStartTest(unittest.TestCase):
    def stream(self, room, stage=11, transfer=None, zero=False):
        transfer = transfer or DelayedStarts()
        tick = 0.0 if zero else 0.25
        transfer.request(stage, room)
        transfer.step(tick)
        self.assertEqual(transfer.state, 3)
        for stream in tuple(transfer.streams):
            transfer.unload(stream)
        transfer.step(tick)
        self.assertEqual(transfer.state, 4)
        streams = transfer.registered_rooms[stage]
        for layer in LAYERS:
            transfer.stream_event(streams[layer])
        transfer.step(tick)
        self.assertTrue(streams["D"].want_visible)
        self.assertFalse(streams["D"].visible)
        transfer.stream_event(streams["D"])
        candidates = []
        for layer, _, name, local, _ in VERIFIED.get(room["layers"]["D"], ()):
            point = add(streams[layer].position, local)
            candidates.append((layer, name, point))
            transfer.place_floor(stage, point)
        return transfer, streams, candidates

    def land(self, transfer, expected):
        self.assertEqual(transfer.state, 5)
        self.assertFalse(transfer.fields["RglRoomReady"])
        self.assertEqual(transfer.pawn.position, expected)
        transfer.move_base()
        transfer.step()
        self.assertEqual(transfer.state, 6)
        self.assertEqual(transfer.ignored_move_count, 0)

    def close(self, transfer, stage):
        transfer.run("RglCloseRoom", Token=f"stage-{stage}")
        transfer.step()
        self.assertEqual(transfer.state, 2)
        transfer.move_base()
        transfer.step()
        self.assertEqual(transfer.state, 3)
        for stream in tuple(transfer.streams):
            transfer.unload(stream)
        transfer.step()
        self.assertEqual(transfer.state, 0)

    def test_no_live_marker_waits_at_least_one_and_a_half_seconds(self):
        room = room_by_id("crypt", "Barracks")
        transfer, _, candidates = self.stream(room, stage=6, zero=True)
        point = candidates[0][2]
        transfer.step(0)
        started = transfer.time
        self.assertEqual(started, 0)
        self.assertEqual(transfer.fields["RglRoomStartBackupAt"], 1.5)
        for _ in range(5):
            transfer.step()
            self.assertEqual(transfer.state, 4)
            self.assertEqual(transfer.teleport_attempts, [])
        transfer.step()
        self.assertEqual(transfer.time - started, 1.5)
        self.land(transfer, point)
        self.assertFalse(transfer.fields["RglRoomSawLiveStart"])
        self.assertTrue(transfer.fields["RglRoomUsedStartBackup"])

    def test_native_marker_visible_on_deadline_uses_live_pose(self):
        room = room_by_id("crypt", "AdmirerRoom")
        transfer, streams, candidates = self.stream(room, stage=6)
        layer, name, exported = candidates[0]
        live = add(exported, (15, 10, 2))
        transfer.step()
        for _ in range(5):
            transfer.step()
        self.assertEqual(transfer.teleport_attempts, [])
        transfer.place_marker(streams[layer], name, live)
        transfer.step()
        self.land(transfer, live)
        self.assertEqual(transfer.teleport_attempts, [live])
        self.assertTrue(transfer.fields["RglRoomSawLiveStart"])
        self.assertFalse(transfer.fields["RglRoomUsedStartBackup"])

    def test_rejected_live_attempt_never_uses_export_after_marker_disappears(self):
        room = room_by_id("inferno", "Batroost")
        transfer, streams, candidates = self.stream(room)
        layer, name, exported = candidates[0]
        live = add(exported, (15, -10, 2))
        transfer.blocked_teleports.add(live)
        actor = transfer.place_marker(streams[layer], name, live)
        transfer.step()
        self.assertEqual(transfer.teleport_attempts, [live])
        self.assertTrue(transfer.fields["RglRoomSawLiveStart"])
        transfer.actors.remove(actor)
        transfer.step(2)
        self.assertEqual(transfer.state, 4)
        self.assertEqual(transfer.pawn.position, HOLD)
        self.assertEqual(transfer.teleport_attempts, [live])
        self.assertFalse(transfer.fields["RglRoomUsedStartBackup"])

    def test_wrong_runtime_name_class_and_layer_do_not_displace_verified_point(self):
        room = room_by_id("crypt", "AdmirerRoom")
        transfer, streams, candidates = self.stream(room, stage=6)
        layer, name, exported = candidates[0]
        transfer.place_marker(streams[layer], "DCPlayerStart_999", add(exported, (10, 10, 3)))
        transfer.place_marker(streams[layer], name, add(exported, (20, 20, 3)), cls="Box")
        transfer.place_marker(streams["D"], name, add(exported, (30, 30, 3)))
        transfer.step()
        transfer.step(1.5)
        self.land(transfer, exported)
        self.assertFalse(transfer.fields["RglRoomSawLiveStart"])
        self.assertEqual(transfer.teleport_attempts, [exported])

    def test_exports_require_current_room_layer_package_and_candidate_name(self):
        room = room_by_id("crypt", "AdmirerRoom")
        for field, setting in (
            ("RglRoomPathD", room_by_id("crypt", "ComplexHall")["layers"]["D"]),
            ("RglRoomPathA", room_by_id("crypt", "ComplexHall")["layers"]["A"]),
            ("RglRoomSpawnNamesA", ["DCPlayerStart_999"]),
            ("RglRoomSpawnNamesA", []),
        ):
            with self.subTest(field=field, setting=setting):
                transfer, _, candidates = self.stream(room, stage=6)
                transfer.fields[field] = setting
                if not setting:
                    transfer.fields["RglRoomSpawnNamesD"] = [candidates[0][1]]
                transfer.step()
                transfer.step(1.5)
                self.assertEqual(transfer.state, 4)
                self.assertEqual(transfer.teleport_attempts, [])

    def test_room_without_export_does_not_invent_candidate(self):
        room = room_by_id("ruins", "Ruins_BanditCamp")
        transfer, _, candidates = self.stream(room, stage=1)
        self.assertEqual(candidates, [])
        transfer.step()
        transfer.step(1.5)
        self.assertEqual(transfer.state, 4)
        self.assertEqual(transfer.teleport_attempts, [])
        transfer.step(29)
        self.assertEqual(transfer.fields["RglRoomFailure"], "stream-or-spawn-timeout;")

    def test_other_rooms_d_path_cannot_select_its_same_named_marker(self):
        room = room_by_id("inferno", "Batroost")
        transfer, streams, candidates = self.stream(room)
        other = room_by_id("inferno", "DemonDen")
        other_path = other["layers"]["D"]
        _, _, name, local, _ = VERIFIED[other_path][0]
        self.assertEqual(candidates[0][1], name)
        transfer.fields["RglRoomPathD"] = other_path
        # A same-room floor happens to exist at the foreign marker's point.
        transfer.place_floor(11, add(streams["D"].position, local))
        transfer.step()
        transfer.step(1.5)
        self.assertEqual(transfer.state, 4)
        self.assertEqual(transfer.teleport_attempts, [])

    def test_rejected_export_tries_other_verified_candidate(self):
        room = room_by_id("inferno", "Doomcage")
        transfer, _, candidates = self.stream(room)
        first, second = (candidate[2] for candidate in candidates)
        transfer.blocked_teleports.add(first)
        transfer.step()
        transfer.step(1.5)
        self.land(transfer, second)
        self.assertEqual(transfer.teleport_attempts, [first, second])
        self.assertTrue(transfer.fields["RglRoomUsedStartBackup"])

    def test_wrong_export_landing_retries_and_next_room_resets_backup_fields(self):
        room = room_by_id("inferno", "Doomcage")
        transfer, _, candidates = self.stream(room)
        first, second = (candidate[2] for candidate in candidates)
        transfer.floor_override[first[:2]] = WorldObject("host collider", level=transfer.persistent)
        transfer.step()
        transfer.step(1.5)
        self.assertEqual(transfer.pawn.position, first)
        transfer.move_base()
        transfer.step(2.75)
        self.assertEqual(transfer.state, 5)
        self.assertFalse(transfer.fields["RglRoomReady"])
        transfer.step()
        self.assertEqual(transfer.state, 1)
        transfer.step()
        self.assertEqual(transfer.state, 2)
        transfer.move_base()
        transfer.step()
        self.assertEqual(transfer.state, 4)
        transfer.step()
        self.land(transfer, second)
        self.assertEqual(transfer.teleport_attempts, [first, HOLD, second])
        self.assertEqual(transfer.fields["RglRoomRejectedStarts"], [first])
        self.assertTrue(transfer.fields["RglRoomUsedStartBackup"])
        self.close(transfer, 11)
        next_room = room_by_id("inferno", "Batroost")
        _, streams, candidates = self.stream(next_room, stage=12, transfer=transfer)
        layer, name, point = candidates[0]
        self.assertEqual(transfer.fields["RglRoomRejectedStarts"], [])
        self.assertFalse(transfer.fields["RglRoomSawLiveStart"])
        self.assertFalse(transfer.fields["RglRoomUsedStartBackup"])
        self.assertEqual(float(transfer.fields["RglRoomStartBackupAt"]), 0)
        transfer.place_marker(streams[layer], name, point)
        transfer.step()
        self.land(transfer, point)
        self.assertTrue(transfer.fields["RglRoomSawLiveStart"])
        self.assertFalse(transfer.fields["RglRoomUsedStartBackup"])
        self.assertEqual(transfer.fields["RglRoomToken"], "stage-12")

    def test_native_marker_seen_in_old_room_does_not_suppress_next_room_backup(self):
        old_room = room_by_id("inferno", "Batroost")
        transfer, streams, candidates = self.stream(old_room)
        layer, name, point = candidates[0]
        transfer.place_marker(streams[layer], name, point)
        transfer.step()
        self.land(transfer, point)
        self.assertTrue(transfer.fields["RglRoomSawLiveStart"])
        self.close(transfer, 11)

        next_room = room_by_id("inferno", "DemonDen")
        _, _, candidates = self.stream(next_room, stage=12, transfer=transfer)
        point = candidates[0][2]
        transfer.step()
        self.assertFalse(transfer.fields["RglRoomSawLiveStart"])
        self.assertEqual(transfer.state, 4)
        transfer.step(1.5)
        self.land(transfer, point)
        self.assertTrue(transfer.fields["RglRoomUsedStartBackup"])


if __name__ == "__main__":
    unittest.main()
