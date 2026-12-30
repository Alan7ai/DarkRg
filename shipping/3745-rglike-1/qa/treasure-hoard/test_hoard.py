"""Replay selected edges of the authored graph without opening UE or the game."""
from pathlib import Path
import json
import math
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "framework/ue"))
import room_adapter
from treasure_hoard import _BODY, ROOM, CRYPT_ROOM, HOARD


class Hoard(unittest.TestCase):
    def setUp(self):
        self.state = {}
        self.notes = []
        self.sent = []

    def run_pile(self, dead, *, actor="pile", component="gas", on=False, off=True,
                 responds=True, watching=False):
        self.state["BossDefeated3745"] = dead
        tags = {"State.Interactable.On": on, "State.Interactable.Off": off}

        def store(edge, name, data):
            if edge:
                self.state[name] = {"true": True, "false": False}.get(data, data)
            return edge

        def note(edge, label):
            if edge:
                self.notes.append(label)
            return edge

        def after(edge, node):
            if edge:
                activate = node[2]["EventTag"] == '(TagName="Ability.Props.On")'
                self.assertEqual(bool(self.state.get("HoardConsumed3745")), activate)
                self.assertEqual(dead, activate)
                self.sent.append(node)
                tags["State.Interactable.On" if activate else "State.Interactable.Off"] = responds
            return edge

        active = not self.state.get("HoardConsumed3745")
        env = dict(store=store, get=self.state.get, valid=bool, equal=lambda a,b: a == b,
                   branch=lambda edge, test: (edge and test, edge and not test),
                   join=lambda *edges: any(edges), boss_tag=lambda asc, tag: tags[tag],
                   boss_gas="GAS", call=lambda owner, name, **pins: (owner, name, pins),
                   value=lambda *args, **kwargs: component, after=after, hoard_note=note,
                   reset_ref=lambda edge, key: store(edge, key, None),
                   found=active, live=active, pile=actor, asc=component,
                   locked=self.state.get("HoardLocked3745"), locked_asc=self.state.get("HoardAbility3745"))
        exec(_BODY[_BODY.index("def hoard_free"): _BODY.index("g=u.BlueprintGraphEditor")], env)
        if watching:
            exec(_BODY[_BODY.index("locked=get("):_BODY.index("_,seek=branch")], env)
        else:
            if dead and active:
                self.state["HoardConsumed3745"] = True
            exec(_BODY[_BODY.index("post,pre=branch"):], env)

    def test_activation_is_one_shot_even_after_exhaustion(self):
        self.run_pile(False)
        self.run_pile(True)
        self.run_pile(True)
        self.assertEqual(self.notes, ["observed-off","activation-requested","activated"])
        self.assertEqual(self.sent, [("GAS", "SendGameplayEventToActor",
            {"Actor":"pile", "EventTag":'(TagName="Ability.Props.On")'})])

    def test_no_retry_on_failed_delivery(self):
        self.run_pile(False)
        self.run_pile(True, responds=False)
        self.run_pile(True)
        self.assertEqual(self.notes[-1], "unconfirmed")
        self.assertEqual(len(self.sent), 1)

    def test_neutral_at_spawn_and_open(self):
        self.run_pile(False, off=False, responds=False)
        self.run_pile(False, off=False, watching=True)
        self.run_pile(True, off=False, watching=True)
        self.run_pile(True, off=False)
        self.run_pile(True, off=True)
        self.assertEqual(self.notes, ["observed-neutral", "initialization-unconfirmed",
                                      "activation-requested", "activated"])
        self.assertEqual([n[2]["EventTag"] for n in self.sent],
                         ['(TagName="Ability.Props.Off")', '(TagName="Ability.Props.On")'])

    def test_linked_startup_then_native_activation(self):
        self.run_pile(False, off=False)
        self.run_pile(True, on=True, off=False, watching=True)
        self.run_pile(True)
        self.assertEqual(self.notes, ["observed-neutral", "initialized-off", "native-on"])
        self.assertEqual(len(self.sent), 1)

    def test_delayed_off_disallows_later_neutral(self):
        self.run_pile(False, off=False, responds=False)
        self.run_pile(False, off=True, watching=True)
        self.run_pile(True, off=False)
        self.run_pile(True)
        self.assertEqual(self.notes[-2:], ["observed-off", "unknown-state"])
        self.assertEqual(len(self.sent), 1)

    def test_preserve_native_activation(self):
        for dead, watch in ((False, False), (False, True), (True, False), (True, True)):
            with self.subTest(dead=dead, watch=watch):
                self.state.clear()
                if dead or watch:
                    self.run_pile(False)
                self.run_pile(dead, on=True, watching=watch)
                self.run_pile(True, off=True)
                self.assertFalse(self.sent)

    def test_missing_identity_or_state(self):
        self.run_pile(True)
        self.assertEqual(self.notes, ["unbound"])
        for change in (dict(actor="another"), dict(component="another"), dict(off=False)):
            self.state.clear()
            self.run_pile(False)
            self.run_pile(True, **change)
            self.run_pile(True)
        self.assertFalse(self.sent)

    def test_room_class_and_door_gates(self):
        source = room_adapter.generate()
        compile(source, "room-source", "exec")
        self.assertIn(_BODY, source)
        self.assertEqual(source.count('call(manager_class,"ObserveDominionHoard3745",Door=gate)'), 1)
        self.assertIn('opened,closed=branch(grant,boss_tag(gate_asc,"State.Interactable.Open"))', source)
        milestones = ("HoardConsumed3745", "phase(6)", "EndingRound3744",
            "ActivePlanDigest", "InfernoActive3745", 'plan_eq("BossRoom3745",hoard_room)',
            'plan_eq("BossRoom3745",hoard_crypt)', "BossKey3745", "GetIsRequestingUnloadAndRemoval", "IsLevelVisible",
            "valid(door)", "BossDefeated3745", "BP_BossRewardDoor_C", "State.Interactable.Open",
            "GA_SingleStoneDoorOpen_C", "IsGameplayAbilityActive", 'store(dead,"HoardConsumed3745","true")',
            "GetAllActorsOfClass", "boss_in_cell(same,pile)", 'A=get("HoardCount3745"),B="1"))\npile=',
            "State.Interactable.On", "State.Interactable.Off", "equal(pile,locked)",
            "equal(asc,locked_asc)", "SendGameplayEventToActor")
        cursor = 0
        for literal in milestones:
            cursor = _BODY.index(literal, cursor) + len(literal)
        self.assertEqual(_BODY.count("SendGameplayEventToActor"), 2)
        self.assertEqual(_BODY.count('TagName="Ability.Props.On"'), 1)
        self.assertEqual(_BODY.count('TagName="Ability.Props.Off"'), 1)
        for forbidden in ("GenerateItems", "AddItem", "AddLooseGameplayTags",
                          "RemoveLooseGameplayTags", "SpawnActor", "InteractSucceed"):
            self.assertNotIn(forbidden, _BODY)

    def test_door_completion(self):
        # Exercise the actual door branch through its one-shot latch. Resolve
        # the tuple pins used for the loop body, completion and ability spec.
        def trial(dead=True, opened=True, busy=False, same=True, authority=True,
                  door_class="BP_BossRewardDoor_C"):
            values = {}

            def pin(value):
                if isinstance(value,tuple):
                    return value[0][value[1]]
                return value

            def store(edge, name, data):
                if edge:
                    values[name] = data == "true"
                return edge

            def branch(edge, condition):
                edge = pin(edge)
                return edge and pin(condition), edge and not pin(condition)

            def value(owner, method, **args):
                if method == "EqualEqual_StrStr":
                    return args["A"] == args["B"]
                return {"HasAuthority":authority,"GetAbilitySystemComponent":"asc",
                        "IsGameplayAbilityActive":busy}[method]

            env = dict(observe=True, entry=lambda: ({"Door":door_class},), valid=lambda v:bool(pin(v)),
                       boss_gas="GAS",boss_asc="ASC",boss_tag=lambda asc, tag:opened,
                       boss_in_cell=lambda edge, door: edge and same,
                       crypt_class_name=lambda x:x, crypt_actor_class=pin,
                       get=lambda k: dead if k=="BossDefeated3745" else values.get(k),
                       value=value, store=store, branch=branch,
                       call=lambda *args, **kwargs: {"ReturnValue":"GA_SingleStoneDoorOpen_C","bIsInstance":True},
                       after=lambda edge, node:edge,
                       foreach=lambda edge, collection:{"LoopBody":edge,"Completed":edge})
            exec(_BODY[_BODY.index("door=entry()"): _BODY.index("locked=get(")],env)
            return bool(values.get("HoardConsumed3745"))

        self.assertTrue(trial())
        for fail in (dict(dead=False),dict(opened=False),dict(busy=True),dict(same=False),
                     dict(authority=False),dict(door_class="BP_NormalDoor_C")):
            self.assertFalse(trial(**fail),fail)

    def test_asset_contract(self):
        def read(file):
            return json.loads((ROOT / file).read_text(encoding="utf-8-sig"))
        metadata = read("qa/vault-catalog/metadata.json")
        pile = metadata["hoard"]
        self.assertEqual(metadata["source"]["root"] + pile["actorClass"], HOARD)
        placement = read("framework/layout/inferno-markers.json")[metadata["module"]]["D"]
        self.assertEqual(placement["path"], ROOM)
        self.assertEqual(placement["sha256"].lower(), metadata["source"]["sha256"].lower())
        self.assertEqual([p["index"] for p in placement["actors"] if "Hoard" in (p["kind"] or "")], [32])
        x, y, z = pile["modulePosition"]
        self.assertTrue(357 < math.hypot(x,y) < 507 and -610 < z < -460)
        self.assertEqual(pile["interactionMinMax"], [9,9])
        self.assertEqual(pile["link"]["output"], "Ability.Props.On")
        self.assertIn(3023, read("framework/generation/loot-grades.json")["groups"][pile["lootGroup"]])
        rooms = read("qa/boss/original-placements.json")["rooms"]
        placement = read("framework/layout/crypt-markers.json")[rooms[2]["module"]]["D"]
        self.assertEqual(placement["path"], CRYPT_ROOM)
        self.assertEqual(placement["sha256"].lower(), rooms[2]["sha256"].lower())
        self.assertEqual(rooms[2]["hoard01_9"], 16)
        self.assertEqual(rooms[0]["lootLinks"]["targets"][-1]["spawner"], "Id_Spawner_New_Props_SuperHoard01_9")

    def test_authored_rotations_and_wrong_room(self):
        for inferno in (False, True):
            for x,y,z in ((1302.301,-2.307,0), (-98.735,420.202,-535)):
                for _ in range(4):
                    x,y = -y,x
                    env = dict(found=True,z=z,radius=math.hypot(x,y), get=lambda key:inferno,
                        crypt_bool=lambda _,Value,Min,Max:float(Min)<=Value<=float(Max),
                        branch=lambda edge,test:(edge and test,edge and not test),
                        join=lambda *edges:any(edges))
                    exec(_BODY[_BODY.index("inferno,crypt=branch(found,"):_BODY.index("for failure,label")],env)
                    self.assertEqual(env["found"], inferno == (z == -535))


if __name__ == "__main__":
    unittest.main()
