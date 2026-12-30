"""Execute the generated capture and inspection paths against synthetic worlds."""

from dataclasses import dataclass, field
from types import SimpleNamespace
import unittest

from rgl_room_adapter import declare_source, graph_source


def in_range(args):
    point, low, high = (float(args[key]) for key in ("Value", "Min", "Max"))
    above_minimum = low <= point if args.get("InclusiveMin", True) else low < point
    below_maximum = point <= high if args.get("InclusiveMax", True) else point < high
    return above_minimum and below_maximum


@dataclass(eq=False)
class Node:
    action: str
    props: dict = field(default_factory=dict)
    edges: dict = field(default_factory=dict)
    output: dict = field(default_factory=dict)


@dataclass(eq=False)
class WorldObject:
    name: str = ""
    cls: str = ""
    path: str = ""
    level: object = None
    position: tuple = (0, 0, 0)
    base: object = None
    state: object = None
    pawn: object = None
    loaded: bool = True
    visible: bool = True
    retiring: bool = False
    rotation: tuple = (0, 0, 0)
    outer: object = None
    root: object = None
    parent: object = None
    relative_transform: object = None
    world_transform: object = None


class Graph:
    def __init__(self):
        self.root = Node("entry")

    def add_graph_input_parameter(self, *_):
        pass

    def add_get_member_variable_node(self, name, _):
        return Node("member", {"name": name})

    def add_macro_node(self, _):
        return Node("loop")


