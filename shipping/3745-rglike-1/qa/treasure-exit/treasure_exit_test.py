"""Evaluate the real local manager's guard pins without loading UE or a player save."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "framework/ue"))
import treasure_exit as exit_graph
from room_adapter import generate


class TreasureExitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manager = generate()
        compile(cls.manager, "room_graph", "exec")
        cls.pins = compile(exit_graph._BODY.split("g=u.BlueprintGraphEditor", 1)[0]
                           + "touch,level=treasure_scope()"
                           + exit_graph._BODY.split("touch,level=treasure_scope()", 1)[1], "contact", "exec")

    def test_placement(self):
        markers = json.loads((ROOT / "framework/layout/inferno-markers.json").read_text(encoding="utf-8"))
        layer = markers["Id_DungeonModule_DemonOverseersDominion"]["D"]
        self.assertEqual(layer["path"], exit_graph.ROOM)
        gate, = [a for a in layer["actors"] if a["name"] == exit_graph.ACTOR.split(".")[-1]]
        self.assertEqual(gate["index"], 28)
        box, = [c for c in gate["components"] if c["name"] == "Box"]
        self.assertEqual(box["index"], 21)

    def test_handoff(self):
        self.assertIn(exit_graph._BODY, self.manager)
        self.assertIn('scene_check=after(scene_check,call(manager_class,"FindTreasureExit3745"))', self.manager)
        check = self.manager.split('bp, "CheckCryptStairContact")', 1)[1]
        self.assertLess(check.index('UpdateCryptStairExitAttempt'), check.index('CheckTreasureExit3745'))
        self.assertLess(check.index('CheckTreasureExit3745'), check.index('CryptStairOpeningRequested'))
        self.assertIn('store(vault_success,"TreasureExitAccepted3745","true")', self.manager)
        self.assertIn('equal(crypt_current_level(placed),level)', exit_graph._BODY)
        self.assertIn('B=vault_class', exit_graph._BODY)
        for forbidden in ("SetCollision", "SetGenerateOverlap", "SpawnActor", "DestroyActor",
                          "PortalOpen", "OpenLevel", "SetActorLocation", "AddLooseGameplayTags"):
            self.assertNotIn(forbidden, exit_graph._BODY)

    def setUp(self):
        self.state = dict(Phase=6, InfernoActive3745=True, PlanReady=True, PlanStreaming=True,
                          BossDefeated3745=True, BossRoom3745=exit_graph.ROOM, BossLowerD3745=exit_graph.ROOM,
                          BossKey3745="run"+exit_graph.ROOM, PlanMatch="run", PlanDigest="d", ActivePlanDigest="d",
                          CryptLayerHandles=[None]*37+["stream"]+[None]*62, BossLowerIndex3745=9,
                          TreasureExitGate3745="gate", RoundPawn3744="player", RoundController3744="controller",
                          OriginalController="controller", HasAuthority=True, IsLevelVisible=True,
                          GetLoadedLevel="D", OwnerLevel="D", GetComponentByClass="Box",
                          GetCollisionProfileName="Aura", K2_IsQueryCollisionEnabled=True, IsOverlappingActor=True)
        self.effects = []

    def step(self, **delta):
        state = self.state
        state.update(delta)

        def store(edge, name, item):
            if edge:
                state[name] = {"true": True, "false": False}.get(item, item)
            return edge

        def after(edge, method):
            if edge:
                self.assertEqual((state["CryptStair"], state["CryptStairBox"]), ("gate", "Box"))
                self.assertTrue(state["TreasureExitTouch3745"])
                self.effects.append(method)
            return edge

        def value(owner, method, **kw):
            if method == "Concat_StrStr":
                return kw["A"] + kw["B"]
            if method == "IsOverlappingActor" and kw.get("Other") != "player":
                return False
            return state.get(method)

        def math(method, A, B):
            if method == "EqualEqual_NameName":
                return A == B
            return int(A) + int(B) if method == "Add_IntInt" else int(A) * int(B)

        def item(key, index):
            sequence = state[key]
            return sequence[index] if 0 <= index < len(sequence) else None

        env = dict(entry=lambda: True, phase=lambda n: n == state["Phase"], vault_room=exit_graph.ROOM,
                   get=state.get, valid=bool, branch=lambda e, condition: (e and condition, e and not condition),
                   plan_eq=lambda key, text: state[key] == text, plan_between=lambda n, a, b: int(a) <= n <= int(b),
                   equal=lambda a, b: a == b, size_is=lambda arr, n: len(arr) == n, crypt_bool=math,
                   read_item=item, crypt_current_level=lambda _actor: state["OwnerLevel"],
                   component_is_box=lambda box: box == "Box", value=value, store=store, after=after,
                   stair_path=lambda e, *_: e, floor1_save=lambda e: (e, False), join=lambda *edges: any(edges),
                   crypt_stair_player=lambda e: (e and not state.get("inputLocked"), "player"),
                   manager_class="manager", call=lambda owner, method: method)
        exec(self.pins, env)

    def test_unsafe_states(self):
        initial = self.state.copy()
        for field, change in dict(
                Phase=0, InfernoActive3745=False, PlanReady=False, PlanStreaming=False, BossDefeated3745=False,
                EndingRound3744=True, HasAuthority=False, ActivePlanDigest="old", BossRoom3745="other",
                BossLowerD3745="crypt", PlanMatch="next", BossKey3745="wrong", BossLowerIndex3745=25,
                CryptLayerHandles=[], IsLevelVisible=False, GetIsRequestingUnloadAndRemoval=True,
                GetLoadedLevel=None, OwnerLevel="other", TreasureExitGate3745=None, GetComponentByClass="trigger",
                GetCollisionProfileName="NoCollision", K2_IsQueryCollisionEnabled=False, inputLocked=True,
                RoundPawn3744="replacement", OriginalController="other", IsOverlappingActor=False,
                CryptStairActivationPending=True, CryptStairHelper="busy", TreasureExitAccepted3745=True).items():
            with self.subTest(field=field):
                self.state = initial.copy()
                self.step(**{field: change})
                self.assertFalse(self.effects)

    def test_reentry_and_success(self):
        self.step(IsOverlappingActor=False)
        self.assertTrue(self.state["TreasureExitOpened3745"])
        self.assertFalse(self.effects)
        self.step(IsOverlappingActor=True)
        self.step()
        self.step()
        self.assertEqual(self.effects, ["CreateCryptStairExit"])
        # A failed attempt can be retried after leaving the box.
        self.step(IsOverlappingActor=False)
        self.step(IsOverlappingActor=True)
        self.assertEqual(len(self.effects), 2)
        self.step(IsOverlappingActor=False, TreasureExitAccepted3745=True)
        self.step(IsOverlappingActor=True)
        self.assertEqual(len(self.effects), 2)


if __name__ == "__main__":
    unittest.main()
