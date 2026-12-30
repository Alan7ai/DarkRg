"""Exercise the emitted Blueprint control flow on disposable simulated actors."""
from dataclasses import dataclass, field
from types import SimpleNamespace as Obj
import unittest

from combat_graph import BOSS_ROOMS, CRYPT_BOSSES, RGL_CRYPT_BOSS_PATH, body_source


@dataclass(eq=False)
class Node:
    name: str
    args: dict = field(default_factory=dict)
    edges: dict = field(default_factory=dict)
    out: dict = field(default_factory=dict)


@dataclass(eq=False)
class Subject:
    name: str
    level: object
    coords: tuple = (0, 0, 0)
    asc: object = None
    live: bool = True
    parent: object = None
    full_class: str = ""
    spawn_owner: object = None
    base: object = None
    collides: bool = True
    movable: bool = True
    can_jump: bool = True
    is_pawn: bool = True

    @property
    def path(self):
        return self.full_class or (
            "/Game/DungeonCrawler/Characters/Monster/" + self.name.removesuffix("_C") + "." + self.name)


def cast_pin():
    return Obj(get_pin_name=lambda: "AsActor")


class Graph:
    def __init__(self):
        self.entry = Node("entry")

    def add_set_member_variable_node(self, name):
        return Node("reset", {"field": name})

    def list_available_nodes(self, _):
        return ["fixture|CastToPawn"]

    def create_node_from_name(self, *_):
        return Node("cast")

    def retarget_node_class(self, *_):
        return True