class Fixture:
    """Small interpreter for the existing Blueprint helpers used by these graphs."""

    bath_dir = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/"

    def __init__(self):
        self.graphs = {}
        self.fields = {}
        self.actors = []
        self.streams = []
        self.soft_objects = {}
        self.time = 0
        self.manager = WorldObject("manager")
        self.persistent = WorldObject("host")
        self.pawn = WorldObject("pawn", level=self.persistent, state=WorldObject("player-state"))
        self.controller = WorldObject("controller", level=self.persistent, pawn=self.pawn)
        types = {
            "Actor": "Actor", "Controller": "Controller", "Pawn": "Pawn", "PlayerState": "PlayerState",
            "Object": "Object", "LevelStreaming": "LevelStreaming", "LevelStreamingDynamic": "LevelStreamingDynamic",
            "Vector": SimpleNamespace(static_struct=lambda: "vector"),
            "Rotator": SimpleNamespace(static_struct=lambda: "rotator"),
        }
        blueprint = SimpleNamespace(
            get_basic_type_by_name=lambda name: name,
            get_struct_type=lambda kind: kind,
            get_object_reference_type=lambda kind: kind,
            get_array_type=lambda kind: ("array", kind),
            add_member_variable=self.declare,
            add_function_graph=lambda _, name: self.graphs.setdefault(name, Graph()),
        )
        self.scope = {
            "u": SimpleNamespace(**types, BlueprintGraphEditor=SimpleNamespace(
                get_graph_editor_by_name=lambda _, name: self.graphs[name],
            )),
            "L": blueprint, "bp": object(), "manager_class": "/Manager",
            "entry": lambda: (self.scope["g"].root, "then"),
            "store": lambda flow, name, data: self.link(flow, Node("store", {"name": name, "data": data})),
            "get": lambda name: (Node("get", {"name": name}), "value"),
            "after": self.link, "wire": lambda node, pin, data: node.props.update({pin: data}),
            "branch": self.branch, "join": self.join, "foreach": self.foreach,
            "call": self.call, "value": lambda owner, name, **args: (self.call(owner, name, **args), "ReturnValue"),
            "equal": lambda a, b: (self.call("Math", "ObjectEqual", A=a, B=b), "ReturnValue"),
            "valid": lambda obj: (self.call("System", "IsValid", Object=obj), "ReturnValue"),
            "now": lambda: (self.call("Gameplay", "Now"), "ReturnValue"),
            "reset_ref": lambda flow, name: self.link(flow, Node("store", {"name": name, "data": None})),
            "current_manager": lambda: self.manager,
            "rgl_secret_layer": lambda _: False,
        }
        exec(compile(declare_source(), "room-declarations", "exec"), self.scope)
        exec(compile(graph_source(), "room-graph", "exec"), self.scope)
        self.fields.update(PlanReady=True, PlanMatch="match", PlanGeneration="generation", PlanDigest="digest")

    def declare(self, _, name, kind):
        self.fields[name] = {"bool": False, "int": 0, "real": 0, "string": ""}.get(kind)
        return True

    def call(self, owner, name, /, **args):
        return Node("call", {"owner": owner, "name": name, "args": args})

    def link(self, source, node, pin="execute"):
        origin, output = source
        if output in origin.edges:
            raise AssertionError(f"Multiple consumers of exec output {origin.action}.{output}")
        origin.edges[output] = node, pin
        return node, "then"

    def branch(self, source, condition):
        node = Node("branch", {"condition": condition})
        self.link(source, node)
        return (node, "then"), (node, "else")

    def join(self, *sources):
        node = Node("join")
        for source in sources:
            self.link(source, node)
        return node, "then"

    def foreach(self, source, array):
        node = Node("loop", {"Array": array})
        self.link(source, node)
        return node

    def run(self, graph, **args):
        node = self.graphs[graph].root
        node.output = args
        self.next(node, "then")

    def next(self, node, output):
        if output not in node.edges:
            return
        target, pin = node.edges[output]
        self.execute(target, pin)

    def evaluate(self, ref):
        if not isinstance(ref, tuple):
            return {"true": True, "false": False}.get(ref, ref) if isinstance(ref, str) else ref
        node, pin = ref
        if node.action == "get":
            return self.fields[node.props["name"]]
        if node.action == "member":
            return self.evaluate(node.props["self"]).state
        if pin not in node.output and node.action == "call":
            return self.native(node)[pin]
        return node.output[pin]

    def execute(self, node, pin):
        if node.action == "branch":
            self.next(node, "then" if self.evaluate(node.props["condition"]) else "else")
            return
        if node.action == "loop":
            for index, actor in enumerate(self.evaluate(node.props["Array"])):
                node.output["Array Index"] = index
                node.output["Array Element"] = actor
                self.next(node, "LoopBody")
            self.next(node, "Completed")
            return
        if node.action == "call":
            node.output = self.native(node)
        if node.action == "store":
            self.fields[node.props["name"]] = self.evaluate(node.props["data"])
        self.next(node, "then")

    def native(self, node):
        owner, name = node.props["owner"], node.props["name"]
        args = {key: self.evaluate(ref) for key, ref in node.props["args"].items()}
        if owner == "/Manager":
            if (name in {"RglPollNativeRoomLinks", "RglRestoreNativeRoomLinks", "RglCheckNativeRoomLinks"}
                    and name not in self.graphs):
                return {}
            self.run(name, **args)
            return {}
        current = args.get("self")
        if name == "Split":
            split = args["SourceString"].rpartition if args.get("SearchDir") == "FromEnd" else args["SourceString"].partition
            left, found, right = split(args["InStr"])
            return {"ReturnValue": bool(found), "LeftS": left, "RightS": right}
        if name == "BreakVector":
            return dict(zip(("X", "Y", "Z"), args["InVec"]))
        if name == "GetAllActorsOfClass":
            return {"OutActors": self.actors}
        if name == "SetObjectPropertyByName":
            assert args["Object"] is self.manager and args["PropertyName"] in self.fields
            self.fields[args["PropertyName"]] = args["Value"]
            return {}
        operations = {
            "ObjectEqual": lambda: args["A"] is args["B"],
            "IsValid": lambda: args["Object"] is not None,
            "Now": lambda: self.time,
            "HasAuthority": lambda: True,
            "IsLocalController": lambda: current is self.controller,
            "GetPlayerController": lambda: self.controller,
            "GetPlayerPawn": lambda: self.pawn,
            "K2_GetPawn": lambda: current.pawn,
            "K2_GetActorLocation": lambda: current.position,
            "GetMovementBaseActor": lambda: args["Pawn"].base,
            "GetLevel": lambda: current.level,
            "GetLoadedLevel": lambda: current.level,
            "IsLevelLoaded": lambda: current.loaded,
            "ShouldBeLoaded": lambda: not current.retiring,
            "IsLevelVisible": lambda: current.visible,
            "GetIsRequestingUnloadAndRemoval": lambda: current.retiring,
            "GetPathName": lambda: args["Object"].path,
            "GetObjectName": lambda: args["Object"].name if isinstance(args["Object"], WorldObject) else args["Object"],
            "GetObjectClass": lambda: args["Object"].cls,
            "GetClassDisplayName": lambda: args["Class"],
            "MakeSoftObjectPath": lambda: args["PathString"],
            "Conv_SoftObjPathToSoftObjRef": lambda: args["SoftObjectPath"],
            "Conv_SoftObjectReferenceToObject": lambda: self.soft_objects.get(args["SoftObject"]),
            "GetOuterObject": lambda: args["Object"].outer,
            "K2_GetRootComponent": lambda: current.root,
            "GetAttachParent": lambda: current.parent,
            "GetRelativeTransform": lambda: current.relative_transform,
            "K2_GetComponentToWorld": lambda: current.world_transform,
            "GetWorldAssetPackageFName": lambda: current.name,
            "GetStreamingLevel": lambda: next((stream for stream in self.streams if stream.name.lower().endswith(args["PackageName"].lower())), None),
            "EqualEqual_StrStr": lambda: args["A"] == args["B"],
            "EqualEqual_NameName": lambda: args["A"].lower() == args["B"].lower(),
            "EqualEqual_IntInt": lambda: int(args["A"]) == int(args["B"]),
            "Add_DoubleDouble": lambda: float(args["A"]) + float(args["B"]),
            "Greater_DoubleDouble": lambda: float(args["A"]) > float(args["B"]),
            "Less_DoubleDouble": lambda: float(args["A"]) < float(args["B"]),
            "GreaterEqual_DoubleDouble": lambda: float(args["A"]) >= float(args["B"]),
            "Greater_IntInt": lambda: int(args["A"]) > int(args["B"]),
            "InRange_FloatFloat": lambda: in_range(args),
            "Not_PreBool": lambda: not args["A"],
            "BooleanOR": lambda: args["A"] or args["B"],
            "StartsWith": lambda: args["SourceString"].startswith(args["InPrefix"]),
            "RightChop": lambda: args["SourceString"][int(args["Count"]):],
            "Conv_NameToString": lambda: args["InName"],
            "Conv_StringToName": lambda: args["InString"],
            "Conv_StringToInt": lambda: int(args["InString"]) if args["InString"].isdigit() else 0,
            "Conv_IntToString": lambda: str(args["InInt"]),
            "Concat_StrStr": lambda: args["A"] + args["B"],
        }
        return {"ReturnValue": operations[name]()}

    def bath(self, serial=None, placement="2_2_0", player_start=True, stair=True):
        result = {}
        for layer in ("A", "D", "S"):
            original = f"Ruins_Bath_{layer}"
            leaf = original if serial is None else f"DCLayout_{serial}_{original}_{placement}"
            package = self.bath_dir + leaf
            level = WorldObject(path=f"{package}.{original}:PersistentLevel")
            result[layer] = WorldObject(package, level=level)
        self.streams.extend(result.values())
        if player_start:
            self.actors.append(WorldObject("DCPlayerStart_0", "DCPlayerStart", level=result["D"].level))
        if stair:
            self.actors.append(WorldObject("BP_FixedStairDown_C_0", "BP_FixedStairDown_C", level=result["A"].level))
        return result

    def capture(self, time=0):
        self.time = time
        self.run("RglCaptureInitialRoom", Pawn=self.pawn)
        return self.fields["RglRoomAdoptedInitial"]

    def ready(self, streams):
        self.fields.update(
            RglRoomReady=True, RglRoomState=6, RglRoomToken="stage",
            RglRoomPawn=self.pawn, RglRoomController=self.controller, RglRoomPlayerState=self.pawn.state,
        )
        for layer, stream in streams.items():
            self.fields["RglRoom" + layer] = stream
            self.fields["RglRoomReadyLevel" + layer] = stream.level
            self.fields["RglRoomReadyPackage" + layer] = stream.name

    def inspect(self):
        before = {name: value for name, value in self.fields.items() if name != "RglRoomStillLive"}
        self.run("RglInspectReadyRoom")
        after = {name: value for name, value in self.fields.items() if name != "RglRoomStillLive"}
        if before != after:
            raise AssertionError("Inspection changed room state")
        return self.fields["RglRoomStillLive"]


