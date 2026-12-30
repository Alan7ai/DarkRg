"""Read hidden PlayerStarts without adding them to the visible actor scan."""

import unittest

from test_room_transfer import CATALOG, HOLD, LAYERS, Transform, WorldObject, add
from test_verified_start import DelayedStarts, VERIFIED
from rgl_room_adapter import early_starts


UNVERIFIED = {
    room["id"]: (room, stage)
    for kind, stage in (("normal", 1), ("boss", 5))
    for room in CATALOG["ruins"][kind]
    if room["layers"]["D"] not in VERIFIED
    and any(candidate["kind"] == "playerStart" for candidate in room["spawnCandidates"])
}


class HiddenStarts(DelayedStarts):
    def __init__(self):
        super().__init__()
        self.soft_lookups = []

    def native(self, node):
        if node.props["name"] == "Conv_SoftObjectReferenceToObject":
            path = self.evaluate(node.props["args"]["SoftObject"])
            for stream in self.streams:
                if path.startswith(stream.level.path + "."):
                    self.soft_lookups.append((path, stream.layer, stream.loaded, stream.visible))
                    break
        return super().native(node)

    def put_hidden_marker(self, stream, name, transform, *, kind="DCPlayerStart", outer=None, parent=None):
        path = stream.level.path + "." + name
        root = WorldObject("CollisionComponent", parent=parent, relative_transform=transform)
        actor = WorldObject(name, "/Script/DungeonCrawler." + kind, path=path, level=stream.level,
                            outer=stream.level if outer is None else outer, root=root)
        self.soft_objects[path] = actor
        return actor