class CombatFixture:
    def __init__(self, package="/Game/TestNormal"):
        self.graphs = {}
        self.actors = []
        self.marker_paths = {}
        self.persistent = object()
        self.level = Obj(path=package + "_LevelInstance_1.Room:PersistentLevel")
        self.stream = Obj(level=self.level, visible=False)
        self.arch = Obj(level=object(), visible=True)
        self.scene = Obj(level=object(), visible=True)
        self.surface = Subject("surface", self.arch.level, is_pawn=False)
        self.return_attempts = []
        self.stops = []
        self.block_anchor = False
        self.floor_shape = Obj(response=2, queries=True)
        self.pawn = Subject("player", self.persistent, asc=set())
        self.controller = Subject("controller", self.persistent)
        self.state = dict(RglRoomReady=False, RglRoomToken="s1", RglRoomD=self.stream,
                          RglRoomA=self.arch, RglRoomS=self.scene, RglCombatActive=False)
        self.time = 0
        self.choice = 0
        self.author()

    def graph_source(self):
        return body_source()

    def author(self):
        def graph(_, name):
            return self.graphs.setdefault(name, Graph())

        def connect(source, target):
            source_node, pin_name = source
            assert pin_name not in source_node.edges, (source_node.name, pin_name)
            source_node.edges[pin_name] = target

        def after(source, node, unused="execute"):
            connect(source, node)
            return node, "then"

        def call(owner, name, **args):
            return Node(name, args)

        def branch(source, condition):
            node = Node("branch", {"condition": condition})
            return after(source, node), (node, "else")

        def join(*sources):
            node = Node("join")
            for source in sources:
                after(source, node)
            return node, "then"

        typ = Obj(static_class=lambda: object())
        env = dict(
            u=Obj(BlueprintGraphEditor=Obj(get_graph_editor_by_name=graph),
                  Vector2D=lambda: object(), Pawn=typ, Actor=typ),
            L=Obj(generated_class=lambda _: Obj(get_path_name=lambda: "manager"),
                  list_output_pins=lambda _: [cast_pin()]),
            bp=object(), after=after, call=call, branch=branch, join=join,
            get=lambda key: (Node("get", {"field": key}), "value"),
            store=lambda source, key, value: after(source, Node("set", {"field": key, "value": value})),
            append=lambda source, key, value: after(source, Node("append", {"field": key, "value": value})),
            value=lambda owner, name, **args: (call(owner, name, **args), "ReturnValue"),
            valid=lambda obj: (Node("valid", {"object": obj}), "ReturnValue"),
            equal=lambda a, b: (Node("equal", {"a": a, "b": b}), "ReturnValue"),
            position=lambda obj: (Node("position", {"object": obj}), "ReturnValue"),
            now=lambda: (Node("now"), "ReturnValue"),
            current_manager=lambda: self,
            reset_ref=lambda source, name: after(source, Node("reset", {"field": name})),
            foreach=lambda source, array: after(source, Node("foreach", {"array": array}))[0],
            pin=lambda *arg, **kw: arg,
            wire=lambda node, name, value: node.args.update({name: value}),
        )
        env["entry"] = lambda: (env["g"].entry, "then")
        exec(compile(self.graph_source(), "combat_body.py", "exec"), env)

    def truth(self, value):
        return value == "true" if isinstance(value, str) else bool(value)

    def read(self, pin):
        if not isinstance(pin, tuple) or not isinstance(pin[0], Node):
            return pin
        node, key = pin
        if key in node.out:
            return node.out[key]
        return self.operation(node)[key]

    def operation(self, node):
        a = {key: self.read(val) for key, val in node.args.items()}
        name = node.name
        if name == "get":
            return {"value": self.state[a["field"]]}
        if name == "valid":
            result = a["object"] is not None and getattr(a["object"], "live", True)
        elif name == "equal":
            result = a["a"] is a["b"]
        elif name == "position":
            result = a["object"].coords
        elif name == "now":
            result = self.time
        elif name in ("HasAuthority", "IsLevelVisible"):
            result = name == "HasAuthority" or a["self"].visible
        elif name == "IsEmpty":
            result = not a["InString"]
        elif name == "StartsWith":
            result = a["SourceString"].startswith(a["InPrefix"])
        elif name == "Contains":
            result = a["Substring"].lower() in a["SearchIn"].lower()
        elif name == "Concat_StrStr":
            result = a["A"] + a["B"]
        elif name == "GetPlayerPawn":
            result = self.pawn
        elif name == "GetPlayerController":
            result = self.controller
        elif name == "GetLevel":
            result = a["self"].level
        elif name == "GetLoadedLevel":
            result = a["self"].level
        elif name == "GetAllActorsOfClass":
            return {"OutActors": list(self.actors)}
        elif name == "GetObjectClass":
            result = a["Object"]
        elif name == "Conv_ClassToSoftClassReference":
            result = a["Class"]
        elif name == "Conv_SoftClassReferenceToString":
            result = a["SoftClassReference"].path
        elif name == "ParseIntoArray":
            result = a["SourceString"].split(a["Delimiter"])
        elif name == "GetObjectName":
            result = a["Object"].name
        elif name == "GetPathName":
            result = a["Object"].path
        elif name == "GetOuterObject":
            result = a["Object"].level
        elif name == "GetAttachParentActor":
            result = a["self"].parent
        elif name == "GetOwner":
            result = a["self"].spawn_owner
        elif name == "GetMovementBaseActor":
            result = a["Pawn"].base
        elif name == "ClassIsChildOf":
            assert a["ParentClass"] == "/Script/Engine.Pawn"
            result = getattr(a["TestClass"], "is_pawn", False)
        elif name == "GetActorEnableCollision":
            result = a["self"].collides
        elif name == "GetComponentByClass":
            assert a["ComponentClass"] == "/Script/Engine.CapsuleComponent"
            result = a["self"]
        elif name == "GetScaledCapsuleRadius":
            result = 34
        elif name == "GetScaledCapsuleHalfHeight":
            result = 88
        elif name == "CapsuleTraceSingleByProfile":
            assert (a["Radius"], a["HalfHeight"], a["ProfileName"]) == (34, 88, "Pawn")
            result = self.block_anchor
        elif name == "GetMovementComponent":
            result = a["self"]
        elif name == "IsActive":
            result = a["self"].movable
        elif name == "K2_GetActorRotation":
            result = (0, 0, 0)
        elif name == "K2_TeleportTo":
            actor = a["self"]
            self.return_attempts.append((actor, a["DestLocation"]))
            if actor.can_jump:
                actor.coords = a["DestLocation"]
            return {"ReturnValue": actor.can_jump}
        elif name == "StopMovementImmediately":
            self.stops.append(a["self"])
            return {}
        elif name == "GetAbilitySystemComponent":
            result = a["Actor"].asc
        elif name == "GetGameplayTagCount":
            result = int(a["GameplayTag"].split('"')[1] in a["self"])
        elif name == "Array_Contains":
            result = a["ItemToFind"] in a["TargetArray"]
        elif name == "Array_Length":
            result = len(a["TargetArray"])
        elif name == "Array_LastIndex":
            result = len(a["TargetArray"])-1
        elif name == "Array_Find":
            result = a["TargetArray"].index(a["ItemToFind"])
        elif name == "Array_Get":
            return {"Item": a["TargetArray"][a["Index"]]}
        elif name == "Array_Set":
            a["TargetArray"][a["Index"]] = a["Item"]
            return {}
        elif name == "Array_Clear":
            a["TargetArray"].clear()
            return {}
        elif name == "Array_RemoveItem":
            a["TargetArray"].remove(a["Item"])
            return {"ReturnValue": True}
        elif name == "EqualEqual_StrStr":
            result = a["A"] == a["B"]
        elif name == "InRange_FloatFloat":
            result = float(a["Min"]) < a["Value"] < float(a["Max"])
        elif name == "Subtract_VectorVector":
            result = tuple(x-y for x, y in zip(a["A"], a["B"]))
        elif name == "BreakVector":
            return dict(zip(("X", "Y", "Z"), a["InVec"]))
        elif name in ("LineTraceSingle", "BreakHitResult"):
            return {"ReturnValue": bool(self.surface), "OutHit": self.surface,
                    "HitActor": self.surface, "HitComponent": self.floor_shape, "ImpactNormal": (0, 0, 1)}
        elif name == "K2_IsQueryCollisionEnabled":
            result = a["self"].queries
        elif name == "GetCollisionResponseToChannel":
            assert a["Channel"] == "ECC_Pawn"
            result = a["self"].response
        elif name == "Add_VectorVector":
            result = a["A"]  # The fixture supplies the trace result.
        elif name == "MakeSoftObjectPath":
            result = a["PathString"]
        elif name == "Conv_SoftObjPathToSoftObjRef":
            result = a["SoftObjectPath"]
        elif name == "Conv_SoftObjectReferenceToObject":
            result = self.marker_paths.get(a["SoftObject"])
        elif name == "RandomInteger":
            result = self.choice
        elif name in ("K2_ClearTimer", "K2_SetTimer", "join"):
            return {}
        elif name == "K2_DestroyActor":
            a["self"].live = False
            return {}
        elif name in self.graphs:
            self.run(name, **a)
            return {}
        else:
            op = {
                "Greater": lambda x, y: x > y, "GreaterEqual": lambda x, y: x >= y,
                "Less": lambda x, y: x < y,
                "EqualEqual": lambda x, y: x == y, "Add": lambda x, y: x+y,
                "Multiply": lambda x, y: x*y, "Divide": lambda x, y: int(x/y), "Subtract": lambda x, y: x-y,
            }[name.split("_")[0]]
            result = op(float(a["A"]), float(a["B"]))
        return {"ReturnValue": result}

    def execute(self, source, side="then"):
        while side in source.edges:
            source = source.edges[side]
            data = source.args
            side = "then"
            if source.name == "branch":
                side = "then" if self.truth(self.read(data["condition"])) else "else"
            elif source.name == "foreach":
                for index, actor in enumerate(list(self.read(data["array"]))):
                    source.out["Array Element"] = actor
                    source.out["Array Index"] = index
                    self.execute(source, "LoopBody")
                side = "Completed"
            elif source.name == "cast":
                obj = self.read(data["Object"])
                source.out["AsActor"] = obj
                side = "then" if isinstance(obj, Subject) else "CastFailed"
            elif source.name == "reset":
                self.state[data["field"]] = None
            elif source.name == "set":
                self.state[data["field"]] = self.read(data["value"])
            elif source.name == "append":
                self.state[data["field"]].append(self.read(data["value"]))
            else:
                source.out = self.operation(source)

    def run(self, name, **args):
        graph = self.graphs[name]
        graph.entry.out = args
        self.execute(graph.entry)

    def begin(self, package="/Game/TestNormal", boss="false"):
        for field in ("Baseline", "Owned", "Persistent", "Considered", "Alive", "AliveASCs", "Killed", "LateActors",
                      "CryptTraceIgnore", "KilledSlots", "PendingSlots", "SafeBases", "SafeSlots", "SafeLocations",
                      "OutsideSlots", "ReturnedSlots", "CheckAfter"):
            self.state["RglCombat" + field] = []
        self.run("BeginRGLCombat", Token=self.state["RglRoomToken"],
                 Origin=(0, 0, 0), Stream=self.stream, RoomPath=package, BossStage=boss)

    def add(self, level, name="BP_Monster_Common_C", labels=(), coords=(0, 0, 0), ready=True, spawn_owner=None):
        obj = Subject(name, level, coords, set(labels) if ready else None, spawn_owner=spawn_owner)
        self.actors.append(obj)
        return obj

    def poll(self, time, ready=True):
        self.time = time
        self.state["RglRoomReady"] = ready
        self.run("PollRGLCombat")

    def field(self, name):
        return self.state["RglCombat" + name]

    def staged(self):
        self.begin()
        self.stream.visible = True


