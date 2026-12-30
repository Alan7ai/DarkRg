"""Headless, editor-only checks against the compiled room and platform graphs."""

from contextlib import contextmanager
import json
import math
from pathlib import Path
import sys
import traceback

import unreal as u


sys.dont_write_bytecode = True
Q = Path(__file__).resolve().parents[2]
D = Q.parent
PROJECT = D / "research/lower-floor-3744/LowerFloor3744.uproject"
REPORT = PROJECT.parent / "Saved/Package3744/rgl-arrival-editor.json"
RUNNER = "/Game/DNDLocal/LowerFloor/BP_DNDRglRun3745"
PLATFORM = "/Game/DNDLocal/LowerFloor/BP_DNDRglHold3745"
STREAM_MAP = "/Engine/Maps/Entry"
ORIGIN = u.Vector(6500, 3600, 450)
HOLD_ANCHOR = u.Vector(-18000, 0, 2400)
WAIT_ON_HOLD = 2
MOVING_TO_HOLD = 1
LOADING = 4
LANDING = 5
EPSILON_CM = 0.75


class EnvironmentUnavailable(RuntimeError):
    """The isolated editor could not provide a required fixture facility."""


def number(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def vec_close(a, b, tolerance=EPSILON_CM):
    return all(abs(x - y) <= tolerance for x, y in zip(number(a), number(b), strict=True))


def world_point(origin, x=0, y=0, z=0):
    return u.Vector(origin.x + x, origin.y + y, origin.z + z)


def path(obj):
    return obj.get_path_name() if obj else None


def valid(obj):
    return bool(obj and u.SystemLibrary.is_valid(obj))


def hit_details(hit):
    # Use the documented Kismet output order rather than FHitResult internals.
    blocking, _, _, distance, _, impact, _, _, _, actor, component, *_ = (
        u.get_default_object(u.load_class(None, "/Script/Engine.GameplayStatics")).call_method(
            "BreakHitResult", (hit,))
    )
    return {"blocking": bool(blocking), "actor": path(actor), "component": path(component),
            "impact": number(impact), "distance": float(distance)}, actor, component


class ArrivalSession:
    def __init__(self, world, report):
        self.world = world
        self.report = report
        self.subsystem = u.get_editor_subsystem(u.EditorActorSubsystem)
        self.actor_order = []
        self.runner = None
        self.stream = None
        self.stream_level = None
        self.stream_floor = None
        self.other_levels = []

    def result(self, name, function):
        try:
            evidence = function()
        except EnvironmentUnavailable as exc:
            self.report["checks"][name] = {"status": "blocked", "reason": str(exc)}
        except Exception:
            self.report["checks"][name] = {"status": "failed", "error": traceback.format_exc()}
        else:
            self.report["checks"][name] = {"status": "passed", "evidence": evidence}

    def spawn(self, actor_class, position):
        actor = self.subsystem.spawn_actor_from_class(actor_class, position, u.Rotator(), transient=True)
        assert valid(actor), actor_class
        self.actor_order.append(actor)
        return actor

    def destroy(self, actor):
        if valid(actor):
            assert self.subsystem.destroy_actor(actor), path(actor)
        if actor in self.actor_order:
            self.actor_order.remove(actor)

    @contextmanager
    def actors_to_clean(self):
        first = len(self.actor_order)
        try:
            yield
        finally:
            for actor in reversed(self.actor_order[first:]):
                self.destroy(actor)

    def get(self, key):
        return self.runner.get_editor_property(key)

    def set(self, **fields):
        system = u.get_default_object(u.load_class(None, "/Script/Engine.KismetSystemLibrary"))
        for key, value in fields.items():
            # Authored graph fields are Blueprint-read/write but not
            # instance-editable in the editor's details panel.
            if isinstance(value, list):
                array = self.get(key)
                array.clear()
                for item in value:
                    array.append(item)
            else:
                kind = {bool: "Bool", int: "Int", float: "Double", str: "String",
                        u.Vector: "Vector", u.Rotator: "Rotator"}.get(type(value), "Object")
                system.call_method("Set" + kind + "PropertyByName", (self.runner, key, value))
            actual = self.get(key)
            if isinstance(value, u.Vector):
                assert vec_close(actual, value), (key, actual, value)
            elif isinstance(value, u.Rotator):
                assert all(abs(getattr(actual, axis) - getattr(value, axis)) < 0.01
                           for axis in ("pitch", "yaw", "roll")), (key, actual, value)
            elif isinstance(value, list):
                assert list(actual) == value, (key, actual, value)
            else:
                assert actual == value, (key, actual, value)

    def call(self, name, *args):
        return self.runner.call_method(name, args)

    def line(self, center, above=40, below=250, ignore=()):
        event = u.SystemLibrary.line_trace_single(
            self.runner, world_point(center, z=above), world_point(center, z=-below),
            u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, list(ignore), u.DrawDebugTrace.NONE, True,
        )
        # The UE Python bridge folds a Boolean success return and an out
        # structure into the structure on success or None on failure.
        if event is None:
            return False, {"blocking": False}, None, None
        details, actor, component = hit_details(event)
        assert details["blocking"], details
        return True, details, actor, component

    def floor(self, position, x_half=400, y_half=400, depth=20):
        actor = self.spawn(u.Actor, position)
        box = actor.call_method("AddComponentByClass", (u.BoxComponent.static_class(), False, u.Transform(), False))
        assert isinstance(box, u.BoxComponent)
        box.set_box_extent(u.Vector(x_half, y_half, depth), False)
        box.set_collision_profile_name("BlockAll", False)
        box.set_world_location(world_point(position, z=-depth), False, True)
        return actor, box

    def setup(self):
        runner_class = u.EditorAssetLibrary.load_blueprint_class(RUNNER)
        platform_class = u.EditorAssetLibrary.load_blueprint_class(PLATFORM)
        assert runner_class and platform_class, "Compile the branch's real assets before running."
        self.report["assets"] = {"manager": path(runner_class), "platform": path(platform_class)}
        assert not u.GameplayStatics.get_player_controller(self.world, 0), "Expected a non-PIE world."
        self.runner = self.spawn(runner_class, world_point(ORIGIN, z=6200))
        self.platform = self.spawn(platform_class, HOLD_ANCHOR)
        self.pawn = self.spawn(u.Character, world_point(HOLD_ANCHOR, x=800, z=130))
        # Supply a genuine authority-side controller for SetControlRotation.
        # Never possess or add a local player in this unsaved editor world.
        # AIController is a non-placeable runtime actor, unlike Character.
        gameplay = u.get_default_object(u.load_class(None, "/Script/Engine.GameplayStatics"))
        transform = u.Transform(location=world_point(ORIGIN, z=9800))
        scale = u.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
        deferred = gameplay.call_method("BeginDeferredActorSpawnFromClass", (
            self.world, u.AIController.static_class(), transform,
            u.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, self.runner, scale))
        assert valid(deferred)
        self.actor_order.append(deferred)
        self.controller = gameplay.call_method("FinishSpawningActor", (deferred, transform, scale))
        assert valid(self.controller) and self.controller == deferred
        assert self.pawn.has_authority() and self.runner.has_authority()
        caps = self.pawn.get_editor_property("capsule_component")
        self.height = float(caps.get_scaled_capsule_half_height())
        self.radius = float(caps.get_scaled_capsule_radius())
        self.movement = self.pawn.get_editor_property("character_movement")
        assert caps and self.movement and self.height > self.radius > 0
        self.movement.set_editor_property("run_physics_with_no_controller", True)
        self.movement.set_updated_component(caps)
        self.hold_center = world_point(HOLD_ANCHOR, z=self.height + 3)
        self.set(
            RglRoomPawn=self.pawn, RglRoomController=self.controller,
            RglRoomHoldFloor=self.platform, RglRoomHoldLocation=self.hold_center,
            RglRoomHoldRotation=u.Rotator(), RglRoomTraceIgnore=[self.pawn],
        )
        return {"capsule_radius": self.radius, "capsule_half_height": self.height,
                "anchor": number(HOLD_ANCHOR), "requested_center": number(self.hold_center)}

    def position(self, world_position):
        self.pawn.set_actor_location(world_position, False, True)
        result = self.pawn.get_actor_location()
        assert vec_close(world_position, result), (number(world_position), number(result))

    def movement_base(self):
        return u.Pawn.get_movement_base_actor(self.pawn)

    def walk_at(self, world_position):
        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        self.position(world_position)
        # The engine's MOVE_Walking transition calls FindFloor, adjusts
        # floor height and sets MovementBase from the collision hit.
        self.movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        return self.movement_base()

    def set_room_state(self, state):
        self.set(
            RglRoomState=state, RglRoomDeadline=u.GameplayStatics.get_time_seconds(self.runner) + 30,
            RglRoomReady=False, RglRoomClosing=False,
        )

    def check_platform_geometry(self):
        boxes = self.platform.get_components_by_class(u.BoxComponent)
        assert len(boxes) == 5, [path(box) for box in boxes]
        assert all(str(box.get_collision_profile_name()) == "BlockAll" for box in boxes)
        hit, details, actor, component = self.line(self.hold_center, ignore=[self.pawn])
        assert hit and actor == self.platform and component in boxes, details
        assert vec_close(u.Vector(*details["impact"]), HOLD_ANCHOR), details
        walls = []
        start = world_point(self.hold_center, z=25)
        for x, y in ((480, 0), (-480, 0), (0, 480), (0, -480)):
            hit, owner, wall = self.sweep(start, world_point(start, x=x, y=y))
            assert hit["blocking"] and owner == self.platform and wall in boxes and wall != component, hit
            walls.append(hit)
        assert len({hit["component"] for hit in walls}) == 4, walls
        return {"box_count": len(boxes), "floor": details, "capsule_sweeps": walls}

    def check_missing_local_player(self):
        # The public product entry must refuse a plain editor-world pawn.
        assert not u.GameplayStatics.get_player_pawn(self.world, 0)
        before = self.pawn.get_actor_location()
        self.call("RglPrepareHold3745", self.pawn)
        self.set(RglOnHold3745=True)
        self.call("RglEnterHold3745", self.pawn, None)
        assert not self.get("RglOnHold3745")
        assert self.get("RglHoldFloor3745") is None
        assert vec_close(self.pawn.get_actor_location(), before)
        self.call("RglCaptureInitialRoom", self.pawn)
        assert not self.get("RglRoomAdoptedInitial")
        return {"calls": ["RglPrepareHold3745", "RglEnterHold3745", "RglCaptureInitialRoom"],
                "position": number(before), "adopted": False}

    def check_foreign_floor(self):
        self.set_room_state(MOVING_TO_HOLD)
        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        source = world_point(HOLD_ANCHOR, x=800, z=130)
        self.position(source)
        with self.actors_to_clean():
            decoy, _ = self.floor(world_point(HOLD_ANCHOR, z=28), x_half=100, y_half=100)
            hit, details, owner, _ = self.line(self.hold_center, ignore=[self.pawn])
            assert hit and owner == decoy and owner != self.platform, details
            self.call("RglRoomMoveToHold")
            assert vec_close(self.pawn.get_actor_location(), source)
            assert self.get("RglRoomState") == MOVING_TO_HOLD
            assert not self.get("RglRoomReady")
        return {"decoy_hit": details, "unchanged_position": number(source), "state": MOVING_TO_HOLD}

    def check_platform_transfer(self):
        self.set_room_state(MOVING_TO_HOLD)
        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        self.position(world_point(HOLD_ANCHOR, x=800, z=130))
        self.call("RglRoomMoveToHold")
        center = self.pawn.get_actor_location()
        assert vec_close(center, self.hold_center), (number(center), number(self.hold_center))
        assert self.get("RglRoomState") == WAIT_ON_HOLD and not self.get("RglRoomReady")
        assert abs(center.z - HOLD_ANCHOR.z - self.height - 3) <= EPSILON_CM
        return {"post_teleport_center": number(center),
                "capsule_clearance": center.z - self.height - HOLD_ANCHOR.z, "state": WAIT_ON_HOLD}

    def check_platform_landing(self):
        self.set_room_state(WAIT_ON_HOLD)
        # Test the room's real post-hold retry branch. It doesn't start
        # additional loads or enter the gameplay director.
        self.set(RglRoomRetrySpawn=True)
        with self.actors_to_clean():
            remote = world_point(HOLD_ANCHOR, x=1100)
            decoy, _ = self.floor(remote)
            on_decoy = world_point(remote, z=self.height + 3)
            observed = self.walk_at(on_decoy)
            if not observed:
                raise EnvironmentUnavailable("Editor Character did not establish the synthetic movement base.")
            assert observed == decoy, path(observed)
            self.call("RglRoomWaitOnHold")
            assert self.get("RglRoomState") == WAIT_ON_HOLD and self.get("RglRoomRetrySpawn")
            decoy_path = path(observed)
            actual = self.walk_at(self.hold_center)
            assert actual == self.platform, (path(actual), path(self.platform))
            self.call("RglRoomWaitOnHold")
            assert self.get("RglRoomState") == LOADING and not self.get("RglRoomRetrySpawn")
            assert not self.get("RglRoomReady")
        return {"decoy_base": decoy_path, "accepted_base": path(actual),
                "settled_center": number(self.pawn.get_actor_location()), "retry_state": LOADING}

    def check_floor_rejection(self):
        self.set_room_state(LOADING)
        self.set(RglRoomOrigin=ORIGIN, RglRoomRotation=u.Rotator())
        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        source = world_point(ORIGIN, x=-2800, z=180)
        self.position(source)
        with self.actors_to_clean():
            decoy, _ = self.floor(ORIGIN)
            hit, details, owner, _ = self.line(ORIGIN, ignore=[self.pawn])
            assert hit and owner == decoy
            self.call("RglRoomTrySpawn", ORIGIN, u.Rotator(), True)
            assert vec_close(self.pawn.get_actor_location(), source)
            assert self.get("RglRoomState") == LOADING and not self.get("RglRoomReady")
        return {"physical_hit": details, "unchanged_position": number(source)}

    def sweep(self, start, end):
        self.position(start)
        hit = self.pawn.set_actor_location(end, True, False)
        assert hit is not None, "Sweep could not move from its initial capsule center."
        details, owner, component = hit_details(hit)
        details["end"] = number(self.pawn.get_actor_location())
        return details, owner, component

    def check_perimeter(self):
        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        yaw = 37
        self.set(RglRoomOrigin=ORIGIN, RglRoomRotation=u.Rotator(yaw=yaw))
        self.call("RglPrepareRoomSafety")
        assert self.get("RglSafetyReady") and self.get("RglSafetySuppressionOk")
        names = ("East", "West", "North", "South")
        clockwise = math.radians(yaw)
        cosine, sine = math.cos(clockwise), math.sin(clockwise)
        axes = tuple(
            (x * cosine - y * sine, x * sine + y * cosine)
            for x, y in ((2250, 0), (-2250, 0), (0, 2250), (0, -2250))
        )
        start = world_point(ORIGIN, z=260)
        before = {}
        after = {}
        try:
            for name, (dx, dy) in zip(names, axes, strict=True):
                target = world_point(start, x=dx, y=dy)
                hit, owner, component = self.sweep(start, target)
                assert hit["blocking"] and owner == self.runner and isinstance(component, u.BoxComponent), hit
                assert component.get_name().startswith("RglBoundary" + name), hit
                assert not vec_close(u.Vector(*hit["end"]), target), hit
                before[name] = hit
            assert len({hit["component"] for hit in before.values()}) == 4, before
        finally:
            self.call("RglRetireRoomSafety")
        assert not self.get("RglSafetyReady")
        for name, (dx, dy) in zip(names, axes, strict=True):
            target = world_point(start, x=dx, y=dy)
            hit, _, _ = self.sweep(start, target)
            assert not hit["blocking"] and vec_close(u.Vector(*hit["end"]), target), hit
            after[name] = hit
        return {"yaw": yaw, "blocked_capsule_sweeps": before, "after_retirement": after}

    def attach_floor(self):
        levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
        if not levels:
            raise EnvironmentUnavailable("Level Editor subsystem is unavailable.")
        persistent = levels.get_current_level()
        assert persistent and self.pawn.get_level() == persistent, path(persistent)
        persistent_name = path(persistent).split(".", 1)[0].rsplit("/", 1)[-1]
        if not (Path(u.Paths.convert_relative_path_to_full(u.Paths.engine_content_dir())) / "Maps/Entry.umap").is_file():
            raise EnvironmentUnavailable("The stock Engine Entry map is not available.")
        stream = u.EditorLevelUtils.add_level_to_world(self.world, STREAM_MAP, u.LevelStreamingDynamic)
        if not stream:
            raise EnvironmentUnavailable("Editor Level Utils did not attach the existing Engine Entry map.")
        self.stream = stream
        assert isinstance(stream, u.LevelStreamingDynamic), path(stream)
        self.stream_level = stream.get_loaded_level()
        if not self.stream_level or not stream.is_level_loaded():
            raise EnvironmentUnavailable("The editor did not realize the attached Engine Entry sublevel.")
        level_name = STREAM_MAP.rsplit("/", 1)[1]
        if not levels.set_current_level_by_name(level_name) or levels.get_current_level() != self.stream_level:
            raise EnvironmentUnavailable("The editor would not make the attached level current.")
        try:
            owner, self.floor_box = self.floor(ORIGIN, x_half=1550, y_half=400)
            self.stream_floor = owner
        finally:
            assert levels.set_current_level_by_name(persistent_name)
            assert levels.get_current_level() == persistent
        assert owner.get_level() == self.stream_level, (path(owner.get_level()), path(self.stream_level))
        self.set(RglRoomA=self.stream, RglRoomOrigin=ORIGIN, RglRoomRotation=u.Rotator())

    def check_owned_spawn(self):
        self.attach_floor()
        self.set_room_state(LOADING)
        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        source = world_point(ORIGIN, x=-2800, z=180)
        self.position(source)
        outside = world_point(ORIGIN, x=1520)
        hit, outside_trace, owner, _ = self.line(outside, ignore=[self.pawn])
        assert hit and owner == self.stream_floor, outside_trace
        self.call("RglRoomTrySpawn", outside, u.Rotator(), True)
        assert self.get("RglRoomState") == LOADING and vec_close(self.pawn.get_actor_location(), source)
        with self.actors_to_clean():
            decoy, _ = self.floor(world_point(ORIGIN, z=28))
            hit, false_trace, owner, _ = self.line(ORIGIN, ignore=[self.pawn])
            assert hit and owner == decoy and owner.get_level() != self.stream_level, false_trace
            self.call("RglRoomTrySpawn", ORIGIN, u.Rotator(), True)
            assert self.get("RglRoomState") == LOADING and vec_close(self.pawn.get_actor_location(), source)
        hit, owned_trace, owner, _ = self.line(ORIGIN, ignore=[self.pawn])
        assert hit and owner == self.stream_floor, owned_trace
        self.call("RglRoomTrySpawn", ORIGIN, u.Rotator(), True)
        center = self.pawn.get_actor_location()
        assert self.get("RglRoomState") == LANDING and not self.get("RglRoomReady")
        assert vec_close(center, world_point(ORIGIN, z=self.height + 5)), number(center)
        return {"stream": path(self.stream), "level": path(self.stream_level),
                "editor_stream_visible": self.stream.is_level_visible(),
                "outside_room_hit": outside_trace, "persistent_decoy_hit": false_trace,
                "owned_hit": owned_trace, "post_teleport_center": number(center),
                "capsule_clearance": center.z - ORIGIN.z - self.height}

    def three_streams(self):
        assert self.stream_floor and self.stream_level
        for layer, package in (("D", "L_CryptHallwayNav3742"), ("S", "L_CryptNavigation3742")):
            name = "/Game/DNDLocal/LowerFloor/" + package
            stream = u.EditorLevelUtils.add_level_to_world(self.world, name, u.LevelStreamingDynamic)
            assert stream and stream.is_level_loaded() and stream.is_level_visible(), name
            self.other_levels.append((stream, stream.get_loaded_level()))
            self.set(**{"RglRoom" + layer: stream})
        levels = [self.stream_level] + [level for _, level in self.other_levels]
        assert len({path(level) for level in levels}) == 3
        for layer in ("A", "D", "S"):
            stream = self.get("RglRoom" + layer)
            stream.call_method("SetShouldBeLoaded", (True,))
            assert stream.call_method("ShouldBeLoaded", ()) and stream.is_level_visible(), layer
        return levels

    def check_landing_ready(self):
        # The three real ULevel instances have no original dungeon content.
        # This checks the compiled post-teleport handoff, never a possessed
        # player's join or the presence of the client's original markers.
        assert self.get("RglRoomState") == LANDING
        assert self.walk_at(self.pawn.get_actor_location()) == self.stream_floor
        self.call("RglRoomWaitForLanding")
        assert self.get("RglRoomState") == LANDING and not self.get("RglRoomReady")
        levels = self.three_streams()
        self.controller.set_ignore_move_input(True)
        self.controller.set_ignore_move_input(True)
        self.set(RglRoomMoveLocked=True)
        self.call("RglRoomWaitForLanding")
        assert self.get("RglRoomReady") and self.get("RglRoomState") == 6
        assert self.get("RglSafetySuppressionOk") and not self.get("RglRoomMoveLocked")
        for layer, expected in zip(("A", "D", "S"), levels, strict=True):
            assert self.get("RglRoomReadyLevel" + layer) == expected, layer
        assert self.controller.is_move_input_ignored(), "An unrelated input lock was removed"
        self.call("RglReleaseRoomMovement")
        assert self.controller.is_move_input_ignored(), "The same lock was released twice"
        self.controller.set_ignore_move_input(False)
        assert not self.controller.is_move_input_ignored()
        self.call("RglInspectReadyRoom")
        assert not self.get("RglRoomStillLive"), "No real local ownership is present"
        return {"level_paths": [path(level) for level in levels], "missing_layers_waited": True,
                "ready_when_complete": True, "unrelated_move_lock_preserved": True}

    def check_all_chamber_positions(self):
        import itertools
        assert len(self.other_levels) == 2 and self.get("RglRoomReady")
        examples = json.loads((REPORT.parent / "rgl-fixtures.json").read_text(encoding="utf-8"))
        catalog = json.loads((Q / "rooms/rooms.json").read_text(encoding="utf-8"))
        native = {row["id"]: row for floor in catalog["floors"].values()
                  for row in itertools.chain(floor["normal"], floor["boss"])}
        boss_ids = {row["id"] for floor in catalog["floors"].values() for row in floor["boss"]}
        evidence = json.loads((Q / "tests/spawn_coordinates/evidence.json").read_text(encoding="utf-8"))
        assert evidence["coordinateOrder"] == ["x", "y", "z"]
        assert evidence["rotationOrder"] == ["pitch", "yaw", "roll"]
        markers = {(row["room"], row["objectName"]): row for row in evidence["rows"] if row["kind"] == "playerStart"}
        seen = set()
        cases = []
        self.floor_box.set_box_extent(u.Vector(1560, 1560, 20), False)
        for deck in examples:
            stages = deck["deck"]["stages"]
            assert len(stages) == 15
            for stage in stages:
                index = stage["index"]
                boss_rooms = [card["id"] in boss_ids for card in stage["rooms"]]
                if index in (5, 10):
                    assert boss_rooms == [False, False, True], (index, boss_rooms)
                    assert all(card["boon"] for card in stage["rooms"]), index
                elif index == 15:
                    assert boss_rooms == [True], boss_rooms
                origin = u.Vector(float(stage["originX"]), float(stage["originY"]), 0)
                for card in stage["rooms"]:
                    for point in native[card["id"]]["spawnCandidates"]:
                        name = point.get("objectName", "floor")
                        key = (card["id"], name)
                        if key in seen:
                            continue
                        seen.add(key)
                        # Undecoded native markers get a synthetic center.
                        # Never report these as known gameplay coordinates.
                        fallback = point["kind"] == "observedFloor"
                        coords = point["location"]
                        facing = u.Rotator()
                        if not fallback:
                            proof = markers[key]
                            assert proof["sha256"] == native[card["id"]]["layerSha256"][point["layer"]]
                            assert proof["layer"] == point["layer"] and proof["exportIndex"] == point["exportIndex"]
                            coords = coords or proof["location"]
                            if proof["rotation"] is not None:
                                pitch, yaw, roll = proof["rotation"]
                                facing = u.Rotator(pitch=pitch, yaw=yaw, roll=roll)
                        kind = "floor" if fallback else "measured-marker" if coords else "synthetic-marker"
                        local = u.Vector(*(coords or (0, 0, self.height + 3)))
                        target = world_point(origin, *number(local))
                        floor_z = target.z if fallback else target.z - self.height - 3
                        expected = world_point(target, z=self.height + 5) if fallback else target
                        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
                        self.position(self.hold_center)
                        self.call("RglRetireRoomSafety")
                        self.floor_box.set_world_location(world_point(origin, z=floor_z - 20), False, True)
                        self.set_room_state(LOADING)
                        now = float(u.GameplayStatics.get_time_seconds(self.runner))
                        self.set(RglRoomOrigin=origin, RglRoomRotation=u.Rotator(),
                                 RglRoomStartBackupAt=now + 1.5, RglRoomNextProbe=now + 0.25,
                                 RglRoomSawLiveStart=False, RglRoomUsedStartBackup=False, RglRoomRejectedStarts=[],
                                 RglRoomHasSpawnPose=fallback, RglRoomRejectedFloorPose=False,
                                 RglRoomSpawnLocalLocation=local, RglRoomSpawnLocalRotation=u.Rotator())
                        for layer in "ADS":
                            candidates = card["names" + layer].split("|")
                            if point.get("layer") == layer and not fallback:
                                assert name in candidates, (card, name)
                            self.set(**{"RglRoomPath" + layer: card["path" + layer],
                                        "RglRoomSpawnNames" + layer: [item for item in candidates if item == name]})
                        self.call("RglPrepareRoomSafety")
                        assert self.get("RglSafetyReady")
                        self.call("RglRoomFindSpawn")
                        if not fallback:
                            assert self.get("RglRoomState") == LOADING and not self.get("RglRoomUsedStartBackup")
                            assert vec_close(self.pawn.get_actor_location(), self.hold_center)
                            self.set(RglRoomStartBackupAt=now)
                            if coords:
                                # A marker observed in this room takes precedence even if it disappeared.
                                self.set(RglRoomSawLiveStart=True)
                                self.call("RglRoomFindSpawn")
                                assert self.get("RglRoomState") == LOADING and not self.get("RglRoomUsedStartBackup")
                                self.set(RglRoomSawLiveStart=False, RglRoomPathD=card["pathD"] + "_unrelated")
                                self.call("RglRoomFindSpawn")
                                assert self.get("RglRoomState") == LOADING and not self.get("RglRoomUsedStartBackup")
                                self.set(RglRoomPathD=card["pathD"])
                            self.call("RglRoomFindSpawn")
                        if fallback:
                            assert not self.get("RglRoomUsedStartBackup")
                        elif coords:
                            assert self.get("RglRoomUsedStartBackup"), (key, self.get("RglRoomState"))
                        else:
                            # The product must stay on hold. Only this test fabricates
                            # a stand-in for the as-yet unobserved native actor.
                            assert self.get("RglRoomState") == LOADING and not self.get("RglRoomUsedStartBackup")
                            assert vec_close(self.pawn.get_actor_location(), self.hold_center)
                            self.call("RglRoomTrySpawn", target, facing, False)
                        center = self.pawn.get_actor_location()
                        assert self.get("RglRoomState") == LANDING, (key, number(center))
                        assert vec_close(center, expected), (key, number(center), number(expected))
                        assert self.walk_at(center) == self.stream_floor, (key, path(self.movement_base()))
                        self.call("RglRoomWaitForLanding")
                        assert self.get("RglRoomReady") and self.get("RglRoomState") == 6, key
                        cases.append({"stage": stage["index"], "room": card["id"], "marker": name,
                                      "used_backup": self.get("RglRoomUsedStartBackup"), "kind": kind,
                                      "center": number(center), "anchor": number(origin)})
        assert {room for room, _ in seen} == set(native), len(seen)
        assert {case["stage"] for case in cases} == set(range(1, 16))
        assert len(cases) == sum(len(row["spawnCandidates"]) for row in native.values())
        assert sum(case["used_backup"] for case in cases) == 31
        return {"rooms": len(native), "count": len(cases), "synthetic_terrain": True,
                "counts": {kind: sum(case["kind"] == kind for case in cases)
                           for kind in ("floor", "measured-marker", "synthetic-marker")}, "cases": cases}

    def check_physical_return(self):
        # Exercise only the physical half of the recovery. A neutral UE
        # Character has no native monster abilities in this editor world.
        self.call("RglRetireRoomSafety")
        self.set(RglCombatAlive=[self.pawn], RglCombatSafeSlots=[0], RglCombatSafeBases=[self.stream_floor],
                 RglCombatOrigin=ORIGIN, RglCombatStream=self.get("RglRoomD"), RglCombatKilledSlots=[],
                 RglCombatReturnedSlots=[], RglCombatRecovered=0)
        self.floor_box.set_world_location(world_point(ORIGIN, z=-20), False, True)
        center = world_point(ORIGIN, z=self.height + 3)
        lost = world_point(center, x=2100)
        self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        self.movement.activate(True)
        assert self.movement.is_active()
        self.position(lost)
        self.set(RglCombatSafeLocations=[center])

        def recover(expect_movement):
            self.call("RglCombatReturnTarget", self.pawn, 0)
            actual = self.pawn.get_actor_location()
            expected = center if expect_movement else lost
            assert vec_close(actual, expected), (number(actual), number(expected))

        try:
            # Neither a different support actor nor a new obstacle will do.
            with self.actors_to_clean():
                foreign, _ = self.floor(world_point(ORIGIN, z=8))
                assert self.line(center, above=0)[2] == foreign
                recover(False)
            with self.actors_to_clean():
                obstacle, _ = self.floor(world_point(center, x=0.7 * self.radius, z=24), 6, 7, 20)
                # The center ray still reaches the right floor. Only the
                # capsule sweep can see the obstacle off to one side.
                assert self.line(center, above=0)[2] == self.stream_floor, path(obstacle)
                recover(False)
            self.set(RglCombatKilledSlots=[0])
            recover(False)
            self.set(RglCombatKilledSlots=[])
            assert not list(self.get("RglCombatReturnedSlots"))
            assert self.get("RglCombatRecovered") == 0
            recover(True)
            assert list(self.get("RglCombatReturnedSlots")) == [0]
            assert self.get("RglCombatRecovered") == 1
            assert self.walk_at(center) == self.stream_floor
            self.movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
            self.position(lost)
            recover(False)
            assert self.get("RglCombatRecovered") == 1
            return {"returned_to": number(center), "blocked_by_foreign_floor": True,
                    "blocked_by_capsule_obstacle": True, "skipped_dead": True, "repeated": False}
        finally:
            self.set(RglCombatAlive=[], RglCombatSafeSlots=[], RglCombatSafeBases=[], RglCombatSafeLocations=[],
                     RglCombatKilledSlots=[], RglCombatReturnedSlots=[], RglCombatStream=None)

    def cleanup(self):
        fixture_paths = {path(actor) for actor in self.actor_order if valid(actor)}
        if valid(self.runner):
            self.call("RglRetireRoomSafety")
            self.set(RglRoomA=None, RglRoomD=None, RglRoomS=None)
        for actor in reversed(self.actor_order[:]):
            self.destroy(actor)
        survivors = fixture_paths.intersection(path(actor) for actor in self.subsystem.get_all_level_actors() if valid(actor))
        assert not self.actor_order and not survivors, sorted(survivors)
        for stream, level in reversed(self.other_levels):
            assert u.EditorLevelUtils.remove_level_from_world(level), path(level)
        if valid(self.stream_level):
            package = self.stream.call_method("GetWorldAssetPackageFName", ())
            assert u.EditorLevelUtils.remove_level_from_world(self.stream_level), path(self.stream_level)
            assert u.GameplayStatics.get_streaming_level(self.world, package) != self.stream
        return {"fixture_actors_destroyed": len(fixture_paths),
                "fixture_actors_remaining": len(survivors), "entry_sublevel_removed": self.stream_level is not None}


def main():
    reported = u.Paths.get_project_file_path()
    actual = Path(reported).resolve()
    expected = PROJECT.resolve()
    if actual != expected and hasattr(u.Paths, "convert_relative_path_to_full"):
        actual = Path(u.Paths.convert_relative_path_to_full(reported)).resolve()
    if D.name != "3745-rglike-1" or actual != expected:
        raise RuntimeError("Run arrival checks only in the branch's LowerFloor3744 project.")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    report = {"project": str(actual), "world": None, "checks": {}, "omissions": [
        "No PIE or local player: positive native join, Pawn/Controller/PlayerState possession and Bath takeover untested.",
        "MovementBase induced by a native walking mode transition. Autonomous settling and timer scheduling untested.",
        "Three existing editor sublevels stand in for A/D/S. Synthetic floors and supplied marker positions only.",
        "No game content, AI, navigation, platform UI, save slots, services, or client tested.",
    ]}
    session = None
    try:
        world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
        assert world and not u.GameplayStatics.get_player_controller(world, 0), "Expected an unsaved editor map."
        report["world"] = path(world)
        assert report["world"].startswith(("/Temp/", "/Engine/Transient")), report["world"]
        session = ArrivalSession(world, report)
        report["fixture"] = session.setup()
        for name, check in (
            ("compiled_platform_floor", session.check_platform_geometry),
            ("native_entry_refuses_unpossessed_editor_pawn", session.check_missing_local_player),
            ("holding_rejects_foreign_floor", session.check_foreign_floor),
            ("holding_moves_real_capsule", session.check_platform_transfer),
            ("holding_accepts_real_platform_base_only", session.check_platform_landing),
            ("room_rejects_persistent_floor", session.check_floor_rejection),
            ("rotated_boundary_blocks_and_releases_capsule", session.check_perimeter),
            ("room_accepts_only_owned_bounded_ground", session.check_owned_spawn),
            ("three_independent_levels_gate_ready_and_release_movement", session.check_landing_ready),
            ("catalog_spawn_positions_on_synthetic_floors", session.check_all_chamber_positions),
            ("physical_return_checks_floor_capsule_and_single_use", session.check_physical_return),
        ):
            session.result(name, check)
    except Exception:
        report["setup_error"] = traceback.format_exc()
    finally:
        if session:
            session.result("cleanup", session.cleanup)
        states = {name: result["status"] for name, result in report["checks"].items()}
        report["summary"] = {state: sum(status == state for status in states.values())
                             for state in ("passed", "failed", "blocked")}
        report["status"] = (
            "failed" if "setup_error" in report or "failed" in states.values()
            else "partial" if "blocked" in states.values() else "passed"
        )
        REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    assert report["status"] != "failed", str(REPORT)
    u.log(f"RGL ARRIVAL EDITOR {report['status']}: {report['summary']} ({REPORT})")


if __name__ == "__main__":
    main()
