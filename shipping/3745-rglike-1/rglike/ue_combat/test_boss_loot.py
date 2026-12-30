"""Exercise the production RGL boss reward handoff without loading the game."""
from math import cos, hypot, radians, sin
from pathlib import Path
import sys
from types import SimpleNamespace as Obj
import unittest

from test_combat_graph import CombatFixture, Subject

Q = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(Q), str(Q / "ue")]
from assemble import compose
from ue_boundary.rgl_ruins_gate import RUINS_GATES
from ue_combat import boss_loot
from ue_combat.combat_graph import BOSS_ROOMS, CRYPT_BOSSES, RGL_CRYPT_BOSS_PATH

SOURCE = compose()
if "\nbuild_rgl_boss_loot()\n" not in SOURCE:
    SOURCE = boss_loot.install(SOURCE)
DOOR_DIR = boss_loot.DOOR_BASE.split("BP_BossRewardDoorBase")[0]
LOCKED = "State.Interactable.Locked"
KILLED = "State.Special.BossKilled"
OPEN = "State.Interactable.Open"
OFF = "State.Interactable.Off"
ON = "State.Interactable.On"
DEATH = "Mode.Death"
BOSS = "Type.Monster.Class.Boss"


class Vault(CombatFixture):
    def __init__(self, stage, package):
        super().__init__(package)
        self.stage = stage
        self.package = package
        self.calls = []
        self.prop_scans = []
        self.doors = []
        self.piles = []
        self.open_abilities = {}
        self.state.update(RglActive3745=True, EndingRound3744=False, RglStage3745=stage,
                          RglNonce3745=self.state["RglRoomToken"], RglLootDoorClass=None,
                          RglLootHoardClass=None, RglRoomRotation=(0, 0, 0),
                          PlanReady=False, RglShieldNextSample3745=0.0,
                          RglShieldPending3745=[], RglShieldRetryAt3745=[], RglShieldAttempts3745=[])
        for field in ("DoorBaseline", "HoardBaseline", "DoorReported"):
            self.state["RglLoot" + field] = []

    def graph_source(self):
        first = SOURCE.index("def spawn_guard_shield_attack(")
        last = SOURCE.index(
            '\ng = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "CheckSpawnGuardShield3745")', first
        )
        fragments = [SOURCE[first:last]]
        for name in ("build_rgl_combat", "build_rgl_boss_loot"):
            first = SOURCE.index(f"def {name}():")
            last = SOURCE.index(f"\n{name}()\n", first)
            fragments.append(SOURCE[first:last] + f"\n{name}()\n")
        return "\n".join(fragments)

    def operation(self, node):
        read = lambda key: self.read(node.args[key])
        name = node.name
        if name == "BooleanOR":
            return {"ReturnValue": self.truth(read("A")) or self.truth(read("B"))}
        if name == "GetAllActorsOfClass":
            kind = read("ActorClass")
            if kind == "/Script/Engine.Character":
                return super().operation(node)
            self.prop_scans.append(kind)
            return {"OutActors": list(self.doors if kind == boss_loot.DOOR_BASE else self.piles)}
        if name == "GetIsRequestingUnloadAndRemoval":
            return {"ReturnValue": getattr(read("self"), "removed", False)}
        if name == "IsValidClass":
            return {"ReturnValue": read("Class") is not None}
        if name == "MakeSoftClassPath":
            return {"ReturnValue": read("PathString")}
        if name == "Conv_SoftClassPathToSoftClassRef":
            return {"ReturnValue": read("SoftClassPath")}
        if name == "LoadClassAsset_Blocking":
            return {"ReturnValue": read("AssetClass")}
        if name == "SetClassPropertyByName":
            self.state[read("PropertyName")] = read("Value")
            return {}
        if name == "VSizeXY":
            return {"ReturnValue": hypot(*read("A")[:2])}
        if name == "VSize":
            return {"ReturnValue": hypot(*read("A"))}
        if name == "MakeTransform":
            return {"ReturnValue": (read("Location"), read("Rotation"))}
        if name == "InverseTransformLocation":
            origin, (_, yaw, _) = read("T")
            x, y, z = (world - start for world, start in zip(read("Location"), origin))
            angle = radians(-yaw)
            return {"ReturnValue": (x * cos(angle) - y * sin(angle),
                                    x * sin(angle) + y * cos(angle), z)}
        if name == "Subtract_VectorVector" and isinstance(read("B"), str):
            literal = read("B").strip("()")
            target = [float(axis.split("=")[1]) for axis in literal.split(",")]
            return {"ReturnValue": tuple(x - y for x, y in zip(read("A"), target))}
        if name == "InRange_FloatFloat" and node.args.get("InclusiveMin") == "true":
            return {"ReturnValue": float(read("Min")) <= read("Value") <= float(read("Max"))}
        if name == "MakeGameplayTagContainerFromTag":
            return {"ReturnValue": read("SingleTag").split('"')[1]}
        if name == "AddLooseGameplayTags":
            actor = read("Actor")
            event = read("GameplayTags")
            self.calls.append((actor, event))
            actor.asc.add(event)
            return {"ReturnValue": True}
        if name == "SendGameplayEventToActor":
            target = read("Actor")
            event = read("EventTag").split('"')[1]
            self.calls.append((target, event))
            target.asc.discard(OFF if event.endswith(".On") else ON)
            target.asc.add(ON if event.endswith(".On") else OFF)
            return {}
        if name == "GetAllAbilities":
            ability = self.open_abilities.get(id(read("self")))
            return {"OutAbilityHandles": [ability] if ability else []}
        if name == "GetGameplayAbilityFromSpecHandle":
            return {"ReturnValue": read("AbilitySpecHandle"), "bIsInstance": True}
        if name == "IsGameplayAbilityActive":
            return {"ReturnValue": read("GameplayAbility").active}
        if name == "RglRecord3745":
            self.calls.append((None, read("Step")))
            return {}
        return super().operation(node)

    def door(self, level=None, label=None, tags=(), coords=(0, 0, 0)):
        label = label or ("BP_BossReward_DoubleStoneDoor_C" if self.stage == 5 else "BP_BossRewardDoor_C")
        identifier = DOOR_DIR + label.removesuffix("_C") + "." + label
        actor = Subject(label, level or self.level, coords, set(tags), full_class=identifier)
        self.doors.append(actor)
        return actor

    def pile(self, level=None, tags=(), coords=(1302, 0, 0)):
        actor = Subject("BP_Hoard01_N_C", level or self.level, coords, set(tags),
                        full_class=boss_loot.HOARD_CLASS)
        self.piles.append(actor)
        return actor

    def begin_fight(self):
        self.begin(self.package, boss="true")
        if self.package == RGL_CRYPT_BOSS_PATH:
            group = Subject("BP_GameSpawnerGroup_C", self.level)
            self.marker_paths[self.level.path + ".BP_GameSpawnerGroup_C_0"] = group
            for index in range(3):
                marker = Subject("BP_GameSpawner_C", self.level, parent=group)
                self.marker_paths[self.level.path + ".BP_GameSpawner_C_" + str(index)] = marker
            self.run("PrepareRglCryptBoss")
            assert self.field("CryptPrepared") == "true"
            kind = CRYPT_BOSSES[self.choice]
        else:
            kind, = BOSS_ROOMS[self.package]
        self.stream.visible = True
        return self.add(self.level, "BP_" + kind + "_Common_C", [BOSS])

    def results(self, subject):
        return [event for actor, event in self.calls if actor is subject]

    def seal(self):
        self.run("SealRGLCombat", Token=self.state["RglRoomToken"])
        assert self.field("Sealed") == "true"