class CaptureTests(unittest.TestCase):
    def test_primary_works_without_landmarks(self):
        fixture = Fixture()
        streams = fixture.bath(serial=17, stair=False, player_start=False)
        fixture.pawn.base = WorldObject("floor", level=streams["S"].level)
        self.assertTrue(fixture.capture())
        self.assertIs(fixture.fields["RglRoomInitialS"], streams["S"])

    def test_empty_and_persistent_base_can_use_current_landmarks(self):
        for base in (None, "persistent"):
            with self.subTest(base=base):
                fixture = Fixture()
                fixture.bath()
                fixture.bath(serial=5, placement="3_2_0")
                streams = fixture.bath(serial=29)
                if base:
                    fixture.pawn.base = WorldObject("shared-floor", level=fixture.persistent)
                self.assertTrue(fixture.capture())
                self.assertIs(fixture.fields["RglRoomInitialD"], streams["D"])

    def test_dark_environment_and_exact_world_asset_are_checked(self):
        fixture = Fixture()
        streams = fixture.bath(serial=19)
        environment = WorldObject(
            path="/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/"
                 "Ruins_Cursed_Env.Ruins_Cursed_Env:PersistentLevel",
        )
        fixture.pawn.base = WorldObject("environment-floor", level=environment)
        streams["S"].name = "/Temp" + streams["S"].name
        self.assertFalse(fixture.capture())
        self.assertFalse(fixture.capture(16))
        self.assertEqual(fixture.fields["RglRoomCaptureFailure"], "bath-stream-identity.s")

    def test_other_stream_and_remote_pawn_cannot_claim_a_marker(self):
        for reason in ("bath-pawn-floor-not-current", "bath-pawn-outside-center"):
            with self.subTest(reason=reason):
                fixture = Fixture()
                fixture.bath(serial=11)
                if reason.endswith("floor-not-current"):
                    fixture.pawn.base = WorldObject("other-floor", level=WorldObject(path="/Game/Other.Other:PersistentLevel"))
                else:
                    fixture.pawn.position = (3200, 0, 0)
                self.assertFalse(fixture.capture())
                self.assertFalse(fixture.capture(16))
                self.assertEqual(fixture.fields["RglRoomCaptureFailure"], reason)

    def test_old_visible_serial_is_ambiguous_even_with_primary_evidence(self):
        fixture = Fixture()
        older = fixture.bath(serial=4)
        current = fixture.bath(serial=5)
        fixture.pawn.base = WorldObject("new-floor", level=current["A"].level)
        self.assertFalse(fixture.capture())
        fixture.run("RglAdoptInitialRoom", **{"Stream" + layer: stream for layer, stream in current.items()})
        self.assertFalse(fixture.fields["RglRoomAdoptedInitial"])
        for stream in older.values():
            fixture.streams.remove(stream)
        self.assertTrue(fixture.capture(1))
        self.assertIs(fixture.fields["RglRoomInitialA"], current["A"])

    def test_refuses_missing_marker_and_reports_hidden_layer_at_deadline(self):
        fixture = Fixture()
        fixture.bath(serial=11, player_start=False)
        self.assertFalse(fixture.capture())
        self.assertFalse(fixture.capture(16))
        self.assertEqual(fixture.fields["RglRoomCaptureFailure"], "bath-player-start-unconfirmed")
        fixture = Fixture()
        streams = fixture.bath(serial=7)
        streams["S"].visible = False
        self.assertFalse(fixture.capture())
        self.assertFalse(fixture.capture(16))
        self.assertEqual(fixture.fields["RglRoomCaptureFailure"], "bath-stream-not-ready.s")

    def test_direct_adoption_rejects_wrong_root_and_distinct_handle_shared_level(self):
        fixture = Fixture()
        streams = fixture.bath(serial=5)
        switched = fixture.bath(serial=6)
        fixture.run("RglAdoptInitialRoom", StreamA=streams["A"], StreamD=switched["D"], StreamS=streams["S"])
        self.assertFalse(fixture.fields["RglRoomAdoptedInitial"])
        streams["D"].level = streams["A"].level
        fixture.run("RglAdoptInitialRoom", **{"Stream" + layer: stream for layer, stream in streams.items()})
        self.assertFalse(fixture.fields["RglRoomAdoptedInitial"])


class InspectionTests(unittest.TestCase):
    def test_ready_inspection_resets_for_identity_or_stream_changes(self):
        for change in ("player-state", "pawn", "world-registry", "visible", "retiring", "level", "package", "plan", "closing"):
            with self.subTest(change=change):
                fixture = Fixture()
                streams = fixture.bath(serial=5)
                self.assertTrue(fixture.capture())
                fixture.ready(streams)
                self.assertTrue(fixture.inspect())
                if change == "player-state":
                    fixture.pawn.state = WorldObject("different-state")
                elif change == "pawn":
                    fixture.controller.pawn = WorldObject("different-pawn")
                elif change == "world-registry":
                    fixture.streams.remove(streams["S"])
                elif change == "visible":
                    streams["A"].visible = False
                elif change == "retiring":
                    streams["D"].retiring = True
                elif change == "level":
                    streams["A"].level = WorldObject("replacement-level")
                elif change == "package":
                    streams["S"].name += "_replacement"
                elif change == "plan":
                    fixture.fields["PlanDigest"] = "different-digest"
                else:
                    fixture.fields["RglRoomClosing"] = True
                self.assertFalse(fixture.inspect())


if __name__ == "__main__":
    unittest.main()