class CombatTests(unittest.TestCase):
    def test_roster_delay_threshold_and_early_corpse(self):
        room = CombatFixture()
        old = room.add(room.persistent)
        room.staged()
        fresh = [room.add(room.level) for _ in range(4)]
        corpse = room.add(room.level, labels=["Mode.Death"])
        delayed = room.add(room.level, ready=False)
        room.poll(1, ready=False)
        room.poll(2)
        self.assertEqual(room.field("Observed"), 5)
        self.assertEqual(room.field("Required"), 4)
        self.assertEqual(room.field("Pending"), 1)
        self.assertNotIn(old, room.field("Owned"))
        for actor in fresh[:3]:
            actor.asc.add("Mode.Death")
        room.poll(5)
        self.assertEqual(room.field("Dead"), 3)
        self.assertEqual(room.field("Cleared"), "false")
        delayed.asc = set()
        room.poll(6)
        delayed.asc.add("Mode.Death")
        room.poll(7)
        self.assertEqual(room.field("Cleared"), "false")
        room.poll(8)
        self.assertEqual(room.field("Dead"), 4)
        self.assertNotIn(corpse, room.field("Killed"))
        self.assertEqual(room.field("Cleared"), "true")

    def test_pending_then_more_actual_actors_increase_required(self):
        room = CombatFixture()
        room.staged()
        pawns = [room.add(room.level) for _ in range(3)]
        room.poll(1)
        for actor in pawns:
            actor.asc.add("Mode.Death")
        new = [room.add(room.level) for _ in range(2)]
        room.poll(4)
        self.assertEqual(room.field("Required"), 4)
        self.assertEqual(room.field("Cleared"), "false")
        new[0].asc.add("Mode.Death")
        room.poll(6)
        self.assertEqual(room.field("Cleared"), "true")

    def test_empty_room_and_disappearance_do_not_grant_clear(self):
        room = CombatFixture()
        room.staged()
        room.poll(1)
        room.poll(10)
        self.assertEqual(room.field("Cleared"), "false")
        actor = room.add(room.level)
        room.poll(11)
        actor.live = False
        room.poll(20)
        self.assertEqual(room.field("Observed"), 1)
        self.assertEqual(room.field("Dead"), 0)
        self.assertEqual(room.field("Cleared"), "false")

    def test_cleanup_only_known_persistent_and_token_guard(self):
        room = CombatFixture()
        old = room.add(room.persistent)
        room.staged()
        owned = room.add(room.persistent)
        other = room.add(room.persistent, coords=(3200, 0, 0))
        staged = room.add(room.level)
        room.poll(1)
        room.state["RglRoomToken"] = "s2"
        owned.asc.add("Mode.Death")
        room.poll(5)
        self.assertEqual(room.field("Dead"), 0)
        room.run("EndRGLCombat", RemovePersistent="true")
        self.assertFalse(owned.live)
        self.assertTrue(all(actor.live for actor in (old, other, staged)))
        self.assertEqual(room.field("Active"), "false")
        self.assertEqual(room.field("Owned"), [])

    def test_exact_boss_and_same_ability_death(self):
        package, (boss,) = next(iter(BOSS_ROOMS.items()))
        room = CombatFixture(package)
        room.begin(package, boss="true")
        room.stream.visible = True
        labels = ["Type.Monster.Class.Boss"]
        corpse = room.add(room.level, "BP_"+boss+"_Elite_C", [*labels, "Mode.Death"])
        primary = room.add(room.level, "BP_"+boss+"_Elite_C", labels)
        summon = room.add(room.level, "BP_"+boss+"_Summoned_C", labels)
        room.poll(1)
        self.assertIs(room.field("Boss"), primary)
        summon.asc.add("Mode.Death")
        room.poll(2)
        self.assertEqual(room.field("Cleared"), "false")
        self.assertNotIn(corpse, room.field("Killed"))
        saved_asc = primary.asc
        primary.asc = {*labels, "Mode.Death"}
        room.poll(3)
        self.assertEqual(room.field("Cleared"), "false")
        self.assertEqual(room.field("BossDead"), "false")
        primary.asc = saved_asc
        primary.asc.add("Mode.Death")
        room.poll(4)
        self.assertEqual(room.field("Cleared"), "true")

    def test_missing_bound_boss_will_not_rebind_to_replacement(self):
        package, (boss,) = next(iter(BOSS_ROOMS.items()))
        room = CombatFixture(package)
        room.begin(package, boss="true")
        room.stream.visible = True
        labels = ["Type.Monster.Class.Boss"]
        primary = room.add(room.level, "BP_"+boss+"_Common_C", labels)
        room.poll(1)
        primary.live = False
        backup = room.add(room.level, "BP_"+boss+"_Common_C", labels)
        room.poll(2)
        backup.asc.add("Mode.Death")
        room.poll(3)
        self.assertEqual(room.field("Cleared"), "false")
        self.assertIs(room.field("Boss"), primary)

    def test_hidden_crypt_group_selects_only_one_and_rejects_wrong_parent(self):
        for choice, wrong_parent in [(0, False), (1, False), (2, False), (2, True)]:
            room = CombatFixture(RGL_CRYPT_BOSS_PATH)
            room.choice = choice
            room.begin(RGL_CRYPT_BOSS_PATH, boss="true")
            group = Subject("BP_GameSpawnerGroup_C", room.level)
            markers = [Subject("BP_GameSpawner_C", room.level, parent=group) for _ in range(3)]
            room.marker_paths[room.level.path + ".BP_GameSpawnerGroup_C_0"] = group
            room.marker_paths.update({room.level.path + ".BP_GameSpawner_C_" + str(n): p
                                      for n, p in enumerate(markers)})
            if wrong_parent:
                markers[1].parent = object()
            room.run("PrepareRglCryptBoss")
            if wrong_parent:
                self.assertEqual(room.field("CryptFailed"), "true")
                self.assertTrue(all(p.live for p in markers))
            else:
                self.assertEqual(room.field("CryptPrepared"), "true")
                self.assertEqual(room.field("CryptBoss"), CRYPT_BOSSES[choice])
                self.assertEqual([p.live for p in markers], [choice == i for i in range(3)])
                room.run("PrepareRglCryptBoss")
                self.assertEqual(room.field("CryptFailed"), "false")


if __name__ == "__main__":
    unittest.main(verbosity=2)