class EarlyStartTest(unittest.TestCase):
    def stream(self, suffix, transfer=None, stage=None):
        transfer = transfer or HiddenStarts()
        room, default_stage = UNVERIFIED["Id_DungeonModule_Ruins_" + suffix]
        stage = default_stage if stage is None else stage
        transfer.request(stage, room)
        transfer.step()
        self.assertEqual(transfer.state, 3)
        for stream in tuple(transfer.streams):
            transfer.unload(stream)
        transfer.step()
        self.assertEqual(transfer.state, 4)
        [candidate] = room["spawnCandidates"]
        layer, name = candidate["layer"], candidate["objectName"]
        streams = transfer.registered_rooms[stage]
        return transfer, streams, room, layer, name

    def pump(self, transfer, streams, limit=16, *, land=False):
        for _ in range(limit):
            if transfer.state not in (4, 5):
                break
            if transfer.state == 5:
                if not land:
                    break
                transfer.move_base()
            for layer in LAYERS:
                transfer.stream_event(streams[layer])
            transfer.step()

    def prime_loaded_layers(self, transfer, streams):
        for stream in streams.values():
            transfer.stream_event(stream)
        transfer.step()

    def assert_captured(self, transfer, stream, room, marker, layer):
        self.assertIs(transfer.fields["RglRoomEarlyLevel"], stream.level)
        self.assertEqual(transfer.fields["RglRoomEarlyLayer"], layer)
        self.assertEqual(transfer.fields["RglRoomEarlyName"], marker.name)
        self.assertEqual(transfer.fields["RglRoomEarlyToken"], f"stage-{stream.stage}")
        self.assertEqual(transfer.fields["RglRoomEarlyPath"], room["layers"][layer])
        self.assertIsNone(transfer.fields["RglRoomEarlyActor"])
        self.assertIn((marker.path, layer, True, False), transfer.soft_lookups)
        self.assertNotIn(marker, transfer.actors)

    def test_catalog_compiles_only_nine_exact_unverified_ruins_bindings(self):
        sets = early_starts()
        expected = {}
        for room, _ in UNVERIFIED.values():
            [marker] = room["spawnCandidates"]
            path = room["layers"]
            expected[path["D"]] = (path["A"], path["S"], marker["layer"], marker["objectName"])
        self.assertEqual(sets, expected)
        self.assertEqual(len(sets), 9)
        self.assertEqual(sum(entry[2] == "A" for entry in sets.values()), 2)
        self.assertFalse(sets.keys() & VERIFIED.keys())

    def test_all_nine_rooms_use_the_exact_masked_layer_and_real_marker_name(self):
        self.assertEqual(len(UNVERIFIED), 9)
        for room_id in UNVERIFIED:
            with self.subTest(room=room_id):
                suffix = room_id.removeprefix("Id_DungeonModule_Ruins_")
                transfer, streams, room, layer, name = self.stream(suffix)
                stream = streams[layer]
                pose = Transform((315, -175, 90), (0, 35, 0))
                marker = transfer.put_hidden_marker(stream, name, pose)
                point = add(stream.position, pose.location)
                transfer.place_floor(stream.stage, point)
                self.assertFalse(stream.want_visible)
                self.pump(transfer, streams)
                self.assert_captured(transfer, stream, room, marker, layer)
                self.assertTrue(all(stream.visible for stream in streams.values()))
                self.assertEqual(transfer.state, 5)
                self.assertFalse(transfer.fields["RglRoomReady"])
                self.assertEqual(transfer.teleport_attempts, [point])
                self.assertTrue(transfer.fields["RglRoomUsedEarlyStart"])
                self.assertEqual(transfer.pawn.rotation, pose.rotation)
                self.pump(transfer, streams, land=True)
                self.assertEqual(transfer.state, 6)
                self.assertTrue(transfer.inspect())

    def test_wrong_identity_or_unreadable_root_is_rejected(self):
        for problem in ("other-outer", "class", "unlisted", "different-full-path", "parent", "missing-root"):
            with self.subTest(problem=problem):
                transfer, streams, _, layer, name = self.stream("BanditCamp")
                stream = streams[layer]
                pose = Transform((315, -175, 90))
                marker = transfer.put_hidden_marker(
                    stream, "DCPlayerStart_0" if problem == "unlisted" else name, pose,
                    kind="Actor" if problem == "class" else "DCPlayerStart",
                    outer=streams["A"].level if problem == "other-outer" else None,
                    parent=WorldObject("attached to another scene root") if problem == "parent" else None,
                )
                if problem == "missing-root":
                    marker.root = None
                if problem == "different-full-path":
                    marker.path += "_other"
                transfer.place_floor(stream.stage, add(stream.position, pose.location))
                self.pump(transfer, streams)
                self.assertTrue(all(stream.visible for stream in streams.values()))
                self.assertIsNone(transfer.fields["RglRoomEarlyLevel"])
                self.assertIsNone(transfer.fields["RglRoomEarlyActor"])
                self.assertFalse(transfer.fields["RglRoomUsedEarlyStart"])
                self.assertEqual(transfer.pawn.position, HOLD)
                self.assertEqual(transfer.teleport_attempts, [])
                self.assertNotIn(marker, transfer.actors)

    def test_hidden_root_already_in_world_space_is_not_transformed_twice(self):
        transfer, streams, room, layer, name = self.stream("Armory")
        stream = streams[layer]
        point = add(stream.position, (315, -175, 90))
        pose = Transform(point, (0, -135, 0))
        marker = transfer.put_hidden_marker(stream, name, pose)
        transfer.place_floor(stream.stage, point)
        self.pump(transfer, streams)
        self.assert_captured(transfer, stream, room, marker, layer)
        self.assertEqual(transfer.state, 5)
        self.assertEqual(transfer.teleport_attempts, [point])
        self.assertEqual(transfer.pawn.rotation, pose.rotation)

    def test_zero_hidden_root_is_not_a_position_and_valid_root_still_needs_ground(self):
        for location, captured in (((0, 0, 0), False), ((315, -175, 90), True)):
            with self.subTest(location=location):
                transfer, streams, _, layer, name = self.stream("Armory")
                stream = streams[layer]
                marker = transfer.put_hidden_marker(stream, name, Transform(location))
                if not captured:
                    transfer.place_floor(stream.stage, stream.position)
                self.pump(transfer, streams)
                self.assertIn((marker.path, layer, True, False), transfer.soft_lookups)
                self.assertEqual(transfer.fields["RglRoomEarlyLevel"] is stream.level, captured)
                self.assertEqual(transfer.state, 4)
                self.assertEqual(transfer.teleport_attempts, [])

    def test_capture_excludes_both_ends_of_each_room_bound(self):
        for location in ((-1500, 5, 90), (1500, 5, 90), (5, -1500, 90), (5, 1500, 90),
                         (5, 5, -2400), (5, 5, 4800)):
            with self.subTest(location=location):
                transfer, streams, _, layer, name = self.stream("Armory")
                stream = streams[layer]
                transfer.put_hidden_marker(stream, name, Transform(location))
                transfer.place_floor(stream.stage, add(stream.position, location))
                self.pump(transfer, streams)
                self.assertIsNone(transfer.fields["RglRoomEarlyLevel"])
                self.assertEqual(transfer.state, 4)
                self.assertEqual(transfer.teleport_attempts, [])

    def test_visible_live_start_overrides_previously_captured_hidden_pose(self):
        transfer, streams, room, layer, name = self.stream("Armory")
        stream = streams[layer]
        hidden = Transform((250, -200, 95), (0, 30, 0))
        marker = transfer.put_hidden_marker(stream, name, hidden)
        point = add(stream.position, hidden.location)
        transfer.place_floor(stream.stage, point)
        self.prime_loaded_layers(transfer, streams)
        self.assert_captured(transfer, stream, room, marker, layer)
        self.assertFalse(stream.visible)
        live = add(point, (35, 40, 5))
        transfer.place_marker(stream, name, live)
        self.pump(transfer, streams)
        self.assertEqual(transfer.state, 5)
        self.assertEqual(transfer.teleport_attempts, [live])
        self.assertTrue(transfer.fields["RglRoomSawLiveStart"])
        self.assertFalse(transfer.fields["RglRoomUsedEarlyStart"])

    def test_visible_live_start_rejection_does_not_use_captured_pose(self):
        transfer, streams, room, layer, name = self.stream("Armory")
        stream = streams[layer]
        hidden = Transform((250, -200, 95))
        marker = transfer.put_hidden_marker(stream, name, hidden)
        point = add(stream.position, hidden.location)
        transfer.place_floor(stream.stage, point)
        self.prime_loaded_layers(transfer, streams)
        self.assert_captured(transfer, stream, room, marker, layer)
        live = add(point, (35, 40, 5))
        actor = transfer.place_marker(stream, name, live)
        transfer.blocked_teleports.add(live)
        self.pump(transfer, streams, limit=1)
        self.assertEqual(transfer.teleport_attempts, [live])
        transfer.actors.remove(actor)
        self.pump(transfer, streams)
        self.assertEqual(transfer.teleport_attempts, [live])
        self.assertFalse(transfer.fields["RglRoomUsedEarlyStart"])

    def test_early_pose_rechecks_current_token_package_and_loaded_level(self):
        for field in ("RglRoomEarlyToken", "RglRoomEarlyPackage", "RglRoomEarlyLevel"):
            with self.subTest(field=field):
                transfer, streams, room, layer, name = self.stream("Armory")
                stream = streams[layer]
                pose = Transform((250, -200, 95))
                marker = transfer.put_hidden_marker(stream, name, pose)
                transfer.place_floor(stream.stage, add(stream.position, pose.location))
                self.prime_loaded_layers(transfer, streams)
                self.assert_captured(transfer, stream, room, marker, layer)
                stale = {"RglRoomEarlyToken": "previous-token", "RglRoomEarlyPackage": streams["S"].name,
                         "RglRoomEarlyLevel": streams["S"].level}
                transfer.fields[field] = stale[field]
                self.pump(transfer, streams)
                self.assertFalse(transfer.fields["RglRoomUsedEarlyStart"])
                self.assertEqual(transfer.teleport_attempts, [])

    def test_next_room_cannot_consume_the_last_rooms_captured_root(self):
        transfer, streams, _, layer, name = self.stream("Armory")
        stream = streams[layer]
        pose = Transform((250, -200, 95))
        transfer.put_hidden_marker(stream, name, pose)
        transfer.place_floor(stream.stage, add(stream.position, pose.location))
        self.pump(transfer, streams, land=True)
        self.assertEqual(transfer.state, 6)
        self.assertTrue(transfer.fields["RglRoomUsedEarlyStart"])
        transfer.run("RglCloseRoom", Token="stage-1")
        transfer.step()
        self.assertEqual(transfer.state, 2)
        transfer.move_base()
        transfer.step()
        self.assertEqual(transfer.state, 3)
        for old in tuple(transfer.streams):
            transfer.unload(old)
        transfer.step()
        self.assertEqual(transfer.state, 0)
        transfer.teleport_attempts.clear()

        _, next_streams, _, _, _ = self.stream("Forest_01", transfer, stage=2)
        self.assertIsNone(transfer.fields["RglRoomEarlyLevel"])
        self.assertFalse(transfer.fields["RglRoomUsedEarlyStart"])
        self.pump(transfer, next_streams)
        self.assertEqual(transfer.fields["RglRoomToken"], "stage-2")
        self.assertIsNone(transfer.fields["RglRoomEarlyLevel"])
        self.assertEqual(transfer.teleport_attempts, [])


if __name__ == "__main__":
    unittest.main()
