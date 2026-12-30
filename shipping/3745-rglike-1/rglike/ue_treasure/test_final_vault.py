"""Replay the final vault against the generated production graph."""
from pathlib import Path
import sys
from types import SimpleNamespace as Obj
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ue_combat"))
from test_boss_loot import BOSS, DEATH, KILLED, LOCKED, OFF, ON, OPEN, Subject, Vault
from ue_combat.boss_loot import FINAL_SCENE_CLASS, FINAL_SEQUENCE
from ue_combat.combat_graph import RGL_FINAL_BOSS_PATH


class FinalVault(Vault):
    def __init__(self):
        super().__init__(15, RGL_FINAL_BOSS_PATH)
        self.scenes = []
        self.state.update(RglPhase3745=4, RglRoomS=Obj(visible=True, level=object()))

    def add_scene(self, level=None, asset_path=FINAL_SEQUENCE, **settings):
        asset = Obj(path=asset_path)
        scene = Subject("BP_LevelSequenceActor_C", level or self.level, full_class=FINAL_SCENE_CLASS)
        scene.sequence = asset
        scene.player = Obj(sequence=asset, duration=80, is_playing=False, is_paused=False, is_reversed=False,
                           start_time=0.0, current_time=0.0, play_rate=1.0)
        vars(scene.player).update(settings)
        self.scenes.append(scene)
        return scene.player

    def operation(self, node):
        read = lambda key: self.read(node.args[key])
        name = node.name
        if name == "GetAllActorsOfClass" and read("ActorClass") == "/Script/LevelSequence.LevelSequenceActor":
            return {"OutActors": list(self.scenes)}
        if name == "GetSequence":
            return {"ReturnValue": read("self").sequence}
        if name == "GetSequencePlayer":
            return {"ReturnValue": read("self").player}
        if name in ("GetFrameDuration", "IsPlaying", "IsPaused", "IsReversed", "GetCurrentTime", "GetStartTime", "GetPlayRate"):
            field = {"GetFrameDuration": "duration", "IsPlaying": "is_playing", "IsPaused": "is_paused",
                     "IsReversed": "is_reversed", "GetCurrentTime": "current_time", "GetStartTime": "start_time",
                     "GetPlayRate": "play_rate"}[name]
            return {"ReturnValue": getattr(read("self"), field)}
        if name == "Conv_QualifiedFrameTimeToSeconds":
            return {"ReturnValue": read("InFrameTime")}
        if name == "Play":
            player = read("self")
            self.calls.append((player, "Play"))
            player.is_playing = True
            return {}
        if name == "FlushNetDormancy":
            return {}
        return super().operation(node)

    def win(self, boss):
        boss.asc.add(DEATH)
        self.poll(3)
        self.seal()
        self.state["RglPhase3745"] = 11


class FinalVaultTests(unittest.TestCase):
    def test_play_original_sequence_only_after_all_confirmed_bosses(self):
        vault = FinalVault()
        boss = vault.begin_fight()
        second = vault.add(vault.level, boss.name, [BOSS])
        correct = vault.add_scene()
        outside = vault.add_scene(level=object())
        unrelated = vault.add_scene(asset_path="/Game/Other.Other")
        door = vault.door(tags=[LOCKED])
        vault.poll(1)
        boss.asc.add(DEATH)
        vault.poll(3)
        self.assertEqual(vault.field("Cleared"), "false")
        self.assertEqual(vault.results(correct), [])
        self.assertEqual(vault.results(door), [])
        second.asc.add(DEATH)
        vault.poll(4)
        vault.poll(5)
        self.assertEqual(vault.results(correct), [])
        vault.seal()
        vault.state["RglPhase3745"] = 11
        vault.poll(6)
        vault.poll(7)
        vault.poll(8)
        self.assertEqual(vault.results(correct), ["Play"])
        self.assertEqual(vault.results(door), [KILLED])
        self.assertFalse(vault.results(outside) or vault.results(unrelated))

    def test_wait_for_sound_assets_and_keep_native_playback(self):
        vault = FinalVault()
        boss = vault.begin_fight()
        already_playing = vault.add_scene(is_playing=True)
        vault.state["RglRoomS"].visible = False
        vault.poll(1)
        vault.win(boss)
        vault.poll(4)
        vault.poll(5)
        self.assertEqual(vault.state["RglLootSceneDone"], "false")
        vault.state["RglRoomS"].visible = True
        vault.poll(6)
        self.assertEqual(vault.state["RglLootSceneDone"], "true")
        self.assertEqual(vault.results(already_playing), [])
        self.assertIn("boss-loot:final-scene-preserved", vault.results(None))

    def test_two_exact_sequence_actors_do_not_start_either(self):
        vault = FinalVault()
        boss = vault.begin_fight()
        first = vault.add_scene()
        second = vault.add_scene()
        vault.poll(1)
        vault.win(boss)
        for time in range(4, 14):
            vault.poll(time)
        self.assertFalse(vault.results(first) or vault.results(second))
        self.assertEqual(vault.results(None).count("boss-loot:final-scene-unavailable"), 1)

    def test_handoff_requires_opened_room_door_and_same_locked_pile(self):
        vault = FinalVault()
        boss = vault.begin_fight()
        vault.add_scene()
        pile = vault.pile(tags=[OFF], coords=(432, 0, -535))
        unrelated = vault.pile(tags=[OFF], coords=(1302, 0, 0))
        door = vault.door(tags=[LOCKED])
        second = vault.door(tags=[LOCKED])
        vault.poll(1)
        vault.poll(2)
        vault.win(boss)
        vault.poll(4)
        vault.poll(5)
        self.assertEqual(vault.results(pile), [])
        ability = Obj(path="/Game/Test.GA_SingleStoneDoorOpen_C", active=True)
        for gate in (door, second):
            gate.asc.add(OPEN)
            vault.open_abilities[id(gate.asc)] = ability
        vault.poll(6)
        self.assertEqual(vault.results(pile), [])
        ability.active = False
        vault.poll(7)
        vault.poll(8)
        self.assertEqual(vault.results(pile), ["Ability.Props.On"])
        self.assertEqual(vault.results(unrelated), [])
        pile.asc.remove(ON)
        pile.asc.add(OFF)
        vault.poll(9)
        self.assertEqual(vault.results(pile), ["Ability.Props.On"])

    def test_dead_player_or_unloading_room_cannot_trigger_pending_vault(self):
        for blocked in ("dead", "unloading", "stage-token", "exit-confirmed"):
            with self.subTest(blocked=blocked):
                vault = FinalVault()
                boss = vault.begin_fight()
                player = vault.add_scene()
                vault.poll(1)
                vault.win(boss)
                if blocked == "dead":
                    vault.pawn.asc.add(DEATH)
                elif blocked == "unloading":
                    vault.stream.removed = True
                elif blocked == "stage-token":
                    vault.state["RglNonce3745"] = "another-stage"
                else:
                    vault.state["RglPhase3745"] = 8
                vault.poll(4)
                vault.poll(5)
                self.assertEqual(vault.results(player), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
