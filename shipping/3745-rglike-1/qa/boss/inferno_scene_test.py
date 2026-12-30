"""Offline checks for the Dominion scene. Run with python -B inferno_scene_test.py."""
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "framework/ue"))
import inferno_reward_scene as scene
from room_adapter import generate


class SceneTests(unittest.TestCase):
    def test_placement(self):
        data = json.loads((HERE / "original-placements.json").read_text(encoding="utf-8"))
        room, = [r for r in data["rooms"] if r["floor"] == "inferno"]
        target = room["sequence"]
        self.assertEqual((target["actor"], target["link"]), (66, 146))
        self.assertEqual((target["monsterTag"], target["event"], target["actorTag"]),
                         ("Id.Monster.DemonOverseer", "Event.ObjectLink.Global.MonsterDie",
                          "Event.ObjectLink.Activate"))
        root = data["sources"]["moduleRoot"]
        self.assertEqual(scene.ROOM, root + room["package"])
        self.assertEqual(scene.ACTOR, target["blueprint"] + "." + target["blueprint"].split("/")[-1] + "_C")
        self.assertEqual(scene.SEQUENCE, root + target["package"] + "." + target["package"].split("/")[-1])
        self.assertTrue(target["soundActorsS"])
        self.assertTrue(set(target["staticMeshesD"].values()).isdisjoint(d["actor"] for d in room["doors"]))

    def test_wiring(self):
        manager = generate()
        self.assertIn(scene._BODY, manager)
        self.assertEqual(manager.count('call(manager_class,"TriggerBossScene3745")'), 2)
        self.assertIn('store(flow,"BossLowerIndex3745",get("PlanIndex"))', manager)
        self.assertIn('boss_reset=store(boss_reset,"BossSceneDone3745","false")', manager)
        for label in ('"GetLoadedLevel"', '"GetLevel"', '"GetIsRequestingUnloadAndRemoval"',
                      '"IsLevelVisible"', 'boss_in_cell(', 'B=scene_actor', 'B=scene_asset'):
            self.assertIn(label, scene._BODY)
        for unsafe in ("SpawnActor", "DestroyActor", "SetSequence", "SetPlaybackPosition",
                       "SetBinding", "SetActor", "SetCollision", "GoToEndAndStop"):
            self.assertNotIn(unsafe, scene._BODY)

    def run_player(self, expected, count=1, bound=True, immediate=True, **overrides):
        # Exercise the actual authoring branches after the candidate loop.
        # Stand-ins evaluate pins for one execution. They never load UE assets.
        state = dict(BossSceneCount3745=count, BossSceneActor3745="actor", BossSceneDone3745=False,
                     BossSceneTries3745=scene.ATTEMPTS)
        player = dict(GetFrameDuration=50, GetSequencePlayer="player", IsPlaying=False, IsPaused=False,
                      IsReversed=False, GetCurrentTime=2, GetStartTime=2, GetPlayRate=1)
        player.update(overrides)
        effects = []
        notes = []

        def value(owner, method, **pins):
            if method == "GetSequence":
                return "sequence" if pins["self"] == "actor" or bound else "mismatched"
            if method == "Conv_QualifiedFrameTimeToSeconds":
                return pins["InFrameTime"]
            return player[method]

        def compare(method, A, B):
            return float(A) == float(B) if method.startswith("EqualEqual") else float(A) > float(B)

        def store(edge, field, data):
            if edge:
                state[field] = data
            return edge

        def after(edge, node):
            if edge:
                self.assertEqual(state["BossSceneDone3745"], "true")
                effects.append(node)
                if node[0] == "Play":
                    player["IsPlaying"] = immediate
            return edge

        def note(edge, stage, actor):
            if edge:
                notes.append(stage)
            return edge

        env = dict(scene_loop=object(), scene_wait=[], scene_limit=scene.ATTEMPTS,
                   player_type="player_type", scene_type="scene_type", get=state.get,
                   valid=bool, value=value, equal=lambda a, b: a == b, crypt_bool=compare,
                   branch=lambda edge, test: (edge and test, edge and not test),
                   join=lambda *edges: any(edges), reset_ref=lambda edge, name: store(edge, name, None),
                   store=store, call=lambda owner, method, **pins: (method, pins["self"]),
                   after=after, boss_note=note)
        section = scene._BODY[scene._BODY.index("scene,not_unique=branch"):]
        exec(compile(section, "scene player pins", "exec"), env)
        self.assertEqual(notes, ["scene-" + expected])
        self.assertIsNone(state["BossSceneActor3745"])
        self.assertEqual(bool(state["BossSceneDone3745"]), expected not in ("unavailable", "ambiguous"))
        self.assertEqual(effects, [("Play", "player"), ("FlushNetDormancy", "actor")]
                         if expected in ("playing", "requested") else [])

    def test_player(self):
        self.run_player("playing")
        self.run_player("requested", immediate=False)
        self.run_player("ambiguous", count=2)
        self.run_player("unavailable", count=0)
        self.run_player("unavailable", bound=False)
        self.run_player("unavailable", GetFrameDuration=0)
        self.run_player("unavailable", GetSequencePlayer=None)
        for case in (dict(IsPlaying=True), dict(IsPaused=True), dict(IsReversed=True),
                     dict(GetCurrentTime=3), dict(GetCurrentTime=52), dict(GetPlayRate=0)):
            with self.subTest(**case):
                self.run_player("preserved", **case)


if __name__ == "__main__":
    unittest.main()
