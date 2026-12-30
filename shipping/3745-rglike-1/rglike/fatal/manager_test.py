"""Replay the emitted watcher-roster graphs with synthetic actors and GAS state."""

from pathlib import Path
import sys
from types import SimpleNamespace as Obj
import unittest

from manager import declare_source, graph_source

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests/director"))
from graph_runtime import Graph, GraphRuntime, Node, as_bool


MONSTERS = "/Game/DungeonCrawler/Characters/Monster/"
MARKER = "DNDRglFatalLive3745"


class Result(Node):
    pass


class FatalGraph(Graph):
    def __init__(self):
        super().__init__()
        self.results = []

    def add_graph_output_parameter(self, field, kind):
        assert (field, kind) == ("Accepted", "bool")
        self.add_return_node()

    def add_return_node(self):
        result = Result("result")
        self.results.append(result)
        return result

    def list_all_nodes(self):
        return self.results


def actor(path=MONSTERS + "TrainingTarget.TrainingTarget_C", health=300):
    return Obj(path=path, asc=Obj(health=health, death=0, found=True),
               owner=None, instigator=None, destroyed=False)


class FatalRuntime(GraphRuntime):
    def __init__(self):
        super().__init__({})
        self.env["u"].Actor = object()
        self.env["u"].AbilitySystemComponent = object()
        self.env["u"].K2Node_FunctionResult = Result
        self.env["rgl_hit_watch_class"] = Obj(get_path_name=lambda: "watcher")
        self.env["g"] = None
        self.spawned = []
        self.released = []
        self.failed = []
        self.answer = False
        self.player.asc = Obj(health=100, death=0, found=True)
        for kind, names in (
            ("bool", "RglDevFatal3745 PlanReady RglActive3745 EndingRound3744 "
                     "AbandonStairAccepted3745 RglFaulted3745 RglHealthBound3745 "
                     "RglHealthChanging3745 RglRoomReady RglCombatActive"),
            ("object", "RoundPawn3744 RoundController3744 RglCombatStream HealthTask3744 "
                       "RglHealthSource3745 RglHealthAttribute3745"),
            ("int", "RglPhase3745 RglRoomState"),
            ("string", "RglNonce3745 RglRoomToken RglCombatToken RglCombatFault"),
            ("array", "Tags RglCombatOwned"),
        ):
            for name in names.split():
                self.declare(self.manager, name, kind)
        self.state.update(RglDevFatal3745=True, PlanReady=True, RglActive3745=True,
            RglPhase3745=4, RglHealthBound3745=True, RglRoomReady=True, RglCombatActive=True,
            RglRoomState=6, RglNonce3745="one", RglRoomToken="one", RglCombatToken="one",
            RoundPawn3744=self.player, RoundController3744=self.controller,
            RglCombatStream=Obj(visible=True, level=object()), HealthTask3744=object(),
            RglHealthSource3745=self.player.asc, RglHealthAttribute3745="health",
            Tags=["other-manager-tag"])
        exec(compile(declare_source(), "fatal declarations", "exec"), self.env)
        exec(compile(graph_source(), "fatal graphs", "exec"), self.env)

    def add_graph(self, _bp, name):
        assert name not in self.graphs
        self.graphs[name] = FatalGraph()

    def operation(self, node, frame):
        name = node.name
        args = {key: self.read(data, frame) for key, data in node.inputs.items()}
        subject = args.get("self")
        if name == "result":
            self.answer = as_bool(args["Accepted"])
            return {}
        if name == "RglFatalEligible3745":
            self.run(name, **args)
            return {"Accepted": self.answer}
        if name == "GetGameplayAttributeValue":
            assert args["Attribute"] == "health"
            return {"bFound": subject.found, "ReturnValue": subject.health}
        if name == "BeginDeferredActorSpawnFromClass":
            assert args["ActorClass"] == "watcher" and args["Owner"] is self.manager
            watcher = Obj(owner=self.manager, destroyed=False, RglHitLive3745=False)
            self.spawned.append(watcher)
            return {"ReturnValue": watcher}
        if name == "FinishSpawningActor":
            return {"ReturnValue": args["Actor"]}
        if name == "RglBindFatal3745":
            assert MARKER in self.state["Tags"]
            assert args["Health"] == "health"
            source, enemy = args["Hero"], args["Enemy"]
            subject.RglHitHero3745, subject.RglHitEnemy3745 = source, enemy
            subject.RglHitHeroASC3745, subject.RglHitEnemyASC3745 = source.asc, enemy.asc
            subject.RglHitLive3745 = all(enemy is not current for current in self.failed)
            return {}
        if name == "RglReleaseFatal3745":
            self.released.append((subject, MARKER in self.state["Tags"]))
            subject.RglHitLive3745 = False
            return {}
        if name == "K2_DestroyActor":
            assert not subject.RglHitLive3745
            subject.destroyed = True
            return {}
        return super().operation(node, frame)

    def array(self, name, args):
        items = args["TargetArray"]
        if name == "Array_Contains":
            return {"ReturnValue": any(args["ItemToFind"] is item for item in items)}
        if name == "Array_AddUnique":
            if args["NewItem"] not in items:
                items.append(args["NewItem"])
            return {}
        if name == "Array_RemoveItem":
            items.remove(args["Item"])
            return {}
        return super().array(name, args)

    def return_value(self, name, args):
        subject = args.get("self")
        if name == "IsValid":
            return args["Object"] is not None and not getattr(args["Object"], "destroyed", False)
        if name == "GetGameplayTagCount":
            assert args["GameplayTag"] == '(TagName="Mode.Death")'
            return subject.death
        if name == "GetAbilitySystemComponent":
            return args["Actor"].asc
        if name == "IsLocalPlayerController":
            return subject is self.controller
        if name == "IsLevelVisible":
            return subject.visible
        if name == "GetLoadedLevel":
            return subject.level
        if name == "ActorHasTag":
            return args["Tag"] in self.state["Tags"]
        if name == "Not_PreBool":
            return not as_bool(args["A"])
        if name == "GetObjectClass":
            return args["Object"].path
        if name == "Conv_ClassToSoftClassReference":
            return args["Class"]
        if name == "Conv_SoftClassReferenceToString":
            return args["SoftClassReference"]
        if name == "GetInstigator":
            return subject.instigator
        if name == "GetOwner":
            return subject.owner
        if name == "Contains":
            return args["Substring"].lower() in args["SearchIn"].lower()
        if name == "GetTransform":
            return "fixture transform"
        return super().return_value(name, args)

    def sync(self):
        self.run("RglSyncFatal3745")
        return list(self.state["RglFatalWatchers3745"])


