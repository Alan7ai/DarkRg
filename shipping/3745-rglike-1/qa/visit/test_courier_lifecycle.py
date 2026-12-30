"""Exercise the generated close and GAS graphs with in-memory pins, without UE."""
from pathlib import Path
from types import SimpleNamespace
import ast
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "framework/ue"))
from room_adapter import generate


def graph_source():
    source = generate()
    close = source.index('g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CloseNativeCourierPanel")')
    start = source.index("closing,already_closed", close)
    end = source.index('source = reset_ref(source, "ReceiverClock")', start)
    assert close < source.index('"SuspendNativeCourierContext"', close) < start
    body = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                and n.name == "complete_courier_interaction")
    return compile(source[start:end] + ast.get_source_segment(source, body) +
                   "\ncomplete_courier_interaction()\n", "<generated courier close>", "exec")


GRAPH = graph_source()
NPC = dict(kind="npc", active=True, avatar="pawn", asc="asc", instance=True,
           EventTag='(TagName="Ability.NPC.Interact")', ContextHandle="hit")


def simulate(visit, specs, overrides):
    abilities = [dict(NPC, **changes) for changes in specs]
    state = dict(CourierJournalNativeActor="hit", CourierTarget="hit", Traveler="pawn",
                 OriginalController="controller", NpcInteractionAbilityClass="npc",
                 CourierJournalOpeningVerified=True, CourierJournalPairChanged=False,
                 CourierJournalStoredBox="box", PlanMatch="match", PlanVisit=str(visit),
                 Room="room1", CryptTransitRoom="room2", ClosingCourierAbility3745=None,
                 NativeCourierSessionActive=True, Phase=2 if visit == 1 else 14)
    state.update(overrides)
    edges, ended, logs = {}, [], []

    # A data pin is evaluated at execution time, including each loop iteration.
    def read(v):
        if callable(v):
            return v()
        if isinstance(v, tuple):
            return v[0].output(v[1])
        return {"true": True, "false": False}.get(v, v)

    def get(name):
        return lambda: state[name]

    class Node:
        def __init__(self, name, inputs):
            self.name, self.inputs = name, inputs

        def output(self, pin):
            args = {k: read(v) for k, v in self.inputs.items()}
            obj = args.get("self")
            match self.name:
                case "GetAllAbilities": return abilities
                case "each": return self.current
                case "GetGameplayAbilityFromSpecHandle":
                    spec = args["AbilitySpecHandle"]
                    return spec if pin == "ReturnValue" else spec["instance"]
                case "CurrentEventData": return obj
                case "break": return args["GameplayEventData"][pin]
                case "BreakHitResult": return args["Hit"]
                case "IsGameplayAbilityActive": return args["GameplayAbility"]["active"]
                case "GetAbilitySystemComponent": return "asc"
                case "IsValidClass": return args["Class"] is not None
                case "HasAuthority": return True
                case "GetLevel": return "room" + str(visit)
                case "K2_GetPawn": return "pawn"
                case "GetLoadedLevel": return obj
                case "GetObjectClass": return args["Object"]["kind"]
                case "ClassIsChildOf": return args["TestClass"] == args["ParentClass"]
                case "GetAvatarActorFromActorInfo": return obj["avatar"]
                case "GetAbilitySystemComponentFromActorInfo": return obj["asc"]
                case "EqualEqual_StrStr" | "EqualEqual_GameplayTag": return args["A"] == args["B"]
                case "EffectContextHasHitResult": return args["EffectContext"] is not None
                case "EffectContextGetHitResult": return args["EffectContext"]
                case "Concat_StrStr": return args["A"] + args["B"]
                case _: raise AssertionError((self.name, pin))

    def call(owner, name, **inputs):
        return Node(name, inputs)

    def wire(node, pin, value):
        node.inputs[pin] = value

    def emit(pin):
        if pin in edges:
            edges[pin]()

    def connect(pin, work):
        assert pin not in edges, "execution pin already wired"
        edges[pin] = work

    def branch(src, condition):
        yes, no = object(), object()
        connect(src, lambda: emit(yes if read(condition) else no))
        return yes, no

    def join(*sources):
        out = object()
        for src in sources:
            connect(src, lambda: emit(out))
        return out

    def after(src, node):
        out = object()

        def execute():
            args = {k: read(v) for k, v in node.inputs.items()}
            match node.name:
                case "CompleteCourierInteraction3745":
                    assert not state["NativeCourierSessionActive"]
                    emit("complete")
                case "GetAllAbilities": pass
                case "PrintString": logs.append(args["InString"].split()[1])
                case "set": state.update(args)
                case "K2_EndAbilityLocally":
                    chosen = args["self"]
                    assert chosen["active"] and chosen["instance"]
                    ended.append(next(i for i, ab in enumerate(abilities) if ab is chosen))
                    chosen["active"] = False
                case _: raise AssertionError(node.name)
            emit(out)

        connect(src, execute)
        return out

    def store(src, field, value):
        return after(src, Node("set", {field: value}))

    def foreach(src, items):
        loop = Node("each", {})

        def execute():
            for loop.current in read(items):
                emit((loop, "LoopBody"))
            emit((loop, "Completed"))

        connect(src, execute)
        return loop

    graph = SimpleNamespace(add_get_member_variable_node=lambda key, owner: Node(key, {}),
                            list_available_nodes=lambda pins: ["breakgameplayeventdata"],
                            create_node_from_name=lambda *args: Node("break", {}))
    exec(GRAPH, dict(g=graph, u=SimpleNamespace(Vector2D=tuple), native_panel_owner="local",
                     source="close", entry=lambda: "complete", pin=lambda *a, **k: "payload",
                     get=get, call=call, wire=wire, branch=branch, join=join, foreach=foreach,
                     after=after, store=store, reset_ref=lambda src, k: store(src, k, None),
                     value=lambda *a, **k: (call(*a, **k), "ReturnValue"),
                     equal=lambda a, b: lambda: read(a) == read(b),
                     valid=lambda v: lambda: read(v) is not None,
                     phase=lambda n: lambda: state["Phase"] == n))
    emit("close")
    assert state["ClosingCourierAbility3745"] is None
    before = (ended.copy(), logs.copy())
    emit("close")
    assert (ended, logs) == before, "repeat close re-entered the NPC ability graph"
    return ended, logs