class BossLootTests(unittest.TestCase):
    def test_ruins_preserves_native_and_restores_only_missing_room_condition(self):
        vault = Vault(5, boss_loot.RUINS_ROOMS[0])
        old = vault.door(vault.persistent, tags=[LOCKED])
        primary = vault.begin_fight()
        native = vault.door(tags=[LOCKED, KILLED])
        missing = vault.door(vault.persistent, tags=[LOCKED])
        foreign = vault.door(object(), tags=[LOCKED])
        different = vault.door(label="BP_BossRewardDoor_C", tags=[LOCKED])
        vault.poll(1)
        vault.poll(2)
        self.assertEqual(vault.results(missing), [])
        primary.asc.add(DEATH)
        vault.poll(3)
        self.assertEqual(vault.field("Cleared"), "true")
        vault.poll(4)
        self.assertEqual(vault.results(missing), [])
        vault.seal()
        vault.poll(5)
        vault.poll(6)
        self.assertEqual(vault.results(missing), [KILLED])
        self.assertTrue(all(vault.results(gate) == [] for gate in (old, native, foreign, different)))
        self.assertIn("boss-loot:door-native", vault.results(None))
        self.assertEqual(native.asc, {LOCKED, KILLED})

    def test_ruins_exterior_gates_never_receive_the_boss_killed_condition(self):
        for package, gate in RUINS_GATES.items():
            with self.subTest(package=package):
                vault = Vault(5, package)
                vault.state["RglRoomRotation"] = (0, 90, 0)
                boss = vault.begin_fight()
                raw = [gate["marker"], gate["seal"]]
                world_points = [(-y, x, z) for x, y, z in raw]
                exterior = [vault.door(tags=[LOCKED], coords=world) for world in world_points]
                interior = vault.door(tags=[LOCKED])
                vault.poll(1)
                boss.asc.add(DEATH)
                vault.poll(3)
                vault.seal()
                vault.poll(5)
                vault.poll(6)
                self.assertTrue(all(actor.asc == {LOCKED} and vault.results(actor) == [] for actor in exterior))
                self.assertEqual(vault.results(interior), [KILLED])

    def test_duplicate_boss_clear_preserves_native_reward_conditions(self):
        vault = Vault(5, boss_loot.RUINS_ROOMS[0])
        primary = vault.begin_fight()
        duplicate = vault.add(vault.level, primary.name, [BOSS])
        door = vault.door(tags=[LOCKED])
        vault.poll(1)
        primary.asc.add(DEATH)
        vault.poll(3)
        self.assertEqual(vault.field("Cleared"), "false")
        duplicate.asc.add(DEATH)
        vault.poll(4)
        vault.seal()
        vault.poll(5)
        vault.poll(6)
        self.assertEqual(vault.field("BossAmbiguous"), "true")
        self.assertEqual(vault.results(door), [])
        self.assertEqual(door.asc, {LOCKED})

    def test_crypt_waits_for_real_door_ability_and_consumes_fallback_once(self):
        vault = Vault(10, RGL_CRYPT_BOSS_PATH)
        before = vault.pile(vault.persistent)
        boss = vault.begin_fight()
        pile = vault.pile()
        outsider = vault.pile(object())
        wrong_placement = vault.pile(coords=(0, 0, 0))
        door = vault.door(tags=[LOCKED])
        vault.poll(1)
        vault.poll(2)
        self.assertEqual(vault.results(pile), ["Ability.Props.Off"])
        self.assertTrue(all(vault.results(actor) == [] for actor in (before, outsider, wrong_placement)))
        boss.asc.add(DEATH)
        vault.poll(3)
        vault.seal()
        vault.poll(4)
        vault.poll(5)
        door.asc.add(OPEN)
        ability = Obj(path="/Game/Test.GA_SingleStoneDoorOpen_C", active=True)
        vault.open_abilities[id(door.asc)] = ability
        vault.poll(6)
        vault.poll(7)
        self.assertNotIn(ON, pile.asc)
        ability.active = False
        vault.poll(8)
        self.assertNotIn(ON, pile.asc)
        vault.poll(9)
        self.assertIn(ON, pile.asc)
        self.assertEqual(vault.results(pile), ["Ability.Props.Off", "Ability.Props.On"])
        pile.asc.remove(ON)
        pile.asc.add(OFF)
        vault.poll(10)
        self.assertEqual(vault.results(pile).count("Ability.Props.On"), 1)

    def test_native_hoard_and_stale_token_never_receive_fallback(self):
        vault = Vault(10, RGL_CRYPT_BOSS_PATH)
        boss = vault.begin_fight()
        pile = vault.pile(tags=[OFF])
        door = vault.door(tags=[LOCKED, KILLED])
        vault.poll(1)
        vault.poll(2)
        self.assertEqual(vault.state["RglLootHoardBound"], "true")
        boss.asc.add(DEATH)
        vault.poll(3)
        vault.seal()
        for time in (4, 5):
            vault.poll(time)
        door.asc.add(OPEN)
        vault.poll(6)
        pile.asc.remove(OFF)
        pile.asc.add(ON)
        vault.poll(7)
        self.assertEqual(vault.results(pile), [])
        self.assertIn("boss-loot:hoard-native-on", vault.results(None))
        vault.state["RglRoomToken"] = "other-stage"
        old = vault.door(tags=[LOCKED])
        vault.poll(8)
        self.assertEqual(vault.results(old), [])

    def test_dominion_outside_final_stage_uses_no_reward_prop_scans(self):
        inferno = next(path for path in BOSS_ROOMS if "/Inferno/" in path)
        vault = Vault(14, inferno)
        boss = vault.begin_fight()
        door = vault.door(tags=[LOCKED])
        vault.poll(1)
        boss.asc.add(DEATH)
        vault.poll(2)
        self.assertEqual(vault.field("Cleared"), "false")
        vault.poll(3)
        self.assertEqual(vault.field("Cleared"), "true")
        vault.seal()
        self.assertEqual(vault.prop_scans, [])
        self.assertEqual(vault.results(door), [])

    def test_changed_hoard_component_cannot_inherit_fallback(self):
        vault = Vault(10, RGL_CRYPT_BOSS_PATH)
        boss = vault.begin_fight()
        pile = vault.pile(tags=[OFF])
        door = vault.door(tags=[LOCKED, KILLED])
        vault.poll(1)
        vault.poll(2)
        self.assertEqual(vault.state["RglLootHoardBound"], "true")
        pile.asc = {OFF}
        boss.asc.add(DEATH)
        vault.poll(3)
        vault.seal()
        for time in (4, 5):
            vault.poll(time)
        door.asc.add(OPEN)
        vault.poll(6)
        vault.poll(7)
        self.assertEqual(vault.results(pile), [])
        self.assertIn("boss-loot:hoard-state-changed", vault.results(None))

    def test_first_pile_observation_after_native_boss_death_is_never_bound(self):
        vault = Vault(10, RGL_CRYPT_BOSS_PATH)
        boss = vault.begin_fight()
        vault.poll(1)
        pile = vault.pile(tags=[OFF])
        vault.door(tags=[OPEN, KILLED])
        boss.asc.add(DEATH)
        for time in (2, 3, 4, 5):
            vault.poll(time)
        self.assertEqual(vault.state["RglLootHoardBound"], "false")
        self.assertEqual(vault.results(pile), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