class FatalManagerTest(unittest.TestCase):
    def test_roster_filters_classes_ally_dead_missing_and_duplicate_targets(self):
        runtime = FatalRuntime()
        enemy, corpse, ally, inactive = actor(), actor(health=0), actor(), actor()
        ally.instigator = runtime.player
        inactive.asc.found = False
        runtime.state["RglCombatOwned"] = [enemy, enemy, runtime.player, corpse, ally, inactive,
            actor("/Game/DungeonCrawler/Characters/NPC/Seller"), actor(MONSTERS + "Wolf_Summoned_Friendly")]
        active, = runtime.sync()
        self.assertIs(active.RglHitEnemy3745, enemy)
        for phase in (5, 11, 4):
            runtime.state["RglPhase3745"] = phase
            saved, = runtime.sync()
            self.assertIs(saved, active)
        self.assertEqual(len(runtime.spawned), 1)

    def test_live_gate_removes_marker_then_clears_on_phase_or_fault(self):
        for field, value in (("RglDevFatal3745", False), ("RglPhase3745", 6), ("RglPhase3745", 10),
                             ("RglRoomState", 5), ("RglCombatFault", "missing"), ("RglFaulted3745", True),
                             ("AbandonStairAccepted3745", True), ("EndingRound3744", True),
                             ("RglCombatToken", "different")):
            with self.subTest(field=field, value=value):
                runtime = FatalRuntime()
                runtime.state["RglCombatOwned"] = [actor()]
                active, = runtime.sync()
                runtime.state[field] = value
                self.assertFalse(runtime.sync())
                self.assertTrue(active.destroyed)
                self.assertEqual(runtime.released, [(active, False)])
                self.assertEqual(runtime.state["Tags"], ["other-manager-tag"])

    def test_rebind_death_and_stage_token_do_not_reuse_obsolete_watcher(self):
        runtime = FatalRuntime()
        enemy = actor()
        runtime.state["RglCombatOwned"] = [enemy]
        first, = runtime.sync()
        enemy.asc.death = 1
        self.assertFalse(runtime.sync())
        enemy.asc = actor().asc
        second, = runtime.sync()
        self.assertTrue(first.destroyed)
        self.assertIs(second.RglHitEnemyASC3745, enemy.asc)
        replacement = actor()
        runtime.controller.pawn = replacement
        self.assertFalse(runtime.sync())
        runtime.state.update(RoundPawn3744=replacement, RglHealthSource3745=replacement.asc)
        third, = runtime.sync()
        self.assertIs(third.RglHitHero3745, replacement)
        runtime.state.update(RglNonce3745="two", RglRoomToken="two", RglCombatToken="two")
        fourth, = runtime.sync()
        self.assertTrue(third.destroyed)
        self.assertIsNot(fourth, third)

    def test_stream_unload_and_zero_hero_health_close_before_native_death_tag(self):
        runtime = FatalRuntime()
        runtime.state["RglCombatOwned"] = [actor()]
        first, = runtime.sync()
        runtime.player.asc.health = 0
        self.assertFalse(runtime.sync())
        self.assertTrue(first.destroyed)
        runtime.player.asc.health = 100
        second, = runtime.sync()
        runtime.state["RglCombatStream"].visible = False
        self.assertFalse(runtime.sync())
        self.assertTrue(second.destroyed)

    def test_failed_bind_is_throttled_without_blocking_other_enemy(self):
        runtime = FatalRuntime()
        failed, healthy = actor(), actor()
        runtime.state["RglCombatOwned"] = [failed, healthy]
        runtime.failed = [failed]
        active, = runtime.sync()
        self.assertIs(active.RglHitEnemy3745, healthy)
        for _ in range(4):
            runtime.time += .2
            self.assertEqual(runtime.sync(), [active])
        self.assertEqual(len(runtime.spawned), 2)
        runtime.time += .3
        runtime.failed.clear()
        self.assertEqual(len(runtime.sync()), 2)
        self.assertEqual(len(runtime.spawned), 3)


if __name__ == "__main__":
    unittest.main()