class CourierClose(unittest.TestCase):
    """Each generated test runs one visit twice to verify repeat-close behavior."""


def case(visit, name, specs=({},), expected=(), **state):
    def test(self):
        ended, logs = simulate(visit, specs, state)
        self.assertEqual(ended, list(expected))
        if expected:
            self.assertEqual(logs, ["stage=ending-local", "stage=ended-local"])
        else:
            self.assertNotIn("stage=ending-local", logs)
    setattr(CourierClose, f"test_visit_{visit}_{name}", test)


for room in (1, 2):
    case(room, "matching", expected=(0,))
    case(room, "mixed", [{"kind": "ordinary"}, {}], expected=(1,))
    case(room, "duplicate", [{}, {}])
    case(room, "absent", [])
    case(room, "already_ended", [{"active": False}])
    case(room, "ordinary", [{"kind": "ordinary"}])
    case(room, "definition", [{"instance": False}])
    case(room, "other_avatar", [{"avatar": "other"}])
    case(room, "other_component", [{"asc": "other"}])
    case(room, "missing_hit", [{"ContextHandle": None}])
    case(room, "other_hit", [{"ContextHandle": "other"}])
    case(room, "other_event", [{"EventTag": "other"}])
    case(room, "other_visit", PlanVisit=str(3 - room))
    case(room, "missing_target", CourierTarget=None)
    case(room, "unverified", CourierJournalOpeningVerified=False)
    case(room, "conflict", CourierJournalPairChanged=True)
    case(room, "expired", Phase=16)
    case(room, "missing_box", CourierJournalStoredBox=None)
    case(room, "other_player", Traveler="other")
    case(room, "missing_class", NpcInteractionAbilityClass=None)


if __name__ == "__main__":
    unittest.main()
