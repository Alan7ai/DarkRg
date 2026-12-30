"""Exercise the authored room/perimeter graphs with separately scheduled stream events."""

from collections import defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest


RGL = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RGL / folder) for folder in ("ue_rooms", "ue_boundary")]

from rgl_boundary_adapter import WALLS, declare_source, graph_source
from rgl_ruins_gate import BLOCK_HEIGHT, RUINS_GATES, STONE_MESH
from test_room_capture import Fixture, WorldObject


LAYERS = ("A", "D", "S")
ROTATION = (0, 0, 0)
HOLD = (-18000, 0, 2491)
CATALOG = json.loads((RGL / "rooms" / "rooms.json").read_text(encoding="utf-8"))["floors"]


def origin_of(stage):
    index = ((stage - 1) * 7) % 16
    along = (index % 4 - 2) * 3200
    return (*((along, -6400), (6400, along), (-along, 6400), (-6400, -along))[index // 4], 0)


def xyz(value):
    if isinstance(value, str):
        return tuple(float(axis.split("=")[1]) for axis in value.strip("()").split(","))
    return value


def add(a, b):
    return tuple(lhs + rhs for lhs, rhs in zip(xyz(a), xyz(b)))


def rotate_xy(point, yaw):
    angle = math.radians(yaw)
    sine, cosine = math.sin(angle), math.cos(angle)
    if yaw % 90 == 0:
        sine, cosine = round(sine), round(cosine)
    x, y, z = xyz(point)
    return x * cosine - y * sine, x * sine + y * cosine, z


@dataclass(frozen=True)
class Transform:
    location: tuple
    rotation: tuple = ROTATION
    scale: tuple = (1, 1, 1)

    def yaw(self):
        pitch, yaw, roll = self.rotation
        assert (pitch, roll) == (0, 0), "Only yaw transforms are required by these fixtures"
        return yaw

    def transform_location(self, point):
        point = tuple(axis * scale for axis, scale in zip(xyz(point), self.scale))
        return add(self.location, rotate_xy(point, self.yaw()))

    def inverse_location(self, point):
        local = rotate_xy(math_vector_subtract(xyz(point), self.location), -self.yaw())
        return tuple(axis / scale for axis, scale in zip(local, self.scale))

    def transform_rotation(self, rotation, inverse=False):
        pitch, yaw, roll = xyz(rotation)
        yaw += -self.yaw() if inverse else self.yaw()
        return pitch, ((yaw + 180) % 360) - 180, roll


class Transfer(Fixture):
    def __init__(self):
        super().__init__()
        self.hold_floor = WorldObject("hold", level=self.persistent, position=HOLD)
        self.walls = {name: WorldObject(name) for name in WALLS}
        self.gate_mesh = WorldObject("vault mesh", visible=False)
        self.gate_body = WorldObject("vault body")
        self.gate_body.query = False
        self.fields.update(self.walls, RglRoomTraceIgnore=[], RglRoomRejectedStarts=[],
                           RglVaultGateMesh=self.gate_mesh, RglVaultGateBody=self.gate_body)
        self.manager.level = self.persistent
        self.scope["u"].SkeletalMesh = SimpleNamespace(static_class=lambda: "SkeletalMesh")
        self.scope["crypt_cast_widget"] = lambda flow, asset, _: (flow, asset)
        self.scope["position"] = lambda actor: self.scope["value"]("Actor", "K2_GetActorLocation", self=actor)
        exec(compile(declare_source(), "safety-declarations", "exec"), self.scope)
        exec(compile(graph_source(), "safety-graph", "exec"), self.scope)
        self.load_specs = {}
        self.registered_rooms = defaultdict(dict)
        self.local_hit = {}
        self.floor_override = {}
        self.floor_suppressed = set()
        self.ignored_move_count = 0
        self.first_spawns = []
        self.events = []
        self.loop_breaks = set()
        self.stream_serial = 0
        self.bath_streams = self.bath(1)
        self.pawn.base = WorldObject("bath floor", level=self.bath_streams["A"].level)
        self.capture()
        if not self.fields["RglRoomAdoptedInitial"]:
            raise AssertionError("Synthetic entry Bath was not adopted")
        self.pawn.base = self.hold_floor
        self.pawn.position = HOLD

    @property
    def state(self):
        return int(self.fields["RglRoomState"])

    def step(self, seconds=0.25):
        self.time += seconds
        self.run("RglTickRoom")

    def request(self, stage, room):
        origin = origin_of(stage)
        self.fields.update(RglActive3745=True, RglStage3745=stage, RglPhase3745=3, RglNonce3745=f"stage-{stage}")
        by_layer = defaultdict(list)
        fallback = None
        for candidate in room["spawnCandidates"]:
            if candidate["kind"] == "observedFloor":
                fallback = tuple(candidate["location"])
            else:
                by_layer[candidate["layer"]].append(candidate)
        self.local_hit = {}
        for layer in LAYERS:
            self.load_specs[room["layers"][layer]] = stage, layer, by_layer[layer], fallback
        self.run(
            "RglRequestRoom", Token=f"stage-{stage}", Pawn=self.pawn,
            Controller=self.controller, PlayerState=self.pawn.state,
            HoldFloor=self.hold_floor, HoldLocation=HOLD, HoldRotation=ROTATION,
            PathNav="", Origin=origin, Rotation=ROTATION, BossStage=stage % 5 == 0,
            HasSpawnPose=fallback is not None, SpawnLocalLocation=fallback or (0, 0, 0),
            SpawnLocalRotation=ROTATION,
            **{f"Path{layer}": room["layers"][layer] for layer in LAYERS},
            **{f"SpawnNames{layer}": [row["objectName"] for row in by_layer[layer]] for layer in LAYERS},
        )

    def load(self, path, origin):
        stage, layer, markers, fallback = self.load_specs[path]
        self.stream_serial += 1
        package = f"{path}_LevelInstance_{self.stream_serial}"
        leaf = path.rsplit("/", 1)[-1]
        level = WorldObject(package, path=f"{package}.{leaf}:PersistentLevel")
        stream = WorldObject(level.name, level=level, position=origin, loaded=False, visible=False)
        stream.want_visible = True
        stream.layer = layer
        stream.stage = stage
        stream.floor = WorldObject(f"floor-{stage}-{layer}", level=level)
        stream.markers = markers
        stream.fallback = fallback
        self.streams.append(stream)
        self.registered_rooms[stage][layer] = stream
        self.events.append(("request", stage, layer))
        return {"ReturnValue": stream, "bOutSuccess": True}

    def stream_event(self, stream):
        """Advance one stream, including its initial actor activation when made visible."""
        stream.loaded = True
        if stream.visible or not stream.want_visible:
            return
        stream.visible = True
        self.events.append(("visible", stream.stage, stream.layer))
        if stream.layer == "D":
            active = self.registered_rooms[stream.stage]
            self.first_spawns.append((stream.stage, active["A"].visible, active["S"].visible))
        for index, marker in enumerate(stream.markers):
            location = tuple(marker["location"] or (100 + index * 100, 100, 90))
            actor = WorldObject(marker["objectName"], "DCPlayerStart", level=stream.level,
                                position=add(stream.position, location))
            self.actors.append(actor)
            self.local_hit[actor.position[:2]] = (stream.stage, add(actor.position, (0, 0, -90)))
        if stream.layer == "A" and stream.fallback is not None:
            position = add(stream.position, stream.fallback)
            self.local_hit[position[:2]] = (stream.stage, position)

    def unload(self, stream, unregister=True):
        stream.visible = False
        stream.loaded = False
        self.actors[:] = [actor for actor in self.actors if actor.level is not stream.level]
        if unregister:
            self.streams.remove(stream)

    def move_base(self):
        if self.pawn.position == HOLD:
            self.pawn.base = self.hold_floor
        else:
            stage, _ = self.local_hit[self.pawn.position[:2]]
            current = self.registered_rooms[stage]
            self.pawn.base = self.floor_override.get(self.pawn.position[:2], current["A"].floor)

    def execute(self, node, pin):
        if node.action != "loop":
            return super().execute(node, pin)
        if pin == "Break":
            self.loop_breaks.add(node)
            return
        self.loop_breaks.discard(node)
        for actor in tuple(self.evaluate(node.props["Array"])):
            node.output["Array Element"] = actor
            self.next(node, "LoopBody")
            if node in self.loop_breaks:
                break
        self.next(node, "Completed")

    def native(self, node):
        owner, name = node.props["owner"], node.props["name"]
        args = {key: self.evaluate(ref) for key, ref in node.props["args"].items()}
        current = args.get("self")
        if name == "LoadLevelInstance":
            return self.load(args["LevelName"], args["Location"])
        if name == "SetShouldBeVisible":
            current.want_visible = args["bInShouldBeVisible"]
            return {}
        if name == "BuildString_Int":
            return {"ReturnValue": args["AppendTo"] + args["Prefix"] + str(args["InInt"])}
        if name == "LineTraceSingle":
            xy = xyz(args["Start"])[:2]
            hit = None
            if xy == HOLD[:2]:
                hit = self.hold_floor, add(HOLD, (0, 0, -91))
            elif xy in self.local_hit and xy not in self.floor_suppressed:
                stage, location = self.local_hit[xy]
                floor = self.registered_rooms[stage]["A"]
                if floor.visible:
                    hit = floor.floor, location
            return {"ReturnValue": hit is not None, "OutHit": hit}
        if name == "BreakHitResult":
            hit_actor, impact = args["Hit"]
            return {"HitActor": hit_actor, "ImpactPoint": impact}
        if name == "PrepareRglCryptBoss":
            self.events.append(("prepare-crypt",))
            self.fields["RglCombatCryptPrepared"] = True
            return {}
        if name in {"BeginRGLCombat", "EndRGLCombat"}:
            self.fields.update(RglCombatCryptPrepared=False, RglCombatCryptFailed=False, RglCombatCryptGround="")
            self.fields.update(RglCombatActive=name == "BeginRGLCombat", RglCombatToken=args.get("Token"),
                               RglCombatStream=args.get("Stream"), RglCombatRoomPath=args.get("RoomPath"))
            self.events.append((name, args.get("Token")))
            return {}
        if name == "FilterInfernoGroups3745":
            stream = args["Stream"]
            active = self.registered_rooms[stream.stage]
            self.events.append(("filter-inferno", stream.stage, stream.visible,
                                active["A"].visible, active["S"].visible))
            return super().native(node) if name in self.graphs else {}
        if name == "ChooseInfernoGroup3745":
            self.events.append(("group", args["GroupName"], args["Members"], args["Selections"]))
            return {}
        if name == "SetIgnoreMoveInput":
            self.ignored_move_count += 1 if args["bNewMoveInput"] else -1
        if name == "SetIsRequestingUnloadAndRemoval":
            current.retiring = True
        if name == "K2_TeleportTo":
            current.position = xyz(args["DestLocation"])
            current.rotation = xyz(args["DestRotation"])
            current.base = None
            self.events.append(("teleport", current.position))
            return {"ReturnValue": True}
        if name == "Array_Get":
            return {"Item": args["TargetArray"][args["Index"]]}
        if name == "BreakTransform":
            transform = args["InTransform"]
            return {"Location": transform.location, "Rotation": transform.rotation, "Scale": transform.scale}
        if name == "SetCollisionEnabled":
            current.query = args["NewType"] == "QueryOnly"
        if name == "K2_SetWorldTransform":
            current.position = args["NewTransform"].location
            current.rotation = args["NewTransform"].rotation
        if name == "SetVisibility":
            current.visible = args["bNewVisibility"]
        if name == "SetSkinnedAssetAndUpdate":
            current.mesh = args["NewMesh"]
        if name == "SetActorEnableCollision":
            current.collides = args["bNewActorEnableCollision"]
        if name == "SetGenerateOverlapEvents":
            current.overlaps = args["bInGenerateOverlapEvents"]
        if name == "K2_DestroyActor":
            self.actors.remove(current)
        if name == "K2_ClearTimer":
            self.events.append(("clear-timer", args["Object"], args["FunctionName"]))
        if name in {"PrintString", "SetIgnoreMoveInput", "SetIsRequestingUnloadAndRemoval",
                    "SetLevelLODIndex", "SetControlRotation", "StopMovementImmediately", "SetBoxExtent",
                    "K2_SetWorldTransform", "SetCollisionObjectType", "SetCollisionResponseToAllChannels",
                    "SetCollisionResponseToChannel", "SetCollisionEnabled", "SetActorEnableCollision",
                    "SetGenerateOverlapEvents", "K2_DestroyActor", "K2_ClearTimer",
                    "SetVisibility", "SetSkinnedAssetAndUpdate"}:
            return {}
        operations = {
            "Array_Contains": lambda: args["ItemToFind"] in args["TargetArray"],
            "Array_Length": lambda: len(args["TargetArray"]),
            "Array_Add": lambda: args["TargetArray"].append(args["NewItem"]),
            "Array_Clear": lambda: args["TargetArray"].clear(),
            "Array_LastIndex": lambda: len(args["TargetArray"]) - 1,
            "BooleanAND": lambda: args["A"] and args["B"],
            "GreaterEqual_IntInt": lambda: int(args["A"]) >= int(args["B"]),
            "LessEqual_IntInt": lambda: int(args["A"]) <= int(args["B"]),
            "IsEmpty": lambda: not args["InString"],
            "GetMovementComponent": lambda: current,
            "GetComponentByClass": lambda: getattr(current, "box", current),
            "GetScaledCapsuleHalfHeight": lambda: 88,
            "K2_GetActorRotation": lambda: current.rotation,
            "Add_VectorVector": lambda: add(args["A"], args["B"]),
            "Subtract_VectorVector": lambda: math_vector_subtract(xyz(args["A"]), xyz(args["B"])),
            "VSize": lambda: math.hypot(*args["A"]),
            "Vector_Distance": lambda: math.dist(args["V1"], args["V2"]),
            "Vector_IsNearlyZero": lambda: all(abs(axis) <= float(args["Tolerance"]) for axis in xyz(args["A"])),
            "MakeTransform": lambda: Transform(xyz(args["Location"]), xyz(args["Rotation"]),
                                               xyz(args.get("Scale", (1, 1, 1)))),
            "ComposeTransforms": lambda: Transform(args["B"].transform_location(args["A"].location),
                                                    args["B"].transform_rotation(args["A"].rotation)),
            "MakeVector": lambda: tuple(float(args["XYZ"[n]]) for n in range(3)),
            "MakeRotator": lambda: tuple(float(args[key]) for key in ("Pitch", "Yaw", "Roll")),
            "TransformLocation": lambda: args["T"].transform_location(args["Location"]),
            "TransformRotation": lambda: args["T"].transform_rotation(args["Rotation"]),
            "InverseTransformLocation": lambda: args["T"].inverse_location(args["Location"]),
            "InverseTransformRotation": lambda: args["T"].transform_rotation(args["Rotation"], inverse=True),
            "Conv_ClassToSoftClassReference": lambda: args["Class"],
            "Conv_SoftClassReferenceToString": lambda: args["SoftClassReference"],
            "ParseIntoArray": lambda: args["SourceString"].split(args["Delimiter"]),
            "K2_IsQueryCollisionEnabled": lambda: current.query,
            "LoadAsset_Blocking": lambda: args["Asset"],
            "GetSkeletalMeshAsset": lambda: current.mesh,
        }
        if name in operations:
            return {"ReturnValue": operations[name]()}
        return super().native(node)


def math_vector_subtract(a, b):
    return tuple(lhs - rhs for lhs, rhs in zip(a, b))


class RoomTransferTest(unittest.TestCase):
    def test_stage_five_vault_gate_uses_rotated_arch_and_retires_with_room(self):
        for path, gate in RUINS_GATES.items():
            with self.subTest(path=path):
                transfer = Transfer()
                origin = (3200, -6400, 0)
                room = Transform(origin, (0, 90, 0))
                layer = WorldObject("boss prop layer")
                transfer.fields.update(RglRoomD=WorldObject("boss stream", level=layer), RglRoomBossStage=True,
                                       RglRoomPathD=path, RglRoomOrigin=origin, RglRoomRotation=room.rotation)
                stone = "/Game/StoneDoor.BP_BossReward_DoubleStoneDoor_C"
                exterior = WorldObject(cls=stone, level=layer, position=room.transform_location(gate["marker"]))
                foreign = WorldObject(cls=stone, level=WorldObject("different prop layer"),
                                      position=exterior.position)
                interior = WorldObject(cls=stone, level=layer, position=origin)
                transfer.actors.extend((exterior, interior, foreign))
                transfer.run("RglPrepareRoomSafety")
                self.assertTrue(transfer.fields["RglSafetyReady"])
                self.assertTrue(transfer.gate_mesh.visible)
                self.assertEqual(transfer.gate_mesh.mesh, STONE_MESH)
                self.assertEqual(transfer.gate_mesh.rotation, room.transform_rotation((0, gate["yaw"], 0)))
                self.assertEqual(transfer.gate_mesh.position, room.transform_location(gate["seal"]))
                self.assertTrue(transfer.gate_body.query)
                self.assertEqual(transfer.gate_body.position, add(transfer.gate_mesh.position, (0, 0, BLOCK_HEIGHT)))
                self.assertNotIn(exterior, transfer.actors)
                self.assertIn(interior, transfer.actors)
                self.assertIn(foreign, transfer.actors)
                transfer.run("RglRetireRoomSafety")
                self.assertFalse(transfer.gate_mesh.visible)
                self.assertFalse(transfer.gate_body.query)

    def start_streaming(self, transfer, stage, room):
        transfer.request(stage, room)
        transfer.step()
        self.assertEqual(transfer.state, 3)
        for stream in tuple(transfer.streams):
            self.assertTrue(stream.retiring)
            transfer.unload(stream)
        transfer.step()
        self.assertEqual(transfer.state, 4)
        return transfer.registered_rooms[stage]

    def land(self, transfer, created, order):
        for layer in order:
            transfer.stream_event(created[layer])
            transfer.step()
        for _ in range(4):
            if transfer.state == 5:
                break
            for layer in LAYERS:
                transfer.stream_event(created[layer])
            transfer.step()
        self.assertEqual(transfer.state, 5)

    def enter(self, transfer, stage, room, order=("D", "S", "A")):
        self.land(transfer, self.start_streaming(transfer, stage, room), order)
        transfer.move_base()
        transfer.step()
        self.assertEqual(transfer.state, 6)
        self.assertEqual(transfer.ignored_move_count, 0)
        self.assertTrue(transfer.inspect())
        self.assertTrue(all(wall.query for wall in transfer.walls.values()))
        for name, (center, _) in WALLS.items():
            self.assertEqual(transfer.walls[name].position, add(origin_of(stage), center))

    def retire(self, transfer, stage):
        transfer.run("RglCloseRoom", Token=f"stage-{stage}")
        transfer.step()
        self.assertEqual(transfer.state, 2)
        self.assertTrue(all(wall.query for wall in transfer.walls.values()))
        transfer.step()
        self.assertEqual(transfer.state, 2)
        transfer.move_base()
        transfer.step()
        self.assertEqual(transfer.state, 3)
        self.assertFalse(any(wall.query for wall in transfer.walls.values()))
        streams = tuple(transfer.streams)
        exposed = streams[-1]
        for stream in streams:
            self.assertTrue(stream.retiring)
            if stream is not exposed:
                transfer.unload(stream, unregister=False)
        transfer.streams.remove(exposed)
        transfer.step()
        self.assertEqual(transfer.state, 3)
        transfer.unload(exposed, unregister=False)
        transfer.step()
        self.assertEqual(transfer.state, 3)
        for stream in streams[:-1]:
            transfer.streams.remove(stream)
        transfer.step()
        self.assertEqual(transfer.state, 0)
        self.assertEqual(transfer.ignored_move_count, 0)
        self.assertIs(transfer.pawn.base, transfer.hold_floor)

    def test_three_full_routes_cover_all_ordinary_rooms_and_all_bosses(self):
        for route in range(3):
            with self.subTest(route=route):
                transfer = Transfer()
                for floor, pool in enumerate(CATALOG.values()):
                    for local_stage in range(1, 6):
                        stage = floor * 5 + local_stage
                        room = (pool["boss"][route % len(pool["boss"])] if local_stage == 5 else
                                pool["normal"][(local_stage - 1) * 3 + route])
                        self.enter(transfer, stage, room)
                        self.retire(transfer, stage)
                self.assertEqual(len(transfer.first_spawns), 15)
                self.assertEqual(transfer.events.count(("prepare-crypt",)), 1)
                self.assertIn((10, True, True), transfer.first_spawns)
                self.assertEqual([event for event in transfer.events if event[0] == "filter-inferno"],
                                 [("filter-inferno", stage, False, True, True) for stage in range(1, 16)])

    def test_fast_d_cannot_activate_before_room_geometry(self):
        transfer = Transfer()
        self.enter(transfer, 1, CATALOG["ruins"]["normal"][0])
        self.assertEqual(transfer.first_spawns, [(1, True, True)])

    def test_alternate_native_start_is_tried_when_first_landing_fails(self):
        transfer = Transfer()
        room = next(row for row in CATALOG["inferno"]["normal"] if row["id"].endswith("Doomcage"))
        stage = 11
        self.land(transfer, self.start_streaming(transfer, stage, room), LAYERS)
        first = add(origin_of(stage), room["spawnCandidates"][0]["location"])
        second = add(origin_of(stage), room["spawnCandidates"][1]["location"])
        self.assertEqual(transfer.pawn.position, first)
        transfer.floor_override[first[:2]] = WorldObject("host collider", level=transfer.persistent)
        transfer.move_base()
        for _ in range(26):
            if transfer.state in (2, 5):
                transfer.move_base()
            if transfer.state == 6:
                break
            transfer.step()
        jumps = [event[1] for event in transfer.events if event[0] == "teleport"]
        self.assertEqual(jumps, [first, HOLD, second])
        self.assertEqual(transfer.state, 6)
        self.assertEqual(transfer.events.count(("BeginRGLCombat", "stage-11")), 1)
        self.assertEqual(len(transfer.streams), 3)

    def test_exhausted_landing_drains_before_failure(self):
        transfer = Transfer()
        self.land(transfer, self.start_streaming(transfer, 15, CATALOG["inferno"]["boss"][0]), LAYERS)
        first = transfer.pawn.position
        self.assertNotEqual(first, HOLD)
        transfer.floor_override[first[:2]] = WorldObject("host collider", level=transfer.persistent)
        for _ in range(40):
            if transfer.state in (2, 5):
                transfer.move_base()
            if transfer.state == 3:
                break
            transfer.step()
        self.assertEqual(transfer.state, 3)
        self.assertEqual(transfer.fields["RglRoomFailure"], "landing-unconfirmed;")
        for stream in tuple(transfer.streams):
            self.assertTrue(stream.retiring)
            transfer.unload(stream)
        transfer.step()
        self.assertEqual(transfer.state, 7)
        self.assertEqual(transfer.ignored_move_count, 0)
        self.assertFalse(any(wall.query for wall in transfer.walls.values()))
        self.assertEqual([event[1] for event in transfer.events if event[0] == "teleport"], [first, HOLD])

    def test_boundary_suppresses_only_current_stream_exits(self):
        transfer = Transfer()
        current = self.start_streaming(transfer, 15, CATALOG["inferno"]["boss"][0])
        portal_class = "/Game/Props/Portal.BP_EndlessPortalEscape_C"
        portal = WorldObject("local portal", portal_class, level=current["D"].level)
        persist = WorldObject("authorized exit", portal_class, level=transfer.persistent)
        stair = WorldObject("local stair", "/Game/Props/Stairs.BP_FixedStairDown_C", level=current["A"].level)
        stair.box = WorldObject("Box")
        transfer.actors.extend((portal, persist, stair))
        self.land(transfer, current, LAYERS)
        self.assertNotIn(portal, transfer.actors)
        self.assertFalse(portal.collides)
        self.assertIn(persist, transfer.actors)
        self.assertIn(stair, transfer.actors)
        self.assertFalse(stair.box.overlaps)
        self.assertIn(("clear-timer", stair, "OpenExit"), transfer.events)


if __name__ == "__main__":
    unittest.main()
